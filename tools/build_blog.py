#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["markdown>=3.5"]
# ///
"""Build the blog of samkolhatkar.github.io.

    uv run tools/build_blog.py                 build published posts
    uv run tools/build_blog.py --drafts        ... and preview drafts at /blog/_drafts/
    uv run tools/build_blog.py new SLUG        start a Markdown draft  (drafts/SLUG.md)
    uv run tools/build_blog.py new SLUG --html start an HTML draft     (drafts/SLUG.html)
    uv run tools/build_blog.py publish SLUG    move a draft into the site, then build

Without uv:  python3 -m venv .venv && .venv/bin/pip install -r tools/requirements.txt
             .venv/bin/python tools/build_blog.py

Sources
  posts/SLUG.md            Markdown post   -> blog/SLUG/index.html (generated)
  blog/SLUG/index.html     hand-written HTML post (never touched by this script)
  drafts/                  unpublished drafts (gitignored, this laptop only)

Generated
  blog/SLUG/index.html     for every posts/SLUG.md (marked with a generator tag)
  blog/index.html          only the list between the POSTS:START / POSTS:END markers
  sitemap.xml              only the lines between the BLOG:START / BLOG:END markers
  feed.xml                 RSS feed (only when there is at least one post)
  blog/_drafts/            draft previews (gitignored), with --drafts
"""
from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import html
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://samkolhatkar.github.io"
BLOG = ROOT / "blog"
POSTS = ROOT / "posts"
DRAFTS = ROOT / "drafts"
DRAFT_OUT = BLOG / "_drafts"
TEMPLATE = ROOT / "tools" / "post-template.html"
SITEMAP = ROOT / "sitemap.xml"
FEED = ROOT / "feed.xml"

MARKER = '<meta name="generator" content="tools/build_blog.py">'
NOINDEX = '<meta name="robots" content="noindex">'
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LANG_RE = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]+)*$")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


class BuildError(Exception):
    pass


