"""Turn Natural Earth's 1:10m states and provinces into the region maps shown for one country.

Usage:
    python scripts/build_regions.py path/to/ne_10m_admin_1_states_provinces.geojson

Needs shapely (pip install shapely). Natural Earth is public domain:
https://www.naturalearthdata.com/ . The outlines themselves are not kept in the
repository; only the simplified shapes are, one small module per country in
assets/js/regions/, which the page loads when that country is opened.

Each country is drawn in an Albers equal-area projection centred on it, scaled
to WIDTH units across. The United States puts Alaska and Hawaii in insets at the
bottom left, as US maps usually do. Region codes match TILES in assets/js/viz.js.
"""
import json
import math
import sys
from pathlib import Path

from shapely.geometry import MultiPolygon, Polygon, shape
from shapely.ops import polylabel, transform, unary_union

WIDTH = 1000
TOLERANCE = 0.6    # simplification, in output units (about half a pixel on a large screen)
MIN_AREA = 2.0     # drop islands smaller than this, in square output units

# Albers parameters per country: central meridian, two standard parallels, origin latitude.
ALBERS = {
    "US": (-96, 29.5, 45.5, 37.5),
    "CA": (-96, 50, 70, 60),
    "GB": (-2.5, 51, 58, 54.5),
    "DE": (10.5, 48, 54, 51),
    "AU": (134, -18, -36, -27),
    "KR": (127.8, 34, 38, 36),
}
US_INSETS = {"AK": ((-154, 55, 65, 50), 0.34), "HI": ((-157, 8, 18, 13), 1.0)}

GB_NATIONS = {"England": "GB-ENG", "Scotland": "GB-SCT", "Wales": "GB-WLS", "Northern Ireland": "GB-NIR"}
KR_CODES = {
    "KR-11": "KR-SEL", "KR-26": "KR-BSN", "KR-27": "KR-DGU", "KR-28": "KR-ICN", "KR-29": "KR-GWJ",
    "KR-30": "KR-DJN", "KR-31": "KR-USN", "KR-41": "KR-GG", "KR-42": "KR-GW", "KR-43": "KR-CB",
    "KR-44": "KR-CN", "KR-45": "KR-JB", "KR-46": "KR-JN", "KR-47": "KR-GB", "KR-48": "KR-GN",
    "KR-49": "KR-JJ", "KR-50": "KR-SJ",
}


def albers(lon0, lat1, lat2, lat0):
    r = math.radians
    n = (math.sin(r(lat1)) + math.sin(r(lat2))) / 2
    c = math.cos(r(lat1)) ** 2 + 2 * n * math.sin(r(lat1))
    rho0 = math.sqrt(c - 2 * n * math.sin(r(lat0))) / n

    def project(lon, lat):
        rho = math.sqrt(c - 2 * n * math.sin(r(lat))) / n
        theta = n * r(lon - lon0)
        return rho * math.sin(theta), -(rho0 - rho * math.cos(theta))  # y grows downwards

    return lambda xs, ys, zs=None: tuple(zip(*(project(x, y) for x, y in zip(xs, ys))))


def site_code(cc, props):
    iso = props.get("iso_3166_2") or ""
    if cc == "GB":
        return GB_NATIONS.get(props.get("geonunit"))
    if cc == "KR":
        return KR_CODES.get(iso)
    if "~" in iso or "-" not in iso:
        return None
    return iso.split("-")[1] if cc == "US" else iso


def polygons(geom):
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    return [g for g in getattr(geom, "geoms", []) if isinstance(g, Polygon)]


def encode(poly):
    def ring(coords):
        q, last = [], None
        for x, y in coords:
            p = (round(x * 10), round(y * 10))
            if p != last:
                q.append(p)
                last = p
        if len(q) < 4:
            return ""
        num = lambda v: (f"{v / 10:g}".replace("0.", ".", 1) if abs(v) < 10 and v != 0 else f"{v / 10:g}")
        out = f"M{num(q[0][0])} {num(q[0][1])}l"
        for (x0, y0), (x1, y1) in zip(q, q[1:-1]):
            sx, sy = num(x1 - x0), num(y1 - y0)
            out += ("" if out.endswith("l") else "" if sx.startswith("-") else " ") + sx + ("" if sy.startswith("-") else " ") + sy
        return out + "z"

    return ring(poly.exterior.coords) + "".join(ring(i.coords) for i in poly.interiors)


def place(geom, scale, dx, dy):
    return transform(lambda xs, ys, zs=None: (tuple(x * scale + dx for x in xs), tuple(y * scale + dy for y in ys)), geom)


def build(cc, regions):
    proj = albers(*ALBERS[cc])
    main = {code: transform(proj, g) for code, g in regions.items() if not (cc == "US" and code in US_INSETS)}
    x0, y0, x1, y1 = unary_union(list(main.values())).bounds
    scale = WIDTH / ((x1 - x0) * 1.04)       # 2% margin each side
    margin = 0.02 * (x1 - x0) * scale
    out = {code: place(g, scale, margin - x0 * scale, margin - y0 * scale) for code, g in main.items()}
    height = (y1 - y0) * scale + 2 * margin

    if cc == "US":
        # Alaska and Hawaii sit in the empty corner at the bottom left.
        left = margin
        for code, (params, rel) in US_INSETS.items():
            if code not in regions:
                continue
            g = regions[code]
            if code == "AK":  # the Aleutians cross the 180th meridian
                g = transform(lambda xs, ys, zs=None: (tuple(x - 360 if x > 0 else x for x in xs), ys), g)
            g = transform(albers(*params), g)
            bx0, by0, bx1, by1 = g.bounds
            s = scale * rel
            out[code] = place(g, s, left - bx0 * s, height - margin - by1 * s)
            left += (bx1 - bx0) * s + 2 * margin

    result = {}
    for code, g in out.items():
        g = g.simplify(TOLERANCE, preserve_topology=True)
        polys = sorted(polygons(g), key=lambda p: -p.area)
        keep = [p for p in polys if p.area >= MIN_AREA] or polys[:1]
        if not keep:
            continue
        big = keep[0]
        at = polylabel(big, tolerance=0.5)
        result[code] = {
            "d": "".join(encode(p) for p in keep),
            "at": [round(at.x, 1), round(at.y, 1)],
            "r": round(big.exterior.distance(at), 1),  # room for a label around that point
        }
    return round(height, 1), result


def main(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    target = Path(__file__).resolve().parent.parent / "assets" / "js" / "regions"
    target.mkdir(exist_ok=True)
    for cc in ALBERS:
        parts = {}
        for f in data["features"]:
            props = f["properties"]
            if props.get("iso_a2") != cc:
                continue
            code = site_code(cc, props)
            if code:
                parts.setdefault(code, []).append(shape(f["geometry"]).buffer(0))
        regions = {code: unary_union(gs) for code, gs in parts.items()}
        height, result = build(cc, regions)
        body = json.dumps({"width": WIDTH, "height": height, "regions": result}, separators=(",", ":"))
        file = target / f"{cc.lower()}.js"
        file.write_text(
            f"/* Generated by scripts/build_regions.py from Natural Earth's 1:10m states and provinces\n"
            f"   (public domain). Albers projection; SVG units. Do not edit by hand. */\n"
            f"export default {body};\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"{file.name}: {len(result)} regions, {file.stat().st_size} bytes")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1])
