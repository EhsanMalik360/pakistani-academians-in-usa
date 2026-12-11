"""One-time import of the static site's data files (data.js, publications.js, grants.js, supervision.js)
into the database. Profile addresses and the alumni widget's school addresses are kept exactly as they were.

The files hold no emails, by design, so none end up in the database.
"""
import json
from collections import Counter
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from . import search
from .constants import FIELDS, LINK_TYPES, RESEARCH_SITES, ROLES, STATUSES
from .models import (Grant, Institution, PakistanInstitution, Person, PersonPakistanLink, Publication,
                     ResearchProfile, SiteMeta, SlugAlias)
from .text import short_school, slugify, sort_name


def read_js_value(path: Path, name: str):
    """The JSON value assigned to window.<name> in a generated .js file."""
    text = path.read_text(encoding="utf-8")
    start = text.index(f"window.{name}")
    start = text.index("=", start) + 1
    while text[start].isspace():
        start += 1
    value, _ = json.JSONDecoder().raw_decode(text, start)
    return value


def _unique(used: set[str], base: str) -> str:
    """base, or base-2, base-3, ...: the same addresses text.unique_slug gives, worked out here instead of with a
    query per row, since the tables start empty."""
    slug, i = base, 2
    while slug in used:
        slug, i = f"{base}-{i}", i + 1
    used.add(slug)
    return slug


def import_legacy(db: Session, source: Path, replace: bool = False) -> dict:
    source = Path(source)
    if db.scalar(select(func.count(Person.id))):
        if not replace:
            raise SystemExit("The database already has people in it. Pass --replace to wipe them and import again "
                             "(edits made since the last import would be lost).")
        for model in (SlugAlias, ResearchProfile, Grant, Publication, PersonPakistanLink, Person, Institution,
                      PakistanInstitution, SiteMeta):
            db.execute(delete(model))
        db.flush()

    meta = read_js_value(source / "data.js", "DIRECTORY_META")
    people = read_js_value(source / "data.js", "PROFESSORS")
    pubs = read_js_value(source / "publications.js", "PUBLICATIONS")
    grants = read_js_value(source / "grants.js", "GRANTS")
    supervision = read_js_value(source / "supervision.js", "SUPERVISION")
    widget_index = json.loads((source / "widget" / "data" / "index.json").read_text(encoding="utf-8"))

    problems = Counter()
    for p in people:
        for key, allowed in (("c", FIELDS), ("s", STATUSES), ("ro", ROLES), ("l", LINK_TYPES)):
            if p.get(key) not in allowed:
                problems[f"{key}={p.get(key)!r}"] += 1
    if problems:
        print("Values outside the fixed lists (imported anyway):", dict(problems))

    # Institutions abroad.
    institutions: dict[str, Institution] = {}
    used: set[str] = set()
    for p in people:
        if p["u"] not in institutions:
            inst = Institution(name=p["u"], country=p.get("co") or "US", region=p.get("st") or "",
                               slug=_unique(used, slugify(p["u"], 90) or "institution"))
            db.add(inst)
            institutions[p["u"]] = inst
    db.flush()

    # Pakistani institutions: the widget's addresses first, so its links keep working.
    schools: dict[str, PakistanInstitution] = {}
    school_slugs: set[str] = set()
    for row in widget_index:
        inst = PakistanInstitution(name=row["school"], short_name=short_school(row["school"]), slug=row["slug"])
        db.add(inst)
        schools[row["school"]] = inst
        school_slugs.add(row["slug"])

    def school(name: str) -> PakistanInstitution:
        if name not in schools:
            inst = PakistanInstitution(name=name, short_name=short_school(name),
                                       slug=_unique(school_slugs, slugify(short_school(name)) or "school"))
            db.add(inst)
            schools[name] = inst
        return schools[name]

    pub_people, grant_people, sup_people = pubs.get("people", {}), grants.get("people", {}), supervision.get("people", {})
    sup_links = supervision.get("links", {})
    by_slug: dict[str, Person] = {}
    for p in people:
        slug = p["id"]
        person = Person(
            slug=slug, name=p["n"], sort_name=sort_name(p["n"]), title=p.get("t") or "", department=p.get("d") or "",
            field=p.get("c") or "", field_listed=p.get("f") or "", research=p.get("r") or "",
            status=p.get("s") or "active", role=p.get("ro") or "professor", profile_url=p.get("p") or "",
            has_public_email=bool(p.get("m")), institution=institutions[p["u"]], link_type=p.get("l") or "educated",
            connection=p.get("k") or "", evidence_url=p.get("e") or "", evidence_quote=p.get("q") or "",
            supervision=sup_people.get(slug) or None, supervision_url=sup_links.get(slug) or None)
        links = [PersonPakistanLink(institution=school(n), relation="studied", position=i)
                 for i, n in enumerate(dict.fromkeys(p.get("a") or []))]
        links += [PersonPakistanLink(institution=school(n), relation="worked", position=i)
                  for i, n in enumerate(dict.fromkeys(p.get("w") or []))]
        person.pakistan_links = links
        if slug in pub_people:
            entry = pub_people[slug]
            person.openalex_id, person.works_count = entry.get("a"), entry.get("n")
            person.publications = [Publication(title=w.get("t") or "", year=w.get("y"), venue=w.get("v") or "",
                                               url=w.get("u") or "", position=i)
                                   for i, w in enumerate(entry.get("w") or [])]
        person.grants = [Grant(source=g.get("s") or "", title=g.get("t") or "", ends_on=g.get("e") or "",
                               url=g.get("u") or "", position=i)
                         for i, g in enumerate(grant_people.get(slug) or [])]
        db.add(person)
        by_slug[slug] = person
    db.flush()

    aliases = 0
    for old, new in (meta.get("aliases") or {}).items():
        if new in by_slug and old not in by_slug:
            db.add(SlugAlias(old_slug=old, person_id=by_slug[new].id))
            aliases += 1

    for key, value in {
        "updated": meta.get("updated"),
        "universities_checked": meta.get("universitiesChecked"),
        "checked_by_country": meta.get("checked"),
        "excluded_institutional": meta.get("excludedInstitutional"),
        "regions": meta.get("regions"),
        "publications_checked": pubs.get("checked"),
        "grants_checked": grants.get("checked"),
        "supervision_checked": supervision.get("checked"),
    }.items():
        db.merge(SiteMeta(key=key, value=value))
    db.flush()

    indexed = search.rebuild(db)
    return {"people": len(by_slug), "institutions": len(institutions), "pakistan_institutions": len(schools),
            "with_publications": sum(1 for s in by_slug if s in pub_people),
            "with_grants": sum(1 for s in by_slug if grant_people.get(s)),
            "accepting_students": sum(1 for s in by_slug if sup_people.get(s)),
            "aliases": aliases, "indexed": indexed}


