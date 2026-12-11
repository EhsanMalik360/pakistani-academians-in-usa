"""Find each person's Google Scholar, ResearchGate and Academia.edu profiles, from sources that are theirs.

    python scripts/build_research_links.py            # writes research_links.json
    python scripts/build_research_links.py --resume   # reuse faculty pages already read (research_links.cache.json)

Only exact sources, never a search by name:
  1. Their faculty profile page: a link on it to one of the three sites. A Scholar link counts only when the page
     links to just one Scholar profile and no one else in the directory has the same page; ResearchGate and
     Academia.edu addresses also have to carry their surname.
  2. Their ORCID record (orcid.org's free public API): the links they list there themselves. Their ORCID iD comes
     from their faculty page, from our evidence links, or from the OpenAlex author we matched them to; the record
     has to carry their name, and an iD from OpenAlex also has to list their university (or no affiliation at all).
  3. Wikidata, by ORCID iD (its search API): the Scholar, ResearchGate and Academia.edu IDs recorded there.
A profile found for two people is dropped for both. Faculty pages are read politely (robots.txt, one request a
second per site) with the same code as build_supervision.py. The OpenAlex key comes from OPENALEX_API_KEY or
~/.openalex_key; never print or commit it.
"""
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_publications as bp  # noqa: E402  (the OpenAlex key and polite request helper)
import build_supervision as bs  # noqa: E402  (data.js, robots-aware fetching, name tokens)

ROOT = bs.ROOT
OUT = ROOT / "research_links.json"
CACHE = ROOT / "research_links.cache.json"
SITES = ("scholar", "researchgate", "academia")
UA = {"User-Agent": "Mozilla/5.0 (compatible; humwatan-directory/1.0; lists public research profiles)"}

HREF = re.compile(r"""href\s*=\s*["']([^"']+)["']""", re.I)
SCHOLAR = re.compile(r"scholar\.google\.[a-z.]+/citations\?(?:[^\s\"'<>#]*?&(?:amp;)?)?user=([\w-]{12})", re.I)
RG = re.compile(r"researchgate\.net/profile/([A-Za-z0-9][\w.%-]*[A-Za-z0-9])", re.I)
ACADEMIA = re.compile(r"https?://([a-z0-9-]+)\.academia\.edu/([A-Za-z][\w.-]*)", re.I)
ORCID = re.compile(r"orcid\.org/(\d{4}-\d{4}-\d{4}-\d{3}[\dX])", re.I)
ACADEMIA_NOT_PEOPLE = {"www", "independent", "support", "about", "blog"}
UNI_STOP = {"university", "of", "the", "at", "and", "college", "institute", "school", "de", "fur", "der", "for",
            "technology", "sciences", "science", "medical", "medicine", "health", "state", "national", "center",
            "centre", "research", "campus", "city", "new", "in", "foundation", "hospital", "system"}


def ascii_lower(s):
    return " ".join(bs.name_tokens(s))


def surname(p):
    toks = bs.name_tokens(p["n"])
    return toks[-1] if toks else ""


def scholar_url(uid):
    return f"https://scholar.google.com/citations?user={uid}"


def links_in(text):
    """{site: set of normalized addresses} for every link to the three sites, plus ORCID iDs."""
    out = defaultdict(set)
    for raw in HREF.findall(text) if "<" in text else [text]:
        href = raw.replace("&amp;", "&")
        if m := SCHOLAR.search(href):
            out["scholar"].add(scholar_url(m.group(1)))
        if m := RG.search(href):
            out["researchgate"].add("https://www.researchgate.net/profile/" + urllib.parse.unquote(m.group(1)))
        if (m := ACADEMIA.search(href)) and m.group(1).lower() not in ACADEMIA_NOT_PEOPLE:
            out["academia"].add(f"https://{m.group(1).lower()}.academia.edu/{m.group(2)}")
        if m := ORCID.search(href):
            out["orcid"].add(m.group(1).upper())
    return out


def name_in_address(p, url):
    """ResearchGate and Academia.edu addresses carry the person's name; the surname has to be there."""
    last = surname(p)
    path = re.sub(r"[^a-z]", "", bs.unicodedata.normalize("NFKD", url.rsplit("/", 1)[-1])
                  .encode("ascii", "ignore").decode().lower())
    return len(last) >= 2 and last in path


# ---------------------------------------------------------------- 1. faculty pages

def read_page(p):
    page, err = bs.fetch(p["p"])
    if not page:
        return p["id"], None, err
    found = links_in(page)
    return p["id"], {k: sorted(v) for k, v in found.items()}, None


def faculty_pass(people, resume):
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if resume and CACHE.exists() else {}
    todo = [p for p in people if p.get("p", "").startswith("http") and p["id"] not in cache]
    print(f"Reading {len(todo)} faculty pages ({len(cache)} already read)…", flush=True)
    errors, lock = Counter(), threading.Lock()
    with ThreadPoolExecutor(max_workers=10) as pool:
        for i, (pid, found, err) in enumerate(pool.map(read_page, todo), 1):
            with lock:
                if err:
                    errors[err.split(":")[0][:40]] += 1
                cache[pid] = found  # None: couldn't be read
                if i % 100 == 0:
                    CACHE.write_text(json.dumps(cache), encoding="utf-8")
                    hits = sum(1 for v in cache.values() if v and any(v.get(s) for s in SITES))
                    print(f"  {i}/{len(todo)}  pages with a profile link so far: {hits}", flush=True)
    CACHE.write_text(json.dumps(cache), encoding="utf-8")
    print(f"  couldn't read {sum(errors.values())}: {dict(errors.most_common(6))}", flush=True)
    return cache


