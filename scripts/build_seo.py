"""Write robots.txt and sitemap.xml, and point index.html's canonical link and 404.html's home link at the live site.

The site's address comes from the CNAME file, which GitHub adds to the repository when a custom domain is set
under Settings -> Pages. Without one, the github.io address is used. After adding or changing a domain, pull the
CNAME commit and run this again (build_data.py also runs it):

    python scripts/build_seo.py
"""
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SITE = "https://ehsanmalik360.github.io/pakistani-academians-in-usa/"


def site_url():
    cname = ROOT / "CNAME"
    if cname.exists():
        host = cname.read_text(encoding="utf-8").strip().splitlines()[0].strip().rstrip("/")
        if host:
            return f"https://{host}/"
    return DEFAULT_SITE


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")


def main():
    site = site_url()

    write(ROOT / "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {site}sitemap.xml\n")
    write(ROOT / "sitemap.xml", (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url>\n    <loc>{site}</loc>\n    <lastmod>{date.today().isoformat()}</lastmod>\n  </url>\n"
        "</urlset>\n"
    ))

    index = ROOT / "index.html"
    html = index.read_text(encoding="utf-8")
    tags = f'<link rel="canonical" href="{site}">\n<meta property="og:url" content="{site}">'
    if 'rel="canonical"' in html:
        html = re.sub(r'<link rel="canonical" href="[^"]*">\n<meta property="og:url" content="[^"]*">', tags, html)
    else:
        html = html.replace('<meta property="og:type" content="website">', '<meta property="og:type" content="website">\n' + tags, 1)
    write(index, html)

    page = ROOT / "404.html"
    write(page, re.sub(r'id="home" href="[^"]*"', f'id="home" href="{site}"', page.read_text(encoding="utf-8")))

    print(f"robots.txt, sitemap.xml, canonical link and 404 page point at {site}")


if __name__ == "__main__":
    main()
