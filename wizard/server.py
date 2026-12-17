"""The setup page: checklist, guide, questionnaire, review and build. Python standard library only; 127.0.0.1 only.

  python wizard/server.py [--os <OS folder>] [--port N] [--open]

Kit mode (no --os): answers live in the kit folder's answers.json.
OS mode (--os, started from a built OS's setup/): answers live in <OS>/setup/answers.json and Build means rebuild."""
import argparse
import json
import os
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WIZ = os.path.dirname(os.path.abspath(__file__))
KIT_DIR = os.path.dirname(WIZ)
for sub in (("core", "app"), ("core", "hooks"), ("wizard",), ("build",)):
    p = os.path.join(KIT_DIR, *sub)
    if p not in sys.path:
        sys.path.insert(0, p)
import answers  # noqa: E402
import build  # noqa: E402
import prereqs  # noqa: E402
import runner  # noqa: E402

HOST = "127.0.0.1"
APP_ID = "os-starter-kit-setup"
ANSWERS = os.path.join(KIT_DIR, "answers.json")
OS_DIR = None
PORT = 0
LOCK = threading.Lock()
BUILD = {"running": False, "steps": {}, "log": [], "result": None, "kind": None}
SRV = None
LAST_SEEN = [time.time()]  # the page pings while it's open; setup stops itself once nobody has looked for IDLE seconds
IDLE = float(os.environ.get("OSKIT_WIZARD_IDLE") or 20 * 60)


def stop_soon():
    threading.Thread(target=SRV.shutdown, daemon=True).start()


def idle_watch():
    while True:
        time.sleep(min(5.0, max(0.5, IDLE / 4)))
        with LOCK:
            busy = BUILD["running"]
        if busy:
            LAST_SEEN[0] = time.time()
        elif time.time() - LAST_SEEN[0] > IDLE:
            print("Setup closed itself (no page open for a while).", flush=True)
            SRV.shutdown()
            return


def kit_version():
    with open(os.path.join(KIT_DIR, "VERSION"), encoding="utf-8") as f:
        return f.read().strip()


def current_answers():
    """The saved answers with any missing parts filled from the defaults (never invents an OS folder)."""
    a = answers.default_answers()
    try:
        saved = answers.load(ANSWERS)
    except (OSError, ValueError):
        saved = {}
    for sec, val in (saved if isinstance(saved, dict) else {}).items():
        if isinstance(a.get(sec), dict) and isinstance(val, dict):
            a[sec].update(val)
        elif sec == "areas" and isinstance(val, list):
            a["areas"] = val
    if OS_DIR:
        a.setdefault("build", {})["os_dir"] = OS_DIR
    return a


def set_path(obj, field, value):
    parts = field.split(".")
    for p in parts[:-1]:
        obj = obj[int(p)] if isinstance(obj, list) else obj[p]
    last = parts[-1]
    if isinstance(obj, list):
        obj[int(last)] = value
    else:
        obj[last] = value


def save_answers(a):
    """Save what the friend typed (blanking anything secret-looking). Returns (secret errors, all errors)."""
    if OS_DIR:
        a.setdefault("build", {})["os_dir"] = OS_DIR
    errs = answers.validate(answers.normalize(a), KIT_DIR)
    secret = [e for e in errs if "Leave secrets out" in e["message"]]
    for e in secret:
        try:
            set_path(a, e["field"], "")
        except (KeyError, IndexError, ValueError, TypeError):
            pass
    answers.save(ANSWERS, a)
    return secret, errs


def log_file():
    base = OS_DIR or KIT_DIR
    os.makedirs(os.path.join(base, "logs"), exist_ok=True)
    return os.path.join(base, "logs", "build.log")


