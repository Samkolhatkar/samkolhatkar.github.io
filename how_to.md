# How to edit this website

Reference notes for maintaining <https://samkolhatkar.github.io>.

---

## 1. Overview

- The site is plain HTML and CSS, served directly by GitHub Pages from the
  `master` branch. What is in the repo is exactly what is online.
- Normal pages need **no build step**: edit the `.html` file, preview, push.
- Only the blog has a small build script (section 7), which turns Markdown
  posts into HTML pages.
- The empty file `.nojekyll` tells GitHub Pages not to run Jekyll. Keep it.

## 2. Structure

```
index.html               About (home page)          → /
research/index.html      Research (loads KaTeX)      → /research/
talks/index.html         Talks                       → /talks/
activities/index.html    Activities                  → /activities/
industry/index.html      Industry                    → /industry/
personal/index.html      Personal                    → /personal/
terms/index.html         Terms (not in the menu)     → /terms/
cv/index.html            CV (not in the menu, noindex) → /cv/
404.html                 shown for unknown addresses
about/, about.html       redirect to /       (old addresses)
resume/                  redirects to /cv/   (old address)

blog/index.html          blog post list              → /blog/
blog/<slug>/index.html   one blog post               → /blog/<slug>/
posts/<slug>.md          Markdown source of a post
drafts/                  unpublished drafts (gitignored, local only)
tools/build_blog.py      blog build script
tools/post-template.html page frame used for Markdown posts
tools/requirements.txt   Python dependency (only needed without uv)

assets/style.css         all styling (light + automatic dark mode)
assets/main.js           mobile menu, "Follow" button, active menu link, footer year
assets/favicon.svg       browser tab icon
images/profile.png       profile photo (keep it square)
files/                   PDFs and downloads, e.g. /files/MasterThesis.pdf

sitemap.xml              list of public pages for search engines
feed.xml                 RSS feed of the blog (generated)
robots.txt               instructions for search engines
.nojekyll                switches Jekyll off on GitHub Pages
README.md                short description shown on the GitHub repo page
```

A folder containing `index.html` becomes an address ending in `/`:
`talks/index.html` is served at `/talks/`.

## 3. Editing a page

Every page has the same **frame**:

- `<head>`: title, description, link-preview tags, Search Console tag,
  Google Analytics, fonts, stylesheet, script
- top bar (name + menu)
- sidebar (photo, name, संपदा कोल्हटकर, LinkedIn, GitHub)
- footer

Only the content between `<main id="content" class="page">` and `</main>` is
page-specific, plus these lines in the `<head>`: `<title>`,
`meta name="description"`, `link rel="canonical"`, `og:title`,
`og:description`, `og:url`.

### Building blocks inside `<main>`

```html
<h1 class="page__title">Page title</h1>
<h2>Section</h2>
<h3>Sub-section</h3>
<p>Text with a <a href="https://example.org">link</a>.</p>

<ul>                            <!-- normal list -->
  <li>Item</li>
</ul>

<ul class="entries">            <!-- list with more space between items -->
  <li>
    <strong>Talk title</strong><br>
    <a href="...">Seminar name</a><br>
    <span class="meta">Venue · Date</span>   <!-- muted grey line -->
  </li>
</ul>

<div class="embed">             <!-- iframe that shrinks on phones -->
  <iframe src="..." height="578" width="504" title="..." loading="lazy"></iframe>
</div>

<span lang="mr">मराठी मजकूर</span>   <!-- Marathi text -->
<span lang="sa">संस्कृतम्</span>     <!-- Sanskrit text -->
```

### Math

Only pages that load KaTeX render math (currently `research/` and all blog
posts). Write `$\chi_G(x,y)$` for inline math and `$$ ... $$` on its own line
for display math. To add math to another page, copy the KaTeX lines (the
comment `KaTeX math` and the three lines below it) from the `<head>` of
`research/index.html`.

### Hiding content

Wrap anything in an HTML comment to hide it without deleting it:

```html
<!-- <li><a href="/publications/">Publications</a></li> -->
```

Comments are **not** shown on the page but are visible to anyone using
"View source". Content currently kept as comments:

- menu on every page: Publications, Teaching, CV, Guide, Blog
- sidebar on every page: Location, Employer, Email, Google Scholar, ORCID,
  ResearchGate, Twitter
- About: thesis/advisor note under Education
- Research: long thesis abstract, REACT project
- CV: the old template CV

### Changing the shared frame

The menu, sidebar and footer are repeated in **every** `.html` file, including
`tools/post-template.html`, `blog/index.html` and hand-written blog posts.
To change them everywhere, use find-and-replace across the folder
(VS Code: `Cmd+Shift+H`), then run the blog build (section 7) so generated
posts pick up the change.

