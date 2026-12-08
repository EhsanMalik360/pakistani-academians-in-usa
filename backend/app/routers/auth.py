"""Signing editors in and out."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .. import security
from ..db import get_write_db
from ..models import User
from ..schemas import LoginIn, LoginOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_write_db)):
    ip = security.client_ip(request)
    if security.failed_logins.blocked(db, ip):
        raise HTTPException(429, "Too many failed sign-ins. Try again in 15 minutes.")
    user = security.check_login(db, body.email, body.password)
    if not user:
        security.failed_logins.hit(ip)
        raise HTTPException(401, "Wrong email or password")
    token, session = security.start_session(db, user)
    db.commit()
    return {"token": token, "expires_at": session.expires_at, "user": user}


@router.post("/logout", status_code=204)
def logout(token: str = Depends(security.current_token), db: Session = Depends(get_write_db)):
    security.end_session(db, token)
    db.commit()


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(security.current_user)):
    return user