def from_pages(people, pages):
    shared = Counter(p["p"] for p in people if p.get("p"))
    out = defaultdict(dict)
    for p in people:
        found = pages.get(p["id"]) or {}
        alone = shared[p.get("p")] == 1
        sch = found.get("scholar") or []
        if len(sch) == 1 and alone:
            out[p["id"]]["scholar"] = sch[0]
        for site in ("researchgate", "academia"):
            mine = [u for u in found.get(site) or [] if name_in_address(p, u)]
            if len(set(mine)) == 1:
                out[p["id"]][site] = mine[0]
    return out


# ---------------------------------------------------------------- 2. ORCID

_orcid_pace, _orcid_last = threading.Lock(), [0.0]


def get_json(url, headers=None, pace=None, gap=0.0, tries=4):
    for i in range(tries):
        if pace:
            with pace[0]:
                wait = pace[1][0] + gap - time.time()
                if wait > 0:
                    time.sleep(wait)
                pace[1][0] = time.time()
        try:
            req = urllib.request.Request(url, headers={**UA, "Accept": "application/json", **(headers or {})})
            with urllib.request.urlopen(req, timeout=40, context=bs.CTX) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return None
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(2 * (i + 1))
                continue
            return None
        except Exception:  # noqa: BLE001
            time.sleep(2 * (i + 1))
    return None


def openalex_orcids(people):
    """slug -> ORCID iD of the OpenAlex author we matched them to (publications.js)."""
    text = (ROOT / "publications.js").read_text(encoding="utf-8")
    data, _ = json.JSONDecoder().raw_decode(text, text.index("{", text.index("window.PUBLICATIONS")))
    by_author = {v["a"]: slug for slug, v in data["people"].items() if v.get("a")}
    if not bp.KEY:
        print("No OpenAlex key: skipping ORCID iDs from OpenAlex", flush=True)
        return {}
    ids, out = list(by_author), {}
    print(f"Asking OpenAlex for the ORCID iDs of {len(ids)} authors…", flush=True)
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        res = bp.get(f"/authors?filter=openalex:{'|'.join(chunk)}&select=id,orcid&per_page=50")
        for a in (res or {}).get("results", []):
            if a.get("orcid") and (m := ORCID.search(a["orcid"])):
                out[by_author[a["id"].rsplit("/", 1)[-1]]] = m.group(1).upper()
    print(f"  {len(out)} have one", flush=True)
    return out


def org_names(record):
    names = []
    acts = (record or {}).get("activities-summary") or {}
    for kind, key in (("employments", "employment-summary"), ("educations", "education-summary")):
        for group in (acts.get(kind) or {}).get("affiliation-group") or []:
            for s in group.get("summaries") or []:
                org = ((s.get(key) or {}).get("organization") or {}).get("name")
                if org:
                    names.append(org)
    return names


def uni_words(name):
    return {t for t in bs.name_tokens(name) if t not in UNI_STOP and len(t) > 2}


def same_university(ours, theirs):
    a = uni_words(ours)
    return any(a and (a <= uni_words(t) or uni_words(t) and uni_words(t) <= a) for t in theirs)


def record_name(record):
    name = ((record or {}).get("person") or {}).get("name") or {}
    given = ((name.get("given-names") or {}).get("value")) or ""
    family = ((name.get("family-name") or {}).get("value")) or ""
    credit = ((name.get("credit-name") or {}).get("value")) or ""
    return [bs.name_tokens(f"{given} {family}"), bs.name_tokens(credit)]


def name_matches(p, record):
    ours = bs.name_tokens(p["n"])
    for theirs in record_name(record):
        if not theirs:
            continue
        if bs.same_name(ours, theirs):
            return True
        # Same surname and first name (or first initial on one side).
        if ours and ours[-1] == theirs[-1] and ours[0][:1] == theirs[0][:1] and \
                (ours[0] == theirs[0] or min(len(ours[0]), len(theirs[0])) == 1):
            return True
    return False


