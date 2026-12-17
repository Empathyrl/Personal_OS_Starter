"""Your OS dashboard. Python standard library only; listens on 127.0.0.1 only.

  python app/server.py [--port N] [--open]

Every button runs Claude Code (claude -p) in this folder on your own Claude plan, with the safety hooks on."""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP)
sys.path.insert(0, os.path.join(os.path.dirname(APP), "hooks"))
import approvals  # noqa: E402
import config  # noqa: E402
import runner  # noqa: E402
from secrets_check import find_secret  # noqa: E402

HOST = "127.0.0.1"
ROOT = config.ROOT
CFG = config.load()
STATE = os.path.join(ROOT, "state")
STORE = approvals.Store(STATE)
JOBS = {}
JOBS_LOCK = threading.Lock()
SLOTS = threading.Semaphore(2)
PORT = 0
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

PROMPTS = {
    "brief": "Read and follow .claude/skills/daily-brief/SKILL.md. Write today's brief now.",
    "librarian": "Read and follow .claude/agents/librarian.md. Tidy the vault now and log what you did.",
    "feedback": "Read and follow .claude/skills/save-fix/SKILL.md. Process every entry in Inbox/Harness Feedback.md "
                "that isn't marked processed yet.",
}


def vault_path(*parts):
    return os.path.join(CFG["vault"], *parts)


def read(path, default=""):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return default


def key():
    return read(os.path.join(STATE, "approvals.key")).strip()


def today():
    return datetime.date.today().isoformat()


def to_confirm():
    items = []
    for line in read(vault_path("Inbox", "To Confirm.md")).splitlines():
        m = re.match(r"\s*-\s*\[ \]\s*(.+)", line)
        if m:
            items.append(m.group(1).strip())
    return items


# ---------- jobs ----------
def start_job(kind, title, prompt):
    jid = uuid.uuid4().hex[:10]
    job = {"id": jid, "kind": kind, "title": title[:200], "status": "waiting", "out": "", "started": time.time(),
           "ended": None}
    with JOBS_LOCK:
        JOBS[jid] = job

    def work():
        with SLOTS:
            job["status"] = "running"
            run_kind = "agent" if kind in PROMPTS else kind
            try:
                cmd = runner.claude_cmd(run_kind, CFG)
            except FileNotFoundError:
                job.update(status="failed", out="Claude Code isn't installed. Get it from "
                                                 "https://code.claude.com/docs/en/setup", ended=time.time())
                return
            code, out = runner.run(cmd, ROOT, runner.TIMEOUTS[run_kind],
                                   {"OSKIT_DASHBOARD_RUN": "1", "OSKIT_PORT": str(PORT)}, prompt)
            if code == 0:
                job.update(status="done", out=out.strip())
            else:
                job.update(status="failed", out=runner.explain_failure(out) + "\n\n" + out.strip())
            job["ended"] = time.time()

    threading.Thread(target=work, daemon=True).start()
    return jid


# ---------- routes ----------
def api_home():
    hour = datetime.datetime.now().hour
    part = "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"
    return 200, {"greeting": "Good %s, %s" % (part, CFG.get("user_name") or "there"),
                 "brief_md": read(vault_path("Inbox", "Daily", today() + ".md")), "to_confirm": to_confirm(),
                 "pending_approvals": len(STORE.pending())}


def api_vault():
    inbox = []
    try:
        inbox = sorted(n for n in os.listdir(vault_path("Inbox")) if n.endswith(".md"))
    except OSError:
        pass
    return 200, {"inbox": inbox, "to_confirm": to_confirm(),
                 "feedback_tail": read(vault_path("Inbox", "Harness Feedback.md"))[-1500:]}


def api_feedback(body):
    note = str(body.get("note") or "")[:2000]
    thumb = "up" if body.get("thumb") == "up" else "down"
    hit = find_secret(note)
    if hit:
        return 400, {"error": "That note looks like it has a %s in it. Leave secrets out." % hit}
    job = JOBS.get(str(body.get("job") or ""), {})
    stamp = time.strftime("%Y-%m-%d %H:%M")
    fb = vault_path("Inbox", "Harness Feedback.md")
    os.makedirs(os.path.dirname(fb), exist_ok=True)
    if not os.path.exists(fb):
        with open(fb, "w", encoding="utf-8") as f:
            f.write("# Harness Feedback\n\nThumbs and notes from the dashboard. Agents > Process feedback turns them "
                    "into fixes.\n\n")
    with open(fb, "a", encoding="utf-8") as f:
        f.write("- [%s] %s on %s \"%s\": %s\n" % (stamp, "thumbs up" if thumb == "up" else "thumbs down",
                                                  job.get("kind", "answer"), " ".join(job.get("title", "").split())[:120],
                                                  note.replace("\n", " ") or "(no note)"))
    with open(os.path.join(ROOT, "feedback.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": stamp, "job": body.get("job"), "kind": job.get("kind"), "title": job.get("title"),
                            "thumb": thumb, "note": note}) + "\n")
    return 200, {"ok": True}


