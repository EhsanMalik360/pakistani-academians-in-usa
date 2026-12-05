"""Turn Natural Earth's 1:110m country outlines into the shapes behind the world map.

Usage:
    python scripts/build_world.py path/to/ne_110m_admin_0_countries.geojson

Needs shapely (pip install shapely) to join Kashmir to Pakistan; see KASHMIR_CUT.

Natural Earth is public domain: https://www.naturalearthdata.com/
The outlines themselves are not kept in the repository; only the shapes they produce are
(assets/js/world.js), so the site loads nothing from outside.

The map uses the Miller projection, cropped to the part of the world the
directory covers: from the west coast of North America to the east coast of
Australia. Each country in COUNTRIES gets its own SVG path so the page can
colour it; every other country goes into one shared "land" path.
"""
import json
import math
import sys
from pathlib import Path

from shapely.geometry import Polygon, shape
from shapely.ops import unary_union

LON0, LON1 = -128.0, 156.0     # west and east edges
LAT_TOP, LAT_BOT = 71.0, -44.0  # north and south edges
WIDTH = 1000                   # SVG units across
MIN_STEP = 1.2                 # smallest gap between kept points, in SVG units

# The countries that get a shape of their own (PK is Pakistan, drawn as home).
COUNTRIES = ["US", "CA", "GB", "DE", "AU", "KR", "PK"]

# Pakistan is drawn as on its official political map (2020): the whole of Jammu and
# Kashmir, including Ladakh, is part of Pakistan, so there is no Line of Control. The
# area is cut out of India's outline north of this line, which follows the old state's
# southern boundary with Punjab and Himachal Pradesh (lon, lat), then wraps round the north.
KASHMIR_CUT = [
    (74.41, 31.69), (75.26, 32.27), (75.65, 32.35), (75.95, 32.65), (76.35, 32.95),
    (76.75, 33.2), (77.4, 32.95), (77.9, 32.75), (78.46, 32.62), (80.5, 32.0),
    (80.5, 37.5), (72.0, 37.5), (72.0, 31.69),
]


def miller(lat):
    lat = max(-85.0, min(85.0, lat))
    return 1.25 * math.log(math.tan(math.pi / 4 + 0.4 * math.radians(lat)))


def main(countries_path):
    m_top, m_bot = miller(LAT_TOP), miller(LAT_BOT)
    scale = WIDTH / math.radians(LON1 - LON0)   # SVG units per projected unit
    height = (m_top - m_bot) * scale

    def project(lon, lat):
        return (math.radians(lon - LON0) * scale, (m_top - miller(lat)) * scale)

    def ring_path(ring):
        # Keep a point only once it is MIN_STEP units from the last one kept: finer
        # detail than that is under a pixel on the page.
        pts = []
        for lon, lat, *_ in ring:
            x, y = project(lon, lat)
            if not pts or math.hypot(x - pts[-1][0], y - pts[-1][1]) >= MIN_STEP:
                pts.append((x, y))
        if len(pts) < 3:
            return ""
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        # Skip rings that fall wholly outside the crop.
        if max(xs) < -5 or min(xs) > WIDTH + 5 or max(ys) < -5 or min(ys) > height + 5:
            return ""
        # Relative steps, rounded to a tenth, keep the file small.
        q = [(round(x * 10), round(y * 10)) for x, y in pts]
        num = lambda v: f"{v / 10:g}".replace("0.", ".", 1) if abs(v) < 10 and v != 0 else f"{v / 10:g}"
        out = f"M{num(q[0][0])} {num(q[0][1])}l"
        for (x0, y0), (x1, y1) in zip(q, q[1:]):
            dx, dy = x1 - x0, y1 - y0
            if dx or dy:
                sx, sy = num(dx), num(dy)
                out += ("" if out.endswith("l") else " " if not sx.startswith("-") else "") + sx + (" " if not sy.startswith("-") else "") + sy
        return out + "z"

    features = []
    for f in json.loads(Path(countries_path).read_text(encoding="utf-8"))["features"]:
        props = f["properties"]
        code = props.get("ISO_A2_EH") if props.get("ISO_A2_EH") not in (None, "-99") else props.get("ISO_A2")
        features.append([code, shape(f["geometry"])])
    geoms = {code: g for code, g in features}
    if "IN" not in geoms or "PK" not in geoms:
        sys.exit("India or Pakistan not found in the countries file")
    kashmir = geoms["IN"].intersection(Polygon(KASHMIR_CUT))
    for item in features:
        if item[0] == "IN":
            item[1] = item[1].difference(kashmir)
        elif item[0] == "PK":
            item[1] = unary_union([item[1], kashmir])

    paths = {"land": ""}
    found = set()
    for code, geom in features:
        polys = [geom] if geom.geom_type == "Polygon" else [p for p in getattr(geom, "geoms", []) if p.geom_type == "Polygon"]
        d = "".join(ring_path(ring.coords) for poly in polys for ring in [poly.exterior, *poly.interiors])
        key = code if code in COUNTRIES else "land"
        if key != "land":
            found.add(key)
        paths[key] = paths.get(key, "") + d
    missing = set(COUNTRIES) - found
    if missing:
        sys.exit(f"Not found in the countries file: {', '.join(sorted(missing))}")

    target = Path(__file__).resolve().parent.parent / "assets" / "js" / "world.js"
    body = ",\n    ".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in paths.items())
    target.write_text(
        "/* Generated by scripts/build_world.py from Natural Earth's 1:110m countries (public domain).\n"
        "   Miller projection; SVG paths in a box WIDTH x HEIGHT units. Do not edit by hand. */\n"
        f"export const WORLD = {{\n  lon0: {LON0}, lon1: {LON1}, top: {m_top:.6f}, bottom: {m_bot:.6f},\n"
        f"  width: {WIDTH}, height: {height:.1f},\n"
        f"  paths: {{\n    {body},\n  }},\n}};\n",
        encoding="utf-8",
        newline="\n",
    )
    sizes = {k: len(v) for k, v in paths.items()}
    print(f"wrote {target.name}: {target.stat().st_size} bytes; path lengths: {sizes}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1])
