import { readFileSync } from "node:fs";
import path from "node:path";

/** The public address of the site, for the canonical link, sitemap and robots.txt. Set SITE_URL when the domain changes. */
export const SITE_URL = (process.env.SITE_URL || "https://ehsanmalik360.github.io/pakistani-academians-in-usa/").replace(/\/?$/, "/");

/** The site's original markup, kept as plain HTML files so the page stays byte-for-byte what it was. */
export function markup(file: string): string {
  return readFileSync(path.join(process.cwd(), "app", file), "utf8");
}
