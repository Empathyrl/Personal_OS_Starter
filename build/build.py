"""Builds a friend's OS from their answers: core, personal layer (Claude), self-tests, report.

progress(step, state, line) is called as it goes; state is running | ok | failed | skipped."""
import datetime
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT_DIR = os.path.dirname(HERE)
for sub in (("core", "app"), ("wizard",), ("build",)):
    p = os.path.join(KIT_DIR, *sub)
    if p not in sys.path:
        sys.path.insert(0, p)
import answers  # noqa: E402
import core  # noqa: E402
import personal  # noqa: E402
from manifest import Manifest  # noqa: E402

STEPS = ["core", "personal", "tests", "report"]
KIT_PARTS = ["wizard", "build", "core", "guide", "VERSION"]
HARD_RULES = ["Never send messages.", "Never spend money.", "Never delete files.",
              "Drafts only: nothing is sent, spent or posted without me.",
              "Never store passwords, keys, tokens or ID numbers."]
ADDONS = {
    "Email": "Email and calendar: let your OS read mail and write drafts (needs a connector; drafts only).",
    "Calendar": "Email and calendar: your daily brief can include today's events.",
    "Chat apps (Discord, Slack, Teams)": "Bot-team bridge: talk to your OS from a chat app.",
    "Spreadsheets": "Spreadsheet helpers: Claude Code can read and write .xlsx and .csv files in your OS folder.",
    "Phone": "Phone access: reach your dashboard from your phone over a private network.",
    "Coding": "Coding factory: let your OS work on code projects in their own folders.",
    "Smart home": "Smart home: possible later through a connector; not part of this kit.",
}
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def manifest_for(os_dir):
    m = Manifest(os.path.join(os_dir, "setup", "manifest.json"))
    m.load()
    return m


def plan_preview(a):
    a = answers.normalize(a)
    rules = HARD_RULES + [x if x.endswith(".") else x + "." for x in a["never"]["extra"]]
    rules += ["Never touch %s." % p for p in a["never"]["never_touch"]]
    return {"os_dir": a["build"]["os_dir"], "vault": answers.vault_dir(a),
            "agents": [personal.agent_name(ar["slug"]) for ar in a["areas"]],
            "folders": [ar["slug"] for ar in a["areas"]] + ["Inbox", "Log", "raw", "wiki", "outputs"],
            "rules": rules, "write_scope": core.write_scope(a)}


def copy_kit(kit_dir, os_dir):
    dest = os.path.join(os_dir, "setup")
    if os.path.normcase(os.path.abspath(kit_dir)) == os.path.normcase(os.path.abspath(dest)):
        return
    os.makedirs(dest, exist_ok=True)
    for part in KIT_PARTS:
        src = os.path.join(kit_dir, part)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(dest, part), dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__", "staging"))
        elif os.path.isfile(src):
            shutil.copy2(src, os.path.join(dest, part))


