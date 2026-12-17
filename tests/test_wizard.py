import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest

import _paths
import build
from test_core import sample

sys.path.insert(0, os.path.join(_paths.KIT, "core", "tests"))
import _osutil  # noqa: E402

FAKE = os.path.join(_paths.TESTS, "fake_claude.py")
ENV = {"OSKIT_CLAUDE": FAKE, "OSKIT_NO_OPEN": "1", "OSKIT_NO_SHORTCUT": "1"}


def temp_kit():
    d = os.path.join(tempfile.mkdtemp(prefix="oskit wiz "), "kit")
    top = os.path.normcase(_paths.KIT)

    def ignore(folder, names):
        skip = {"__pycache__", "answers.json"}
        if os.path.normcase(folder) == top:
            skip |= {"dist", "tests", "logs"}
        return [n for n in names if n in skip]

    shutil.copytree(_paths.KIT, d, ignore=ignore)
    return d


def start_wizard(server_py, port, extra_env=None, args=()):
    env = dict(os.environ, **ENV)
    env.update(extra_env or {})
    p = subprocess.Popen([sys.executable, server_py, "--port", str(port), *args], stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, env=env, text=True)
    line = p.stdout.readline()
    if "running at" not in line:
        p.kill()
        raise AssertionError("wizard didn't start: %r %s" % (line, p.stderr.read()))
    return p, int(line.strip().rstrip("/").rsplit(":", 1)[1])


def stop(p):
    p.kill()
    p.wait(timeout=10)
    p.stdout.close()
    p.stderr.close()


def wait_build(port, timeout=240):
    end = time.time() + timeout
    while time.time() < end:
        code, b = _osutil.req(port, "GET", "/api/build")
        if not b["running"] and b["result"]:
            return b
        time.sleep(0.5)
    raise AssertionError("build never finished")