def valid_profile(site: str, url: str) -> bool:
    start = RESEARCH_SITES.get(site)
    if not start or not isinstance(url, str) or len(url) > 300 or any(c.isspace() for c in url):
        return False
    if site == "academia":
        return url.startswith("https://") and start in url and url.index(start) < 40
    return url.startswith(start) and len(url) > len(start)


def import_research_links(db: Session, path: Path) -> dict:
    """Replace everyone's research profiles with those in research_links.json (scripts/build_research_links.py).
    People the file doesn't know keep none; addresses that aren't one of the three sites are skipped."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    sources = data.get("sources") or {}
    ids = dict(db.execute(select(Person.slug, Person.id)).all())
    db.execute(delete(ResearchProfile))
    added, unknown, bad = Counter(), [], 0
    for slug, sites in (data.get("people") or {}).items():
        pid = ids.get(slug)
        if pid is None:
            unknown.append(slug)
            continue
        for site, url in sites.items():
            if not valid_profile(site, url):
                bad += 1
                continue
            db.add(ResearchProfile(person_id=pid, site=site, url=url,
                                   source=str((sources.get(slug) or {}).get(site) or "")[:20]))
            added[site] += 1
    db.merge(SiteMeta(key="research_links_checked", value=data.get("checked")))
    db.flush()
    return {"people": len({s for s in data.get("people") or {} if s in ids}), "profiles": dict(added),
            "skipped_not_in_database": unknown, "skipped_bad_address": bad}
