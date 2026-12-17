"""PreToolUse gate for commands and web steps in dashboard runs (claude -p started by the dashboard).

Headless runs can't show a permission prompt, so each step becomes an Approvals card on the dashboard.
Approve -> allow. Deny, no answer in 10 minutes, or dashboard not running -> deny, with the reason.
Outside dashboard runs (OSKIT_DASHBOARD_RUN not set) it does nothing, so normal Claude Code prompts apply."""
import json
import os
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "app"))
try:  # a broken file must deny, not crash (a crash would let the step through)
    import config  # noqa: E402
    LOAD_ERROR = None
except Exception as e:  # noqa: BLE001
    LOAD_ERROR = e


def dashboard_port(cfg):
    """Where the dashboard really is: the port it gave this run, else state/port, else os.json (it moves if busy)."""
    if os.environ.get("OSKIT_PORT", "").isdigit():
        return int(os.environ["OSKIT_PORT"])
    try:
        with open(os.path.join(config.ROOT, "state", "port"), encoding="utf-8") as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return int(cfg["port"])


def _call(cfg, key, method, path, body=None, timeout=10):
    data = json.dumps(body).encode() if body is not None else None
    rq = urllib.request.Request("http://127.0.0.1:%d%s" % (dashboard_port(cfg), path), data=data, method=method,
                                headers={"Content-Type": "application/json", "X-OS": "1",
                                         "Authorization": "Bearer " + key})
    with urllib.request.urlopen(rq, timeout=timeout) as r:
        return json.load(r)


def ask_approval(cfg, tool, summary, detail):
    """Put up a card and wait for the friend. Returns ("allow"|"deny", reason)."""
    wait = float(os.environ.get("OSKIT_APPROVAL_WAIT") or 600)
    poll = float(os.environ.get("OSKIT_APPROVAL_POLL") or 2)
    try:
        with open(os.path.join(config.ROOT, "state", "approvals.key")) as f:
            key = f.read().strip()
        rid = _call(cfg, key, "POST", "/api/approvals/new", {"tool": tool, "summary": summary, "detail": detail})["id"]
    except (OSError, urllib.error.URLError, ValueError, KeyError):
        return "deny", "Your OS dashboard isn't running, so this can't be approved."
    end = time.time() + wait
    while time.time() < end:
        time.sleep(min(poll, max(0.05, end - time.time())))
        try:
            st = _call(cfg, key, "GET", "/api/approvals/" + rid).get("status")
        except (OSError, urllib.error.URLError, ValueError):
            continue
        if st == "approved":
            return "allow", "Approved on the dashboard."
        if st in ("denied", "timed-out"):
            return "deny", "Denied on the dashboard. Don't try another way around it; say what you needed instead."
    try:
        _call(cfg, key, "POST", "/api/approvals/%s/timeout" % rid, {})
    except (OSError, urllib.error.URLError, ValueError):
        pass
    return "deny", "Nobody answered the Approvals card within %d minutes, so the answer is no." % max(1, int(wait // 60))


def describe(tool, inp):
    inp = inp if isinstance(inp, dict) else {}
    if tool in ("Bash", "PowerShell"):
        cmd = str(inp.get("command", ""))
        why = str(inp.get("description", ""))
        return (cmd.splitlines() or [tool])[0][:300], cmd[:3000] + ("\n\nWhy: " + why if why else "")
    if tool == "WebFetch":
        return "Open " + str(inp.get("url", ""))[:300], str(inp.get("url", "")) + "\n\n" + str(inp.get("prompt", ""))[:600]
    if tool == "WebSearch":
        return "Search the web: " + str(inp.get("query", ""))[:300], str(inp.get("query", ""))
    return tool, json.dumps(inp, indent=1, default=str)[:3000]


def out(decision, reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision,
                                             "permissionDecisionReason": reason}}))


def main():
    if os.environ.get("OSKIT_DASHBOARD_RUN") != "1":
        return 0
    if LOAD_ERROR is not None:
        out("deny", "The approvals gate couldn't load (%s), so the answer is no. Open My Setup and press Update "
                    "to repair it." % type(LOAD_ERROR).__name__)
        return 0
    try:
        data = json.load(sys.stdin)
        cfg = config.load()
        tool = data.get("tool_name", "")
        summary, detail = describe(tool, data.get("tool_input"))
        out(*ask_approval(cfg, tool, summary, detail))
    except Exception as e:  # noqa: BLE001  fail closed
        out("deny", "The approvals gate hit a problem (%s), so the answer is no." % type(e).__name__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
