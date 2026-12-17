"""Reads this OS's settings (os.json). Every path comes from here, never hard-coded."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(os_dir=None):
    path = os.path.join(os_dir or ROOT, "os.json")
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    cfg.setdefault("write_scope", "all")
    cfg.setdefault("never_touch", [])
    return cfg


def norm(p):
    """Comparable form of a path: forward slashes, git-bash /c/ -> c:/, lower case on Windows."""
    p = str(p or "").replace("\\", "/")
    if len(p) >= 3 and p[0] == "/" and p[1].isalpha() and p[2] == "/":
        p = p[1] + ":" + p[2:]
    if p and not os.path.isabs(p.replace("/", os.sep)) and not (len(p) > 1 and p[1] == ":"):
        p = os.path.join(os.getcwd(), p).replace("\\", "/")
    p = os.path.normpath(p).replace("\\", "/")
    return p.lower() if os.name == "nt" else p


def inside(path, folder):
    a, b = norm(path), norm(folder).rstrip("/")
    return a == b or a.startswith(b + "/")
