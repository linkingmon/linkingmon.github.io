# linkingmon.github.io

## Building the portfolio

The site uses a small Node.js build script and Python's standard library, with no
package installation. Run from this repository's root (Node.js 22+ and Python 3):

```sh
node scripts/build.mjs
python3 scripts/check_seo.py
python3 -m http.server 8000 --directory dist
```

Open `http://localhost:8000/`. The build writes the complete website to ignored
`dist/`, including assets, Recipe pages, sitemaps, and robots.txt. It never modifies
tracked source files. After editing content, rebuild to preview the changes:

- `expert.json`: project content, categories, links, and featured-project ranking.
- `personal.json`: biography, work experience, education, awards, and publications.
- `index.html`, `about/index.html`, and `domains/*/index.html`: lightweight page
  templates at their original paths (the legacy redirect is copied as-is).
- `scripts/portfolio.cjs`: the original rendering and domain configuration, moved
  out of the browser and reused at build time.
- `app.js`: menu interactions, responsive bubble positioning, and transitions.

The build also runs the existing Recipe generator offline. Every primary text
and navigation link is in the HTML; JavaScript only adds interactions. On phones,
a CSS fallback keeps the domain links accessible when JavaScript is disabled.

Only deploy or serve `dist/`; the source HTML contains template placeholders.
Each build replaces the previous `dist/` so removed pages cannot linger.
Keep `google0be37b86210362ea.html` unchanged in the repository root. Every build
copies this Google Search Console verification file byte-for-byte to `dist/`,
keeping `/google0be37b86210362ea.html` available after each deployment.
The verifier defaults to `dist/` and checks JSON content in the static HTML,
unique SEO metadata, canonical URLs, internal links, and sitemap coverage.

## Sitemaps and Blog

`/sitemap.xml` is a sitemap index referencing `/sitemap-main.xml` (portfolio and
Recipe) and `/blog/sitemap.xml` (Hugo posts, sections, and taxonomies).
`/robots.txt` allows crawling and advertises the sitemap index. The legacy
`/domains/software-programming/` redirect keeps its canonical pointing to
`/domains/systems/` and is excluded from the sitemap.

The Blog remains an independent Hugo/PaperMod project in
`/Users/yuchenglin/project/mysite/`, deployed by its existing workflow. Do not copy
its output into this repository or parse its Markdown again in the main build.
[Hugo generates its own sitemap](https://gohugo.io/templates/sitemap/), so new
posts are included automatically when the Blog deploys.

To verify both local builds together:

```sh
hugo --source /Users/yuchenglin/project/mysite --minify --destination /tmp/linkingmon-blog-seo
python3 scripts/check_seo.py --blog-dir /tmp/linkingmon-blog-seo
```

## GitHub Pages deployment

The main repository previously used GitHub's automatic branch deployment
(`pages-build-deployment`), which has no editable workflow file. The new
`.github/workflows/pages.yml` builds and verifies static HTML on pushes and pull
requests, then deploys `dist/` on `main` pushes or manual runs. Generated HTML is
never committed back to the source repository. The separate Blog workflow remains
unchanged.

For the first deployment, set this repository's **Settings → Pages → Build and
deployment → Source** to **GitHub Actions**, as required by
[GitHub's custom workflow setup](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages).
No dependency install, remote recipe fetch, or Blog rebuild is needed in this
workflow.

## Updating the recipe archive

1. Add one Cookpad recipe URL per line to `Recipe/recipe_urls.txt`.
2. From the repository root, run:

   ```sh
   python3 Recipe/sync_recipes.py
   ```

The sync script uses only Python's standard library. It downloads recipes that are
not already cached, updates the JSON cache and local source images, and writes
HTML to `dist/Recipe/`. Run `node scripts/build.mjs` afterward to rebuild the full
site and sitemap. Use `--refresh` to refetch every URL, or `--build-only` to rebuild
offline without modifying the cache or source images. Existing Recipe HTML files
are preserved; the build renders fresh pages from the JSON cache into `dist/`.