## 4. Adding a page

1. Copy an existing page, e.g. `talks/index.html` → `newpage/index.html`.
2. In the `<head>`, update `<title>`, `description`, `canonical`, `og:title`,
   `og:description`, `og:url`.
3. Replace the content inside `<main>`.
4. To show it in the menu, add `<li><a href="/newpage/">New page</a></li>` to
   the `<nav>` list in every `.html` file and in `tools/post-template.html`
   (section 3, "Changing the shared frame").
5. Add a line to `sitemap.xml` above the `BLOG:START` marker (or above
   `</urlset>` if there is no marker):
   `<url><loc>https://samkolhatkar.github.io/newpage/</loc></url>`
6. For a page that should not appear in search results, add
   `<meta name="robots" content="noindex">` to its `<head>` (as in `cv/`) and
   leave it out of the sitemap.

The current page is highlighted in the menu automatically by `assets/main.js`.

## 5. Design reference

All colours and sizes are CSS variables at the top of `assets/style.css`.
The dark theme is the `@media (prefers-color-scheme: dark)` block right below.

| Setting | Value | Variable |
|---|---|---|
| Background | `#f8f8fb` (dark: `#15171c`) | `--bg` |
| Text | `#494e52` | `--text` |
| Headings | `#2a2e33` | `--heading` |
| Muted text (dates, venues) | `#7a8288` | `--muted` |
| Lines and borders | `#e3e5ea` | `--border` |
| Accent / links | `#1e67b6` (dark: `#6ea8ec`) | `--accent` |
| Footer strip | `#f0f1f5` | `--footer-bg` |
| Space at the window edges | 1.25rem (phones) → 3rem (large screens) | `--gutter` |
| Sidebar width | 200px | `--sidebar-width` |
| Gap sidebar ↔ content (also top bar) | 2.5rem | `--column-gap` |
| Longest text line on pages | 85 characters | `--measure` |
| Font | system font (San Francisco, Segoe UI, …) | `--font-sans` |

Layout by screen width:

- under ~770px: menu collapses into the ☰ button
- under ~925px: sidebar becomes a compact row with a "Follow" button
- ~925px and wider: two columns; the top bar uses the same columns, so the
  name sits above the sidebar and the menu starts where the content starts

Other behaviour:

- Dark mode follows the visitor's system setting.
- The fade-in on page load is switched off for visitors who set
  "reduce motion" in their system.
- The footer year updates itself (`data-current-year` in the footer, filled in
  by `assets/main.js`).
- Blog styles (list and posts) are in the "Blog" section of `style.css` and
  only apply to blog pages. Posts use a narrower text column and more line
  spacing than normal pages.

## 6. Preview locally

```bash
python3 -m http.server 8000 --directory ~/Documents/Personal/samkolhatkar.github.io
```

Open <http://localhost:8000> and hard-refresh with `Cmd+Shift+R` after changes.
Stop the server with `Ctrl+C`.

- Do not open the `.html` files directly (`file://…`): links start with `/`,
  so styles and scripts would not load.
- "Directory listing for /" instead of the site: the server was started in
  the wrong folder. Use `--directory` as above.
- "Address already in use": an old server is still running.
  `lsof -nP -iTCP:8000 -sTCP:LISTEN` shows its PID, then `kill <PID>`.
  Or use another port, e.g. `8001`.
- Phone view: DevTools (`Cmd+Option+I`) → device toolbar icon.
- Dark mode: DevTools → `Cmd+Shift+P` → "Emulate CSS prefers-color-scheme: dark",
  or switch macOS to Dark in System Settings → Appearance.

## 7. Blog

The list page and the posts use the same frame as the rest of the site; only
the content area has the blog layout (title + date on one line, subtitle below;
posts with a large title, subtitle, date and a rule).

### Requirements

The script needs Python 3 and one package (`markdown`). Easiest is `uv`
(install once with `brew install uv`); it installs the package automatically:

```bash
uv run tools/build_blog.py
```

Without uv:

```bash
python3 -m venv .venv
.venv/bin/pip install -r tools/requirements.txt
.venv/bin/python tools/build_blog.py        # use this instead of "uv run ..."
```

### Writing a post, step by step

Run all commands from the repo folder.

```bash
uv run tools/build_blog.py new my-post        # 1. creates drafts/my-post.md
#                                                2. write the post in that file
uv run tools/build_blog.py --drafts           # 3. build previews of all drafts
python3 -m http.server 8000                   #    (second terminal) then open
#                                                http://localhost:8000/blog/_drafts/my-post/
uv run tools/build_blog.py publish my-post    # 4. move into the site and build
git add -A && git commit -m "Blog: My post" && git push   # 5. go live
```

