import type { ReactNode } from "react";

// Applies the saved light/dark choice before the page paints, exactly as the static site did.
const THEME_SCRIPT = `
  (function () {
    try {
      var t = localStorage.getItem("humwatan.theme");
      if (t === "light" || t === "dark") document.documentElement.dataset.theme = t;
    } catch (e) {}
  })();
`;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    // The theme script and the page's own scripts change attributes on <html> and <body>; that's expected.
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body suppressHydrationWarning>{children}</body>
    </html>
  );
}
