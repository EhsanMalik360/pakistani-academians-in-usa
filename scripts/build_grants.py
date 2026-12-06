"""Record who leads an active research grant, from public grant databases.

    US  NIH RePORTER and NSF Awards (principal investigator)
    GB  UKRI Gateway to Research (principal investigator or fellow)
    AU  ARC Data Portal (named chief investigator)

A grant counts only when the person's name matches an investigator on it AND the grant is held at the
university we list them at, and only while its end date has not passed. Grants held through an affiliated
hospital or institute under a different name are missed, so a missing label proves nothing. Writes grants.js:

    window.GRANTS = {"checked": "2026-12-05", "people": {"<id>": [{"s": "NIH", "t": "<title>", "e": "2028-06-30",
                                                                    "u": "<link to the grant record>"}, ...]}};

Usage:
    python scripts/build_grants.py            # writes grants.js and restamps it in index.html
    python scripts/build_grants.py --review   # also prints every match, to check by hand
"""
import hashlib
import json
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data.js"
OUT = ROOT / "grants.js"
INDEX = ROOT / "index.html"
TODAY = date.today()
UA = {"User-Agent": "Mozilla/5.0 (compatible; humwatan-directory/1.0; checks public grant records)",
      "Accept": "application/json"}
SHOW = 3  # grants kept per person

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    CTX = ssl.create_default_context()

# ---- Matching ---------------------------------------------------------------------------------------------

STOP = {"university", "of", "the", "at", "and", "in", "college", "school", "institute", "inst", "univ", "for",
        "campus", "main", "system", "inc", "llc", "corp", "corporation", "board", "regents", "trustees",
        "president", "fellows", "faculty", "department", "dept", "on", "a"}
ABBR = {"hlth": "health", "sci": "sciences", "scis": "sciences", "science": "sciences", "ctr": "center",
        "centre": "center", "med": "medical", "medicine": "medical", "tech": "technology", "univ": "university"}
TITLES = {"dr", "prof", "professor", "mr", "mrs", "ms", "miss", "sir", "assoc", "associate", "a/prof", "emeritus"}


def org_tokens(s):
    words = re.findall(r"[a-z]+", (s or "").lower())
    return {ABBR.get(w, w) for w in words} - STOP


def org_shape(s):
    """'University of X' and 'X University' are different places (University of Washington, Washington University)."""
    s = (s or "").lower()
    return "of" if re.search(r"\buniversity of\b", s) else "x"


def org_match(ours, theirs):
    a, b = org_tokens(ours), org_tokens(theirs)
    if not a or not b:
        return False
    small, big = (a, b) if len(a) <= len(b) else (b, a)
    if not small <= big:
        return False
    return len(small) > 1 or org_shape(ours) == org_shape(theirs)


def split_name(n):
    n = re.sub(r"\(.*?\)", " ", n)
    n = re.sub(r",.*$", "", n)
    parts = [p.strip(".") for p in n.split() if p.strip(".").lower() not in TITLES]
    words = [p for p in parts if not re.fullmatch(r"[A-Za-z]", p)]
    if len(words) < 2:
        return None, None
    return words[0], words[-1]


def norm(s):
    return re.sub(r"[^a-z]", "", (s or "").lower())


def first_ok(ours, theirs):
    """Same first name, or one side gives only the initial ("M" for "Muhammad")."""
    a, b = norm(ours), norm(theirs)
    if not a or not b:
        return False
    return a == b or (min(len(a), len(b)) == 1 and a[0] == b[0])


def same_person(first, last, their_first, their_last):
    return norm(their_last) == norm(last) and first_ok(first, their_first)


# ---- Fetching ---------------------------------------------------------------------------------------------

def get_json(url, data=None, delay=1.0, tries=3):
    for i in range(tries):
        try:
            headers = {**UA, **({"Content-Type": "application/json"} if data else {})}
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers),
                                        timeout=40, context=CTX) as r:
                out = json.loads(r.read().decode("utf-8"))
            time.sleep(delay)
            return out
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                return {"_error": str(e)[:80]}
            time.sleep(3 + i * 4)


NIH_BATCH = 25


