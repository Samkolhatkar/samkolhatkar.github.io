#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["markdown>=3.5"]
# ///
"""Build samkolhatkar.github.io: Markdown pages and blog posts -> HTML.

    uv run tools/build.py                   build all pages and published posts
    uv run tools/build.py --drafts          ... and preview drafts at /blog/_drafts/
    uv run tools/build.py new SLUG          start a Markdown blog draft (drafts/SLUG.md)
    uv run tools/build.py new SLUG --html   start an HTML blog draft     (drafts/SLUG.html)
    uv run tools/build.py publish SLUG      move a draft into posts/, then build

Without uv:  python3 -m venv .venv && .venv/bin/pip install -r tools/requirements.txt
             .venv/bin/python tools/build.py

Sources (edit these)
  tools/templates/base.html  the frame of every page: <head>, menu, sidebar, footer
  pages/NAME.md              a page:  index -> /,  404 -> /404.html,  blog -> /blog/ (intro),
                             anything else -> /NAME/
  posts/SLUG.md|.html        a published blog post -> /blog/SLUG/
  drafts/                    unpublished drafts (gitignored, this laptop only)

Generated (do not edit; every generated .html carries a generator tag)
  index.html, 404.html, NAME/index.html, blog/index.html, blog/SLUG/index.html
  sitemap.xml, feed.xml (RSS, once there is at least one post)
  blog/_drafts/              draft previews (gitignored), with --drafts

The build never overwrites an .html file that lacks the generator tag (hand-written
files such as the redirects in about/ and resume/), and removes generated pages
whose source file is gone.
"""
from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import html
import os
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://samkolhatkar.github.io"
AUTHOR = "Sampada Kolhatkar"
PAGES = ROOT / "pages"
POSTS = ROOT / "posts"
DRAFTS = ROOT / "drafts"
BLOG = ROOT / "blog"
DRAFT_OUT = BLOG / "_drafts"
TEMPLATE = ROOT / "tools" / "templates" / "base.html"
SITEMAP = ROOT / "sitemap.xml"
FEED = ROOT / "feed.xml"

MARKER = '<meta name="generator" content="tools/build.py">'
NOINDEX = '<meta name="robots" content="noindex">'
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LANG_RE = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]+)*$")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

# Folders that are not pages: a pages/NAME.md must not use these names.
RESERVED = {"assets", "files", "images", "tools", "pages", "posts", "drafts"}
# Folders never scanned for generated files.
SKIP_DIRS = {".git", "_old_folder", "drafts", ".venv", "node_modules", "_drafts"}

PAGE_KEYS = {"title", "page_title", "description", "math", "noindex", "sitemap"}
POST_KEYS = {"title", "subtitle", "date", "lang", "description", "draft"}

# Loaded on pages with math (all blog pages, and pages with "math: true").
KATEX = """\
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"
    onload="renderMathInElement(document.getElementById('content'), {delimiters: [{left: '$$', right: '$$', display: true}, {left: '$', right: '$', display: false}, {left: '\\\\(', right: '\\\\)', display: false}, {left: '\\\\[', right: '\\\\]', display: true}], ignoredClasses: ['nomath'], throwOnError: false});"></script>"""
RSS = f'  <link rel="alternate" type="application/rss+xml" title="{AUTHOR} · Blog" href="/feed.xml">'


