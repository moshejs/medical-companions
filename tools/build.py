#!/usr/bin/env python3
"""Assemble one companion into its pages: one per module, and a shared script.

Usage: build.py COMPANION [--lang CODE] [--single] [--out PATH] [--draft]

COMPANION is a folder at the repo root (alzheimers, fmf). Parts come from
COMPANION/src: 00-head.html, 10-shell.html, sections/*.html (sorted), 90-foot.html,
js/*.js. Sources come from COMPANION/src/sources.json.

The script is one runtime shared by every companion and language, tools/core/*.js, and the
companion's own js/*.js, all in file-name order: 00-core.js (shared: opens the <script>,
helpers, the storage wrapper), 01-config.js (the companion's PREFIX for its localStorage and
sessionStorage keys, MODS and GROUPS), 02-draw.js (the companion's drawing kit, optional),
03-router.js (shared: routing, nav, pager, theme, the player), the module scripts, and
99-boot.js (shared: shows the first module and closes the <script>). A companion keeps no
copy of a shared part; the build stops if it does. The companion's first
page is COMPANION/index.html, or COMPANION/<lang>/index.html for another language (its code in
lower case: de, ja, pt-br).

Each module is its own page, so search engines can index each topic. The first page
carries the home module; every other module is written to <first page's folder>/<module>/
index.html with only its own section (the shell, nav and footer stay), its heading as
the h1, and its own title, description, canonical, hreflang pair, Open Graph tags and
structured data (with a breadcrumb). Every page loads one script, app.js beside the
first page, as app.js?v=<its hash> so a deploy never pairs new pages with an old cached
script. The router in tools/core/03-router.js reads <body data-page data-root>, and sends an old
#module link to that module's page.

Titles and descriptions come from src/pages.json (src/<lang>/pages.json for another
language; the English one is never used for it), keyed by module id, each with "title"
and "description". A module missing there gets "<its nav title> | <companion name>" and
the first sentences of its lede that fit in 160 characters.

A translated page is indexed only when it is complete and reviewed. Complete: none of its
parts falls back to English (shell, footer, js/01-config.js, its section, its module script,
meta.html) and no UI string it uses does. Reviewed: the companion names a reviewer for the
language in its companion.json (or lists the language in "indexed_without_review"). Any other page
is marked noindex and left out of the hreflang pairs, so unfinished or unreviewed
translations are never indexed. The hreflang links (every language whose page for this
module may be indexed, plus x-default for English) replace <!--HREFLANG--> in 00-head.html.

With --single, the one-page build: every module in one page with the script inline,
switched by #hash (tools/make_artifact.py uses it). --out PATH puts the page (or, without
--single, the first page) there.

Languages come from the "languages" table in site.json (see tools/i18n.py). With --lang
CODE, each part is taken from src/CODE/<same path> when that file exists (otherwise the
English part is used and listed as untranslated; the shared runtime has no translations,
since its words are %t: strings, and js/02-draw.js falls back without a listing, since a
drawing kit is code: give the language its own copy if the kit draws words), and the metadata block between
<!--META--> markers in 00-head.html is replaced by src/CODE/meta.html. The page gets
lang="CODE", and dir="rtl" when the table says the language is right to left; only then
is src/CODE/rtl.css appended to the styles (or, until the language has its own, another
right-to-left language's rtl.css from the same companion). The language's script faces
are added after the companion's own in --display and --body, with their Google Fonts
stylesheet (self-hosted like the rest), unless the language's own CSS or meta.html already does that (Hebrew does),
and its extra CSS from the table follows (word-break:auto-phrase for Japanese).

%t:key% in any part is a UI string, filled from the strings files (tools/i18n.py says
where they are and how the fallback to English works); the build lists keys a language
is missing. <!--LANGS--> in the shell becomes the language switcher: links to this module
in every language the companion has, labelled with their own names. Nothing redirects
by language.

Citation markers [[Key]] or [[KeyA,KeyB]] anywhere in HTML or JS become
<sup class="c" data-ref="...">n</sup>, numbered by order in sources.json.
The build fails on an unknown key, and warns about sources never cited.

%SITE% anywhere in the page becomes the site address from site.json, so moving the
site to another domain is a one-line change there and a rebuild.

The MedicalWebPage structured data gets datePublished (companion.json), dateModified (the
last commit to the companion's src/, or today when src/ has uncommitted changes), the
publisher (one "Medical Companions" Organization, @id <site>/#org, whose
parentOrganization is the publisher in site.json), the WebSite @id <site>/#site, inLanguage, and, once the companion's companion.json names one, the reviewer
(reviewedBy, lastReviewed), who is then also named in the footer (the string
review.line). Fonts are self-hosted (tools/fonts.py): each Google Fonts stylesheet
link becomes inline @font-face rules for the files in /fonts/, the body and h1 faces are
preloaded, and a metric-matched local fallback shows until they arrive, so the swap does
not move the page.

Ads (tools/ads.py): every page but the --single copy carries the AdSense verification meta
tag. While NEXT_PUBLIC_ADSENSE_SLOT is set, each indexable module page except the review
modules (quiz, flashcards, glossary, sources) gets one labelled ad slot after its section,
before the footer, and the inline script that loads AdSense for readers the gate allows.
"""
import datetime, hashlib, html as H, json, re, subprocess, sys, pathlib
import ads, fonts, i18n

