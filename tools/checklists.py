#!/usr/bin/env python3
"""The body of /checklists/: every interactive criteria checklist and score in the companions,
with the year of the criteria and their published source.

hub/checklists.json lists them: groups of tools, each with its page (<companion>/<module>), name,
what it does, the criteria year, and its sources as {key: link text}, where a key is one in that
companion's src/sources.json, so the link is always the one the companion itself uses. "note" is a
caution shown under the tool, linked by "note_link" to "note_source" (a source key) or "note_page".
tools/build_site.py renders it at build time and stops on any problem check() finds.
"checked" is the day every PMID in the list was last looked up in PubMed (title, and no retraction or
expression of concern); change it only after doing that.
"""
import datetime, html, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "hub" / "checklists.json"
load = lambda: json.loads(SRC.read_text(encoding="utf-8"))
tools = lambda data: [t for g in data["groups"] for t in g["tools"]]
_src = {}


def sources(slug):
    if slug not in _src:
        f = ROOT / slug / "src" / "sources.json"
        _src[slug] = {s["key"]: s for s in json.loads(f.read_text(encoding="utf-8"))} if f.exists() else {}
    return _src[slug]


def module_text(page):
    """The section and script of <companion>/<module>, or "" if there is no such module."""
    slug, mid = page.split("/")
    src = ROOT / slug / "src"
    parts = [p.read_text(encoding="utf-8") for p in sorted((src / "sections").glob(f"*-{mid}.html")) + sorted((src / "js").glob(f"*-{mid}.js"))]
    return "\n".join(parts) if any(f'data-mod="{mid}"' in p for p in parts) else ""


def check(data):
    """What is wrong with DATA, as messages."""
    out, seen = [], set()
    for t in tools(data):
        page = t["page"]; slug = page.split("/")[0]; text = module_text(page)
        if page in seen: out.append(f"{page} is listed twice")
        seen.add(page)
        if not text: out.append(f"{page}: no such module"); continue
        if not re.search(r"<input\b|<select\b|aria-pressed", text): out.append(f"{page}: nothing to fill in")
        if not t["sources"]: out.append(f"{page}: no source")
        for key, label in t["sources"].items():
            s = sources(slug).get(key)
            if not s: out.append(f"{page}: {key} is not in {slug}/src/sources.json"); continue
            who = re.split(r" and |,", label)[0]
            if who not in s["text"] or label[-4:] not in s["text"]: out.append(f"{page}: \"{label}\" does not match {key}")
        if "note_source" in t and t["note_source"] not in sources(slug): out.append(f"{page}: no source {t['note_source']}")
        if "note_page" in t and not module_text(t["note_page"]): out.append(f"{page}: note links to a missing page {t['note_page']}")
    return out


def render(data, names):
    """The page body; NAMES maps a companion's slug to its name."""
    e = html.escape
    day = datetime.date.fromisoformat(data["checked"])
    ref = lambda slug, key, label: f'<a href="{e(sources(slug)[key]["link"])}" rel="external">{e(label)}</a>'
    out = [f"""<h1>Criteria checklists and score calculators</h1>
<p class="lede">{len(tools(data))} interactive pages from the guides, in one place. Each entry gives the year of the criteria it uses and links to where they were published.</p>

<div class="card">
  <p><b>These are teaching tools. They cannot diagnose anyone.</b> They show how a published rule adds up. A real assessment needs a clinician, who also looks for other explanations. No clinician has reviewed these pages yet. If you think someone needs urgent help, call your local emergency number instead of using a score.</p>
</div>

<nav aria-label="Topics on this page"><ul class="jump">""" + "".join(f'<li><a href="#{g["id"]}">{e(g["title"])}</a></li>' for g in data["groups"]) + "</ul></nav>"]
    for g in data["groups"]:
        out.append(f'\n<h2 id="{g["id"]}">{e(g["title"])}</h2>\n<ul class="tools">')
        for t in g["tools"]:
            slug = t["page"].split("/")[0]
            refs = "; ".join(ref(slug, k, v) for k, v in t["sources"].items())
            note = ""
            if "note" in t:
                more = f' {ref(slug, t["note_source"], t["note_link"])}' if "note_source" in t else f' <a href="%SITE%/{t["note_page"]}/">{e(t["note_link"])}</a>' if "note_page" in t else ""
                note = f'<p class="caution">{e(t["note"])}{more}</p>'
            out.append(f'<li><h3><a href="%SITE%/{t["page"]}/">{e(t["name"])}</a></h3><p>{e(t["does"])}</p>'
                       f'<p class="meta"><b>Criteria:</b> {e(t["year"])}. <b>Published in:</b> {refs}. <b>Guide:</b> {e(names[slug])}.</p>{note}</li>')
        out.append("</ul>")
    out.append(f"""
<h2>What is not listed</h2>
<p>The guides hold many other interactive pages: animations, charts that show how often a screening test is wrong, explainers for a single test result, and pages on medicine doses or monitoring. Those stay inside each guide.</p>
<p>Several scales are copyrighted. Their pages show topics and points only and link to the official form.</p>
<p class="updated">The journal articles linked here were checked against their PubMed records on <time datetime="{data["checked"]}">{day.day} {day:%B %Y}</time>. Books and reports outside PubMed were not checked again that day.</p>
""")
    return "\n".join(out)
