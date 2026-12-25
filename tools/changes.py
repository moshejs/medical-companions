#!/usr/bin/env python3
"""The body of /changes/ and its Atom feed: what each merged research update changed, by guide.

hub/changes.json lists the updates, newest first. Each has the date of its research notes
(<companion>/research/U-<note>.md), the pull request that carried them ("pr") and the day it was
merged ("merged"), and its entries: a stable id, the pages changed (<companion>/<module>, the first
one is linked from the title), a title, one or two plain sentences, and its sources as
{key: link text}, where a key is one in that companion's src/sources.json.
"superseded_by" names the later entry that overtook this one. "corrected" ({"date", "text"} and, if the entry's
own sources do not show it, "source": {link text: address}) says what was wrong with the entry itself; the page shows it and the feed carries its date. README.md, "What changed",
is the guide to adding entries.

An entry says only what its research note says. Findings that were recorded but not added to the
site, and changes to wording alone, are left out. check() ties every source to the note and to a
page that cites it; tools/build_site.py stops on any problem it finds.
"""
import datetime, html, json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from checklists import module_text, sources

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "hub" / "changes.json"
REPO = "https://github.com/moshejs/medical-companions"
load = lambda: json.loads(SRC.read_text(encoding="utf-8"))
entries = lambda data: [(u, e) for u in data["updates"] for e in u["entries"]]
slug_of = lambda entry: entry["pages"][0].split("/")[0]


def findings(slug, note):
    """The Findings section of a research note, or "" if there is no such note."""
    f = ROOT / slug / "research" / f"U-{note}.md"
    m = re.search(r"^## Findings\n(.*?)(?=^## |\Z)", f.read_text(encoding="utf-8"), re.S | re.M) if f.exists() else None
    return m.group(1) if m else ""


def link(source):
    """Where a source can be read: its own link, or the public record its text names."""
    if source.get("link"): return source["link"]
    text = source["text"]
    if m := re.search(r"NCT\d{8}", text) if "ClinicalTrials.gov" in text else None: return f"https://clinicaltrials.gov/study/{m.group(0)}"
    if m := re.search(r"set[ _]id ([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})", text): return f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={m.group(1)}"
    if m := re.search(r"PMA (P\d{6})", text): return f"https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpma/pma.cfm?id={m.group(1)}"
    return ""


def _bad_day(value):
    """What is wrong with VALUE as the date of a change, or ""."""
    try: day = datetime.date.fromisoformat(value)
    except (TypeError, ValueError): return f"{value!r} is not a YYYY-MM-DD date"
    if day.isoformat() != value: return f"{value!r} is not a YYYY-MM-DD date"
    return f"{value} is in the future" if day > datetime.date.today() + datetime.timedelta(days=1) else ""


def shape(data):
    """Fields that are missing, empty or of the wrong kind, as messages. The other checks need these right."""
    out = []
    for n, u in enumerate(data["updates"], 1):
        where = f"update {n} ({u.get('note') or 'no note date'})"
        for k in ("note", "merged"):
            if bad := _bad_day(u.get(k)): out.append(f'{where}: "{k}": {bad}')
        if type(u.get("pr")) is not int: out.append(f'{where}: "pr" is not a pull request number')
        if not u.get("entries"): out.append(f"{where}: no entries")
        for m, e in enumerate(u.get("entries") or [], 1):
            i = e.get("id") or f"{where}, entry {m}"
            for k in ("id", "title", "text"):
                if not isinstance(e.get(k), str) or not e[k].strip(): out.append(f'{i}: no "{k}"')
            pages, refs = e.get("pages"), e.get("sources")
            if not isinstance(pages, list) or not pages or not all(isinstance(p, str) and re.fullmatch(r"[a-z0-9-]+/[a-z0-9-]+", p) for p in pages):
                out.append(f'{i}: "pages" does not list the affected pages as <companion>/<module>')
            if not isinstance(refs, dict) or not refs or not all(isinstance(v, str) and v.strip() for v in refs.values()): out.append(f"{i}: no source, or a source without link text")
            if "corrected" in e:
                c = e["corrected"] if isinstance(e["corrected"], dict) else {}
                if bad := _bad_day(c.get("date")): out.append(f"{i}: corrected: {bad}")
                elif not _bad_day(u.get("merged")) and c["date"] < u["merged"]: out.append(f"{i}: corrected before it was merged")
                if not isinstance(c.get("text"), str) or not c["text"].strip(): out.append(f"{i}: corrected without saying what was wrong")
                if not all(str(url).startswith("https://") for url in c.get("source", {}).values()): out.append(f"{i}: corrected: a source without an https address")
    return out


