#!/usr/bin/env python3
"""Super Pack Center catalog builder.

Run from the repository root after adding or editing coloring pages:

    python3 tools/build_catalog.py

What it does (safe to run again and again, it never deletes content):
  1. Reads every single coloring page at coloring-pages/<category>/<slug>/index.html
     and builds data/catalog.json (name, category, tags, ages, difficulty, files, date added).
  2. Makes small WebP and JPG thumbnails in previews/thumbs/ for fast library cards.
  3. Makes an A4 copy of every US Letter PDF in packs/singles-a4/ (and of the collection PDFs in packs/a4/).
  4. Generates the library (/coloring-pages/), the online coloring tool (/color-online/) and favorites (/favorites/).
  5. Standardizes the main menu, loads platform.css / platform.js on every page, adds the action bar
     (Color online, Print, A4 PDF, Save, Share) and age/difficulty badges to single pages, and adds
     hidden ad placeholders (they stay invisible until assets/ads-config.js is configured).
  6. Adds the new pages to sitemap.xml.

To add a new coloring page: create its folder like the existing ones (with a <h2>Best for</h2> paragraph that
starts with Toddler / Preschool / Kindergarten / Grades), put the JPG preview in previews/singles/ and the PDF in
packs/singles/, then run this script. Optional extra tags go in EXTRA_TAGS below.
"""
import glob, html, json, os, re, subprocess
from datetime import date
from PIL import Image
from pypdf import PdfReader, PdfWriter, Transformation, PageObject

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
SITE = "https://superpackcenter.com"
esc = lambda s: html.escape(str(s), quote=True)

HUBS = {  # category folder -> (label, tags)
    "farm-animals": ("Farm Animals", ["farm", "animals"]),
    "cats": ("Cats", ["cats", "animals"]),
    "dinosaurs": ("Dinosaurs", ["dinosaurs", "animals"]),
    "flowers": ("Flowers & Nature", ["nature"]),
    "christmas": ("Christmas", ["christmas", "holidays"]),
    "thanksgiving": ("Thanksgiving", ["thanksgiving", "holidays"]),
    "valentines-day": ("Valentine's Day", ["valentines", "holidays"]),
    "easy": ("Easy pages", ["easy"]),
}
TAG_LABELS = [  # chip order in the library; a chip only shows when it has pages
    ("animals", "Animals"), ("farm", "Farm Animals"), ("dinosaurs", "Dinosaurs"), ("cats", "Cats"), ("nature", "Flowers & Nature"),
    ("easy", "Easy pages"), ("christmas", "Christmas"), ("winter", "Winter"), ("thanksgiving", "Thanksgiving"),
    ("valentines", "Valentine's Day"), ("holidays", "Holidays"),
]
EXTRA_TAGS = {
    "reindeer": ["animals", "winter"], "penguin": ["animals", "winter"], "polar-bear": ["animals", "winter"],
    "squirrel": ["animals", "nature"], "turkey": ["animals", "farm"], "fish": ["animals"], "butterfly": ["animals"],
    "snowman": ["winter"], "snowflake": ["winter", "nature"], "christmas-mittens": ["winter"], "snow-globe": ["winter"],
    "pumpkin": ["nature"], "apple": ["nature"],
}
FEATURED = ["santa-claus", "christmas-tree", "snowman", "gingerbread-man", "reindeer", "t-rex", "sitting-cat",
            "butterfly", "sunflower", "apple", "polar-bear", "triceratops"]
AGES = [("toddler", "Toddlers (2–3)", 2, 3), ("preschool", "Preschool (3–5)", 3, 5),
        ("kindergarten", "Kindergarten (5–6)", 5, 6), ("grades", "Grades 1–2 (6–8)", 6, 8)]
DIFF = {"easy": "Easy", "medium": "Medium", "detailed": "Detailed"}
HEART = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20.5s-7.5-4.6-9.3-9.2C1.5 8.2 3.4 4.5 7 4.5c2.1 0 3.6 1.2 5 3 1.4-1.8 2.9-3 5-3 3.6 0 5.5 3.7 4.3 6.8-1.8 4.6-9.3 9.2-9.3 9.2z"/></svg>'
NAV = [("/coloring-pages/", "Coloring pages"), ("/color-online/", "Color online"), ("/coloring-pages/christmas/", "Christmas"),
       ("/printables/", "Printables"), ("/articles/", "Articles"), ("/favorites/", "Favorites")]


def git_added(path):
    try:
        out = subprocess.run(["git", "log", "--diff-filter=A", "--format=%ad", "--date=short", "--", path],
                             capture_output=True, text=True, check=False).stdout.split()
        return out[-1] if out else date.today().isoformat()
    except Exception:
        return date.today().isoformat()


