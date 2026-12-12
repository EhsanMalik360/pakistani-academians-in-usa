import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";

/** The public address of the site, for the canonical link, sitemap and robots.txt. Set SITE_URL when the domain changes. */
export const SITE_URL = (process.env.SITE_URL || "https://humwatan.org/").replace(/\/?$/, "/");

/** The site's original markup, kept as plain HTML files so the page stays byte-for-byte what it was. */
export function markup(file: string): string {
  return readFileSync(path.join(process.cwd(), "app", file), "utf8");
}

/** The end of the home page: the side panel, the message toast, the forms' settings and the data scripts. The
 *  directory page uses the same, so it is written once. */
export function pageTail(): string {
  const home = markup("home-body.html");
  const at = home.indexOf("<!-- Side panel");
  if (at < 0) throw new Error("app/home-body.html has lost its <!-- Side panel --> marker");
  return home.slice(at);
}

/** Where the forms are emailed (a FormSubmit alias), read from the home page's HUMWATAN_CONFIG so it's set in one
 *  place. */
export const FORM_TO = markup("home-body.html").match(/submitTo:\s*"([^"]*)"/)?.[1] || "";

/** A file in public/ with a stamp of its content (?v=...), so its address changes exactly when the file does.
 *  Stamped addresses are cached for a year (next.config.mjs): a returning visitor's phone asks for nothing again. */
export function stamped(url: string): string {
  const hash = createHash("sha1").update(readFileSync(path.join(process.cwd(), "public", url))).digest("hex");
  return `${url}?v=${hash.slice(0, 8)}`;
}

/** The stamped address of a module and of every module it imports, and they import, and so on. */
function moduleTree(entry = "/assets/js/main.js"): string[] {
  const root = path.join(process.cwd(), "public");
  const seen = new Set<string>();
  const visit = (url: string) => {
    if (seen.has(url)) return;
    seen.add(url);
    const src = readFileSync(path.join(root, url), "utf8");
    for (const m of src.matchAll(/^\s*import\s[^;]*?from\s+"(\.[^"]+)"|^\s*import\s+"(\.[^"]+)"/gm))
      visit(path.posix.join(path.posix.dirname(url), m[1] || m[2]));
  };
  visit(entry);
  return [...seen].map(stamped);
}

/** An import map that sends every module in public/assets/js to its stamped address, the ones main.js
 *  imports and the ones they load later alike. */
export function moduleMap(): string {
  const root = path.join(process.cwd(), "public");
  const imports: Record<string, string> = {};
  const walk = (dir: string) => {
    for (const e of readdirSync(path.join(root, dir), { withFileTypes: true })) {
      const rel = `${dir}/${e.name}`;
      if (e.isDirectory()) walk(rel);
      else if (e.name.endsWith(".js")) imports[`/${rel}`] = stamped(`/${rel}`);
    }
  };
  walk("assets/js");
  return JSON.stringify({ imports });
}

/** The import map, then a modulepreload for every module main.js needs, as plain HTML for the top of the page: the
 *  browser fetches them all at once, with the page, instead of one level of imports at a time once main.js runs.
 *  The map must come first (a browser ignores an import map once any module has started loading), which is why
 *  this isn't left to React, which would move the preloads into the <head>. */
export function moduleHead(): string {
  const preloads = moduleTree().map((url) => `<link rel="modulepreload" href="${url}" crossorigin="anonymous">`);
  return `<script type="importmap">${moduleMap()}</script>\n` + preloads.join("\n");
}
