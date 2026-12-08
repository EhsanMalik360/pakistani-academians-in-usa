"""Public, read-only endpoints, plus the suggestion form."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, contains_eager, selectinload

from .. import search, security
from ..constants import COUNTRIES, FIELDS
from ..db import get_db, get_write_db, ping
from ..filters import FACET_COLUMNS, FLAG_CONDITIONS, PeopleFilter, conditions, people_filter
from ..models import (Institution, PakistanInstitution, Person, PersonPakistanLink, SiteMeta, SlugAlias,
                      Submission)
from ..schemas import (InstitutionOut, Page, PakistanInstitutionOut, PersonDetail, PersonSummary, SubmissionAck,
                       SubmissionIn)
from ..services import HAS_GRANTS, HAS_PUBLICATIONS, detail, institution_ref, pakistan_ref, summary

router = APIRouter()

Sort = Literal["relevance", "name", "recent"]


def _pages(total: int, per_page: int) -> int:
    return (total + per_page - 1) // per_page


def query_people(db: Session, f: PeopleFilter, sort: Sort | None, page: int, per_page: int) -> dict:
    """One page of people matching the filters. Used by the public list and the editors' list."""
    total = db.scalar(select(func.count(Person.id)).join(Person.institution).where(*conditions(f)))
    stmt = (select(Person, HAS_GRANTS.label("has_grants"), HAS_PUBLICATIONS.label("has_publications"))
            .join(Person.institution).options(contains_eager(Person.institution)))
    mq = f.match_query
    if mq and sort in (None, "relevance"):
        ranked = search.matches(mq).subquery()
        stmt = (stmt.join(ranked, ranked.c.person_id == Person.id).where(*conditions(f, skip="q"))
                .order_by(ranked.c.rank.desc(), Person.sort_name, Person.id))
    else:
        stmt = stmt.where(*conditions(f))
        # Ties (two people with the same name) go in the order they were added, as they always have.
        stmt = stmt.order_by(*((Person.updated_at.desc(), Person.id) if sort == "recent" else (Person.sort_name, Person.id)))
    rows = db.execute(stmt.limit(per_page).offset((page - 1) * per_page)).all()
    return {"total": total, "page": page, "per_page": per_page, "pages": _pages(total, per_page),
            "items": [summary(p, g, pb) for p, g, pb in rows]}


def load_person(db: Session, slug: str, include_unpublished: bool = False) -> Person | None:
    stmt = (select(Person).where(Person.slug == slug)
            .options(selectinload(Person.publications), selectinload(Person.grants),
                     selectinload(Person.pakistan_links)))
    person = db.scalar(stmt)
    if person and (person.published or include_unpublished):
        return person
    return None


@router.get("/health")
def health():
    return {"ok": ping()}


@router.get("/meta")
def meta(db: Session = Depends(get_db)):
    """Site-wide numbers and the vocabularies the filters use."""
    values = {m.key: m.value for m in db.scalars(select(SiteMeta))}
    published = Person.published.is_(True)
    return {
        "updated": values.get("updated"),
        "universities_checked": values.get("universities_checked"),
        "checked_by_country": values.get("checked_by_country") or {},
        "excluded_institutional": values.get("excluded_institutional"),
        "regions": values.get("regions") or {},
        "countries": COUNTRIES,
        "fields": FIELDS,
        "totals": {
            "people": db.scalar(select(func.count(Person.id)).where(published)),
            "institutions": db.scalar(select(func.count(func.distinct(Person.institution_id))).where(published)),
            "countries": db.scalar(select(func.count(func.distinct(Institution.country)))
                                   .join(Person.institution).where(published)),
        },
    }


@router.get("/people", response_model=Page[PersonSummary])
def list_people(f: PeopleFilter = Depends(people_filter), sort: Sort | None = None,
                page: int = Query(1, ge=1, le=100000), per_page: int = Query(24, ge=1, le=100),
                db: Session = Depends(get_db)):
    """Search and filter the directory. Results are ordered by relevance when there is a search, otherwise by surname."""
    return query_people(db, f, sort, page, per_page)


@router.get("/people/facets")
def people_facets(f: PeopleFilter = Depends(people_filter), db: Session = Depends(get_db)):
    """How many people each filter option would show, given the other filters."""
    def count(*extra, skip=None):
        return db.scalar(select(func.count(Person.id)).join(Person.institution)
                         .where(*conditions(f, skip=skip), *extra))

    out = {"total": count()}
    for name, column in FACET_COLUMNS.items():
        rows = db.execute(select(column, func.count(Person.id)).join(Person.institution)
                          .where(*conditions(f, skip=name)).group_by(column)
                          .order_by(func.count(Person.id).desc())).all()
        out[name] = {k: n for k, n in rows if k}
    for name, cond in FLAG_CONDITIONS.items():
        out[name] = count(cond, skip=name)
    return out