# ---------------------------------------------------------------- 1. catalog
def build_catalog():
    items = []
    for f in sorted(glob.glob("coloring-pages/*/*/index.html")):
        hub, slug = f.split("/")[1], f.split("/")[2]
        if hub not in HUBS:
            continue
        s = open(f, encoding="utf-8").read()
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
        name = re.sub(r"\s*Coloring Page.*$", "", html.unescape(re.sub("<[^>]+>", "", h1.group(1))).strip()) if h1 else slug.replace("-", " ").title()
        cover = re.search(r'<img class="pack-cover" src="([^"]+)"[^>]*alt="([^"]*)"', s)
        pdf = re.search(r'href="(/packs/singles/[^"]+\.pdf)"', s)
        if not cover or not pdf or not os.path.exists(cover.group(1).lstrip("/")) or not os.path.exists(pdf.group(1).lstrip("/")):
            print("skip (missing image or pdf):", f)
            continue
        best = re.search(r"<h2>Best for</h2>\s*<p>(.*?)</p>", s, re.S)
        best_txt = re.sub("<[^>]+>", "", best.group(1)) if best else "Toddler / Preschool"
        head = best_txt.split(".")[0].lower()
        ages = [k for k, kw in (("toddler", "toddler"), ("preschool", "preschool"), ("kindergarten", "kindergarten"), ("grades", "grade")) if kw in head] or ["preschool"]
        diff = "easy" if "toddler" in ages else ("detailed" if "grades" in ages else "medium")
        lo = min(a[2] for a in AGES if a[0] in ages); hi = max(a[3] for a in AGES if a[0] in ages)
        label, tags = HUBS[hub]
        tags = list(dict.fromkeys(tags + EXTRA_TAGS.get(slug, [])))
        alt = html.unescape(cover.group(2))
        img = cover.group(1)
        base = os.path.splitext(os.path.basename(img))[0]
        items.append({
            "slug": slug, "name": name, "category": hub, "categoryLabel": label, "tags": tags,
            "url": f"/coloring-pages/{hub}/{slug}/", "image": img,
            "thumb": f"/previews/thumbs/{base}.jpg", "webp": f"/previews/thumbs/{base}.webp", "alt": alt,
            "pdf": pdf.group(1), "pdfA4": "/packs/singles-a4/" + os.path.basename(pdf.group(1)).replace(".pdf", "-a4.pdf"),
            "ages": ages, "agesLabel": f"Ages {lo}–{hi}", "difficulty": diff, "difficultyLabel": DIFF[diff],
            "added": git_added(f), "featured": 1 if slug in FEATURED else 0,
            "keywords": " ".join(dict.fromkeys([name.lower(), slug.replace("-", " "), label.lower(), *[dict(TAG_LABELS).get(t, t).lower() for t in tags], alt.lower()])),
        })
    os.makedirs("data", exist_ok=True)
    cat = {"generated": date.today().isoformat(), "count": len(items), "items": items}
    json.dump(cat, open("data/catalog.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("catalog items:", len(items))
    return items


# ---------------------------------------------------------------- 2. thumbnails
def build_thumbs(items):
    os.makedirs("previews/thumbs", exist_ok=True)
    made = 0
    for it in items:
        src = it["image"].lstrip("/")
        for out, fmt in ((it["thumb"].lstrip("/"), "JPEG"), (it["webp"].lstrip("/"), "WEBP")):
            if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(src):
                continue
            im = Image.open(src).convert("RGB")
            im.thumbnail((480, 621), Image.LANCZOS)
            if fmt == "WEBP":
                im.save(out, fmt, quality=80, method=6)
            else:
                im.save(out, fmt, quality=82, optimize=True, progressive=True)
            made += 1
    print("thumbnails made:", made)


# ---------------------------------------------------------------- 3. A4 PDFs
A4 = (595.28, 841.89)
def to_a4(src, dst):
    if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
        return False
    w = PdfWriter()
    for page in PdfReader(src).pages:
        pw, ph = float(page.mediabox.width), float(page.mediabox.height)
        s = min(A4[0] / pw, A4[1] / ph)
        tx, ty = (A4[0] - pw * s) / 2, (A4[1] - ph * s) / 2
        blank = PageObject.create_blank_page(width=A4[0], height=A4[1])
        blank.merge_transformed_page(page, Transformation().scale(s, s).translate(tx, ty))
        w.add_page(blank)
    try:
        w.compress_identical_objects()
    except Exception:
        pass
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "wb") as fh:
        w.write(fh)
    return True


def build_a4(items):
    n = sum(to_a4(it["pdf"].lstrip("/"), it["pdfA4"].lstrip("/")) for it in items)
    for p in glob.glob("packs/*.pdf"):
        n += to_a4(p, "packs/a4/" + os.path.basename(p).replace(".pdf", "-a4.pdf"))
    print("A4 PDFs made:", n)


# ---------------------------------------------------------------- 4. generated pages
def head_block(title, desc, url, image, ld, robots=None):
    t, d = esc(title), esc(desc)
    out = (f'<title>{t}</title>\n<meta name="description" content="{d}">\n'
           + (f'<meta name="robots" content="{robots}">\n' if robots else "")
           + f'<link rel="canonical" href="{url}">\n<meta name="p:domain_verify" content="7004f5f27eb8e8c09218e06cd0d2bf47">\n'
           '<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n<link rel="icon" href="/favicon.ico" sizes="48x48">\n<link rel="apple-touch-icon" href="/apple-touch-icon.png">\n<meta name="theme-color" content="#FBF5EA">\n'
           '<meta property="og:type" content="website">\n<meta property="og:site_name" content="Super Pack Center">\n<meta property="og:locale" content="en_US">\n'
           f'<meta property="og:title" content="{t}">\n<meta property="og:description" content="{d}">\n<meta property="og:url" content="{url}">\n'
           f'<meta property="og:image" content="{SITE}{image}">\n<meta name="twitter:card" content="summary_large_image">\n'
           f'<meta name="twitter:title" content="{t}">\n<meta name="twitter:description" content="{d}">\n<meta name="twitter:image" content="{SITE}{image}">\n'
           + "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>\n' for x in ld))
    return out


def splice(tpl, head, main):
    a = tpl.index("<title>"); b = tpl.index('<link rel="preconnect"')
    tpl = tpl[:a] + head + tpl[b:]
    a = tpl.index('<main id="main">'); b = tpl.index("</main>") + len("</main>")
    return tpl[:a] + '<main id="main">\n' + main + "\n</main>" + tpl[b:]


def crumbs(*pairs):
    lis = "".join(f'<li><a href="{u}">{esc(n)}</a></li>' for u, n in pairs[:-1])
    return f'<nav class="crumbs" aria-label="Breadcrumb"><ol>{lis}<li><span aria-current="page">{esc(pairs[-1][1])}</span></li></ol></nav>'


def ld_crumbs(*pairs):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (u, n) in enumerate(pairs)]}


