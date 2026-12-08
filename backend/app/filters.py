"""Directory filters, shared by the people list and its facet counts."""
from dataclasses import dataclass
from dataclasses import field as dc_field

from fastapi import Query
from sqlalchemy import func, select

from . import search
from .models import Institution, PakistanInstitution, Person, PersonPakistanLink
from .services import HAS_GRANTS, HAS_PUBLICATIONS


@dataclass
class PeopleFilter:
    q: str | None = None
    country: list[str] = dc_field(default_factory=list)
    region: list[str] = dc_field(default_factory=list)
    field: list[str] = dc_field(default_factory=list)
    role: list[str] = dc_field(default_factory=list)
    status: list[str] = dc_field(default_factory=list)
    link: list[str] = dc_field(default_factory=list)
    tier: list[str] = dc_field(default_factory=list)
    institution: str | None = None
    pakistan: str | None = None
    accepting: bool | None = None
    grants: bool | None = None
    publications: bool | None = None
    published: bool | None = True  # editors can ask for hidden people (False) or everyone (None)

    @property
    def match_query(self) -> str | None:
        return search.to_match_query(self.q) if self.q else None


def people_filter(
    q: str | None = Query(None, max_length=200, description="Search names, universities, research and Pakistan links"),
    country: list[str] = Query([], description="Country codes, e.g. US, GB"),
    region: list[str] = Query([], description="US state or region code, e.g. CA, GB-ENG"),
    field_: list[str] = Query([], alias="field"),
    role: list[str] = Query([]),
    status: list[str] = Query([]),
    link: list[str] = Query([], description="born, origin, educated, multiple, worked"),
    tier: list[str] = Query([], description="R1, R2, RCU, ..."),
    institution: str | None = Query(None, description="Institution slug"),
    pakistan: str | None = Query(None, description="Pakistani institution slug"),
    accepting: bool | None = Query(None, description="Only people who say they are accepting PhD students"),
    grants: bool | None = Query(None, description="Only people leading an active grant"),
    publications: bool | None = Query(None, description="Only people with recent publications"),
) -> PeopleFilter:
    return PeopleFilter(q=q, country=[c.upper() for c in country], region=region, field=field_, role=role,
                        status=status, link=link, tier=tier, institution=institution, pakistan=pakistan,
                        accepting=accepting, grants=grants, publications=publications)


def conditions(f: PeopleFilter, skip: str | None = None) -> list:
    """WHERE clauses for a query that already joins Person to Institution. `skip` leaves one filter out,
    so a facet can count what each of its own options would give."""
    c = []
    if f.published is not None:
        c.append(Person.published.is_(f.published))
    if skip != "q" and f.q:
        mq = f.match_query
        if mq is None:
            c.append(Person.id.is_(None))  # only punctuation typed: nothing matches
        else:
            c.append(Person.id.in_(select(search.matches(mq).subquery().c.person_id)))
    for name, column in (("country", Institution.country), ("region", Institution.region),
                         ("field", Person.field), ("role", Person.role), ("status", Person.status),
                         ("link", Person.link_type), ("tier", Institution.tier)):
        values = getattr(f, name)
        if values and skip != name:
            c.append(column.in_(values))
    if f.institution:
        c.append(Institution.slug == f.institution)
    if f.pakistan:
        c.append(Person.id.in_(select(PersonPakistanLink.person_id).join(PakistanInstitution)
                               .where(PakistanInstitution.slug == f.pakistan)))
    for name, cond in (("accepting", func.coalesce(Person.supervision, "") != ""),
                       ("grants", HAS_GRANTS), ("publications", HAS_PUBLICATIONS)):
        value = getattr(f, name)
        if value is not None and skip != name:
            c.append(cond if value else ~cond)
    return c


FACET_COLUMNS = {"country": Institution.country, "region": Institution.region, "field": Person.field,
                 "role": Person.role, "status": Person.status, "link": Person.link_type, "tier": Institution.tier}
FLAG_CONDITIONS = {"accepting": func.coalesce(Person.supervision, "") != "",
                   "grants": HAS_GRANTS, "publications": HAS_PUBLICATIONS}
