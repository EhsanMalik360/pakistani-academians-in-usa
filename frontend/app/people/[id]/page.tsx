import type { Metadata } from "next";
import type { CSSProperties, ReactNode } from "react";
import { notFound, permanentRedirect } from "next/navigation";
import Script from "next/script";

import {
  FIELD_SHORT, FUNDERS, LINKS, REFRESH_SECONDS, ROLES, STATUS, checkedOn, countryName, fieldColor, getPerson,
  initials, isHttps, monthYear, placeOf, shortSchool, summary, type Person,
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
  const data = {
    "@context": "https://schema.org",
    "@type": "Person",
    name: p.n,
    url: pageUrl(p.id),
    ...(p.t ? { jobTitle: p.t } : {}),
    worksFor: { "@type": "CollegeOrUniversity", name: p.u },
    ...(p.a?.length ? { alumniOf: p.a.map((name) => ({ "@type": "CollegeOrUniversity", name })) } : {}),
    ...(p.r ? { knowsAbout: p.r } : {}),
    ...(isHttps(p.p) ? { sameAs: [p.p] } : {}),
  };
  return JSON.stringify(data).replace(/</g, "\\u003c");
}

const External = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" /></svg>
);

function Link({ href, children }: { href?: string; children: ReactNode }) {
  return isHttps(href) ? <a href={href} target="_blank" rel="noopener">{children}</a> : <>{children}</>;
}

function Grants({ p }: { p: Person }) {
  const n = p.gr.length;
  const lead = n > 1 ? `Leads ${n === 3 ? "at least 3" : n} active research grants` : "Leads an active research grant";
  return (
    <>
      {lead}, according to public grant records{checkedOn(p.checked.grants)}:
      <ul className="grant-list">
        {p.gr.map((g) => (
          <li key={g.u || g.t}>
            <Link href={g.u}>{g.t}</Link> <span className="muted">{FUNDERS[g.s] || g.s}, until {monthYear(g.e)}</span>
          </li>
        ))}
      </ul>
      Grants often pay for PhD students and research assistants, but this doesn’t mean a funded place is open; ask them.
    </>
  );
}

function Papers({ p }: { p: Person }) {
  const pb = p.pb!;
  return (
    <>
      <ul className="grant-list">
        {pb.w.map((w) => (
          <li key={w.u || w.t}>
            <Link href={w.u}>{w.t}</Link> <span className="muted">{[w.v, w.y].filter(Boolean).join(", ")}</span>
          </li>
        ))}
      </ul>
      From <Link href={pb.a ? `https://openalex.org/authors/${encodeURIComponent(pb.a)}` : undefined}>OpenAlex</Link>, the
      open catalogue of research, matched by name, university and research area{checkedOn(p.checked.publications)}.
      Reading one or two before you write to them makes for a much better first email.
    </>
  );
}

