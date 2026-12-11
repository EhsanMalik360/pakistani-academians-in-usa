import type { Metadata } from "next";
import type { CSSProperties, ReactNode } from "react";
import { notFound, permanentRedirect } from "next/navigation";
import Script from "next/script";

import {
  FIELD_SHORT, FUNDERS, LINKS, RESEARCH_SITES, ROLES, STATUS, checkedOn, fieldColor, getPerson, initials, isHttps, monthYear,
  placeOf, shortSchool, summary, type Person,
} from "@/lib/person";
import { SITE_URL, moduleMap, stamped } from "@/lib/site";

// Each profile is built when first asked for, then kept and refreshed in the background every few minutes.
export const revalidate = 600;
export async function generateStaticParams() {
  return []; // none at build time: the build doesn't need the API, and 2,900 pages would slow every deploy
}

type Props = { params: Promise<{ id: string }> };

const ICON =
  "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><rect width='64' height='64' rx='14' fill='%230A1611'/><circle cx='22' cy='38' r='5' fill='%235BC796'/><circle cx='44' cy='24' r='5' fill='%23E0B158'/><path d='M22 38 C 30 20, 36 42, 44 24' stroke='%23E8EFE9' stroke-width='3' fill='none' stroke-linecap='round'/></svg>";
const CSS = stamped("/assets/css/main.css");
const SCRIPT = stamped("/assets/js/person.js");
const MODULES = moduleMap();

const pageUrl = (id: string) => `${SITE_URL}people/${encodeURIComponent(id)}`;

async function load(params: Props["params"]): Promise<Person> {
  const { id } = await params;
  const p = await getPerson(id);
  if (!p) notFound();
  if (p.id !== id) permanentRedirect(`/people/${encodeURIComponent(p.id)}`);
  return p;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const p = await load(params);
  const title = `${p.n}, ${p.t || ROLES[p.ro] || "academic"} at ${p.u} | HumWatan`;
  const description = summary(p);
  return {
    title,
    description,
    alternates: { canonical: pageUrl(p.id) },
    openGraph: { title: `${p.n} | HumWatan`, description, type: "profile", url: pageUrl(p.id), siteName: "HumWatan" },
    twitter: { card: "summary", title: `${p.n} | HumWatan`, description },
    icons: { icon: ICON },
  };
}

/** What search engines read about the person (schema.org), from the same public facts the page shows. */
function structured(p: Person): string {
  const base = {
    "@context": "https://schema.org",
    "@type": "Person",
    name: p.n,
    url: pageUrl(p.id),
    ...(p.t ? { jobTitle: p.t } : {}),
    worksFor: { "@type": "CollegeOrUniversity", name: p.u },
    ...(p.a?.length ? { alumniOf: p.a.map((name) => ({ "@type": "CollegeOrUniversity", name })) } : {}),
    ...(p.r ? { knowsAbout: p.r } : {}),
  };
  const same = [p.p, ...RESEARCH_SITES.map(([site]) => p.rp?.[site])].filter((u): u is string => isHttps(u));
  const data = same.length ? { ...base, sameAs: same } : base;
  return JSON.stringify(data).replace(/</g, "\\u003c");
}

const External = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" /></svg>
);

function Link({ href, children }: { href?: string; children: ReactNode }) {
  return isHttps(href) ? <a href={href} target="_blank" rel="noopener">{children}</a> : <>{children}</>;
}

function Grants({ p }: { p: Person }) {
  return (
    <>
      <p>
        From public grant records{checkedOn(p.checked.grants)}. Grants often pay for PhD students and research assistants,
        but this doesn’t mean a funded place is open; ask them.
      </p>
      <ul className="grant-list">
        {p.gr.map((g) => (
          <li key={g.u || g.t}>
            <Link href={g.u}>{g.t}</Link> <span className="muted">{FUNDERS[g.s] || g.s}, until {monthYear(g.e)}</span>
          </li>
        ))}
      </ul>
    </>
  );
}

