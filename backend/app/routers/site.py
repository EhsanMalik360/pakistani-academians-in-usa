"""The data files the website's scripts load, built from the database in exactly the format the static build
scripts wrote: data.js, publications.js, grants.js, supervision.js and the alumni widget's JSON files.

The frontend serves these at their old addresses (/data.js, /widget/data/<slug>.json, ...), so the page's
scripts don't change at all. Each file is built once per change to the data and kept in memory.
"""
import hashlib
import json
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import site_search
from ..db import data_version, get_db
from ..models import PakistanInstitution, Person, SiteMeta, SlugAlias

router = APIRouter(prefix="/site", tags=["site files"])

DATA_HEADER = (
    "// Student-facing directory data, served by the Hum Watan API from its database.\n"
    "// Fields: n = name, u = university, d = department, t = title, c = field,\n"
    "// r = research area, k = connection to Pakistan (from a public source),\n"
    "// a = Pakistani institutions attended, s = status (active | emeritus | adjunct | visiting),\n"
    "// p = official or public profile link, e = source for the Pakistan connection (optional),\n"
    "// f = field as listed, l = link type (born | origin | educated | multiple | worked), q = quote from the source,\n"
    "// w = Pakistani institutions they worked at (only when l = worked),\n"
    "// co = country (US | GB | CA | DE | AU | KR), st = US state or region code (e.g. CA-ON),\n"
    "// ro = role (professor | lecturer | researcher), m = 1 if the faculty profile publishes an email,\n"
    "// id = stable link id.\n"
    "// No emails here, by design.\n\n"
)

WIDGET_KEEP = ("id", "n", "t", "u", "co", "ro", "s")

_cache: dict[str, tuple[int, bytes, str]] = {}


def clear_cache() -> None:
    _cache.clear()
    site_search.clear_cache()


def _dumps(value, compact=False) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":") if compact else None)


def _people(db: Session, *related) -> list[Person]:
    """Everyone published, in the directory's order (surname first; people with the same name in the order they
    were added), with only the related rows the file needs."""
    return db.scalars(
        select(Person).where(Person.published.is_(True))
        .options(*(selectinload(r) for r in related))
        .order_by(Person.sort_name, Person.id)).unique().all()


def _compact(p: Person) -> dict:
    """One person as data.js has always written them, keys in the same order."""
    studied = [l.institution.name for l in p.pakistan_links if l.relation == "studied"]
    worked = [l.institution.name for l in p.pakistan_links if l.relation == "worked"]
    row = {"n": p.name, "u": p.institution.name, "d": p.department, "t": p.title, "c": p.field, "r": p.research,
           "k": p.connection, "a": studied, "s": p.status, "p": p.profile_url}
    if p.evidence_url:
        row["e"] = p.evidence_url
    if p.link_type == "worked":  # always present for "worked in Pakistan", even when no institution is named
        row["w"] = worked
    row.update(f=p.field_listed, l=p.link_type, q=p.evidence_quote)
    row.update(co=p.institution.country, st=p.institution.region, ro=p.role, m=1 if p.has_public_email else 0,
               id=p.slug)
    if p.details_hidden:  # their name and faculty profile link only (services.HIDDEN_SUMMARY)
        row.update(u="", d="", t="", c="", r="", k="", a=[], s="", f="", l="", q="", co="", st="", ro="", m=0, hd=1)
        row.pop("e", None)
        if "w" in row:
            row["w"] = []
    return row


def _meta(db: Session) -> dict:
    return {m.key: m.value for m in db.scalars(select(SiteMeta))}


def _head(db: Session) -> str:
    """The lines before the people: when the data was checked, and the directory's settings."""
    meta = _meta(db)
    aliases = {a.old_slug: slug for a, slug in db.execute(
        select(SlugAlias, Person.slug).join(Person, Person.id == SlugAlias.person_id)
        .where(Person.published.is_(True)).order_by(SlugAlias.old_slug))}
    directory_meta = {
        "updated": meta.get("updated"),
        "universitiesChecked": meta.get("universities_checked"),
        "checked": meta.get("checked_by_country") or {},
        "excludedInstitutional": meta.get("excluded_institutional"),
        "regions": meta.get("regions") or {},
        "aliases": aliases,
    }
    return (f"window.DIRECTORY_UPDATED = {json.dumps(meta.get('updated'))};\n"
            f"window.DIRECTORY_META = {json.dumps(directory_meta)};\n\n")


def build_data_js(db: Session) -> str:
    lines = ",\n".join(_dumps(_compact(p), compact=True) for p in _people(db, Person.pakistan_links))
    return DATA_HEADER + _head(db) + f"window.PROFESSORS = [\n{lines}\n];\n"


