import os
import re
import tempfile
import unittest
from unittest import mock

import _paths
import prereqs


class Prereqs(unittest.TestCase):
    def test_every_entry_has_https_url_and_why(self):
        ids = [p["id"] for p in prereqs.PREREQS]
        self.assertEqual(ids, ["claude_plan", "claude", "git", "python", "obsidian", "syncthing"])
        for p in prereqs.PREREQS:
            self.assertTrue(p["url"].startswith("https://"), p)
            self.assertTrue(p["why"], p)
        self.assertEqual({p["id"]: p["url"] for p in prereqs.PREREQS}["obsidian"], "https://obsidian.md/download")

    def test_platform_filter(self):
        with mock.patch.object(prereqs.sys, "platform", "win32"):
            self.assertIn("git", [p["id"] for p in prereqs.status()])
        with mock.patch.object(prereqs.sys, "platform", "darwin"):
            self.assertNotIn("git", [p["id"] for p in prereqs.status()])

    def test_claude_plan_found_is_none(self):
        st = {p["id"]: p for p in prereqs.status()}
        self.assertIsNone(st["claude_plan"]["found"])
        self.assertTrue(st["python"]["found"])

    def test_find_claude_respects_env(self):
        fd, path = tempfile.mkstemp(suffix=".py")
        os.close(fd)
        with mock.patch.dict(os.environ, {"OSKIT_CLAUDE": path}):
            self.assertEqual(prereqs.find("claude"), path)

    def test_every_program_the_code_calls_is_listed(self):
        allowed = {p["id"] for p in prereqs.PREREQS} | prereqs.BUILT_IN
        finder = os.path.normcase(os.path.join(_paths.KIT, "core", "app", "find.py"))
        for root, dirs, files in os.walk(_paths.KIT):
            dirs[:] = [d for d in dirs if d not in ("tests", "__pycache__", "dist")]
            for fn in files:
                if not fn.endswith(".py"):
                    continue
                path = os.path.join(root, fn)
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
                for pid in re.findall(r'\bfind\("(\w+)"\)', text):
                    self.assertIn(pid, allowed, "%s looks up %r, which isn't on the checklist" % (path, pid))
                if os.path.normcase(path) != finder:
                    self.assertNotIn("shutil.which(", text, "%s looks up a program outside find.py" % path)


if __name__ == "__main__":
    unittest.main()
