#!/usr/bin/env python3
"""Build the whole site from site.json and each companion's <slug>/companion.json.

    python3 tools/build_site.py                 (--no-prerender: skip step 6, e.g. without Chrome)

S. recompiles each companion's src/sources.json from its research passes
   (tools/compile_sources.py; written only when it changes), so a pass or a correction
   reaches the pages. Companions whose passes are not in the repo are left as committed.
0. self-hosts the fonts the parts name (tools/fonts.py): fonts/ and fonts/manifest/
1. builds every companion in every language it lists (tools/build.py): a first page,
   a page per module and the shared app.js
2. writes the hub, index.html, from hub/index.html and each companion's hub-card.html and
   companion.json "hub" (%CARDS:shelf%, %VARS:light%, %VARS:dark%, %BOOKS%, %PARTS%; then %SITE% and %CITED:slug% filled in,
   and %LANGS:slug% / %LANGNAMES:slug%: a card's language links and names, for each
   language in the companion's "langs" whose first page may be indexed),
   its share-card.png from hub/share-card.html when either that or site.json changed,
   and 404.html from hub/404.html
3. writes sitemap.xml, robots.txt (the crawler policy in tools/robots.py) and ads.txt (tools/ads.py). The sitemap lists every built page that may be
   indexed (not noindex), each with the hreflang pairs from its own head. A translation
   is noindex until it is complete and its reviewer is named in its companion.json (tools/build.py),
   so unreviewed pages never reach the sitemap
4. writes redirects/<old repository>/: pages for each companion's old address that
   send visitors, and search engines, to the new one (an old #module link goes straight
   to that module's page). Copy each folder's contents over
   the old repository's site so its links keep working.

6. prerenders the text the module scripts draw into empty containers into each built
   page (tools/prerender.py, headless Chrome), so it is readable without JavaScript.

Change "site" in site.json to move the site to another address, then run this again.
"""
import datetime, html, json, pathlib, re, subprocess, sys
import ads, changes, checklists, fonts, i18n, robots

ROOT, CFG, SITE = i18n.ROOT, i18n.CFG, i18n.SITE
TODAY = datetime.date.today().isoformat()

def last_modified(path):
    """Date of the last commit to PATH, or today if it has uncommitted changes (same rule as build.py)."""
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True).stdout.strip()
    if git("status", "--porcelain", "--", path): return TODAY
    return git("log", "-1", "--format=%cs", "--", path) or TODAY

url = lambda slug, lang="en": i18n.lang_url(slug, lang)

# S. sources: kept apart from the build steps below, which only read sources.json
def compile_all_sources():
    import compile_sources
    for slug in compile_sources.companions():
        if compile_sources.run(slug, quiet=True) == "written":
            print(f"compiled {slug}/src/sources.json (changed: commit it with the research passes)")
compile_all_sources()

# 0. fonts: fetch any Google Fonts stylesheet the parts name that fonts/ does not hold yet
fonts.sync()

# 1. companions
cited = {}
for c in CFG["companions"]:
    for lang in c["langs"]:
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "build.py"), c["slug"], "--lang", lang],
                           capture_output=True, text=True)
        sys.stdout.write(r.stdout.splitlines()[0] + "\n" if r.stdout else "")
        for line in r.stdout.splitlines()[1:]:
            if line.startswith(("untranslated", "missing strings", "review")): print("  " + line)
        if r.returncode:
            sys.exit(f"build failed for {c['slug']} ({lang}):\n{r.stderr}")
        m = re.search(r"(\d+) sources cited", r.stdout)
        cited[c["slug"]] = int(m.group(1))

noindex = lambda f: bool(re.search(r'<meta name="robots" content="[^"]*noindex', f.read_text(encoding="utf-8")))

# 2. hub
def hub_langs(slug):
    """The languages of SLUG the hub links to: those whose built first page may be indexed,
    so an unreviewed translation is not promoted from the hub."""
    langs = i18n.companion(slug).get("langs") or sys.exit(f"hub names a companion that has no companion.json: {slug}")
    return [l for l in langs if not noindex(ROOT / slug / i18n.lang_dir(l) / "index.html")]

def hub_links(slug):
    """A card's links, one per language: hub.read from tools/i18n/<lang>.json ("Read in English"),
    or the language's own name until it has one. The hub is English, so only other languages
    carry lang and hreflang."""
    def link(l):
        label = i18n._load(ROOT / "tools" / "i18n" / f"{l}.json").get("hub.read") or i18n.lang(l)["name"]
        attrs = "" if l == i18n.SOURCE else f' hreflang="{l}" lang="{l}"'
        return f'<a href="{i18n.lang_url(slug, l)[len(SITE) + 1:]}"{attrs}>{label}</a>'
    return "".join(link(l) for l in hub_langs(slug))

