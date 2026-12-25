#!/usr/bin/env python3
"""Unit tests for tools/ads.py (no build needed): python3 tools/test_ads.py

tools/check_site.py checks the built pages themselves (the tag on every page, the slots
where they belong); this checks the rules those pages are built from.
"""
import pathlib, re, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ads

ON = {"NEXT_PUBLIC_ADSENSE_SLOT": "1234567890"}


class Config(unittest.TestCase):
    def test_publisher_id_defaults_to_the_sites_own(self):
        self.assertEqual(ads.client({}), "ca-pub-6321241627304137")
        self.assertEqual(ads.client({"NEXT_PUBLIC_ADSENSE_CLIENT": " "}), ads.DEFAULT_CLIENT)
        self.assertEqual(ads.client({"NEXT_PUBLIC_ADSENSE_CLIENT": "ca-pub-1111222233334444"}), "ca-pub-1111222233334444")

    def test_malformed_publisher_id_turns_everything_off(self):
        env = {"NEXT_PUBLIC_ADSENSE_CLIENT": "pub-123", **ON}
        self.assertIsNone(ads.client(env))
        self.assertFalse(ads.enabled(env))
        self.assertIsNone(ads.ads_txt(env))
        self.assertEqual(ads.verify(env), "")
        self.assertEqual(ads.slot_html("Advertisement", env), "")

    def test_dormant_until_the_ad_unit_id_is_set(self):
        for v in (None, "", "  ", "abc", "12 34", "ca-pub-1"):
            env = {} if v is None else {"NEXT_PUBLIC_ADSENSE_SLOT": v}
            self.assertFalse(ads.enabled(env), v)
            self.assertEqual(ads.slot_html("Advertisement", env), "", v)
        self.assertTrue(ads.enabled(ON))
        self.assertEqual(ads.slot({"NEXT_PUBLIC_ADSENSE_SLOT": " 42 "}), "42")

    def test_verification_is_live_while_dormant(self):
        self.assertEqual(ads.verify({}), '<meta name="google-adsense-account" content="ca-pub-6321241627304137">\n')
        self.assertEqual(ads.ads_txt({}), "google.com, pub-6321241627304137, DIRECT, f08c47fec0942fa0\n")


class Placement(unittest.TestCase):
    def test_no_slot_on_review_modules_or_noindex_pages(self):
        for mid in ("quiz", "review", "glossary", "sources"):
            self.assertFalse(ads.eligible(mid, True), mid)
        self.assertFalse(ads.eligible("what", False))
        self.assertTrue(ads.eligible("what", True))
        self.assertTrue(ads.eligible("home", True))  # below the units and cards, never on the first screen

    def test_slot_is_labelled_reserved_and_loads_through_the_gate(self):
        h = ads.slot_html("פרסומת", ON)
        self.assertIn('<div class="adslot" data-ad><p>פרסומת</p>', h)
        self.assertIn('data-ad-client="ca-pub-6321241627304137" data-ad-slot="1234567890"', h)
        self.assertIn("min-height:280px", ads.CSS)                        # reserved: no layout shift
        self.assertIn(":has(ins[data-ad-status=unfilled]){display:none}", ads.CSS)  # unfilled collapses
        # the loader is injected by script, after the gate, never as a <script src> in the page
        self.assertNotIn('<script async src=', h)
        self.assertLess(h.index("adsAllowed().then"), h.index("document.createElement('script')"))
        self.assertIn(ads.script_src(ads.DEFAULT_CLIENT), h)
        self.assertIn("location.protocol==='file:'", h)                   # smoke tests and prerender stay offline
        self.assertEqual(len(re.findall(r"function adsAllowed", h)), 1)

    def test_label_is_escaped(self):
        self.assertIn("<p>Ads &amp; more</p>", ads.slot_html("Ads & more", ON))


class Pages(unittest.TestCase):
    TEXT = "a <!--ads:off-->no ads<!--/ads:off--><!--ads:on-->one ad<!--/ads:on--> b\n<!--ads:on--><h2>Ads</h2>\n<!--/ads:on-->c"

    def test_choose_keeps_what_is_true_of_the_build(self):
        self.assertEqual(ads.choose(self.TEXT, {}), "a no ads b\nc")
        self.assertEqual(ads.choose(self.TEXT, ON), "a one ad b\n<h2>Ads</h2>\nc")

    def test_site_pages_have_both_versions(self):
        root = pathlib.Path(__file__).resolve().parent.parent / "hub"
        privacy, about = (root / "privacy.html").read_text(encoding="utf-8"), (root / "about.html").read_text(encoding="utf-8")
        self.assertIn('<h2 id="ads">Advertising</h2>', ads.choose(privacy, ON))
        self.assertNotIn("Advertising", ads.choose(privacy, {}))
        # ads are planned, so neither version promises there are none
        for t in (ads.choose(privacy, {}), ads.choose(about, {})):
            self.assertNotRegex(t, r"(?i)\bno ads\b|no advertising")
        self.assertIn("myadcenter.google.com", ads.choose(privacy, ON))
        self.assertIn("ad-free", ads.choose(about, ON))
        for t in (privacy, about):
            self.assertEqual(t.count("<!--ads:on-->"), t.count("<!--/ads:on-->"))
            self.assertEqual(t.count("<!--ads:off-->"), t.count("<!--/ads:off-->"))

    def test_csp_allows_the_ad_hosts(self):
        vercel = (pathlib.Path(__file__).resolve().parent.parent / "vercel.json").read_text(encoding="utf-8")
        csp = re.search(r'"Content-Security-Policy",\s*"value": "([^"]+)"', vercel).group(1)
        rules = dict((d.split(" ", 1) + [""])[:2] for d in (x.strip() for x in csp.split(";")))
        for directive in ("script-src", "connect-src", "frame-src"):
            for host in ads.CSP_HOSTS:
                self.assertIn(host, rules[directive].split(), f"{directive} lacks {host}")
        self.assertIn("https:", rules["img-src"].split())


if __name__ == "__main__":
    unittest.main(verbosity=1)