ROOT, CFG, SITE = i18n.ROOT, i18n.CFG, i18n.SITE

def last_modified(slug):
    """Date of the last commit to SLUG/src, or today if it has uncommitted changes."""
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True).stdout.strip()
    if git("status", "--porcelain", "--", f"{slug}/src"):
        return datetime.date.today().isoformat()
    return git("log", "-1", "--format=%cs", "--", f"{slug}/src") or datetime.date.today().isoformat()

args = [a for a in sys.argv[1:]]
LANG, OUT = "en", None
for i, a in enumerate(args):
    if a == "--lang": LANG = args[i+1]
    if a == "--out": OUT = pathlib.Path(args[i+1]).resolve()
SINGLE = "--single" in args
names = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or args[i-1] not in ("--lang", "--out"))]
if not names or not (ROOT / names[0] / "src").is_dir():
    sys.exit(__doc__.split("\n\n")[1])
COMP = ROOT / names[0]
SRC = COMP / "src"
LINFO = i18n.lang(LANG)
if OUT is None: OUT = COMP / i18n.lang_dir(LANG) / "index.html"
comp = i18n.companion(COMP.name)
LANGS = comp.get("langs", ["en"])
if LANG not in LANGS: print(f"warning: {LANG} is not in {COMP.name}'s langs in companion.json", file=sys.stderr)
STR = i18n.Strings(COMP.name, LANG)

untranslated = []
QUIET = {"00-head.html", "js/02-draw.js"}  # parts whose fallback to English is not listed
def read(p):
    text = None
    if LANG != "en" and p.is_relative_to(SRC) and p.name != "sources.json":
        alt = SRC / LANG / p.relative_to(SRC)
        if alt.exists(): text = alt.read_text(encoding="utf-8")
        elif p.relative_to(SRC).as_posix() not in QUIET: untranslated.append(str(p.relative_to(SRC)))
    if text is None: text = p.read_text(encoding="utf-8")
    if p.suffix in (".html", ".js"): text = i18n.fill(text, p.suffix[1:], STR, str(p.relative_to(ROOT)))
    return text

sources = json.loads(read(SRC / "sources.json"))
order = {s["key"]: i + 1 for i, s in enumerate(sources)}
canon = {s["key"]: s["key"] for s in sources}
for s in sources:
    for a in s.get("aliases", []): canon[a] = s["key"]; order[a] = order[s["key"]]

head = (SRC / "00-head.html").read_text(encoding="utf-8")
HOME_LANG_URL = i18n.lang_url(COMP.name, LANG)
if LANG != "en":
    L = SRC / LANG
    head = head.replace('<html lang="en">', f'<html lang="{LANG}"' + (' dir="rtl"' if LINFO["dir"] == "rtl" else "") + ">", 1)
    a, b = head.index("<!--META-->"), head.index("<!--/META-->") + len("<!--/META-->")
    if (L / "meta.html").exists():
        head = head[:a] + (L / "meta.html").read_text(encoding="utf-8").strip() + head[b:]
    else:
        # the English metadata, pointed at this language's address, until meta.html is translated
        untranslated.append("meta.html")
        meta = head[a:b]
        for pat in (r'(<link rel="canonical" href=")[^"]*(")', r'(<meta property="og:url" content=")[^"]*(")',
                    r'("@type": ?"MedicalWebPage".*?"url": ?")[^"]*(")'):
            meta = re.sub(pat, lambda m: m.group(1) + HOME_LANG_URL.replace(SITE, "%SITE%") + m.group(2), meta, count=1, flags=re.S)
        head = head[:a] + meta + head[b:]
    head = re.sub(r'(<meta property="og:locale" content=")[^"]*(")', lambda m: m.group(1) + LINFO["locale"] + m.group(2), head, count=1)
    own_css = ""
    if LINFO["dir"] == "rtl":
        rtl = L / "rtl.css"
        if not rtl.exists():
            rtl = next((SRC / l / "rtl.css" for l in LANGS if l != LANG and i18n.lang(l)["dir"] == "rtl" and (SRC / l / "rtl.css").exists()), None)
            if not rtl: sys.exit(f"{LANG} is right to left, but {COMP.name}/src has no rtl.css to mirror the layout")
            print(f"note: {LANG} uses {rtl.relative_to(ROOT)} until it has its own rtl.css", file=sys.stderr)
        else:
            own_css = rtl.read_text(encoding="utf-8")
        i = head.rindex("</style>")
        head = head[:i] + rtl.read_text(encoding="utf-8") + head[i:]
    # the language's script faces, unless its own CSS already sets them
    extra = i18n.font_css(LANG, head) if "--body:" not in own_css else (LINFO.get("css", "") + "\n" if LINFO.get("css") else "")
    if extra:
        i = head.rindex("</style>")
        head = head[:i] + extra + head[i:]
    g = LINFO["fonts"].get("google")
    first = re.match(r"family=([^:&]+)", g or "")
    if g and first and f"family={first.group(1)}" not in head:
        link = f'<link rel="stylesheet" href="https://fonts.googleapis.com/css2?{g}&display=swap">\n'
        i = head.index("<!--/META-->") if "<!--/META-->" in head else head.index("</head>")
        head = head[:i] + link + head[i:]
