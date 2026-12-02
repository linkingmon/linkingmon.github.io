#!/usr/bin/env python3
"""Synchronize recipe URLs into the static /Recipe site using only Python stdlib."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
URL_FILE = ROOT / "recipe_urls.txt"
CACHE_FILE = ROOT / "assets" / "recipes.json"
USER_AGENT = "Mozilla/5.0 (compatible; LinkingmonRecipeArchive/1.0)"
SITE_URL = "https://linkingmon.github.io"


class JsonLdParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_json_ld = False
        self.buffer: list[str] = []
        self.blocks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "script":
            return
        values = {key.lower(): value for key, value in attrs}
        if (values.get("type") or "").lower() == "application/ld+json":
            self.in_json_ld = True
            self.buffer = []

    def handle_data(self, data: str) -> None:
        if self.in_json_ld:
            self.buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script" and self.in_json_ld:
            self.blocks.append("".join(self.buffer))
            self.in_json_ld = False
            self.buffer = []


def safe(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def recipe_id(recipe: dict) -> str:
    match = re.search(r"/(\d+)(?:$|[/?#])", recipe.get("url", ""))
    if match:
        return match.group(1)
    title = recipe.get("title") or "recipe"
    return hashlib.sha1(title.encode("utf-8")).hexdigest()[:10]


def read_urls() -> list[str]:
    urls: list[str] = []
    seen: set[str] = set()
    for raw_line in URL_FILE.read_text(encoding="utf-8").splitlines():
        url = raw_line.strip()
        if not url or url.startswith("#"):
            continue
        if url in seen:
            continue
        if urlparse(url).scheme not in {"http", "https"}:
            raise ValueError(f"Invalid recipe URL: {url}")
        seen.add(url)
        urls.append(url)
    if not urls:
        raise ValueError(f"No recipe URLs found in {URL_FILE}")
    return urls


def first_image(value: object) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return str(value.get("url") or value.get("@id") or "")
    if isinstance(value, list):
        return next((image for item in value if (image := first_image(item))), "")
    return ""


def find_recipe(value: object) -> dict | None:
    if isinstance(value, list):
        return next((found for item in value if (found := find_recipe(item))), None)
    if not isinstance(value, dict):
        return None
    kind = value.get("@type", "")
    if kind == "Recipe" or (isinstance(kind, list) and "Recipe" in kind):
        return value
    return next((found for item in value.values() if (found := find_recipe(item))), None)


def instruction_steps(value: object) -> list[dict]:
    steps: list[dict] = []
    if isinstance(value, str):
        return [{"text": value.strip(), "images": []}] if value.strip() else []
    if isinstance(value, list):
        for item in value:
            steps.extend(instruction_steps(item))
        return steps
    if not isinstance(value, dict):
        return steps
    if value.get("itemListElement"):
        return instruction_steps(value["itemListElement"])
    text = str(value.get("text") or value.get("name") or "").strip()
    raw_images = value.get("image")
    images = []
    if isinstance(raw_images, list):
        images = [image for item in raw_images if (image := first_image(item))]
    elif image := first_image(raw_images):
        images = [image]
    if text or images:
        steps.append({"text": text, "images": images})
    return steps


def fetch_recipe(url: str) -> dict:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=30) as response:
        page = response.read().decode(response.headers.get_content_charset() or "utf-8", "replace")
    parser = JsonLdParser()
    parser.feed(page)
    data = None
    for block in parser.blocks:
        try:
            data = find_recipe(json.loads(block))
        except json.JSONDecodeError:
            continue
        if data:
            break
    if not data:
        raise ValueError("Recipe JSON-LD was not found")

    author = data.get("author") or {}
    author_name = author if isinstance(author, str) else author.get("name", "")
    author_url = "" if isinstance(author, str) else author.get("url", "")
    keywords = data.get("keywords") or []
    if isinstance(keywords, str):
        keywords = [part.strip() for part in keywords.split(",") if part.strip()]

    likes = None
    stats = data.get("interactionStatistic") or []
    if isinstance(stats, dict):
        stats = [stats]
    for stat in stats:
        if isinstance(stat, dict) and str(stat.get("interactionType", "")).endswith("LikeAction"):
            try:
                likes = int(stat.get("userInteractionCount", 0))
            except (TypeError, ValueError):
                pass

    return {
        "url": data.get("url") or url,
        "title": data.get("name", ""),
        "description": data.get("description", ""),
        "image": first_image(data.get("image")),
        "datePublished": data.get("datePublished", ""),
        "dateModified": data.get("dateModified", ""),
        "keywords": keywords,
        "cuisine": data.get("recipeCuisine", ""),
        "author_name": author_name,
        "author_url": author_url,
        "servings": data.get("recipeYield", ""),
        "totalTime": data.get("totalTime", ""),
        "ingredients": data.get("recipeIngredient") or [],
        "steps": instruction_steps(data.get("recipeInstructions") or []),
        "likes": likes,
    }


def media_filename(url: str) -> str:
    name = (urlparse(url).path or "").strip("/").replace("/", ".")
    if "." not in Path(name).name:
        name += ".jpg"
    return re.sub(r"[^\w.\-]", "_", name) or "image.jpg"


def sync_media(url: str, rid: str, allow_network: bool = True) -> str:
    if not url:
        return ""
    folder = ROOT / "assets" / rid
    target = folder / media_filename(url)
    if (not target.exists() or not target.stat().st_size) and not allow_network:
        return ""
    if not target.exists() or not target.stat().st_size:
        folder.mkdir(parents=True, exist_ok=True)
        request = Request(url, headers={"User-Agent": USER_AGENT})
        with urlopen(request, timeout=30) as response, target.open("wb") as output:
            while chunk := response.read(32768):
                output.write(chunk)
    return target.relative_to(ROOT).as_posix()


def bubbles() -> str:
    return """<div class="bubble-field" aria-hidden="true">
  <span class="bubble bubble-1"></span><span class="bubble bubble-2"></span>
  <span class="bubble bubble-3"></span><span class="bubble bubble-4"></span>
  <span class="bubble bubble-5"></span><span class="bubble bubble-6"></span>
  <span class="bubble bubble-7"></span><span class="bubble bubble-8"></span>
