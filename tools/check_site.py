#!/usr/bin/env python3
"""Check the built site before it is deployed. Run after tools/build_site.py.

Fails (exit 1) on:
- a page whose JSON-LD does not parse, or that holds a Product or a subtype of it (schema.org's
  Drug is one): nothing here is for sale, and Google reports each as an invalid product
- a companion page whose sidebar does not link every module of its companion in the HTML itself
- a placeholder left in a page (%SITE%, %t:key%, %CITED:slug%, [[Key]] citation markers)
- a sitemap URL with no built page, listed twice, marked noindex, or whose canonical is another URL
- an indexable page (no noindex, canonical to itself) missing from the sitemap
- an internal link or asset that points at nothing, or a link to #id that the target page lacks
- a page without the shared icons and manifest (/favicon.ico, an icon, apple-touch-icon,
  site.webmanifest), or a missing /.well-known/security.txt
- a font family in fonts/ without its licence file and its row in fonts/LICENSES.md
  (tools/font_licenses.py)
- a robots.txt that does not say what tools/robots.py says (blocked crawlers kept out of
  everything, answer engines and search engines let in), or that blocks a sitemap URL,
  share-card.png, app.js or a font for an agent that should index or preview the page
- ads (tools/ads.py): a page without the AdSense verification tag, an ads.txt that is not
  Google's line for the publisher id, any ad markup while NEXT_PUBLIC_ADSENSE_SLOT is unset,
  and, while it is set, a page whose slot count is not exactly one on an indexable module
  page (zero on the quiz, flashcards, glossary, sources, noindex and site pages: hub,
  About, Privacy, Most read, 404), a slot inside a section or outside its place before
  the footer, or a slot without its loader

Usage: check_site.py [-v]
"""
import html.parser, json, pathlib, re, sys, urllib.parse, xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ads, font_licenses, i18n, robots

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))["site"].rstrip("/")
VERBOSE = "-v" in sys.argv[1:]
LANG_DIRS = {i18n.lang_dir(l) for l in i18n.LANGS if l != i18n.SOURCE}
SKIP_DIRS = {".git", ".github", "tools", "redirects", "fonts", "node_modules"}
PLACEHOLDER = re.compile(r"%SITE%|%t:[a-z0-9_.-]+%|%CITED:[a-z0-9-]+%|\[\[[A-Za-z0-9_.:-]+\]\]")

errors = []
def err(msg): errors.append(msg)


def built_pages():
    """Every built HTML page: index.html files and 404.html outside source folders."""
    for p in sorted(ROOT.rglob("*.html")):
        rel = p.relative_to(ROOT)
        if rel.parts[0] in SKIP_DIRS or rel.parts[0].startswith(".") or "src" in rel.parts or rel.parts[0] == "hub": continue
        if p.name in ("index.html", "404.html"): yield p


class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids, self.links, self.ld, self.canonical, self.noindex = set(), [], [], None, False
        self.icons = set()  # (rel, href) of the page's icon and manifest links
        self._ld = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a: self.ids.add(a["id"])
        if tag == "a" and a.get("name"): self.ids.add(a["name"])
        if tag == "link" and a.get("rel") == "canonical": self.canonical = a.get("href")
        if tag == "link" and a.get("rel") in ("icon", "apple-touch-icon", "manifest"): self.icons.add((a["rel"], a.get("href", "")))
        if tag == "meta" and a.get("name") == "robots" and "noindex" in (a.get("content") or ""): self.noindex = True
        if tag == "script" and a.get("type") == "application/ld+json": self._ld = []
        for k in ("href", "src"):
            v = a.get(k)
            # skip alternates/hreflang (other origins are fine) and preconnects
            if v and not (tag == "link" and a.get("rel") in ("preconnect", "dns-prefetch")):
                self.links.append(v)
    def handle_data(self, data):
        if self._ld is not None: self._ld.append(data)
    def handle_endtag(self, tag):
        if tag == "script" and self._ld is not None:
            self.ld.append("".join(self._ld)); self._ld = None


def url_to_file(path):
    """Site path (/fmf/what/) -> built file, as Vercel serves it (trailingSlash, cleanUrls)."""
    p = ROOT / urllib.parse.unquote(path).lstrip("/")
    if path.endswith("/") or p.is_dir(): p = p / "index.html"
    if not p.exists() and p.suffix == "": p = p.with_suffix(".html")
    return p


parsed = {}
def parse(f):
    if f not in parsed:
        pg = Page(); pg.feed(f.read_text(encoding="utf-8")); parsed[f] = pg
    return parsed[f]


pages = list(built_pages())
if not pages: sys.exit("check_site: no built pages; run tools/build_site.py first")

