// What every page besides the home page shares: the icon, fonts and stylesheet, the header bar and the footer.
// They match the home page's own (app/home-body.html), so moving between pages feels like one site.
import { stamped } from "@/lib/site";

export const ICON =
  "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><rect width='64' height='64' rx='14' fill='%230A1611'/><circle cx='22' cy='38' r='5' fill='%235BC796'/><circle cx='44' cy='24' r='5' fill='%23E0B158'/><path d='M22 38 C 30 20, 36 42, 44 24' stroke='%23E8EFE9' stroke-width='3' fill='none' stroke-linecap='round'/></svg>";
const CSS = stamped("/assets/css/main.css");

/** The universities pages open on where they teach abroad. */
export const UNIVERSITIES = "/universities/abroad";

export function PageHead() {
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
    </>
  );
}

export function Header({ current }: { current?: "universities" | "directory" }) {
  return (
    <header className="nav" id="nav" data-over="page">
      <div className="nav-inner">
        <a className="brand" href="/" aria-label="Hum Watan, home">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 32 32"><circle cx="9" cy="20" r="3.2" /><circle cx="23" cy="11" r="3.2" /><path d="M9 20 C 14 8, 18 24, 23 11" /></svg>
          </span>
          <span className="brand-word">Hum Watan</span>
          <span className="brand-urdu" lang="ur" aria-hidden="true">ہم وطن</span>
        </a>
        <nav className="nav-links" aria-label="Sections">
          <a href="/#bridge">Bridge</a>
          <a href="/#map">Map</a>
          <a href="/directory" aria-current={current === "directory" ? "true" : undefined}>Directory</a>
          <a href={UNIVERSITIES} aria-current={current === "universities" ? "true" : undefined}>Universities</a>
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
  );
}

/** `help`: the "Help keep it accurate" column, which the page's script fills in (as on the home page). */
export function Footer({ help = false }: { help?: boolean }) {
  return (
    <footer className="footer">
      <div className="wrap footer-grid">
        <div>
          <a className="brand" href="/"><span className="brand-word">Hum Watan</span><span className="brand-urdu" lang="ur" aria-hidden="true">ہم وطن</span></a>
          <p>A volunteer directory to help students in Pakistan reach academics abroad. Not affiliated with any university.</p>
        </div>
        {help ? (
          <div>
            <h2>Help keep it accurate</h2>
            <p id="suggest-line"></p>
            <p id="updated"></p>
          </div>
        ) : null}
        <div>
          <h2>Browse by university</h2>
          <p><a href="/universities/abroad">Where they teach abroad</a></p>
          <p><a href="/universities/pakistan">Where they studied in Pakistan</a></p>
        </div>
      </div>
    </footer>
  );
}
