"""A stand-in for `claude -p` so tests never spend anyone's Claude plan.

Reads the prompt from stdin. Logs argv and a few env values to $OSKIT_FAKE_LOG (JSON lines).
  OSKIT_FAKE_FAIL=1            -> exit 1 with a not-logged-in error
  prompt has OSKIT-PERSONAL-BUILD -> write every EXPECTED_FILES path under STAGING_DIR (skip $OSKIT_FAKE_SKIP)
  prompt mentions daily-brief  -> write <vault>/Inbox/Daily/<today>.md (vault from --add-dir)
  otherwise                    -> print an answer that cites a note"""
import datetime
import json
import os
import re
import sys


def main():
    args = sys.argv[1:]
    prompt = sys.stdin.read() if not sys.stdin.isatty() else ""
    log = os.environ.get("OSKIT_FAKE_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps({"argv": args, "cwd": os.getcwd(), "prompt": prompt[:4000],
                                "has_api_key": "ANTHROPIC_API_KEY" in os.environ,
                                "dashboard_run": os.environ.get("OSKIT_DASHBOARD_RUN")}) + "\n")
    if os.environ.get("OSKIT_FAKE_FAIL") == "1":
        sys.stderr.write("Invalid API key · Please run /login\n")
        print("Not logged in · Please run /login")
        return 1
    if "OSKIT-PERSONAL-BUILD" in prompt:
        staging = re.search(r"STAGING_DIR:\s*(.+)", prompt).group(1).strip()
        block = prompt.split("EXPECTED_FILES:", 1)[1]
        skip = os.environ.get("OSKIT_FAKE_SKIP", "")
        for line in block.splitlines():
            m = re.match(r"\s*-\s+(\S.*\.md)\s*$", line)
            if not m:
                if line.strip() and not line.strip().startswith("-") and "END_FILES" in line:
                    break
                continue
            rel = m.group(1).strip()
            if rel == skip:
                continue
            path = os.path.join(staging, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write("# %s\n\nWritten by the fake Claude for tests.\n" % os.path.basename(rel)[:-3])
        print("Wrote the personal layer.")
        return 0
    if "daily-brief" in prompt:
        vault = args[args.index("--add-dir") + 1]
        today = datetime.date.today().isoformat()
        d = os.path.join(vault, "Inbox", "Daily")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, today + ".md"), "w", encoding="utf-8") as f:
            f.write("# Brief %s\n\n- Fake brief item\n" % today)
        print("Wrote today's brief.")
        return 0
    print("Answer from [[Inbox/To Confirm]].")
    return 0


if __name__ == "__main__":
    sys.exit(main())