def card(it):
    tags = " ".join(it["tags"])
    return (f'<li class="lib-card" data-name="{esc(it["name"].lower())}" data-cats="{esc(tags)}" data-ages="{esc(" ".join(it["ages"]))}" '
            f'data-diff="{it["difficulty"]}" data-date="{it["added"]}" data-feat="{it["featured"]}" data-kw="{esc(it["keywords"])}">'
            f'<a class="lib-thumb" href="{it["url"]}"><picture><source srcset="{it["webp"]}" type="image/webp">'
            f'<img src="{it["thumb"]}" width="480" height="621" alt="{esc(it["alt"])}" loading="lazy" decoding="async"></picture></a>'
            f'<div class="lib-body"><h3 class="lib-title"><a href="{it["url"]}">{esc(it["name"])} coloring page</a></h3>'
            f'<p class="lib-meta"><span class="badge badge-{it["difficulty"]}">{it["difficultyLabel"]}</span><span class="badge">{it["agesLabel"]}</span></p>'
            f'<div class="lib-actions"><a class="btn btn-small" href="/color-online/?page={it["slug"]}">Color online</a>'
            f'<a class="btn btn-small btn-secondary" href="{it["pdf"]}" download>PDF</a>'
            f'<button class="fav-btn fav-compact" type="button" data-fav="{it["slug"]}" data-name="{esc(it["name"])}" aria-pressed="false" aria-label="Save to favorites: {esc(it["name"])}">{HEART}</button></div></div></li>')


