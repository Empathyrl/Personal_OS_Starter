"""Runs Claude Code for the dashboard: hidden, on the friend's own Claude plan, with the OS's safety hooks."""
import os
import subprocess
import sys

from find import find

KINDS = {
    "ask": ["--model", "sonnet", "--max-turns", "15", "--disallowedTools", "Bash,PowerShell,WebFetch,WebSearch"],
    "agent": ["--model", "sonnet", "--max-turns", "60"],
    "task": ["--max-turns", "100"],
}
TIMEOUTS = {"ask": 420, "agent": 900, "task": 1800}
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def claude_bin():
    path = find("claude")
    if not path:
        raise FileNotFoundError("Claude Code isn't installed")
    return [sys.executable, path] if path.endswith(".py") else [path]


def claude_cmd(kind, cfg, extra=()):
    base = [*claude_bin(), "-p", "--output-format", "text", "--permission-mode", "acceptEdits",
            "--add-dir", cfg["vault"], "--strict-mcp-config"]
    return base + KINDS.get(kind, []) + list(extra)


def explain_failure(out):
    """A plain-English line for a failed Claude run."""
    low = (out or "").lower()
    if "login" in low or "logged in" in low or "api key" in low or "authenticat" in low:
        return "Claude Code isn't logged in. Open a terminal, type claude, and log in with your Claude account."
    if "credit" in low or "usage limit" in low or "rate limit" in low or "subscription" in low:
        return "Your Claude plan is out of usage for now, or this account has no paid plan. Try again later."
    if "max turns" in low or "max_turns" in low:
        return "Claude ran out of steps before finishing. Try again, or ask for something smaller."
    return "Claude Code stopped with an error. The details are below."


def run(cmd, cwd, timeout, env_extra=None, prompt=""):
    """(exit code, output). The prompt goes in on stdin. Never raises for a failed run."""
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "CLAUDECODE")}
    env.update(env_extra or {})
    try:
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, creationflags=NO_WINDOW)
    except OSError as e:
        return 127, "Couldn't start Claude Code: %s" % e
    try:
        out, err = p.communicate(prompt.encode("utf-8"), timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        return 124, "Claude took longer than %d minutes, so it was stopped." % (timeout // 60)
    text = out.decode("utf-8", "replace")
    if p.returncode != 0:
        text = (text + "\n" + err.decode("utf-8", "replace")).strip()
    return p.returncode, text
