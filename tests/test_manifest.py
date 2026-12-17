import os
import tempfile
import unittest

import _paths  # noqa: F401
from manifest import Manifest, write_tracked


class Tracked(unittest.TestCase):
    def setUp(self):
        t = tempfile.mkdtemp()
        self.roots = {"os": os.path.join(t, "OS"), "vault": os.path.join(t, "Vault")}
        os.makedirs(self.roots["vault"])
        self.m = Manifest(os.path.join(self.roots["os"], "setup", "manifest.json"))

    def p(self, root, rel):
        return os.path.join(self.roots[root], *rel.split("/"))

    def read(self, root, rel):
        with open(self.p(root, rel), "rb") as f:
            return f.read()

    def test_new_file_written_and_recorded(self):
        self.assertEqual(write_tracked(self.m, self.roots, "os:app/x.txt", b"one", "core"), "written")
        self.assertEqual(self.read("os", "app/x.txt"), b"one")
        self.assertEqual(self.m.files["os:app/x.txt"]["layer"], "core")
        self.m.save()
        m2 = Manifest(self.m.path)
        m2.load()
        self.assertIn("os:app/x.txt", m2.files)

    def test_unedited_os_file_is_updated(self):
        write_tracked(self.m, self.roots, "os:a.txt", b"one", "core")
        self.assertEqual(write_tracked(self.m, self.roots, "os:a.txt", b"two", "core"), "updated")
        self.assertEqual(self.read("os", "a.txt"), b"two")

    def test_same_bytes_unchanged(self):
        write_tracked(self.m, self.roots, "os:a.txt", b"one", "core")
        self.assertEqual(write_tracked(self.m, self.roots, "os:a.txt", b"one", "core"), "unchanged")

    def test_edited_os_file_kept_and_new_written(self):
        write_tracked(self.m, self.roots, "os:CLAUDE.md", b"v1", "personal")
        with open(self.p("os", "CLAUDE.md"), "wb") as f:
            f.write(b"my edit")
        self.assertEqual(write_tracked(self.m, self.roots, "os:CLAUDE.md", b"v2", "personal"), "kept-edited")
        self.assertEqual(self.read("os", "CLAUDE.md"), b"my edit")
        self.assertEqual(self.read("os", "CLAUDE.new.md"), b"v2")

    def test_unknown_existing_os_file_kept(self):
        os.makedirs(self.roots["os"])
        with open(self.p("os", "notes.txt"), "wb") as f:
            f.write(b"theirs")
        self.assertEqual(write_tracked(self.m, self.roots, "os:notes.txt", b"ours", "core"), "kept-edited")
        self.assertEqual(self.read("os", "notes.txt"), b"theirs")
        self.assertEqual(self.read("os", "notes.new.txt"), b"ours")

    def test_vault_file_never_overwritten(self):
        os.makedirs(self.p("vault", "Inbox"))
        with open(self.p("vault", "Inbox/To Confirm.md"), "wb") as f:
            f.write(b"their list")
        self.assertEqual(write_tracked(self.m, self.roots, "vault:Inbox/To Confirm.md", b"ours", "core"), "kept-vault")
        self.assertEqual(self.read("vault", "Inbox/To Confirm.md"), b"their list")
        self.assertFalse(os.path.exists(self.p("vault", "Inbox/To Confirm.new.md")))

    def test_vault_note_the_friend_deleted_stays_deleted(self):
        self.assertEqual(write_tracked(self.m, self.roots, "vault:Work/Getting Started.md", b"hi", "personal"), "written")
        os.remove(self.p("vault", "Work/Getting Started.md"))
        self.assertEqual(write_tracked(self.m, self.roots, "vault:Work/Getting Started.md", b"hi", "personal"),
                         "kept-deleted")
        self.assertFalse(os.path.exists(self.p("vault", "Work/Getting Started.md")))

    def test_vault_file_written_when_missing(self):
        self.assertEqual(write_tracked(self.m, self.roots, "vault:Work/Rules.md", b"r", "personal"), "written")
        self.assertEqual(write_tracked(self.m, self.roots, "vault:Work/Rules.md", b"r2", "personal"), "kept-vault")
        self.assertEqual(self.read("vault", "Work/Rules.md"), b"r")

    def test_paths_cannot_escape_roots(self):
        for key in ("os:../x", "vault:../../x", "os:/abs", "other:x", "os:C:/x"):
            with self.assertRaises(ValueError, msg=key):
                write_tracked(self.m, self.roots, key, b"x", "core")

    def test_edited_files_lists_changed(self):
        write_tracked(self.m, self.roots, "os:a.txt", b"one", "core")
        write_tracked(self.m, self.roots, "os:b.txt", b"two", "core")
        with open(self.p("os", "b.txt"), "wb") as f:
            f.write(b"changed")
        self.assertEqual(self.m.edited_files(self.roots), ["os:b.txt"])


if __name__ == "__main__":
    unittest.main()
