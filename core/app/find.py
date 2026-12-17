"""The one place the kit and the OS look up an outside program. Every id here is on the setup checklist."""
import os
import shutil
import sys


def _first(paths):
    for p in paths:
        if p and os.path.exists(p):
            return p
    return None


def find(program_id):
    """Full path to the program, or None if it isn't installed."""
    home = os.path.expanduser("~")
    local = os.environ.get("LOCALAPPDATA", "")
    if program_id == "claude":
        env = os.environ.get("OSKIT_CLAUDE")
        if env:
            return env if os.path.exists(env) else None
        return shutil.which("claude") or _first([os.path.join(home, ".local", "bin", "claude.exe"),
                                                 os.path.join(home, ".local", "bin", "claude")])
    if program_id == "git":
        return shutil.which("git") or _first([r"C:\Program Files\Git\cmd\git.exe"])
    if program_id == "obsidian":
        return _first([os.path.join(local, "Programs", "Obsidian", "Obsidian.exe") if local else "",
                       os.path.join(local, "Obsidian", "Obsidian.exe") if local else "",
                       "/Applications/Obsidian.app"])
    if program_id == "syncthing":
        return shutil.which("syncthing")
    if program_id == "python":
        return sys.executable
    if program_id in ("powershell", "curl"):
        return shutil.which(program_id)
    if program_id == "open":
        return shutil.which("open")
    raise ValueError("unknown program: %s" % program_id)
