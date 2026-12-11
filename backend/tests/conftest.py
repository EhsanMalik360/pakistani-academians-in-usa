"""Tests run against a real Postgres: HUMWATAN_TEST_DATABASE_URL, or else HUMWATAN_DATABASE_URL (a development
Supabase project, never the live one).

The real directory is imported once into a schema of its own, hwtest_seed_<fingerprint>, and kept for the next
run: it is only imported again when the data files or the code that shapes the tables change. Each test gets a fresh
copy of it in a schema named hwtest_<random>, made on the server in one round trip and dropped afterwards. The
database's own tables (schema humwatan) are never touched."""
import hashlib
import os
import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.dialects.postgresql.psycopg import dialect as pg_dialect
from psycopg import OperationalError
from sqlalchemy.schema import CreateIndex, CreateTable

from app import config, db, security
from app.importer import import_legacy
from app.main import create_app
from app.models import User

TEST_URL = os.environ.get("HUMWATAN_TEST_DATABASE_URL") or config.DATABASE_URL
APP_DIR = config.BACKEND_DIR / "app"


def _copy_script() -> str:
    """Tables and indexes as the app defines them, then the rows from the seed, then the id counters.
    {seed} is filled in later."""
    dialect = pg_dialect()
    tables = db.Base.metadata.sorted_tables
    ddl = [str(CreateTable(t).compile(dialect=dialect)) for t in tables]
    ddl += [str(CreateIndex(i).compile(dialect=dialect)) for t in tables for i in t.indexes]
    copy = [f'INSERT INTO "{t.name}" SELECT * FROM "{{seed}}"."{t.name}"' for t in tables]
    counters = [f"SELECT setval(pg_get_serial_sequence('{t.name}', 'id'), COALESCE(MAX(id), 0) + 1, false) "
                f'FROM "{t.name}"' for t in tables if "id" in t.c and t.c.id.primary_key]
    return ";\n".join(ddl + copy + counters)


def _fingerprint(script: str) -> str:
    h = hashlib.sha256(script.encode())
    for f in ["data.js", "publications.js", "grants.js", "supervision.js", "widget/data/index.json"]:
        h.update((config.REPO_DIR / f).read_bytes())
    for f in ["importer.py", "search.py", "services.py", "text.py"]:
        h.update((APP_DIR / f).read_bytes())
    return h.hexdigest()[:10]


@pytest.fixture(scope="session")
def seed_schema():
    if not TEST_URL:
        pytest.skip("Set HUMWATAN_TEST_DATABASE_URL (or HUMWATAN_DATABASE_URL in .env) to run the tests")
    from app import models  # noqa: F401  (registers the tables)

    script = _copy_script()
    seed = f"hwtest_seed_{_fingerprint(script)}"
    engine = create_engine(db._sqlalchemy_url(TEST_URL))
    with engine.connect() as conn:
        schemas = [n for (n,) in conn.execute(text(
            "SELECT nspname FROM pg_namespace WHERE nspname LIKE 'hwtest\\_%'"))]
    stale = [n for n in schemas if n != seed]  # interrupted runs, and seeds of older data or code
    for n in stale:
        # A schema still in use waits for a later run: another run going now, or a connection that the
        # database's pooler hasn't let go of after a run was stopped halfway (it can hold a lock for a while).
        try:
            db.run_script(f'SET LOCAL lock_timeout = \'5s\';\nDROP SCHEMA "{n}" CASCADE', on=engine)
        except OperationalError:
            pass

    if seed not in schemas:
        db.configure(TEST_URL, seed)
        try:
            db.init_db()
            with db.write_session() as s:
                import_legacy(s, config.REPO_DIR)
                s.commit()
        except BaseException:
            db.run_script(f'DROP SCHEMA IF EXISTS "{seed}" CASCADE', on=engine)
            raise
        finally:
            db.engine.dispose()

    body = script.replace("{seed}", seed)
    yield engine, lambda name: f'CREATE SCHEMA "{name}";\nSET LOCAL search_path TO "{name}";\n{body}'
    engine.dispose()


@pytest.fixture
def client(seed_schema):
    engine, script = seed_schema
    name = f"hwtest_{secrets.token_hex(4)}"
    db.run_script(script(name), on=engine)
    try:
        with TestClient(create_app(TEST_URL, name)) as c:
            yield c
    finally:
        db.engine.dispose()
        db.run_script(f'DROP SCHEMA IF EXISTS "{name}" CASCADE', on=engine)


def _make_user(role: str) -> tuple[str, str]:
    email, password = f"{role}-{secrets.token_hex(3)}@example.org", secrets.token_urlsafe(16)
    with db.write_session() as s:
        s.add(User(email=email, name=role.title(), role=role, password_hash=security.hash_password(password)))
        s.commit()
    return email, password


def _login(client, role):
    email, password = _make_user(role)
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture
def editor(client):
    return _login(client, "editor")


@pytest.fixture
def admin(client):
    return _login(client, "admin")
