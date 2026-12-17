"""What the build wrote, so a rebuild never clobbers the friend's own edits or notes.

Keys look like "os:app/server.py" or "vault:Inbox/To Confirm.md" (forward slashes, relative to that root)."""
import hashlib
import json
import os
import tempfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def _atomic_write(path, data):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def resolve(roots, key):
    """Absolute path for a manifest key. Raises ValueError for anything that would leave its root."""
    root, sep, rel = key.partition(":")
    if not sep or root not in ("os", "vault") or root not in roots:
        raise ValueError("bad key: %r" % key)
    parts = rel.split("/")
    if not rel or rel.startswith("/") or ":" in rel or "\\" in rel or any(p in ("", ".", "..") for p in parts):
        raise ValueError("bad path in key: %r" % key)
    return os.path.join(roots[root], *parts)


def new_name(path):
    stem, ext = os.path.splitext(path)
    return stem + ".new" + ext


class Manifest:
    def __init__(self, path):
        self.path = path
        self.kit_version = ""
        self.files = {}

    def load(self):
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            self.kit_version = d.get("kit_version", "")
            self.files = d.get("files", {})

    def save(self):
        _atomic_write(self.path, json.dumps({"kit_version": self.kit_version, "files": self.files},
                                            indent=1, sort_keys=True).encode("utf-8"))

    def edited_files(self, roots):
        """Keys whose file on disk no longer matches what the build wrote."""
        out = []
        for key, info in sorted(self.files.items()):
            path = resolve(roots, key)
            if os.path.exists(path):
                with open(path, "rb") as f:
                    if sha(f.read()) != info["sha256"]:
                        out.append(key)
        return out


def write_tracked(m, roots, key, content, layer):
    """Write content under the never-overwrite rules. Returns what happened (see the plan, Task 3)."""
    path = resolve(roots, key)
    if not os.path.exists(path) and key.startswith("vault:") and key in m.files:
        return "kept-deleted"  # the build made this note before and the friend deleted it: leave it gone
    if not os.path.exists(path):
        _atomic_write(path, content)
        m.files[key] = {"sha256": sha(content), "layer": layer}
        return "written"
    if key.startswith("vault:"):
        return "kept-vault"
    with open(path, "rb") as f:
        current = f.read()
    if current == content:
        m.files[key] = {"sha256": sha(content), "layer": layer}
        return "unchanged"
    known = m.files.get(key)
    if known and known["sha256"] == sha(current):
        _atomic_write(path, content)
        m.files[key] = {"sha256": sha(content), "layer": layer}
        return "updated"
    _atomic_write(new_name(path), content)
    return "kept-edited"
