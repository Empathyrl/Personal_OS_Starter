import os
import tempfile
import unittest
from unittest import mock

import _paths
import core
import personal
from manifest import Manifest
from test_core import sample


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


FAKE = os.path.join(_paths.TESTS, "fake_claude.py")


class Personal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="oskit personal ")
        self.a = sample(self.tmp)
        self.od = self.a["build"]["os_dir"]
        self.m = Manifest(os.path.join(self.od, "setup", "manifest.json"))
        core.lay_down(self.a, _paths.KIT, self.m)
        self.env = mock.patch.dict(os.environ, {"OSKIT_CLAUDE": FAKE})
        self.env.start()
        for k in ("OSKIT_FAKE_FAIL", "OSKIT_FAKE_SKIP"):
            os.environ.pop(k, None)

    def tearDown(self):
        self.env.stop()

    def run_it(self):
        lines = []
        return personal.run_personal(self.a, self.od, self.m, lines.append), lines

    def test_expected_files_per_area(self):
        exp = personal.expected_files(self.a)
        self.assertEqual(exp[:2], ["os/CLAUDE.md", "os/claude/skills/daily-brief/SKILL.md"])
        self.assertIn("os/claude/agents/work.md", exp)
        self.assertIn("os/claude/agents/health-and-fitness.md", exp)
        for area in ("Work", "Health and fitness"):
            for note in ("%s Hub.md" % area, "Rules.md", "Getting Started.md"):
                self.assertIn("vault/%s/%s" % (area, note), exp)
        self.assertEqual(len(exp), 2 + 2 + 6)

    def test_prompt_has_marker_and_answers(self):
        p = personal.build_prompt(self.a, "C:/x/staging")
        self.assertTrue(p.startswith("OSKIT-PERSONAL-BUILD"))
        self.assertIn("STAGING_DIR: C:/x/staging", p)
        self.assertIn('"Jordan Rivera"', p)
        self.assertIn("- vault/Work/Rules.md", p)
        self.assertIn("never send messages", p)

    def test_prompt_survives_braces_in_answers(self):
        self.a["about"]["interests"] = "templates like {{TODO}}"
        self.assertIn("{{TODO}}", personal.build_prompt(self.a, "C:/x"))

    def test_run_personal_applies_staging(self):
        res, _ = self.run_it()
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["results"]["os:CLAUDE.md"], "updated")
        self.assertTrue(os.path.isfile(os.path.join(self.od, ".claude", "agents", "work.md")))
        vault = os.path.join(self.tmp, "Jordan Vault")
        self.assertTrue(os.path.isfile(os.path.join(vault, "Work", "Rules.md")))
        self.assertEqual(self.m.files["os:CLAUDE.md"]["layer"], "personal")

    def test_missing_file_reported(self):
        os.environ["OSKIT_FAKE_SKIP"] = "vault/Work/Rules.md"
        res, _ = self.run_it()
        self.assertFalse(res["ok"])
        self.assertEqual(res["missing"], ["vault/Work/Rules.md"])
        self.assertTrue(os.path.isfile(os.path.join(self.od, ".claude", "agents", "work.md")))

    def test_claude_failure_reported_plainly(self):
        os.environ["OSKIT_FAKE_FAIL"] = "1"
        res, _ = self.run_it()
        self.assertFalse(res["ok"])
        self.assertIn("log in", res["error"])

    def test_claude_not_installed(self):
        os.environ["OSKIT_CLAUDE"] = os.path.join(self.tmp, "nope.py")
        res, _ = self.run_it()
        self.assertFalse(res["ok"])
        self.assertIn("isn't installed", res["error"])

    def test_rebuild_keeps_edited_claude_md(self):
        self.run_it()
        with open(os.path.join(self.od, "CLAUDE.md"), "w", encoding="utf-8") as f:
            f.write("my own rulebook")
        res, _ = self.run_it()
        self.assertEqual(res["results"]["os:CLAUDE.md"], "kept-edited")
        self.assertEqual(_read(os.path.join(self.od, "CLAUDE.md")), "my own rulebook")
        self.assertTrue(os.path.isfile(os.path.join(self.od, "CLAUDE.new.md")))

    def test_only_expected_files_are_applied(self):
        staging = os.path.join(self.tmp, "stage")
        for rel in ("os/CLAUDE.md", "os/app/server.py"):
            p = os.path.join(staging, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write("x")
        res = personal.apply_staging(self.a, staging, self.m, ["os/CLAUDE.md"])
        self.assertEqual(list(res), ["os:CLAUDE.md"])
        self.assertNotEqual(_read(os.path.join(self.od, "app", "server.py")), "x")


if __name__ == "__main__":
    unittest.main()
