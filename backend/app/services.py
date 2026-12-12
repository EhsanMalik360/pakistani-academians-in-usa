"""Creating, changing and describing people. Routers and the importer both go through here."""
from fastapi import HTTPException
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from . import search
from .models import (ChangeLog, Grant, Institution, PakistanInstitution, Person, PersonPakistanLink,
                     Publication, User)
from .text import person_slug_base, short_school, slugify, sort_name, unique_slug

# Fields copied straight from the request onto the person.
PLAIN_FIELDS = ["name", "title", "department", "field", "field_listed", "research", "status", "role",
                "profile_url", "has_public_email", "link_type", "connection", "evidence_url",
                "evidence_quote", "supervision", "supervision_url", "published", "details_hidden"]


# ---------- institutions ----------

def get_or_create_institution(db: Session, name: str, country: str | None, region: str | None) -> Institution:
    inst = db.scalar(select(Institution).where(Institution.name == name))
    if inst:
        return inst
    if not country:
        raise HTTPException(422, f"'{name}' is a new institution: give its country as well")
    inst = Institution(name=name, country=country, region=region or "",
                       slug=unique_slug(db, Institution.slug, slugify(name, 90) or "institution"))
    db.add(inst)
    db.flush()
    return inst


def get_or_create_pakistan_institution(db: Session, name: str, slug: str | None = None) -> PakistanInstitution:
    inst = db.scalar(select(PakistanInstitution).where(PakistanInstitution.name == name))
    if inst:
        return inst
    short = short_school(name)
    inst = PakistanInstitution(name=name, short_name=short,
                               slug=slug or unique_slug(db, PakistanInstitution.slug, slugify(short) or "school"))
    db.add(inst)
    db.flush()
    return inst


def _set_pakistan_links(db: Session, person: Person, relation: str, names: list[str]) -> None:
    # Reuse existing rows where possible: deleting and re-adding the same link in one flush would
    # trip the unique constraint.
    others = [l for l in person.pakistan_links if l.relation != relation]
    current = {l.institution.name: l for l in person.pakistan_links if l.relation == relation}
    links = []
    for i, name in enumerate(names):
        link = current.get(name) or PersonPakistanLink(
            institution=get_or_create_pakistan_institution(db, name), relation=relation)
        link.position = i
        links.append(link)
    person.pakistan_links = others + links


# ---------- people ----------

def snapshot(p: Person) -> dict:
    """The editable state of a person, for the change log."""
    data = {k: getattr(p, k) for k in PLAIN_FIELDS}
    data.update(slug=p.slug, institution=p.institution.name if p.institution else None,
                studied_at=[l.institution.name for l in p.pakistan_links if l.relation == "studied"],
                worked_at=[l.institution.name for l in p.pakistan_links if l.relation == "worked"])
    return data


def _log(db, person, action, before, after, user: User | None, submission_id=None):
    db.add(ChangeLog(person_id=person.id if action != "delete" else None, person_slug=person.slug,
                     user_id=user.id if user else None, submission_id=submission_id,
                     action=action, before=before, after=after))


def create_person(db: Session, data: dict, user: User | None = None, submission_id: int | None = None,
                  slug: str | None = None) -> Person:
    inst = get_or_create_institution(db, data["institution"], data.get("country"), data.get("region"))
    person = Person(institution=inst, sort_name=sort_name(data["name"]),
                    slug=slug or unique_slug(db, Person.slug, person_slug_base(data["name"], inst.name)))
    for k in PLAIN_FIELDS:
        if data.get(k) is not None:
            setattr(person, k, data[k])
    db.add(person)
    db.flush()
    _set_pakistan_links(db, person, "studied", data.get("studied_at") or [])
    _set_pakistan_links(db, person, "worked", data.get("worked_at") or [])
    db.flush()
    search.index_person(db, person)
    _log(db, person, "create", None, snapshot(person), user, submission_id)
    return person


