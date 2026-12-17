import os
import tempfile
import unittest

import _paths  # noqa: F401
import answers
from secrets_check import find_secret


def good(tmp):
    a = answers.default_answers()
    a["about"]["name"] = "Jordan Rivera"
    a["areas"] = [{"name": "Work", "help": "Plan my week"}, {"name": "Gaming", "help": "Track my backlog"}]
    a["notes"] = {"mode": "new", "path": tmp, "vault_name": "Jordan Vault", "edit_existing": False}
    a["look"]["os_name"] = "JordanOS"
    a["build"]["os_dir"] = os.path.join(tmp, "JordanOS")
    return a


class SecretCheck(unittest.TestCase):
    def test_find_secret_labels(self):
        self.assertEqual(find_secret("ssn 123-45-6789"), "SSN")
        self.assertEqual(find_secret("tax 12-3456789"), "tax ID")
        self.assertEqual(find_secret("password: hunter22"), "password")
        self.assertEqual(find_secret("sk-" + "a" * 24), "provider key")
        self.assertIsNone(find_secret("ZIP 37919-1234"))
        self.assertIsNone(find_secret("meet at 5pm"))


class Validate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.kit = tempfile.mkdtemp()

    def errs(self, a):
        return {e["field"]: e["message"] for e in answers.validate(answers.normalize(a), self.kit)}

    def test_good_answers_pass(self):
        self.assertEqual(self.errs(good(self.tmp)), {})

    def test_secret_in_any_answer_field_is_refused(self):
        a = good(self.tmp)
        a["about"]["interests"] = "my pin: 4821"
        e = self.errs(a)
        self.assertIn("about.interests", e)
        self.assertIn("password", e["about.interests"])
        self.assertNotIn("4821", e["about.interests"])

    def test_required_fields(self):
        a = good(self.tmp)
        a["about"]["name"] = ""
        self.assertIn("about.name", self.errs(a))
        a = good(self.tmp)
        a["areas"] = []
        self.assertIn("areas", self.errs(a))
        a = good(self.tmp)
        a["areas"] = [{"name": "Area %d" % i, "help": ""} for i in range(9)]
        self.assertIn("areas", self.errs(a))

    def test_area_names_slug_and_clash(self):
        self.assertEqual(answers.slug("Work/School"), "Work-School")
        self.assertEqual(answers.slug("Money: budget"), "Money - budget")
        a = good(self.tmp)
        a["areas"] = [{"name": "work", "help": ""}, {"name": "Work", "help": ""}]
        self.assertIn("areas.1.name", self.errs(a))

    def test_never_presets_cannot_be_removed(self):
        self.assertEqual(answers.normalize({"never": {"presets": []}})["never"]["presets"], answers.NEVER_PRESETS)

    def test_existing_vault_must_exist(self):
        a = good(self.tmp)
        a["notes"] = {"mode": "existing", "path": os.path.join(self.tmp, "nope"), "vault_name": "", "edit_existing": False}
        self.assertIn("notes.path", self.errs(a))

    def test_os_dir_rules(self):
        a = good(self.tmp)
        a["build"]["os_dir"] = os.path.join(self.kit, "inside")
        self.assertIn("build.os_dir", self.errs(a))
        vault = os.path.join(self.tmp, "V")
        os.makedirs(vault)
        a = good(self.tmp)
        a["notes"] = {"mode": "existing", "path": vault, "vault_name": "", "edit_existing": False}
        a["build"]["os_dir"] = vault
        self.assertIn("build.os_dir", self.errs(a))
        full = os.path.join(self.tmp, "full")
        os.makedirs(full)
        open(os.path.join(full, "x.txt"), "w").close()
        a = good(self.tmp)
        a["build"]["os_dir"] = full
        self.assertIn("build.os_dir", self.errs(a))
        os.makedirs(os.path.join(full, "setup"))
        open(os.path.join(full, "setup", "manifest.json"), "w").close()
        self.assertNotIn("build.os_dir", self.errs(a))
        empty = os.path.join(self.tmp, "empty")
        os.makedirs(empty)
        a["build"]["os_dir"] = empty
        self.assertNotIn("build.os_dir", self.errs(a))

    def test_accent_must_be_swatch(self):
        a = good(self.tmp)
        a["look"]["accent"] = "#123456"
        self.assertIn("look.accent", self.errs(a))

    def test_os_dir_defaults_from_name(self):
        a = good(self.tmp)
        a["look"]["os_name"] = "Jordan OS"
        a["build"]["os_dir"] = ""
        n = answers.normalize(a)
        self.assertEqual(n["build"]["os_dir"], os.path.join(os.path.expanduser("~"), "JordanOS"))

    def test_paths_expand_home_and_must_be_full(self):
        a = good(self.tmp)
        a["build"]["os_dir"] = "~/MyOS"
        n = answers.normalize(a)
        self.assertEqual(n["build"]["os_dir"], os.path.join(os.path.expanduser("~"), "MyOS"))
        a = good(self.tmp)
        a["never"]["never_touch"] = ["Taxes"]
        self.assertIn("never.never_touch", self.errs(a))
        a["never"]["never_touch"] = [os.path.join(self.tmp, "Taxes")]
        self.assertNotIn("never.never_touch", self.errs(a))
        a = good(self.tmp)
        a["notes"]["path"] = "."
        self.assertIn("notes.path", self.errs(a))

    def test_area_helpers_cant_clash_or_take_os_names(self):
        a = good(self.tmp)
        a["areas"] = [{"name": "Work School", "help": ""}, {"name": "Work-School", "help": ""}]
        self.assertIn("areas.1.name", self.errs(a))
        for name in ("Librarian", "inbox", "Raw", "Wiki", "Outputs", "Log"):
            a["areas"] = [{"name": name, "help": ""}]
            self.assertIn("areas.0.name", self.errs(a), name)
        a["areas"] = [{"name": "Работа", "help": ""}, {"name": "Спорт", "help": ""}]
        self.assertEqual(self.errs(a), {})
        self.assertNotEqual(answers.agent_name("Работа"), answers.agent_name("Спорт"))

    def test_new_vault_cant_land_on_a_folder_with_notes(self):
        notes = os.path.join(self.tmp, "Jordan Vault")
        os.makedirs(notes)
        open(os.path.join(notes, "old note.md"), "w").close()
        self.assertIn("notes.vault_name", self.errs(good(self.tmp)))

    def test_rebuild_can_reuse_the_vault_it_made(self):
        a = answers.normalize(good(self.tmp))
        vault = answers.vault_dir(a)
        os.makedirs(vault)
        open(os.path.join(vault, "00 Home.md"), "w").close()
        od = a["build"]["os_dir"]
        os.makedirs(os.path.join(od, "setup"))
        open(os.path.join(od, "setup", "manifest.json"), "w").close()
        with open(os.path.join(od, "os.json"), "w", encoding="utf-8") as f:
            f.write('{"vault": "%s"}' % vault.replace("\\", "/"))
        self.assertEqual(self.errs(a), {})

    def test_save_load_roundtrip(self):
        a = good(self.tmp)
        p = os.path.join(self.tmp, "answers.json")
        answers.save(p, a)
        self.assertEqual(answers.load(p), a)


if __name__ == "__main__":
    unittest.main()
