"""Approvals: cards for steps a dashboard run wants to take that need the friend's yes.

Stored as JSON lines in state/approvals.jsonl; the last record for an id wins.
handle() holds the HTTP routes, shared by the dashboard server and the self-tests."""
import hmac
import json
import os
import threading
import time
import uuid

_LOCK = threading.Lock()


class Store:
    def __init__(self, state_dir):
        self.path = os.path.join(state_dir, "approvals.jsonl")
        os.makedirs(state_dir, exist_ok=True)

    def _all(self):
        recs = {}
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            r = json.loads(line)
                        except ValueError:
                            continue
                        recs[r["id"]] = dict(recs.get(r["id"], {}), **r)
        return recs

    def _append(self, rec):
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")

    def create(self, tool, summary, detail):
        rid = uuid.uuid4().hex[:12]
        with _LOCK:
            self._append({"id": rid, "tool": str(tool)[:80], "summary": str(summary)[:500],
                          "detail": str(detail)[:6000], "status": "pending", "created": time.time()})
        return rid

    def get(self, rid):
        return self._all().get(rid)

    def _settle(self, rid, status):
        with _LOCK:
            r = self._all().get(rid)
            if not r or r["status"] != "pending":
                return False
            self._append({"id": rid, "status": status, "decided": time.time()})
            return True

    def decide(self, rid, decision):
        if decision not in ("approve", "deny"):
            return False
        return self._settle(rid, "approved" if decision == "approve" else "denied")

    def expire(self, rid):
        return self._settle(rid, "timed-out")

    def pending(self):
        return sorted((r for r in self._all().values() if r["status"] == "pending"), key=lambda r: r["created"])

    def history(self, n=50):
        done = [r for r in self._all().values() if r["status"] != "pending"]
        return sorted(done, key=lambda r: r.get("decided", 0), reverse=True)[:n]


def _bearer_ok(headers, key):
    got = (headers.get("Authorization") or "").replace("Bearer ", "", 1).strip()
    return bool(key) and hmac.compare_digest(got.encode(), key.encode())


def handle(store, method, path, headers, body, key):
    """(status, data) for an approvals route, or None if the path isn't one.
    Hook routes need the Bearer key; page routes are guarded by the server (X-OS header, Host check)."""
    path = path.split("?", 1)[0].rstrip("/")
    parts = path.split("/")  # ['', 'api', 'approvals', id, action]
    if parts[:3] != ["", "api", "approvals"]:
        return None
    if method == "GET" and len(parts) == 3:
        return 200, {"pending": store.pending(), "history": store.history()}
    if method == "POST" and len(parts) == 4 and parts[3] == "new":
        if not _bearer_ok(headers, key):
            return 403, {"error": "key required"}
        return 200, {"id": store.create(body.get("tool", ""), body.get("summary", ""), body.get("detail", ""))}
    if len(parts) >= 4:
        rid = parts[3]
        if method == "GET" and len(parts) == 4:
            if not _bearer_ok(headers, key):
                return 403, {"error": "key required"}
            r = store.get(rid)
            return (200, r) if r else (404, {"error": "no such card"})
        if method == "POST" and len(parts) == 5 and parts[4] == "timeout":
            if not _bearer_ok(headers, key):
                return 403, {"error": "key required"}
            return 200, {"ok": store.expire(rid)}
        if method == "POST" and len(parts) == 5 and parts[4] == "decide":
            return 200, {"ok": store.decide(rid, body.get("decision"))}
    return 404, {"error": "not found"}
