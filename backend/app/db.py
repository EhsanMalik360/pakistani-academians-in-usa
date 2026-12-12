"""The Postgres connection (Supabase in production)."""
import re
from urllib.parse import quote

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


SessionLocal = sessionmaker(autoflush=False, expire_on_commit=False)
engine: Engine | None = None
schema: str = "humwatan"

# Every write takes this lock for its transaction, so edits run one after another, as they did on SQLite:
# two people adding the same name at once get different addresses instead of an error. Writes are rare.
_WRITE_LOCK = 735_017


def _quote_password(url: str) -> str:
    """Percent-encode the password if it holds characters a URL can't (Supabase passwords can contain @, / or #).
    The last @ before the host ends the password, so it can be found even unencoded."""
    scheme, sep, rest = url.partition("://")
    userinfo, at, host = rest.rpartition("@")
    user, colon, password = userinfo.partition(":")
    if not (sep and at and colon) or not any(c in password for c in "@/?#[]"):
        return url
    return f"{scheme}://{user}:{quote(password, safe='')}@{host}"


def _sqlalchemy_url(url: str):
    """Supabase gives postgresql:// addresses; SQLAlchemy needs to be told to use psycopg 3."""
    if not url:
        raise RuntimeError("Set HUMWATAN_DATABASE_URL to the database's connection string (see backend/README.md).")
    u = make_url(_quote_password(url.strip()))
    if u.drivername in ("postgres", "postgresql"):
        u = u.set(drivername="postgresql+psycopg")
    if u.port == 6543:
        # The transaction pooler hands each statement to any connection, which loses the schema setting below.
        raise RuntimeError("Use Supabase's session pooler (port 5432) or the direct connection, not port 6543.")
    return u


def configure(url: str, schema_name: str = "humwatan") -> Engine:
    """Point the app at a database and the schema its tables live in."""
    global engine, schema
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", schema_name):
        raise ValueError(f"Not a usable schema name: {schema_name!r}")
    if engine is not None:
        engine.dispose()
    schema = schema_name
    engine = create_engine(_sqlalchemy_url(url), pool_size=5, max_overflow=5, pool_pre_ping=True,
                           pool_recycle=300)

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_conn, _record):
        with dbapi_conn.cursor() as cur:
            cur.execute(f'SET search_path TO "{schema_name}"')
        dbapi_conn.commit()

    SessionLocal.configure(bind=engine)
    return engine


@event.listens_for(Session, "before_flush")
def _bump_data_version(session, _ctx, _instances):
    """Count every change to what the public site shows, once per transaction, in the same transaction."""
    from .models import (Grant, Institution, PakistanInstitution, Person, PersonPakistanLink, Publication,
                         ResearchProfile, SiteMeta, SlugAlias)
    public = (Person, Institution, PakistanInstitution, PersonPakistanLink, Publication, Grant, ResearchProfile,
              SlugAlias, SiteMeta)
    if session.info.get("data_bumped"):
        return
    if any(isinstance(o, public) for group in (session.new, session.dirty, session.deleted) for o in group):
        session.info["data_bumped"] = True
        session.execute(text("INSERT INTO data_version (id, n) VALUES (1, 1) "
                             "ON CONFLICT (id) DO UPDATE SET n = data_version.n + 1"))


@event.listens_for(Session, "after_commit")
@event.listens_for(Session, "after_rollback")
def _reset_bump(session):
    session.info.pop("data_bumped", None)


def data_version(db: Session) -> int:
    return db.execute(text("SELECT n FROM data_version WHERE id = 1")).scalar() or 0


def init_db() -> None:
    """Create the schema and any missing tables. Row-level security is switched on for every table with no
    rules, so Supabase's anon and authenticated roles can read nothing even if the schema is ever exposed.
    The API connects as the tables' owner, which the rules don't apply to."""
    from . import models  # noqa: F401  (registers the tables)

    run_script(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
    Base.metadata.create_all(engine)
    _add_missing_columns()
    # Only where it's off. ALTER TABLE waits for every open transaction that has read the table, and every
    # query after it waits behind it: run on each start, it could hold up the live site, or fail the start
    # outright when a connection the database's pooler hasn't let go of still has a transaction open.
    with engine.connect() as conn:
        off = {name for (name,) in conn.execute(text(
            "SELECT relname FROM pg_class WHERE relnamespace = to_regnamespace(:s) AND relkind = 'r'"
            " AND NOT relrowsecurity"), {"s": schema})}
    todo = [t.name for t in Base.metadata.sorted_tables if t.name in off]
    if todo:
        run_script(";\n".join(f'ALTER TABLE "{name}" ENABLE ROW LEVEL SECURITY' for name in todo))


# Columns added to tables that already existed, which create_all doesn't do: (table, column) -> definition.
ADDED_COLUMNS = {
    ("people", "details_hidden"): "boolean NOT NULL DEFAULT false",
}


def _add_missing_columns() -> None:
    """Add any of ADDED_COLUMNS a table doesn't have yet, once. Only when missing, for the reason above; and with
    a short lock timeout, so a busy table makes this start fail (and the running version carry on) rather than
    hold up the live site."""
    with engine.connect() as conn:
        have = {(t, c) for t, c in conn.execute(text(
            "SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = :s"),
            {"s": schema})}
    todo = [(t, c, d) for (t, c), d in ADDED_COLUMNS.items() if (t, c) not in have]
    if todo:
        run_script("SET LOCAL lock_timeout = '10s';\n" + ";\n".join(
            f'ALTER TABLE "{t}" ADD COLUMN IF NOT EXISTS "{c}" {d}' for t, c, d in todo))


def run_script(sql: str, on: Engine | None = None) -> None:
    """Several statements, sent together in one round trip and one transaction (no parameters, so psycopg
    sends them as one simple query). For setup only: nothing typed by a visitor ever goes in here."""
    with (on or engine).connect() as conn:
        raw = conn.connection.dbapi_connection
        with raw.cursor() as cur:
            cur.execute(sql)
        raw.commit()


def _lock_for_writing(db: Session) -> None:
    db.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": _WRITE_LOCK})


def get_db():
    """A read session for one request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_write_db():
    """A session for a request that changes data: it holds the write lock for its transaction."""
    db = SessionLocal()
    try:
        _lock_for_writing(db)
        yield db
    finally:
        db.close()


def write_session() -> Session:
    """The same, for scripts."""
    db = SessionLocal()
    _lock_for_writing(db)
    return db


def ping() -> bool:
    with engine.connect() as conn:
        return conn.execute(text("SELECT 1")).scalar() == 1
