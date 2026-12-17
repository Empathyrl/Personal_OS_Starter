"""The dashboard server: localhost only, Host check, header on POSTs, key on hook routes, one copy at a time."""
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _osutil  # noqa: E402


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.od, cls.c = _osutil.clone_os()
        cls.port = _osutil.free_port()
        cls.p = _osutil.start_server(cls.od, cls.port)

    @classmethod
    def tearDownClass(cls):
        _osutil.stop_server(cls.p, cls.port)

    def test_page_200(self):
        code, body = _osutil.req(self.port, "GET", "/")
        self.assertEqual(code, 200)
        self.assertIn("<html", body.lower())

    def test_config_has_name(self):
        code, body = _osutil.req(self.port, "GET", "/api/config")
        self.assertEqual((code, body["name"]), (200, "TestOS"))

    def test_post_without_header_403(self):
        code, _ = _osutil.req(self.port, "POST", "/api/ask", {"q": "hi"}, headers={"X-OS": None})
        self.assertEqual(code, 403)

    def test_foreign_host_403(self):
        code, _ = _osutil.req(self.port, "GET", "/api/config", host="evil.example:%d" % self.port)
        self.assertEqual(code, 403)

    def test_binds_localhost_only(self):
        _osutil.add_paths(self.od)
        import server
        self.assertEqual(server.HOST, "127.0.0.1")

    def test_approvals_key_required(self):
        code, _ = _osutil.req(self.port, "POST", "/api/approvals/new", {"tool": "Bash", "summary": "x", "detail": "x"})
        self.assertEqual(code, 403)
        code, body = _osutil.req(self.port, "POST", "/api/approvals/new", {"tool": "Bash", "summary": "x", "detail": "x"},
                                 headers={"Authorization": "Bearer " + "k" * 32})
        self.assertEqual(code, 200)
        code, lst = _osutil.req(self.port, "GET", "/api/approvals")
        self.assertIn(body["id"], [r["id"] for r in lst["pending"]])
        code, res = _osutil.req(self.port, "POST", "/api/approvals/%s/decide" % body["id"], {"decision": "deny"})
        self.assertTrue(res["ok"])

    def test_second_start_reuses_running_server(self):
        p = subprocess.run([sys.executable, os.path.join(self.od, "app", "server.py"), "--port", str(self.port)],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("already running", p.stdout)

    def test_unknown_route_404(self):
        self.assertEqual(_osutil.req(self.port, "GET", "/api/nope")[0], 404)


if __name__ == "__main__":
    unittest.main()