export default async function PersonPage({ params }: Props) {
  const p = await load(params);
  const color = fieldColor(p.c);
  const source = (p.e || "").split(/\s*;\s*/).find(isHttps) || "";
  const sourceUrl = source || p.p;
  const schoolLink = (s: string) => `/?school=${encodeURIComponent(s)}#directory`;
  // The field as their university lists it, when it says more than the broad field and the department.
  const listed = p.f && ![p.c, FIELD_SHORT[p.c] || "", p.d || ""].some((x) => x.toLowerCase().includes(p.f!.toLowerCase())) ? p.f : "";
  const broad = FIELD_SHORT[p.c] || p.c;
  // "Engineering · Electrical engineering" would say it twice: the listed field alone is enough then.
  const fieldLabel = listed && listed.toLowerCase().includes(broad.toLowerCase()) ? <>{listed}</> : (
    <>{broad}{listed ? <span className="p-listed"> · {listed}</span> : null}</>
  );
  const has = (text: string | undefined, part: string) => !!text && text.toLowerCase().includes(part.toLowerCase());
  // A department or status the title (or listed field) already gives isn't said again.
  const department = p.d && !has(p.t, p.d) && !has(listed, p.d) ? p.d : "";
  const status = STATUS[p.s] || p.s;
  const showStatus = p.s !== "active" && !has(p.t, status.slice(0, 6));
  const hasProfile = isHttps(p.p) || /^http:\/\//.test(p.p);
  // Only the research profiles we found, as plain buttons beside the faculty profile: none stands out as missing.
  const research = RESEARCH_SITES.filter(([site]) => isHttps(p.rp?.[site])).map(([site, label]) => [site, label, p.rp![site]!] as const);
  const studied = p.a || [];
  const worked = studied.length ? [] : p.w || [];
  // The connection line is usually just "Studied at …" or "Worked at …": the institutions below say that already.
  const connection = /^(Studied|Worked) at /.test(p.k || "") && (studied.length || worked.length) ? "" : p.k || LINKS[p.l];
  return (
    <>
      <link rel="icon" href={ICON} />
      <link rel="preconnect" href="https://fonts.googleapis.com" />
      <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
      <link
        rel="stylesheet"
        precedence="default"
        href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400..700;1,9..144,400..600&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:ital,wght@0,400;0,500;0,600;1,400&display=swap"
      />
      <link
        rel="stylesheet"
        precedence="default"
        href="https://fonts.googleapis.com/css2?family=Noto+Nastaliq+Urdu:wght@600&text=%DB%81%D9%85%20%D9%88%D8%B7%D9%86&display=swap"
      />
      <link rel="stylesheet" precedence="default" href={CSS} />
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: structured(p) }} />

      <a className="skip" href="#person">Skip to the profile</a>
      <header className="nav" id="nav" data-over="page">
        <div className="nav-inner">
          <a className="brand" href="/" aria-label="HumWatan, home">
            <span className="brand-mark" aria-hidden="true">
              <svg viewBox="0 0 32 32"><circle cx="9" cy="20" r="3.2" /><circle cx="23" cy="11" r="3.2" /><path d="M9 20 C 14 8, 18 24, 23 11" /></svg>
            </span>
            <span className="brand-word">HumWatan</span>
            <span className="brand-urdu" lang="ur" aria-hidden="true">ہم وطن</span>
          </a>
          <nav className="nav-links" aria-label="Sections">
            <a href="/#bridge">Bridge</a>
            <a href="/#map">Map</a>
            <a href="/#directory">Directory</a>
            <a href="/#about">About</a>
          </nav>
          <div className="nav-actions">
            <button type="button" className="nav-btn icon" id="theme-toggle" aria-label="Switch colour theme">
              <svg className="i-sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.2" /><path d="M12 2.5v2.2M12 19.3v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6" /></svg>
              <svg className="i-moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" /></svg>
            </button>
          </div>
        </div>
      </header>

      <main className="person-page" id="person">
        <div className="wrap person-wrap">
          <a className="person-back" href="/#directory" data-back>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 6-6 6 6 6" /></svg>Back to the directory
          </a>
          <article className="person" aria-labelledby="person-title">
            <div className="p-head" style={{ "--fc": color } as CSSProperties}>
              <span className="avatar" aria-hidden="true">{initials(p.n)}</span>
              <div>
                <p className="eyebrow" style={{ color }}><span>{fieldLabel}</span></p>
                <h1 id="person-title" className="person-name">{p.n}</h1>
              </div>
            </div>
            <div>
              <p className="p-title">
                {p.t}
                {showStatus ? <> <span className="badge">{status}</span></> : null}
              </p>
              <p className="p-where">
                {department ? <>{department}<br /></> : null}
                <strong>{p.u}</strong> · {placeOf(p)}
              </p>
              {hasProfile || research.length ? (
                <div className="p-actions">
                  {hasProfile ? (
                    <a className="btn primary" href={p.p} target="_blank" rel="noopener">Open faculty profile <External /></a>
                  ) : null}
                  {research.map(([site, label, url]) => (
                    <a key={site} className="btn" href={url} target="_blank" rel="noopener" title={`Their ${label} profile`}>
                      {label} <External />
                    </a>
                  ))}
                </div>
              ) : null}
            </div>

            {p.r ? (
              <section className="p-section"><h2>Research</h2><p>{p.r}</p></section>
            ) : null}

            <section className="p-section">
              <h2>Connection to Pakistan</h2>
              {connection ? <p className="p-connection">{connection}</p> : null}
              {studied.length ? (
                <>
                  <p className="p-lead">Studied at</p>
                  <ul className="ties">
                    {studied.map((s) => (
                      <li key={s}><a className="tie" href={schoolLink(s)} title={`See everyone who studied at ${s}`}>{s}</a></li>
                    ))}
                  </ul>
                  <p className="p-hint">Open one to see everyone else here who studied there.</p>
                </>
              ) : worked.length ? (
                <>
                  <p className="p-lead">Worked at</p>
                  <ul className="ties">
                    {worked.map((s) => <li key={s}><span className="tie plain">{s}</span></li>)}
                  </ul>
                </>
              ) : null}
              {p.q ? (
                <blockquote className="p-quote">
                  {p.q}
                  <cite>From <a href={sourceUrl} target="_blank" rel="noopener">the public source</a></cite>
                </blockquote>
              ) : source ? (
                <p className="p-source"><a href={source} target="_blank" rel="noopener">See the public source</a></p>
              ) : null}
            </section>

            {p.sv ? (
              <section className="p-section">
                <h2>PhD students</h2>
                <p>
                  Their <a href={p.svUrl || p.p} target="_blank" rel="noopener">{p.svUrl && p.svUrl !== p.p ? "university research profile" : "university profile"}</a>{" "}
                  says “{p.sv}”{checkedOn(p.checked.supervision)}. That usually means they are open to supervising; ask whether
                  funding is available.
                </p>
              </section>
            ) : null}

            {p.gr.length ? (
              <section className="p-section"><h2>Research funding</h2><Grants p={p} /></section>
            ) : null}

            <section className="p-section">
              <h2>Before you write</h2>
              <ul className="p-notes">
                <li>
                  {p.m ? "Their faculty profile lists an email address." : "Use the contact details on their faculty profile."} We
                  don’t copy emails here.
                </li>
                {p.ro === "researcher" ? (
                  <li>As a researcher, they are often a friendly first contact, though they usually can’t admit students on their own.</li>
                ) : null}
                {p.s !== "active" ? (
                  <li>As {status.toLowerCase()} faculty, they are less likely to take new students.</li>
                ) : null}
                <li>Titles change, so confirm the details on their faculty profile.</li>
              </ul>
              <p className="p-fix">
                Something out of date, or is this you? <a className="link-btn" href={`/?fix=${encodeURIComponent(p.id)}`}>Ask for a change or removal</a>.
              </p>
            </section>

            {p.sim.length ? (
              <section className="p-section">
                <h2>You might also look at</h2>
                <div className="similar">
                  {p.sim.map((x) => (
                    <a key={x.id} href={`/people/${encodeURIComponent(x.id)}`} style={{ "--fc": fieldColor(x.c) } as CSSProperties}>
                      <span className="avatar" aria-hidden="true">{initials(x.n)}</span>
                      <span><strong>{x.n}</strong><span>{x.u}{x.a?.[0] ? " · " + shortSchool(x.a[0]) : ""}</span></span>
                    </a>
                  ))}
                </div>
              </section>
            ) : null}
          </article>
        </div>
      </main>

      <footer className="footer">
        <div className="wrap footer-grid">
          <div>
            <a className="brand" href="/"><span className="brand-word">HumWatan</span><span className="brand-urdu" lang="ur" aria-hidden="true">ہم وطن</span></a>
            <p>A volunteer directory to help students in Pakistan reach academics abroad. Not affiliated with any university.</p>
          </div>
        </div>
      </footer>

      <script type="importmap" dangerouslySetInnerHTML={{ __html: MODULES }} />
      <Script type="module" src={SCRIPT} strategy="afterInteractive" crossOrigin="anonymous" />
    </>
  );
}