# 1. per page: JSON-LD, placeholders, links
missing_ids = {}
for f in pages:
    rel = f.relative_to(ROOT)
    text = f.read_text(encoding="utf-8")
    pg = parse(f)
    # three GBS lessons once went live, and into the sitemap, with only the builder's stub in them
    if '<p class="lede">Being written.</p>' in text and not pg.noindex: errors.append(f"{rel}: still the placeholder of an unwritten lesson")
    for i, block in enumerate(pg.ld):
        try:
            shop = sorted(set(re.findall(r'"@type":\s*"(Product|Drug|DietarySupplement|Offer|AggregateRating)"', json.dumps(json.loads(block)))))
            if shop: err(f"{rel}: JSON-LD block {i + 1} has product types: {', '.join(shop)}")
        except json.JSONDecodeError as e: err(f"{rel}: JSON-LD block {i + 1} does not parse: {e}")
    # placeholders, ignoring the page's own scripts (they hold no build placeholders, but may hold [[...]] in code)
    visible = re.sub(r"<script\b(?![^>]*ld\+json)[^>]*>.*?</script>", "", text, flags=re.S)
    for m in sorted(set(PLACEHOLDER.findall(visible)))[:5]: err(f"{rel}: unfilled placeholder {m}")
    if '<body data-page="' in text:
        nav = re.search(r'<div id="navgroups"[^>]*>(.*?)</nav>', text, re.S)
        n = len(re.findall(r'<a class="navbtn" href=', nav.group(1) if nav else ""))
        root = f.parent if '<body data-page="home"' in text else f.parent.parent
        want = sum(d.parent.name not in LANG_DIRS for d in root.glob("*/index.html"))  # every module but the first page
        if n != want: err(f"{rel}: the sidebar links {n} modules, expected {want}")
    rels = {r for r, _ in pg.icons}
    if ("icon", "/favicon.ico") not in pg.icons: err(f"{rel}: no /favicon.ico icon link")
    for r in ("apple-touch-icon", "manifest"):
        if r not in rels: err(f"{rel}: no {r} link")
    base = SITE + "/" + ("" if str(rel.parent) == "." else rel.parent.as_posix() + "/")
    for href in pg.links:
        if href.startswith(("mailto:", "tel:", "data:", "javascript:", "#")) and not href.startswith("#"): continue
        absu = urllib.parse.urljoin(base, href)
        u = urllib.parse.urlsplit(absu)
        if u.scheme not in ("http", "https") or f"{u.scheme}://{u.netloc}" != SITE: continue
        if u.path.startswith("/_vercel/"): continue
        target = url_to_file(u.path or "/")
        if not target.exists():
            err(f"{rel}: link to {href} -> {target.relative_to(ROOT)} does not exist"); continue
        if u.fragment and target.suffix == ".html" and target.name in ("index.html", "404.html"):
            # #module links on a companion page are sent to that module's page by the router
            routed = (target.parent / u.fragment / "index.html").exists() or (target.parent.parent / u.fragment / "index.html").exists()
            if u.fragment not in parse(target).ids and not routed:
                missing_ids.setdefault((target.relative_to(ROOT), u.fragment), []).append(str(rel))
for (target, frag), srcs in sorted(missing_ids.items()):
    err(f"{srcs[0]}{' and %d more' % (len(srcs) - 1) if len(srcs) > 1 else ''}: link to #{frag} but {target} has no such id")

for f in ("site.webmanifest", ".well-known/security.txt", "favicon.ico", "icon.svg", "apple-touch-icon.png",
          "icon-192.png", "icon-512.png", "icon-maskable-512.png"):
    if not (ROOT / f).exists(): err(f"{f} is missing")
man = json.loads((ROOT / "site.webmanifest").read_text(encoding="utf-8")) if (ROOT / "site.webmanifest").exists() else {}
for i in man.get("icons", []):
    if not url_to_file(i["src"]).exists(): err(f"site.webmanifest: icon {i['src']} does not exist")

# 2. sitemap
sm = ROOT / "sitemap.xml"
ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
locs = [e.text.strip() for e in ET.parse(sm).getroot().findall("s:url/s:loc", ns)]
seen = set()
for loc in locs:
    if loc in seen: err(f"sitemap: {loc} listed twice")
    seen.add(loc)
    if not loc.startswith(SITE + "/"): err(f"sitemap: {loc} is not on {SITE}"); continue
    f = url_to_file(loc[len(SITE):])
    if not f.exists(): err(f"sitemap: {loc} has no built page"); continue
    pg = parse(f)
    if pg.noindex: err(f"sitemap: {loc} is marked noindex")
    if pg.canonical and pg.canonical != loc: err(f"sitemap: {loc} has canonical {pg.canonical}")
