"""The website's search, run on the server so the page no longer downloads everyone's full details.

This is the search the page's own script (assets/js/store.js) has always run in the browser, moved here word for
word, so results stay the same:

- every word typed must match the start of a word ("cardio" finds "cardiology"), never the middle ("ai" must not
  find "Hasnain"); words of three letters or fewer must match a whole word, so "AI", "ML" and "UET" mean themselves;
- a word that matches nobody is swapped for the closest word in the directory ("cardiolgy" becomes "cardiology");
- students' names for Pakistani universities ("AKU", "KEMU") find their alumni, and paper titles are searched too;
- a match in the name counts most, then the job title or department, then research, then the university and the
  Pakistani universities attended, and paper titles; all the words together as a phrase count extra;
- among equal matches, people still in post with the most to read about them come first, then by surname.

Everything is built once per change to the data (data_version) and kept in memory.
"""
import re
from dataclasses import dataclass, field
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .constants import COUNTRIES
from .db import data_version
from .models import Person, SiteMeta

STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "Washington, DC", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii",
    "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky",
    "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire",
    "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota",
    "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island",
    "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
    "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}

# Other names students use for Pakistani institutions, so "AKU" or "KEMU" finds their alumni (as in store.js).
SCHOOL_ALIASES = [(re.compile(rx), words) for rx, words in [
    (r"^Aga Khan University", "aku"),
    (r"^University of the Punjab", "pu punjab university"),
    (r"^University of Karachi", "ku karachi university"),
    (r"^Dow Medical", "dmc dow duhs dow university of health sciences"),
    (r"^King Edward Medical", "kemu kemc king edward medical college"),
    (r"^NUST", "national university of sciences and technology"),
    (r"^UET", "university of engineering and technology engineering university"),
    (r"^COMSATS", "ciit cui comsats institute of information technology"),
    (r"^LUMS", "lahore university of management sciences"),
    (r"^Quaid-i-Azam University", "qau quaid e azam quaid-e-azam quaid i azam university"),
    (r"^NED University", "ned uet nedu"),
    (r"^University of Agriculture, Faisalabad", "uaf"),
    (r"^Rawalpindi Medical College", "rmc rmu rawalpindi medical university"),
    (r"^Government College, Lahore", "gcu gc lahore government college university"),
    (r"^University of Health Sciences", "uhs"),
    (r"^FAST-NUCES", "fast nuces national university of computer and emerging sciences"),
    (r"^Allama Iqbal Medical College", "aimc"),
    (r"^International Islamic University", "iiu iiui"),
    (r"^GIK Institute", "giki ghulam ishaq khan institute"),
    (r"^Bahauddin Zakariya", "bzu"),
    (r"^Khyber Medical College", "kmc"),
    (r"^Shifa College", "shifa"),
    (r"^Nishtar", "nmu nishtar medical college"),
    (r"^Sindh Medical College", "smc"),
    (r"^Forman Christian", "fccu fcc forman"),
    (r"^UMT", "university of management and technology"),
    (r"^Mehran UET", "muet mehran university"),
    (r"^Fatima Jinnah Medical", "fjmu fjmc fatima jinnah medical college"),
    (r"^Islamia University of Bahawalpur", "iub"),
    (r"^SZABIST", "shaheed zulfikar ali bhutto institute"),
    (r"^IBA Karachi", "institute of business administration"),
    (r"^PMAS Arid", "uaar arid agriculture university"),
    (r"^Liaquat University of Medical", "lumhs liaquat medical"),
    (r"^Capital University of Science", "cust"),
    (r"^PIEAS", "pakistan institute of engineering and applied sciences"),
    (r"^Allama Iqbal Open University", "aiou"),
    (r"^Government College University, Faisalabad", "gcuf"),
    (r"^Army Medical College", "amc"),
    (r"^Information Technology University", "itu"),
    (r"^National College of Arts", "nca"),
    (r"^Punjab Medical College", "pmc"),
    (r"^University of Central Punjab", "ucp"),
    (r"^Mohammad Ali Jinnah University", "maju"),
    (r"^Institute of Management Sciences", "imsciences"),
    (r"^University of Azad Jammu", "ajku"),
    (r"^PIDE", "pakistan institute of development economics"),
    (r"^Lahore College for Women", "lcwu"),
    (r"^NUML", "national university of modern languages"),
    (r"^Jinnah Medical and Dental", "jmdc"),
]]

# A letter or digit; Python's \w also counts "_", which the page's search never did.
_ALNUM = r"[^\W_]"
_TOKEN = re.compile(r"[^\W_]+")
MAX_WORDS = 12


def school_aliases(schools: list[str]) -> str:
    return " ".join(words for s in schools for rx, words in SCHOOL_ALIASES if rx.search(s))