class Wizard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kit = temp_kit()
        cls.p, cls.port = start_wizard(os.path.join(cls.kit, "wizard", "server.py"), _osutil.free_port())

    @classmethod
    def tearDownClass(cls):
        stop(cls.p)

    def test_state_lists_prereqs_and_presets(self):
        code, s = _osutil.req(self.port, "GET", "/api/state")
        self.assertEqual(code, 200)
        self.assertEqual(s["mode"], "kit")
        self.assertEqual(s["kit_version"], "1.0.0")
        self.assertIn("obsidian", [p["id"] for p in s["prereqs"]])
        self.assertIn("Gaming", s["area_presets"])
        self.assertEqual(s["never_presets"], ["never send messages", "never spend money", "never delete files"])
        self.assertEqual(len(s["accents"]), 6)

    def test_page_and_guide(self):
        code, body = _osutil.req(self.port, "GET", "/")
        self.assertEqual(code, 200)
        self.assertIn("Start Here", body)
        self.assertEqual(_osutil.req(self.port, "GET", "/guide")[0], 200)

    def test_answers_secret_blanked_and_400(self):
        a = sample(tempfile.mkdtemp())
        a["about"]["interests"] = "my pin: 4821"
        code, r = _osutil.req(self.port, "POST", "/api/answers", {"answers": a})
        self.assertEqual(code, 400)
        self.assertIn("about.interests", [e["field"] for e in r["errors"]])
        code, s = _osutil.req(self.port, "GET", "/api/state")
        self.assertEqual(s["answers"]["about"]["interests"], "")
        self.assertEqual(s["answers"]["about"]["name"], "Jordan Rivera")

    def test_incomplete_answers_save_with_errors_listed(self):
        a = sample(tempfile.mkdtemp())
        a["about"]["name"] = ""
        code, r = _osutil.req(self.port, "POST", "/api/answers", {"answers": a})
        self.assertEqual(code, 200)
        self.assertFalse(r["ok"])
        self.assertIn("about.name", [e["field"] for e in r["errors"]])

    def test_host_and_header_checks(self):
        self.assertEqual(_osutil.req(self.port, "GET", "/api/state", host="evil.example")[0], 403)
        self.assertEqual(_osutil.req(self.port, "POST", "/api/build", {}, headers={"X-OS": None})[0], 403)

    def test_build_progress_survives_reload_and_refuses_double_start(self):
        tmp = tempfile.mkdtemp(prefix="oskit wizbuild ")
        a = sample(tmp)
        self.assertEqual(_osutil.req(self.port, "POST", "/api/answers", {"answers": a})[0], 200)
        self.assertEqual(_osutil.req(self.port, "POST", "/api/build", {})[0], 200)
        self.assertEqual(_osutil.req(self.port, "POST", "/api/build", {})[0], 409)
        code, b = _osutil.req(self.port, "GET", "/api/build")
        self.assertTrue(b["running"] or b["result"])
        b = wait_build(self.port)
        self.assertTrue(b["result"]["ok"], b["log_tail"])
        self.assertEqual(b["steps"], {"core": "ok", "personal": "ok", "tests": "ok", "report": "ok"})
        self.assertTrue(os.path.isfile(os.path.join(a["build"]["os_dir"], "setup", "wizard", "server.py")))

    def test_test_claude_not_logged_in_message(self):
        p, port = start_wizard(os.path.join(self.kit, "wizard", "server.py"), _osutil.free_port(),
                               {"OSKIT_FAKE_FAIL": "1"})
        try:
            code, r = _osutil.req(port, "POST", "/api/test-claude", {}, timeout=60)
            self.assertFalse(r["ok"])
            self.assertIn("log in", r["message"])
        finally:
            stop(p)

    def test_test_claude_ok(self):
        code, r = _osutil.req(self.port, "POST", "/api/test-claude", {}, timeout=60)
        self.assertTrue(r["ok"], r)

    def test_wizard_port_busy(self):
        busy = socket.socket()
        busy.bind(("127.0.0.1", 0))
        busy.listen(1)
        port = busy.getsockname()[1]
        try:
            p, got = start_wizard(os.path.join(self.kit, "wizard", "server.py"), port)
            stop(p)
            self.assertNotEqual(got, port)
            self.assertTrue(port < got <= port + 10)
        finally:
            busy.close()

    def test_os_mode_uses_os_answers(self):
        tmp = tempfile.mkdtemp(prefix="oskit osmode ")
        a = sample(tmp)
        env = dict(os.environ)
        os.environ.update(ENV)
        try:
            r = build.run_build(a, self.kit, lambda *x: None)
        finally:
            os.environ.clear()
            os.environ.update(env)
        self.assertTrue(r["ok"])
        od = a["build"]["os_dir"]
        p, port = start_wizard(os.path.join(od, "setup", "wizard", "server.py"), _osutil.free_port(), args=("--os", od))
        try:
            code, s = _osutil.req(port, "GET", "/api/state")
            self.assertEqual(s["mode"], "os")
            self.assertEqual(s["answers"]["about"]["name"], "Jordan Rivera")
            self.assertEqual(os.path.normcase(s["os_dir"]), os.path.normcase(od))
            a2 = dict(s["answers"])
            a2["build"] = {"os_dir": os.path.join(tmp, "elsewhere")}
            _osutil.req(port, "POST", "/api/answers", {"answers": a2})
            code, s = _osutil.req(port, "GET", "/api/state")
            self.assertEqual(os.path.normcase(s["answers"]["build"]["os_dir"]), os.path.normcase(od))
        finally:
            stop(p)


class SecondLaunchAndAnyFolder(unittest.TestCase):
    def test_second_launch_says_already_running(self):
        server_py = os.path.join(_paths.KIT, "wizard", "server.py")
        p, port = start_wizard(server_py, _osutil.free_port())
        try:
            env = dict(os.environ, **ENV)
            r = subprocess.run([sys.executable, server_py, "--port", str(port)], capture_output=True, text=True,
                               env=env, timeout=30)
            self.assertEqual(r.returncode, 0)
            self.assertIn("already running", r.stdout)
            self.assertIsNone(p.poll())
        finally:
            stop(p)

    def test_update_core_for_a_typed_folder_outside_home(self):
        from unittest import mock
        tmp = tempfile.mkdtemp(prefix="oskit anyfolder ")
        a = sample(tmp)
        with mock.patch.dict(os.environ, {"OSKIT_CLAUDE": FAKE, "OSKIT_NO_SHORTCUT": "1", "OSKIT_NO_OPEN": "1"}):
            self.assertTrue(build.run_build(a, _paths.KIT, lambda *x: None)["ok"])
        home = os.path.join(tmp, "elsewhere home")
        os.makedirs(home)
        p, port = start_wizard(os.path.join(_paths.KIT, "wizard", "server.py"), _osutil.free_port(),
                               {"OSKIT_HOME": home})
        try:
            code, s = _osutil.req(port, "GET", "/api/state")
            self.assertEqual(s["existing_os"], [])  # not listed, so the friend types it
            code, r = _osutil.req(port, "POST", "/api/update-core", {"os_dir": a["build"]["os_dir"]})
            self.assertEqual(code, 200, r)
            b = wait_build(port)
            self.assertTrue(b["result"]["ok"], b["log_tail"][-10:])
            self.assertEqual(b["kind"], "update")
        finally:
            stop(p)
            shutil.rmtree(tmp, ignore_errors=True)


