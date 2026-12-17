"""SessionEnd hook: one line per Claude Code session in logs/sessions.log."""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:  # noqa: BLE001
        data = {}
    os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
    with open(os.path.join(ROOT, "logs", "sessions.log"), "a", encoding="utf-8") as f:
        f.write("%s\t%s\t%s\t%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), data.get("session_id", ""),
                                      data.get("reason", ""),
                                      "dashboard" if os.environ.get("OSKIT_DASHBOARD_RUN") == "1" else "terminal"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