def last_name(name: str) -> str:
    """The surname to sort by: the last word of the name, leaving out anything in brackets and degrees after a comma
    ("Aamir Cheema, MD" is under C)."""
    parts = re.sub(r"\(.*?\)", "", name).split(",")[0].strip().split()
    return parts[-1].lower() if parts else ""


@lru_cache(maxsize=4096)
def term_rx(w: str) -> re.Pattern:
    return re.compile(f"(?<!{_ALNUM})" + re.escape(w) + (f"(?!{_ALNUM})" if len(w) <= 3 else ""))


def phrase_rx(words: list[str]) -> re.Pattern | None:
    """All the words typed, one after another, for a search of more than one word."""
    if len(words) < 2:
        return None
    return re.compile(f"(?<!{_ALNUM})" + r"\W+".join(re.escape(w) for w in words))


def edit_distance(a: str, b: str, most: int) -> int:
    """Levenshtein distance, giving up (most + 1) as soon as it must be more than `most`."""
    if abs(len(a) - len(b)) > most:
        return most + 1
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i]
        best = i
        ca = a[i - 1]
        for j in range(1, len(b) + 1):
            v = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (0 if ca == b[j - 1] else 1))
            cur.append(v)
            if v < best:
                best = v
        if best > most:
            return most + 1
        prev = cur
    return prev[len(b)]


@dataclass
class Entry:
    id: str
    name: str        # lower case
    research: str    # research area, lower case
    listed: str      # the field as their university lists it, lower case
    job: str         # job title and department, lower case
    university: str  # lower case
    schools: str     # Pakistani institutions attended and their other names, lower case
    papers: list[str]  # paper titles, lower case
    rich: int        # how much there is to read about them: breaks ties between equal matches
    last: str
    hay: str         # everything searchable, lower case


@dataclass
class Corpus:
    version: int
    entries: list[Entry]
    rows: dict[str, dict]  # each person as data.js writes them, plus their papers (pb), PhD note (sv, svUrl), grants (gr)
    checked: dict[str, str] = field(default_factory=dict)  # when papers, PhD notes and grants were last checked
    updated: dict[str, str] = field(default_factory=dict)  # the date each person last changed, for the sitemap
    vocab: dict[str, int] = field(default_factory=dict)  # words of 4+ letters, with how many times each appears

    def search(self, q: str) -> dict:
        typed = list(dict.fromkeys(q.lower().split()))[:MAX_WORDS]
        used = [self.correct(w) for w in typed]
        rxs = [term_rx(w) for w in used]
        hits = [e for e in self.entries if all(rx.search(e.hay) for rx in rxs)]
        if used:
            phrase = phrase_rx(used)
            scores = {e.id: self.score(e, rxs, phrase) for e in hits}
            # Stable: the same score, detail and surname keep the list's order.
            hits.sort(key=lambda e: (-scores[e.id], -e.rich, e.last))
        return {"q": q, "words": used, "corrected": [[a, b] for a, b in zip(typed, used) if a != b],
                "ids": [e.id for e in hits]}

    @staticmethod
    def score(e: Entry, rxs: list[re.Pattern], phrase: re.Pattern | None = None) -> int:
        s = 0
        for rx in rxs:
            if rx.search(e.name):
                s += 12
            if rx.search(e.job):  # "Professor of Cardiology", "Department of Economics"
                s += 7
            m = rx.search(e.research)
            if m:
                s += 6 + (m.start() < 60)  # named first: their main subject
            elif rx.search(e.listed):
                s += 4
            if rx.search(e.university):
                s += 3
            if rx.search(e.schools):
                s += 3
            s += min(sum(1 for t in e.papers if rx.search(t)), 3)
        if phrase and any(phrase.search(x) for x in (e.name, e.job, e.research, e.listed, e.university, e.schools)):
            s += 6  # "machine learning" together, not "learning" in one place and "machine" in another
        return s

    def similar(self, pid: str) -> list[str]:
        """Up to four people worth a look next to this one: the same Pakistani university, field, place or
        research words (as the profile panel has always chosen them)."""
        p = self.rows.get(pid)
        if not p or p.get("hd"):
            return []
        words = lambda r: re.findall(r"[a-z]{5,}", (r or "").lower())
        rw = set(words(p.get("r")))
        a, scored = set(p.get("a") or []), []
        for e in self.entries:
            if e.id == pid:
                continue
            x = self.rows[e.id]
            if x.get("hd"):
                continue
            s = 0
            if any(s_ in a for s_ in x.get("a") or []):
                s += 3
            if x.get("c") == p.get("c"):
                s += 2
            if x.get("st") and x.get("st") == p.get("st"):
                s += 1
            if x.get("co") == p.get("co"):
                s += 1
            s += min(3, sum(1 for w in words(x.get("r")) if w in rw))
            if s >= 4:
                scored.append((s, e.id))
        scored.sort(key=lambda t: -t[0])
        return [i for _, i in scored[:4]]

    def correct(self, w: str) -> str:
        """A word that matches nobody, swapped for the closest word in the directory."""
        if len(w) < 4 or any(ch.isdigit() for ch in w):
            return w
        rx = term_rx(w)
        if any(rx.search(e.hay) for e in self.entries):
            return w
        most = 2 if len(w) >= 8 else 1
        best, best_d, best_n = None, most + 1, 0
        for t, n in self.vocab.items():
            d = edit_distance(w, t, most)
            if d < best_d or (d == best_d and d <= most and n > best_n):
                best, best_d, best_n = t, d, n
        return best or w


