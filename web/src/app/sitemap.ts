import type { MetadataRoute } from "next";

import { publicEnv } from "@/config/env";

export default function sitemap(): MetadataRoute.Sitemap {
  return [
    { url: `${publicEnv.siteUrl}/`, changeFrequency: "monthly", priority: 1 },
    { url: `${publicEnv.siteUrl}/privacy`, changeFrequency: "yearly", priority: 0.3 },
  ];
}
