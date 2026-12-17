import unittest

import _paths  # noqa: F401
import _tmpos


class SafetyCore(unittest.TestCase):
    def test_guard_tests_pass_in_a_built_os(self):
        od, _ = _tmpos.make_os()
        code, out = _tmpos.run_os_tests(od, "test_guard.py")
        self.assertEqual(code, 0, out)
        self.assertIn("OK", out)

    def test_approvals_tests_pass_in_a_built_os(self):
        od, _ = _tmpos.make_os()
        code, out = _tmpos.run_os_tests(od, "test_approvals.py")
        self.assertEqual(code, 0, out)
        self.assertIn("OK", out)


if __name__ == "__main__":
    unittest.main()