# the hub's per-companion parts come from each companion's folder (companion.json "hub" and
# hub-card.html), so adding a companion does not edit hub/index.html
def hub_parts(hub):
    comps = CFG["companions"]
    for c in comps:
        h = c.get("hub") or sys.exit(f"{c['slug']}/companion.json has no \"hub\" (shelf, class, condition, light, dark)")
        missing = [k for k in ("shelf", "class", "condition", "light", "dark") if not h.get(k)]
        if missing: sys.exit(f"{c['slug']}/companion.json: hub lacks {', '.join(missing)}")
    classes = [c["hub"]["class"] for c in comps]
    dup = sorted({k for k in classes if classes.count(k) > 1})
    if dup: sys.exit(f"two companions use the same hub class: {', '.join(dup)}")
    shelves = set(re.findall(r"%CARDS:([a-z0-9-]+)%", hub))
    stray = sorted({c["hub"]["shelf"] for c in comps} - shelves)
    if stray: sys.exit(f"hub/index.html has no %CARDS:…% for the shelf {', '.join(stray)}")
    def cards(m):
        on = sorted((c for c in comps if c["hub"]["shelf"] == m.group(1)), key=lambda c: c["hub"].get("order", 1000))
        out = []
        for c in on:
            card = (ROOT / c["slug"] / "hub-card.html").read_text(encoding="utf-8")
            if f'<li class="book {c["hub"]["class"]}">' not in card or f'data-slug="{c["slug"]}"' not in card:
                sys.exit(f"{c['slug']}/hub-card.html must be one <li class=\"book {c['hub']['class']}\"> with data-slug=\"{c['slug']}\"")
            out.append(card if card.endswith("\n") else card + "\n")
        return "".join(out).rstrip("\n")
    hub = re.sub(r"%CARDS:([a-z0-9-]+)%", cards, hub)
    part = lambda c: json.dumps({"@type": "MedicalWebPage", "name": c["name"]["en"], "url": f"%SITE%/{c['slug']}/",
                                 "about": {"@type": "MedicalCondition", "name": c["hub"]["condition"]}},
                                ensure_ascii=False, separators=(",", ":"))
    # the number of guides is counted, never typed, so it cannot go stale
    hub = hub.replace("%GUIDES%", str(len(comps)))
    hub = re.sub(r"%SHELF:([a-z0-9-]+)%", lambda m: str(sum(c["hub"]["shelf"] == m.group(1) for c in comps)), hub)
    fills = {"%PARTS%": ",\n".join(part(c) for c in comps),
             "%VARS:light%": "\n".join("  " + c["hub"]["light"] for c in comps),
             "%VARS:dark%": "\n".join("    " + c["hub"]["dark"] for c in comps),
             "%BOOKS%": " ".join(f".book.{k}{{--c:var(--{k});--soft:var(--{k}-soft)}}" for k in classes)}
    for k, v in fills.items():
        if hub.count(k) != 1: sys.exit(f"hub/index.html must have {k} exactly once")
        hub = hub.replace(k, v)
    return hub

# a footer clause for a companion that does not exist would be lost (tools/build.py checks the footer has a place for it)
for c in CFG["companions"]:
    for target in c.get("footer_links") or {}:
        if not i18n.companion(target): sys.exit(f"{c['slug']}/companion.json footer_links names {target}, which is not a companion")

hub = hub_parts((ROOT / "hub" / "index.html").read_text(encoding="utf-8")).replace("%SITE%", SITE)
hub = re.sub(r"%CITED:([a-z0-9-]+)%", lambda m: str(cited[m.group(1)]), hub)
hub = re.sub(r"%LANGS:([a-z0-9-]+)%", lambda m: hub_links(m.group(1)), hub)
hub = re.sub(r"%LANGNAMES:([a-z0-9-]+)%", lambda m: " · ".join(i18n.lang(l)["name"] for l in hub_langs(m.group(1))), hub)
leftover = re.findall(r"%(?:SITE|CITED:[^%]*|LANGS:[^%]*|LANGNAMES:[^%]*|CARDS:[^%]*|GUIDES|SHELF:[^%]*|VARS:[^%]*|PARTS|BOOKS|LINKED_FROM)%", hub)
if leftover: sys.exit(f"hub has unfilled placeholders: {leftover}")
hub = fonts.page_fonts(hub, preload=[(fonts.first_family(hub, "body"), 400), (fonts.first_family(hub, "display"), fonts.h1_weight(hub))])  # as tools/build.py
hub = i18n.head_icons(hub.replace("</head>", i18n.ANALYTICS + ads.verify() + "</head>", 1))
(ROOT / "index.html").write_text(hub, encoding="utf-8")
print("wrote index.html (hub)")
card, card_src = ROOT / "share-card.png", ROOT / "hub" / "share-card.html"
if not card.exists() or card.stat().st_mtime < max(card_src.stat().st_mtime, (ROOT / "site.json").stat().st_mtime):  # site.json: the address on the card
    subprocess.run([sys.executable, str(ROOT / "tools" / "share_card.py"), str(card_src), str(card)], check=True)
