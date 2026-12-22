#!/usr/bin/env python3
"""Offline checks for hub/changes.json, the /changes/ page and its Atom feed.

    python3 tools/test_changes.py
"""
import copy, datetime, pathlib, sys, unittest, xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import changes as ch, i18n

ATOM = "{http://www.w3.org/2005/Atom}"


class Changes(unittest.TestCase):
    data = ch.load()
    names = {c["slug"]: c["name"]["en"] for c in i18n.CFG["companions"]}

    def test_every_entry_matches_its_note_page_and_source(self):
        self.assertEqual(ch.check(self.data), [])

    def test_check_finds_a_wrong_page_source_label_and_link(self):
        for change in ({"pages": ["adhd/nosuch"]}, {"sources": {"NoSuchKey": "Nobody et al., 2026"}}, {"sources": {}},
                       {"superseded_by": "nosuch"}, {"id": self.data["updates"][1]["entries"][0]["id"]}):
            bad = copy.deepcopy(self.data)
            bad["updates"][0]["entries"][0].update(change)
            self.assertTrue(ch.check(bad), change)
        bad = copy.deepcopy(self.data)
        entry = next(e for _, e in ch.entries(bad) if any(" et al." in v for v in e["sources"].values()))
        entry["sources"] = {k: "Nobody et al., 1999" for k in entry["sources"]}
        self.assertTrue(ch.check(bad))
        bad = copy.deepcopy(self.data); bad["updates"].reverse()
        self.assertIn("updates are not newest first", ch.check(bad))

    def test_check_names_a_missing_date_source_or_page(self):
        first, future = (lambda d: d["updates"][0]["entries"][0]), (datetime.date.today() + datetime.timedelta(days=30)).isoformat()
        def put(target, key, value):
            target.pop(key, None)
            if value is not None: target[key] = value
        cases = [("update", k, v, k) for k in ("merged", "note") for v in (None, "", "2026-13-40", "20261221", "21 December 2026", future)]
        cases += [("update", "pr", v, "pr") for v in (None, "65")] + [("update", "entries", v, "no entries") for v in (None, [])]
        cases += [("entry", "pages", v, "pages") for v in (None, [], "adhd/frontiers", ["adhd"])]
        cases += [("entry", "sources", v, "no source") for v in (None, {}, {"NCT05428033": ""})]
        cases += [("entry", k, v, f'no "{k}"') for k in ("id", "title", "text") for v in (None, " ")]
        cases += [("entry", "corrected", v, "corrected") for v in ({}, {"date": "2026-12-22"}, {"date": "2026-01-01", "text": "Early."}, {"text": "Undated."})]
        for where, key, value, says in cases:
            bad = copy.deepcopy(self.data)
            put(bad["updates"][0] if where == "update" else first(bad), key, value)
            with self.subTest(field=key, value=value): self.assertTrue(any(says in m for m in ch.check(bad)), ch.check(bad))

    def test_a_corrected_entry_says_so_and_moves_its_feed_date(self):
        fixed = [e for _, e in ch.entries(self.data) if "corrected" in e]
        self.assertTrue(fixed)
        page, feed = ch.render(self.data, self.names), ch.feed(self.data, self.names, "https://example.org")
        self.assertEqual(page.count("Entry corrected on"), len(fixed)); self.assertEqual(feed.count("Entry corrected on"), len(fixed))
        for i in ET.fromstring(feed).findall(ATOM + "entry"):
            e = next((e for e in fixed if i.findtext(ATOM + "id").endswith("#" + e["id"])), None)
            if e: self.assertEqual(i.findtext(ATOM + "updated"), e["corrected"]["date"] + "T00:00:00Z")

    def test_page_shows_each_entry_once_with_its_source(self):
        page = ch.render(self.data, self.names)
        for _, e in ch.entries(self.data): self.assertEqual(page.count(f'<li id="{e["id"]}">'), 1, e["id"])
        self.assertIn("No clinician has reviewed these pages yet", page)
        self.assertIn("not medical advice", page)

    def test_an_overtaken_entry_says_so_on_the_page_and_in_the_feed(self):
        old = [e for _, e in ch.entries(self.data) if "superseded_by" in e]
        self.assertTrue(old)
        self.assertEqual(ch.render(self.data, self.names).count("Overtaken on"), len(old))
        self.assertEqual(ch.feed(self.data, self.names, "https://example.org").count("Overtaken by a later change"), len(old))

    def test_feed_is_valid_atom_with_unique_ids(self):
        root = ET.fromstring(ch.feed(self.data, self.names, "https://example.org"))
        items = root.findall(ATOM + "entry"); ids = [i.findtext(ATOM + "id") for i in items]
        self.assertEqual(len(items), len(ch.entries(self.data)))
        self.assertEqual(len(ids), len(set(ids)))
        for i in items:
            for tag in ("title", "updated", "summary"): self.assertTrue(i.findtext(ATOM + tag), tag)
            self.assertIn("Source: ", i.findtext(ATOM + "summary"))
        when = lambda node, tag: datetime.datetime.strptime(node.findtext(ATOM + tag), "%Y-%m-%dT%H:%M:%SZ")
        for i in items: self.assertLessEqual(when(i, "published"), when(i, "updated"))
        self.assertEqual(when(root, "updated"), max(when(i, "updated") for i in items))
        links = {l.get("rel"): l.get("href") for l in root.findall(ATOM + "link")}
        self.assertEqual(links, {"self": "https://example.org/changes/feed.xml", "alternate": "https://example.org/changes/"})


if __name__ == "__main__":
    unittest.main()
