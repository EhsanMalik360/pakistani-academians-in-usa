"""Record who says they are accepting PhD students, from their own university profile.

Many UK and Australian universities publish research profiles with a per-person field the academic
switches on, shown as "Accepting PhD Students" (Elsevier Pure portals) or "available to supervise"
(several Australian profile systems). This script reads each person's profile link from data.js,
looks for that field, and writes supervision.js for the site:

    window.SUPERVISION = {"checked": "2026-12-05", "people": {"<id>": "Accepting PhD Students", ...},
                          "links": {"<id>": "<portal page, when it is not their listed profile>"}};

Many people are listed with a department page that never shows the field, though their university also
runs a research portal that does. So a second pass finds each UK and Australian university's portal (from
profile links already on one, or by trying the usual host names), reads the portal's published sitemap of
staff pages, and checks the page whose name matches. Searches are not used: portals block them for robots.
Every request follows the site's robots.txt, including its Crawl-delay.

Only explicit, positive statements count; a negated one ("not available to supervise") is ignored.
A person drops off the list as soon as their profile stops saying it, so rerun this when refreshing data.

Usage:
    python scripts/build_supervision.py            # every country except the US
    python scripts/build_supervision.py --all      # include the US (slow; US profiles rarely have the field)
"""
import hashlib
import html
import json
import re
import ssl
import sys
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
import urllib.robotparser
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data.js"
OUT = ROOT / "supervision.js"
INDEX = ROOT / "index.html"

AGENT = "Mozilla/5.0 (compatible; humwatan-directory/1.0; checks public profile pages)"
UA = {"User-Agent": AGENT, "Accept": "text/html,application/xhtml+xml"}
PER_HOST_DELAY = 1.0
MAX_CRAWL_DELAY = 10.0
# Pure and similar research portals: one page per person under /en/persons/<name>/.
PORTAL_PAGE = re.compile(r"/(?:portal/)?(?:en/)?persons/", re.I)
PORTAL_HOSTS = ["research", "pure", "researchportal", "research-portal", "pureportal", "researchprofiles", "portal",
                "discovery", "researchers", "research-repository", "researchportalplus", "kclpure", "risweb"]
PORTAL_COUNTRIES = ("GB", "AU")  # where portals show the field
TITLES = {"dr", "prof", "professor", "mr", "mrs", "ms", "miss", "sir", "engr"}
FLAG = re.compile(
    r"\b(accepting\s+(?:new\s+)?(?:phd|doctoral|research)\s+students"
    # "available to supervise" must say research students; "available to supervise dissertations" is master's work.
    r"|(?:currently\s+)?available\s+to\s+supervise\s+(?:more\s+)?(?:research|phd|hdr|higher\s+degree|doctoral)\s*(?:candidates|students)?"
    r"|available\s+for\s+(?:phd\s+|hdr\s+|research\s+)?supervision)\b",
    re.I,
)
NEGATED = re.compile(r"\b(?:not|no longer|un)\s*(?:currently\s+)?$", re.I)
# Some portals print the field with a yes/no answer: "Available to supervise doctoral students: No".
ANSWER_NO = re.compile(r"^\s*[:?]?\s*(?:no|false)\b", re.I)

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    CTX = ssl.create_default_context()

_host_locks = defaultdict(threading.Lock)
_host_last = defaultdict(float)
_robots = {}


def load_people():
    text = DATA.read_text(encoding="utf-8")
    start = text.index("window.PROFESSORS")
    start = text.index("[", start)
    people, _ = json.JSONDecoder().raw_decode(text, start)
    return people