(ROOT / "404.html").write_text(i18n.head_icons((ROOT / "hub" / "404.html").read_text(encoding="utf-8").replace("%SITE%", SITE)
                              .replace("</head>", i18n.ANALYTICS + ads.verify() + "</head>", 1)), encoding="utf-8")

# 2b. the site's own pages, about/, privacy/, checklists/, changes/ and most-read/: hub/_page-head.html wraps hub/<name>.html
# (checklists/ is rendered from hub/checklists.json by tools/checklists.py, changes/ and its feed from hub/changes.json by tools/changes.py)
# (most-read/'s body is written by tools/most_read.py, which fetches its figures; the build stays offline)
ED = CFG.get("editor") or {}
ORG = {"@type": "Organization", "@id": f"{SITE}/#org", "name": CFG["name"], "url": f"{SITE}/",
       "email": "hello@medcompanions.org",
       **({"founder": {"@id": f"{SITE}/about/#editor"}} if ED else {}),
       **({"parentOrganization": {"@type": "Organization", **CFG["publisher"]}} if CFG.get("publisher") else {})}
EDITOR = ({"@type": "Person", "@id": f"{SITE}/about/#editor", "name": ED["name"], "jobTitle": ED.get("role", "Editor"),
           "worksFor": {"@id": f"{SITE}/#org"}, "url": f"{SITE}/about/"} if ED else None)