def nih_batch(people, found, errors):
    """NIH takes many names per request, so ask about NIH_BATCH people at once, for grants not yet ended."""
    for i in range(0, len(people), NIH_BATCH):
        batch = [(p, *split_name(p["n"])) for p in people[i:i + NIH_BATCH]]
        batch = [x for x in batch if x[1]]
        results, offset = [], 0
        while True:
            body = {"criteria": {"pi_names": [{"first_name": f, "last_name": l} for _, f, l in batch],
                                 "project_end_date": {"from_date": TODAY.isoformat(), "to_date": "2100-01-01"}},
                    "include_fields": ["ProjectTitle", "Organization", "PrincipalInvestigators", "ProjectEndDate",
                                       "CoreProjectNum", "ApplId"],
                    "offset": offset, "limit": 500}
            # NIH asks for no more than one request a second.
            d = get_json("https://api.reporter.nih.gov/v2/projects/search", json.dumps(body).encode(), delay=1.1)
            if d.get("_error"):
                errors.append(f"nih: {d['_error']}")
                break
            results += d.get("results") or []
            offset += 500
            if offset >= (d.get("meta") or {}).get("total", 0):
                break
        for p, first, last in batch:
            out = {}
            for r in results:
                end = (r.get("project_end_date") or "")[:10]
                org = (r.get("organization") or {}).get("org_name")
                if not end or end < TODAY.isoformat() or not org_match(p["u"], org):
                    continue
                if not any(same_person(first, last, x.get("first_name"), x.get("last_name"))
                           for x in r.get("principal_investigators") or []):
                    continue
                key = r.get("core_project_num") or r.get("appl_id")
                if key not in out or end > out[key]["e"]:
                    out[key] = {"s": "NIH", "t": r.get("project_title") or "", "e": end, "o": org,
                                "u": f"https://reporter.nih.gov/project-details/{r.get('appl_id')}"}
            if out:
                found.setdefault(p["id"], []).extend(out.values())
        print(f"  NIH {min(i + NIH_BATCH, len(people))}/{len(people)}", flush=True)


def nsf(p, first, last):
    q = urllib.parse.urlencode({"pdPIName": f"{first} {last}", "expDateStart": TODAY.strftime("%m/%d/%Y"),
                                "printFields": "id,title,awardeeName,piFirstName,piLastName,expDate"})
    d = get_json("https://api.nsf.gov/services/v1/awards.json?" + q, delay=0.5)
    out = []
    for r in ((d.get("response") or {}).get("award") or []):
        try:
            end = datetime.strptime(r.get("expDate", ""), "%m/%d/%Y").date()
        except ValueError:
            continue
        if end < TODAY or not org_match(p["u"], r.get("awardeeName")):
            continue
        if not same_person(first, last, r.get("piFirstName"), r.get("piLastName")):
            continue
        out.append({"s": "NSF", "t": r.get("title") or "", "e": end.isoformat(), "o": r.get("awardeeName"),
                    "u": f"https://www.nsf.gov/awardsearch/showAward?AWD_ID={r.get('id')}"})
    return out, d.get("_error")


_gtr_orgs = {}


def gtr(href):
    return get_json(href.replace("http://", "https://"), delay=0.4)


def gtr_org(href):
    if href not in _gtr_orgs:
        _gtr_orgs[href] = gtr(href).get("name")
    return _gtr_orgs[href]


def ukri(p, first, last):
    d = get_json("https://gtr.ukri.org/gtr/api/persons?" + urllib.parse.urlencode({"q": f"{first} {last}", "s": 25}),
                 delay=0.4)
    out = []
    for person in d.get("person") or []:
        if not same_person(first, last, person.get("firstName"), person.get("surname")):
            continue
        for link in (person.get("links") or {}).get("link") or []:
            if link.get("rel") not in ("PI_PER", "FELLOW_PER"):
                continue
            # The person record says when each role ends; skip finished ones before fetching the project.
            if link.get("end") and date.fromtimestamp(link["end"] / 1000) < TODAY:
                continue
            pr = gtr(link["href"])
            if pr.get("_error"):
                continue
            lead, end = None, None
            for pl in (pr.get("links") or {}).get("link") or []:
                if pl.get("rel") == "LEAD_ORG":
                    lead = gtr_org(pl["href"])
                if pl.get("rel") == "FUND" and pl.get("end") and not end:
                    end = datetime.fromtimestamp(pl["end"] / 1000, timezone.utc).date()
            if pr.get("end"):
                end = datetime.fromtimestamp(pr["end"] / 1000, timezone.utc).date()
            if not end or end < TODAY or not org_match(p["u"], lead):
                continue
            refs = [i.get("value") for i in (pr.get("identifiers") or {}).get("identifier") or [] if i.get("value")]
            url = ("https://gtr.ukri.org/projects?ref=" + urllib.parse.quote(refs[0], safe="")) if refs \
                else f"https://gtr.ukri.org/project/{pr.get('id')}"
            out.append({"s": "UKRI", "t": pr.get("title") or "", "e": end.isoformat(), "o": lead, "u": url})
    return out, d.get("_error")


