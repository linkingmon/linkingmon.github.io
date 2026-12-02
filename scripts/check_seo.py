#!/usr/bin/env python3
"""Check deployed HTML without executing JavaScript. Uses only the standard library."""

import argparse
import json
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

SOURCE = Path(__file__).resolve().parent.parent
SITE = "https://linkingmon.github.io"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.titles, self.descriptions, self.canonicals = [], [], []
        self.links, self.main_text = [], []
        self.redirect = self.noindex = self.in_main = self.in_title = False
        self.skip = 0
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "title":
            self.titles.append("")
            self.in_title = True
        if tag == "main":
            self.in_main = True
        if tag in {"script", "style"}:
            self.skip += 1
        if tag == "meta":
            if attrs.get("name") == "description":
                self.descriptions.append(attrs.get("content") or "")
            if attrs.get("name") == "robots":
                self.noindex = "noindex" in (attrs.get("content") or "")
            if attrs.get("http-equiv", "").lower() == "refresh":
                self.redirect = True
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs.get("href") or "")
        if tag == "a":
            href = attrs.get("href")
            assert href and not href.lower().startswith("javascript:"), f"Uncrawlable link: {self.path}"
            self.links.append(href)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag == "main":
            self.in_main = False
        if tag in {"script", "style"}:
            self.skip -= 1

    def handle_data(self, data):
        if self.in_title:
            self.titles[-1] += data
        if self.in_main and not self.skip:
            self.main_text.append(data)


def normalized(value):
    return " ".join(value.split())


def contains(page, value):
    assert normalized(value) in normalized(" ".join(page.main_text)), f"Missing static content in {page.path}: {value[:80]}"


def inspect_pages(root, prefix="", seen=None):
    seen = seen if seen is not None else [set(), set(), set()]
    files = ([root / "index.html"] + [p for folder in ["about", "domains", "Recipe"]
             for p in (root / folder).rglob("*.html")]) if not prefix else sorted(root.rglob("*.html"))
    pages = {}
    for path in files:
        page = Page(path)
        if page.redirect or page.noindex or path.name == "404.html":
            continue
        relative = path.relative_to(root).as_posix()
        url = f"{SITE}{prefix}/" + (relative.removesuffix("index.html") if path.name == "index.html" else relative)
        for values, used in zip([page.titles, page.descriptions, page.canonicals], seen):
            assert len(values) == 1 and values[0].strip(), f"Missing/duplicate metadata: {path}: {values}"
            assert values[0] not in used, f"Non-unique metadata: {path}: {values[0]}"
            used.add(values[0])
        assert page.canonicals[0] == url, f"Incorrect canonical: {path}: {page.canonicals[0]} != {url}"
        assert normalized(" ".join(page.main_text)), f"Empty static main content: {path}"
        for href in page.links:
            target = urlparse(urljoin(url, href))
            if target.netloc != urlparse(SITE).netloc or target.scheme not in {"http", "https"}:
                continue
            if not prefix and target.path.startswith("/blog/"):
                continue  # The independently deployed Hugo site owns these URLs.
            if prefix and not target.path.startswith(prefix + "/"):
                continue
            target_path = unquote(target.path.removeprefix(prefix)).lstrip("/")
            local = root / target_path
            if target.path.endswith("/"):
                local /= "index.html"
            assert local.is_file(), f"Broken local link: {path}: {href}"
        pages[url] = page
    return pages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-dir", type=Path, default=SOURCE / "dist")
    parser.add_argument("--blog-dir", type=Path, help="Optional Hugo output directory")
    args = parser.parse_args()
    seen = [set(), set(), set()]
    pages = inspect_pages(args.site_dir, seen=seen)
    read_json = lambda name: json.loads((SOURCE / name).read_text(encoding="utf-8"))
    about = pages[f"{SITE}/about/"]
    for topic in read_json("personal.json")["topics"]:
        contains(about, topic["content"])
    categories = {"EDA": "eda", "IC Design": "ic-design", "Systems": "systems", "AI": "ai",
                  "Digital Comm.": "digital-comm", "Bio": "explorations", "BIO": "explorations", "Other": "explorations"}
    for topic in read_json("expert.json")["topics"]:
        slugs = {categories[field] for field in topic.get("fields", []) if field in categories}
        if not slugs and topic.get("type") == "Milestone":
            slugs.add("explorations")
        for slug in slugs:
            page = pages[f"{SITE}/domains/{slug}/"]
            contains(page, topic["title"])
            contains(page, topic.get("summary") or "No summary provided.")
    selected_ids = {re.search(r"/(\d+)(?:$|[/?#])", line.strip())[1]
                    for line in (SOURCE / "Recipe/recipe_urls.txt").read_text().splitlines()
                    if line.strip() and not line.strip().startswith("#")}
    for recipe in read_json("Recipe/assets/recipes.json"):
        rid = re.search(r"/(\d+)(?:$|[/?#])", recipe["url"])[1]
        if rid not in selected_ids:
            continue
        page = pages[f"{SITE}/Recipe/recipes/{rid}.html"]
        for value in [recipe["title"], *recipe.get("ingredients", []), *[s["text"] for s in recipe.get("steps", [])]]:
            contains(page, value)
    sitemap = ET.parse(args.site_dir / "sitemap-main.xml")
    assert {el.text for el in sitemap.findall("s:url/s:loc", NS)} == set(pages), "Sitemap must cover every canonical main-site page"
    index = ET.parse(args.site_dir / "sitemap.xml")
    assert {el.text for el in index.findall("s:sitemap/s:loc", NS)} == {f"{SITE}/sitemap-main.xml", f"{SITE}/blog/sitemap.xml"}
    assert f"Sitemap: {SITE}/sitemap.xml" in (args.site_dir / "robots.txt").read_text()
    print(f"Verified {len(pages)} main-site pages: static JSON content, unique metadata, local links, and sitemaps.")
    if args.blog_dir:
        blog_pages = inspect_pages(args.blog_dir, "/blog", seen)
        blog_sitemap = ET.parse(args.blog_dir / "sitemap.xml")
        blog_urls = {el.text for el in blog_sitemap.findall("s:url/s:loc", NS)}
        assert blog_urls <= set(blog_pages), "Blog sitemap contains a missing or noncanonical page"
        # Hugo's sitemap covers posts and sections; paginated archives remain crawlable via links.
        assert {url for url in blog_pages if not re.search(r"/page/\d+/$", url)} <= blog_urls, "Blog sitemap is missing a public page"
        print(f"Verified {len(blog_pages)} Hugo pages: static content, unique metadata, local links, and sitemap coverage.")


if __name__ == "__main__":
    main()
