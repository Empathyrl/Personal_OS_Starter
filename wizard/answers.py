"""The questionnaire's answers: defaults, clean-up, checks, save and load. Stdlib only."""
import copy
import hashlib
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core", "hooks"))
from secrets_check import find_secret  # noqa: E402

ACCENTS = ["#5b9cf8", "#6cb8f5", "#3fbf7f", "#e3a33b", "#ef5a5a", "#b48cf2"]
NEVER_PRESETS = ["never send messages", "never spend money", "never delete files"]
AREA_PRESETS = ["Work", "School", "Side business", "Health and fitness", "Money and budget", "Home and family",
                "Gaming", "Creative"]
BRIEF_ITEMS = ["To-dos from my Inbox", "My To Confirm list", "A check-in per area", "Anything waiting on Approvals",
               "A short quote"]
TOOL_OPTIONS = ["Email", "Calendar", "Chat apps (Discord, Slack, Teams)", "Spreadsheets", "Phone",
                "Coding", "Smart home"]
MAX_AREAS = 8
OS_NAMES = {"inbox", "log", "raw", "wiki", "outputs", "librarian"}  # vault scaffold folders, core helper
RESERVED = {"CON", "PRN", "AUX", "NUL"} | {"COM%d" % i for i in range(1, 10)} | {"LPT%d" % i for i in range(1, 10)}


def default_answers():
    return {
        "about": {"name": "", "call_me": "", "location": "", "job": "", "answer_length": "short", "tone": "",
                  "interests": ""},
        "areas": [],
        "notes": {"mode": "new", "path": os.path.join(os.path.expanduser("~"), "Documents"), "vault_name": "",
                  "edit_existing": False},
        "brief": {"enabled": True, "items": BRIEF_ITEMS[:3], "extra": ""},
        "tools": {"uses": [], "other": ""},
        "never": {"presets": list(NEVER_PRESETS), "extra": [], "never_touch": []},
        "look": {"os_name": "", "accent": ACCENTS[0], "theme": "dark"},
        "build": {"os_dir": ""},
    }


