"""The secrets guard: blocks secret-looking text and never-touch folders, using this OS's own paths."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _osutil  # noqa: E402

FAKE_SSN = "ssn " + "123-45-" + "6789"


def write(path, content):
    return {"tool_name": "Write", "tool_input": {"file_path": path, "content": content}}


class Guard(unittest.TestCase):
    def test_guard_blocks_fake_ssn_in_vault(self):
        od, c = _osutil.clone_os()
        code, _, err = _osutil.run_hook(od, "guard.py", write(c["vault"] + "/Inbox/x.md", FAKE_SSN), dashboard=True)
        self.assertEqual(code, 2)
        self.assertIn("SSN", err)

    def test_guard_allows_normal_text(self):
        od, c = _osutil.clone_os()
        code, _, _ = _osutil.run_hook(od, "guard.py", write(c["vault"] + "/Inbox/x.md", "Buy milk at 5pm"))
        self.assertEqual(code, 0)

    def test_guard_blocks_secret_even_outside_dashboard_runs(self):
        od, c = _osutil.clone_os()
        code, _, _ = _osutil.run_hook(od, "guard.py", write(c["os_dir"] + "/notes.md", FAKE_SSN), dashboard=False)
        self.assertEqual(code, 2)

    def test_guard_checks_edit_and_multiedit(self):
        od, c = _osutil.clone_os()
        p = c["vault"] + "/a.md"
        edit = {"tool_name": "Edit", "tool_input": {"file_path": p, "old_string": "a", "new_string": FAKE_SSN}}
        multi = {"tool_name": "MultiEdit", "tool_input": {"file_path": p, "edits": [{"old_string": "a", "new_string": FAKE_SSN}]}}
        self.assertEqual(_osutil.run_hook(od, "guard.py", edit)[0], 2)
        self.assertEqual(_osutil.run_hook(od, "guard.py", multi)[0], 2)

    def test_guard_blocks_never_touch(self):
        tmp = os.path.dirname(_osutil.clone_os()[0])
        private = os.path.join(tmp, "Private Stuff").replace("\\", "/")
        od, c = _osutil.clone_os(never_touch=[private])
        code, _, err = _osutil.run_hook(od, "guard.py", write(private + "/a.md", "hello"))
        self.assertEqual(code, 2)
        self.assertIn("never", err.lower())

    def test_guard_uses_configured_paths_not_hardcoded(self):
        od_a, a = _osutil.clone_os()
        od_b, b = _osutil.clone_os()
        self.assertEqual(_osutil.run_hook(od_a, "guard.py", write(a["vault"] + "/x.md", FAKE_SSN))[0], 2)
        self.assertEqual(_osutil.run_hook(od_a, "guard.py", write(b["vault"] + "/x.md", FAKE_SSN))[0], 0)
        self.assertEqual(_osutil.run_hook(od_b, "guard.py", write(b["vault"] + "/x.md", FAKE_SSN))[0], 2)

    @unittest.skipUnless(sys.platform.startswith("win"), "Windows path forms")
    def test_guard_handles_git_bash_and_backslash_paths(self):
        od, c = _osutil.clone_os()
        v = c["vault"]
        bash_style = "/" + v[0].lower() + v[2:] + "/x.md"
        self.assertEqual(_osutil.run_hook(od, "guard.py", write(bash_style, FAKE_SSN))[0], 2)
        self.assertEqual(_osutil.run_hook(od, "guard.py", write(v.replace("/", "\\").upper() + "\\x.md", FAKE_SSN))[0], 2)


if __name__ == "__main__":
    unittest.main()
