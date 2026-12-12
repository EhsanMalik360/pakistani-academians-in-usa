import type { Metadata, Viewport } from "next";
import Script from "next/script";

import { SITE_URL, markup, moduleHead, stamped } from "@/lib/site";

const ICON =
  "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><rect width='64' height='64' rx='14' fill='%230A1611'/><circle cx='22' cy='38' r='5' fill='%235BC796'/><circle cx='44' cy='24' r='5' fill='%23E0B158'/><path d='M22 38 C 30 20, 36 42, 44 24' stroke='%23E8EFE9' stroke-width='3' fill='none' stroke-linecap='round'/></svg>";

export const metadata: Metadata = {
  title: "Hum Watan | Professors abroad with roots in Pakistan, a directory for students",
  description:
    "Find professors and researchers in the US, UK, Canada, Germany, Australia and South Korea who were born, raised, educated or worked in Pakistan. Search by the Pakistani university they attended, their field and where they teach, then write a strong first email.",
  openGraph: {
    title: "Hum Watan | Professors abroad with roots in Pakistan",
    description:
      "A free directory for Pakistani students: find academics in six countries who studied at your university, including Aga Khan, King Edward, UET, NUST, COMSATS, LUMS, Punjab University and more.",
    type: "website",
    url: SITE_URL,
  },
  alternates: { canonical: SITE_URL },
  icons: { icon: ICON },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: "#0A1611",
};

// Read once, when the page is built.
const BODY = markup("home-body.html");
const CSS = stamped("/assets/css/main.css");
const MAIN = stamped("/assets/js/main.js");
const MODULES = moduleHead();

export default function Home() {
  return (
    <>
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
      {/* Before any module loads: the stamped address of each one, so browsers can keep them, and all of them asked
          for at once. */}
      <div style={{ display: "contents" }} dangerouslySetInnerHTML={{ __html: MODULES }} />
      {/* The original page, unchanged. `display: contents` keeps this wrapper out of the layout. */}
      <div id="humwatan" style={{ display: "contents" }} dangerouslySetInnerHTML={{ __html: BODY }} />
      <Script type="module" src={MAIN} strategy="afterInteractive" crossOrigin="anonymous" />
    </>
  );
}