# What the home page needs of everyone: enough to draw the points of light, the maps and the filters and to
# count them, and each card as it first shows (the job title too, so cards never wait for the server). Profile
# links and full profiles load as they are shown, and typed searches run on the server.
SLIM_KEEP = ("n", "u", "t", "c", "a", "s", "w", "l", "co", "st", "ro", "m", "id", "hd")
SLIM_HEADER = (
    "// Everyone in the directory, in brief, served by the Hum Watan API from its database.\n"
    "// Fields as in data.js: n = name, u = university, t = job title, c = field, a = Pakistani institutions attended,\n"
    "// s = status, w = Pakistani institutions they worked at, l = link type, co = country, st = region,\n"
    "// ro = role, m = 1 if the faculty profile publishes an email, id = stable link id.\n"
    "// Searches go to /api/site/search, profile links to /api/site/cards and full profiles to /api/site/person.\n\n"
)


def build_people_js(db: Session) -> str:
    rows = ",\n".join(_dumps({k: v for k, v in _compact(p).items() if k in SLIM_KEEP}, compact=True)
                      for p in _people(db, Person.pakistan_links))
    return (SLIM_HEADER + _head(db) + 'window.DIRECTORY_SEARCH = "/api/site/search";\n\n'
            + f"window.PROFESSORS = [\n{rows}\n];\n")


def build_publications_js(db: Session) -> str:
    people = {}
    for p in _people(db, Person.publications):
        if (p.publications or p.openalex_id) and not p.details_hidden:
            people[p.slug] = {"a": p.openalex_id, "n": p.works_count,
                              "w": [{"t": w.title, "y": w.year, "v": w.venue, "u": w.url} for w in p.publications]}
    payload = {"checked": _meta(db).get("publications_checked") or "", "people": people}
    return ("// Latest publications, from OpenAlex (openalex.org), matched by name, university and research field.\n"
            "// Served by the Hum Watan API from its database.\n"
            f"window.PUBLICATIONS = {_dumps(payload)};\n"
            'window.dispatchEvent(new Event("humwatan:publications"));\n')


def build_grants_js(db: Session) -> str:
    people = {p.slug: [{"s": g.source, "t": g.title, "e": g.ends_on, "u": g.url} for g in p.grants]
              for p in _people(db, Person.grants) if p.grants and not p.details_hidden}
    payload = {"checked": _meta(db).get("grants_checked") or "", "people": people}
    return ("// Who leads an active research grant, from NIH, NSF, UKRI and ARC records.\n"
            "// Served by the Hum Watan API from its database.\n"
            f"window.GRANTS = {_dumps(payload)};\n")


def build_supervision_js(db: Session) -> str:
    people, links = {}, {}
    for p in _people(db):
        if p.supervision and not p.details_hidden:
            people[p.slug] = p.supervision
            if p.supervision_url:
                links[p.slug] = p.supervision_url
    payload = {"checked": _meta(db).get("supervision_checked") or "", "people": people, "links": links}
    return ("// Who says they are accepting PhD students, read from their own university profile.\n"
            "// Served by the Hum Watan API from its database.\n"
            f"window.SUPERVISION = {_dumps(payload)};\n")


def _widget_groups(db: Session) -> list[tuple[PakistanInstitution, list[Person]]]:
    """Each Pakistani school with its alumni, largest first, as scripts/build_widget.py ordered them."""
    groups: dict[int, list[Person]] = {}
    schools: dict[int, PakistanInstitution] = {}
    for p in _people(db, Person.pakistan_links):
        if p.details_hidden:
            continue
        for link in p.pakistan_links:
            if link.relation == "studied":
                schools[link.institution_id] = link.institution
                groups.setdefault(link.institution_id, []).append(p)
    return sorted(((schools[i], g) for i, g in groups.items()), key=lambda x: (-len(x[1]), x[0].name))


def build_widget_index(db: Session) -> str:
    return _dumps([{"school": s.name, "slug": s.slug, "total": len(g)} for s, g in _widget_groups(db)], compact=True)


def build_widget_school(db: Session, slug: str) -> str | None:
    for school, group in _widget_groups(db):
        if school.slug == slug:
            rows = []
            for p in group:
                c = _compact(p)
                rows.append({k: c[k] for k in WIDGET_KEEP})
            countries = [list(x) for x in Counter(p.institution.country for p in group).most_common()]
            return _dumps({"school": school.name, "short": school.short_name, "total": len(group),
                           "countries": countries, "people": rows}, compact=True)
    return None