</div>"""


def header(portfolio_path: str) -> str:
    return f"""<header class="site-header">
  <div class="header-inner">
    <a class="brand" href="{portfolio_path}">Yu-Cheng Lin</a>
  </div>
</header>"""


def format_duration(value: object) -> str:
    duration = str(value or "")
    match = re.fullmatch(r"P(?:\d+D)?T(?:(\d+)H)?(?:(\d+)M)?", duration)
    if not match:
        return duration
    hours, minutes = match.groups()
    return " ".join(part for part in [f"{hours} 小時" if hours else "", f"{minutes} 分鐘" if minutes else ""] if part)


def render_recipe(recipe: dict, step_blocks: list[dict], output_root: Path) -> None:
    rid = recipe_id(recipe)
    title = safe(recipe.get("title") or "未命名食譜")
    description = safe(recipe.get("description"))
    date = safe(recipe.get("datePublished") or recipe.get("dateModified"))
    servings = safe(recipe.get("servings"))
    duration = safe(format_duration(recipe.get("totalTime")))
    likes = recipe.get("likes")
    facts = []
    if date:
        facts.append(f"<span>記錄於 {date}</span>")
    if servings:
        facts.append(f"<span>份量 {servings}</span>")
    if duration:
        facts.append(f"<span>時間 {duration}</span>")
    if isinstance(likes, int):
        facts.append(f"<span>{likes} 個讚</span>")
    ingredients = "".join(f"<li>{safe(item)}</li>" for item in recipe.get("ingredients") or [])
    steps = "".join(
        "<li><div class=\"step-copy\"><p>" + safe(step.get("text")) + "</p></div>" +
        ("<div class=\"step-images\">" + "".join(
            f'<img src="../{safe(path)}" alt="{title} 的步驟圖片" loading="lazy"/>' for path in step.get("images", [])
        ) + "</div>" if step.get("images") else "") + "</li>"
        for step in step_blocks
    )
    source_url = safe(recipe.get("url"))
    page = f"""<!doctype html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <meta name="theme-color" content="#070d12"/>
  <meta name="description" content="{description or title}"/>
  <title>{title} | Bear 的料理筆記</title>
  <link rel="canonical" href="{SITE_URL}/Recipe/recipes/{rid}.html"/>
  <link rel="stylesheet" href="../../styles.css"/>
  <link rel="stylesheet" href="../style.css"/>
