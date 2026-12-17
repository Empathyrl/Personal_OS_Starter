"""Helpers for the OS self-tests. The OS under test is $OSKIT_TEST_OS, or the folder above tests/."""
import atexit
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def os_root():
    return os.environ.get("OSKIT_TEST_OS") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def add_paths(root=None):
    root = root or os_root()
    for sub in ("app", "hooks"):
        p = os.path.join(root, sub)
        if p not in sys.path:
            sys.path.insert(0, p)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


_MADE = []


@atexit.register
def _clean_up():
    """Remove every throwaway copy when the test run ends (these tests run on each build)."""
    for d in _MADE:
        shutil.rmtree(d, ignore_errors=True)


def clone_os(vault=None, **cfg):
    """A throwaway copy of this OS's app/ and hooks/ with its own os.json, vault and approvals key."""
    tmp = tempfile.mkdtemp(prefix="oskit test ")
    _MADE.append(tmp)
    od = os.path.join(tmp, "OS")
    for sub in ("app", "hooks"):
        shutil.copytree(os.path.join(os_root(), sub), os.path.join(od, sub),
                        ignore=shutil.ignore_patterns("__pycache__"))
    vault = vault or os.path.join(tmp, "Vault")
    os.makedirs(vault, exist_ok=True)
    os.makedirs(os.path.join(od, "state"), exist_ok=True)
    with open(os.path.join(od, "state", "approvals.key"), "w") as f:
        f.write("k" * 32)
    conf = {"name": "TestOS", "user_name": "Tester", "accent": "#5b9cf8", "theme": "dark", "port": free_port(),
            "os_dir": od.replace("\\", "/"), "vault": vault.replace("\\", "/"), "kit_version": "test",
            "write_scope": "all", "never_touch": [], "python": sys.executable.replace("\\", "/")}
    conf.update(cfg)
    with open(os.path.join(od, "os.json"), "w", encoding="utf-8") as f:
        json.dump(conf, f)
    return od, conf


def run_hook(od, script, payload, dashboard=False, extra_env=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("OSKIT_APPROVAL") and k != "OSKIT_DASHBOARD_RUN"}
    if dashboard:
        env["OSKIT_DASHBOARD_RUN"] = "1"
    env.update(extra_env or {})
    p = subprocess.run([sys.executable, os.path.join(od, "hooks", script)], input=json.dumps(payload),
                       capture_output=True, text=True, env=env, timeout=120)
    return p.returncode, p.stdout, p.stderr


def start_hook(od, script, payload, extra_env=None):
    env = dict(os.environ, OSKIT_DASHBOARD_RUN="1", **(extra_env or {}))
    p = subprocess.Popen([sys.executable, os.path.join(od, "hooks", script)], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    p.stdin.write(json.dumps(payload))
    p.stdin.close()
    return p


def req(port, method, path, body=None, headers=None, host=None, timeout=15):
    """(status, parsed JSON or text). Sends X-OS on POSTs unless headers says otherwise."""
    import http.client
    h = {"Content-Type": "application/json"}
    if method == "POST":
        h["X-OS"] = "1"
    h.update(headers or {})
    h = {k: v for k, v in h.items() if v is not None}
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    if host:
        c.putrequest(method, path, skip_host=True)
        c.putheader("Host", host)
        data = json.dumps(body).encode() if body is not None else b""
        for k, v in h.items():
            c.putheader(k, v)
        c.putheader("Content-Length", str(len(data)))
        c.endheaders(data)
    else:
        c.request(method, path, body=json.dumps(body).encode() if body is not None else None, headers=h)
    r = c.getresponse()
    raw = r.read()
    c.close()
    try:
        return r.status, json.loads(raw)
    except ValueError:
        return r.status, raw.decode("utf-8", "replace")


def start_server(od, port, extra_env=None, args=()):
    """Start this OS's dashboard on a port and wait until it answers. Returns the process."""
    env = dict(os.environ, **(extra_env or {}))
    p = subprocess.Popen([sys.executable, os.path.join(od, "app", "server.py"), "--port", str(port), *args],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    end = time.time() + 20
    while time.time() < end:
        try:
            if req(port, "GET", "/api/config", timeout=2)[0] == 200:
                return p
        except OSError:
            pass
        if p.poll() is not None:
            raise AssertionError("server exited: " + p.stderr.read().decode("utf-8", "replace"))
        time.sleep(0.2)
    p.kill()
    raise AssertionError("server didn't start")


def stop_server(p, port):
    try:
        req(port, "POST", "/api/shutdown", {}, timeout=5)
    except OSError:
        pass
    try:
        p.wait(timeout=10)
    except subprocess.TimeoutExpired:
        p.kill()
    for s in (p.stdout, p.stderr):
        if s:
            s.close()


def start_stub(od, conf, port=None):
    """A tiny server with the dashboard's real approvals routes, on the port in os.json (or the one given)."""
    add_paths(od)
    import approvals
    store = approvals.Store(os.path.join(od, "state"))
    key = _read(os.path.join(od, "state", "approvals.key")).strip()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _go(self, method):
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}") if n else {}
            res = approvals.handle(store, method, self.path, self.headers, body, key)
            code, data = res if res else (404, {"error": "not found"})
            out = json.dumps(data).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def do_GET(self):
            self._go("GET")

        def do_POST(self):
            self._go("POST")

    class Srv(ThreadingHTTPServer):
        def shutdown(self):
            super().shutdown()
            self.server_close()

    srv = Srv(("127.0.0.1", port or conf["port"]), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, store
