"""Approvals: in dashboard runs, risky steps wait for the friend's Approve/Deny; no answer means no."""
import json
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _osutil  # noqa: E402

FAST = {"OSKIT_APPROVAL_POLL": "0.2"}


def bash(cmd):
    return {"tool_name": "Bash", "tool_input": {"command": cmd, "description": "test"}}


def decision(stdout):
    return json.loads(stdout)["hookSpecificOutput"]["permissionDecision"]


def wait_for_card(store, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        p = store.pending()
        if p:
            return p[0]
        time.sleep(0.1)
    raise AssertionError("no Approvals card appeared")


class Approvals(unittest.TestCase):
    def test_gate_silent_outside_dashboard_runs(self):
        od, _ = _osutil.clone_os()
        code, out, _ = _osutil.run_hook(od, "gate.py", bash("dir"), dashboard=False)
        self.assertEqual((code, out.strip()), (0, ""))

    def test_approval_roundtrip(self):
        od, c = _osutil.clone_os()
        srv, store = _osutil.start_stub(od, c)
        try:
            p = _osutil.start_hook(od, "gate.py", bash("del notes.txt"), FAST)
            card = wait_for_card(store)
            self.assertIn("del notes.txt", card["summary"])
            self.assertTrue(store.decide(card["id"], "approve"))
            out, _ = p.communicate(timeout=30)
            self.assertEqual(decision(out), "allow")
        finally:
            srv.shutdown()

    def gate_reaches_moved_dashboard(self, env_port):
        # 8780 (in os.json) can be taken by something else; the dashboard then moves to another port.
        od, c = _osutil.clone_os()
        moved = _osutil.free_port()
        with open(os.path.join(od, "state", "port"), "w") as f:
            f.write(str(moved))
        srv, store = _osutil.start_stub(od, c, port=moved)
        try:
            env = dict(FAST, OSKIT_PORT=str(moved)) if env_port else FAST
            p = _osutil.start_hook(od, "gate.py", bash("dir"), env)
            store.decide(wait_for_card(store)["id"], "approve")
            out, _ = p.communicate(timeout=30)
            self.assertEqual(decision(out), "allow")
        finally:
            srv.shutdown()

    def test_gate_uses_the_port_the_dashboard_gave_its_run(self):
        self.gate_reaches_moved_dashboard(env_port=True)

    def test_gate_falls_back_to_the_port_file(self):
        self.gate_reaches_moved_dashboard(env_port=False)

    def test_approval_deny(self):
        od, c = _osutil.clone_os()
        srv, store = _osutil.start_stub(od, c)
        try:
            p = _osutil.start_hook(od, "gate.py", bash("rm -rf x"), FAST)
            store.decide(wait_for_card(store)["id"], "deny")
            out, _ = p.communicate(timeout=30)
            self.assertEqual(decision(out), "deny")
        finally:
            srv.shutdown()

    def test_approval_timeout_refuses(self):
        od, c = _osutil.clone_os()
        srv, store = _osutil.start_stub(od, c)
        try:
            code, out, _ = _osutil.run_hook(od, "gate.py", bash("curl x"), dashboard=True,
                                            extra_env=dict(FAST, OSKIT_APPROVAL_WAIT="2"))
            self.assertEqual(decision(out), "deny")
            self.assertEqual(store.history()[0]["status"], "timed-out")
        finally:
            srv.shutdown()

    def test_gate_dashboard_down_denies(self):
        od, _ = _osutil.clone_os()
        code, out, _ = _osutil.run_hook(od, "gate.py", bash("dir"), dashboard=True, extra_env=FAST)
        res = json.loads(out)["hookSpecificOutput"]
        self.assertEqual(res["permissionDecision"], "deny")
        self.assertIn("isn't running", res["permissionDecisionReason"])

    def test_vault_write_outside_scope_needs_card(self):
        od, c = _osutil.clone_os(write_scope=["Work", "Inbox"])
        srv, store = _osutil.start_stub(od, c)
        try:
            inside = {"tool_name": "Write", "tool_input": {"file_path": c["vault"] + "/Work/a.md", "content": "hi"}}
            self.assertEqual(_osutil.run_hook(od, "guard.py", inside, dashboard=True, extra_env=FAST)[0], 0)
            self.assertEqual(store.pending(), [])
            outside = {"tool_name": "Write", "tool_input": {"file_path": c["vault"] + "/Personal/a.md", "content": "hi"}}
            p = _osutil.start_hook(od, "guard.py", outside, FAST)
            card = wait_for_card(store)
            self.assertIn("Personal/a.md", card["summary"])
            store.decide(card["id"], "approve")
            p.communicate(timeout=30)
            self.assertEqual(p.returncode, 0)
        finally:
            srv.shutdown()

    def test_dashboard_run_cant_change_the_os_itself_without_a_card(self):
        # A web clip or a careless task must not be able to switch off the safety core on its own.
        od, c = _osutil.clone_os()
        srv, store = _osutil.start_stub(od, c)
        try:
            for rel in ("hooks/gate.py", "os.json", ".claude/settings.json", "CLAUDE.md"):
                w = {"tool_name": "Write", "tool_input": {"file_path": c["os_dir"] + "/" + rel, "content": "x"}}
                p = _osutil.start_hook(od, "guard.py", w, FAST)
                card = wait_for_card(store)
                self.assertIn(rel, card["summary"])
                store.decide(card["id"], "deny")
                p.communicate(timeout=30)
                self.assertEqual(p.returncode, 2, rel)
            w = {"tool_name": "Write", "tool_input": {"file_path": c["os_dir"] + "/CLAUDE.md", "content": "x"}}
            self.assertEqual(_osutil.run_hook(od, "guard.py", w, dashboard=False)[0], 0)  # the friend's own session
        finally:
            srv.shutdown()

    def test_store_decides_only_once(self):
        od, _ = _osutil.clone_os()
        _osutil.add_paths(od)
        import approvals
        s = approvals.Store(os.path.join(od, "state"))
        i = s.create("Bash", "dir", "dir")
        self.assertTrue(s.decide(i, "deny"))
        self.assertFalse(s.decide(i, "approve"))
        self.assertEqual(s.get(i)["status"], "denied")

    def test_hook_routes_need_the_key(self):
        od, _ = _osutil.clone_os()
        _osutil.add_paths(od)
        import approvals
        s = approvals.Store(os.path.join(od, "state"))
        code, _ = approvals.handle(s, "POST", "/api/approvals/new", {"Authorization": "Bearer wrong"},
                                   {"tool": "Bash", "summary": "x", "detail": "x"}, "k" * 32)
        self.assertEqual(code, 403)


if __name__ == "__main__":
    unittest.main()
