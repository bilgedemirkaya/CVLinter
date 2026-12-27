import type { MetadataRoute } from "next";

export default function sitemap(): MetadataRoute.Sitemap {
  return ["", "/sample", "/guide", "/privacy", "/contact"].map((path) => ({
    url: `https://cvlinter.com${path}`,
    changeFrequency: "monthly",
  }));
}
