import type { MetadataRoute } from "next";

import { API } from "@/lib/person";
import { SITE_URL } from "@/lib/site";

// Rebuilt hourly, so new and changed profiles reach search engines.
export const revalidate = 3600;

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const home = { url: SITE_URL, lastModified: new Date(), changeFrequency: "weekly" as const, priority: 1 };
  try {
    const r = await fetch(`${API}/api/site/sitemap.json`, { next: { revalidate: 3600 } });
    if (!r.ok) return [home];
    const people: { id: string; updated: string }[] = await r.json();
    return [
      home,
      { url: `${SITE_URL}directory`, changeFrequency: "weekly" as const, priority: 0.9 },
      ...["pakistan", "abroad"].map((g) => ({
        url: `${SITE_URL}universities/${g}`,
        changeFrequency: "weekly" as const,
        priority: 0.8,
      })),
      ...people.map((p) => ({
        url: `${SITE_URL}people/${encodeURIComponent(p.id)}`,
        ...(p.updated ? { lastModified: p.updated } : {}),
        changeFrequency: "monthly" as const,
        priority: 0.7,
      })),
    ];
  } catch {
    return [home]; // the API is out of reach (a build without it): the home page alone
  }
}
