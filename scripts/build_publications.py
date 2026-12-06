"""Record each person's latest publications, from OpenAlex (the free, open catalogue of research papers).

A person gets publications only when all of these hold, so we would rather show nothing than someone else's work:
  1. OpenAlex knows their university, and has an author with their name who has been affiliated with it in
     the last 6 years (first name may be an initial: "M. Khan");
  2. there is one such author, or one clearly bigger than the rest (OpenAlex sometimes splits a person in two);
  3. that author's research topics fit what we list them as researching: a quarter of their work is on topics
     sharing words with our research field and job title, or half of it is in a field that fits our broad area;
  4. the papers shown list BOTH this author and this university, so a profile merged with a namesake
     elsewhere can't leak the namesake's papers.
Writes publications.js:

    window.PUBLICATIONS = {"checked": "2026-12-05", "people": {"<id>": {"a": "<OpenAlex author id>",
                           "n": <works count>, "w": [{"t": "<title>", "y": 2026, "v": "<journal>", "u": "<link>"}]}}};

Needs a free OpenAlex API key (https://openalex.org/settings/api-key), in the OPENALEX_API_KEY environment
variable or the file ~/.openalex_key. Never commit it. One run costs about $0.30 of the key's $1/day.

Usage:
    python scripts/build_publications.py                # writes publications.js and restamps it in index.html
    python scripts/build_publications.py --sample 100   # a fixed sample, printed for checking; writes nothing
"""
import hashlib
import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_grants import CTX, INDEX, ROOT, load_people, org_match, org_tokens, same_person, split_name  # noqa: E402

OUT = ROOT / "publications.js"
API = "https://api.openalex.org"
TODAY = date.today()
SHOW = 3
WORKERS = 6
UA = {"User-Agent": "Mozilla/5.0 (compatible; humwatan-directory/1.0; lists public research records)"}
KEY_FILE = Path.home() / ".openalex_key"
KEY = os.environ.get("OPENALEX_API_KEY") or (KEY_FILE.read_text().strip() if KEY_FILE.exists() else "")

# Our broad research areas, and the OpenAlex fields that fit each.
FIELDS = {
    "Medicine and public health": {"Medicine", "Nursing", "Health Professions", "Dentistry", "Neuroscience",
                                   "Immunology and Microbiology", "Biochemistry, Genetics and Molecular Biology",
                                   "Psychology"},
    "Computer science": {"Computer Science", "Mathematics", "Engineering", "Decision Sciences"},
    "Engineering": {"Engineering", "Materials Science", "Chemical Engineering", "Energy", "Computer Science",
                    "Physics and Astronomy", "Mathematics", "Earth and Planetary Sciences", "Environmental Science",
                    "Chemistry"},
    "Natural sciences and mathematics": {"Physics and Astronomy", "Chemistry", "Mathematics", "Materials Science",
                                         "Earth and Planetary Sciences", "Environmental Science",
                                         "Agricultural and Biological Sciences",
                                         "Biochemistry, Genetics and Molecular Biology", "Immunology and Microbiology",
                                         "Neuroscience", "Energy", "Chemical Engineering"},
    "Business and management": {"Business, Management and Accounting", "Economics, Econometrics and Finance",
                                "Decision Sciences"},
    "Economics and finance": {"Economics, Econometrics and Finance", "Business, Management and Accounting",
                              "Decision Sciences"},
    "Humanities and social sciences": {"Arts and Humanities", "Social Sciences", "Psychology"},
    "Education": {"Social Sciences", "Psychology"},
    "Law": {"Social Sciences", "Arts and Humanities"},
}
# Words too common in research topics to say two people work on the same thing.
GENERIC = set("""
advanced analysis analyses analytics application applications approach approaches area areas aspects assessment
based care case clinical current design development different diseases disease education effects engineering
environment evaluation factors health human impact improved innovative interdisciplinary international issues
management medical medicine method methods model modeling modelling models multiple new novel optimization
outcomes practice practices professor associate assistant lecturer senior reader chair director emeritus visiting
adjunct principal research researcher fellow department faculty school college university institute centre center
studies study system systems technique techniques technologies technology theory therapy treatment treatments use
using various sciences science social applied general global public policy policies quality role learning program
""".split())
COUNTRY_HINT = {"US": "USA", "GB": "United Kingdom", "CA": "Canada", "AU": "Australia", "DE": "Germany",
                "KR": "South Korea"}
ALIASES = {"ut southwestern": "University of Texas Southwestern Medical Center",
           "weill": "Weill Cornell Medicine", "fredonia": "State University of New York at Fredonia",
           "kit": "Karlsruhe Institute of Technology"}


class Budget(Exception):
    """The key's daily budget is spent."""


_pace = threading.Lock()
_last = [0.0]


