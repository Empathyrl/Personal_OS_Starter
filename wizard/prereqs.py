"""The programs a friend needs, with official download links, and whether each is installed."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core", "app"))
from find import find  # noqa: E402,F401  (re-exported)

PREREQS = [
    {"id": "claude_plan", "name": "Claude plan (Pro or Max)", "why": "Runs every build and every dashboard job.",
     "url": "https://claude.com/pricing", "required": True, "platforms": ["win", "mac"]},
    {"id": "claude", "name": "Claude Code", "why": "The engine your OS runs on.",
     "url": "https://code.claude.com/docs/en/setup", "required": True, "platforms": ["win", "mac"]},
    {"id": "git", "name": "Git for Windows", "why": "Claude Code on Windows needs it.",
     "url": "https://git-scm.com/downloads/win", "required": True, "platforms": ["win"]},
    {"id": "python", "name": "Python 3", "why": "Runs this setup page and your dashboard.",
     "url": "https://www.python.org/downloads/", "required": True, "platforms": ["win", "mac"]},
    {"id": "obsidian", "name": "Obsidian", "why": "Reads and edits your notes vault, your OS's memory.",
     "url": "https://obsidian.md/download", "required": True, "platforms": ["win", "mac"]},
    {"id": "syncthing", "name": "Syncthing (optional)", "why": "Free sync of your notes to a phone or second PC.",
     "url": "https://syncthing.net/downloads/", "required": False, "platforms": ["win", "mac"]},
]

BUILT_IN = {"powershell", "curl", "open"}  # ship with Windows or macOS: no link needed


def platform():
    return "win" if sys.platform.startswith("win") else "mac"


def status():
    """PREREQS for this computer, each with found: True/False (None = can't be checked from here)."""
    out = []
    for p in PREREQS:
        if platform() not in p["platforms"]:
            continue
        found = None if p["id"] == "claude_plan" else bool(find(p["id"]))
        out.append(dict(p, found=found))
    return out
