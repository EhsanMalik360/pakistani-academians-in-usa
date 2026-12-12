// The API (FastAPI) runs beside this app. Its data files are served at the addresses the page's scripts have
// always used, so the scripts in public/assets/js are unchanged copies of the static site's.
const API = (process.env.HUMWATAN_API_URL || "http://127.0.0.1:8010").replace(/\/$/, "");

// The directory's search and filters, as they appear in its address (assets/js/store.js, PARAMS).
const FILTERS = ["q", "country", "field", "school", "state", "uni", "role", "link", "active", "email", "phd", "grant", "sort", "view"];

/** @type {import('next').NextConfig} */
const nextConfig = {
  // The container build (Dockerfile) sets NEXT_OUTPUT=standalone: a small self-contained server for Cloud Run.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  poweredByHeader: false,
  devIndicators: false, // keep the page looking exactly as it does live, even in development
  agentRules: false,
  experimental: { agentUpgrade: false },
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${API}/api/:path*` },
      { source: "/people.js", destination: `${API}/api/site/people.js` },
      { source: "/data.js", destination: `${API}/api/site/data.js` },
      { source: "/publications.js", destination: `${API}/api/site/publications.js` },
      { source: "/grants.js", destination: `${API}/api/site/grants.js` },
      { source: "/supervision.js", destination: `${API}/api/site/supervision.js` },
      { source: "/widget/data/:file", destination: `${API}/api/site/widget/:file` },
    ];
  },
  async headers() {
    // A stamped address (?v=<hash of the file>, see lib/site.ts) never changes content, so browsers may keep it.
    return [
      {
        source: "/assets/:path*",
        has: [{ type: "query", key: "v" }],
        headers: [{ key: "Cache-Control", value: "public, max-age=31536000, immutable" }],
      },
    ];
  },
  async redirects() {
    // GitHub Pages also answered at /index.html; keep any such links working.
    return [
      { source: "/index.html", destination: "/", permanent: true },
      // Profiles used to open in a side panel at /?p=<id>; each person has their own page now.
      { source: "/", has: [{ type: "query", key: "p", value: "(?<id>[A-Za-z0-9-]+)" }], destination: "/people/:id", permanent: true },
      // The directory used to be part of the home page (/?school=…#directory); it has its own page now. The search
      // and filters come along. (A bare /#directory never reaches the server: the page's script sends it on.)
      ...FILTERS.map((key) => ({ source: "/", has: [{ type: "query", key }], destination: "/directory", permanent: false })),
    ];
  },
};

export default nextConfig;
