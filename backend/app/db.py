"""SQLite connection, tuned for a website: many readers, occasional writers."""
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


SessionLocal = sessionmaker(autoflush=False, expire_on_commit=False)
engine: Engine | None = None


def configure(path: Path) -> Engine:
    """Point the app at a database file, creating its folder if needed."""
    global engine
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if engine is not None:
        engine.dispose()
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_conn, _record):
        # Let SQLAlchemy, not the driver, decide when transactions start (see _on_begin).
        dbapi_conn.isolation_level = None
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")      # readers never wait for a writer
        cur.execute("PRAGMA synchronous=NORMAL")    # safe with WAL, much faster
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA busy_timeout=15000")    # a second writer waits up to 15 s instead of failing
        cur.close()

    @event.listens_for(engine, "begin")
    def _on_begin(conn):
        # Writes take the write lock up front, so two edits at once queue instead of failing.
        immediate = conn.get_execution_options().get("sqlite_immediate", False)
        conn.exec_driver_sql("BEGIN IMMEDIATE" if immediate else "BEGIN")

    SessionLocal.configure(bind=engine)
    return engine


def init_db() -> None:
    """Create any missing tables, including the full-text search index."""
    from . import models  # noqa: F401  (registers the tables)
    from .search import create_search_index

    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        create_search_index(conn)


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
        db.connection(execution_options={"sqlite_immediate": True})
        yield db
    finally:
        db.close()


def write_session() -> Session:
    """The same, for scripts."""
    db = SessionLocal()
    db.connection(execution_options={"sqlite_immediate": True})
    return db


def ping() -> bool:
    with engine.connect() as conn:
        return conn.execute(text("SELECT 1")).scalar() == 1
