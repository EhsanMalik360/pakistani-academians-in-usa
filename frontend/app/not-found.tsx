import Script from "next/script";

import { markup } from "@/lib/site";

// The static site's 404 page, unchanged: its own styles and its "Search for …" suggestion.
const STYLE = markup("not-found.css");
const BODY = markup("not-found-body.html");
const SCRIPT = markup("not-found.js.txt");

const ICON =
  "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><rect width='64' height='64' rx='14' fill='%230A1611'/><circle cx='22' cy='38' r='5' fill='%235BC796'/><circle cx='44' cy='24' r='5' fill='%23E0B158'/><path d='M22 38 C 30 20, 36 42, 44 24' stroke='%23E8EFE9' stroke-width='3' fill='none' stroke-linecap='round'/></svg>";

export default function NotFound() {
  return (
    <>
      <title>Page not found | Hum Watan</title>
      <meta name="robots" content="noindex" />
      <meta name="theme-color" content="#08130E" />
      <link rel="icon" href={ICON} />
      <link rel="preconnect" href="https://fonts.googleapis.com" />
      <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
      <link
        rel="stylesheet"
        precedence="default"
        href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,500;1,9..144,500&family=IBM+Plex+Mono:wght@500&family=IBM+Plex+Sans:wght@400;600&display=swap"
      />
      <style dangerouslySetInnerHTML={{ __html: STYLE }} />
      <div id="humwatan-404" style={{ display: "contents" }} dangerouslySetInnerHTML={{ __html: BODY }} />
      {/* Offers "Search for …" from the missing address. Runs once React has taken over the page. */}
      <Script id="not-found-search" strategy="afterInteractive" dangerouslySetInnerHTML={{ __html: SCRIPT }} />
    </>
  );
}
