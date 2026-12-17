"""Lays down the fixed core of a friend's OS from the kit's core/ folder: the same for everyone.

Files ending .tmpl are filled in from the answers ({{KEY}} tokens); everything else is copied as is.
core/vault/** goes to the notes vault; the rest goes to the OS folder. All writes go through the manifest rules."""
import datetime
import json
import os
import re
import secrets
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT_DIR = os.path.dirname(HERE)
for sub in (("core", "app"), ("wizard",)):
    p = os.path.join(KIT_DIR, *sub)
    if p not in sys.path:
        sys.path.insert(0, p)
import answers  # noqa: E402
from find import find  # noqa: E402
from manifest import write_tracked  # noqa: E402

TOKEN = re.compile(r"\{\{([A-Z_]+)\}\}")
DASHBOARD_PORT = 8780
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def render(text, values, json_mode=False):
    """Fill {{KEY}} tokens. In json_mode, strings are JSON-escaped (keys ending _JSON and numbers go in as is)."""
    def sub(m):
        k = m.group(1)
        if k not in values:
            raise ValueError("no value for {{%s}}" % k)
        v = values[k]
        if json_mode and isinstance(v, str) and not k.endswith("_JSON"):
            return json.dumps(v)[1:-1]
        return str(v)

    return TOKEN.sub(sub, text)  # every token in the template must have a value; values are never re-scanned


def fwd(p):
    return str(p).replace("\\", "/")


def python_paths():
    """(python with a console, for hooks and tests; pythonw if there is one, for hidden launches)."""
    exe = sys.executable
    d, base = os.path.split(exe)
    if base.lower() == "pythonw.exe" and os.path.exists(os.path.join(d, "python.exe")):
        exe = os.path.join(d, "python.exe")
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    return exe, (pyw if os.path.exists(pyw) else exe)


def kit_version(kit_dir):
    with open(os.path.join(kit_dir, "VERSION"), encoding="utf-8") as f:
        return f.read().strip()


def write_scope(a):
    if a["notes"]["mode"] == "new" or a["notes"]["edit_existing"]:
        return "all"
    return [ar["slug"] for ar in a["areas"]] + ["Inbox", "Log", "raw", "wiki", "outputs"]


def values_for(a, kit_dir):
    py, pyw = python_paths()
    areas_md = "\n".join("- [[%s/%s Hub|%s]]: %s" % (ar["slug"], ar["slug"], ar["name"], ar["help"] or "")
                         for ar in a["areas"]) or "- (none yet)"
    return {
        "NAME": a["look"]["os_name"],
        "USER_NAME": a["about"]["call_me"] or a["about"]["name"],
        "ACCENT": a["look"]["accent"],
        "THEME": a["look"]["theme"],
        "PORT": DASHBOARD_PORT,
        "OS_DIR": fwd(a["build"]["os_dir"]),
        "VAULT": fwd(answers.vault_dir(a)),
        "KIT_VERSION": kit_version(kit_dir),
        "WRITE_SCOPE_JSON": json.dumps(write_scope(a)),
        "NEVER_TOUCH_JSON": json.dumps([fwd(os.path.abspath(os.path.expanduser(p))) for p in a["never"]["never_touch"]]),
        "PYTHON": fwd(py),
        "PYTHONW_WIN": pyw.replace("/", "\\"),
        "AREAS_MD": areas_md,
        "TODAY": datetime.date.today().isoformat(),
    }


def core_files(kit_dir):
    """(manifest key, source path, is_template) for every file in core/."""
    base = os.path.join(kit_dir, "core")
    out = []
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for fn in sorted(files):
            src = os.path.join(root, fn)
            rel = os.path.relpath(src, base).replace(os.sep, "/")
            tmpl = rel.endswith(".tmpl")
            if tmpl:
                rel = rel[:-5]
            key = "vault:" + rel[len("vault/"):] if rel.startswith("vault/") else "os:" + rel
            out.append((key, src, tmpl))
    return out


def lay_down(a, kit_dir, m):
    """Write the core into the OS folder and vault. Returns {manifest key: what happened}."""
    od, vault = a["build"]["os_dir"], answers.vault_dir(a)
    roots = {"os": od, "vault": vault}
    vals = values_for(a, kit_dir)
    results = {}
    for key, src, tmpl in core_files(kit_dir):
        if m.files.get(key, {}).get("layer") == "personal":
            results[key] = "kept-personal"  # the personal layer owns this file now (CLAUDE.md, daily-brief)
            continue
        with open(src, "rb") as f:
            data = f.read()
        if tmpl:
            data = render(data.decode("utf-8"), vals, json_mode=src.endswith(".json.tmpl")).encode("utf-8")
        results[key] = write_tracked(m, roots, key, data, "core")
    for ar in a["areas"]:
        os.makedirs(os.path.join(vault, ar["slug"]), exist_ok=True)
    os.makedirs(os.path.join(vault, "Inbox", "Daily"), exist_ok=True)
    keyfile = os.path.join(od, "state", "approvals.key")
    if not os.path.exists(keyfile):
        os.makedirs(os.path.dirname(keyfile), exist_ok=True)
        with open(keyfile, "w") as f:
            f.write(secrets.token_hex(16))
    m.kit_version = vals["KIT_VERSION"]
    return results


def make_shortcut(a, os_dir):
    """Desktop shortcut to Start.cmd on Windows. Returns its path, or None (Mac, or it couldn't be made)."""
    if not sys.platform.startswith("win"):
        return None
    ps = find("powershell")
    if not ps:
        return None
    env = dict(os.environ, OSKIT_LNK_NAME=a["look"]["os_name"] + ".lnk", OSKIT_LNK_DIR=os_dir,
               OSKIT_LNK_TARGET=os.path.join(os_dir, "Start.cmd"))
    script = (
        "$d = if ($env:OSKIT_DESKTOP) { $env:OSKIT_DESKTOP } else { [Environment]::GetFolderPath('Desktop') };"
        "$p = Join-Path $d $env:OSKIT_LNK_NAME;"
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($p);"
        "$s.TargetPath = $env:OSKIT_LNK_TARGET; $s.WorkingDirectory = $env:OSKIT_LNK_DIR; $s.WindowStyle = 7;"
        "$s.IconLocation = \"$env:SystemRoot\\System32\\shell32.dll,13\"; $s.Save(); Write-Output $p")
    try:
        p = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, text=True,
                           env=env, timeout=60, creationflags=NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        return None
    path = p.stdout.strip().splitlines()[-1] if p.returncode == 0 and p.stdout.strip() else ""
    return path if path and os.path.exists(path) else None