def arc(p, first, last):
    q = urllib.parse.urlencode({"filter": f'"{last}"', "page[size]": 100})
    d = get_json("https://dataportal.arc.gov.au/NCGP/API/grants?" + q, delay=0.5)
    out = []
    for g in d.get("data") or []:
        a = g.get("attributes") or {}
        end = a.get("anticipated-end-date") or ""
        if a.get("grant-status") != "Active" and end < TODAY.isoformat():
            continue
        if end and end < TODAY.isoformat():
            continue
        if not org_match(p["u"], a.get("current-admin-organisation")):
            continue
        names = re.split(r"[;,]", (a.get("investigators") or "") + ";" + (a.get("lead-investigator") or ""))
        if not any(same_person(first, last, *(split_name(x) if split_name(x)[0] else ("", ""))) for x in names):
            continue
        summary = a.get("grant-summary") or ""
        out.append({"s": "ARC", "t": summary.split(". ")[0][:200], "e": end, "o": a.get("current-admin-organisation"),
                    "u": f"https://dataportal.arc.gov.au/NCGP/Web/Grant/Grant/{g.get('id')}"})
    return out, d.get("_error")


# Per-person lookups: country -> (lookup, how many at once). NIH is batched separately.
SOURCES = {"US": [(nsf, 12)], "GB": [(ukri, 6)], "AU": [(arc, 2)]}


# ---- Run --------------------------------------------------------------------------------------------------

def load_people():
    text = DATA.read_text(encoding="utf-8")
    people, _ = json.JSONDecoder().raw_decode(text, text.index("[", text.index("window.PROFESSORS")))
    return people


def run_source(fn, workers, people, found, errors):
    def one(p):
        first, last = split_name(p["n"])
        return (p, *fn(p, first, last)) if first else (p, [], None)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, (p, grants, err) in enumerate(pool.map(one, people), 1):
            if err:
                errors.append(f"{fn.__name__}: {err}")
            if grants:
                found.setdefault(p["id"], []).extend(grants)
            if i % 200 == 0:
                print(f"  {fn.__name__.upper()} {i}/{len(people)}", flush=True)


def main():
    people = load_people()
    in_country = lambda co: [p for p in people if (p.get("co") or "US") == co]  # noqa: E731
    jobs = [(fn, n, in_country(co)) for co, fns in SOURCES.items() for fn, n in fns]
    print(f"Checking NIH for {len(in_country('US'))}, "
          + ", ".join(f"{fn.__name__.upper()} for {len(ps)}" for fn, _, ps in jobs) + "…", flush=True)
    found, errors = {}, []
    with ThreadPoolExecutor(max_workers=len(jobs) + 1) as pool:
        tasks = [pool.submit(nih_batch, in_country("US"), found, errors)]
        tasks += [pool.submit(run_source, fn, n, ps, found, errors) for fn, n, ps in jobs]
        for t in tasks:
            t.result()

    by_id = {p["id"]: p for p in people}
    payload = {"checked": TODAY.isoformat(), "people": {}}
    for pid in sorted(found):
        # The same project can appear under several award numbers (renewals, supplements); keep one, the latest.
        grants, seen = [], set()
        for g in sorted(found[pid], key=lambda g: g["e"], reverse=True):
            key = re.sub(r"[^a-z0-9]", "", g["t"].lower())
            if key not in seen:
                seen.add(key)
                grants.append(g)
        payload["people"][pid] = [{k: g[k] for k in ("s", "t", "e", "u")} for g in grants[:SHOW]]
        if "--review" in sys.argv:
            p = by_id[pid]
            print(f"\n{p['n']} | {p['u']}")
            for g in grants[:SHOW]:
                print(f"   {g['s']} until {g['e']} | {g['o']} | {g['t'][:90]}")

    OUT.write_text(
        "// Who leads an active research grant, from NIH, NSF, UKRI and ARC records.\n"
        "// Generated by scripts/build_grants.py; rerun it to refresh.\n"
        f"window.GRANTS = {json.dumps(payload, ensure_ascii=False)};\n",
        encoding="utf-8", newline="\n",
    )
    stamp = hashlib.md5(json.dumps(payload).encode()).hexdigest()[:8]
    idx = INDEX.read_text(encoding="utf-8")
    INDEX.write_text(re.sub(r"grants\.js\?v=[0-9a-f]+", f"grants.js?v={stamp}", idx), encoding="utf-8", newline="\n")

    counts = {}
    for pid in payload["people"]:
        co = by_id[pid].get("co") or "US"
        counts[co] = counts.get(co, 0) + 1
    print(f"\nActive research grants: {len(payload['people'])} people  {counts}")
    if errors:
        print(f"Lookups that failed: {len(errors)}  e.g. {errors[:3]}")


if __name__ == "__main__":
    main()