def orcid_pass(people, pages):
    by_id = {p["id"]: p for p in people}
    candidates = defaultdict(dict)  # slug -> {orcid: where it came from}
    for p in people:
        for o in links_in(p.get("e") or "").get("orcid", ()):
            candidates[p["id"]][o] = "evidence"
        found = pages.get(p["id"]) or {}
        if len(found.get("orcid") or []) == 1:
            candidates[p["id"]].setdefault(found["orcid"][0], "page")
    for slug, o in openalex_orcids(people).items():
        if slug in by_id:
            candidates[slug].setdefault(o, "openalex")
    jobs = [(slug, o, src) for slug, cs in candidates.items() for o, src in cs.items()]
    print(f"Reading {len(jobs)} ORCID records…", flush=True)

    def one(job):
        slug, o, src = job
        rec = get_json(f"https://pub.orcid.org/v3.0/{o}/record", pace=(_orcid_pace, _orcid_last), gap=0.15)
        return slug, o, src, rec

    verified, out = {}, defaultdict(dict)
    with ThreadPoolExecutor(max_workers=6) as pool:
        for i, (slug, o, src, rec) in enumerate(pool.map(one, jobs), 1):
            p = by_id[slug]
            if not rec or not name_matches(p, rec):
                continue
            if src == "openalex":
                orgs = org_names(rec)
                if orgs and not same_university(p["u"], orgs):
                    continue
            verified[slug] = o
            urls = (((rec.get("person") or {}).get("researcher-urls") or {}).get("researcher-url")) or []
            for u in urls:
                found = links_in(((u.get("url") or {}).get("value")) or "")
                for site in SITES:
                    if len(found.get(site) or ()) == 1 and site not in out[slug]:
                        out[slug][site] = next(iter(found[site]))
            if i % 200 == 0:
                print(f"  {i}/{len(jobs)}", flush=True)
    print(f"  {len(verified)} records are theirs; {sum(1 for v in out.values() if v)} list a profile", flush=True)
    return verified, out


# ---------------------------------------------------------------- 3. Wikidata

WIKIDATA = "https://www.wikidata.org/w/api.php?"


def claim_values(entity, prop):
    out = []
    for c in (entity.get("claims") or {}).get(prop) or []:
        v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
        if isinstance(v, str) and c.get("rank") != "deprecated":
            out.append(v)
    return out


def wikidata_pass(orcids):
    """Wikidata's search API (its query service is rate-limited to a request a minute at times)."""
    by_orcid = defaultdict(set)
    for slug, o in orcids.items():
        by_orcid[o].add(slug)
    ids, out = sorted(by_orcid), defaultdict(dict)
    print(f"Looking up {len(ids)} ORCID iDs on Wikidata…", flush=True)
    for i in range(0, len(ids), 20):
        chunk = ids[i:i + 20]
        res = get_json(WIKIDATA + urllib.parse.urlencode({
            "action": "query", "list": "search", "srsearch": "haswbstatement:" + "|".join(f"P496={o}" for o in chunk),
            "srlimit": 50, "format": "json"}))
        time.sleep(1)
        qids = [s["title"] for s in ((res or {}).get("query") or {}).get("search") or []]
        if not qids:
            continue
        ents = get_json(WIKIDATA + urllib.parse.urlencode({
            "action": "wbgetentities", "ids": "|".join(qids), "props": "claims", "format": "json"}))
        time.sleep(1)
        for ent in ((ents or {}).get("entities") or {}).values():
            theirs = set(claim_values(ent, "P496")) & set(chunk)
            if len(theirs) != 1:
                continue
            sites = {"scholar": {scholar_url(v) for v in claim_values(ent, "P1960")},
                     "researchgate": {"https://www.researchgate.net/profile/" + v for v in claim_values(ent, "P2038")},
                     "academia": {u for v in claim_values(ent, "P5715") for u in links_in(v).get("academia", ())}}
            for slug in by_orcid[theirs.pop()]:
                for site, urls in sites.items():
                    if len(urls) == 1:
                        out[slug][site] = next(iter(urls))
    print(f"  {sum(1 for v in out.values() if v)} people have a profile there", flush=True)
    return out


# ---------------------------------------------------------------- putting it together

def main():
    people = bs.load_people()
    pages = faculty_pass(people, "--resume" in sys.argv)
    page_links = from_pages(people, pages)
    orcids, orcid_links = orcid_pass(people, pages)
    wiki_links = wikidata_pass(orcids)

    merged, source = defaultdict(dict), defaultdict(dict)
    for name, found in (("orcid", orcid_links), ("faculty page", page_links), ("wikidata", wiki_links)):
        for slug, sites in found.items():
            for site, url in sites.items():
                if site not in merged[slug]:
                    merged[slug][site], source[slug][site] = url, name

    # A profile claimed for two people is someone's, but we can't tell whose.
    owners = defaultdict(set)
    for slug, sites in merged.items():
        for site, url in sites.items():
            owners[(site, url.lower())].add(slug)
    dropped = 0
    for (site, _url), slugs in owners.items():
        if len(slugs) > 1:
            for slug in slugs:
                merged[slug].pop(site, None)
                source[slug].pop(site, None)
                dropped += 1

    people_out = {slug: {s: sites[s] for s in SITES if s in sites} for slug, sites in sorted(merged.items()) if sites}
    OUT.write_text(json.dumps({"checked": date.today().isoformat(), "people": people_out,
                               "sources": {s: source[s] for s in people_out}}, indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    count = Counter(s for sites in people_out.values() for s in sites)
    by_source = Counter(src for slug in people_out for src in source[slug].values())
    print(f"\n{len(people_out)} of {len(people)} people have at least one profile: {dict(count)}")
    print(f"From: {dict(by_source)}; dropped {dropped} profiles claimed for two people")
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
