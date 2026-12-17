"""The safety hooks exactly as Claude Code runs them: the command strings in .claude/settings.json, through a shell,
in a folder with a space, an apostrophe and non-ASCII letters. They must block, and fail closed when broken."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import _paths
import find
from test_core import lay, sample

SECRET = "my SSN is 123-45-6789"


def shells():
    out = [("cmd", lambda c: c, True)] if os.name == "nt" else []
    git = find.find("git")
    bash = os.path.join(os.path.dirname(os.path.dirname(git)), "bin", "bash.exe") if git else shutil.which("bash")
    if bash and os.path.isfile(bash):
        out.append(("bash", lambda c, b=bash: [b, "-c", c], False))
    return out


class HookCommands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = os.path.join(tempfile.mkdtemp(), "Jo O'Neil Ünïcode")
        os.makedirs(cls.tmp)
        cls.a = sample(cls.tmp)
        lay(cls.a)
        cls.od = cls.a["build"]["os_dir"]
        with open(os.path.join(cls.od, ".claude", "settings.json"), encoding="utf-8") as f:
            pre = json.load(f)["hooks"]["PreToolUse"]
        cls.cmd = {h["hooks"][0]["command"].split("/hooks/")[1].split(".py")[0]: h["hooks"][0]["command"] for h in pre}
        cls.vault = os.path.join(cls.tmp, "Jordan Vault")

    def run_cmd(self, shell, command, payload, dashboard=False):
        name, wrap, use_shell = shell
        env = {k: v for k, v in os.environ.items() if k != "OSKIT_DASHBOARD_RUN" and not k.startswith("OSKIT_APPROVAL")}
        if dashboard:
            env.update(OSKIT_DASHBOARD_RUN="1", OSKIT_APPROVAL_WAIT="1", OSKIT_APPROVAL_POLL="0.1")
        r = subprocess.run(wrap(command), shell=use_shell, input=json.dumps(payload), capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=env, timeout=60)
        return r.returncode, r.stdout + r.stderr

    def write(self, text):
        return {"tool_name": "Write", "tool_input": {"file_path": os.path.join(self.vault, "Work", "x.md"),
                                                     "content": text}}

    def test_guard_command_blocks_a_secret_and_allows_clean_text(self):
        for sh in shells():
            code, out = self.run_cmd(sh, self.cmd["guard"], self.write(SECRET))
            self.assertEqual(code, 2, "%s: %s" % (sh[0], out))
            code, out = self.run_cmd(sh, self.cmd["guard"], self.write("gym on Monday"))
            self.assertEqual(code, 0, "%s: %s" % (sh[0], out))

    def test_missing_python_blocks_instead_of_letting_writes_through(self):
        for sh in shells():
            for hook in ("guard", "gate"):
                broken = self.cmd[hook].replace(self.cmd[hook].split('"')[1], "C:/no python here/python.exe")
                payload = self.write("gym on Monday") if hook == "guard" else {"tool_name": "Bash",
                                                                              "tool_input": {"command": "dir"}}
                code, out = self.run_cmd(sh, broken, payload, dashboard=True)
                self.assertEqual(code, 2, "%s %s: %s" % (sh[0], hook, out))

    def test_broken_hook_code_blocks(self):
        app_cfg = os.path.join(self.od, "app", "config.py")
        with open(app_cfg, encoding="utf-8") as f:
            good = f.read()
        try:
            with open(app_cfg, "w", encoding="utf-8") as f:
                f.write("this is not python (\n")
            for sh in shells()[:1]:
                code, out = self.run_cmd(sh, self.cmd["guard"], self.write("gym on Monday"))
                self.assertEqual(code, 2, out)
                code, out = self.run_cmd(sh, self.cmd["gate"], {"tool_name": "Bash", "tool_input": {"command": "dir"}},
                                         dashboard=True)
                self.assertTrue(code == 2 or '"deny"' in out, out)
        finally:
            with open(app_cfg, "w", encoding="utf-8") as f:
                f.write(good)


if __name__ == "__main__":
    unittest.main()
