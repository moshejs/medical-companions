#!/usr/bin/env python3
"""Check the companions' wording rules that a script can check (the rest is the editor's job).

    python3 tools/check_wording.py [SLUG ...]        every companion, or the ones named
    python3 tools/check_wording.py --update [SLUG ...]   rewrite <slug>/wording-known.txt

Looks at a companion's parts (src/*.html, src/sections, src/js, src/strings.json, src/<lang>/)
and research passes (research/[A-Z]-*.md) for:

1. a quotation of 12 or more words. Guidelines, labels, abstracts and questionnaires are
   restated in the guide's own words with a citation; a short quoted phrase is fine. Text
   inside JSON-LD and inside tags is not read (it is the guide's own), nor is a research
   pass's source list (titles are titles). In a script or strings.json a string's own
   delimiters are not quotation marks: only marks inside the string count.
2. in the parts (not the research passes, which may say a dose or figure is quoted as
   published): a phrase that says text is copied, "quoted as published", "quoted verbatim",
   "reproduced verbatim", "word for word".

<slug>/wording-known.txt lists what is already there, so the check fails (exit 1) only on
something new: "Q <start of the quotation>" for each known quotation and "P <file> <count>"
for the copy phrases in a file. A line is either backlog (third-party words still to be
restated) or the guide's own words in quotation marks (a line of dialogue, a myth it
corrects); a "#" comment above a line says which. The check also fails when a line no
longer matches anything, so the list only shrinks: run --update after restating a passage.
Adding a line by hand for a new third-party quotation defeats the check; restate it instead.
The file is the companion's own, so two companions never edit the same list.

It cannot see an unquoted sentence copied from a source: that still needs a reader.
"""
import collections, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MIN_WORDS = 12
KEY = 60  # characters of a quotation that identify it in wording-known.txt
PHRASES = re.compile(r"quoted as published|quoted verbatim|reproduced verbatim|word[- ]for[- ]word", re.I)
CODE = re.compile(r"[{};=]|\$\{")  # a string of code, not prose
CURLY = re.compile(r"“([^”\n]+)”|«([^»\n]+)»")


def companions():
    return sorted(f.parent.name for f in ROOT.glob("*/companion.json"))


def files(slug):
    src = ROOT / slug / "src"
    found = [p for pat in ("*.html", "strings.json", "sections/*.html", "js/*.js", "*/*.html", "*/*.json", "*/sections/*.html", "*/js/*.js")
             for p in src.glob(pat)]
    return sorted(set(found)) + sorted((ROOT / slug / "research").glob("[A-Z]-*.md"))


def js_strings(t):
    """(start, delimiter, content) for each string literal in script T; comments are skipped.
    A scanner, not a parser: enough to tell a string's own delimiters from quotation marks
    inside it."""
    i, n = 0, len(t)
    while i < n:
        ch = t[i]
        if t.startswith("//", i) and (i == 0 or t[i - 1] != ":"):
            i = t.find("\n", i); i = n if i == -1 else i
        elif t.startswith("/*", i):
            i = t.find("*/", i); i = n if i == -1 else i + 2
        elif ch in "'\"`":
            j = i + 1
            while j < n and t[j] != ch:
                if t[j] == "\\": j += 1
                elif t[j] == "\n" and ch != "`": break  # not a string after all (an apostrophe in a regex, say)
                j += 1
            if j < n and t[j] == ch: yield i + 1, ch, t[i + 1:j]
            i = j + 1
        else:
            i += 1


def paired(text, mark):
    """(offset, content) between the 1st and 2nd, 3rd and 4th… MARK on each line of TEXT."""
    pos = 0
    for line in text.split("\n"):
        at = [m.start() for m in re.finditer(mark, line)]
        for a, b in zip(at[0::2], at[1::2]):
            yield pos + a, line[a:b].lstrip('\\"')
        pos += len(line) + 1