def build_library(items, tpl):
    n = len(items)
    used = {t for it in items for t in it["tags"]}
    chips = '<li><button class="chip" type="button" data-cat="all" aria-pressed="true">All <span class="chip-n">' + str(n) + "</span></button></li>" + "".join(
        f'<li><button class="chip" type="button" data-cat="{k}" aria-pressed="false">{esc(lbl)} <span class="chip-n">{sum(k in it["tags"] for it in items)}</span></button></li>'
        for k, lbl in TAG_LABELS if k in used)
    age_opts = "".join(f'<option value="{k}">{esc(l)}</option>' for k, l, _, _ in AGES)
    newest = sorted(items, key=lambda i: (i["added"], i["name"]), reverse=True)
    cards = "".join(card(it) for it in newest)
    url = SITE + "/coloring-pages/"
    ld = [ld_crumbs(("/", "Home"), ("/coloring-pages/", "Coloring pages")),
          {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{n} Free Printable Coloring Pages for Kids", "url": url,
           "mainEntity": {"@type": "ItemList", "numberOfItems": n, "itemListElement": [
               {"@type": "ListItem", "position": i + 1, "url": SITE + it["url"], "name": f'{it["name"]} coloring page', "image": SITE + it["image"]} for i, it in enumerate(newest)]}}]
    head = head_block(f"{n} Free Printable Coloring Pages for Kids (PDF)",
                      f"Search {n} free printable coloring pages for kids: animals, dinosaurs, cats, flowers, Christmas and easy pages for toddlers. Filter by age and difficulty, print the PDF or color online.",
                      url, "/og/default.png", ld)
    hubs = "".join(f'<li><a href="/coloring-pages/{k}/">{esc(v[0])} coloring pages</a></li>' for k, v in HUBS.items())
    main = f'''<div class="wrap page-head">
{crumbs(("/", "Home"), ("/coloring-pages/", "Coloring pages"))}
  <h1>Free Printable Coloring Pages for Kids</h1>
  <p class="lead">Search all {n} free coloring pages, filter by topic, age and difficulty, then print the PDF or color the picture right here on screen.</p>
</div>
<div class="wrap section-sm" id="library">
  <div class="lib-tools">
    <form class="pf-search" role="search" action="/coloring-pages/" method="get">
      <label class="pf-sr" for="lib-q">Search coloring pages</label>
      <input id="lib-q" name="q" type="search" placeholder="Search: cat, Santa, dinosaur, flower…" autocomplete="off" enterkeyhint="search">
      <button class="btn" type="submit">Search</button>
    </form>
    <ul class="lib-chips" aria-label="Topics">{chips}</ul>
    <div class="lib-filters">
      <label>Age<select id="lib-age"><option value="">All ages</option>{age_opts}</select></label>
      <label>Difficulty<select id="lib-diff"><option value="">Any difficulty</option><option value="easy">Easy</option><option value="medium">Medium</option><option value="detailed">Detailed</option></select></label>
      <label>Sort by<select id="lib-sort"><option value="new">Newest first</option><option value="featured">Featured</option><option value="az">A to Z</option></select></label>
      <button class="lib-reset" type="button" id="lib-reset">Clear filters</button>
    </div>
  </div>
  <p class="lib-count" id="lib-count" aria-live="polite">{n} coloring pages</p>
  <h2 class="pf-sr">All coloring pages</h2>
  <ul class="lib-grid" id="lib-grid">{cards}</ul>
  <div class="lib-empty" id="lib-empty" hidden><p><strong>No pages match these filters yet.</strong></p><p>Try another word or <button class="lib-reset" type="button" onclick="document.getElementById('lib-reset').click()">clear the filters</button>.</p></div>
  <div class="lib-more"><button class="btn btn-secondary" type="button" id="lib-more" hidden>Show more coloring pages</button></div>
  <div class="ad-slot" data-ad="library"></div>
</div>
<div class="wrap section-sm prose">
  <h2>Free coloring pages, ready to print</h2>
  <p>Every picture in this library is an original black-and-white drawing made for kids, with bold outlines and big spaces to color. Each page has its own free PDF on US Letter paper, an A4 version for printers outside the US, and a button to color it online on a computer, tablet or phone. No sign-up is needed.</p>
  <h2>Find the right page</h2>
  <p>Use the topics to browse animal coloring pages, dinosaur coloring pages, cats, flowers and holiday pages, or choose an age to see pages that fit toddlers, preschoolers, kindergarten and early elementary kids. <strong>Easy</strong> pages have extra-thick lines and large shapes; <strong>medium</strong> pages add a few small details; <strong>detailed</strong> pages have more small spaces for steady hands. Our guide on <a href="/articles/how-to-choose-coloring-pages-by-age/">choosing coloring pages by age</a> explains more.</p>
  <h2>Collections</h2>
  <ul>{hubs}<li><a href="/packs/christmas-coloring-pages-24.pdf" download>All 24 Christmas coloring pages in one PDF</a></li><li><a href="/printables/">Free printable packs</a></li></ul>
  <h2>Printing tips</h2>
  <p>Print at 100% scale on plain paper. Choose the A4 PDF if your printer uses A4 paper, or select <em>Fit to page</em>. More help: <a href="/articles/how-to-print-coloring-pages-at-home/">how to print coloring pages at home</a>.</p>
</div>'''
    os.makedirs("coloring-pages", exist_ok=True)
    open("coloring-pages/index.html", "w", encoding="utf-8").write(splice(tpl, head, main))


PALETTE = ["#F0523F", "#FF8A3D", "#FFC83D", "#FFE96B", "#7DBE4E", "#2E9C8F", "#2B66E8", "#7EC8F2", "#7C4DCC", "#E86AB2",
           "#F7B8C8", "#8B5A2B", "#D9A066", "#F5D7B5", "#1F1A33", "#6E6E6E", "#BDBDBD", "#FFFFFF",
           "#B3261E", "#0E6B3B", "#16367A", "#FFD7A8", "#C9F0B0", "#4FC3F7"]
IC = {
    "fill": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="m4 12 7-7 8 8-7 7z"/><path d="M11 5 8 2"/><path d="M20 15c0 1.7-1 3-2 3s-2-1.3-2-3 2-4 2-4 2 2.3 2 4z" fill="currentColor"/></svg>',
    "brush": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M19 3 9 13"/><path d="M8 14c-2 0-3 1.5-3 3 0 1-1 2-2 2 1 1 3 2 5 2 2.5 0 4-1.8 4-4 0-1.6-1.3-3-4-3z"/></svg>',
    "eraser": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="m3 15 9-9 7 7-7 7H7z"/><path d="M9 20h12"/></svg>',
    "hand": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M8 13V5a1.5 1.5 0 0 1 3 0v6M11 10V4a1.5 1.5 0 0 1 3 0v6M14 10V5.5a1.5 1.5 0 0 1 3 0V14c0 4-2.5 7-6.5 7S5 18 4 15l-1-3a1.5 1.5 0 0 1 2.7-1.2L8 13"/></svg>',
}


