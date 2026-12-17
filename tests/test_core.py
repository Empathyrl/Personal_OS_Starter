import json
import os
import re
import sys
import tempfile
import unittest

import _paths
import answers
import core
from manifest import Manifest


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def sample(tmp, mode="new", **over):
    a = answers.default_answers()
    a["about"].update(name="Jordan Rivera", call_me="Jordan")
    a["areas"] = [{"name": "Work", "help": "Plan my week"}, {"name": "Health and fitness", "help": "Gym log"}]
    if mode == "new":
        a["notes"] = {"mode": "new", "path": tmp, "vault_name": "Jordan Vault", "edit_existing": False}
    else:
        v = os.path.join(tmp, "Existing Vault")
        os.makedirs(v, exist_ok=True)
        a["notes"] = {"mode": "existing", "path": v, "vault_name": "", "edit_existing": False}
    a["look"].update(os_name="Jordan OS", accent="#3fbf7f")
    a["build"]["os_dir"] = os.path.join(tmp, "Jordan OS")
    for k, v in over.items():
        a[k].update(v)
    return answers.normalize(a)


def lay(a):
    m = Manifest(os.path.join(a["build"]["os_dir"], "setup", "manifest.json"))
    res = core.lay_down(a, _paths.KIT, m)
    return m, res