SWITCH = i18n.switcher(COMP.name, LANG, LANGS, STR)
if SWITCH.startswith("<details"):
    i = head.rindex("</style>")
    head = head[:i] + i18n.SWITCHER_CSS + head[i:]
section_files = sorted((SRC / "sections").glob("*.html"))
shell = read(SRC / "10-shell.html")
if "<!--LANGS-->" not in shell: sys.exit("10-shell.html has no <!--LANGS--> marker for the language switcher")
parts = [head, shell.replace("<!--LANGS-->", SWITCH)]
parts += [read(p) for p in section_files]
foot = i18n.linked_from(read(SRC / "90-foot.html"), COMP.name, LANG)
if foot is None: sys.exit(f"{COMP.name}: another companion's footer_links names this one, but 90-foot.html has no sentence linking the hub and no %LINKED_FROM%")
REVIEWER = i18n.reviewer(comp, LANG)
if REVIEWER:
    e = lambda s: H.escape(s, quote=False)
    line = STR.get("review.line").format(name=e(REVIEWER["name"]), credentials=e(REVIEWER.get("credentials", "")), date=e(REVIEWER.get("date", "")))
    foot = foot.replace("</footer>", f'  <p class="reviewed">{line}</p>\n</footer>', 1)
mail = i18n.CONTACT_EMAIL
contact = STR.get("foot.contact").format(email=f'<a href="mailto:{mail}">{mail}</a>')
foot = foot.replace("</footer>", f'  <p class="contact">{contact}</p>\n</footer>', 1)
# the visible "last updated" date: the same date as dateModified in the structured data
UPDATED = last_modified(COMP.name)
_y, _m, _d = (int(x) for x in UPDATED.split("-"))
_when = STR.get("foot.date").format(d=_d, month=STR.get("foot.months").split(",")[_m - 1], y=_y)
updated = STR.get("foot.updated").format(date=f'<time datetime="{UPDATED}">{_when}</time>')
foot = foot.replace("</footer>", f'  <p class="updated">{updated}</p>\n</footer>', 1)
parts.append(foot)
# the shared runtime (tools/core/) and the companion's own scripts, in file-name order
CORE = sorted((ROOT / "tools" / "core").glob("*.js"))
js_files = sorted((SRC / "js").glob("*.js"))
dup = sorted({p.name for p in js_files} & {p.name for p in CORE})
if dup: sys.exit(f"{COMP.name}/src/js has its own copy of the shared runtime ({', '.join(dup)}); delete it: tools/core/ holds the one copy")
if not (SRC / "js" / "01-config.js").exists(): sys.exit(f"{COMP.name}/src/js/01-config.js is missing (PREFIX, MODS and GROUPS)")
js = [read(p) for p in sorted(CORE + js_files, key=lambda p: p.name)]
src_js = "const SOURCES=" + json.dumps(sources, ensure_ascii=False) + ";\n"
# the sources array goes right after the shared helpers (first js part); <!--JS--> marks
# where the script starts, so the page build can move it out to app.js
html = "".join(parts) + "<!--JS-->" + js[0] + src_js + "".join(js[1:])
html = html.replace("%SITE%", SITE)
# AdSense site verification (tools/ads.py): a meta tag on every page, not the ad script
html = html.replace("</head>", i18n.ANALYTICS + ("" if SINGLE else ads.verify()) + "</head>", 1)
if not SINGLE: html = i18n.head_icons(html)  # a single-file copy has no site root to link to
# the author is the named human editor (site.json "editor"), not the companion's name
if CFG.get("editor"): html = re.sub(r'<meta name="author" content="[^"]*">', lambda _: f'<meta name="author" content="{H.escape(CFG["editor"]["name"], quote=True)}">', html)

