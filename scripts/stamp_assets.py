"""Give every stylesheet and script a version stamp in index.html, so browsers never run stale copies.

Browsers cache JavaScript and CSS. After an update, a returning visitor could get the new index.html with
old modules (or a mix), and new buttons silently do nothing. This adds ?v=<content hash> to main.css and
main.js, and an import map that does the same for every module main.js imports, so a file's URL changes
exactly when its content does. Run it after changing anything in assets/ (build_data.py runs it too):

    python scripts/stamp_assets.py
"""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"


def stamp(path):
    return hashlib.sha1(path.read_bytes()).hexdigest()[:8]


def main():
    html = INDEX.read_text(encoding="utf-8")
    css = ROOT / "assets/css/main.css"
    html = re.sub(r'href="assets/css/main\.css(\?v=[^"]*)?"', f'href="assets/css/main.css?v={stamp(css)}"', html)
    html = re.sub(r'src="assets/js/main\.js(\?v=[^"]*)?"', f'src="assets/js/main.js?v={stamp(ROOT / "assets/js/main.js")}"', html)

    modules = sorted(p for p in (ROOT / "assets/js").rglob("*.js") if p.name != "main.js")
    imports = {f"./{p.relative_to(ROOT).as_posix()}": f"./{p.relative_to(ROOT).as_posix()}?v={stamp(p)}" for p in modules}
    block = ('<script type="importmap">\n' + json.dumps({"imports": imports}, indent=1) + "\n</script>")
    if '<script type="importmap">' in html:
        html = re.sub(r'<script type="importmap">.*?</script>', lambda _: block, html, flags=re.S)
    else:
        # An import map must come before the first module script.
        html = html.replace('<script type="module"', block + '\n<script type="module"', 1)
    INDEX.write_text(html, encoding="utf-8", newline="\n")
    print(f"Stamped main.css, main.js and {len(imports)} modules in index.html")


if __name__ == "__main__":
    main()
