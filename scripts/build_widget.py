"""Write the small per-university files the alumni widget reads.

The widget (widget.html) is embedded on other websites, so it must not load the whole directory. For each
Pakistani institution in data.js this writes widget/data/<slug>.json with its alumni and counts, plus
widget/data/index.json listing every institution and its slug:

    {"school": "...", "short": "...", "total": 140,
     "countries": [["US", 80], ["GB", 30], ...],
     "people": [{"id": "...", "n": "...", "t": "...", "u": "...", "co": "US", "ro": "professor", "s": "active"}, ...]}

scripts/build_data.py runs this after writing data.js; run it by hand after editing data.js directly:

    python scripts/build_widget.py
"""
import json
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data.js"
OUT = ROOT / "widget" / "data"
KEEP = ("id", "n", "t", "u", "co", "ro", "s")


def load_people():
    text = DATA.read_text(encoding="utf-8")
    people, _ = json.JSONDecoder().raw_decode(text, text.index("[", text.index("window.PROFESSORS")))
    return people


def short(school):
    """Same as shortSchool() in assets/js/utils.js: drop the trailing ", City" and "(campus not stated)"."""
    return re.sub(r"\s*\(campus not stated\)", "", re.sub(r",\s*[^,]+$", "", school))


def slugify(s, taken):
    base = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60] or "school"
    slug, i = base, 2
    while slug in taken:
        slug, i = f"{base}-{i}", i + 1
    taken.add(slug)
    return slug


def main():
    people = load_people()
    by_school = defaultdict(list)
    for p in people:
        for s in p.get("a") or []:
            by_school[s].append(p)

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    taken, index = set(), []
    for school, group in sorted(by_school.items(), key=lambda x: (-len(x[1]), x[0])):
        slug = slugify(short(school), taken)
        countries = Counter(p.get("co") or "US" for p in group).most_common()
        rows = [{k: (p.get(k) or ("US" if k == "co" else "")) for k in KEEP} for p in group]
        payload = {"school": school, "short": short(school), "total": len(group), "countries": countries, "people": rows}
        (OUT / f"{slug}.json").write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                                          encoding="utf-8", newline="\n")
        index.append({"school": school, "slug": slug, "total": len(group)})
    (OUT / "index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")),
                                    encoding="utf-8", newline="\n")
    print(f"Widget data: {len(index)} institutions in {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