def get(path):
    url = API + path + ("&" if "?" in path else "?") + urllib.parse.urlencode({"api_key": KEY})
    for i in range(4):
        with _pace:  # at most ~8 requests a second in all, well inside OpenAlex's limit
            wait = _last[0] + 0.125 - time.time()
            if wait > 0:
                time.sleep(wait)
            _last[0] = time.time()
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=40, context=CTX) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace").lower()
            if e.code == 429 and "budget" in body:
                raise Budget() from None
            if e.code == 404:
                return {}
            err = f"HTTP {e.code}"
        except Exception as e:  # noqa: BLE001
            err = type(e).__name__
        if i == 3:
            return {"_error": err}  # never the URL: it carries the key
        time.sleep(2 + 4 * i)


# ---- Institutions -----------------------------------------------------------------------------------------

_inst, _inst_lock = {}, threading.Lock()


def queries(name):
    name = re.sub(r"\s*\(.*?\)", "", name).strip()
    out = [name, re.sub(r"\s+[A-Z]{2,5}$", "", name)]
    low = name.lower()
    out += [v for k, v in ALIASES.items() if v and re.search(rf"\b{k}\b", low)]
    out.append(re.sub(r"(?i)universitaet", "Universität", name))
    return list(dict.fromkeys(q for q in out if q))


def institution(name, co):
    with _inst_lock:
        if name in _inst:
            return _inst[name]
    found = None
    for q in queries(name):
        for x in get("/autocomplete/institutions?q=" + urllib.parse.quote(q)).get("results") or []:
            hint_ok = COUNTRY_HINT.get(co, "") in (x.get("hint") or "")
            ours, theirs = org_tokens(q), org_tokens(x["display_name"])
            if org_match(q, x["display_name"]) or (hint_ok and ours and ours <= theirs):
                found = x["id"].rsplit("/", 1)[-1]
                break
        if found:
            break
    with _inst_lock:
        _inst[name] = found
    return found


# ---- Authors ----------------------------------------------------------------------------------------------

def stems(text):
    out = set()
    for w in re.findall(r"[a-z0-9]+", (text or "").lower().replace("-", "")):
        if w in GENERIC or (len(w) < 4 and not re.fullmatch(r"\dg|ai|iot|hiv|ml", w)):
            continue
        w = re.sub(r"(ations|ation|ings|ing|ists|ist|ies|ers|er|ics|ic|al|es|s|y)$", "", w)
        if len(w) >= 3 and w not in GENERIC:
            out.add(w[:6])
    return out


def fits(author, p):
    """Share of the author's work on topics like ours (by words), and in fields like ours."""
    topics = (author.get("topics") or [])[:12]
    total = sum(t["count"] for t in topics)
    if not total:
        return 0.0, 0.0
    ours = stems(" ".join(str(p.get(k) or "") for k in ("r", "f", "t", "d")))
    by_words = sum(t["count"] for t in topics
                   if ours & stems(f"{t['display_name']} {t['subfield']['display_name']}")) / total
    fields = FIELDS.get(p.get("c"), set())
    by_field = sum(t["count"] for t in topics if t["field"]["display_name"] in fields) / total
    return round(by_words, 2), round(by_field, 2)


def recently_at(author, iid):
    for af in author.get("affiliations") or []:
        inst = af.get("institution") or {}
        ids = {inst.get("id", "").rsplit("/", 1)[-1]} | {x.rsplit("/", 1)[-1] for x in inst.get("lineage") or []}
        if iid in ids and max(af.get("years") or [0]) >= TODAY.year - 6:
            return True
    return False


def find_author(p):
    first, last = split_name(p["n"])
    if not first:
        return {"status": "bad-name"}
    iid = institution(p["u"], p.get("co") or "US")
    if not iid:
        return {"status": "no-institution"}
    cands = []
    for q in dict.fromkeys([p["n"], f"{first} {last}"]):
        d = get(f"/autocomplete/authors?q={urllib.parse.quote(q)}&filter=affiliations.institution.id:{iid}")
        cands = [c for c in d.get("results") or []
                 if (lambda f, l: bool(f) and same_person(first, last, f, l))(*split_name(c["display_name"] or ""))]
        if cands:
            break
    if not cands:
        return {"status": "no-author", "inst": iid}
    authors = []
    for c in cands[:4]:
        a = get("/authors/" + c["id"].rsplit("/", 1)[-1] + "?select=id,display_name,works_count,topics,affiliations")
        if a.get("id") and recently_at(a, iid):
            authors.append(a)
    if not authors:
        return {"status": "not-recent", "inst": iid}
    authors.sort(key=lambda a: -a["works_count"])
    top = authors[0]
    if len(authors) > 1 and authors[1]["works_count"] >= max(5, top["works_count"] * 0.5):
        return {"status": "ambiguous", "inst": iid}
    by_words, by_field = fits(top, p)
    out = {"inst": iid, "a": top["id"].rsplit("/", 1)[-1], "n": top["works_count"], "fit": (by_words, by_field),
           "topics": [f"{t['display_name']} [{t['field']['display_name']}]" for t in (top.get("topics") or [])[:3]]}
    ok = by_words >= 0.25 or by_field >= 0.5
    return {"status": "matched" if ok else "other-field", **out}


