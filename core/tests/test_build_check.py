"""The build left a complete OS: every OS file it wrote is there, os.json is sound, hooks point at real files."""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _osutil  # noqa: E402

ROOT = _osutil.os_root()
MANIFEST = os.path.join(ROOT, "setup", "manifest.json")


class BuildCheck(unittest.TestCase):
    def cfg(self):
        with open(os.path.join(ROOT, "os.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_os_json_is_sound(self):
        c = self.cfg()
        for k in ("name", "user_name", "accent", "theme", "port", "os_dir", "vault", "kit_version", "write_scope",
                  "never_touch", "python"):
            self.assertIn(k, c)
        self.assertTrue(os.path.isdir(c["vault"]), c["vault"])
        self.assertTrue(os.path.isfile(c["python"]), c["python"])

    @unittest.skipUnless(os.path.exists(MANIFEST), "no manifest (not a full build)")
    def test_every_built_file_exists(self):
        with open(MANIFEST, encoding="utf-8") as f:
            files = json.load(f)["files"]
        for key in files:  # the OS's own files only: notes in the vault are the friend's to delete
            root, _, rel = key.partition(":")
            if root == "os":
                self.assertTrue(os.path.isfile(os.path.join(ROOT, *rel.split("/"))), key)

    @unittest.skipUnless(os.path.exists(os.path.join(ROOT, ".claude", "settings.json")), "no settings")
    def test_hooks_point_at_real_files(self):
        with open(os.path.join(ROOT, ".claude", "settings.json"), encoding="utf-8") as f:
            s = json.load(f)
        for event in s["hooks"].values():
            for grp in event:
                for h in grp["hooks"]:
                    for p in re.findall(r'"([^"]+)"', h["command"]):
                        self.assertTrue(os.path.isfile(p), p)


if __name__ == "__main__":
    unittest.main()