for f in pages:
    pg = parse(f)
    if f.name != "index.html" or pg.noindex or not pg.canonical: continue
    rel = f.relative_to(ROOT).parent
    self_url = SITE + "/" + ("" if str(rel) == "." else str(rel).replace("\\", "/") + "/")
    if pg.canonical == self_url and self_url not in seen: err(f"sitemap: indexable page {self_url} is missing")

# 3. robots.txt: the three groups, and nothing an indexing or previewing agent needs is blocked
rb = (ROOT / "robots.txt").read_text(encoding="utf-8")
path_of = lambda u: urllib.parse.urlsplit(u).path or "/"
for a in robots.BLOCKED:
    if robots.allowed(rb, a, "/"): err(f"robots: {a} is not blocked")
readers = ["Googlebot", "Bingbot", "Applebot", "Twitterbot", "facebookexternalhit"] + robots.ANSWER_BOTS
needed = [path_of(l) for l in locs] + ["/share-card.png", "/adhd/share-card.png", "/adhd/app.js?v=0", "/llms.txt", "/sitemap.xml"]
needed += [f"/fonts/{f.name}" for f in sorted((ROOT / "fonts").glob("*.woff2"))[:1]]
for a in readers:
    for p in needed:
        if not robots.allowed(rb, a, p): err(f"robots: {a} may not fetch {p}")
for p in ["/adhd/src/sources.json", "/adhd/research/E-medication.md", "/tools/build.py", "/hub/index.html", "/adhd/README.md", "/site.json", "/adhd/companion.json", "/adhd/hub-card.html"]:
    if robots.allowed(rb, "Googlebot", p): err(f"robots: internal {p} is not disallowed")
if f"Sitemap: {SITE}/sitemap.xml" not in rb: err("robots: no Sitemap line for the sitemap")

# 4. fonts: every family ships with its licence and has its row in fonts/LICENSES.md
for p in font_licenses.check(): err(f"font licences: {p}")

# 5. ads: the verification tag and ads.txt always; slots only where tools/ads.py allows them
txt = ROOT / "ads.txt"
if ads.ads_txt() and (not txt.exists() or txt.read_text(encoding="utf-8") != ads.ads_txt()):
    err(f"ads.txt: expected {ads.ads_txt().strip()!r}")
slotted = 0
for f in pages:
    rel, text = f.relative_to(ROOT), f.read_text(encoding="utf-8")
    if text.count(ads.verify()) != 1: err(f"{rel}: no AdSense verification meta tag (or more than one)")
    if "<!--ads:" in text: err(f"{rel}: an <!--ads:on/off--> marker was left in the page")
    n = text.count('<div class="adslot" data-ad>')
    if not ads.enabled():
        if n or "adsbygoogle" in text or "googlesyndication" in text: err(f"{rel}: ad markup while NEXT_PUBLIC_ADSENSE_SLOT is unset")
        continue
    mid = re.search(r'<body data-page="([a-z0-9]+)"', text)
    want = 1 if mid and ads.eligible(mid.group(1), not parse(f).noindex) else 0
    if n != want: err(f"{rel}: {n} ad slots, expected {want}"); continue
    if text.count(ads.script_src(ads.client())) != n: err(f"{rel}: {n} ad slots but not as many loaders")
    if not n: continue
    slotted += 1
    at = text.index('<div class="adslot" data-ad>')
    before = text[text.index("<body"):at]  # the body only: the styles mention <noscript> in comments
    if len(re.findall(r"<section\b", before)) != before.count("</section>") or len(re.findall(r"<noscript\b", before)) != before.count("</noscript>"):
        err(f"{rel}: the ad slot is inside a section or noscript")
    if not re.match(r'<div class="adslot" data-ad>.*?</div></div>\n<script>.*?</script>\n<footer class="sitefoot">', text[at:], re.S):
        err(f"{rel}: the ad slot is not right before the footer")
if ads.enabled() and not slotted: err("ads: NEXT_PUBLIC_ADSENSE_SLOT is set but no page carries a slot")
privacy = (ROOT / "privacy" / "index.html").read_text(encoding="utf-8")
if ads.enabled() != ('id="ads"' in privacy): err("privacy: the Advertising section must show exactly while ads are on")

print(f"check_site: {len(pages)} pages, {sum(len(parse(f).ld) for f in pages)} JSON-LD blocks, {len(locs)} sitemap URLs")
if errors:
    for e in errors[: None if VERBOSE else 60]: print("  " + e)
    if len(errors) > 60 and not VERBOSE: print(f"  ... and {len(errors) - 60} more (-v for all)")
    sys.exit(f"check_site: {len(errors)} problem(s)")
print("check_site: OK")