After editing a published post (`posts/my-post.md`), run
`uv run tools/build_blog.py` (without `--drafts`), preview, commit, push.
**Always run the build before committing**: it updates the post list,
`sitemap.xml` and `feed.xml`.

### File names

- The file name is the address: `drafts/my-post.md` → `/blog/my-post/`.
- Lowercase letters, digits and hyphens only, e.g. `ehrhart-intro`,
  `prithvi-antarang-1`. Use Latin letters even for Marathi posts; the real
  title (in any script) goes inside the file.
- Do not rename a published post: the old address would stop working.

### Drafts

- `drafts/` is gitignored: drafts are never committed or published, and they
  exist **only on this computer** (no backup). Copy important drafts somewhere
  safe yourself.
- Previews are built into `blog/_drafts/` (also gitignored, marked noindex).
- To delete a draft: delete the file, then run the build with `--drafts` again.

### Markdown post format

```markdown
---
title: Counting lattice points, gently
subtitle: A first look at Ehrhart polynomials   # optional
date: 2027-01-15                                # YYYY-MM-DD, required
lang: en                                        # en, mr (Marathi) or sa (Sanskrit)
description: ...                                # optional, for search results and link previews
draft: true                                     # optional, skips a post in posts/
---

Text. Paragraphs are separated by a blank line.
```

The `description` defaults to the subtitle (or the title). Posts are listed
newest first by `date`.

Body syntax:

