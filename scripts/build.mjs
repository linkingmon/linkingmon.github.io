import { readFileSync, readdirSync, writeFileSync, mkdirSync, cpSync, rmSync } from "node:fs";
import { resolve, join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";
import portfolio from "./portfolio.cjs";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const output = join(root, "dist");
const siteURL = "https://linkingmon.github.io";
const { DOMAIN_CONFIG, escapeHtml, renderHeader, renderHomeNodes,
  projectsByCategory, renderAboutPage, renderDomainPage } = portfolio;
const readJSON = (path) => JSON.parse(readFileSync(join(root, path), "utf8"));
const byCategory = projectsByCategory(readJSON("expert.json"));

// Rebuild only the generated directory, leaving source templates and data untouched.
rmSync(output, { recursive: true, force: true });
mkdirSync(output, { recursive: true });
for (const path of ["app.js", "styles.css", "images", "expert.json", "personal.json", "google0be37b86210362ea.html"]) {
  cpSync(join(root, path), join(output, path), { recursive: true });
}
// Reuse the Recipe generator offline; its HTML and copied assets go directly to dist.
execFileSync("python3", [join(root, "Recipe/sync_recipes.py"), "--build-only",
  "--out-dir", join(output, "Recipe")], { stdio: "inherit" });

const urls = [];
function renderPage(path, title, description, content, rootPath) {
  const values = {
    title: escapeHtml(title), description: escapeHtml(description),
    canonical: `${siteURL}${path}`, header: renderHeader(rootPath), content
  };
  const html = readFileSync(join(root, path, "index.html"), "utf8")
    .replace(/\{\{(\w+)\}\}/g, (_, key) => {
      if (!(key in values)) throw new Error(`Unknown template variable: ${key}`);
      return values[key];
    }).replace(/[ \t]+$/gm, "");
  const target = join(output, path, "index.html");
  mkdirSync(dirname(target), { recursive: true });
  writeFileSync(target, html);
  urls.push(`${siteURL}${path}`);
}

renderPage("/", "Yu-Cheng Lin | Domain Portfolio",
  "Portfolio of Yu-Cheng Lin across EDA, IC design, systems, AI, digital communication, and exploratory projects.",
  renderHomeNodes(), ".");
renderPage("/about/", "About | Yu-Cheng Lin",
  "About Yu-Cheng Lin: background, work experience, education, awards, and publications.",
  renderAboutPage(readJSON("personal.json").topics || []), "..");
for (const domain of DOMAIN_CONFIG) {
  renderPage(`/domains/${domain.slug}/`, `${domain.label} Projects | Yu-Cheng Lin`,
    domain.intro, renderDomainPage(domain.slug, byCategory), "../..");
}

// Preserve the existing legacy URL and its redirect to Systems.
const legacyPath = "domains/software-programming/index.html";
mkdirSync(dirname(join(output, legacyPath)), { recursive: true });
cpSync(join(root, legacyPath), join(output, legacyPath));

urls.push(`${siteURL}/Recipe/`);
for (const file of readdirSync(join(output, "Recipe/recipes"))) {
  if (file.endsWith(".html")) urls.push(`${siteURL}/Recipe/recipes/${file}`);
}
const xml = (body) => `<?xml version="1.0" encoding="UTF-8"?>\n${body}\n`;
writeFileSync(join(output, "sitemap-main.xml"), xml(
  `<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.map((url) => `  <url><loc>${escapeHtml(url)}</loc></url>`).join("\n")}\n</urlset>`
));
// Hugo owns /blog/ and its sitemap, including posts, sections, and taxonomies.
writeFileSync(join(output, "sitemap.xml"), xml(
  `<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n  <sitemap><loc>${siteURL}/sitemap-main.xml</loc></sitemap>\n  <sitemap><loc>${siteURL}/blog/sitemap.xml</loc></sitemap>\n</sitemapindex>`
));
writeFileSync(join(output, "robots.txt"), `User-agent: *\nAllow: /\n\nSitemap: ${siteURL}/sitemap.xml\n`);
writeFileSync(join(output, ".nojekyll"), "");
console.log(`Built ${urls.length} public pages and sitemap index in ${output}`);