def slug(name):
    """A folder/file name that is safe on Windows and Mac."""
    s = str(name or "")
    s = re.sub(r"\s*:\s*", " - ", s)
    s = re.sub(r"\s*[/\\]\s*", "-", s)
    s = re.sub(r'[<>"|?*\x00-\x1f]', "", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    if s.upper() in RESERVED:
        s += "_"
    return s or "Area"


def agent_name(area_slug):
    """The area helper's file name: lowercase letters, numbers and hyphens (Claude Code's rule for agent names)."""
    base = re.sub(r"[^a-z0-9]+", "-", str(area_slug).lower()).strip("-")
    return base or "area-" + hashlib.sha1(str(area_slug).encode("utf-8")).hexdigest()[:6]


def _full(p):
    """Expand ~ and tidy a folder path; relative paths stay relative so validate() can refuse them."""
    return os.path.normpath(os.path.expanduser(p)) if p else p


def _strip(v):
    if isinstance(v, str):
        return v.strip()
    if isinstance(v, list):
        return [_strip(x) for x in v]
    if isinstance(v, dict):
        return {k: _strip(x) for k, x in v.items()}
    return v


def normalize(a):
    """Fill defaults, lock the never-do presets, slug the areas, default the OS folder."""
    a = _strip(copy.deepcopy(a or {}))
    out = default_answers()
    for sec, val in a.items():
        if sec in out and isinstance(out[sec], dict) and isinstance(val, dict):
            out[sec].update({k: v for k, v in val.items() if k in out[sec]})
        elif sec == "areas" and isinstance(val, list):
            out["areas"] = [{"name": str(x.get("name", "")), "help": str(x.get("help", ""))}
                            for x in val if isinstance(x, dict)]
    for ar in out["areas"]:
        ar["slug"] = slug(ar["name"])
    out["never"]["presets"] = list(NEVER_PRESETS)
    for k in ("extra", "never_touch"):
        out["never"][k] = [str(x) for x in (out["never"][k] or []) if str(x).strip()]
    out["never"]["never_touch"] = [_full(x) for x in out["never"]["never_touch"]]
    out["notes"]["path"] = _full(out["notes"]["path"])
    out["build"]["os_dir"] = _full(out["build"]["os_dir"])
    out["notes"]["edit_existing"] = bool(out["notes"]["edit_existing"])
    out["brief"]["enabled"] = bool(out["brief"]["enabled"])
    if not out["build"]["os_dir"]:
        name = re.sub(r"\s+", "", out["look"]["os_name"]) or "MyOS"
        out["build"]["os_dir"] = os.path.join(os.path.expanduser("~"), slug(name))
    return out


def vault_dir(a):
    n = a["notes"]
    return n["path"] if n["mode"] == "existing" else os.path.join(n["path"], slug(n["vault_name"]))


def _norm(p):
    return os.path.normcase(os.path.realpath(os.path.abspath(os.path.expanduser(p))))


def _inside(child, parent):
    c, p = _norm(child), _norm(parent)
    return c == p or c.startswith(p.rstrip("\\/") + os.sep)


def _leaves(v, path=""):
    if isinstance(v, dict):
        for k, x in v.items():
            yield from _leaves(x, "%s.%s" % (path, k) if path else k)
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from _leaves(x, "%s.%d" % (path, i))
    elif isinstance(v, str):
        yield path, v


def _has_files(folder):
    try:
        return bool(os.listdir(folder))
    except OSError:
        return False


def _made_by(os_dir, vault):
    """True when the OS folder is an earlier build that made this vault (a rebuild may reuse it)."""
    try:
        with open(os.path.join(os_dir, "os.json"), encoding="utf-8") as f:
            return _norm(json.load(f).get("vault", "")) == _norm(vault)
    except (OSError, ValueError, AttributeError, TypeError):
        return False


def validate(a, kit_dir):
    """List of {"field", "message"}; empty means good to build. Expects normalize()d answers."""
    errs = []

    def err(field, msg):
        errs.append({"field": field, "message": msg})

    for field, text in _leaves(a):
        hit = find_secret(text)
        if hit:
            err(field, "This looks like a %s. Leave secrets out; the OS never needs them." % hit)
    if not a["about"]["name"]:
        err("about.name", "Add your name.")
    if a["about"]["answer_length"] not in ("short", "detailed"):
        err("about.answer_length", "Pick short or detailed.")
    areas = a["areas"]
    if not 1 <= len(areas) <= MAX_AREAS:
        err("areas", "Pick between 1 and %d areas." % MAX_AREAS)
    seen = set()
    for i, ar in enumerate(areas):
        if not ar["name"]:
            err("areas.%d.name" % i, "Give this area a name.")
            continue
        key, helper = ar["slug"].lower(), agent_name(ar["slug"])
        if key in OS_NAMES or helper in OS_NAMES:
            err("areas.%d.name" % i, "Your OS already uses that name (Inbox, Log, raw, wiki, outputs, Librarian). "
                                     "Pick another.")
        elif key in seen or ("agent", helper) in seen:
            err("areas.%d.name" % i, "Two areas end up with the same folder or helper name. Rename one.")
        seen.update({key, ("agent", helper)})
    for i, folder in enumerate(a["never"]["never_touch"]):
        if not os.path.isabs(folder):
            err("never.never_touch", r"Use full folder paths, like C:\Users\you\Documents\Taxes (line %d)." % (i + 1))
    n = a["notes"]
    if n["mode"] not in ("existing", "new"):
        err("notes.mode", "Pick an existing vault or a new one.")
    elif n["path"] and not os.path.isabs(n["path"]):
        err("notes.path", r"Pick a full folder path, like C:\Users\you\Documents.")
    elif n["mode"] == "existing":
        if not n["path"] or not os.path.isdir(n["path"]):
            err("notes.path", "That folder doesn't exist. Pick the folder your Obsidian vault is in.")
    else:
        if not n["path"] or not os.path.isdir(n["path"]):
            err("notes.path", "Pick a folder that exists; the new vault goes inside it.")
        if not n["vault_name"]:
            err("notes.vault_name", "Name your new vault.")
        elif n["path"] and _has_files(vault_dir(a)) and not _made_by(a["build"]["os_dir"], vault_dir(a)):
            err("notes.vault_name", "A folder with that name already has files in it. To use those notes, pick "
                                    "\"Use my existing vault\". Otherwise pick another name.")
    look = a["look"]
    if not re.fullmatch(r"[A-Za-z0-9 ]{1,24}", look["os_name"] or ""):
        err("look.os_name", "Use 1 to 24 letters, numbers or spaces.")
    if look["accent"] not in ACCENTS:
        err("look.accent", "Pick one of the colors shown.")
    if look["theme"] not in ("dark", "light"):
        err("look.theme", "Pick dark or light.")
    od = a["build"]["os_dir"]
    if not od or not os.path.isabs(os.path.expanduser(od)):
        err("build.os_dir", "Pick a full folder path for your OS.")
    else:
        vd = vault_dir(a) if n["path"] else ""
        if _inside(od, kit_dir):
            err("build.os_dir", "Put your OS outside the starter kit folder.")
        elif vd and (_inside(od, vd) or _inside(vd, od)):
            err("build.os_dir", "Keep your OS folder and your notes vault separate.")
        elif os.path.isdir(od) and os.listdir(od) and not os.path.isfile(os.path.join(od, "setup", "manifest.json")):
            err("build.os_dir", "That folder already has other files in it. Pick an empty or new folder.")
    return errs


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(path, a):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(a, f, indent=2)
    os.replace(tmp, path)