| What | How |
|---|---|
| Heading | `## Section`, `### Sub-section` |
| Bold, italic | `**bold**`, `*italic*` |
| Link | `[text](https://example.org)` |
| List | lines starting with `- ` or `1. ` |
| Quote | lines starting with `> ` |
| Inline math | `$\chi_G(x,y)$` or `\( ... \)` |
| Display math | `$$ ... $$` or `\[ ... \]` |
| Literal dollar sign | `\$5` (a lone `$` is also left alone) |
| Footnote | `text[^1]` and, further down, `[^1]: the note` |
| Table | `| a | b |` / `|---|---|` / `| 1 | 2 |` |
| Code | `` `inline` `` or a block between ```` ``` ```` lines |
| Picture with caption | `![alt text](picture.png "Caption")` |
| Site image | `![alt](/images/profile.png)` |
| Verse (centred, serif Devanagari) | see below |
| Marathi words in an English post | `<span lang="mr">...</span>` |
| Greek | type directly (α, β, Δ), or `\alpha` inside math |
| Anything else | raw HTML is allowed |

Verses (one verse line per line; use `mr` for Marathi):

````markdown
```verse sa
धर्मक्षेत्रे कुरुक्षेत्रे समवेता युयुत्सवः ।
मामकाः पाण्डवाश्चैव किमकुर्वत सञ्जय ॥
```
````

Pictures for a post go in a folder next to the draft: `drafts/my-post/picture.png`.
`publish` moves them to `blog/my-post/`, so `![...](picture.png ...)` keeps working.

### HTML posts

For full control, write a post in HTML:

```bash
uv run tools/build_blog.py new my-post --html     # creates drafts/my-post.html
```

Edit the marked parts: the `<h1 class="post__title">`, the subtitle, the date
(`<time datetime="YYYY-MM-DD">` and the displayed text), `lang` on `<article>`,
the description/`og:` lines in the `<head>`, and the body. Delete the tips
comment before publishing. Preview and publish exactly like Markdown posts.

The script never modifies hand-written HTML posts; it only reads their title,
subtitle and date for the list. A published HTML post lives directly at
`blog/my-post/index.html`; edit it there.

### What the script changes

| File | What |
|---|---|
| `blog/<slug>/index.html` | created for every `posts/<slug>.md` (marked as generated) |
| `blog/index.html` | only the list between `POSTS:START` and `POSTS:END` |
| `sitemap.xml` | only the lines between `BLOG:START` and `BLOG:END` |
| `feed.xml` | the whole file (RSS), once there is at least one post |
| `blog/_drafts/` | draft previews, with `--drafts` |

If a Markdown post is deleted from `posts/`, its generated page is removed on
the next build. Running the build twice in a row changes nothing.

### Showing the blog in the menu

The "Blog" menu item is a comment on every page until it is uncommented. To show it:

1. In every `.html` file **and** `tools/post-template.html` and
   `blog/index.html`, change
   `<!-- <li><a href="/blog/">Blog</a></li> -->` to
   `<li><a href="/blog/">Blog</a></li>`
   (find-and-replace across the folder).
2. Hand-written HTML posts need the same change.
3. Run `uv run tools/build_blog.py`, preview, commit, push.

The Blog link stays highlighted on all `/blog/...` pages.

### Common build errors

| Message | Fix |
|---|---|
| `must start with a '---' header block` | The file must begin with `---`, the fields, `---` |
| `'title:' is missing` | Add a `title:` line to the header |
| `'date:' must look like 2027-01-15` | Use `YYYY-MM-DD` |
| `file name must be lowercase letters, digits and hyphens` | Rename the file |
| `... would have the same URL` | A Markdown post and an HTML post share a slug; rename one |
| `... already exists` (new / publish) | Choose another slug |
| `the 'markdown' package is missing` | Use `uv run ...`, or the `.venv` setup above |
| `could not find the title / date` (HTML post) | The HTML post lost its `post__title` or `<time datetime=...>`; restore them |

## 8. Publishing

```bash
git pull                                # first, if anything was changed elsewhere
git add -A
git commit -m "Describe the change"
git push
```

- GitHub Pages: Settings → Pages → "Deploy from a branch", `master`, `/ (root)`.
- The site updates 1–2 minutes after a push (sometimes up to ~10). Watch the
  repo's **Actions** tab ("pages build and deployment"). Browsers may cache the
  old version for a few minutes: hard-refresh with `Cmd+Shift+R`.
- Bigger changes: work on a branch (`git checkout -b name`), preview, then
  `git checkout master && git merge name && git push`.
- Undo the last published commit: `git revert --no-edit HEAD && git push`.

## 9. Checklist after a bigger change

- [ ] All menu pages load; the current page is highlighted in the menu
- [ ] `/about/` → `/` and `/resume/` → `/cv/` redirect
- [ ] `/files/MasterThesis.pdf` opens
- [ ] A made-up address (e.g. `/xyz/`) shows the 404 page
- [ ] Math on Research, LinkedIn embed on Industry, Marathi text on Personal
- [ ] Blog list and a post (if published): dates, subtitles, math
- [ ] Phone width and dark mode
- [ ] Google Analytics → Reports → Realtime shows a visitor while browsing

## 10. Analytics and search

- Google Analytics 4: ID `G-PGKZBC5QL4`, in the `<head>` of every page and of
  `tools/post-template.html`. Keep it when copying pages.
- Google Search Console: the `google-site-verification` tag in every `<head>`.
  Removing it would break the verification.
- `sitemap.xml`: list of public pages; add a line for every new public page
  (blog posts are added automatically).
- `feed.xml`: RSS feed of the blog, generated by the build script; each page
  links to it from the `<head>`.
- `robots.txt`: points search engines to the sitemap.

## 11. Public vs private

- The repository is public. Every file, every HTML comment and the full git
  history can be read on GitHub.
- Every file in the repo is also reachable on the website at its path, even if
  no page links to it (e.g. `files/notes.pdf` → `/files/notes.pdf`, or this
  file at `/how_to.md`). That is "unlisted", not private.
- Keep anything private outside this repo (e.g. a private repo or a cloud
  drive). Blog drafts are safe only because `drafts/` is gitignored.
- For a truly private page: a password-encrypted page (StatiCrypt), a
  shared cloud-drive link, or a separate host with login protection.

## 12. Troubleshooting

**Deployment stuck in "Queued"** (Actions tab): wait 15–30 minutes, and check
<https://www.githubstatus.com>. If still queued: open the run → Cancel workflow
→ Re-run all jobs. If that does not help: Settings → Pages, set the branch to
`None`, save, then back to `master` / `(root)` and save; this starts a fresh
deployment. Pushing extra commits does not help.

**Live site still shows the old version**: check that the latest Actions run is
green and that the commit is on `master`; then hard-refresh or use a private
window.

**Working from more than one computer**:

- Always `git pull` before editing.
- Do not merge or push an old local branch that was rewritten on GitHub; that
  brings old commits back and can create merge conflicts (files containing
  `<<<<<<<` / `>>>>>>>` lines get published as-is).
- To make a computer's copy exactly match GitHub (discards local changes):
  `git fetch origin && git checkout master && git reset --hard origin/master`.

**Styles look broken locally**: the server was started in the wrong folder, or
the page was opened as a file (section 6).

**Math shows as raw `$...$`**: the page does not load KaTeX (section 3, Math),
or the formula has a typo; KaTeX shows faulty formulas in red text.

**A change to the menu/sidebar/footer is missing on blog posts**: update
`tools/post-template.html` and rebuild (section 3, "Changing the shared frame").
