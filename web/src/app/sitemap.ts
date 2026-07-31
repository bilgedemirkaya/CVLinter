import type { MetadataRoute } from "next";

export default function sitemap(): MetadataRoute.Sitemap {
  return ["", "/guide", "/methodology", "/privacy"].map((path) => ({
    url: `https://cvlinter.com${path}`,
    changeFrequency: "monthly",
  }));
}