def progress(step, state, line):
    with LOCK:
        if state != "running" or step not in BUILD["steps"]:
            BUILD["steps"][step] = state
        if line:
            BUILD["log"].append("[%s] %s" % (step, line))
    if line:
        with open(log_file(), "a", encoding="utf-8") as f:
            f.write("%s [%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), step, line))


def start_run(kind, fn):
    with LOCK:
        if BUILD["running"]:
            return False
        BUILD.update(running=True, steps={}, log=[], result=None, kind=kind)

    def work():
        try:
            res = fn()
        except Exception as e:  # noqa: BLE001
            progress("core", "failed", "Something went wrong: %s" % e)
            res = {"ok": False, "steps": dict(BUILD["steps"])}
        with LOCK:
            BUILD["result"] = res
            BUILD["steps"] = dict(res.get("steps") or BUILD["steps"])
            BUILD["running"] = False

    threading.Thread(target=work, daemon=True).start()
    return True


def test_claude():
    try:
        cmd = [*runner.claude_bin(), "-p", "--output-format", "text", "--max-turns", "1", "--model", "sonnet",
               "--strict-mcp-config"]
    except FileNotFoundError:
        return {"ok": False, "message": "Claude Code isn't installed yet. Use the link above, then try again."}
    code, out = runner.run(cmd, KIT_DIR, 120, {}, "Reply with the word OK.")
    if code == 0:
        return {"ok": True, "message": "Claude Code works and is logged in."}
    return {"ok": False, "message": runner.explain_failure(out), "detail": out[-600:]}


def state():
    a = current_answers()
    try:
        errs = answers.validate(answers.normalize(a), KIT_DIR)
    except Exception:  # noqa: BLE001
        errs = []
    return {"app": APP_ID, "kit_dir": KIT_DIR, "mode": "os" if OS_DIR else "kit", "os_dir": OS_DIR,
            "kit_version": kit_version(), "answers": a, "errors": errs, "prereqs": prereqs.status(),
            "platform": prereqs.platform(), "existing_os": [] if OS_DIR else build.find_existing(),
            "accents": answers.ACCENTS, "area_presets": answers.AREA_PRESETS, "brief_items": answers.BRIEF_ITEMS,
            "never_presets": answers.NEVER_PRESETS, "tool_options": answers.TOOL_OPTIONS,
            "max_areas": answers.MAX_AREAS}


def guide_html():
    md_path = os.path.join(KIT_DIR, "guide", "How It Works.md")
    if not os.path.exists(md_path):
        return 200, b"The guide isn't in this copy of the kit.", "text/plain; charset=utf-8"
    with open(md_path, encoding="utf-8") as f:
        text = f.read()
    try:
        import mdlite
        return 200, mdlite.to_html(text, "How It Works").encode("utf-8"), "text/html; charset=utf-8"
    except ImportError:
        return 200, text.encode("utf-8"), "text/plain; charset=utf-8"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, data, ctype="application/json"):
        raw = data if isinstance(data, bytes) else json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(raw)

    def host_ok(self):
        LAST_SEEN[0] = time.time()
        return (self.headers.get("Host") or "") in ("127.0.0.1:%d" % PORT, "localhost:%d" % PORT)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            d = json.loads(self.rfile.read(min(n, 1_000_000)))
            return d if isinstance(d, dict) else {}
        except ValueError:
            return {}

    def do_GET(self):
        if not self.host_ok():
            return self.send(403, {"error": "forbidden"})
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            with open(os.path.join(WIZ, "index.html"), "rb") as f:
                return self.send(200, f.read(), "text/html; charset=utf-8")
        if path == "/guide":
            code, data, ctype = guide_html()
            return self.send(code, data, ctype)
        if path == "/api/ping":
            return self.send(200, {"ok": True})
        if path == "/api/state":
            return self.send(200, state())
        if path == "/api/preview":
            try:
                return self.send(200, build.plan_preview(current_answers()))
            except Exception as e:  # noqa: BLE001
                return self.send(400, {"error": "Finish the questions first (%s)." % type(e).__name__})
        if path == "/api/build":
            with LOCK:
                return self.send(200, {"running": BUILD["running"], "steps": BUILD["steps"], "kind": BUILD["kind"],
                                       "log_tail": BUILD["log"][-80:], "result": BUILD["result"]})
        return self.send(404, {"error": "not found"})

    def do_POST(self):
        if not self.host_ok() or self.headers.get("X-OS") != "1":
            return self.send(403, {"error": "forbidden"})
        path = self.path.split("?", 1)[0]
        body = self.body()
        if path == "/api/answers":
            a = body.get("answers")
            if not isinstance(a, dict):
                return self.send(400, {"error": "No answers sent."})
            secret, errs = save_answers(a)
            if secret:
                return self.send(400, {"ok": False, "errors": errs})
            return self.send(200, {"ok": not errs, "errors": errs})
        if path == "/api/shutdown":
            if BUILD["running"]:
                return self.send(409, {"error": "A build is running. Close setup after it finishes."})
            self.send(200, {"ok": True})
            return stop_soon()
        if path == "/api/test-claude":
            return self.send(200, test_claude())
        if path == "/api/build":
            if BUILD["running"]:
                return self.send(409, {"error": "A build is already running."})
            a = answers.normalize(current_answers())
            errs = answers.validate(a, KIT_DIR)
            if errs:
                return self.send(400, {"error": "Some answers need fixing first.", "errors": errs})
            if not start_run("build", lambda: build.run_build(a, KIT_DIR, progress)):
                return self.send(409, {"error": "A build is already running."})
            return self.send(200, {"ok": True})
        if path == "/api/finish":
            od = OS_DIR or answers.normalize(current_answers())["build"]["os_dir"]
            if not os.path.isfile(os.path.join(od, "setup", "answers.json")):
                return self.send(400, {"error": "There's no build to finish yet. Press Build first."})
            if not start_run("finish", lambda: build.finish(od, progress)):
                return self.send(409, {"error": "A build is already running."})
            return self.send(200, {"ok": True})
        if path == "/api/update-core":
            od = str(body.get("os_dir") or "")
            if not os.path.isfile(os.path.join(od, "setup", "manifest.json")):
                return self.send(400, {"error": "That folder isn't an OS built by this kit."})
            if not start_run("update", lambda: build.update_core(od, KIT_DIR, progress)):
                return self.send(409, {"error": "A build is already running."})
            return self.send(200, {"ok": True})
        return self.send(404, {"error": "not found"})


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"
    daemon_threads = True