def update_person(db: Session, person: Person, data: dict, user: User | None = None,
                  submission_id: int | None = None) -> Person:
    before = snapshot(person)
    if "institution" in data:
        person.institution = get_or_create_institution(db, data["institution"], data.get("country"),
                                                       data.get("region"))
    for k in PLAIN_FIELDS:
        if k in data:
            setattr(person, k, data[k])
    if "name" in data:
        person.sort_name = sort_name(person.name)
    if "studied_at" in data:
        _set_pakistan_links(db, person, "studied", data["studied_at"] or [])
    if "worked_at" in data:
        _set_pakistan_links(db, person, "worked", data["worked_at"] or [])
    db.flush()
    after = snapshot(person)
    if after != before:
        search.index_person(db, person)
        changed = {k for k in after if after[k] != before[k]}
        _log(db, person, "update", {k: before[k] for k in changed}, {k: after[k] for k in changed},
             user, submission_id)
    return person


def delete_person(db: Session, person: Person, user: User | None = None) -> None:
    _log(db, person, "delete", snapshot(person), None, user)
    search.unindex_person(db, person.id)
    db.delete(person)
    db.flush()


# ---------- responses ----------

def institution_ref(inst: Institution) -> dict:
    return {"slug": inst.slug, "name": inst.name, "country": inst.country, "region": inst.region,
            "tier": inst.tier}


def pakistan_ref(inst: PakistanInstitution) -> dict:
    return {"slug": inst.slug, "name": inst.name, "short_name": inst.short_name}


HAS_GRANTS = exists().where(Grant.person_id == Person.id)
HAS_PUBLICATIONS = exists().where(Publication.person_id == Person.id)


# What a person who asked to hide their details still shows: name, university (and where it is), field, status,
# role and the faculty profile link. Everything else is blanked in every public output: the API, the site's data
# files, profile pages, cards and the alumni widget. Editors still see it all.
HIDDEN_SUMMARY = {"title": "", "department": "", "field": "", "role": "", "status": "", "link_type": "",
                  "connection": "", "institution": None, "accepting_students": False, "has_grants": False,
                  "has_publications": False}
HIDDEN_DETAIL = {"field_listed": "", "research": "", "evidence_url": "", "evidence_quote": "", "supervision": None,
                 "supervision_url": None, "openalex_id": None, "works_count": None, "studied_at": [],
                 "worked_at": [], "publications": [], "grants": []}


def summary(p: Person, has_grants: bool, has_publications: bool, public: bool = True) -> dict:
    out = {"slug": p.slug, "name": p.name, "title": p.title, "department": p.department, "field": p.field,
           "role": p.role, "status": p.status, "link_type": p.link_type, "connection": p.connection,
           "institution": institution_ref(p.institution), "accepting_students": bool(p.supervision),
           "has_grants": bool(has_grants), "has_publications": bool(has_publications),
           "details_hidden": p.details_hidden}
    if public and p.details_hidden:
        out.update(HIDDEN_SUMMARY)
    return out


def detail(p: Person, public: bool = True) -> dict:
    """Everything about a person. public=False for editors, who see hidden details too."""
    out = summary(p, bool(p.grants), bool(p.publications), public=False)
    out.update(
        field_listed=p.field_listed, research=p.research, profile_url=p.profile_url,
        has_public_email=p.has_public_email, evidence_url=p.evidence_url, evidence_quote=p.evidence_quote,
        supervision=p.supervision, supervision_url=p.supervision_url, openalex_id=p.openalex_id, works_count=p.works_count,
        studied_at=[pakistan_ref(l.institution) for l in p.pakistan_links if l.relation == "studied"],
        worked_at=[pakistan_ref(l.institution) for l in p.pakistan_links if l.relation == "worked"],
        publications=p.publications, grants=p.grants, published=p.published, updated_at=p.updated_at)
    if public and p.details_hidden:
        out.update(HIDDEN_SUMMARY, **HIDDEN_DETAIL)
    return out
