#!/usr/bin/env python3
"""Offline checks for hub/changes.json, the /changes/ page and its Atom feed.

    python3 tools/test_changes.py
"""
import copy, pathlib, sys, unittest, xml.etree.ElementTree as ET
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


if __name__ == "__main__":
    unittest.main()
