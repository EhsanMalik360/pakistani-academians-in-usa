// One person's profile page: the data the API sends (/api/site/person/<id>.json) and the words and labels the
// side panel has always used (assets/js/store.js, panel.js and utils.js), so the page reads the same.

export const API = (process.env.HUMWATAN_API_URL || "http://127.0.0.1:8010").replace(/\/$/, "");

/** How long a built profile page is kept before it's checked against the database again, in seconds. */
export const REFRESH_SECONDS = 600;

export type Grant = { s: string; t: string; e: string; u: string };
export type ResearchSite = "scholar" | "researchgate" | "academia";
/** The research profiles we link to, in the order they're shown. */
export const RESEARCH_SITES: [ResearchSite, string][] = [
  ["scholar", "Google Scholar"],
  ["researchgate", "ResearchGate"],
  ["academia", "Academia.edu"],
];
export type Similar = { id: string; n: string; u: string; c: string; a: string[] };

export type Person = {
  id: string;
  n: string; // name
  u: string; // university
  d?: string; // department
  t?: string; // title
  c: string; // field
  r?: string; // research
  k?: string; // connection to Pakistan
  a?: string[]; // Pakistani institutions attended
  w?: string[]; // Pakistani institutions worked at
  s: string; // status
  p: string; // profile link
  e?: string; // source for the Pakistan connection
  f?: string; // field as listed
  l: string; // link type
  q?: string; // quote from the source
  co: string;
  st?: string;
  ro: string;
  m: number;
  sv: string;
  svUrl: string;
  gr: Grant[];
  rp?: Partial<Record<ResearchSite, string>>; // research profiles found (only those)
  hd?: number; // 1: they asked to show only their name, university, field and faculty profile link
  sim: Similar[];
  checked: { supervision?: string; grants?: string };
  updated: string;
  region: string;
};

/** Everything about one person, or null if there's no one at that address. Old addresses answer with the
 *  person's current one (id differs from what was asked). */
export async function getPerson(id: string): Promise<Person | null> {
  const r = await fetch(`${API}/api/site/person/${encodeURIComponent(id)}.json`, {
    next: { revalidate: REFRESH_SECONDS },
  });
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(`The API answered ${r.status} for ${id}`);
  return r.json();
}

// The fields in the page's own order, which sets each one's colour (--f0 ... --f8).
export const FIELDS = [
  "Medicine and public health",
  "Computer science",
  "Engineering",
  "Natural sciences and mathematics",
  "Economics and finance",
  "Business and management",
  "Humanities and social sciences",
  "Education",
  "Law",
];
export const FIELD_SHORT: Record<string, string> = {
  "Medicine and public health": "Medicine & health",
  "Computer science": "Computer science",
  Engineering: "Engineering",
  "Natural sciences and mathematics": "Sciences & maths",
  "Economics and finance": "Economics & finance",
  "Business and management": "Business",
  "Humanities and social sciences": "Humanities & social sci.",
  Education: "Education",
  Law: "Law",
};
export const LINKS: Record<string, string> = {
  born: "Born in Pakistan",
  origin: "Pakistani heritage",
  educated: "Studied in Pakistan",
  multiple: "Several ties",
  worked: "Worked in Pakistan",
};
export const STATUS: Record<string, string> = {
  active: "Active faculty",
  emeritus: "Emeritus",
  adjunct: "Adjunct",
  visiting: "Visiting",
};
export const ROLES: Record<string, string> = { professor: "Professor", lecturer: "Lecturer", researcher: "Researcher" };
export const COUNTRIES: Record<string, { name: string; short: string }> = {
  US: { name: "United States", short: "USA" },
  GB: { name: "United Kingdom", short: "UK" },
  CA: { name: "Canada", short: "Canada" },
  DE: { name: "Germany", short: "Germany" },
  AU: { name: "Australia", short: "Australia" },
  KR: { name: "South Korea", short: "Korea" },
};
export const FUNDERS: Record<string, string> = { NIH: "NIH", NSF: "NSF", UKRI: "UKRI", ARC: "the Australian Research Council" };

export const countryName = (co: string) => COUNTRIES[co]?.name || co;
export const fieldColor = (c: string) => {
  if (!c) return "var(--muted)"; // they chose to show only their name
  const i = FIELDS.indexOf(c);
  return `var(--f${(i === -1 ? FIELDS.length : i) % 9})`;
};
/** "Texas, USA", "Ontario, Canada", or just the country. */
export const placeOf = (p: Person) => [p.region, COUNTRIES[p.co]?.short || p.co].filter(Boolean).join(", ");

export function initials(name: string): string {
  const words = name
    .replace(/\(.*?\)/g, " ")
    .replace(/\b(Dr|Prof|Mr|Ms|Mrs)\.?\s/gi, " ")
    .split(/\s+/)
    .filter((w) => /^[A-Za-z]/.test(w) && !/^[A-Z]\.?$/.test(w));
  if (!words.length) return name.slice(0, 2).toUpperCase();
  return (words[0][0] + (words.length > 1 ? words[words.length - 1][0] : "")).toUpperCase();
}

export const shortSchool = (s: string) => s.replace(/,\s*[^,]+$/, "").replace(/\s*\(campus not stated\)/, "");

/** "December 2026", from an ISO date. */
export function monthYear(iso?: string | null): string {
  const d = iso ? new Date(iso + "T00:00:00Z") : null;
  return d && !isNaN(d.getTime()) ? d.toLocaleDateString("en-GB", { month: "long", year: "numeric", timeZone: "UTC" }) : "";
}
export const checkedOn = (iso?: string | null) => (monthYear(iso) ? ` (checked ${monthYear(iso)})` : "");

export const isHttps = (u?: string) => /^https:\/\//.test(u || "");

/** A sentence for search results and link previews: who they are, where, and their tie to Pakistan. */
export function summary(p: Person): string {
  if (p.hd) return `${p.n}, an academic abroad with roots in Pakistan, listed in the Hum Watan directory.`;
  const role = p.t || ROLES[p.ro] || "Academic";
  const ties = p.hd ? "" : p.a?.length ? `Studied at ${p.a.slice(0, 2).map(shortSchool).join(" and ")}` : LINKS[p.l] || "";
  const research = p.r ? ` Research: ${p.r}` : "";
  const text = `${role} at ${p.u}, ${placeOf(p)}.${ties ? ` ${ties}.` : ""}${research}`;
  return text.length > 300 ? text.slice(0, 297).replace(/\s+\S*$/, "") + "…" : text;
}
