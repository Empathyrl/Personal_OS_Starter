import os
import re
import unittest

import _paths
import mdlite
import prereqs

GUIDE = os.path.join(_paths.KIT, "guide", "How It Works.md")
SECTIONS = ["What this is", "How " + "Sky" + "lerOS works", "The pieces", "What your kit builds", "Before you start",
            "Your first day", "Add-ons for later", "Questions"]


def guide():
    with open(GUIDE, encoding="utf-8") as f:
        return f.read()


class Guide(unittest.TestCase):
    def test_guide_has_sections_in_order(self):
        self.assertEqual(re.findall(r"^## (.+)$", guide(), re.M), SECTIONS)

    def test_guide_lists_every_prereq_url(self):
        g = guide()
        for p in prereqs.PREREQS:
            self.assertIn(p["url"], g, p["id"])

    def test_pieces_are_all_explained(self):
        g = guide()
        for piece in ("notes vault", "CLAUDE.md", "Skills", "Helper agents", "secrets guard", "Approvals",
                      "dashboard", "feedback loop"):
            self.assertIn(piece.lower(), g.lower(), piece)

    def test_guide_says_mac_is_untested_and_no_cost_numbers(self):
        g = guide()
        self.assertIn("untested", g)
        self.assertNotRegex(g, r"\$\d")

    def test_mdlite_basics(self):
        html = mdlite.to_html("# Title\n\nSome **bold** and `code` and [a link](https://example.com).\n\n"
                              "- one\n- two\n\n1. first\n2. second\n\n| A | B |\n|---|---|\n| x | y |\n\n"
                              "Text with <script>alert(1)</script>\n\n```\nraw <b>\n```\n", "T")
        self.assertIn("<h1>Title</h1>", html)
        self.assertIn("<b>bold</b>", html)
        self.assertIn("<code>code</code>", html)
        self.assertIn('<a href="https://example.com"', html)
        self.assertIn("<li>one</li>", html)
        self.assertIn("<ol>", html)
        self.assertIn("<td>x</td>", html)
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("raw &lt;b&gt;", html)
        self.assertIn("<title>T</title>", html)

    def test_mdlite_blocks_unsafe_links(self):
        html = mdlite.to_html("[x](javascript:alert(1))", "T")
        self.assertNotIn("javascript:", html)

    def test_mdlite_passes_svg_block(self):
        html = mdlite.to_html('<svg viewBox="0 0 10 10"><rect width="5" height="5"/></svg>\n\nafter', "T")
        self.assertIn('<svg viewBox="0 0 10 10">', html)

    def test_owner_name_only_in_guide(self):
        name = "Sky" + "ler"
        for root, dirs, files in os.walk(_paths.KIT):
            dirs[:] = [d for d in dirs if d not in ("guide", "__pycache__", "dist", "logs")]
            for fn in files:
                if fn.endswith((".py", ".md", ".html", ".txt", ".json", ".cmd", ".command", ".tmpl")):
                    p = os.path.join(root, fn)
                    with open(p, encoding="utf-8") as f:
                        self.assertNotIn(name, f.read(), p)


if __name__ == "__main__":
    unittest.main()
