import hashlib
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

import _paths
import answers
import build
from test_core import sample


def read(path, mode="r"):
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        return f.read()


FAKE = os.path.join(_paths.TESTS, "fake_claude.py")


def tree_hash(folder):
    h = {}
    for root, _, files in os.walk(folder):
        for fn in files:
            p = os.path.join(root, fn)
            with open(p, "rb") as f:
                h[os.path.relpath(p, folder)] = hashlib.sha256(f.read()).hexdigest()
    return h


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="oskit e2e ")
        self.env = mock.patch.dict(os.environ, {"OSKIT_CLAUDE": FAKE, "OSKIT_NO_SHORTCUT": "1", "OSKIT_NO_OPEN": "1",
                                                "OSKIT_HOME": self.tmp})
        self.env.start()
        for k in ("OSKIT_FAKE_FAIL", "OSKIT_FAKE_SKIP"):
            os.environ.pop(k, None)
        self.lines = []

    def tearDown(self):
        self.env.stop()

    def progress(self, step, state, line):
        self.lines.append((step, state, line))

    def go(self, a, **kw):
        return build.run_build(a, _paths.KIT, self.progress, **kw)

    def test_full_build_with_fake_claude(self):
        a = sample(self.tmp)
        r = self.go(a)
        self.assertTrue(r["ok"], self.lines[-15:])
        self.assertEqual(r["steps"], {"core": "ok", "personal": "ok", "tests": "ok", "report": "ok"})
        od = a["build"]["os_dir"]
        self.assertTrue(os.path.isfile(os.path.join(od, "BUILD-REPORT.md")))
        self.assertEqual(answers.load(os.path.join(od, "setup", "answers.json")), a)
        for rel in ("setup/wizard/server.py", "setup/build/build.py", "setup/core/app/server.py", "setup/VERSION",
                    "setup/manifest.json"):
            self.assertTrue(os.path.isfile(os.path.join(od, *rel.split("/"))), rel)
        self.assertFalse(os.path.exists(os.path.join(od, "setup", "tests")))

    def test_build_into_path_with_spaces_and_apostrophe(self):
        a = sample(self.tmp)
        a["build"]["os_dir"] = os.path.join(self.tmp, "Jo O'Neil Test OS")
        a["notes"]["vault_name"] = "My Vault (test)"
        a = answers.normalize(a)
        r = self.go(a)
        self.assertTrue(r["ok"], self.lines[-15:])
        self.assertTrue(os.path.isdir(os.path.join(self.tmp, "My Vault (test)", "Work")))
        tests_lines = " ".join(l for s, _, l in self.lines if s == "tests")
        self.assertRegex(tests_lines, r"Ran \d+ tests")

    def test_invalid_answers_stop_before_anything_is_written(self):
        a = sample(self.tmp)
        a["about"]["name"] = ""
        r = self.go(a)
        self.assertFalse(r["ok"])
        self.assertEqual(r["steps"]["core"], "failed")
        self.assertFalse(os.path.exists(a["build"]["os_dir"]))

    def test_personal_step_failure_leaves_core_and_finish_resumes(self):
        a = sample(self.tmp)
        os.environ["OSKIT_FAKE_FAIL"] = "1"
        r = self.go(a)
        self.assertFalse(r["ok"])
        self.assertEqual(r["steps"]["personal"], "failed")
        self.assertEqual(r["steps"]["core"], "ok")
        od = a["build"]["os_dir"]
        self.assertTrue(os.path.isfile(os.path.join(od, "app", "server.py")))
        report = read(os.path.join(od, "BUILD-REPORT.md"))
        self.assertIn("Finish build", report)
        self.assertIn("log in", report)
        del os.environ["OSKIT_FAKE_FAIL"]
        r2 = build.finish(od, self.progress)
        self.assertTrue(r2["ok"], self.lines[-15:])
        self.assertEqual(r2["steps"]["core"], "skipped")
        self.assertTrue(os.path.isfile(os.path.join(od, ".claude", "agents", "work.md")))

    def test_rebuild_after_edits_keeps_files(self):
        a = sample(self.tmp)
        self.go(a)
        od, vault = a["build"]["os_dir"], answers.vault_dir(a)
        with open(os.path.join(od, "CLAUDE.md"), "w", encoding="utf-8") as f:
            f.write("my rulebook")
        with open(os.path.join(vault, "Work", "Rules.md"), "w", encoding="utf-8") as f:
            f.write("my rules")
        r = self.go(a)
        self.assertTrue(r["ok"], self.lines[-15:])
        self.assertEqual(read(os.path.join(od, "CLAUDE.md")), "my rulebook")
        self.assertEqual(read(os.path.join(vault, "Work", "Rules.md")), "my rules")
        self.assertTrue(os.path.isfile(os.path.join(od, "CLAUDE.new.md")))
        self.assertIn("CLAUDE.new.md", read(os.path.join(od, "BUILD-REPORT.md")))

    def test_update_core_leaves_personal_and_vault(self):
        a = sample(self.tmp)
        self.go(a)
        od, vault = a["build"]["os_dir"], answers.vault_dir(a)
        newkit = os.path.join(self.tmp, "kit2")
        shutil.copytree(_paths.KIT, newkit, ignore=shutil.ignore_patterns("__pycache__", "dist", "answers.json"))
        with open(os.path.join(newkit, "VERSION"), "w") as f:
            f.write("1.0.1\n")
        with open(os.path.join(newkit, "core", "app", "index.html"), "a", encoding="utf-8") as f:
            f.write("<!-- v1.0.1 -->\n")
        claude_md = read(os.path.join(od, "CLAUDE.md"), "rb")
        before = tree_hash(vault)
        r = build.update_core(od, newkit, self.progress)
        self.assertTrue(r["ok"], self.lines[-15:])
        self.assertIn("v1.0.1", read(os.path.join(od, "app", "index.html")))
        self.assertEqual(json.loads(read(os.path.join(od, "setup", "manifest.json")))["kit_version"], "1.0.1")
        self.assertEqual(read(os.path.join(od, "setup", "VERSION")).strip(), "1.0.1")
        self.assertEqual(read(os.path.join(od, "CLAUDE.md"), "rb"), claude_md)
        self.assertEqual(tree_hash(vault), before)

    def test_find_existing(self):
        a = sample(self.tmp)
        self.go(a)
        self.assertEqual([os.path.normcase(p) for p in build.find_existing()], [os.path.normcase(a["build"]["os_dir"])])

    def test_preview_lists_agents_and_rules(self):
        p = build.plan_preview(sample(self.tmp))
        self.assertEqual(p["agents"], ["work", "health-and-fitness"])
        self.assertIn("Never send messages.", p["rules"])
        self.assertIn("Work", p["folders"])
        self.assertEqual(p["write_scope"], "all")


if __name__ == "__main__":
    unittest.main()
