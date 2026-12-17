"""Builds a minimal OS from the kit's core/ for tests that run before (or without) the full build."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

import _paths

CORE = os.path.join(_paths.KIT, "core")


def make_os(**cfg):
    tmp = tempfile.mkdtemp(prefix="oskit kit ")
    od = os.path.join(tmp, "OS")
    for sub in ("app", "hooks", "tests"):
        shutil.copytree(os.path.join(CORE, sub), os.path.join(od, sub), ignore=shutil.ignore_patterns("__pycache__"))
    vault = os.path.join(tmp, "Vault")
    os.makedirs(os.path.join(vault, "Inbox", "Daily"))
    os.makedirs(os.path.join(od, "state"))
    with open(os.path.join(od, "state", "approvals.key"), "w") as f:
        f.write("k" * 32)
    conf = {"name": "KitTestOS", "user_name": "Tester", "accent": "#5b9cf8", "theme": "dark", "port": 0,
            "os_dir": od.replace("\\", "/"), "vault": vault.replace("\\", "/"), "kit_version": "test",
            "write_scope": "all", "never_touch": [], "python": sys.executable.replace("\\", "/")}
    conf.update(cfg)
    with open(os.path.join(od, "os.json"), "w", encoding="utf-8") as f:
        json.dump(conf, f)
    return od, conf


def run_os_tests(od, pattern="test_*.py"):
    env = dict(os.environ, OSKIT_TEST_OS=od)
    p = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", os.path.join(od, "tests"), "-p", pattern],
                       capture_output=True, text=True, env=env, timeout=600)
    return p.returncode, p.stdout + p.stderr