</head>
<body class="page-recipe">
{bubbles()}
{header('../../')}
<main class="recipe-main page-enter">
  <a class="back-link" href="../">← 回到所有食譜</a>
  <article>
    <div class="recipe-title-block">
      <p class="eyebrow">Kitchen note · {rid}</p>
      <h1>{title}</h1>
      <div class="recipe-facts">{''.join(facts)}</div>
    </div>
    {f'<p class="recipe-description">{description}</p>' if description else ''}
    <div class="recipe-layout">
      <section class="ingredients-panel">
        <p class="section-kicker">Ingredients</p><h2>食材</h2>
        <ul class="ingredients">{ingredients}</ul>
      </section>
      <section class="method-panel">
        <p class="section-kicker">Method</p><h2>步驟</h2>
        <ol class="steps">{steps}</ol>
      </section>
    </div>
    <p class="source-note">原始食譜：<a href="{source_url}" target="_blank" rel="noreferrer noopener">Cookpad ↗</a></p>
  </article>
</main>
<footer class="recipe-footer"><div>© {datetime.now().year} Yu-Cheng Lin · Personal recipe archive</div></footer>
</body>
</html>
"""
    (output_root / "recipes" / f"{rid}.html").write_text(page, encoding="utf-8")


def build_site(recipes: list[dict], output_root: Path, allow_network: bool = True) -> None:
    cards: list[dict] = []
    (output_root / "recipes").mkdir(parents=True, exist_ok=True)
    expected_pages = {f"{recipe_id(recipe)}.html" for recipe in recipes}
    for old_page in (output_root / "recipes").glob("*.html"):
        if old_page.name not in expected_pages:
            old_page.unlink()
    for recipe in recipes:
        rid = recipe_id(recipe)
        cover = sync_media(str(recipe.get("image") or ""), rid, allow_network)
        step_blocks = []
        for step in recipe.get("steps") or []:
            images = [sync_media(str(url), rid, allow_network) for url in step.get("images") or []]
            step_blocks.append({"text": step.get("text", ""), "images": [path for path in images if path]})
        render_recipe(recipe, step_blocks, output_root)
        cards.append({
            "id": rid,
            "title": recipe.get("title") or "未命名食譜",
            "cover": cover,
            "date": recipe.get("datePublished") or recipe.get("dateModified") or "",
            "search": " ".join([str(recipe.get("title") or ""), *(recipe.get("keywords") or []), *(recipe.get("ingredients") or [])]),
            "ingredients": recipe.get("ingredients") or [],
        })
    cards.sort(key=lambda card: card["date"], reverse=True)
    cards_html = "\n".join(f"""<a class="recipe-card" href="recipes/{safe(card['id'])}.html" data-search="{safe(card['search'].lower())}">
  <div class="card-image-wrap">{f'<img src="{safe(card["cover"])}" alt="{safe(card["title"])}" loading="lazy"/>' if card['cover'] else '<div class="card-placeholder">Recipe</div>'}</div>
  <div class="card-copy"><p class="card-date">{safe(card['date'])}</p><h2>{safe(card['title'])}</h2>
  <p>{safe('、'.join(card['ingredients'][:5]))}</p><span class="card-arrow" aria-hidden="true">↗</span></div>