def check(data):
    """What is wrong with DATA, as messages."""
    if out := shape(data): return out
    ids = [e["id"] for _, e in entries(data)]
    merged = [u["merged"] for u in data["updates"]]
    if merged != sorted(merged, reverse=True): out.append("updates are not newest first")
    for i in sorted({i for i in ids if ids.count(i) > 1}): out.append(f"{i}: id used twice")
    for u, e in entries(data):
        i, slug = e["id"], slug_of(e)
        if u["merged"] < u["note"]: out.append(f"{i}: merged before its note was written")
        if not i.startswith(f"{slug}-{u['note']}"): out.append(f"{i}: id does not start with its guide and note date")
        note, texts = findings(slug, u["note"]), {p: module_text(p) for p in e["pages"]}
        if not note: out.append(f"{i}: no findings in {slug}/research/U-{u['note']}.md")
        for p, text in texts.items():
            if p.split("/")[0] != slug: out.append(f"{i}: {p} is another guide's page")
            if not text: out.append(f"{i}: no such module {p}")
            elif not any(k in text for k in e["sources"]): out.append(f"{i}: {p} cites none of its sources")
        for k, label in e["sources"].items():
            s = sources(slug).get(k)
            if not s: out.append(f"{i}: {k} is not in {slug}/src/sources.json"); continue
            if k not in note: out.append(f"{i}: {k} is not in the note")
            if not any(k in t for t in texts.values()): out.append(f"{i}: no page listed cites {k}")
            if not link(s): out.append(f"{i}: {k} has no address to link to")
            m = re.match(r"(.+?)(?: et al\.)?, (\d{4})(?: \(.+\))?$", label)
            if " et al." in label and not (m and s["text"].startswith(m.group(1)) and m.group(2) in s["text"]): out.append(f'{i}: "{label}" does not match {k}')
        if "superseded_by" in e and e["superseded_by"] not in ids: out.append(f"{i}: superseded by a missing entry")
    return out


def changed(update, entry):
    """The day ENTRY last changed: when it was corrected, else when it was merged."""
    return entry.get("corrected", {}).get("date", update["merged"])


