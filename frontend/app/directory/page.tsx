// The directory on its own page: the search, filters and cards that used to sit halfway down the home page. The
// same scripts run it (public/assets/js/main.js starts what each page has), and the home page's searches and clicks
// lead here with their filters in the address (/directory?school=…).
import type { Metadata, Viewport } from "next";
import Script from "next/script";

import { Footer, Header, PageHead } from "@/lib/chrome";
import { SITE_URL, markup, moduleHead, pageTail, stamped } from "@/lib/site";

const DESCRIPTION =
  "Search every professor and researcher in Hum Watan by name, research topic or university, and narrow it down by field, country and the Pakistani university they attended.";

export const metadata: Metadata = {
  title: "Directory | Hum Watan: professors abroad with roots in Pakistan",
  description: DESCRIPTION,
  openGraph: {
    title: "The Hum Watan directory",
    description: DESCRIPTION,
    type: "website",
    url: `${SITE_URL}directory`,
  },
  alternates: { canonical: `${SITE_URL}directory` },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: "#0A1611",
};

// Read once, when the page is built.
const BODY = markup("directory-body.html");
const TAIL = pageTail();
const MAIN = stamped("/assets/js/main.js");
const MODULES = moduleHead();

export default function Directory() {
  return (
    <>
      <PageHead />
      <a className="skip" href="#directory">Skip to the directory</a>
      <Header current="directory" />
      {/* Before any module loads: the import map, and every module asked for at once (lib/site.ts). */}
      <div style={{ display: "contents" }} dangerouslySetInnerHTML={{ __html: MODULES }} />
      <div id="humwatan" style={{ display: "contents" }} dangerouslySetInnerHTML={{ __html: BODY }} />
      <Footer help />
      <div style={{ display: "contents" }} dangerouslySetInnerHTML={{ __html: TAIL }} />
      <Script type="module" src={MAIN} strategy="afterInteractive" crossOrigin="anonymous" />
    </>
  );
}