def plain_treatments(node):
    """NODE with every schema.org Drug as a MedicalTherapy of the same name. Drug is a subtype of
    Product, so Search Console read each medicine in possibleTreatment as a product with no offer,
    review or rating ("Product snippets" errors). MedicalTherapy is the other type that property
    takes and is not a product. drugClass goes too: it belongs to Drug only."""
    if isinstance(node, list): return [plain_treatments(n) for n in node]
    if not isinstance(node, dict): return node
    node = {k: plain_treatments(v) for k, v in node.items()}
    if node.get("@type") == "Drug":
        node["@type"] = "MedicalTherapy"
        node.pop("drugClass", None)
    return node

def stamp(m):
    data = json.loads(m.group(1))
    if data.get("@type") != "MedicalWebPage": return m.group(0)
    data = plain_treatments(data)
    if comp.get("published"): data["datePublished"] = comp["published"]
    data["dateModified"] = UPDATED
    # one "Medical Companions" Organization (@id shared with the hub's graph), run by the
    # publisher named in site.json; the WebSite is referenced by the same @id the hub uses
    data["publisher"] = {"@type": "Organization", "@id": SITE + "/#org", "name": CFG.get("name", "Medical Companions"), "url": SITE + "/",
                         **({"parentOrganization": {"@type": "Organization", **CFG["publisher"]}} if CFG.get("publisher") else {})}
    if isinstance(data.get("isPartOf"), dict): data["isPartOf"]["@id"] = SITE + "/#site"
    # the named human editor (site.json "editor"): accountable for what is published, and
    # not a medical reviewer; reviewedBy stays reserved for a credentialed clinician
    if CFG.get("editor"):
        data["editor"] = {"@type": "Person", "@id": SITE + "/about/#editor", "name": CFG["editor"]["name"], "url": SITE + "/about/"}
    data["inLanguage"] = LANG
    # the first page's trail (Medical Companions > this companion); module pages extend it
    site = data.get("isPartOf") if isinstance(data.get("isPartOf"), dict) else {}
    if "breadcrumb" not in data and data.get("name") and data.get("url"):
        crumbs = [(site.get("name") or CFG.get("name"), SITE + "/"), (data["name"], data["url"])]
        data["breadcrumb"] = {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": n + 1, "name": c[0], "item": c[1]} for n, c in enumerate(crumbs)]}
    if REVIEWER:
        data["reviewedBy"] = {"@type": "Person", "name": REVIEWER["name"],
                              **({"description": REVIEWER["credentials"]} if REVIEWER.get("credentials") else {})}
        if REVIEWER.get("date"): data["lastReviewed"] = REVIEWER["date"]
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "</script>"
html = re.sub(r'<script type="application/ld\+json">(.*?)</script>', stamp, html, flags=re.S)

# self-hosted fonts (tools/fonts.py): the Google Fonts links become @font-face rules for
# /fonts/, with metric-matched fallbacks; preload the body face and the h1 face, in the
# page's own script (a Hebrew page's Hebrew faces)
if LINFO["fonts"].get("body"):
    pre = [(LINFO["fonts"]["body"][0], 400), (LINFO["fonts"]["display"][0], fonts.h1_weight(html))]
    subset = LINFO["fonts"].get("subset", "latin")
else:
    pre = [(fonts.first_family(html, "body"), 400), (fonts.first_family(html, "display"), fonts.h1_weight(html))]
    subset = "latin"
html = fonts.page_fonts(html, base=(SITE + "/fonts/") if SINGLE else "/fonts/", preload=pre, subset=subset)

# the sources page in this language, from the site root (module pages sit one level down)
SRC_PAGE = HOME_LANG_URL[len(SITE):] + "sources/#"
html = html.replace("</head>", "<style>sup.c a{color:inherit;text-decoration:inherit}</style>\n</head>", 1)
used, missing = set(), set()
def cite(m):
    keys = [k.strip() for k in m.group(1).split(",") if k.strip()]
    nums = []
    for k in keys:
        if k not in order:
            missing.add(k); continue
        used.add(canon[k]); nums.append(order[k])
    if not nums: return ""
    keys = list(dict.fromkeys(canon[k] for k in keys if k in order))
    label = ",".join(str(n) for n in sorted(set(nums)))
    # a real link to the source's entry, so the reference is reachable without the script;
    # with it, the click handler in tools/core/03-router.js still takes over (it calls preventDefault)
    href = ("#" if SINGLE else SRC_PAGE) + "src-" + keys[0]
    return f'<sup class="c" data-ref="{",".join(keys)}" title="Source {label}"><a href="{href}">{label}</a></sup>'

# each key must contain a letter, so nested numeric arrays such as [[250,288]]
# in module JS are never mistaken for citations
CITE_RE = r"\[\[(\s*(?=[A-Za-z0-9_\-]*[A-Za-z])[A-Za-z0-9][A-Za-z0-9_\-]*(?:\s*,\s*(?=[A-Za-z0-9_\-]*[A-Za-z])[A-Za-z0-9][A-Za-z0-9_\-]*)*\s*)\]\]"
html = re.sub(CITE_RE, cite, html)
if missing:
    print("UNKNOWN citation keys:", ", ".join(sorted(missing)), file=sys.stderr)
    if "--draft" not in sys.argv: sys.exit(1)
unused = [s["key"] for s in sources if s["key"] not in used]
rel = lambda p: p.relative_to(ROOT) if p.is_relative_to(ROOT) else p

def hreflang_links(mid):
    """<link rel=alternate> for MID in every language whose page for it may be indexed, plus
    x-default (English). MID None: the companion's first page in every language (--single)."""
    langs = LANGS if mid is None else [l for l in LANGS if indexable(l, mid)]
    if len(langs) < 2: return ""
    pairs = [(l, i18n.lang_url(COMP.name, l)) for l in langs]
    if "en" in langs: pairs.append(("x-default", i18n.lang_url(COMP.name, "en")))
    sub = "" if mid in (None, "home") else mid + "/"
    return "".join(f'<link rel="alternate" hreflang="{l}" href="{u}{sub}">\n' for l, u in pairs)

def report(first):
    print(first + f", {len(used)} sources cited, {len(unused)} listed but uncited")
    if unused: print("uncited:", ", ".join(unused))
    if untranslated: print(f"untranslated ({LANG}):", ", ".join(untranslated))
    if STR.missing: print(f"missing strings ({LANG}):", ", ".join(sorted(STR.missing)))
    if LANG != "en":
        r = i18n.reviewer(comp, LANG)
        if r: print(f"reviewed ({LANG}): {r['name']}, {r.get('credentials', '')}, {r.get('date', '')}")
        elif LANG in comp.get("indexed_without_review", []): print(f"review ({LANG}): no reviewer named; indexed anyway (indexed_without_review)")
        else: print(f"review ({LANG}): no reviewer named in companion.json, so every page is noindex")

page_html, js_html = html.split("<!--JS-->")
if SINGLE:
    indexable = lambda l, mid: True
    html = page_html.replace("<!--HREFLANG-->\n", hreflang_links(None), 1) + js_html
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    report(f"wrote {rel(OUT)} ({len(html)//1024} KB)")
    sys.exit(0)

# ------------------------------------------------------------------ one page per module
BASE = OUT.parent
head_html, body_html = page_html.split("<body>", 1)
m = re.fullmatch(r"\s*<script>\n?(.*)</script>\s*</body>\s*</html>\s*", js_html, re.S)
if not m: sys.exit("the script must open with <script> (tools/core/00-core.js) and end with </script></body></html> (tools/core/99-boot.js)")
app_js = m.group(1)

# modules, in nav order, from MODS in js/01-config.js: {id:'x',t:'Title',g:1,n:'1.1',d:'...'}
mods_js = re.search(r"\bconst MODS=\[(.*?)\];", app_js, re.S)
unjs = lambda s: re.sub(r"\\(.)", r"\1", s)
MODS = [(i, unjs(t)) for i, t in re.findall(r"\{id:'([a-z0-9]+)',t:'((?:\\.|[^'\\])*)'", mods_js.group(1) if mods_js else "")]
mod_ids = [i for i, _ in MODS]
if not mod_ids or mod_ids[0] != "home": sys.exit("could not read MODS (starting with home) from js/01-config.js")

# the sidebar's links to every module, as buildNav() in tools/core/03-router.js draws them (it
# still redraws them). Written into the page too: the script alone left most pages with no link to
# their neighbours in the HTML itself, so a crawler found them only after running the script.
GROUPS = {int(n): (unjs(t), c) for n, t, c in re.findall(r"(\d+):\['((?:\\.|[^'\\])*)','([^']*)'",
          (re.search(r"\bconst GROUPS=\{(.*?)\};", app_js, re.S) or [""])[0])}
NAV_ITEMS = [(i, unjs(t), int(g), n) for i, t, g, n in
             re.findall(r"\{id:'([a-z0-9]+)',t:'((?:\\.|[^'\\])*)',g:(\d+),n:'([^']*)'", mods_js.group(1))]
if [i for i, *_ in NAV_ITEMS] != mod_ids or not GROUPS: sys.exit("could not read MODS and GROUPS for the sidebar from js/01-config.js")
NAV_EMPTY = '<div id="navgroups" style="display:contents"></div>'
if body_html.count(NAV_EMPTY) != 1: sys.exit(f"10-shell.html must hold exactly one {NAV_EMPTY}")
def static_nav(mid):
    amp = lambda s: s.replace("&", "&amp;")
    up = "" if mid == "home" else "../"
    out = ""
    for g, (name, cls) in sorted(GROUPS.items()):
        out += f'<div class="navgroup {cls}"><h3>{amp(name)}</h3><ol>'
        for i, t, ig, n in NAV_ITEMS:
            if ig != g: continue
            to = (up or "./") if i == "home" else up + i + "/"
            out += (f'<li><a class="navbtn" href="{to}" data-go="{i}" aria-current="{"page" if i == mid else "false"}">'
                    f'<span class="n">{n}</span><span>{amp(t)}</span></a></li>')
        out += "</ol></div>"
    return NAV_EMPTY.replace("></div>", f">{out}</div>")

def mod_sections(body):
    """(start, end, id) of each top-level <section data-mod> in BODY."""
    out, depth, start = [], 0, None
    for t in re.finditer(r"<section\b[^>]*>|</section>", body):
        if t.group(0).startswith("</"):
            depth -= 1
            if depth == 0 and start: out.append((start[0], t.end(), start[1])); start = None
        else:
            if depth == 0:
                d = re.search(r'data-mod="([a-z0-9]+)"', t.group(0))
                if d: start = (t.start(), d.group(1))
            depth += 1
    return out

secs = {i: (a, b) for a, b, i in mod_sections(body_html)}
if set(secs) != set(mod_ids):
    sys.exit(f"sections and MODS disagree: no section for {sorted(set(mod_ids) - set(secs))}, no MODS entry for {sorted(set(secs) - set(mod_ids))}")

# which source files make each module, to tell whether a translation is complete
def part_of(mid):
    files = {"10-shell.html", "90-foot.html", "js/01-config.js"}
    for p in section_files:
        if f'data-mod="{mid}"' in p.read_text(encoding="utf-8"): files.add(f"sections/{p.name}")
    for p in js_files:
        if re.search(rf"\binits\.{mid}\s*=", p.read_text(encoding="utf-8")): files.add(f"js/{p.name}")
    return files
PARTS = {i: part_of(i) for i in mod_ids}
_strings = {LANG: STR}
def complete(lang, mid):
    """Does LANG's page for MID use no English part and no English UI string?"""
    if lang == "en": return True
    if not all((SRC / lang / f).exists() for f in PARTS[mid] | {"meta.html"}): return False
    s = _strings.setdefault(lang, i18n.Strings(COMP.name, lang))
    # the same strings as this page, except that only a page with a reviewer names one
    keys = (STR.used - {"review.line"}) | ({"review.line"} if i18n.reviewer(comp, lang) else set())
    return not any(k not in s.own for k in keys)
def indexable(lang, mid):
    return complete(lang, mid) and i18n.review_ok(comp, lang)

pages_json = (SRC / "pages.json") if LANG == "en" else (SRC / LANG / "pages.json")
SEO = json.loads(pages_json.read_text(encoding="utf-8")) if pages_json.exists() else {}
unknown = set(SEO) - set(mod_ids)
if unknown: sys.exit(f"{rel(pages_json)} names modules that do not exist: {sorted(unknown)}")
NAME = comp.get("name", {}).get(LANG, COMP.name)

def lede_text(section):
    p = re.search(r'<p class="lede">(.*?)</p>', section, re.S)
    if not p: return ""
    t = re.sub(r'\s*<sup class="c".*?</sup>', "", p.group(1), flags=re.S)
    return " ".join(H.unescape(re.sub(r"<[^>]+>", "", t)).split())

def describe(text, limit=160):
    out = ""
    for s in re.split(r"(?<=[.!?])\s+", text):
        if len(out) + len(s) + 1 > limit: break
        out = (out + " " + s).strip()
    return out or text[:limit - 1].rsplit(" ", 1)[0] + "…"

canon_m = re.search(r'<link rel="canonical" href="([^"]+)">', head_html)
if not canon_m: sys.exit("no canonical link in the head")
HOME_URL = canon_m.group(1)
if HOME_URL != HOME_LANG_URL: sys.exit(f"the canonical link is {HOME_URL}, but this language's address is {HOME_LANG_URL}")

def page_head(mid, nav, title, desc, url):
    h = head_html
    ok = indexable(LANG, mid)
    # hreflang: this module in every language whose page for it may be indexed
    h = h.replace("<!--HREFLANG-->\n", hreflang_links(mid) if ok else "", 1)
    if not ok:
        h = re.sub(r'<meta name="robots" content="[^"]*">', '<meta name="robots" content="noindex,follow">', h)
    # Until the script shows the module (removing its hidden attribute) it keeps its place
    # but is invisible: shown earlier, its steppers and phone-width drawings would grow
    # under the reader, and with a short static part (most of a module is drawn by the
    # script), the footer would start on screen and then drop away; so it also takes at
    # least a screen. Both count as layout shift. Without JavaScript it is simply shown.
    # The home page's unit list (#homeUnits) is filled by the script too: until then it
    # holds a screen, so the cards and footer below it start off screen instead of
    # dropping away from under the reader.
    h = h.replace("</head>", "<style>body[data-page] [data-mod][hidden]{display:block!important;visibility:hidden;min-height:100vh}"
                  "body[data-page] #homeUnits:empty{min-height:100vh}</style>"
                  "<noscript><style>body[data-page] [data-mod][hidden]{visibility:visible}body[data-page] #homeUnits:empty{min-height:0}</style></noscript>\n</head>", 1)
    h = h.replace("</head>", "<style>a.brand,a.brand:hover{color:inherit;text-decoration:none}</style>\n</head>", 1)
    if mid == "home": return h
    e = lambda s: H.escape(s, quote=True)
    h = re.sub(r"<title>.*?</title>", lambda _: f"<title>{e(title)}</title>", h, count=1, flags=re.S)
    for pat, val in ((r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{e(desc)}">'),
                     (r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">'),
                     (r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">'),
                     (r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{e(title)}">'),
                     (r'<meta name="twitter:title" content="[^"]*">', f'<meta name="twitter:title" content="{e(title)}">'),
                     (r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{e(desc)}">'),
                     (r'<meta name="twitter:description" content="[^"]*">', f'<meta name="twitter:description" content="{e(desc)}">')):
        h = re.sub(pat, lambda _: val, h, count=1)
    def ld(m):
        data = json.loads(m.group(1))
        if data.get("@type") == "FAQPage": return ""  # the questions belong to the first page
        if data.get("@type") != "MedicalWebPage": return m.group(0)
        site = data.get("isPartOf", {})
        data.update(name=title, headline=title, url=url, description=desc)
        cites = citations(body_html[secs[mid][0]:secs[mid][1]]) if mid != "sources" else []
        if cites: data["citation"] = cites
        crumbs = [(site.get("name"), site.get("url")), (NAME, HOME_URL), (nav, url)]
        data["breadcrumb"] = {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": n + 1, "name": c[0], "item": c[1]} for n, c in enumerate(c for c in crumbs if c[0] and c[1])]}
        return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "</script>"
    return re.sub(r'<script type="application/ld\+json">(.*?)</script>', ld, h, flags=re.S)

def source_items():
    """The sources list as static HTML, as 52-review.js renders it (less the area tags),
    so the references are in the page itself; the script re-renders it with filters."""
    e = lambda t: H.escape(t, quote=True)
    out = []
    for i, s in enumerate(sources):
        aka = (STR.get("sources.also") + ", ".join(e(a) for a in s["aliases"])) if s.get("aliases") else ""
        link = f'<a href="{e(s["link"])}" target="_blank" rel="noopener">{e(s["link"])}</a>' if s.get("link") else ""
        note = f'<span class="srcnote">{e(s["note"])}</span>' if s.get("note") else ""
        flag = f'<span class="mods"><span class="tag warn">{e(STR.get("sources.check"))}</span></span>' if s.get("unverified") else ""
        out.append(f'<li id="src-{e(s["key"])}" value="{i + 1}"><span class="key">[{i + 1}] {e(s["key"])}{aka}</span>'
                   f'<span>{e(s["text"])}</span>{link}{note}{flag}</li>')
    return "".join(out)

BY_KEY = {s["key"]: s for s in sources}
def citations(section):
    """schema.org citation entries for the sources cited in SECTION, in first-cited order."""
    keys = dict.fromkeys(k for refs in re.findall(r'<sup class="c" data-ref="([^"]+)"', section) for k in refs.split(","))
    out = []
    for k in keys:
        s = BY_KEY.get(k)
        if not s: continue
        c = {"@type": "CreativeWork", "name": re.sub(r"\s*\([^()]*\b(?:read|validated|unverified|opened|abstract)\b[^()]*\)\s*$", "", s["text"], flags=re.I)}
        if s.get("link"): c["url"] = s["link"]
        out.append(c)
    return out

def page_body(mid):
    up = "" if mid == "home" else "../"
    keep = secs[mid]
    b, last = "", 0
    for i, (s, t) in sorted(secs.items(), key=lambda kv: kv[1][0]):
        b += body_html[last:s] + (body_html[s:t] if i == mid else "")
        last = t
    b += body_html[last:]
    sec = body_html[keep[0]:keep[1]]
    new = sec
    if mid != "home":
        new = re.sub(r"<h2>(.*?)</h2>", r'<h1 class="mh">\1</h1>', new, count=1, flags=re.S)
        # the crawler outline keeps its list of modules; its questions belong to the first page
        b = re.sub(r'(<noscript id="nsOutline">.*?</ul>).*?(\s*</section>\s*</noscript>)', r"\1\2", b, count=1, flags=re.S)
    if mid == "sources":
        new = new.replace('<ol class="srcs" id="srcList"></ol>', f'<ol class="srcs" id="srcList">{source_items()}</ol>', 1)
    b = b.replace(sec, new, 1)
    if mid != "home":
        # links relative to the first page: a language link goes to this module in that language
        def relink(a):
            tag = a.group(0)
            href = re.search(r'href="([^"]*)"', tag)
            if not href or re.match(r"[a-z][a-z0-9+.-]*:|/|#", href.group(1)): return tag
            to = up + href.group(1) + (mid + "/" if "hreflang=" in tag else "")
            return tag.replace(href.group(0), f'href="{to}"', 1)
        b = re.sub(r"<a\b[^>]*>", relink, b)
    # the guide's name in the sidebar is a real link to its first page: as a button it left every
    # module page without a crawlable link to the guide it belongs to
    b, k = re.subn(r'<button class="brand"([^>]*)>(.*?)</button>',
                   lambda m: f'<a class="brand" href="{up or "./"}"{m.group(1)}>{m.group(2)}</a>', b, count=1, flags=re.S)
    if k != 1: sys.exit("10-shell.html has no brand button to link to the first page")
    def modlink(a):
        to = a.group(1)
        return f'href="{(up or "./") if to == "home" else up + to + "/"}"'
    b = re.sub(r'href="#(' + "|".join(mod_ids) + r')"', modlink, b)
    return b.replace(NAV_EMPTY, static_nav(mid), 1)  # last: its links are already this page's own

# one display ad below the module, before the footer, on indexable content pages only, while
# an ad unit id is set (tools/ads.py says where and why); read before the pages are written,
# so a translation without its own ad.label is not complete (and so not indexed)
AD_LABEL = STR.get("ad.label") if ads.enabled() else None
FOOT_TAG = '<footer class="sitefoot">'
def with_ad(mid, head, body):
    if not AD_LABEL or not ads.eligible(mid, indexable(LANG, mid)): return head, body
    if body.count(FOOT_TAG) != 1: sys.exit(f"90-foot.html must open with exactly one {FOOT_TAG} (the ad slot goes before it)")
    return head.replace("</head>", ads.CSS + "</head>", 1), body.replace(FOOT_TAG, ads.slot_html(AD_LABEL) + FOOT_TAG, 1)

app_name = "app.js"
ver = hashlib.sha1(app_js.encode("utf-8")).hexdigest()[:10]
BASE.mkdir(parents=True, exist_ok=True)
(BASE / app_name).write_text(app_js, encoding="utf-8")
written = 0
for mid, t in MODS:
    url = HOME_URL if mid == "home" else HOME_URL + mid + "/"
    sec = body_html[secs[mid][0]:secs[mid][1]]
    seo = SEO.get(mid, {})
    title = seo.get("title") or f"{t} | {NAME}"
    desc = seo.get("description") or describe(lede_text(sec))
    if len(desc) > 160: print(f"warning: {mid}: description is {len(desc)} characters; search results cut it near 160", file=sys.stderr)
    up = "" if mid == "home" else "../"
    body_tag = f'<body data-page="{mid}"' + (f' data-root="{up}"' if up else "") + ">"
    p_head, p_body = with_ad(mid, page_head(mid, t, title, desc, url), page_body(mid))
    page = p_head + body_tag + p_body + f'<script src="{up}{app_name}?v={ver}"></script>\n</body>\n</html>\n'
    out = OUT if mid == "home" else BASE / mid / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    written += 1
# a module that was removed or renamed leaves its old page behind: remove it
for d in BASE.iterdir():
    old = d / "index.html"
    if (d.is_dir() and d.name not in mod_ids and d.name not in {i18n.lang_dir(l) for l in LANGS} and old.exists()
            and 'data-root="' in old.read_text(encoding="utf-8")):
        old.unlink()
        if not any(d.iterdir()): d.rmdir()
        print(f"removed {rel(old)} (no such module now)")
report(f"wrote {rel(OUT)} and {written - 1} module pages ({len(OUT.read_text(encoding='utf-8'))//1024} KB first page, "
       f"{len(app_js)//1024} KB {app_name})")
