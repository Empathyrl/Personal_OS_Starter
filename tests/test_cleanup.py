import os
import subprocess
import sys
import unittest

import _paths

CORE_TESTS = os.path.join(_paths.KIT, "core", "tests")


def run_py(code):
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    return r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr


class Cleanup(unittest.TestCase):
    def test_os_self_test_copies_removed_at_exit(self):
        # The OS self-tests run on the friend's PC at every build; they must not pile up temp folders.
        od = run_py("import sys; sys.path.insert(0, %r); import _osutil; print(_osutil.clone_os()[0])" % CORE_TESTS)
        self.assertTrue(od.endswith("OS"), od)
        self.assertFalse(os.path.exists(os.path.dirname(od)), od)

    def test_kit_test_temp_folders_removed_at_exit(self):
        d = run_py("import sys; sys.path.insert(0, %r); import _paths, tempfile; print(tempfile.mkdtemp())"
                   % _paths.TESTS)
        self.assertTrue(os.path.isabs(d), d)
        self.assertFalse(os.path.exists(d), d)


if __name__ == "__main__":
    unittest.main()