def api_setup():
    wiz = os.path.join(ROOT, "setup", "wizard", "server.py")
    if not os.path.exists(wiz):
        return 404, {"error": "Setup isn't installed in this OS folder."}
    py = CFG.get("python") or sys.executable
    subprocess.Popen([py, wiz, "--os", ROOT, "--open"], cwd=ROOT, creationflags=NO_WINDOW,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 200, {"ok": True}


class Handler(BaseHTTPRequestHandler):
    server_version = "OS"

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
            return self.send(200, read(os.path.join(APP, "index.html")).encode("utf-8"), "text/html; charset=utf-8")
        if path == "/api/config":
            return self.send(200, {k: CFG.get(k) for k in ("name", "user_name", "accent", "theme", "kit_version",
                                                           "vault")})
        if path == "/api/home":
            return self.send(*api_home())
        if path == "/api/vault":
            return self.send(*api_vault())
        if path == "/api/jobs":
            with JOBS_LOCK:
                jobs = sorted(JOBS.values(), key=lambda j: j["started"], reverse=True)[:30]
            return self.send(200, {"jobs": jobs})
        if path.startswith("/api/jobs/"):
            job = JOBS.get(path.rsplit("/", 1)[1])
            return self.send(200, job) if job else self.send(404, {"error": "no such job"})
        res = approvals.handle(STORE, "GET", path, self.headers, {}, key())
        return self.send(*res) if res else self.send(404, {"error": "not found"})

    def do_POST(self):
        if not self.host_ok() or self.headers.get("X-OS") != "1":
            return self.send(403, {"error": "forbidden"})
        path = self.path.split("?", 1)[0]
        body = self.body()
        if path == "/api/ask":
            q = str(body.get("q") or "").strip()[:4000]
            if not q:
                return self.send(400, {"error": "Ask a question."})
            if find_secret(q):
                return self.send(400, {"error": "That question looks like it has a %s in it. Leave secrets out; "
                                                "the OS never needs them." % find_secret(q)})
            return self.send(200, {"job": start_job("ask", q, "Read and follow .claude/skills/ask-notes/SKILL.md.\n\n"
                                                              "Question: " + q)})
        if path == "/api/agent":
            name = body.get("name")
            if name == "task":
                text = str(body.get("text") or "").strip()[:8000]
                if not text:
                    return self.send(400, {"error": "Say what you want done."})
                if find_secret(text):
                    return self.send(400, {"error": "That looks like it has a %s in it. Leave secrets out; "
                                                    "the OS never needs them." % find_secret(text)})
                return self.send(200, {"job": start_job("task", text, text)})
            if name not in PROMPTS:
                return self.send(400, {"error": "Unknown agent."})
            return self.send(200, {"job": start_job(name, name, PROMPTS[name])})
        if path == "/api/feedback":
            return self.send(*api_feedback(body))
        if path == "/api/setup":
            return self.send(*api_setup())
        if path == "/api/shutdown":
            self.send(200, {"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return None
        res = approvals.handle(STORE, "POST", path, self.headers, body, key())
        return self.send(*res) if res else self.send(404, {"error": "not found"})


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"  # on Windows, reuse would let two programs share one port
    daemon_threads = True


def ours_running(port):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/config" % port, timeout=2) as r:
            return json.load(r).get("name") == CFG.get("name")
    except (OSError, ValueError):
        return False


def main():
    global PORT
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--open", action="store_true")
    a = ap.parse_args()
    want = a.port or int(CFG.get("port") or 8780)
    if ours_running(want):
        print("%s is already running at http://127.0.0.1:%d/" % (CFG.get("name"), want))
        if a.open:
            webbrowser.open("http://127.0.0.1:%d/" % want)
        return 0
    srv = None
    for port in range(want, want + 11):
        try:
            srv = Server((HOST, port), Handler)
            break
        except OSError:
            if ours_running(port):
                if a.open:
                    webbrowser.open("http://127.0.0.1:%d/" % port)
                return 0
    if not srv:
        print("No free port between %d and %d." % (want, want + 10))
        return 1
    PORT = srv.server_address[1]
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, "port"), "w") as f:
        f.write(str(PORT))
    with open(os.path.join(STATE, "server.pid"), "w") as f:
        f.write(str(os.getpid()))
    if a.open:
        threading.Timer(0.5, webbrowser.open, ["http://127.0.0.1:%d/" % PORT]).start()
    try:
        srv.serve_forever()
    finally:
        srv.server_close()
        try:
            os.remove(os.path.join(STATE, "server.pid"))
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