def _get(url, limit=3_000_000, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return r.read(limit).decode(r.headers.get_content_charset() or "utf-8", "replace")


def robots(scheme, host):
    """The site's robots.txt rules; a site without one (or that can't be reached) allows everything."""
    rp = urllib.robotparser.RobotFileParser()
    try:
        rp.parse(_get(f"{scheme}://{host}/robots.txt", 300_000, 12).splitlines())
    except Exception:  # noqa: BLE001
        rp.parse([])
    return rp


def fetch(url, limit=3_000_000):
    u = urllib.parse.urlparse(url)
    host = u.netloc
    with _host_locks[host]:
        if host not in _robots:
            _robots[host] = robots(u.scheme or "https", host)
        rp = _robots[host]
        if not rp.can_fetch(AGENT, url):
            return None, "robots.txt disallows"
        delay = max(PER_HOST_DELAY, min(float(rp.crawl_delay(AGENT) or 0), MAX_CRAWL_DELAY))
        wait = _host_last[host] + delay - time.time()
        if wait > 0:
            time.sleep(wait)
        _host_last[host] = time.time()
    try:
        return _get(url, limit), None
    except Exception as e:  # noqa: BLE001
        return None, str(e)[:80]


def page_text(page):
    page = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer)[^>]*>.*?</\1>", " ", page)
    page = re.sub(r"(?s)<[^>]+>", " ", page)
    return re.sub(r"\s+", " ", html.unescape(page)).strip()


def flag_in(page):
    text = page_text(page)
    for m in FLAG.finditer(text):
        if NEGATED.search(text[max(0, m.start() - 25):m.start()]) or ANSWER_NO.search(text[m.end():m.end() + 12]):
            continue
        return re.sub(r"\s+", " ", m.group(1).strip())
    return None


def check(p):
    page, err = fetch(p["p"])
    if not page:
        return p, None, err
    return p, flag_in(page), None


# ---- Second pass: the university's research portal -------------------------------------------------------

def host_of(url):
    return urllib.parse.urlparse(url).netloc.lower()


def base_domain(host):
    parts = host.split(".")
    n = 3 if len(parts) > 2 and parts[-2] in ("ac", "edu", "co") and len(parts[-1]) == 2 else 2
    return ".".join(parts[-n:])


