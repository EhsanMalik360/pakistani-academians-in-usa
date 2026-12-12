// The universities pages (/universities/pakistan and /universities/abroad): every university the people in the
// directory teach at, and every Pakistani institution they studied at, with how many people each has.
import { API } from "@/lib/person";

/** How long a built universities page is kept before it's checked against the database again, in seconds. */
export const UNIVERSITIES_REFRESH = 3600;

export type Abroad = { name: string; co: string; n: number; region: string };
export type Studied = { name: string; n: number };
export type Universities = { abroad: Abroad[]; pakistan: Studied[]; people: number };

export async function getUniversities(): Promise<Universities> {
  const r = await fetch(`${API}/api/site/universities.json`, { next: { revalidate: UNIVERSITIES_REFRESH } });
  if (!r.ok) throw new Error(`The API answered ${r.status} for the universities`);
  return r.json();
}

/** Each link opens the directory with just that university chosen, as if picked from its filters. */
export const studiedLink = (name: string) => `/?school=${encodeURIComponent(name)}#directory`;
export const teachLink = (name: string) => `/?uni=${encodeURIComponent(name)}#directory`;

/** "Aga Khan University, Karachi" → ["Aga Khan University", "Karachi"]: the city is shown apart, more quietly.
 *  "UET (campus not stated)" → ["UET", "campus not stated"]. */
export function splitPlace(name: string): [string, string] {
  const m = name.match(/^(.*?),\s*([^,]+)$/) || name.match(/^(.*?)\s*\((campus not stated)\)$/);
  return m ? [m[1], m[2]] : [name, ""];
}
