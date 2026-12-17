"""The personal layer: one Claude Code run writes the friend's own files into a staging folder,
then they are applied under the never-overwrite rules. Claude never writes into the OS or vault directly."""
import datetime
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT_DIR = os.path.dirname(HERE)
for sub in (("core", "app"), ("wizard",)):
    p = os.path.join(KIT_DIR, *sub)
    if p not in sys.path:
        sys.path.insert(0, p)
import answers  # noqa: E402
import runner  # noqa: E402
from core import render  # noqa: E402
from manifest import write_tracked  # noqa: E402

TIMEOUT = 1200


agent_name = answers.agent_name


def expected_files(a):
    out = ["os/CLAUDE.md", "os/claude/skills/daily-brief/SKILL.md"]
    out += ["os/claude/agents/%s.md" % agent_name(ar["slug"]) for ar in a["areas"]]
    for ar in a["areas"]:
        s = ar["slug"]
        out += ["vault/%s/%s Hub.md" % (s, s), "vault/%s/Rules.md" % s, "vault/%s/Getting Started.md" % s]
    return out


def build_prompt(a, staging):
    with open(os.path.join(HERE, "personal-prompt.md"), encoding="utf-8") as f:
        tmpl = f.read()
    shown = {k: v for k, v in a.items() if k != "build"}
    return render(tmpl, {
        "OS_NAME": a["look"]["os_name"],
        "STAGING_DIR": staging.replace("\\", "/"),
        "OS_DIR": a["build"]["os_dir"].replace("\\", "/"),
        "VAULT": answers.vault_dir(a).replace("\\", "/"),
        "TODAY": datetime.date.today().isoformat(),
        "ANSWERS_JSON": json.dumps(shown, indent=2, ensure_ascii=False),
        "EXPECTED_FILES": "\n".join("- " + p for p in expected_files(a)),
    })


def staged_key(rel):
    root, _, rest = rel.partition("/")
    if root == "os" and rest.startswith("claude/"):
        rest = "." + rest
    return "%s:%s" % (root, rest)


def apply_staging(a, staging, m, expected):
    """Apply the expected files that exist in staging. Anything else Claude wrote there is ignored."""
    roots = {"os": a["build"]["os_dir"], "vault": answers.vault_dir(a)}
    results = {}
    for rel in expected:
        src = os.path.join(staging, *rel.split("/"))
        if os.path.isfile(src) and os.path.getsize(src) > 0:
            with open(src, "rb") as f:
                results[staged_key(rel)] = write_tracked(m, roots, staged_key(rel), f.read(), "personal")
    return results


def run_personal(a, os_dir, m, log):
    staging = os.path.join(os_dir, "setup", "staging")
    shutil.rmtree(staging, ignore_errors=True)
    os.makedirs(staging)
    expected = expected_files(a)
    res = {"ok": False, "missing": [], "results": {}, "error": None}
    try:
        cmd = [*runner.claude_bin(), "-p", "--output-format", "text", "--permission-mode", "acceptEdits",
               "--strict-mcp-config", "--model", "sonnet", "--max-turns", "60",
               "--disallowedTools", "Bash,PowerShell,WebFetch,WebSearch"]
    except FileNotFoundError:
        res["error"] = "Claude Code isn't installed. Get it from https://code.claude.com/docs/en/setup, then press Finish build."
        log(res["error"])
        return res
    log("Claude is writing your personal files (this takes a few minutes)...")
    code, out = runner.run(cmd, os_dir, TIMEOUT, {}, build_prompt(a, staging))
    if code != 0:
        res["error"] = runner.explain_failure(out) + "\n\n" + out.strip()[-1500:]
        log(res["error"])
    res["missing"] = [rel for rel in expected
                      if not (os.path.isfile(os.path.join(staging, *rel.split("/")))
                              and os.path.getsize(os.path.join(staging, *rel.split("/"))) > 0)]
    res["results"] = apply_staging(a, staging, m, expected)
    for key, what in sorted(res["results"].items()):
        log("%s: %s" % (key, what))
    if res["missing"] and not res["error"]:
        res["error"] = "Claude didn't write %d of the files: %s" % (len(res["missing"]), ", ".join(res["missing"]))
        log(res["error"])
    res["ok"] = code == 0 and not res["missing"]
    return res