class Closes(unittest.TestCase):
    # Setup runs hidden, so it must be able to stop: a Close button, and on its own when left idle.
    def test_close_route_stops_setup(self):
        p, port = start_wizard(os.path.join(_paths.KIT, "wizard", "server.py"), _osutil.free_port())
        try:
            self.assertEqual(_osutil.req(port, "POST", "/api/shutdown", {})[0], 200)
            self.assertEqual(p.wait(timeout=15), 0)
        finally:
            if p.poll() is None:
                stop(p)

    def test_idle_setup_stops_itself(self):
        p, port = start_wizard(os.path.join(_paths.KIT, "wizard", "server.py"), _osutil.free_port(),
                               {"OSKIT_WIZARD_IDLE": "2"})
        try:
            self.assertEqual(p.wait(timeout=20), 0)
        finally:
            if p.poll() is None:
                stop(p)

    def test_page_offers_close_and_any_update_folder(self):
        with open(os.path.join(_paths.KIT, "wizard", "index.html"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn("/api/shutdown", page)
        self.assertIn('id="updDir"', page)


class OpensBrowser(unittest.TestCase):
    def opened(self, no_open):
        d = tempfile.mkdtemp()
        marker = os.path.join(d, "opened.txt")
        fake = os.path.join(d, "browser.cmd")
        with open(fake, "w") as f:
            f.write('@echo off\r\necho %%~1> "%s"\r\nexit /b 0\r\n' % marker)
        env = {"BROWSER": fake, "OSKIT_NO_OPEN": "1" if no_open else ""}
        p, port = start_wizard(os.path.join(_paths.KIT, "wizard", "server.py"), _osutil.free_port(), env, ("--open",))
        try:
            time.sleep(3)
        finally:
            stop(p)
        return os.path.exists(marker)

    @unittest.skipUnless(os.name == "nt", "Windows fake browser")
    def test_open_starts_the_browser(self):
        self.assertTrue(self.opened(False))

    @unittest.skipUnless(os.name == "nt", "Windows fake browser")
    def test_no_open_switch_keeps_the_browser_closed(self):
        self.assertFalse(self.opened(True))


class Launcher(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows launcher")
    def test_start_here_run_from_inside_the_zip_says_extract_first(self):
        # Double-clicking Start Here inside a zip runs it alone from a temp folder, with no wizard beside it.
        d = tempfile.mkdtemp(prefix="oskit zip ")
        try:
            shutil.copy(os.path.join(_paths.KIT, "Start Here.cmd"), d)
            r = subprocess.run(["cmd", "/c", os.path.join(d, "Start Here.cmd")], capture_output=True, text=True,
                               stdin=subprocess.DEVNULL, timeout=30)
            self.assertIn("Extract All", r.stdout)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    @unittest.skipUnless(os.name == "nt", "Windows launcher")
    def test_store_python_alias_is_not_mistaken_for_python(self):
        # A PC with no Python still has the Microsoft Store's python alias, which only prints a message.
        d = tempfile.mkdtemp(prefix="oskit nopy ")
        kit, fake_bin = os.path.join(d, "kit"), os.path.join(d, "bin")
        os.makedirs(os.path.join(kit, "wizard"))
        os.makedirs(fake_bin)
        shutil.copy(os.path.join(_paths.KIT, "Start Here.cmd"), kit)
        open(os.path.join(kit, "wizard", "server.py"), "w").close()
        system32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
        # Stand-in for the Store alias: an .exe that prints an error and exits non-zero.
        shutil.copy(os.path.join(system32, "find.exe"), os.path.join(fake_bin, "python.exe"))
        env = dict(os.environ, OSKIT_NO_OPEN="1", PATH=fake_bin + ";" + system32)
        r = subprocess.run(["cmd", "/c", os.path.join(kit, "Start Here.cmd")], capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, env=env, timeout=30)
        self.assertIn("Python isn't installed yet", r.stdout)


if __name__ == "__main__":
    unittest.main()