class Core(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="oskit core ")

    def test_render_leftover_token_raises(self):
        with self.assertRaises(ValueError):
            core.render("hi {{NAME}} {{NOPE}}", {"NAME": "x"})

    def test_render_json_mode_escapes_strings(self):
        out = core.render('{"n": "{{USER_NAME}}", "s": {{WRITE_SCOPE_JSON}}, "p": {{PORT}}}',
                          {"USER_NAME": 'Jo "JJ" O\'Neil', "WRITE_SCOPE_JSON": '["Work"]', "PORT": 8780}, json_mode=True)
        self.assertEqual(json.loads(out), {"n": 'Jo "JJ" O\'Neil', "s": ["Work"], "p": 8780})

    def test_lay_down_creates_expected_tree(self):
        a = sample(self.tmp)
        lay(a)
        od, vault = a["build"]["os_dir"], answers.vault_dir(a)
        for rel in ("os.json", ".claude/settings.json", "app/server.py", "app/index.html", "hooks/guard.py",
                    "hooks/gate.py", "Start.cmd", "Stop.cmd", "Start.command", "CLAUDE.md",
                    ".claude/skills/ask-notes/SKILL.md", ".claude/skills/save-fix/SKILL.md",
                    ".claude/skills/daily-brief/SKILL.md", ".claude/agents/librarian.md", "tests/test_guard.py",
                    "state/approvals.key"):
            self.assertTrue(os.path.isfile(os.path.join(od, *rel.split("/"))), rel)
        for rel in ("00 Home.md", "Vault Map.md", "Inbox/To Confirm.md", "Inbox/Harness Feedback.md", "raw/README.md"):
            self.assertTrue(os.path.isfile(os.path.join(vault, *rel.split("/"))), rel)
        for d in ("Work", "Health and fitness", "Inbox/Daily"):
            self.assertTrue(os.path.isdir(os.path.join(vault, *d.split("/"))), d)
        cfg = json.loads(read(os.path.join(od, "os.json")))
        self.assertEqual(cfg["vault"], vault.replace("\\", "/"))
        self.assertEqual((cfg["name"], cfg["accent"], cfg["user_name"]), ("Jordan OS", "#3fbf7f", "Jordan"))
        self.assertTrue(os.path.basename(cfg["python"]).lower().startswith("python"))
        self.assertNotIn("pythonw", cfg["python"].lower())
        home = read(os.path.join(vault, "00 Home.md"))
        self.assertIn("Health and fitness", home)

    def test_settings_hooks_point_at_real_files(self):
        a = sample(self.tmp)
        lay(a)
        s = json.loads(read(os.path.join(a["build"]["os_dir"], ".claude", "settings.json")))
        cmds = [h["command"] for ev in s["hooks"].values() for grp in ev for h in grp["hooks"]]
        self.assertEqual(len(cmds), 3)
        for c in cmds:
            parts = re.findall(r'"([^"]+)"', c)
            self.assertEqual(len(parts), 2, c)
            for p in parts:
                self.assertTrue(os.path.isfile(p), p)

    def test_existing_vault_files_untouched(self):
        a = sample(self.tmp, mode="existing")
        vault = answers.vault_dir(a)
        os.makedirs(os.path.join(vault, "Inbox"))
        os.makedirs(os.path.join(vault, "Work"))
        with open(os.path.join(vault, "Inbox", "To Confirm.md"), "w", encoding="utf-8") as f:
            f.write("their list")
        with open(os.path.join(vault, "Work", "Projects.md"), "w", encoding="utf-8") as f:
            f.write("their note")
        m, res = lay(a)
        self.assertEqual(res["vault:Inbox/To Confirm.md"], "kept-vault")
        self.assertEqual(read(os.path.join(vault, "Inbox", "To Confirm.md")), "their list")
        self.assertEqual(read(os.path.join(vault, "Work", "Projects.md")), "their note")

    def test_write_scope_default_for_existing_vault(self):
        a = sample(self.tmp, mode="existing")
        lay(a)
        cfg = json.loads(read(os.path.join(a["build"]["os_dir"], "os.json")))
        self.assertEqual(cfg["write_scope"], ["Work", "Health and fitness", "Inbox", "Log", "raw", "wiki", "outputs"])

    def test_write_scope_all_when_allowed_or_new(self):
        a = sample(self.tmp)
        self.assertEqual(core.values_for(a, _paths.KIT)["WRITE_SCOPE_JSON"], '"all"')
        b = sample(tempfile.mkdtemp(), mode="existing")
        b["notes"]["edit_existing"] = True
        self.assertEqual(core.values_for(b, _paths.KIT)["WRITE_SCOPE_JSON"], '"all"')

    def test_no_leftover_tokens_in_os(self):
        a = sample(self.tmp)
        lay(a)
        for root, _, files in os.walk(a["build"]["os_dir"]):
            for fn in files:
                p = os.path.join(root, fn)
                if fn.endswith((".py", ".md", ".json", ".cmd", ".command", ".html")):
                    self.assertNotRegex(read(p), r"\{\{[A-Z_]+\}\}", p)

    def test_update_respects_a_deleted_starter_note(self):
        import build
        a = sample(self.tmp)
        m, _ = lay(a)
        m.save()
        os.remove(os.path.join(answers.vault_dir(a), "Inbox", "To Confirm.md"))
        m2 = build.manifest_for(a["build"]["os_dir"])  # as Update core does
        res = core.lay_down(a, _paths.KIT, m2)
        m2.save()
        self.assertEqual(res["vault:Inbox/To Confirm.md"], "kept-deleted")
        self.assertFalse(os.path.exists(os.path.join(answers.vault_dir(a), "Inbox", "To Confirm.md")))
        ok, out = build.run_os_tests(a["build"]["os_dir"])
        self.assertTrue(ok, out[-1500:])

    def test_rebuild_keeps_approvals_key_and_is_quiet(self):
        a = sample(self.tmp)
        m, _ = lay(a)
        key = read(os.path.join(a["build"]["os_dir"], "state", "approvals.key"))
        self.assertEqual(len(key.strip()), 32)
        self.assertNotIn("os:state/approvals.key", m.files)
        res = core.lay_down(a, _paths.KIT, m)
        self.assertEqual(read(os.path.join(a["build"]["os_dir"], "state", "approvals.key")), key)
        self.assertTrue(all(v in ("unchanged", "kept-vault") for v in res.values()), res)

    @unittest.skipUnless(sys.platform.startswith("win"), "Windows shortcut")
    def test_make_shortcut_on_given_desktop(self):
        a = sample(self.tmp)
        lay(a)
        desk = tempfile.mkdtemp()
        os.environ["OSKIT_DESKTOP"] = desk
        try:
            path = core.make_shortcut(a, a["build"]["os_dir"])
        finally:
            del os.environ["OSKIT_DESKTOP"]
        self.assertEqual(path, os.path.join(desk, "Jordan OS.lnk"))
        self.assertTrue(os.path.isfile(path))


if __name__ == "__main__":
    unittest.main()
