"""Passwords, sign-in sessions and simple rate limits."""
import base64
import hashlib
import hmac
import secrets
from datetime import timedelta

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from . import config
from .db import SessionLocal, get_db
from .models import AuthSession, RateHit, User, utcnow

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


# ---------- rate limits (in the database, so every copy of the API counts the same attempts) ----------

class RateLimit:
    def __init__(self, bucket: str, limit: int, seconds: int):
        self.bucket, self.limit, self.seconds = bucket, limit, seconds

    def _since(self):
        return utcnow() - timedelta(seconds=self.seconds)

    def blocked(self, db: Session, key: str) -> bool:
        n = db.scalar(select(func.count(RateHit.id)).where(
            RateHit.bucket == self.bucket, RateHit.key == key, RateHit.at >= self._since()))
        return n >= self.limit

    def hit(self, key: str) -> None:
        """Count an attempt. Saved at once, in its own transaction, so it counts even if the request fails."""
        with SessionLocal() as s:
            s.execute(delete(RateHit).where(RateHit.bucket == self.bucket, RateHit.at < self._since()))
            s.add(RateHit(bucket=self.bucket, key=key[:64]))
            s.commit()


failed_logins = RateLimit("login", limit=10, seconds=15 * 60)
submissions = RateLimit("suggest", limit=5, seconds=10 * 60)


def client_ip(request: Request) -> str:
    """The visitor's address. Behind proxies that each add the address they saw to X-Forwarded-For (Cloud Run's
    front end adds one), the trustworthy entry is that many from the end: anything before it the visitor could
    have written themselves."""
    hops = config.PROXY_HOPS
    if hops > 0:
        forwarded = [a.strip() for a in request.headers.get("x-forwarded-for", "").split(",") if a.strip()]
        if len(forwarded) >= hops:
            return forwarded[-hops]
    return request.client.host if request.client else "unknown"
