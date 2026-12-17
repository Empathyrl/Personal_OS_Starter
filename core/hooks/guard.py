"""PreToolUse guard for file writes (Write, Edit, MultiEdit, NotebookEdit). Paths come from os.json.

1. Secret-looking text going into the OS folder or the vault -> blocked (always).
2. Anything inside a never-touch folder -> blocked (always).
3. In dashboard runs: a vault write outside the write scope, a write to the OS folder itself (so a task or a
   web clip can't switch the safety core off), or any write outside the vault becomes an Approvals card.
Exit 2 blocks (stderr goes to Claude). Any unexpected error blocks too."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "app"))
try:  # a broken file must block, not crash (a crash would let the write through)
    import config  # noqa: E402
    from secrets_check import find_secret  # noqa: E402
    LOAD_ERROR = None
except Exception as e:  # noqa: BLE001
    LOAD_ERROR = e


def block(msg):
    sys.stderr.write("Blocked by your OS guard: " + msg + "\n")
    return 2


def texts(ti):
    parts = [ti.get("content"), ti.get("new_string"), ti.get("new_source")]
    for e in ti.get("edits") or []:
        if isinstance(e, dict):
            parts.append(e.get("new_string"))
    return "\n".join(p for p in parts if isinstance(p, str))


def check(data, cfg):
    ti = data.get("tool_input") or {}
    path = ti.get("file_path") or ti.get("notebook_path") or ""
    if not path:
        return 0
    in_os, in_vault = config.inside(path, cfg["os_dir"]), config.inside(path, cfg["vault"])
    if in_os or in_vault:
        hit = find_secret(texts(ti))
        if hit:
            return block("the text looks like it contains a %s. Never store passwords, keys, tokens or ID numbers. "
                         "Remove it (for example write 'on file') and try again." % hit)
    for folder in cfg.get("never_touch") or []:
        if folder and config.inside(path, folder):
            return block("%s is in a folder you told your OS to never touch." % path)
    if os.environ.get("OSKIT_DASHBOARD_RUN") != "1":
        return 0
    need_card = False
    if in_vault:
        scope = cfg.get("write_scope", "all")
        if scope != "all":
            need_card = not any(config.inside(path, cfg["vault"].rstrip("/") + "/" + f) for f in scope)
    else:  # the OS's own files (rulebook, hooks, settings, skills) or anywhere else on the PC
        need_card = True
    if not need_card:
        return 0
    import gate
    shown = path.replace("\\", "/")
    decision, reason = gate.ask_approval(cfg, data.get("tool_name", "Write"), "%s %s" % (data.get("tool_name", "Write"), shown),
                                         shown + "\n\n" + texts(ti)[:1500])
    if decision == "allow":
        gate.out("allow", reason)
        return 0
    return block(reason)


def main():
    if LOAD_ERROR is not None:
        return block("the guard couldn't load (%s), so this write was stopped. Open My Setup and press Update "
                     "to repair it." % type(LOAD_ERROR).__name__)
    try:
        data = json.load(sys.stdin)
        return check(data, config.load())
    except Exception as e:  # noqa: BLE001  fail closed
        return block("the guard hit a problem (%s), so this write was stopped." % type(e).__name__)


if __name__ == "__main__":
    sys.exit(main())