def build_color_page(items, tpl):
    url = SITE + "/color-online/"
    ld = [ld_crumbs(("/", "Home"), ("/color-online/", "Color online")),
          {"@context": "https://schema.org", "@type": "WebApplication", "name": "Super Pack Center online coloring", "url": url,
           "applicationCategory": "EducationalApplication", "operatingSystem": "Any (web browser)", "isAccessibleForFree": True,
           "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}}]
    head = head_block("Color Online: Free Coloring Pages to Color on Screen",
                      f"Color {len(items)} free coloring pages online with a paint bucket, brush and eraser. Works on computers, tablets and phones. Save your picture as a PNG or print it.",
                      url, "/og/default.png", ld)
    sw = "".join(f'<button class="ct-swatch" type="button" data-color="{c}" style="background:{c}" aria-label="Color {c}" aria-pressed="false"></button>' for c in PALETTE)
    order = sorted(items, key=lambda i: (i["category"], i["name"]))
    picks = "".join(f'<li><a class="ct-pick" data-slug="{it["slug"]}" href="/color-online/?page={it["slug"]}"><picture><source srcset="{it["webp"]}" type="image/webp"><img src="{it["thumb"]}" width="480" height="621" alt="{esc(it["alt"])}" loading="lazy" decoding="async"></picture>{esc(it["name"])}</a></li>' for it in order)
    tool = lambda key, label, short: f'<button class="ct-btn" type="button" data-tool="{key}" aria-pressed="false" title="{label} ({short})">{IC[key]}<span>{label}</span></button>'
    main = f'''<div class="wrap page-head">
{crumbs(("/", "Home"), ("/color-online/", "Color online"))}
  <h1>Color Online</h1>
  <p class="lead">Pick a picture and color it right here: tap a space to fill it, or paint with the brush. Save your picture or print it when you are done.</p>
</div>
<div class="wrap">
  <noscript><p class="notice">The online coloring tool needs JavaScript. You can still <a href="/coloring-pages/">download and print any page as a PDF</a>.</p></noscript>
  <section class="ct" id="ct" aria-labelledby="ct-title" hidden>
    <div class="ct-panel" aria-label="Coloring tools">
      <div class="ct-group"><h2>Tools</h2><div class="ct-tools">{tool("fill", "Fill", "F")}{tool("brush", "Brush", "B")}{tool("eraser", "Eraser", "E")}{tool("hand", "Move", "H")}</div></div>
      <div class="ct-group ct-group-palette"><h2>Colors</h2><div class="ct-palette">{sw}</div>
        <label class="ct-custom"><span class="ct-current" id="ct-current" aria-hidden="true"></span><input type="color" id="ct-color" value="#F0523F" aria-label="Choose any color"> Any color</label></div>
      <div class="ct-group"><h2>Brush size</h2><label class="ct-size"><input type="range" id="ct-size" min="4" max="80" value="18" aria-label="Brush size"><span id="ct-size-val">18</span></label></div>
      <p class="ct-hint">Tip: the outlines are protected, so colors never cover the black lines.</p>
    </div>
    <div class="ct-stage-wrap">
      <h2 class="pf-sr" id="ct-title">Coloring</h2>
      <div class="ct-bar">
        <button class="ct-btn" type="button" id="ct-undo" title="Undo (Ctrl+Z)" disabled><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/></svg><span>Undo</span></button>
        <button class="ct-btn" type="button" id="ct-redo" title="Redo (Ctrl+Y)" disabled><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="m15 14 5-5-5-5"/><path d="M20 9H9a5 5 0 0 0 0 10h3"/></svg><span>Redo</span></button>
        <button class="ct-btn" type="button" id="ct-clear" title="Clear all colors"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/></svg><span>Clear</span></button>
        <button class="ct-btn" type="button" id="ct-zoom-out" title="Zoom out (-)" aria-label="Zoom out"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M8 11h6M20 20l-4-4"/></svg></button>
        <span class="ct-zoom-label" id="ct-zoom-label" aria-live="polite">100%</span>
        <button class="ct-btn" type="button" id="ct-zoom-in" title="Zoom in (+)" aria-label="Zoom in"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M8 11h6M11 8v6M20 20l-4-4"/></svg></button>
        <button class="ct-btn" type="button" id="ct-zoom-reset" title="Fit to screen"><span>Fit</span></button>
        <span class="ct-spacer"></span>
        <button class="ct-btn" type="button" id="ct-full" title="Full screen"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg><span>Full screen</span></button>
        <button class="ct-btn" type="button" id="ct-print" title="Print my picture"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"><path d="M7 9V3h10v6M7 17H4v-7h16v7h-3M7 14h10v7H7z"/></svg><span>Print</span></button>
        <button class="ct-btn ct-save" type="button" id="ct-save" title="Save as PNG"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 3v12M7 10l5 5 5-5M5 21h14"/></svg><span>Save PNG</span></button>
      </div>
      <div class="ct-viewport" id="ct-viewport">
        <div class="ct-canvas-box" id="ct-box" style="width:552px;height:715px">
          <canvas id="ct-color-canvas" aria-hidden="true"></canvas>
          <canvas id="ct-line-canvas" class="ct-top" role="img" aria-label="Coloring area. Tap or click to color."></canvas>
          <div class="ct-loading" id="ct-loading">Loading the picture…</div>
        </div>
      </div>
      <p class="ct-hint"><button class="lib-reset" type="button" id="ct-change">Choose another picture</button> · <a id="ct-page-link" href="/coloring-pages/">About this page</a> · <a id="ct-pdf-link" href="/coloring-pages/" download>Download the PDF instead</a></p>
    </div>
  </section>
  <section class="ct-picker" id="ct-picker" aria-labelledby="picker-title">
    <h2 id="picker-title">Choose a picture to color</h2>
    <ul class="lib-grid">{picks}</ul>
  </section>
</div>
<div class="wrap section-sm prose">
  <h2>How to color online</h2>
  <ol>
    <li><strong>Pick a picture</strong> from the list. It opens in the coloring area.</li>
    <li><strong>Choose a color</strong> from the palette, or pick any color with the color picker.</li>
    <li><strong>Fill</strong> colors a whole space and stops at the black lines. <strong>Brush</strong> paints freely, and <strong>Eraser</strong> brings back the white paper.</li>
    <li>Use <strong>Undo</strong> and <strong>Redo</strong> to fix mistakes, zoom in for small spaces, and <strong>Move</strong> to slide around a zoomed picture.</li>
    <li>When you finish, <strong>Save PNG</strong> keeps a copy of your picture, and <strong>Print</strong> sends it to your printer.</li>
  </ol>
  <h2>Safe for kids</h2>
  <p>The coloring tool runs entirely in your browser. Pictures are not uploaded anywhere, there is nothing to sign up for, and we never ask children for personal information.</p>
  <p>Prefer paper? Every picture is also a free <a href="/coloring-pages/">printable PDF</a>.</p>
</div>
<script src="/assets/color.js?v=1" defer></script>'''
    os.makedirs("color-online", exist_ok=True)
    open("color-online/index.html", "w", encoding="utf-8").write(splice(tpl, head, main))


def build_favorites(tpl):
    head = head_block("My Favorite Coloring Pages", "The coloring pages you saved on this device. Favorites stay in your browser and are never sent to us.",
                      SITE + "/favorites/", "/og/default.png", [ld_crumbs(("/", "Home"), ("/favorites/", "Favorites"))], robots="noindex, follow")
    main = f'''<div class="wrap page-head">
{crumbs(("/", "Home"), ("/favorites/", "Favorites"))}
  <h1>My Favorite Coloring Pages</h1>
  <p class="lead">Tap the heart on any coloring page to save it here. Your favorites stay on this device and browser only.</p>
</div>
<div class="wrap section-sm">
  <p class="lib-count" id="fav-count" aria-live="polite"></p>
  <ul class="lib-grid" id="fav-list"></ul>
  <div class="lib-empty" id="fav-empty"><p><strong>No favorites yet.</strong></p><p>Browse the <a href="/coloring-pages/">coloring page library</a> and tap the heart to save the pages you like.</p></div>
  <div class="recent-wrap" id="recent-wrap" hidden><h2>Recently viewed</h2><ul class="lib-grid" id="recent-list" data-max="8"></ul></div>
</div>'''
    os.makedirs("favorites", exist_ok=True)
    open("favorites/index.html", "w", encoding="utf-8").write(splice(tpl, head, main))


# ---------------------------------------------------------------- 5. site-wide updates
NAV_RE = re.compile(r'<ul class="nav-list">.*?</ul>', re.S)

def nav_html(path):
    cur = "/" + path.replace("index.html", "") if path != "index.html" else "/"
    lis = []
    for u, label in NAV:
        if u == "/coloring-pages/":
            active = cur.startswith(u) and not cur.startswith("/coloring-pages/christmas/")
        else:
            active = cur.startswith(u)
        extra = '<span class="nav-fav-count" hidden>0</span>' if u == "/favorites/" else ""
        cur_attr = ' aria-current="page"' if active else ""
        lis.append(f'<li><a href="{u}"{cur_attr}>{label}{extra}</a></li>')
    return '<ul class="nav-list">\n        ' + "\n        ".join(lis) + "\n      </ul>"


def replace_block(s, name, content, anchor_before=None, anchor_after=None):
    """Insert or refresh <!-- spc:name --> ... <!-- /spc:name --> blocks."""
    block = f"<!-- spc:{name} -->{content}<!-- /spc:{name} -->"
    m = re.search(rf"<!-- spc:{name} -->.*?<!-- /spc:{name} -->", s, re.S)
    if m:
        return s[:m.start()] + block + s[m.end():]
    if anchor_before and anchor_before in s:
        k = s.index(anchor_before); return s[:k] + block + "\n" + s[k:]
    if anchor_after and anchor_after in s:
        k = s.index(anchor_after) + len(anchor_after); return s[:k] + "\n" + block + s[k:]
    print("  anchor not found for", name)
    return s


def single_extras(s, it):
    pin = re.search(r'<p class="save-row"><a class="btn btn-pin" href="([^"]+)"[^>]*>.*?</a></p>\n?', s, re.S)
    pin_href = html.unescape(pin.group(1)) if pin else ""
    if pin:
        s = s.replace(pin.group(0), "")
    if not pin_href:
        old = re.search(r'<!-- spc:actions -->.*?class="share-btn share-pin" href="([^"]+)"', s, re.S)
        pin_href = html.unescape(old.group(1)) if old else ""
    badges = (f'<p class="page-badges"><span class="badge badge-{it["difficulty"]}">{it["difficultyLabel"]}</span>'
              f'<span class="badge">{it["agesLabel"]}</span><span class="badge">US Letter + A4 PDF</span></p>')
    lead = re.search(r'<p class="lead">.*?</p>', s, re.S)
    s = replace_block(s, "badges", badges, anchor_after=lead.group(0) if lead else None)
    pin_btn = f'<a class="share-btn share-pin" href="{esc(pin_href)}" target="_blank" rel="noopener noreferrer" data-share="pinterest">Pinterest</a>' if pin_href else ""
    actions = f'''
    <div class="page-actions">
      <a class="btn btn-icon" href="/color-online/?page={it["slug"]}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M19 3 9 13"/><path d="M8 14c-2 0-3 1.5-3 3 0 1-1 2-2 2 1 1 3 2 5 2 2.5 0 4-1.8 4-4 0-1.6-1.3-3-4-3z"/></svg>Color online</a>
      <button class="btn btn-secondary btn-icon" type="button" data-print-img="{it["image"]}" data-print-title="{esc(it["name"])} coloring page"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round" aria-hidden="true"><path d="M7 9V3h10v6M7 17H4v-7h16v7h-3M7 14h10v7H7z"/></svg>Print</button>
      <a class="btn btn-secondary" href="{it["pdfA4"]}" download type="application/pdf">A4 PDF</a>
      <button class="fav-btn" type="button" data-fav="{it["slug"]}" data-name="{esc(it["name"])}" aria-pressed="false">{HEART}<span class="fav-label">Save</span></button>
    </div>
    <div class="share-row" data-share-root data-url="{SITE}{it["url"]}" data-title="{esc(it["name"])} coloring page (free printable)">
      <span class="share-label">Share:</span>
      {pin_btn}
      <a class="share-btn" href="https://www.facebook.com/sharer/sharer.php?u={esc(SITE + it["url"])}" target="_blank" rel="noopener noreferrer" data-share="facebook">Facebook</a>
      <a class="share-btn" href="https://api.whatsapp.com/send?text={esc(it["name"] + " coloring page: " + SITE + it["url"])}" target="_blank" rel="noopener noreferrer" data-share="whatsapp">WhatsApp</a>
      <a class="share-btn" href="mailto:?subject={esc(it["name"] + " coloring page")}&amp;body={esc(SITE + it["url"])}" data-share="email">Email</a>
      <button class="share-btn" type="button" data-share="copy">Copy link</button>
      <button class="share-btn" type="button" data-share="native" hidden>More…</button>
    </div>
    '''
    dl = re.search(r'<a class="btn" href="' + re.escape(it["pdf"]) + r'"[^>]*>[^<]*</a>\s*</div>', s)
    s = replace_block(s, "actions", actions, anchor_after=dl.group(0) if dl else None)
    s = replace_block(s, "ad-single", '<div class="ad-slot" data-ad="single"></div>', anchor_before="<h2>Best for</h2>")
    s = replace_block(s, "recent", '<div class="recent-wrap" id="recent-wrap" hidden><h2>Recently viewed</h2><ul class="mini-grid" id="recent-list" data-max="6"></ul></div>',
                      anchor_before=(re.findall(r'<p class="fine">(?!<em>)[^<]{0,60}', s) or [None])[-1])
    return s


def home_find(items):
    newest = sorted(items, key=lambda i: (i["added"], i["name"]), reverse=True)[:6]
    used = {t for it in items for t in it["tags"]}
    chips = "".join(f'<li><a class="chip" href="/coloring-pages/?cat={k}">{esc(l)}</a></li>' for k, l in TAG_LABELS if k in used)
    minis = "".join(f'<li><a href="{it["url"]}"><picture><source srcset="{it["webp"]}" type="image/webp"><img src="{it["thumb"]}" width="480" height="621" alt="{esc(it["alt"])}" loading="lazy" decoding="async"></picture>{esc(it["name"])}</a></li>' for it in newest)
    return f'''
<section class="find" aria-labelledby="find-title">
  <div class="wrap">
    <h2 id="find-title">Find a coloring page</h2>
    <p class="find-sub">Search {len(items)} free printable coloring pages, or jump straight to a topic.</p>
    <form class="pf-search" role="search" action="/coloring-pages/" method="get" data-search-redirect>
      <label class="pf-sr" for="home-q">Search coloring pages</label>
      <input id="home-q" name="q" type="search" placeholder="Try: cat, Santa, dinosaur, flower…" autocomplete="off" enterkeyhint="search">
      <button class="btn" type="submit">Search</button>
    </form>
    <ul class="lib-chips" aria-label="Topics">{chips}<li><a class="chip" href="/coloring-pages/">All pages</a></li></ul>
    <div class="find-row">
      <div><h3>New coloring pages</h3><ul class="mini-grid">{minis}</ul><p class="more"><a href="/coloring-pages/">See all {len(items)} coloring pages</a></p></div>
      <div class="color-cta"><span class="swatches" aria-hidden="true"><span style="background:#F0523F"></span><span style="background:#FFC83D"></span><span style="background:#2B66E8"></span><span style="background:#7DBE4E"></span></span>
        <h3>Color online, no printer needed</h3><p>Tap to fill, paint with a brush, zoom in for the small spaces, then save or print your picture. Works on tablets and phones.</p>
        <a class="btn" href="/color-online/">Start coloring online</a></div>
    </div>
    <div class="recent-wrap" id="recent-wrap" hidden><h3>Recently viewed</h3><ul class="mini-grid" id="recent-list" data-max="6"></ul></div>
    <div class="ad-slot" data-ad="home"></div>
  </div>
</section>
'''


def sitewide(items):
    by_slug = {it["slug"]: it for it in items}
    changed = 0
    for f in sorted(glob.glob("**/*.html", recursive=True)):
        if f.startswith(("tools/", ".git/", "node_modules/")):
            continue
        s = open(f, encoding="utf-8").read(); o = s
        if '<ul class="nav-list">' in s:
            s = NAV_RE.sub(lambda m: nav_html(f), s, count=1)
        if "/assets/platform.css" not in s:
            s = re.sub(r'(<link rel="stylesheet" href="/assets/(?:style|home)\.css[^"]*">)', r'\1\n<link rel="stylesheet" href="/assets/platform.css?v=1">', s, count=1)
        if "/assets/platform.js" not in s and "</body>" in s:
            s = s.replace("</body>", '<script src="/assets/ads-config.js?v=1" defer></script>\n<script src="/assets/platform.js?v=1" defer></script>\n</body>', 1)
        parts = f.split("/")
        if len(parts) == 4 and parts[0] == "coloring-pages" and parts[2] in by_slug:
            s = single_extras(s, by_slug[parts[2]])
        elif len(parts) == 3 and parts[0] == "coloring-pages" and parts[1] in HUBS:
            s = replace_block(s, "ad-category", '<div class="ad-slot" data-ad="category"></div>', anchor_before='<div class="wrap section-sm prose">')
        if f == "index.html":
            if "<!-- spc:find -->" in s:
                s = replace_block(s, "find", home_find(items))
            else:
                k = s.index("</section>", s.index('<section class="hero')) + len("</section>")
                s = s[:k] + "\n<!-- spc:find -->" + home_find(items) + "<!-- /spc:find -->" + s[k:]
            if '"SearchAction"' not in s:
                ws = {"@context": "https://schema.org", "@type": "WebSite", "name": "Super Pack Center", "url": SITE + "/",
                      "potentialAction": {"@type": "SearchAction", "target": {"@type": "EntryPoint", "urlTemplate": SITE + "/coloring-pages/?q={search_term_string}"}, "query-input": "required name=search_term_string"}}
                s = s.replace("</head>", f'<script type="application/ld+json">{json.dumps(ws)}</script>\n</head>', 1)
        if s != o:
            open(f, "w", encoding="utf-8").write(s); changed += 1
    print("pages updated:", changed)


def update_sitemap():
    p = "sitemap.xml"; s = open(p, encoding="utf-8").read()
    today = date.today().isoformat()
    for u in ("/coloring-pages/", "/color-online/"):
        loc = f"<loc>{SITE}{u}</loc>"
        if loc in s:
            s = re.sub(rf"(<url><loc>{re.escape(SITE + u)}</loc><lastmod>)[^<]*", rf"\g<1>{today}", s)
        else:
            s = s.replace("</urlset>", f"<url>{loc}<lastmod>{today}</lastmod></url>\n</urlset>")
    open(p, "w", encoding="utf-8").write(s)


def ensure_ads_config():
    p = "assets/ads-config.js"
    if os.path.exists(p):
        return
    open(p, "w", encoding="utf-8").write('''/* Google AdSense settings for Super Pack Center.
   Ads stay OFF until you fill in a real publisher ID and slot IDs from your AdSense account and set enabled: true.
   - client: your publisher ID, looks like "ca-pub-" followed by 16 digits (AdSense > Account > Account information).
   - slots: ad unit IDs (AdSense > Ads > By ad unit > Display ads). Leave a slot empty to keep that position off.
   - requireConsent: ads load only after the visitor accepts cookies in the site banner.
   - nonPersonalized: requests non-personalized ads (recommended because the audience includes children).
   Ads are never placed inside the coloring tool. Positions used: home, library, category, single. */
window.SPC_ADS = {
  enabled: false,
  client: "",
  requireConsent: true,
  nonPersonalized: true,
  slots: { home: "", library: "", category: "", single: "" }
};
''')


if __name__ == "__main__":
    ensure_ads_config()
    items = build_catalog()
    build_thumbs(items)
    build_a4(items)
    sitewide(items)  # first, so the template already has the new menu and assets
    tpl = open("coloring-pages/cats/index.html", encoding="utf-8").read()
    tpl = tpl.replace('<!-- spc:ad-category --><div class="ad-slot" data-ad="category"></div><!-- /spc:ad-category -->\n', "")
    build_library(items, tpl)
    build_color_page(items, tpl)
    build_favorites(tpl)
    sitewide(items)  # once more so the generated pages get the menu state right
    update_sitemap()
    print("done")