</a>""" for card in cards)
    page = f"""<!doctype html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <meta name="theme-color" content="#070d12"/>
  <meta name="description" content="Bear 的私人料理筆記，收藏日常食譜、食材與烹調步驟。"/>
  <title>Bear 的料理筆記 | Yu-Cheng Lin</title>
  <link rel="canonical" href="{SITE_URL}/Recipe/"/>
  <link rel="stylesheet" href="../styles.css"/>
  <link rel="stylesheet" href="style.css"/>
</head>
<body class="page-recipe">
{bubbles()}
{header('../')}
<main class="recipe-index-main page-enter">
  <section class="recipe-intro" aria-labelledby="recipe-title">
    <h1 id="recipe-title">Bear 的料理筆記</h1>
  </section>
  <section class="recipe-tools" aria-label="搜尋食譜">
    <label for="recipe-search">搜尋料理或食材</label>
    <div class="search-row"><input id="recipe-search" type="search" placeholder="例如：豆腐、鮭魚、甜點…" autocomplete="off"/>
    <p id="recipe-count" aria-live="polite">{len(cards)} 道料理</p></div>
  </section>
  <section id="recipe-grid" class="recipe-grid" aria-label="食譜列表">{cards_html}</section>
  <p id="empty-state" class="empty-state" hidden>沒有找到相符的料理，換個關鍵字試試。</p>
</main>
<footer class="recipe-footer"><div>© {datetime.now().year} Yu-Cheng Lin · Personal recipe archive</div></footer>
<script>
const search = document.querySelector('#recipe-search');
const cards = [...document.querySelectorAll('.recipe-card')];
const count = document.querySelector('#recipe-count');
const empty = document.querySelector('#empty-state');
search.addEventListener('input', () => {{
  const query = search.value.trim().toLocaleLowerCase('zh-Hant');
  let visible = 0;
  cards.forEach((card) => {{
    const matches = !query || card.dataset.search.includes(query);
    card.hidden = !matches;
    if (matches) visible += 1;
  }});
  count.textContent = query ? `找到 ${{visible}} 道料理` : `${{cards.length}} 道料理`;
  empty.hidden = visible !== 0;
}});
</script>
</body>
</html>
"""
    (output_root / "index.html").write_text(page, encoding="utf-8")
    if output_root != ROOT:
        shutil.copy2(ROOT / "style.css", output_root / "style.css")
        shutil.copytree(ROOT / "assets", output_root / "assets", dirs_exist_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync recipe URLs and rebuild the static Recipe site.")
    parser.add_argument("--refresh", action="store_true", help="Refetch every URL instead of only new recipes.")
    parser.add_argument("--build-only", action="store_true", help="Rebuild from the cache without network access.")
    parser.add_argument("--out-dir", type=Path, default=ROOT.parent / "dist" / "Recipe", help="Generated Recipe output directory (default: dist/Recipe).")
    args = parser.parse_args()
    urls = read_urls()
    cached = json.loads(CACHE_FILE.read_text(encoding="utf-8")) if CACHE_FILE.exists() else []
    by_id = {recipe_id(recipe): recipe for recipe in cached}
    selected: list[dict] = []
    for url in urls:
        rid = recipe_id({"url": url})
        if args.build_only:
            if rid not in by_id:
                raise ValueError(f"Recipe {url} is not available in the local cache")
            recipe = by_id[rid]
        elif args.refresh or rid not in by_id:
            print(f"Fetching {url}")
            recipe = fetch_recipe(url)
        else:
            print(f"Cached   {url}")
            recipe = by_id[rid]
        selected.append(recipe)
    if not args.build_only:
        CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        CACHE_FILE.write_text(json.dumps(selected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    output_root = args.out_dir.resolve()
    build_site(selected, output_root, allow_network=not args.build_only)
    print(f"Built {len(selected)} recipes in {output_root}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Recipe sync failed: {error}", file=sys.stderr)
        raise SystemExit(1)
