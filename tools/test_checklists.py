#!/usr/bin/env python3
"""Offline checks for hub/checklists.json and the /checklists/ page it renders to.

    python3 tools/test_checklists.py
"""
import copy, pathlib, re, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import checklists as cl, i18n


class Checklists(unittest.TestCase):
    data = cl.load()
    names = {c["slug"]: c["name"]["en"] for c in i18n.CFG["companions"]}

    def test_every_entry_has_a_module_and_a_matching_source(self):
        self.assertEqual(cl.check(self.data), [])

    def test_check_finds_a_wrong_module_source_and_label(self):
        for change in ({"page": "adhd/nosuch"}, {"sources": {"NoSuchKey": "Nobody, 2020"}},
                       {"sources": {"APA2022DSM": "American Psychiatric Association, 1994"}}):
            bad = copy.deepcopy(self.data)
            bad["groups"][0]["tools"][0].update(change)
            self.assertTrue(cl.check(bad), change)

    def test_page_lists_each_tool_once_with_an_outside_source(self):
        page = cl.render(self.data, self.names)
        for t in cl.tools(self.data):
            self.assertEqual(page.count(f'<h3><a href="%SITE%/{t["page"]}/">'), 1, t["page"])
        for item in re.findall(r"<li><h3>.*?</li>", page): self.assertIn('rel="external"', item)
        self.assertIn("cannot diagnose anyone", page)


if __name__ == "__main__":
    unittest.main()