CHECKLISTS = checklists.load()
if checklists.check(CHECKLISTS): sys.exit("hub/checklists.json:\n  " + "\n  ".join(checklists.check(CHECKLISTS)))
CHANGES = changes.load()
if changes.check(CHANGES): sys.exit("hub/changes.json:\n  " + "\n  ".join(changes.check(CHANGES)))
NAMES = {c["slug"]: c["name"]["en"] for c in CFG["companions"]}
FROM_DATA = {"checklists": lambda: checklists.render(CHECKLISTS, NAMES), "changes": lambda: changes.render(CHANGES, NAMES)}  # rendered from hub/<name>.json
page_src = lambda name: f"hub/{name}.json" if name in FROM_DATA else f"hub/{name}.html"
SITE_PAGES = {
    "about": ("About Medical Companions: who edits them and how AI makes them",
              "Who runs Medical Companions, how AI researches and writes each cited guide, "
              "what is not yet clinically reviewed, and how to read the labels.", "AboutPage"),
    "privacy": ("Privacy · Medical Companions",
                ("No accounts. The ads free readers see, what" if ads.enabled() else "No accounts or ads. What")
                + " Medical Companions keeps on your device, what it measures with "
                "Vercel and Google Analytics, which cookies are set, and which services see your visit.", "WebPage"),
    "checklists": ("Medical criteria checklists and score calculators, with sources",
                   f"{len(checklists.tools(CHECKLISTS))} interactive criteria checklists and scores, from ADHD and autism to hEDS, MS, Parkinson's and "
                   "TNM staging, each with its criteria year and source.", "CollectionPage"),
    "changes": ("What changed in the guides, with sources · Medical Companions",
                "Dated changes to the Medical Companions guides, newest first: what changed, the page it is on and the published source "
                "behind it. With an Atom feed.", "CollectionPage"),
    "most-read": ("Health topics people read most on Wikipedia · Medical Companions",
                  f"{len(json.loads((ROOT / 'hub' / 'most-read.json').read_text(encoding='utf-8'))['articles'])} health topics ranked by English Wikipedia views over 12 months, with the method, "
                  "the source (Wikimedia, CC0) and what the numbers leave out.", "WebPage"),
}
head = (ROOT / "hub" / "_page-head.html").read_text(encoding="utf-8")
for name, (title, desc, kind) in SITE_PAGES.items():
    page = {"@type": kind, "@id": f"{SITE}/{name}/", "url": f"{SITE}/{name}/", "name": title, "description": desc,
            "inLanguage": "en", "isPartOf": {"@id": f"{SITE}/#site"}, "publisher": {"@id": f"{SITE}/#org"},
            "dateModified": last_modified(page_src(name))}
    if kind == "AboutPage": page["about"] = {"@id": f"{SITE}/#org"}
    if name == "checklists":
        page["mainEntity"] = {"@type": "ItemList", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": t["name"], "url": f"{SITE}/{t['page']}/"} for i, t in enumerate(checklists.tools(CHECKLISTS), 1)]}
    ld = json.dumps({"@context": "https://schema.org", "@graph": [page, ORG] + ([EDITOR] if EDITOR else [])},
                    ensure_ascii=False, separators=(",", ":"))
    h = head
    for k, v in {"%TITLE%": html.escape(title), "%DESC%": html.escape(desc), "%PATH%": name, "%LD%": ld,
                 **{f"%CUR_{n}%": ' aria-current="page"' if n == name else "" for n in SITE_PAGES}}.items():
        h = h.replace(k, v)
    if name == "changes": h = h.replace("<style>", f'<link rel="alternate" type="application/atom+xml" title="What changed · Medical Companions" href="{SITE}/changes/feed.xml">\n<style>', 1)
    body = FROM_DATA[name]() if name in FROM_DATA else \
        ads.choose((ROOT / "hub" / f"{name}.html").read_text(encoding="utf-8"))  # <!--ads:on/off--> blocks
    foot = ('</main>\n<footer><span>Medical Companions · educational only, not medical advice</span>'
            '<span><a href="%SITE%/about/">About</a> · <a href="%SITE%/privacy/">Privacy</a> · <a href="%SITE%/checklists/">Checklists</a> · <a href="%SITE%/changes/">What changed</a> · <a href="%SITE%/most-read/">Most read</a></span>'
            '<span>Built by <a href="https://quentin.software">Quentin.Code</a></span></footer>\n</div>\n</body>\n</html>\n')
    out = i18n.head_icons((h + body + foot).replace("%SITE%", SITE).replace("</head>", i18n.ANALYTICS + ads.verify() + "</head>", 1))
    (ROOT / name).mkdir(exist_ok=True)
    (ROOT / name / "index.html").write_text(out, encoding="utf-8")
    print(f"wrote {name}/index.html")
(ROOT / "changes" / "feed.xml").write_text(changes.feed(CHANGES, NAMES, SITE), encoding="utf-8")

# 3. sitemap and robots: every built page of every companion that may be indexed
def pages(c, lang):
    """The built pages of companion C in LANG: (url, path), first page first."""
    base = ROOT / c["slug"] / i18n.lang_dir(lang)
    found = [(url(c["slug"], lang), base / "index.html")]
    for d in sorted(p for p in base.iterdir() if p.is_dir() and p.name not in {i18n.lang_dir(l) for l in c["langs"]}):
        f = d / "index.html"
        if f.exists() and 'data-root="' in f.read_text(encoding="utf-8"):
            found.append((url(c["slug"], lang) + d.name + "/", f))
    return found

rows = [f"  <url>\n    <loc>{SITE}/</loc>\n    <lastmod>{last_modified('hub')}</lastmod>\n    <priority>1.0</priority>\n  </url>"]
rows += [f"  <url>\n    <loc>{SITE}/{n}/</loc>\n    <lastmod>{last_modified(page_src(n))}</lastmod>\n    <priority>0.5</priority>\n  </url>" for n in SITE_PAGES]
for c in CFG["companions"]:
    mod = last_modified(c["slug"] + "/src")
    for lang in c["langs"]:
        for i, (loc, f) in enumerate(pages(c, lang)):
            if noindex(f): continue
            page = f.read_text(encoding="utf-8")
            alts = "".join(f'\n    <xhtml:link rel="alternate" hreflang="{l}" href="{h}"/>'
                           for l, h in re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', page))
            pri = (0.9 if i == 0 else 0.7) - (0 if lang == "en" else 0.1)
            rows.append(f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{mod}</lastmod>\n    <priority>{pri:.1f}</priority>{alts}\n  </url>")
(ROOT / "sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
    + "\n".join(rows) + "\n</urlset>\n", encoding="utf-8")
# llms.txt (llmstxt.org): a plain index of the guides for AI tools; optional, ignored by Google Search
def _llms():
    out = [f"# {CFG['name']}", "",
           "> Animated, cited study and patient-education guides, one disease each. Researched and written "
           "with AI from published sources (every source checked against PubMed, Europe PMC, Crossref, "
           "ClinicalTrials.gov or the drug label), edited by a named person, and not yet clinically reviewed. "
           "Educational only, not medical advice.", "",
           f"- [About: who is responsible and how the guides are made]({SITE}/about/)",
           f"- [Privacy]({SITE}/privacy/)",
           f"- [Criteria checklists and score calculators: each with its criteria year and source]({SITE}/checklists/)",
           f"- [What changed in the guides: dated changes with sources]({SITE}/changes/) (Atom feed: {SITE}/changes/feed.xml)",
           f"- [Health topics people read most on Wikipedia: method, source and ranking]({SITE}/most-read/)", "", "## Guides", ""]
    for c in CFG["companions"]:
        name = c.get("name", {}).get("en", c["slug"])
        out.append(f"- [{name}]({url(c['slug'])}): sources at {url(c['slug'])}sources/")
        for l in hub_langs(c["slug"]):
            if l != i18n.SOURCE:
                out.append(f"  - {i18n.lang(l)['english']}: {url(c['slug'], l)}")
    return "\n".join(out) + "\n"
(ROOT / "llms.txt").write_text(_llms(), encoding="utf-8")
(ROOT / "robots.txt").write_text(robots.render(SITE), encoding="utf-8")  # the policy: tools/robots.py
# ads.txt (IAB): Google may sell this site's ad space (tools/ads.py); live before any ad shows
if ads.ads_txt(): (ROOT / "ads.txt").write_text(ads.ads_txt(), encoding="utf-8")
else: (ROOT / "ads.txt").unlink(missing_ok=True)
print("ads: " + (f"on, ad unit {ads.slot()}" if ads.enabled() else "dormant (no NEXT_PUBLIC_ADSENSE_SLOT): verification meta and ads.txt only"))
print(f"wrote sitemap.xml ({len(rows)} pages) and robots.txt")

# 4. redirects from the old addresses. GitHub Pages cannot send a real 301, so each
# page carries a canonical link and an immediate meta refresh (which search engines
# treat as a permanent move), plus a script that sends a #module link to that module's page.
REDIR = """<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<title>{moved_title}</title>
<link rel="canonical" href="{to}">
<meta http-equiv="refresh" content="0; url={to}">
<script>var h=location.hash.slice(1);location.replace({to_js}+({mods_js}.indexOf(h)>-1?h+"/":location.hash))</script>
</head>
<body>
<p>{moved_text} <a href="{to}">{to}</a></p>
</body>
</html>
"""
out_root = ROOT / "redirects"
for c in CFG["companions"]:
    if not c.get("old"): continue  # born on this site: no old address to forward from
    stem = c["old"].rstrip("/").rsplit("/", 1)[1]
    d = out_root / stem
    for lang in c["langs"]:
        to = url(c["slug"], lang)
        page = d / i18n.lang_dir(lang) / "index.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        name = html.escape(c["name"].get(lang, c["name"]["en"]))
        s = i18n.Strings(c["slug"], lang)
        page.write_text(REDIR.format(lang=lang, moved_title=s.get("redirect.title").format(name=name),
                                     moved_text=s.get("redirect.text").format(name=name),
                                     to=to, to_js=json.dumps(to),
                                     mods_js=json.dumps([u[len(to):-1] for u, _ in pages(c, lang)[1:]])), encoding="utf-8")
    (d / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    (d / ".nojekyll").write_text("", encoding="utf-8")
    print(f"wrote redirects/{stem}/ -> {url(c['slug'])}")

# 5. no built page may ship an unfilled placeholder (hub/ is the template: /hub/ redirects to /)
left = [str(f.relative_to(ROOT)) for f in ROOT.rglob("*.html")
        if "%SITE%" in f.read_text(encoding="utf-8") and f.relative_to(ROOT).parts[0] not in ("hub", "redirects")
        and "src" not in f.relative_to(ROOT).parts and not f.relative_to(ROOT).parts[0].startswith(".")]
if left:
    sys.exit("unfilled %SITE% in: " + ", ".join(sorted(left)[:20]))

# 6. the text each module's script draws into empty containers, written into its page for
# readers and crawlers without JavaScript (tools/prerender.py; needs Chrome)
if "--no-prerender" in sys.argv[1:]:
    print("prerender: skipped (--no-prerender)")
else:
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "prerender.py")])
    if r.returncode: sys.exit("prerender failed (run with --no-prerender to skip it)")