def _entry(row: dict, regions: dict[str, str], papers: list[str]) -> Entry:
    """One person as the page's script built them: the same fields, in the same order."""
    a, w = row.get("a") or [], row.get("w") or []
    co, st = row.get("co") or "US", row.get("st") or ""
    aliases = school_aliases(a)
    parts = [row.get("n"), row.get("u"), row.get("d"), row.get("t"), row.get("r"), row.get("f"), row.get("k"),
             " ".join(a), " ".join(w), regions.get(st, ""), COUNTRIES.get(co, ""),
             "uk britain england" if co == "GB" else "", aliases]
    hay = " ".join(p or "" for p in parts).lower()
    if papers:
        hay += " " + " ".join(papers).lower()
    rich = ((row.get("s") == "active") * 2 + bool(row.get("r")) + bool(papers) + bool(row.get("t"))
            + bool(row.get("sv")) + bool(row.get("gr")))
    return Entry(id=row["id"], name=(row.get("n") or "").lower(), research=(row.get("r") or "").lower(),
                 listed=(row.get("f") or "").lower(), job=f"{row.get('t') or ''} {row.get('d') or ''}".lower(),
                 university=(row.get("u") or "").lower(), schools=(" ".join(a) + " " + aliases).lower(),
                 papers=[t.lower() for t in papers], rich=rich, last=last_name(row.get("n") or ""), hay=hay)


def build(db: Session) -> Corpus:
    from .routers.site import _compact  # the row format data.js has always used

    # Read before the data: a change made while this builds then shows as newer, and the next request builds again.
    version = data_version(db)
    regions = dict(STATE_NAMES)
    meta = db.scalar(select(SiteMeta).where(SiteMeta.key == "regions"))
    regions.update((meta.value if meta else None) or {})
    meta_values = {m.key: m.value for m in db.scalars(select(SiteMeta))}
    checked = {k: meta_values.get(f"{k}_checked") or "" for k in ("publications", "supervision", "grants")}
    people = db.scalars(select(Person).where(Person.published.is_(True))
                        .options(selectinload(Person.pakistan_links), selectinload(Person.publications),
                                 selectinload(Person.grants), selectinload(Person.research_profiles))
                        .order_by(Person.sort_name, Person.id)).unique().all()
    rows, entries, updated = {}, [], {}
    for p in people:
        row = _compact(p)
        shown = not p.details_hidden  # hidden: name, university, field and profile link only
        row["pb"] = ({"a": p.openalex_id, "n": p.works_count,
                      "w": [{"t": w.title, "y": w.year, "v": w.venue, "u": w.url} for w in p.publications]}
                     if shown and (p.publications or p.openalex_id) else None)
        row["sv"], row["svUrl"] = (p.supervision or "", p.supervision_url or "") if shown else ("", "")
        row["gr"] = [{"s": g.source, "t": g.title, "e": g.ends_on, "u": g.url} for g in p.grants] if shown else []
        row["rp"] = {r.site: r.url for r in p.research_profiles} if shown else {}
        rows[row["id"]] = row
        updated[row["id"]] = p.updated_at.date().isoformat() if p.updated_at else ""
        entries.append(_entry(row, regions, [w.title for w in p.publications] if shown else []))
    # The page's list order: surname, then full name.
    entries.sort(key=lambda e: (e.last, e.name))
    vocab: dict[str, int] = {}
    for e in entries:
        for t in _TOKEN.findall(e.hay):
            if len(t) >= 4:
                vocab[t] = vocab.get(t, 0) + 1
    return Corpus(version=version, entries=entries, rows=rows, vocab=vocab, checked=checked,
                  updated=updated)


_corpus: Corpus | None = None
_results: dict[tuple[int, str], dict] = {}


def clear_cache() -> None:
    global _corpus
    _corpus = None
    _results.clear()


def corpus(db: Session) -> Corpus:
    global _corpus
    version = data_version(db)
    if _corpus is None or _corpus.version != version:
        _corpus = build(db)
        _results.clear()
    return _corpus


def search(db: Session, q: str) -> dict:
    c = corpus(db)
    key = (c.version, q.strip().lower())
    hit = _results.get(key)
    if hit is None:
        hit = c.search(q)
        if len(_results) > 2000:
            _results.clear()
        _results[key] = hit
    return hit
