import datetime
import json
import os
import sys
import tempfile
import time
import unittest

import _paths
import _tmpos

sys.path.insert(0, os.path.join(_paths.KIT, "core", "tests"))
import _osutil  # noqa: E402


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


FAKE = os.path.join(_paths.TESTS, "fake_claude.py")


def wait_job(port, jid, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        code, j = _osutil.req(port, "GET", "/api/jobs/" + jid)
        if j.get("status") in ("done", "failed"):
            return j
        time.sleep(0.2)
    raise AssertionError("job never finished")


class Dashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.od, cls.c = _tmpos.make_os()
        cls.log = os.path.join(tempfile.mkdtemp(), "fake.log")
        cls.port = _osutil.free_port()
        cls.p = _osutil.start_server(cls.od, cls.port, {"OSKIT_CLAUDE": FAKE, "OSKIT_FAKE_LOG": cls.log,
                                                         "ANTHROPIC_API_KEY": "dummy-not-real"})

    @classmethod
    def tearDownClass(cls):
        _osutil.stop_server(cls.p, cls.port)

    def fake_calls(self):
        with open(self.log, encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]

    def test_core_server_tests_pass(self):
        code, out = _tmpos.run_os_tests(self.od, "test_server.py")
        self.assertEqual(code, 0, out)

    def test_ask_job_runs_with_fake_claude(self):
        code, r = _osutil.req(self.port, "POST", "/api/ask", {"q": "What are my rules?"})
        self.assertEqual(code, 200)
        j = wait_job(self.port, r["job"])
        self.assertEqual(j["status"], "done", j)
        self.assertIn("[[Inbox/To Confirm]]", j["out"])
        call = [c for c in self.fake_calls() if "What are my rules?" in c["prompt"]][-1]
        argv = call["argv"]
        self.assertIn("Bash,PowerShell,WebFetch,WebSearch", argv[argv.index("--disallowedTools") + 1])
        self.assertIn("-p", argv)
        self.assertEqual(argv[argv.index("--add-dir") + 1], self.c["vault"])
        self.assertFalse(call["has_api_key"])
        self.assertEqual(call["dashboard_run"], "1")
        self.assertIn("ask-notes", call["prompt"])

    def test_agent_brief_writes_daily_note(self):
        code, r = _osutil.req(self.port, "POST", "/api/agent", {"name": "brief"})
        self.assertEqual(wait_job(self.port, r["job"])["status"], "done")
        code, home = _osutil.req(self.port, "GET", "/api/home")
        self.assertIn("Fake brief item", home["brief_md"])
        self.assertIn("Tester", home["greeting"])

    def test_bad_agent_name_400(self):
        self.assertEqual(_osutil.req(self.port, "POST", "/api/agent", {"name": "nope"})[0], 400)

    def test_question_or_task_with_a_secret_is_refused(self):
        # Refused before it reaches Claude or the feedback note in the vault. Fakes built at run time.
        fake_ssn = "-".join(["123", "45", "6789"])
        code, r = _osutil.req(self.port, "POST", "/api/ask", {"q": "my SSN is %s, which form?" % fake_ssn})
        self.assertEqual(code, 400)
        self.assertNotIn(fake_ssn, json.dumps(r))
        code, _ = _osutil.req(self.port, "POST", "/api/agent", {"name": "task", "text": "pass" + "word: hunter22 log in"})
        self.assertEqual(code, 400)

    def test_feedback_saved_and_secret_refused(self):
        code, _ = _osutil.req(self.port, "POST", "/api/feedback", {"job": "j1", "thumb": "up", "note": "great answer"})
        self.assertEqual(code, 200)
        fb = _read(os.path.join(self.c["vault"], "Inbox", "Harness Feedback.md"))
        self.assertIn("great answer", fb)
        self.assertTrue(os.path.exists(os.path.join(self.od, "feedback.jsonl")))
        code, r = _osutil.req(self.port, "POST", "/api/feedback", {"job": "j1", "thumb": "down", "note": "password: abc12345"})
        self.assertEqual(code, 400)
        fb = _read(os.path.join(self.c["vault"], "Inbox", "Harness Feedback.md"))
        self.assertNotIn("abc12345", fb)

    def test_vault_lists_to_confirm(self):
        with open(os.path.join(self.c["vault"], "Inbox", "To Confirm.md"), "w", encoding="utf-8") as f:
            f.write("# To Confirm\n\n- [ ] to confirm: where my gym notes live\n- [x] done one\n")
        code, v = _osutil.req(self.port, "GET", "/api/vault")
        self.assertEqual(v["to_confirm"], ["to confirm: where my gym notes live"])
        self.assertIn("To Confirm.md", v["inbox"])

    def test_setup_missing_is_a_clean_error(self):
        code, r = _osutil.req(self.port, "POST", "/api/setup", {})
        self.assertEqual(code, 404)
        self.assertIn("Setup", r["error"])

    def test_failed_claude_job_says_how_to_fix(self):
        od, c = _tmpos.make_os()
        port = _osutil.free_port()
        p = _osutil.start_server(od, port, {"OSKIT_CLAUDE": FAKE, "OSKIT_FAKE_FAIL": "1"})
        try:
            code, r = _osutil.req(port, "POST", "/api/ask", {"q": "hi"})
            j = wait_job(port, r["job"])
            self.assertEqual(j["status"], "failed")
            self.assertIn("log in", j["out"])
        finally:
            _osutil.stop_server(p, port)


if __name__ == "__main__":
    unittest.main()
