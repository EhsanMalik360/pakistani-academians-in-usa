import secrets

import pytest
from fastapi.testclient import TestClient

from app import config, db, security
from app.importer import import_legacy
from app.main import create_app
from app.models import User


@pytest.fixture(scope="session")
def seeded_db(tmp_path_factory):
    """A database with the real directory imported once, copied fresh for each test."""
    path = tmp_path_factory.mktemp("seed") / "seed.sqlite3"
    db.configure(path)
    db.init_db()
    with db.write_session() as s:
        import_legacy(s, config.REPO_DIR)
        s.commit()
    db.engine.dispose()
    return path


@pytest.fixture
def client(seeded_db, tmp_path):
    import sqlite3
    path = tmp_path / "test.sqlite3"
    src, dst = sqlite3.connect(seeded_db), sqlite3.connect(path)
    src.backup(dst)
    src.close()
    dst.close()
    security.failed_logins.reset()
    security.submissions.reset()
    with TestClient(create_app(path)) as c:
        yield c
    db.engine.dispose()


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