def ours_running(port):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/state" % port, timeout=2) as r:
            s = json.load(r)
        return s.get("app") == APP_ID and os.path.normcase(s.get("kit_dir", "")) == os.path.normcase(KIT_DIR)
    except (OSError, ValueError):
        return False


def main():
    global OS_DIR, ANSWERS, PORT, SRV
    ap = argparse.ArgumentParser()
    ap.add_argument("--os", default="")
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--open", action="store_true")
    a = ap.parse_args()
    a.open = a.open and not os.environ.get("OSKIT_NO_OPEN")  # checks and tests start it without a browser tab
    if a.os:
        OS_DIR = os.path.abspath(a.os)
    srv = None
    for port in range(a.port, a.port + 11):
        if ours_running(port):
            print("Setup is already running at http://127.0.0.1:%d/" % port, flush=True)
            if a.open:
                webbrowser.open("http://127.0.0.1:%d/" % port)
            return 0
        try:
            srv = Server((HOST, port), Handler)
            break
        except OSError:
            continue
    if not srv:
        print("No free port between %d and %d." % (a.port, a.port + 10), flush=True)
        return 1
    PORT = srv.server_address[1]
    SRV = srv
    threading.Thread(target=idle_watch, daemon=True).start()
    url = "http://127.0.0.1:%d/" % PORT
    print("Setup is running at %s" % url, flush=True)
    if a.open:
        threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        srv.serve_forever()
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