def latest_works(m):
    d = get(f"/works?per-page=8&sort=publication_date:desc"
            f"&select=id,display_name,publication_year,primary_location,doi,type"
            f"&filter=author.id:{m['a']},authorships.institutions.lineage:{m['inst']},type:article|review|book-chapter|book|preprint")
    works, seen = [], set()
    for w in d.get("results") or []:
        title = re.sub(r"<[^>]+>", "", w.get("display_name") or "").strip()
        key = re.sub(r"[^a-z0-9]", "", title.lower())
        if not title or key in seen or w.get("publication_year", 0) > TODAY.year + 1:
            continue
        seen.add(key)
        source = (w.get("primary_location") or {}).get("source") or {}
        works.append({"t": title, "y": w.get("publication_year"), "v": source.get("display_name") or "",
                      "u": next((u for u in (w.get("doi"), w.get("id")) if (u or "").startswith("https://")), "")})
        if len(works) == SHOW:
            break
    return works


def lookup(p):
    m = find_author(p)
    if m["status"] == "matched":
        m["w"] = latest_works(m)
        if not m["w"]:
            m["status"] = "no-works-here"
    return m


# ---- Run --------------------------------------------------------------------------------------------------

def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not KEY:
        sys.exit("No OpenAlex API key: set OPENALEX_API_KEY or put it in ~/.openalex_key")
    people = load_people()
    sample = "--sample" in sys.argv
    if sample:
        n = int(sys.argv[sys.argv.index("--sample") + 1])
        rng = random.Random(11)
        share = {"US": 50, "GB": 25, "CA": 10, "AU": 6, "DE": 6, "KR": 3}
        people = [p for co, k in share.items()
                  for p in rng.sample([x for x in people if (x.get("co") or "US") == co], k * n // 100)]
    print(f"Looking up {len(people)} people in OpenAlex…", flush=True)

    results, stop = {}, threading.Event()

    def one(p):
        if stop.is_set():
            return p, {"status": "skipped"}
        try:
            return p, lookup(p)
        except Budget:
            stop.set()
            return p, {"status": "skipped"}

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for i, (p, r) in enumerate(pool.map(one, people), 1):
            results[p["id"]] = r
            if sample:
                w = (r.get("w") or [{}])[0]
                print(f"{r['status']:13} {str(r.get('fit') or ''):12} {p['n'][:24]:24} | {(p.get('r') or '')[:38]:38}"
                      f" | {'; '.join(r.get('topics') or [])[:70]}" + (f"\n{'':52}latest: {w.get('y')} {w.get('t', '')[:80]}" if w else ""),
                      flush=True)
            elif i % 250 == 0:
                print(f"  {i}/{len(people)}", flush=True)
    print(Counter(r["status"] for r in results.values()))
    if stop.is_set():
        print("Stopped early: the OpenAlex key's daily budget is spent. Run again tomorrow.")
    if sample or stop.is_set():
        return

    payload = {"checked": TODAY.isoformat(), "people": {
        pid: {"a": r["a"], "n": r["n"], "w": r["w"]} for pid, r in sorted(results.items()) if r["status"] == "matched"}}
    OUT.write_text(
        "// Latest publications, from OpenAlex (openalex.org), matched by name, university and research field.\n"
        "// Generated by scripts/build_publications.py; rerun it to refresh.\n"
        f"window.PUBLICATIONS = {json.dumps(payload, ensure_ascii=False)};\n"
        # Loaded with async, after the page is up (it's large); this tells the page it has arrived.
        'window.dispatchEvent(new Event("humwatan:publications"));\n',
        encoding="utf-8", newline="\n",
    )
    stamp = hashlib.md5(json.dumps(payload).encode()).hexdigest()[:8]
    idx = INDEX.read_text(encoding="utf-8")
    tag = f'<script src="publications.js?v={stamp}" async></script>'
    if "publications.js?v=" in idx:
        idx = re.sub(r'<script src="publications\.js\?v=[0-9a-f]+"( async)?></script>', tag, idx)
    else:
        idx = re.sub(r'(<script src="grants\.js\?v=[0-9a-f]+"></script>)', lambda m: m.group(1) + "\n" + tag, idx)
    INDEX.write_text(idx, encoding="utf-8", newline="\n")
    by_co = Counter((p.get("co") or "US") for p in people if p["id"] in payload["people"])
    print(f"Publications for {len(payload['people'])} of {len(people)} people  {dict(by_co)}")


if __name__ == "__main__":
    main()
