import type { Metadata } from "next";
import { notFound } from "next/navigation";
import Script from "next/script";

import { Footer, Header, ICON, PageHead } from "@/lib/chrome";
import { COUNTRIES, countryName } from "@/lib/person";
import { SITE_URL, moduleMap, stamped } from "@/lib/site";
import {
  getUniversities, splitPlace, studiedLink, teachLink, type Abroad, type Universities,
} from "@/lib/universities";

// Built when first asked for, then refreshed in the background every hour, like the profile pages.
export const revalidate = 3600; // keep equal to UNIVERSITIES_REFRESH (lib/universities.ts)
export async function generateStaticParams() {
  return []; // none at build time: the build doesn't need the API
}

const GROUPS = {
  abroad: {
    title: "Universities abroad where Pakistani academics teach | Hum Watan",
    heading: "Where they teach",
    tab: "Teaching abroad",
    describe: (d: Universities) =>
      `The ${d.abroad.length} universities in ${listOf(countriesOf(d.abroad).map(([co]) => inCountry(co)))} ` +
      `where academics with roots in Pakistan teach and research, with how many of each are in the Hum Watan directory.`,
  },
  pakistan: {
    title: "Pakistani universities and their alumni teaching abroad | Hum Watan",
    heading: "Where they studied in Pakistan",
    tab: "Studied in Pakistan",
    describe: (d: Universities) =>
      `The ${d.pakistan.length} universities and colleges in Pakistan where academics now teaching and researching ` +
      `abroad studied, with how many of each one’s alumni are in the Hum Watan directory.`,
  },
} as const;
type Group = keyof typeof GROUPS;

type Props = { params: Promise<{ group: string }> };

const SCRIPT = stamped("/assets/js/universities.js");
const MODULES = moduleMap();
const pageUrl = (g: Group) => `${SITE_URL}universities/${g}`;
const fmt = (n: number) => n.toLocaleString("en-US");
/** "in the United States", "in Canada". */
const inCountry = (co: string) => (co === "US" || co === "GB" ? "the " : "") + countryName(co);
const listOf = (xs: string[]) => (xs.length > 1 ? `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}` : xs[0] || "");

/** The countries in the order of how many people teach there, each with its universities. */
function countriesOf(abroad: Abroad[]): [string, Abroad[]][] {
  const by = new Map<string, Abroad[]>();
  for (const u of abroad) by.set(u.co, [...(by.get(u.co) || []), u]);
  const people = (us: Abroad[]) => us.reduce((n, u) => n + u.n, 0);
  return [...by].sort(([a, x], [b, y]) => people(y) - people(x) || a.localeCompare(b));
}

/** A long list (the United States has hundreds) in blocks by first letter, so it reads down a short block at a time. */
const LETTERS_FROM = 60;
function byLetter(us: Abroad[]): [string, Abroad[]][] {
  const by = new Map<string, Abroad[]>();
  for (const u of us) {
    const l = u.name.normalize("NFD")[0].toUpperCase();
    const key = /[A-Z]/.test(l) ? l : "#";
    by.set(key, [...(by.get(key) || []), u]);
  }
  return [...by];
}

async function load(params: Props["params"]): Promise<Group> {
  const { group } = await params;
  if (!(group in GROUPS)) notFound();
  return group as Group;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const g = await load(params);
  const { title } = GROUPS[g];
  const description = GROUPS[g].describe(await getUniversities());
  return {
    title,
    description,
    alternates: { canonical: pageUrl(g) },
    openGraph: { title, description, type: "website", url: pageUrl(g), siteName: "Hum Watan" },
    twitter: { card: "summary", title, description },
    icons: { icon: ICON },
  };
}

function Item({ name, n, place, href, what }: { name: string; n: number; place: string; href: string; what: string }) {
  return (
    <li data-find={`${name} ${place}`.toLowerCase()}>
      <a href={href} title={`See the ${n === 1 ? "person" : `${fmt(n)} people`} in the directory who ${what}`}>
        <span className="u-name">{name}{place ? <span className="u-place">{place}</span> : null}</span>
        <span className="u-n">{fmt(n)}</span>
      </a>
    </li>
  );
}

export default async function UniversitiesPage({ params }: Props) {
  const g = await load(params);
  const d = await getUniversities();
  const countries = countriesOf(d.abroad);
  const total = g === "pakistan" ? d.pakistan.length : d.abroad.length;
  return (
    <>
      <PageHead />
      <a className="skip" href="#universities">Skip to the list</a>
      <Header current="universities" />

      <main className="unis-page" id="universities">
        <div className="wrap">
          <div className="unis-head">
            <p className="eyebrow">Universities</p>
            <h1>{GROUPS[g].heading}</h1>
            <p className="unis-lede">
              {g === "pakistan" ? (
                <>The {fmt(total)} universities and colleges in Pakistan where the academics in this directory studied.
                  Open one to see its alumni now teaching and researching abroad.</>
              ) : (
                <>The {fmt(total)} universities where the academics in this directory teach and research, in{" "}
                  {listOf(countries.map(([co]) => inCountry(co)))}. Open one to see everyone listed there.</>
              )}
            </p>
            <nav className="seg unis-switch" aria-label="Universities">
              {(Object.keys(GROUPS) as Group[]).map((k) => (
                <a key={k} href={`/universities/${k}`} aria-current={k === g ? "page" : undefined}>{GROUPS[k].tab}</a>
              ))}
            </nav>
          </div>

          <div className="unis-tools">
            <input type="search" className="facet-search unis-find" placeholder="Find a university" aria-label="Find a university"
              data-total={total} hidden />
            <p className="unis-count" aria-live="polite">
              <b>{fmt(total)}</b> {g === "pakistan" ? "universities and colleges" : "universities"}
            </p>
          </div>

          {g === "pakistan" ? (
            <ul className="unis-list">
              {d.pakistan.map((u) => {
                const [name, place] = splitPlace(u.name);
                return <Item key={u.name} name={name} place={place} n={u.n} href={studiedLink(u.name)} what={`studied at ${u.name}`} />;
              })}
            </ul>
          ) : (
            <>
              <nav className="unis-jump" aria-label="Countries">
                {countries.map(([co, us]) => (
                  <a key={co} href={`#${co.toLowerCase()}`}>{COUNTRIES[co]?.name || co} <span>{fmt(us.length)}</span></a>
                ))}
              </nav>
              {countries.map(([co, us]) => (
                <section key={co} className="unis-group" id={co.toLowerCase()} aria-labelledby={`h-${co}`} data-block>
                  <h2 id={`h-${co}`}>{countryName(co)} <span>{fmt(us.length)} {us.length === 1 ? "university" : "universities"}</span></h2>
                  {(us.length > LETTERS_FROM ? byLetter(us) : [["", us] as [string, Abroad[]]]).map(([letter, part]) => (
                    <div key={letter} className="unis-block" data-block>
                      {letter ? <h3 className="unis-letter">{letter}</h3> : null}
                      <ul className="unis-list">
                        {part.map((u) => (
                          <Item key={u.name} name={u.name} place={u.region} n={u.n} href={teachLink(u.name)} what={`teach at ${u.name}`} />
                        ))}
                      </ul>
                    </div>
                  ))}
                </section>
              ))}
            </>
          )}
          <p className="unis-none" hidden>No university matches that. Try part of its name, or its city.</p>
        </div>
      </main>

      <Footer />

      <script type="importmap" dangerouslySetInnerHTML={{ __html: MODULES }} />
      <Script type="module" src={SCRIPT} strategy="afterInteractive" crossOrigin="anonymous" />
    </>
  );
}