def name_tokens(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return [t for t in re.split(r"[^a-z]+", s) if t and t not in TITLES]


def same_name(ours, theirs):
    """Exact match, or the same first and last name with middle names only on one side."""
    if ours == theirs:
        return True
    if len(ours) < 2 or len(theirs) < 2 or ours[0] != theirs[0] or ours[-1] != theirs[-1]:
        return False
    a, b = set(ours), set(theirs)
    return a <= b or b <= a


def find_portal(uni, people):
    """The university's research-portal host and its sitemap index, or (None, None)."""
    on_portal = Counter(host_of(p["p"]) for p in people if PORTAL_PAGE.search(p["p"]))
    if on_portal:
        hosts = [on_portal.most_common(1)[0][0]]
    else:
        domain = Counter(base_domain(host_of(p["p"])) for p in people).most_common(1)[0][0]
        if not domain.endswith((".ac.uk", ".edu.au")):
            return None, None
        hosts = [f"{x}.{domain}" for x in PORTAL_HOSTS]
    for h in hosts:
        index, _ = fetch(f"https://{h}/sitemap.xml", 2_000_000)
        if index and "/sitemap/persons.xml" in index:
            return h, index
    return None, None


def portal_people(host, index):
    """Name tokens -> page URLs, from every persons sitemap the portal lists."""
    pages = defaultdict(set)
    for sm in sorted(set(re.findall(r"<loc>\s*([^<]*/sitemap/persons\.xml[^<]*?)\s*</loc>", index))):
        xml, _ = fetch(html.unescape(sm), 20_000_000)
        for loc in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", xml or ""):
            m = re.search(r"/persons/([^/?#]+)", loc)
            if m and host_of(loc) == host:
                slug = [t for t in m.group(1).lower().split("-") if not t.isdigit()]
                pages[tuple(name_tokens(" ".join(slug)))].add(html.unescape(loc))
    return pages


def portal_pass(people, found):
    """Look up, on their university's portal, everyone whose listed profile is a different page."""
    by_uni = defaultdict(list)
    for p in people:
        if p.get("co") in PORTAL_COUNTRIES:
            by_uni[p["u"]].append(p)
    print(f"Finding research portals for {len(by_uni)} universities…", flush=True)
    with ThreadPoolExecutor(max_workers=12) as pool:
        portals = {u: hi for u, hi in zip(by_uni, pool.map(lambda u: find_portal(u, by_uni[u]), by_uni)) if hi[0]}
    print(f"  {len(portals)} portals", flush=True)

    todo = []
    for uni, (host, index) in portals.items():
        rest = [p for p in by_uni[uni] if p["id"] not in found and host_of(p["p"]) != host]
        if not rest:
            continue
        pages = portal_people(host, index)
        for p in rest:
            ours = name_tokens(p["n"])
            urls = {u for key, us in pages.items() if same_name(ours, list(key)) for u in us}
            if len(urls) == 1:
                todo.append((p, urls.pop()))
            elif len(urls) > 1:
                print(f"  ? {p['n']} ({uni}): {len(urls)} portal pages share the name; skipped", flush=True)
    print(f"Checking {len(todo)} portal pages…", flush=True)

    def check_portal(item):
        p, url = item
        page, _ = fetch(url)
        if not page:
            return p, url, None
        # Portals keep pages for people who have left, marked "Former affiliation"; their flag may be stale.
        if "Former affiliation" in page_text(page):
            return p, url, None
        return p, url, flag_in(page)

    links = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for p, url, flag in pool.map(check_portal, todo):
            if flag:
                found[p["id"]] = flag
                links[p["id"]] = url
                print(f"  + {p['n']} ({p['u']}): {url}", flush=True)
    return links


def main():
    include_us = "--all" in sys.argv
    people = [p for p in load_people() if p.get("p") and (include_us or (p.get("co") or "US") != "US")]
    print(f"Checking {len(people)} profiles…", flush=True)
    found, errors, hosts = {}, Counter(), defaultdict(lambda: [0, 0])
    with ThreadPoolExecutor(max_workers=8) as pool:
        for i, (p, flag, err) in enumerate(pool.map(check, people), 1):
            host = urllib.parse.urlparse(p["p"]).netloc
            if err:
                errors[err.split(":")[0][:40]] += 1
            else:
                hosts[host][1] += 1
            if flag:
                found[p["id"]] = flag
                hosts[host][0] += 1
            if i % 100 == 0:
                print(f"  {i}/{len(people)}  found {len(found)}", flush=True)

    # A site that flags every single profile is probably printing the words in its page chrome, not per person.
    suspicious = [h for h, (a, b) in hosts.items() if b >= 4 and a == b]
    for h in suspicious:
        print(f"  ! every profile on {h} matched; check by hand before trusting it")

    links = portal_pass(people, found)

    payload = {"checked": date.today().isoformat(), "people": dict(sorted(found.items())),
               "links": dict(sorted(links.items()))}
    OUT.write_text(
        "// Who says they are accepting PhD students, read from their own university profile.\n"
        "// Generated by scripts/build_supervision.py; rerun it to refresh.\n"
        f"window.SUPERVISION = {json.dumps(payload, ensure_ascii=False)};\n",
        encoding="utf-8", newline="\n",
    )
    # Bust the browser cache for the new file.
    stamp = hashlib.md5(json.dumps(payload).encode()).hexdigest()[:8]
    idx = INDEX.read_text(encoding="utf-8")
    idx = re.sub(r'supervision\.js\?v=[0-9a-f]+', f"supervision.js?v={stamp}", idx)
    INDEX.write_text(idx, encoding="utf-8", newline="\n")

    by_country = Counter((next(x for x in people if x["id"] == i).get("co") or "US") for i in found)
    print(f"\nAccepting PhD students: {len(found)}  {dict(by_country)}  ({len(links)} found on a research portal)")
    print(f"Unreadable profiles: {sum(errors.values())}  {dict(errors.most_common(5))}")
    print("Top sites:", sorted(((h, f"{a}/{b}") for h, (a, b) in hosts.items() if a), key=lambda x: -int(x[1].split('/')[0]))[:12])


if __name__ == "__main__":
    main()
