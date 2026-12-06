"""Passwords, sign-in sessions and simple rate limits."""
import base64
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from datetime import timedelta

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import config
from .db import get_db
from .models import AuthSession, User, utcnow

# ---------- passwords (scrypt, from the standard library) ----------

_N, _R, _P = 2 ** 14, 8, 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return "scrypt${}${}${}${}${}".format(_N, _R, _P, base64.b64encode(salt).decode(),
                                          base64.b64encode(digest).decode())


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, digest = stored.split("$")
        expected = base64.b64decode(digest)
        actual = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p),
                                dklen=len(expected))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# A real hash to check against when the email is unknown, so timing doesn't reveal which emails exist.
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def check_login(db: Session, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    ok = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    return user if ok and user and user.is_active else None


# ---------- sessions ----------

def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(db: Session, user: User) -> tuple[str, AuthSession]:
    token = secrets.token_urlsafe(32)
    session = AuthSession(token_hash=_hash_token(token), user_id=user.id,
                          expires_at=utcnow() + timedelta(days=config.SESSION_DAYS))
    db.execute(delete(AuthSession).where(AuthSession.expires_at < utcnow()))
    db.add(session)
    return token, session


def end_session(db: Session, token: str) -> None:
    db.execute(delete(AuthSession).where(AuthSession.token_hash == _hash_token(token)))


_bearer = HTTPBearer(auto_error=False)


def current_token(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    if not creds:
        raise HTTPException(401, "Sign in first", headers={"WWW-Authenticate": "Bearer"})
    return creds.credentials


def current_user(token: str = Depends(current_token), db: Session = Depends(get_db)) -> User:
    session = db.get(AuthSession, _hash_token(token))
    if not session or session.expires_at < utcnow() or not session.user.is_active:
        raise HTTPException(401, "Your session has ended. Sign in again.", headers={"WWW-Authenticate": "Bearer"})
    return session.user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Only admins can do this")
    return user


# ---------- rate limits (in memory: fine for one server process) ----------

class RateLimit:
    def __init__(self, limit: int, seconds: int):
        self.limit, self.seconds = limit, seconds
        self.hits: dict[str, deque] = defaultdict(deque)

    def _trim(self, key: str) -> deque:
        q, cutoff = self.hits[key], time.monotonic() - self.seconds
        while q and q[0] < cutoff:
            q.popleft()
        return q

    def blocked(self, key: str) -> bool:
        return len(self._trim(key)) >= self.limit

    def hit(self, key: str) -> None:
        self._trim(key).append(time.monotonic())

    def reset(self) -> None:
        self.hits.clear()


failed_logins = RateLimit(limit=10, seconds=15 * 60)
submissions = RateLimit(limit=5, seconds=10 * 60)


def client_ip(request: Request) -> str:
    # Behind Cloudflare or a proxy, run uvicorn with --proxy-headers so this is the visitor's address.
    return request.client.host if request.client else "unknown"