def quotations(path):
    """(line, text) for each quotation in PATH's running prose."""
    blank = lambda m: re.sub(r"[^\n]", " ", m.group(0))
    t = path.read_text(encoding="utf-8")
    line = lambda pos: t.count("\n", 0, pos) + 1
    found = []
    if path.suffix in (".js", ".json"):
        spans = js_strings(t) if path.suffix == ".js" else [(m.start(1), '"', m.group(1)) for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"', t)]
        for start, delim, s in spans:
            s = re.sub(r"<[^>\n]*>", blank, s)
            found += [(start + m.start(), next(g for g in m.groups() if g)) for m in CURLY.finditer(s)]
            found += [(start + o, q) for o, q in paired(s, r'\\"' if delim == '"' else r'(?<![=\\])"')]
    else:
        if path.suffix == ".html":
            t2 = re.sub(r'<script type="application/ld\+json">.*?</script>', blank, t, flags=re.S)
            t2 = re.sub(r"<[^>]*>", blank, t2)
        else:
            m = re.search(r"^#{1,3} *(?:Sources|References|Source list)\b.*", t, flags=re.M | re.I | re.S)
            t2 = t[:m.start()] + blank(m) if m else t
        found += [(m.start(), next(g for g in m.groups() if g)) for m in CURLY.finditer(t2)]
        found += list(paired(t2, '"'))
    for pos, q in sorted(found):
        q = " ".join(q.split())
        if len(q.split()) >= MIN_WORDS and not CODE.search(q): yield line(pos), q


def scan(slug):
    """Every quotation [(file, line, text)] and the copy-phrase count per file {file: n}."""
    quotes, phrases = [], collections.Counter()
    for path in files(slug):
        rel = str(path.relative_to(ROOT / slug))
        quotes += [(rel, line, q) for line, q in quotations(path)]
        if not rel.startswith("research/"):
            n = len(PHRASES.findall(path.read_text(encoding="utf-8")))
            if n: phrases[rel] = n
    return quotes, phrases


def known(slug):
    """(quotation keys, {file: count}, the file's lines) from <slug>/wording-known.txt."""
    f = ROOT / slug / "wording-known.txt"
    q, p, lines = [], {}, f.read_text(encoding="utf-8").splitlines() if f.exists() else []
    for l in lines:
        if l.startswith("Q "): q.append(l[2:].strip())
        elif l.startswith("P "):
            name, n = l[2:].rsplit(" ", 1); p[name.strip()] = int(n)
    return q, p, lines


def check(slug):
    """The problems of one companion, as lines to print."""
    quotes, phrases = scan(slug)
    kq, kp, _ = known(slug)
    out, used = [], set()
    for rel, line, q in quotes:
        if q[:KEY].strip() in kq: used.add(q[:KEY].strip())
        else: out.append(f'{slug}/{rel}:{line}: new {len(q.split())}-word quotation: "{q[:100]}…"')
    for rel, n in sorted(phrases.items()):
        if n > kp.get(rel, 0): out.append(f"{slug}/{rel}: says text is copied (\"quoted as published\" or similar) {n} time(s), {kp.get(rel, 0)} known")
    stale = [k for k in kq if k not in used] + [f for f, n in kp.items() if phrases.get(f, 0) < n]
    if stale: out.append(f"{slug}/wording-known.txt lists {len(stale)} thing(s) that are gone (good): run tools/check_wording.py --update {slug}")
    return out, len(kq) + sum(kp.values())


def update(slug):
    """Rewrite wording-known.txt from what is there now, keeping the comment above each kept line."""
    quotes, phrases = scan(slug)
    _, _, old = known(slug)
    note = {}; pending = []
    for l in old:
        if l.startswith("#"): pending.append(l)
        else:
            if l.strip() and pending: note[l.split(" ", 1)[0] + " " + (l[2:].rsplit(" ", 1)[0] if l.startswith("P ") else l[2:].strip())] = pending
            pending = []
    lines = []
    for key in dict.fromkeys(q[:KEY].strip() for _, _, q in quotes):
        lines += note.get("Q " + key, []) + ["Q " + key]
    for rel, n in sorted(phrases.items()):
        lines += note.get("P " + rel, []) + [f"P {rel} {n}"]
    f = ROOT / slug / "wording-known.txt"
    if lines:
        head = [l for l in old[:3] if l.startswith("# tools/check_wording.py")] or ["# tools/check_wording.py: what the check already knows about in this companion (see its docstring)."]
        f.write_text("\n".join(head + [l for l in lines if l not in head]) + "\n", encoding="utf-8")
    elif f.exists(): f.unlink()
    return len(lines)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--update"]
    slugs = args or companions()
    for slug in slugs:
        if not (ROOT / slug / "src").is_dir(): sys.exit(f"no companion {slug!r}")
    if "--update" in sys.argv[1:]:
        for slug in slugs: update(slug)
    bad = backlog = 0
    for slug in slugs:
        out, n = check(slug)
        for l in out: print(l)
        bad += len(out); backlog += n
    print(f"check_wording: {len(slugs)} companion(s), {bad} problem(s), {backlog} known (wording-known.txt)")
    if bad:
        print("Restate a new passage in the guide's own words and keep its citation. If the words in quotation marks are "
              "the guide's own, add a \"Q\" line to <slug>/wording-known.txt with a # comment saying so.")
    sys.exit(1 if bad else 0)