@dataclass
class Post:
    slug: str
    title_html: str          # already HTML-escaped / HTML
    subtitle_html: str       # "" if none
    date: dt.date
    lang: str
    description: str         # plain text
    source: Path

    @property
    def url(self) -> str:
        return f"{SITE}/blog/{self.slug}/"


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def plain(fragment: str) -> str:
    """HTML fragment -> plain text."""
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def show_date(d: dt.date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


# --------------------------------------------------------------------------
# Markdown posts
# --------------------------------------------------------------------------

def parse_front_matter(text: str, path: Path) -> tuple[dict, str]:
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", text, re.S)
    if not m:
        raise BuildError(f"{rel(path)}: must start with a '---' header block (title, date, ...)")
    meta = {}
    for n, line in enumerate(m.group(1).splitlines(), start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise BuildError(f"{rel(path)}, line {n}: expected 'key: value', got {line!r}")
        value = value.strip()
        if len(value) >= 2 and value[0] in "\"'" and value[-1] == value[0]:
            value = value[1:-1]
        else:
            value = re.sub(r"\s+#.*$", "", value)   # trailing comment
        meta[key.strip().lower()] = value
    return meta, text[m.end():]


def is_true(value: str | None) -> bool:
    return (value or "").strip().lower() in {"true", "yes", "1"}


def post_from_meta(meta: dict, slug: str, path: Path) -> Post:
    if not SLUG_RE.match(slug):
        raise BuildError(f"{rel(path)}: file name must be lowercase letters, digits and hyphens "
                         f"(it becomes the URL /blog/{slug}/)")
    title = meta.get("title", "").strip()
    if not title:
        raise BuildError(f"{rel(path)}: 'title:' is missing")
    try:
        date = dt.date.fromisoformat(meta.get("date", "").strip())
    except ValueError:
        raise BuildError(f"{rel(path)}: 'date:' must look like 2027-01-15") from None
    lang = meta.get("lang", "en").strip() or "en"
    if not LANG_RE.match(lang):
        raise BuildError(f"{rel(path)}: 'lang:' should be a language code such as en, mr or sa")
    subtitle = meta.get("subtitle", "").strip()
    description = meta.get("description", "").strip() or subtitle or title
    return Post(slug, html.escape(title, quote=False), html.escape(subtitle, quote=False),
                date, lang, description, path)


# Things that must reach KaTeX untouched by Markdown, and code that must be
# left alone. Order matters: code first, then math, then lone dollar signs.
PROTECT_RE = re.compile(r"""
    (?P<fence>^[ \t]*(?P<f>`{3,}|~{3,})(?P<info>[^\n]*)\n(?P<fbody>.*?)^[ \t]*(?P=f)[ \t]*$)
  | (?P<code>(?P<bt>`+)(?:(?!\n[ \t]*\n).)+?(?P=bt))
  | (?P<esc>\\\$)
  | (?P<dmath>\$\$.+?\$\$)
  | (?P<bmath>\\\[.+?\\\])
  | (?P<pmath>\\\(.+?\\\))
  | (?P<imath>\$(?=[^\s$])(?:[^$\n\\]|\\.)+?(?<=[^\s\\])\$(?!\d))
  | (?P<dollar>\$)
""", re.S | re.M | re.X)

LITERAL_DOLLAR = '<span class="nomath">$</span>'


def markdown_to_html(source: str, path: Path) -> str:
    try:
        import markdown
        from markdown.extensions.toc import slugify_unicode
    except ImportError:
        raise BuildError("the 'markdown' package is missing. Run with:  uv run tools/build_blog.py\n"
                         "       (or: .venv/bin/pip install -r tools/requirements.txt)") from None

    saved: list[str] = []
    blocks: list[str] = []

    def token(value: str, block: bool = False) -> str:
        (blocks if block else saved).append(value)
        return f"{'blockph' if block else 'mathph'}{len(blocks if block else saved) - 1}x"

    def protect(m: re.Match) -> str:
        if m.group("fence"):
            info = m.group("info").split()
            if info and info[0] == "verse":           # ```verse [lang]  -> centred verse
                lang = info[1] if len(info) > 1 else "sa"
                lines = [html.escape(l.strip(), quote=False) for l in m.group("fbody").strip("\n").splitlines()]
                verse = f'<p class="verse nomath" lang="{html.escape(lang)}">' + "<br>\n".join(lines) + "</p>"
                return "\n" + token(verse, block=True) + "\n"
            return m.group(0)
        if m.group("code"):
            return m.group(0)
        if m.group("esc") or m.group("dollar"):
            return LITERAL_DOLLAR
        return token(html.escape(m.group(0), quote=False))

    protected = PROTECT_RE.sub(protect, source)
    md = markdown.Markdown(
        extensions=["extra", "sane_lists", "smarty", "toc"],
        extension_configs={"toc": {"slugify": slugify_unicode}},
        output_format="html",
    )
    out = md.convert(protected)

    for i, block in enumerate(blocks):
        out = out.replace(f"<p>blockph{i}x</p>", block).replace(f"blockph{i}x", block)
    for i, math in enumerate(saved):
        out = out.replace(f"mathph{i}x", math)
    if re.search(r"(?:mathph|blockph)\d+x", out):
        raise BuildError(f"{rel(path)}: internal error while protecting math")

    # An image alone in a paragraph with a title becomes a figure with caption:
    #   ![alt text](picture.png "Caption")
    def figure(m: re.Match) -> str:
        img, caption = m.group(1), m.group(2)
        img = re.sub(r'\s+title="[^"]*"', "", img)
        return f"<figure>\n{img}\n<figcaption>{caption}</figcaption>\n</figure>"

    return re.sub(r'<p>(<img\b[^>]*?\btitle="([^"]*)"[^>]*>)</p>', figure, out)


def render(post: Post, body: str, draft: bool = False) -> str:
    template = TEMPLATE.read_text(encoding="utf-8")
    url = f"{SITE}/blog/_drafts/{post.slug}/" if draft else post.url
    values = {
        "page_title": html.escape(f"{plain(post.title_html)} · Sampada Kolhatkar"),
        "description": html.escape(post.description),
        "url": url,
        "date_iso": post.date.isoformat(),
        "date_display": show_date(post.date),
        "extra_head": "\n  " + MARKER + ("\n  " + NOINDEX if draft else ""),
        "lang": html.escape(post.lang),
        "title": post.title_html,
        "subtitle_html": (f'          <p class="post__subtitle">{post.subtitle_html}</p>\n'
                          if post.subtitle_html else ""),
        "body": body.strip("\n"),
    }

    def fill(m: re.Match) -> str:
        if m.group(1) not in values:
            raise BuildError(f"{rel(TEMPLATE)}: unknown placeholder {m.group(0)}")
        return values[m.group(1)]

    return re.sub(r"\{\{(\w+)\}\}", fill, template)   # single pass: body is not re-scanned


def load_markdown(path: Path) -> tuple[Post, str, bool]:
    meta, body = parse_front_matter(path.read_text(encoding="utf-8"), path)
    post = post_from_meta(meta, path.stem, path)
    return post, markdown_to_html(body, path), is_true(meta.get("draft"))


# --------------------------------------------------------------------------
# Hand-written HTML posts
# --------------------------------------------------------------------------

def read_html_post(path: Path, slug: str) -> Post:
    text = path.read_text(encoding="utf-8")

    def find(pattern: str, what: str, required: bool = True) -> str:
        m = re.search(pattern, text, re.S)
        if not m and required:
            raise BuildError(f"{rel(path)}: could not find the {what} "
                             f"(start HTML posts with: uv run tools/build_blog.py new {slug} --html)")
        return m.group(1).strip() if m else ""

    title = find(r'<h1 class="post__title">(.*?)</h1>', 'title <h1 class="post__title">')
    subtitle = find(r'<p class="post__subtitle">(.*?)</p>', "subtitle", required=False)
    date_s = find(r'<p class="post__date"><time datetime="([^"]+)"', 'date <time datetime="YYYY-MM-DD">')
    lang = find(r'<article class="post"[^>]*\blang="([^"]+)"', "lang", required=False) or "en"
    desc = find(r'<meta name="description" content="([^"]*)"', "description", required=False)
    try:
        date = dt.date.fromisoformat(date_s)
    except ValueError:
        raise BuildError(f"{rel(path)}: date {date_s!r} must look like 2027-01-15") from None
    return Post(slug, title, subtitle, date, lang, html.unescape(desc) or plain(subtitle) or plain(title), path)


# --------------------------------------------------------------------------
# List page, sitemap, feed
# --------------------------------------------------------------------------

def list_html(posts: list[Post], prefix: str = "/blog/") -> str:
    if not posts:
        return '      <p class="post-list__empty">No posts yet.</p>'
    items = []
    for p in posts:
        lang = f' lang="{html.escape(p.lang)}"' if p.lang != "en" else ""
        sub = f'\n          <p class="post-list__subtitle">{p.subtitle_html}</p>' if p.subtitle_html else ""
        items.append(
            f"        <li{lang}>\n"
            f'          <a class="post-list__title" href="{prefix}{p.slug}/">{p.title_html}</a>\n'
            f'          <time class="post-list__date" datetime="{p.date.isoformat()}">{show_date(p.date)}</time>'
            f"{sub}\n"
            f"        </li>")
    return '      <ul class="post-list">\n' + "\n".join(items) + "\n      </ul>"


def with_list(index_text: str, posts: list[Post], prefix: str = "/blog/") -> str:
    pattern = re.compile(r"(<!-- POSTS:START.*?-->\n).*?(\n[ \t]*<!-- POSTS:END -->)", re.S)
    if not pattern.search(index_text):
        raise BuildError("blog/index.html: the POSTS:START / POSTS:END markers are missing")
    return pattern.sub(lambda m: m.group(1) + list_html(posts, prefix) + m.group(2), index_text, count=1)


def with_sitemap(text: str, posts: list[Post]) -> str:
    start = "  <!-- BLOG:START  generated by tools/build_blog.py -->"
    end = "  <!-- BLOG:END -->"
    lines = []
    if posts:
        lines.append(f"  <url><loc>{SITE}/blog/</loc><lastmod>{posts[0].date.isoformat()}</lastmod></url>")
        lines += [f"  <url><loc>{p.url}</loc><lastmod>{p.date.isoformat()}</lastmod></url>" for p in posts]
    block = "\n".join([start, *lines, end])
    pattern = re.compile(r"[ \t]*<!-- BLOG:START.*?<!-- BLOG:END -->", re.S)
    if pattern.search(text):
        return pattern.sub(lambda m: block, text, count=1)
    if not posts:
        return text                      # blog not launched yet: leave sitemap alone
    return text.replace("</urlset>", block + "\n</urlset>", 1)


def feed_xml(posts: list[Post], tagline: str) -> str:
    def rfc822(d: dt.date) -> str:
        return email.utils.format_datetime(dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc))

    x = lambda s: html.escape(s, quote=False)
    items = "".join(
        f"""
    <item>
      <title>{x(plain(p.title_html))}</title>
      <link>{p.url}</link>
      <guid isPermaLink="true">{p.url}</guid>
      <pubDate>{rfc822(p.date)}</pubDate>
      <description>{x(p.description)}</description>
    </item>""" for p in posts)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- generated by tools/build_blog.py -->
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>Sampada Kolhatkar · Blog</title>
    <link>{SITE}/blog/</link>
    <atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/>
    <description>{x(tagline)}</description>
    <language>en</language>
    <lastBuildDate>{rfc822(posts[0].date)}</lastBuildDate>{items}
  </channel>
</rss>
"""


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------

def post_dirs() -> list[Path]:
    """blog/<slug>/ folders (skips blog/_drafts and anything starting with _ or .)"""
    return sorted(d for d in BLOG.iterdir() if d.is_dir() and not d.name.startswith(("_", ".")))


def build(drafts: bool) -> None:
    writes: dict[Path, str] = {}
    deletes: list[Path] = []
    posts: list[Post] = []

    # 1. Markdown posts
    md_slugs = set()
    for src in sorted(POSTS.glob("*.md")) if POSTS.is_dir() else []:
        post, body, is_draft = load_markdown(src)
        if is_draft:
            print(f"skipped  {rel(src)} (draft: true)")
            continue
        out = BLOG / post.slug / "index.html"
        if out.exists() and MARKER not in out.read_text(encoding="utf-8"):
            raise BuildError(f"{rel(src)} and the hand-written {rel(out)} would have the same URL "
                             f"/blog/{post.slug}/. Rename one of them.")
        writes[out] = render(post, body)
        md_slugs.add(post.slug)
        posts.append(post)

    # 2. Hand-written HTML posts, and generated pages whose .md is gone
    for d in post_dirs():
        page = d / "index.html"
        if not page.exists():
            continue
        if MARKER in page.read_text(encoding="utf-8"):
            if d.name not in md_slugs:
                deletes.append(page)
            continue
        posts.append(read_html_post(page, d.name))

    posts.sort(key=lambda p: (p.date, p.slug), reverse=True)

    # 3. List page, sitemap, feed
    index = BLOG / "index.html"
    index_text = index.read_text(encoding="utf-8")
    writes[index] = with_list(index_text, posts)
    writes[SITEMAP] = with_sitemap(SITEMAP.read_text(encoding="utf-8"), posts)
    tagline_m = re.search(r'<p class="blog__intro">(.*?)</p>', index_text, re.S)
    tagline = plain(tagline_m.group(1)) if tagline_m else ""
    if posts:
        writes[FEED] = feed_xml(posts, tagline)
    elif FEED.exists():
        deletes.append(FEED)

    # 4. Draft previews (gitignored)
    draft_count = 0
    if drafts:
        draft_posts: list[Post] = []
        draft_files: dict[Path, str] = {}
        copies: list[tuple[Path, Path]] = []
        for src in sorted(DRAFTS.glob("*")) if DRAFTS.is_dir() else []:
            if src.suffix not in {".md", ".html"}:
                continue
            out_dir = DRAFT_OUT / src.stem
            if src.suffix == ".md":
                post, body, _ = load_markdown(src)
                draft_files[out_dir / "index.html"] = render(post, body, draft=True)
            else:
                post = read_html_post(src, src.stem)
                text = src.read_text(encoding="utf-8")
                if NOINDEX not in text:
                    text = text.replace("</title>", "</title>\n  " + NOINDEX, 1)
                draft_files[out_dir / "index.html"] = text
            if (DRAFTS / src.stem).is_dir():
                copies.append((DRAFTS / src.stem, out_dir))
            draft_posts.append(post)
        draft_posts.sort(key=lambda p: (p.date, p.slug), reverse=True)
        draft_index = with_list(index_text, draft_posts, prefix="/blog/_drafts/")
        draft_index = draft_index.replace('<h1 class="page__title">Blog</h1>',
                                          '<h1 class="page__title">Drafts</h1>', 1)
        draft_index = re.sub(r'<p class="blog__intro">.*?</p>',
                             '<p class="blog__intro">Local preview only. This folder is gitignored and never published.</p>',
                             draft_index, count=1, flags=re.S)
        draft_index = draft_index.replace("</title>", "</title>\n  " + NOINDEX, 1)
        draft_files[DRAFT_OUT / "index.html"] = draft_index
        if DRAFT_OUT.exists():
            shutil.rmtree(DRAFT_OUT)
        for path, text in draft_files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        for src_dir, out_dir in copies:
            shutil.copytree(src_dir, out_dir, dirs_exist_ok=True)
        draft_count = len(draft_posts)

    # 5. Apply (everything above was validated first)
    changed = 0
    for path, text in writes.items():
        if path.exists() and path.read_text(encoding="utf-8") == text:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"wrote    {rel(path)}")
        changed += 1
    for path in deletes:
        path.unlink()
        print(f"removed  {rel(path)}")
        changed += 1
        if path.name == "index.html" and not any(path.parent.iterdir()):
            path.parent.rmdir()

    n_md = len(md_slugs)
    summary = f"{len(posts)} post(s): {n_md} Markdown, {len(posts) - n_md} HTML"
    if drafts:
        summary += f"; {draft_count} draft(s) at http://localhost:8000/blog/_drafts/"
    print(f"{summary}. {changed} file(s) changed.")


# --------------------------------------------------------------------------
# new / publish
# --------------------------------------------------------------------------

def check_free(slug: str) -> None:
    if not SLUG_RE.match(slug):
        raise BuildError("SLUG must be lowercase letters, digits and hyphens, e.g. ehrhart-intro")
    for p in (POSTS / f"{slug}.md", DRAFTS / f"{slug}.md", DRAFTS / f"{slug}.html", BLOG / slug):
        if p.exists():
            raise BuildError(f"{rel(p)} already exists")


def new(slug: str, as_html: bool) -> None:
    check_free(slug)
    DRAFTS.mkdir(exist_ok=True)
    today = dt.date.today()
    if as_html:
        post = Post(slug, "Post title", "One-line subtitle", today, "en", "One-line description", DRAFTS)
        body = ("<p>Start writing here. Inline math: $\\chi_G(x,y)$.</p>\n\n"
                "<!-- Paragraphs <p>, headings <h2>, lists <ul><li>, links <a href=\"...\">,\n"
                "     figures <figure><img src=\"picture.png\" alt=\"...\"><figcaption>...</figcaption></figure>\n"
                "     (put pictures in drafts/" + slug + "/), Sanskrit verse <p class=\"verse\" lang=\"sa\">...<br>...</p>.\n"
                "     Change lang=\"en\" on <article> to mr or sa for Marathi or Sanskrit posts.\n"
                "     Delete this comment before publishing. -->")
        text = render(post, body).replace("\n  " + MARKER, "", 1)
        path = DRAFTS / f"{slug}.html"
    else:
        text = (f"---\ntitle: Post title\nsubtitle: One-line subtitle\ndate: {today.isoformat()}\n"
                f"lang: en\n---\n\nStart writing here.\n")
        path = DRAFTS / f"{slug}.md"
    path.write_text(text, encoding="utf-8")
    print(f"created  {rel(path)}")
    print(f"preview: uv run tools/build_blog.py --drafts, then http://localhost:8000/blog/_drafts/{slug}/")


def publish(slug: str) -> None:
    md, page, assets = DRAFTS / f"{slug}.md", DRAFTS / f"{slug}.html", DRAFTS / slug
    if md.exists() == page.exists():
        raise BuildError(f"expected exactly one of {rel(md)} or {rel(page)}")
    target_dir = BLOG / slug
    if (POSTS / f"{slug}.md").exists() or (target_dir / "index.html").exists():
        raise BuildError(f"a published post /blog/{slug}/ already exists")
    if assets.is_dir():
        for f in assets.rglob("*"):
            if f.is_file() and (target_dir / f.relative_to(assets)).exists():
                raise BuildError(f"{rel(target_dir / f.relative_to(assets))} already exists")
    # validate before moving anything
    if md.exists():
        load_markdown(md)
    else:
        read_html_post(page, slug)
    if md.exists():
        POSTS.mkdir(exist_ok=True)
        shutil.move(str(md), POSTS / md.name)
        print(f"moved    {rel(md)} -> posts/{md.name}")
    else:
        target_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(page), target_dir / "index.html")
        print(f"moved    {rel(page)} -> blog/{slug}/index.html")
    if assets.is_dir():
        shutil.copytree(assets, target_dir, dirs_exist_ok=True)
        shutil.rmtree(assets)
        print(f"moved    {rel(assets)}/ -> blog/{slug}/")
    build(drafts=False)
    print(f"Next: preview http://localhost:8000/blog/{slug}/, then git add -A, commit and push.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the blog (see the top of this file).")
    parser.add_argument("--drafts", action="store_true", help="also build draft previews into blog/_drafts/")
    sub = parser.add_subparsers(dest="command")
    p_new = sub.add_parser("new", help="start a new draft in drafts/")
    p_new.add_argument("slug")
    p_new.add_argument("--html", action="store_true", help="HTML draft instead of Markdown")
    p_pub = sub.add_parser("publish", help="move a draft into the site and build")
    p_pub.add_argument("slug")
    args = parser.parse_args()
    try:
        if args.command == "new":
            new(args.slug, args.html)
        elif args.command == "publish":
            publish(args.slug)
        else:
            build(args.drafts)
    except BuildError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