def _serve(request: Request, db: Session, key: str, build, media_type: str) -> Response:
    version = data_version(db)
    hit = _cache.get(key)
    if not hit or hit[0] != version:
        text = build()
        if text is None:
            raise HTTPException(404, "Not found")
        body = text.encode("utf-8")
        hit = (version, body, '"' + hashlib.sha1(body).hexdigest()[:16] + '"')
        _cache[key] = hit
    _, body, etag = hit
    # Fresh for five minutes; after that a returning visitor's browser shows the copy it has at once and fetches the
    # newer one in the background (for up to a day), rather than making them wait for it.
    headers = {"ETag": etag, "Cache-Control": "public, max-age=300, stale-while-revalidate=86400"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(body, media_type=media_type, headers=headers)


JS = "text/javascript; charset=utf-8"
JSON_TYPE = "application/json; charset=utf-8"


@router.get("/data.js")
def data_js(request: Request, db: Session = Depends(get_db)):
    return _serve(request, db, "data.js", lambda: build_data_js(db), JS)


@router.get("/people.js")
def people_js(request: Request, db: Session = Depends(get_db)):
    return _serve(request, db, "people.js", lambda: build_people_js(db), JS)


CARD_KEEP = ("t", "r", "p")
FIRST_CARDS = 40  # the first cards a search shows, and more: their text comes with the answer


@router.get("/search")
def search(q: str = Query("", max_length=200), db: Session = Depends(get_db)):
    """Everyone matching a search, best first, with the words used (after fixing typos), and the text of the first
    cards (cards: id -> title, research, profile link), so they show without asking again."""
    hit = site_search.search(db, q)
    rows = site_search.corpus(db).rows
    return {**hit, "cards": {i: {k: rows[i].get(k) for k in CARD_KEEP} for i in hit["ids"][:FIRST_CARDS] if i in rows}}


@router.get("/cards")
def cards(id: list[str] = Query([], max_length=100), db: Session = Depends(get_db)):
    """The words a card shows beyond what people.js has: title, research and profile link."""
    rows = site_search.corpus(db).rows
    return {i: {k: rows[i].get(k) for k in CARD_KEEP} for i in id[:100] if i in rows}


@router.get("/person/{name}")
def person(name: str, db: Session = Depends(get_db)):
    """One person in full, for their profile page: as data.js writes them, with their PhD note (sv, svUrl), grants
    (gr), research profiles by site (rp: scholar, researchgate, academia; only those found), up to four similar
    people (sim, in brief) and when each of those was checked."""
    slug = name.removesuffix(".json")
    c = site_search.corpus(db)
    row = c.rows.get(slug)
    if not row:
        alias = db.scalar(select(Person.slug).join(SlugAlias, SlugAlias.person_id == Person.id)
                          .where(SlugAlias.old_slug == slug, Person.published.is_(True)))
        row = c.rows.get(alias) if alias else None
    if not row:
        raise HTTPException(404, "No one with that profile address")
    keep = ("id", "n", "u", "c", "a")
    sim = [{k: c.rows[i].get(k) for k in keep} for i in c.similar(row["id"])]
    regions = _meta(db).get("regions") or {}
    row = {k: v for k, v in row.items() if k != "pb"}  # papers aren't shown on profiles
    return {**row, "sim": sim, "checked": c.checked, "updated": c.updated.get(row["id"], ""),
            "region": site_search.STATE_NAMES.get(row.get("st") or "") or regions.get(row.get("st") or "", "")}


@router.get("/universities.json")
def universities(db: Session = Depends(get_db)):
    """The universities pages: where the people listed teach (abroad: name, country, region, how many people) and the
    Pakistani institutions they studied at (pakistan: name, how many), each in alphabetical order."""
    c = site_search.corpus(db)
    regions = _meta(db).get("regions") or {}
    teach: dict[str, dict] = {}
    studied: Counter = Counter()
    for row in c.rows.values():
        if not row["u"]:
            continue  # they chose to show only their name
        u = teach.setdefault(row["u"], {"co": Counter(), "st": Counter(), "n": 0})
        u["n"] += 1
        u["co"][row.get("co") or ""] += 1
        u["st"][row.get("st") or ""] += 1
        studied.update(set(row.get("a") or []))  # hidden details leave this empty
    abroad = []
    for name, u in teach.items():
        st = u["st"].most_common(1)[0][0]  # a university with campuses in several places: where most of them are
        abroad.append({"name": name, "co": u["co"].most_common(1)[0][0], "n": u["n"],
                       "region": site_search.STATE_NAMES.get(st) or regions.get(st, "")})
    abroad.sort(key=lambda u: u["name"].lower())
    pakistan = sorted(({"name": k, "n": n} for k, n in studied.items() if k), key=lambda u: u["name"].lower())
    return {"abroad": abroad, "pakistan": pakistan, "people": len(c.rows)}


@router.get("/sitemap.json")
def sitemap(db: Session = Depends(get_db)):
    """Every profile page's address and the date it last changed."""
    c = site_search.corpus(db)
    return [{"id": e.id, "updated": c.updated.get(e.id, "")} for e in c.entries]


@router.get("/publications.js")
def publications_js(request: Request, db: Session = Depends(get_db)):
    return _serve(request, db, "publications.js", lambda: build_publications_js(db), JS)


@router.get("/grants.js")
def grants_js(request: Request, db: Session = Depends(get_db)):
    return _serve(request, db, "grants.js", lambda: build_grants_js(db), JS)


@router.get("/supervision.js")
def supervision_js(request: Request, db: Session = Depends(get_db)):
    return _serve(request, db, "supervision.js", lambda: build_supervision_js(db), JS)


@router.get("/widget/index.json")
def widget_index(request: Request, db: Session = Depends(get_db)):
    return _serve(request, db, "widget/index.json", lambda: build_widget_index(db), JSON_TYPE)


@router.get("/widget/{name}")
def widget_school(name: str, request: Request, db: Session = Depends(get_db)):
    if not name.endswith(".json"):
        raise HTTPException(404, "Not found")
    slug = name[:-5]
    return _serve(request, db, f"widget/{slug}", lambda: build_widget_school(db, slug), JSON_TYPE)