class BuildError(Exception):
    pass


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def plain(fragment: str) -> str:
    """HTML fragment -> plain text."""
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def show_date(d: dt.date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def is_true(value: str | None) -> bool:
    return (value or "").strip().lower() in {"true", "yes", "1"}


COMMENT = r"<!--(?:(?!-->).)*-->"


def strip_comments(text: str) -> str:
    """Remove HTML comments; a comment on lines of its own takes those lines with it."""
    text = re.sub(rf"^[ \t]*{COMMENT}[ \t]*(?:\n|\Z)", "", text, flags=re.M | re.S)
    return re.sub(COMMENT, "", text, flags=re.S)


# --------------------------------------------------------------------------
# Front matter
# --------------------------------------------------------------------------

def parse_front_matter(text: str, path: Path, allowed: set[str]) -> tuple[dict, str]:
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", text, re.S)
    if not m:
        raise BuildError(f"{rel(path)}: must start with a '---' header block (title, ...)")
    meta = {}
    for n, line in enumerate(m.group(1).splitlines(), start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise BuildError(f"{rel(path)}, line {n}: expected 'key: value', got {line!r}")
        key = key.strip().lower()
        if key not in allowed:
            raise BuildError(f"{rel(path)}, line {n}: unknown field '{key}:' "
                             f"(allowed: {', '.join(sorted(allowed))})")
        value = value.strip()
        if len(value) >= 2 and value[0] in "\"'" and value[-1] == value[0]:
            value = value[1:-1]
        else:
            value = re.sub(r"\s+#.*$", "", value)   # trailing comment
        meta[key] = value
    return meta, text[m.end():]


# --------------------------------------------------------------------------
# Markdown
# --------------------------------------------------------------------------

# Things handled before Markdown sees the text. Order matters: code first, then
# ::: blocks, comments, line breaks, math, lone dollar signs.
PROTECT_RE = re.compile(r"""
    (?P<fence>^[ \t]*(?P<f>`{3,}|~{3,})(?P<info>[^\n]*)\n(?P<fbody>.*?)^[ \t]*(?P=f)[ \t]*$)
  | (?P<container>^:::[ \t]*(?P<cls>[A-Za-z][\w-]*)[ \t]*\n(?P<cbody>.*?)^:::[ \t]*$)
  | (?P<code>(?P<bt>`+)(?:(?!\n[ \t]*\n).)+?(?P=bt))
  | (?P<linecomment>^[ \t]*<!--(?:(?!-->).)*-->[ \t]*(?:\n|\Z))
  | (?P<comment><!--(?:(?!-->).)*-->)
  | (?P<br>(?<!\\)\\[ \t]*(?=\n))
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
        raise BuildError("the 'markdown' package is missing. Run with:  uv run tools/build.py\n"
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
        if m.group("container"):                       # ::: name ... :::
            cls = m.group("cls")
            inner = markdown_to_html(m.group("cbody"), path).strip()
            lst = re.match(r"<(ul|ol)>", inner)
            if lst and inner.endswith(f"</{lst.group(1)}>"):
                out = f'<{lst.group(1)} class="{cls}">' + inner[lst.end():]
            else:
                out = f'<div class="{cls}">\n{inner}\n</div>'
            return "\n\n" + token(out, block=True) + "\n\n"
        if m.group("code"):
            return m.group(0)
        if m.group("linecomment") or m.group("comment"):
            return ""
        if m.group("br"):
            return "<br>"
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


# --------------------------------------------------------------------------
# Frame
# --------------------------------------------------------------------------

PLACEHOLDER = re.compile(r"^[ \t]*\{\{(?P<line>\w+)\}\}[ \t]*\n|\{\{(?P<name>\w+)\}\}", re.M)


def load_template() -> str:
    if not TEMPLATE.exists():
        raise BuildError(f"{rel(TEMPLATE)} is missing")
    return strip_comments(TEMPLATE.read_text(encoding="utf-8"))


def render_frame(template: str, *, source: str, page_title: str, description: str, url: str,
                 content: str, og_type: str = "website", canonical: bool = True,
                 noindex: bool = False, math: bool = False, rss: bool = False,
                 published: dt.date | None = None, main_class: str = "page") -> str:
    head_meta = ["  " + MARKER]
    if noindex:
        head_meta.append("  " + NOINDEX)
    if canonical:
        head_meta.append(f'  <link rel="canonical" href="{url}">')
    head_extra = []
    if math:
        head_extra.append(KATEX)
    if rss:
        head_extra.append(RSS)
    if published:
        head_extra.append(f'  <meta property="article:published_time" content="{published.isoformat()}">')
    values = {
        "generated_note": (f"  <!-- Generated by tools/build.py from {source}. Do not edit this file:\n"
                           f"       edit {source}, then run: uv run tools/build.py -->"),
        "page_title": html.escape(page_title),
        "description": html.escape(description),
        "head_meta": "\n".join(head_meta),
        "og_type": og_type,
        "url": url,
        "head_extra": "\n" + "\n".join(head_extra) if head_extra else "",
        "main_class": main_class,
        "content": content.strip("\n"),
    }

    def fill(m: re.Match) -> str:
        key = m.group("line") or m.group("name")
        if key not in values:
            raise BuildError(f"{rel(TEMPLATE)}: unknown placeholder {{{{{key}}}}}")
        if m.group("line"):
            return values[key] + "\n" if values[key] else ""
        return values[key]

    return PLACEHOLDER.sub(fill, template)   # single pass: content is not re-scanned


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------

@dataclass
class Page:
    name: str
    source: Path
    title: str
    page_title: str
    description: str
    math: bool
    noindex: bool
    in_sitemap: bool
    body: str                # HTML

    @property
    def path(self) -> str:   # URL path
        return {"index": "/", "404": "/404.html"}.get(self.name, f"/{self.name}/")

    @property
    def out(self) -> Path:
        return {"index": ROOT / "index.html", "404": ROOT / "404.html"}.get(
            self.name, ROOT / self.name / "index.html")


def load_page(src: Path) -> Page:
    name = src.stem
    if not SLUG_RE.match(name):
        raise BuildError(f"{rel(src)}: file name must be lowercase letters, digits and hyphens "
                         f"(it becomes the address /{name}/)")
    if name in RESERVED:
        raise BuildError(f"{rel(src)}: '{name}' is a reserved folder name, choose another")
    meta, body = parse_front_matter(src.read_text(encoding="utf-8"), src, PAGE_KEYS)
    title = meta.get("title", "").strip()
    if not title:
        raise BuildError(f"{rel(src)}: 'title:' is missing")
    noindex = is_true(meta.get("noindex"))
    return Page(
        name=name, source=src, title=title,
        page_title=meta.get("page_title", "").strip() or f"{title} · {AUTHOR}",
        description=meta.get("description", "").strip() or title,
        math=is_true(meta.get("math")),
        noindex=noindex,
        in_sitemap=not noindex and meta.get("sitemap", "").strip().lower() not in {"false", "no", "0"},
        body=markdown_to_html(body, src),
    )


def page_content(title_html: str, body: str) -> str:
    return f'      <h1 class="page__title">{title_html}</h1>\n\n{body.strip()}'


def render_page(template: str, page: Page) -> str:
    return render_frame(
        template, source=rel(page.source), page_title=page.page_title,
        description=page.description, url=SITE + page.path,
        canonical=page.name != "404",          # 404.html is shown for any unknown address
        noindex=page.noindex, math=page.math,
        content=page_content(html.escape(page.title, quote=False), page.body))


# --------------------------------------------------------------------------
# Blog posts
# --------------------------------------------------------------------------

@dataclass
class Post:
    slug: str
    title_html: str
    subtitle_html: str       # "" if none
    date: dt.date
    lang: str
    description: str         # plain text
    source: Path
    body: str                # HTML
    draft: bool

    @property
    def url(self) -> str:
        return f"{SITE}/blog/{self.slug}/"


def load_post(src: Path) -> Post:
    slug = src.stem
    if not SLUG_RE.match(slug):
        raise BuildError(f"{rel(src)}: file name must be lowercase letters, digits and hyphens "
                         f"(it becomes the address /blog/{slug}/)")
    meta, body = parse_front_matter(src.read_text(encoding="utf-8"), src, POST_KEYS)
    title = meta.get("title", "").strip()
    if not title:
        raise BuildError(f"{rel(src)}: 'title:' is missing")
    try:
        date = dt.date.fromisoformat(meta.get("date", "").strip())
    except ValueError:
        raise BuildError(f"{rel(src)}: 'date:' must look like 2027-01-15") from None
    lang = meta.get("lang", "en").strip() or "en"
    if not LANG_RE.match(lang):
        raise BuildError(f"{rel(src)}: 'lang:' should be a language code such as en, mr or sa")
    subtitle = meta.get("subtitle", "").strip()
    description = meta.get("description", "").strip() or subtitle or title
    body_html = markdown_to_html(body, src) if src.suffix == ".md" else strip_comments(body)
    return Post(slug, html.escape(title, quote=False), html.escape(subtitle, quote=False),
                date, lang, description, src, body_html, is_true(meta.get("draft")))


def render_post(template: str, post: Post, url: str, noindex: bool = False) -> str:
    subtitle = (f'          <p class="post__subtitle">{post.subtitle_html}</p>\n'
                if post.subtitle_html else "")
    content = (
        f'      <article class="post" lang="{html.escape(post.lang)}">\n'
        f'        <header class="post__header">\n'
        f'          <h1 class="post__title">{post.title_html}</h1>\n'
        f'{subtitle}'
        f'          <p class="post__date"><time datetime="{post.date.isoformat()}">{show_date(post.date)}</time></p>\n'
        f'        </header>\n'
        f'        <div class="post__body">\n'
        f'{post.body.strip()}\n'
        f'        </div>\n'
        f'        <footer class="post__footer"><a href="/blog/">&larr; All posts</a></footer>\n'
        f'      </article>')
    return render_frame(
        template, source=rel(post.source), page_title=f"{plain(post.title_html)} · {AUTHOR}",
        description=post.description, url=url, og_type="article", noindex=noindex,
        math=True, rss=True, published=post.date, main_class="page blog", content=content)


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


def render_blog_index(template: str, page: Page, posts: list[Post], drafts: bool = False) -> str:
    title, body, url = page.title, page.body, SITE + page.path
    if drafts:
        title, url = "Drafts", f"{SITE}/blog/_drafts/"
        body = ('<p class="blog__intro">Local preview only. This folder is gitignored '
                'and never published.</p>')
    content = page_content(html.escape(title, quote=False), body) + "\n\n" + \
        list_html(posts, "/blog/_drafts/" if drafts else "/blog/")
    return render_frame(
        template, source=rel(page.source), page_title=page.page_title,
        description=page.description, url=url, noindex=drafts or page.noindex,
        math=True, rss=True, main_class="page blog", content=content)


# --------------------------------------------------------------------------
# Sitemap, feed
# --------------------------------------------------------------------------

def sitemap_xml(pages: list[Page], posts: list[Post]) -> str:
    listed = sorted((p for p in pages if p.in_sitemap and p.name not in {"404", "blog"}),
                    key=lambda p: (p.name != "index", p.name))
    lines = [f"  <url><loc>{SITE}{p.path}</loc></url>" for p in listed]
    if posts:
        lines.append(f"  <url><loc>{SITE}/blog/</loc><lastmod>{posts[0].date.isoformat()}</lastmod></url>")
        lines += [f"  <url><loc>{p.url}</loc><lastmod>{p.date.isoformat()}</lastmod></url>" for p in posts]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            "<!-- Generated by tools/build.py; do not edit. Lists every page in pages/ except\n"
            "     those with 'noindex: true' or 'sitemap: false', plus the blog once it has posts. -->\n"
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(lines) + "\n</urlset>\n")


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
<!-- generated by tools/build.py -->
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{AUTHOR} · Blog</title>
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

def generated_files() -> list[Path]:
    """Every .html file in the site that carries the generator tag."""
    found = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if name.endswith(".html"):
                path = Path(dirpath) / name
                if MARKER in path.read_text(encoding="utf-8", errors="replace"):
                    found.append(path)
    return found


def load_posts(folder: Path) -> list[Post]:
    if not folder.is_dir():
        return []
    posts, seen = [], {}
    for src in sorted(folder.glob("*.md")) + sorted(folder.glob("*.html")):
        if src.stem in seen:
            raise BuildError(f"{rel(seen[src.stem])} and {rel(src)} would have the same address "
                             f"/blog/{src.stem}/. Rename or delete one of them.")
        seen[src.stem] = src
        posts.append(load_post(src))
    return sorted(posts, key=lambda p: (p.date, p.slug), reverse=True)


def build(drafts: bool) -> None:
    template = load_template()
    writes: dict[Path, str] = {}
    deletes: list[Path] = []

    # 1. Pages
    if not PAGES.is_dir():
        raise BuildError("the pages/ folder is missing")
    pages = [load_page(src) for src in sorted(PAGES.glob("*.md"))]
    blog_page = next((p for p in pages if p.name == "blog"), None)
    if blog_page is None:
        raise BuildError("pages/blog.md is missing (it holds the title and intro of the blog list)")
    for page in pages:
        if page.name != "blog":
            writes[page.out] = render_page(template, page)

    # 2. Blog posts
    posts = []
    for post in load_posts(POSTS):
        if post.draft:
            print(f"skipped  {rel(post.source)} (draft: true)")
            continue
        writes[BLOG / post.slug / "index.html"] = render_post(template, post, post.url)
        posts.append(post)
    writes[blog_page.out] = render_blog_index(template, blog_page, posts)

    # 3. Sitemap, feed
    writes[SITEMAP] = sitemap_xml(pages, posts)
    intro = re.search(r'<p class="blog__intro">(.*?)</p>', blog_page.body, re.S)
    if posts:
        writes[FEED] = feed_xml(posts, plain(intro.group(1)) if intro else blog_page.description)
    elif FEED.exists():
        deletes.append(FEED)

    # 4. Never overwrite hand-written files; remove generated pages whose source is gone
    clashes = [path for path in writes if path.suffix == ".html" and path.exists()
               and MARKER not in path.read_text(encoding="utf-8")]
    if clashes:
        raise BuildError("these hand-written files would be overwritten:\n"
                         + "\n".join(f"         {rel(p)}" for p in clashes)
                         + "\n       Move their content into pages/ (or posts/) and delete them, "
                           "or rename the source file.")
    deletes += [path for path in generated_files() if path not in writes]

    # 5. Draft previews (gitignored)
    draft_count = 0
    if drafts:
        draft_posts = load_posts(DRAFTS)
        draft_files = {DRAFT_OUT / "index.html": render_blog_index(template, blog_page, draft_posts, drafts=True)}
        for post in draft_posts:
            draft_files[DRAFT_OUT / post.slug / "index.html"] = render_post(
                template, post, f"{SITE}/blog/_drafts/{post.slug}/", noindex=True)
        if DRAFT_OUT.exists():
            shutil.rmtree(DRAFT_OUT)
        for path, text in draft_files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        for post in draft_posts:
            if (DRAFTS / post.slug).is_dir():
                shutil.copytree(DRAFTS / post.slug, DRAFT_OUT / post.slug, dirs_exist_ok=True)
        draft_count = len(draft_posts)

    # 6. Apply (everything above was validated first)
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
        if path.parent != ROOT and not any(path.parent.iterdir()):
            path.parent.rmdir()

    summary = f"{len(pages)} page(s), {len(posts)} post(s)"
    if drafts:
        summary += f", {draft_count} draft(s) at http://localhost:8000/blog/_drafts/"
    print(f"{summary}. {changed} file(s) changed.")


# --------------------------------------------------------------------------
# new / publish
# --------------------------------------------------------------------------

def check_free(slug: str) -> None:
    if not SLUG_RE.match(slug):
        raise BuildError("SLUG must be lowercase letters, digits and hyphens, e.g. ehrhart-intro")
    for p in (POSTS / f"{slug}.md", POSTS / f"{slug}.html",
              DRAFTS / f"{slug}.md", DRAFTS / f"{slug}.html", BLOG / slug):
        if p.exists():
            raise BuildError(f"{rel(p)} already exists")


def new(slug: str, as_html: bool) -> None:
    check_free(slug)
    DRAFTS.mkdir(exist_ok=True)
    header = (f"---\ntitle: Post title\nsubtitle: One-line subtitle\n"
              f"date: {dt.date.today().isoformat()}\nlang: en\n---\n\n")
    if as_html:
        body = ("<p>Start writing here. Inline math: $\\chi_G(x,y)$.</p>\n\n"
                "<!-- Paragraphs <p>, headings <h2>, lists <ul><li>, links <a href=\"...\">,\n"
                "     figures <figure><img src=\"picture.png\" alt=\"...\"><figcaption>...</figcaption></figure>\n"
                "     (put pictures in drafts/" + slug + "/), Sanskrit verse <p class=\"verse\" lang=\"sa\">...<br>...</p>.\n"
                "     Comments like this one are removed from the published page. -->\n")
        path = DRAFTS / f"{slug}.html"
    else:
        body = "Start writing here.\n"
        path = DRAFTS / f"{slug}.md"
    path.write_text(header + body, encoding="utf-8")
    print(f"created  {rel(path)}")
    print(f"preview: uv run tools/build.py --drafts, then http://localhost:8000/blog/_drafts/{slug}/")


def publish(slug: str) -> None:
    md, page, assets = DRAFTS / f"{slug}.md", DRAFTS / f"{slug}.html", DRAFTS / slug
    if md.exists() == page.exists():
        raise BuildError(f"expected exactly one of {rel(md)} or {rel(page)}")
    src = md if md.exists() else page
    target_dir = BLOG / slug
    if (POSTS / f"{slug}.md").exists() or (POSTS / f"{slug}.html").exists() \
            or (target_dir / "index.html").exists():
        raise BuildError(f"a published post /blog/{slug}/ already exists")
    if assets.is_dir():
        for f in assets.rglob("*"):
            if f.is_file() and (target_dir / f.relative_to(assets)).exists():
                raise BuildError(f"{rel(target_dir / f.relative_to(assets))} already exists")
    load_post(src)                                 # validate before moving anything
    POSTS.mkdir(exist_ok=True)
    shutil.move(str(src), POSTS / src.name)
    print(f"moved    {rel(src)} -> posts/{src.name}")
    if assets.is_dir():
        shutil.copytree(assets, target_dir, dirs_exist_ok=True)
        shutil.rmtree(assets)
        print(f"moved    {rel(assets)}/ -> blog/{slug}/")
    build(drafts=False)
    print(f"Next: preview http://localhost:8000/blog/{slug}/, then git add -A, commit and push.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the site (see the top of this file).")
    parser.add_argument("--drafts", action="store_true", help="also build draft previews into blog/_drafts/")
    sub = parser.add_subparsers(dest="command")
    p_new = sub.add_parser("new", help="start a new blog draft in drafts/")
    p_new.add_argument("slug")
    p_new.add_argument("--html", action="store_true", help="HTML draft instead of Markdown")
    p_pub = sub.add_parser("publish", help="move a draft into posts/ and build")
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