def _day(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def by_date(data):
    """[(merge date, [(update, entry), ...])], newest first."""
    out = {}
    for u, e in entries(data): out.setdefault(u["merged"], []).append((u, e))
    return list(out.items())



def render(data, names):
    """The page body; NAMES maps a companion's slug to its name."""
    e_ = html.escape
    alls = entries(data); by_id = {e["id"]: (u, e) for u, e in alls}
    latest = {}
    for u, e in alls: latest.setdefault(slug_of(e), (u, e))
    out = [f"""<h1>What changed in the guides</h1>
<p class="lede">{len(alls)} changes to {len(latest)} guides since {_day(data["updates"][-1]["merged"])}, newest first. Each entry says what changed, which page it is on and the source behind it.</p>

<div class="card">
  <p><b>Educational only, not medical advice.</b> AI agents find and write these updates from published sources. No clinician has reviewed these pages yet. An entry here is not a reason to start, stop or change a treatment. Talk to your own clinician first.</p>
</div>

<p>To follow along, add the <a href="%SITE%/changes/feed.xml">Atom feed</a> to a feed reader.</p>

<h2 id="guides">Latest change in each guide</h2>
<ul class="jump">""" + "".join(f'<li><a href="#{e["id"]}">{e_(names[s])}: {_day(u["merged"])}</a></li>' for s, (u, e) in sorted(latest.items(), key=lambda x: names[x[0]].lower())) + "</ul>"]
    for day, group in by_date(data):
        out.append(f'\n<h2 id="d-{day}"><time datetime="{day}">{_day(day)}</time></h2>\n<ul class="tools">')
        for u, e in sorted(group, key=lambda x: names[slug_of(x[1])].lower()):
            slug = slug_of(e)
            refs = "; ".join(f'<a href="{e_(link(sources(slug)[k]))}" rel="external">{e_(v)}</a>' for k, v in e["sources"].items())
            also = ", ".join(f'<a href="%SITE%/{p}/">{e_(p.split("/")[1])}</a>' for p in e["pages"][1:])
            also = f" <b>Also on:</b> {also}." if also else ""
            later = ""
            if "superseded_by" in e:
                lu, le = by_id[e["superseded_by"]]
                later = f'<p class="caution">Overtaken on {_day(lu["merged"])}: <a href="#{le["id"]}">{e_(le["title"])}</a>.</p>'
            if "corrected" in e:
                proof = "".join(f' <a href="{e_(url)}" rel="external">{e_(t)}</a>.' for t, url in e["corrected"].get("source", {}).items())
                later = f'<p class="caution">Entry corrected on {_day(e["corrected"]["date"])}: {e_(e["corrected"]["text"])}{proof}</p>' + later
            out.append(f'<li id="{e["id"]}"><h3><a href="%SITE%/{e["pages"][0]}/">{e_(names[slug])}: {e_(e["title"])}</a></h3><p>{e_(e["text"])}</p>'
                       f'<p class="meta"><b>Source:</b> {refs}.{also} <b>Update:</b> <a href="{REPO}/pull/{u["pr"]}" rel="external">#{u["pr"]}</a>.</p>{later}</li>')
        out.append("</ul>")
    out.append("""
<h2>What is not listed</h2>
<p>This list starts with the first dated research update. It leaves out papers that were read but not added to a guide, small wording fixes and design changes. A date is the day the change was merged into the site, not the day the source was published.</p>
""")
    return "\n".join(out)


def feed(data, names, site):
    """The Atom feed (RFC 4287)."""
    e_ = lambda s: html.escape(s, quote=True)
    stamp = lambda day: f"{day}T00:00:00Z"
    out = ['<?xml version="1.0" encoding="utf-8"?>', '<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="en">',
           "  <title>What changed · Medical Companions</title>",
           "  <subtitle>Changes to the guides, each with its source. Educational only, not medical advice. No clinician has reviewed these pages yet.</subtitle>",
           f"  <id>{site}/changes/</id>", f'  <link rel="self" type="application/atom+xml" href="{site}/changes/feed.xml"/>',
           f'  <link rel="alternate" type="text/html" href="{site}/changes/"/>',
           f"  <updated>{stamp(max(changed(u, e) for u, e in entries(data)))}</updated>", f"  <author><name>Medical Companions</name><uri>{site}/</uri></author>"]
    by_id = {e["id"]: e for _, e in entries(data)}
    for u, e in entries(data):
        slug = slug_of(e)
        refs = "; ".join(f"{v}: {link(sources(slug)[k])}" for k, v in e["sources"].items())
        later = f" Overtaken by a later change: {by_id[e['superseded_by']]['title']}." if "superseded_by" in e else ""
        if "corrected" in e: later += f" Entry corrected on {_day(e['corrected']['date'])}: {e['corrected']['text']}" + "".join(f" {t}: {url}" for t, url in e['corrected'].get('source', {}).items())
        out.append(f"""  <entry>
    <title>{e_(names[slug])}: {e_(e["title"])}</title>
    <id>{site}/changes/#{e["id"]}</id>
    <link rel="alternate" type="text/html" href="{site}/{e["pages"][0]}/"/>
    <published>{stamp(u["merged"])}</published>
    <updated>{stamp(changed(u, e))}</updated>
    <category term="{slug}" label="{e_(names[slug])}"/>
    <summary>{e_(e["text"] + later)} Source: {e_(refs)}</summary>
  </entry>""")
    return "\n".join(out) + "\n</feed>\n"