def run_os_tests(os_dir):
    py = core.python_paths()[0]
    env = dict(os.environ, OSKIT_TEST_OS=os_dir)
    try:
        p = subprocess.run([py, "-m", "unittest", "discover", "-s", os.path.join(os_dir, "tests")],
                           capture_output=True, text=True, env=env, timeout=900, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        return False, "The self-tests took too long."
    out = (p.stdout + p.stderr).strip()
    return p.returncode == 0, out


def count(results):
    c = {}
    for v in results.values():
        c[v] = c.get(v, 0) + 1
    return ", ".join("%d %s" % (n, k) for k, n in sorted(c.items()))


def write_report(a, os_dir, info):
    m = manifest_for(os_dir)
    roots = {"os": os_dir, "vault": answers.vault_dir(a)}
    news = []
    for root, _, files in os.walk(os_dir):
        if os.path.join(os_dir, "setup") in root:
            continue
        news += [os.path.relpath(os.path.join(root, f), os_dir) for f in files if ".new." in f]
    name = a["look"]["os_name"]
    lines = ["# %s build report (%s)" % (name, datetime.date.today().isoformat()), "",
             "Built by the OS Starter Kit %s." % m.kit_version, "",
             "## Start and stop",
             "- Start: double-click **%s** on your Desktop, or `Start.cmd` in `%s` (Mac: `Start.command`)." % (name, os_dir),
             "- Stop: `Stop.cmd` (Mac: `Stop.command`).",
             "- The dashboard opens at http://127.0.0.1:%d/ (only on this computer)." % core.DASHBOARD_PORT, "",
             "## What was built",
             "- OS folder: `%s`" % os_dir,
             "- Notes vault: `%s` (open it in Obsidian: Open folder as vault)" % roots["vault"],
             "- Helpers: %s, plus the librarian" % ", ".join(personal.agent_name(ar["slug"]) for ar in a["areas"]),
             "- Steps: " + ", ".join("%s %s" % (s, info["steps"].get(s, "-")) for s in STEPS), ""]
    if info.get("tests_summary"):
        lines += ["- Self-tests: " + info["tests_summary"], ""]
    if news:
        lines += ["## Files kept for you to review",
                  "You had edited these, so your version was kept and the new one saved beside it. Compare them, keep "
                  "what you want, then delete the `.new` file:"] + ["- `%s`" % n for n in sorted(news)] + [""]
    adds = [ADDONS[t] for t in a["tools"]["uses"] if t in ADDONS]
    if adds:
        lines += ["## Add-ons you might want later"] + ["- " + x for x in dict.fromkeys(adds)] + [""]
    if info.get("problems"):
        lines += ["## Problems"] + ["- " + p.replace("\n", " ")[:600] for p in info["problems"]]
        if info["steps"].get("personal") == "failed":
            lines += ["- To finish: fix the problem above, open your dashboard, press **My Setup**, then **Finish build**."]
        lines.append("")
    path = os.path.join(os_dir, "BUILD-REPORT.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path


def start_dashboard(os_dir):
    pyw = core.python_paths()[1]
    try:
        subprocess.Popen([pyw, os.path.join(os_dir, "app", "server.py"), "--open"], cwd=os_dir,
                         creationflags=NO_WINDOW, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def run_build(a, kit_dir, progress, only=None):
    a = answers.normalize(a)
    steps = {s: "skipped" for s in STEPS}
    info = {"steps": steps, "problems": []}
    todo = only or STEPS
    os_dir = a["build"]["os_dir"]

    def step(name, state, line=""):
        steps[name] = state if state != "running" else steps[name]
        progress(name, state, line)

    if "core" in todo:
        errs = answers.validate(a, kit_dir)
        if errs:
            step("core", "failed", "Some answers need fixing: " + "; ".join("%s: %s" % (e["field"], e["message"]) for e in errs))
            return {"ok": False, "steps": steps, "report_path": None, "errors": errs}
    m = manifest_for(os_dir)
    if "core" in todo:
        step("core", "running", "Laying down the core in %s" % os_dir)
        try:
            res = core.lay_down(a, kit_dir, m)
            copy_kit(kit_dir, os_dir)
            answers.save(os.path.join(os_dir, "setup", "answers.json"), a)
            m.save()
            step("core", "ok", "Core done: " + count(res))
        except Exception as e:  # noqa: BLE001
            step("core", "failed", "The core couldn't be written: %s" % e)
            return {"ok": False, "steps": steps, "report_path": None}
    if "personal" in todo:
        step("personal", "running", "Starting the personal layer")
        try:
            pr = personal.run_personal(a, os_dir, m, lambda line: progress("personal", "running", line))
        except Exception as e:  # noqa: BLE001
            pr = {"ok": False, "error": "The personal step hit a problem: %s" % e, "results": {}}
        m.save()
        if pr["ok"]:
            step("personal", "ok", "Personal layer done: " + count(pr["results"]))
        else:
            info["problems"].append(pr["error"] or "The personal step didn't finish.")
            step("personal", "failed", pr["error"] or "The personal step didn't finish.")
    if "tests" in todo:
        step("tests", "running", "Running the self-tests")
        ok, out = run_os_tests(os_dir)
        last = [x for x in out.splitlines() if x.startswith("Ran ") or x.startswith("OK") or x.startswith("FAILED")]
        info["tests_summary"] = " / ".join(last) or out[-200:]
        if not ok:
            info["problems"].append("Self-tests failed: " + out[-800:])
        step("tests", "ok" if ok else "failed", info["tests_summary"])
    if "report" in todo:
        try:
            path = write_report(a, os_dir, info)
            info["report_path"] = path
            if not os.environ.get("OSKIT_NO_SHORTCUT"):
                lnk = core.make_shortcut(a, os_dir)
                progress("report", "running", "Desktop shortcut: %s" % (lnk or "not made (start with Start.cmd)"))
            if not os.environ.get("OSKIT_NO_OPEN"):
                start_dashboard(os_dir)
            step("report", "ok", "Report: %s" % path)
        except Exception as e:  # noqa: BLE001
            step("report", "failed", "The report couldn't be written: %s" % e)
    ok = all(steps[s] in ("ok", "skipped") for s in STEPS) and any(steps[s] == "ok" for s in STEPS)
    return {"ok": ok, "steps": steps, "report_path": info.get("report_path")}


def finish(os_dir, progress):
    """Re-run the personal step, tests and report with the answers saved in the OS."""
    a = answers.load(os.path.join(os_dir, "setup", "answers.json"))
    return run_build(a, os.path.join(os_dir, "setup"), progress, only=["personal", "tests", "report"])


def update_core(os_dir, kit_dir, progress):
    """Bring a built OS up to a newer kit: core files and setup only. Personal files and the vault stay as they are."""
    a = answers.normalize(answers.load(os.path.join(os_dir, "setup", "answers.json")))
    a["build"]["os_dir"] = os_dir
    m = manifest_for(os_dir)
    steps = {"core": "skipped", "tests": "skipped"}
    progress("core", "running", "Updating the core from kit %s" % core.kit_version(kit_dir))
    try:
        res = core.lay_down(a, kit_dir, m)
        copy_kit(kit_dir, os_dir)
        m.save()
        steps["core"] = "ok"
        progress("core", "ok", "Core updated: " + count(res))
    except Exception as e:  # noqa: BLE001
        steps["core"] = "failed"
        progress("core", "failed", "The update couldn't be written: %s" % e)
        return {"ok": False, "steps": steps}
    ok, out = run_os_tests(os_dir)
    steps["tests"] = "ok" if ok else "failed"
    progress("tests", steps["tests"], out[-300:])
    return {"ok": ok, "steps": steps}


def find_existing():
    home = os.environ.get("OSKIT_HOME") or os.path.expanduser("~")
    out = []
    try:
        names = sorted(os.listdir(home))
    except OSError:
        return out
    for n in names:
        p = os.path.join(home, n)
        if os.path.isfile(os.path.join(p, "setup", "manifest.json")):
            out.append(p)
    return out