export default async function PersonPage({ params }: Props) {
  const p = await load(params);
  const color = fieldColor(p.c);
  const sourceUrl = p.e || p.p;
  const schoolLink = (s: string) => `/?school=${encodeURIComponent(s)}#directory`;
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
                <p className="eyebrow" style={{ color }}>{FIELD_SHORT[p.c] || p.c}</p>
                <h1 id="person-title" className="person-name">{p.n}</h1>
              </div>
            </div>
            <div>
              <p className="p-title">{p.t}</p>
              <p className="p-where">
                {p.d ? <>{p.d}<br /></> : null}
                <strong>{p.u}</strong> · {placeOf(p)}
              </p>
              <div className="p-badges">
                <span className="badge">{STATUS[p.s] || p.s}</span>
                <span className="badge">{ROLES[p.ro] || p.ro}</span>
                <span className="badge">{LINKS[p.l] || "Connection to Pakistan"}</span>
                {p.m ? <span className="badge badge-mail">Email on profile</span> : null}
                {p.sv ? <span className="badge badge-phd">Accepting PhD students</span> : null}
                {p.gr.length ? <span className="badge badge-grant">Active research grant</span> : null}
              </div>
              <div className="p-actions">
                {isHttps(p.p) || /^http:\/\//.test(p.p) ? (
                  <a className="btn primary" href={p.p} target="_blank" rel="noopener">Open faculty profile <External /></a>
                ) : null}
                <button type="button" className="btn ghost" data-act="link" data-url={pageUrl(p.id)}>
                  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1" /></svg> Copy link
                </button>
              </div>
            </div>

            {p.r ? (
              <section className="p-section"><h2>Research</h2><p>{p.r}</p></section>
            ) : null}

            <section className="p-section">
              <h2>Connection to Pakistan</h2>
              <p className="p-connection">{p.k}</p>
              {p.a?.length ? (
                <ul className="ties" style={{ marginTop: "0.9rem" }}>
                  {p.a.map((s) => (
                    <li key={s}><a className="tie" href={schoolLink(s)}>{s} · see all alumni</a></li>
                  ))}
                </ul>
              ) : null}
              {p.q ? (
                <blockquote className="p-quote">
                  {p.q}
                  <cite>From <a href={sourceUrl} target="_blank" rel="noopener">the public source</a></cite>
                </blockquote>
              ) : p.e ? (
                <p style={{ marginTop: "0.75rem" }}>
                  <a href={p.e} target="_blank" rel="noopener">See the public source</a>
                </p>
              ) : null}
            </section>

            <section className="p-section">
              <h2>At a glance</h2>
              <dl className="p-dl">
                <dt>University</dt><dd>{p.u}</dd>
                {p.d ? <><dt>Department</dt><dd>{p.d}</dd></> : null}
                {p.f ? <><dt>Field as listed</dt><dd>{p.f}</dd></> : null}
                <dt>Country</dt><dd>{countryName(p.co)}</dd>
                {p.region ? <><dt>{p.co === "US" ? "State" : "Region"}</dt><dd>{p.region}</dd></> : null}
                <dt>Role</dt>
                <dd>
                  {ROLES[p.ro] || p.ro}
                  {p.ro === "researcher" ? ". Often a friendly first contact, though they usually can’t admit students on their own." : ""}
                </dd>
                {p.sv ? (
                  <>
                    <dt>PhD students</dt>
                    <dd>
                      Their <a href={p.svUrl || p.p} target="_blank" rel="noopener">{p.svUrl && p.svUrl !== p.p ? "university research profile" : "university profile"}</a>{" "}
                      says “{p.sv}”{checkedOn(p.checked.supervision)}. That usually means they are open to supervising; ask whether funding is available.
                    </dd>
                  </>
                ) : null}
                {p.gr.length ? <><dt>Research funding</dt><dd><Grants p={p} /></dd></> : null}
                {p.pb?.w?.length ? <><dt>Recent papers</dt><dd><Papers p={p} /></dd></> : null}
                <dt>Status</dt>
                <dd>{STATUS[p.s] || p.s}{p.s !== "active" ? ". Less likely to take new students." : ""}</dd>
                <dt>Contact</dt>
                <dd>{p.m ? "Their faculty profile publishes an email address." : "Use the contact details on their faculty profile."} We don’t copy emails here.</dd>
              </dl>
              <p className="p-fix">
                Something out of date? <a className="link-btn" href={`/?fix=${encodeURIComponent(p.id)}`}>Suggest a correction</a>. If this is you, you can also ask to be removed.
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
          <div>
            <h2>Help keep it accurate</h2>
            <p>Listed here? <a href={`/?fix=${encodeURIComponent(p.id)}`}>Ask for a change or removal</a> at any time.</p>
            <p>Titles change, so confirm details on the faculty profile.</p>
          </div>
        </div>
      </footer>
      <div className="toast" id="toast" role="status" aria-live="polite"></div>

      <script type="importmap" dangerouslySetInnerHTML={{ __html: MODULES }} />
      <Script type="module" src={SCRIPT} strategy="afterInteractive" crossOrigin="anonymous" />
    </>
  );
}