@router.get("/people/{slug}", response_model=PersonDetail)
def get_person(slug: str, request: Request, db: Session = Depends(get_db)):
    """A full profile. An old profile address answers with a permanent redirect to the current one."""
    person = load_person(db, slug)
    if person:
        return detail(person)
    alias = db.get(SlugAlias, slug)
    if alias:
        target = db.get(Person, alias.person_id)
        if target and target.published:
            return RedirectResponse(request.url_for("get_person", slug=target.slug).path, status_code=301)
    raise HTTPException(404, "No one with that profile address")


@router.get("/institutions", response_model=Page[InstitutionOut])
def list_institutions(q: str | None = Query(None, max_length=100), country: list[str] = Query([]),
                      page: int = Query(1, ge=1), per_page: int = Query(50, ge=1, le=200),
                      db: Session = Depends(get_db)):
    """Universities and hospitals abroad with at least one person listed, largest first."""
    people = func.count(Person.id)
    stmt = (select(Institution, people.label("people")).join(Institution.people)
            .where(Person.published.is_(True)).group_by(Institution.id))
    if q:
        stmt = stmt.where(Institution.name.icontains(q.strip(), autoescape=True))
    if country:
        stmt = stmt.where(Institution.country.in_([c.upper() for c in country]))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(stmt.order_by(people.desc(), Institution.name)
                      .limit(per_page).offset((page - 1) * per_page)).all()
    return {"total": total, "page": page, "per_page": per_page, "pages": _pages(total, per_page),
            "items": [{**institution_ref(i), "people": n} for i, n in rows]}


@router.get("/institutions/{slug}", response_model=InstitutionOut)
def get_institution(slug: str, db: Session = Depends(get_db)):
    inst = db.scalar(select(Institution).where(Institution.slug == slug))
    if not inst:
        raise HTTPException(404, "No institution with that address")
    n = db.scalar(select(func.count(Person.id)).where(Person.institution_id == inst.id, Person.published.is_(True)))
    return {**institution_ref(inst), "people": n}


def _pakistan_counts(db: Session, relation: str):
    people = func.count(func.distinct(Person.id))
    return (select(PakistanInstitution, people.label("people"))
            .join(PersonPakistanLink, PersonPakistanLink.institution_id == PakistanInstitution.id)
            .join(Person, Person.id == PersonPakistanLink.person_id)
            .where(Person.published.is_(True), PersonPakistanLink.relation == relation)
            .group_by(PakistanInstitution.id))


@router.get("/pakistan-institutions", response_model=list[PakistanInstitutionOut])
def list_pakistan_institutions(relation: Literal["studied", "worked"] = "studied", db: Session = Depends(get_db)):
    """Schools in Pakistan, with how many alumni (or former staff) are listed. Largest first."""
    rows = db.execute(_pakistan_counts(db, relation).order_by(func.count(func.distinct(Person.id)).desc(),
                                                              PakistanInstitution.name)).all()
    return [{**pakistan_ref(i), "people": n} for i, n in rows]


@router.get("/pakistan-institutions/{slug}")
def get_pakistan_institution(slug: str, db: Session = Depends(get_db)):
    """A Pakistani school and its alumni abroad: what the alumni widget shows."""
    inst = db.scalar(select(PakistanInstitution).where(PakistanInstitution.slug == slug))
    if not inst:
        raise HTTPException(404, "No school with that address")
    rows = db.execute(
        select(Person, HAS_GRANTS, HAS_PUBLICATIONS).join(Person.institution)
        .options(contains_eager(Person.institution))
        .join(PersonPakistanLink, PersonPakistanLink.person_id == Person.id)
        .where(PersonPakistanLink.institution_id == inst.id, PersonPakistanLink.relation == "studied",
               Person.published.is_(True))
        .order_by(Person.sort_name, Person.id)).unique().all()
    countries: dict[str, int] = {}
    for p, *_ in rows:
        countries[p.institution.country] = countries.get(p.institution.country, 0) + 1
    return {"institution": pakistan_ref(inst), "total": len(rows),
            "countries": dict(sorted(countries.items(), key=lambda x: -x[1])),
            "people": [summary(p, g, pb) for p, g, pb in rows]}


@router.post("/submissions", response_model=SubmissionAck, status_code=201)
def submit(body: SubmissionIn, request: Request, db: Session = Depends(get_write_db)):
    """Suggest a new person or a correction. An editor reviews it before anything changes."""
    ip = security.client_ip(request)
    if security.submissions.blocked(db, ip):
        raise HTTPException(429, "Too many suggestions from here. Try again in a few minutes.")
    security.submissions.hit(ip)
    if body.website:  # filled in by a bot: pretend it worked
        return {"id": 0, "status": "pending"}
    person = None
    if body.kind == "correction":
        person = load_person(db, body.person)
        if not person:
            raise HTTPException(404, "No one with that profile address")
    sub = Submission(kind=body.kind, person_id=person.id if person else None, changes=body.changes,
                     message=body.message, contact_name=body.contact_name,
                     contact_email=body.contact_email.lower())
    db.add(sub)
    db.commit()
    return {"id": sub.id, "status": sub.status}
