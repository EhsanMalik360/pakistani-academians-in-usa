"""Editing the directory and reviewing suggestions. Every endpoint here needs a signed-in editor."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import search, security
from ..constants import USER_ROLES
from ..db import get_db, get_write_db
from ..filters import PeopleFilter, people_filter
from ..models import ChangeLog, Institution, Person, Submission, User, utcnow
from ..schemas import (ChangeOut, InstitutionOut, InstitutionUpdate, Page, PersonCreate, PersonDetail,
                       PersonSummary, PersonUpdate, ReviewIn, SubmissionOut, UserOut)
from ..services import create_person, delete_person, detail, institution_ref, update_person
from ..text import slugify, unique_slug
from .public import Sort, _pages, load_person, query_people

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(security.current_user)])


def _person_or_404(db: Session, slug: str) -> Person:
    person = load_person(db, slug, include_unpublished=True)
    if not person:
        raise HTTPException(404, "No one with that profile address")
    return person


# ---------- people ----------

@router.get("/people", response_model=Page[PersonSummary])
def list_people(f: PeopleFilter = Depends(people_filter), sort: Sort | None = None,
                published: bool | None = Query(None, description="Only published (true) or hidden (false) people"),
                page: int = Query(1, ge=1), per_page: int = Query(50, ge=1, le=200),
                db: Session = Depends(get_db)):
    f.published = published  # None shows everyone, published or not
    return query_people(db, f, sort, page, per_page)


@router.get("/people/{slug}", response_model=PersonDetail)
def get_person(slug: str, db: Session = Depends(get_db)):
    return detail(_person_or_404(db, slug), public=False)


@router.post("/people", response_model=PersonDetail, status_code=201)
def add_person(body: PersonCreate, user: User = Depends(security.current_user), db: Session = Depends(get_write_db)):
    person = create_person(db, body.model_dump(exclude_unset=True), user)
    db.commit()
    return detail(_person_or_404(db, person.slug), public=False)


@router.patch("/people/{slug}", response_model=PersonDetail)
def edit_person(slug: str, body: PersonUpdate, user: User = Depends(security.current_user),
                db: Session = Depends(get_write_db)):
    person = _person_or_404(db, slug)
    update_person(db, person, body.model_dump(exclude_unset=True), user)
    db.commit()
    return detail(person, public=False)


@router.delete("/people/{slug}", status_code=204)
def remove_person(slug: str, user: User = Depends(security.current_user), db: Session = Depends(get_write_db)):
    """Delete for good. To take someone off the site but keep the record, set published to false instead."""
    delete_person(db, _person_or_404(db, slug), user)
    db.commit()


@router.get("/changes", response_model=Page[ChangeOut])
def list_changes(person: str | None = None, page: int = Query(1, ge=1), per_page: int = Query(50, ge=1, le=200),
                 db: Session = Depends(get_db)):
    stmt = select(ChangeLog)
    if person:
        stmt = stmt.where(ChangeLog.person_slug == person)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(ChangeLog.id.desc()).limit(per_page).offset((page - 1) * per_page)).all()
    return {"total": total, "page": page, "per_page": per_page, "pages": _pages(total, per_page), "items": rows}


# ---------- institutions ----------

@router.patch("/institutions/{slug}", response_model=InstitutionOut)
def edit_institution(slug: str, body: InstitutionUpdate, db: Session = Depends(get_write_db)):
    inst = db.scalar(select(Institution).where(Institution.slug == slug))
    if not inst:
        raise HTTPException(404, "No institution with that address")
    data = body.model_dump(exclude_unset=True)
    renamed = "name" in data and data["name"] != inst.name
    for k, v in data.items():
        setattr(inst, k, v)
    if renamed:
        inst.slug = unique_slug(db, Institution.slug, slugify(inst.name, 90) or "institution", ignore_id=inst.id)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Another institution already has that name") from None
    if renamed:
        for person in inst.people:
            search.index_person(db, person)
    db.commit()
    n = db.scalar(select(func.count(Person.id)).where(Person.institution_id == inst.id, Person.published.is_(True)))
    return {**institution_ref(inst), "people": n}


# ---------- suggestions from the public ----------

def _submission_out(s: Submission) -> dict:
    return {"id": s.id, "kind": s.kind, "person_slug": s.person.slug if s.person else None, "changes": s.changes,
            "message": s.message, "contact_name": s.contact_name, "contact_email": s.contact_email,
            "status": s.status, "review_note": s.review_note, "created_at": s.created_at,
            "reviewed_at": s.reviewed_at}


@router.get("/submissions", response_model=Page[SubmissionOut])
def list_submissions(status: Literal["pending", "approved", "rejected"] | None = "pending",
                     page: int = Query(1, ge=1), per_page: int = Query(50, ge=1, le=200),
                     db: Session = Depends(get_db)):
    stmt = select(Submission)
    if status:
        stmt = stmt.where(Submission.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Submission.id.desc()).limit(per_page).offset((page - 1) * per_page)).all()
    return {"total": total, "page": page, "per_page": per_page, "pages": _pages(total, per_page),
            "items": [_submission_out(s) for s in rows]}


def _pending(db: Session, sid: int) -> Submission:
    sub = db.get(Submission, sid)
    if not sub:
        raise HTTPException(404, "No such suggestion")
    if sub.status != "pending":
        raise HTTPException(409, f"This suggestion was already {sub.status}")
    return sub


@router.get("/submissions/{sid}", response_model=SubmissionOut)
def get_submission(sid: int, db: Session = Depends(get_db)):
    sub = db.get(Submission, sid)
    if not sub:
        raise HTTPException(404, "No such suggestion")
    return _submission_out(sub)


@router.post("/submissions/{sid}/approve", response_model=PersonDetail)
def approve(sid: int, body: ReviewIn, user: User = Depends(security.current_user),
            db: Session = Depends(get_write_db)):
    """Apply the suggestion (or the editor's edited version of it) and mark it approved."""
    sub = _pending(db, sid)
    changes = body.changes if body.changes is not None else sub.changes
    try:
        data = (PersonCreate if sub.kind == "new" else PersonUpdate)(**changes).model_dump(exclude_unset=True)
    except ValidationError as e:
        raise HTTPException(422, e.errors(include_url=False, include_context=False)) from None
    if sub.kind == "new":
        person = create_person(db, data, user, submission_id=sub.id)
    else:
        if not sub.person:
            raise HTTPException(409, "The person this correction is about has been deleted")
        person = update_person(db, sub.person, data, user, submission_id=sub.id)
    sub.person_id, sub.changes = person.id, data
    sub.status, sub.review_note, sub.reviewed_at, sub.reviewer_id = "approved", body.note, utcnow(), user.id
    db.commit()
    return detail(_person_or_404(db, person.slug), public=False)


@router.post("/submissions/{sid}/reject", response_model=SubmissionOut)
def reject(sid: int, body: ReviewIn, user: User = Depends(security.current_user),
           db: Session = Depends(get_write_db)):
    sub = _pending(db, sid)
    sub.status, sub.review_note, sub.reviewed_at, sub.reviewer_id = "rejected", body.note, utcnow(), user.id
    db.commit()
    return _submission_out(sub)


# ---------- editor accounts (admins only) ----------

class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    name: str = Field("", max_length=255)
    role: Literal["admin", "editor"] = "editor"
    password: str = Field(min_length=12, max_length=500)


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str | None = Field(None, max_length=255)
    role: Literal["admin", "editor"] | None = None
    is_active: bool | None = None
    password: str | None = Field(None, min_length=12, max_length=500)


@router.get("/users", response_model=list[UserOut], dependencies=[Depends(security.require_admin)])
def list_users(db: Session = Depends(get_db)):
    return db.scalars(select(User).order_by(User.email)).all()


@router.post("/users", response_model=UserOut, status_code=201, dependencies=[Depends(security.require_admin)])
def add_user(body: UserCreate, db: Session = Depends(get_write_db)):
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "There is already an account with that email")
    user = User(email=email, name=body.name, role=body.role, password_hash=security.hash_password(body.password))
    db.add(user)
    db.commit()
    return user


@router.patch("/users/{uid}", response_model=UserOut, dependencies=[Depends(security.require_admin)])
def edit_user(uid: int, body: UserUpdate, db: Session = Depends(get_write_db)):
    user = db.get(User, uid)
    if not user:
        raise HTTPException(404, "No such account")
    data = body.model_dump(exclude_unset=True)
    if "password" in data:
        user.password_hash = security.hash_password(data.pop("password"))
    for k, v in data.items():
        setattr(user, k, v)
    db.commit()
    return user


assert USER_ROLES == ["admin", "editor"]  # keep the Literal types above in step with constants
