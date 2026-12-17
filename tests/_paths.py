"""Puts the kit's code folders on sys.path for the tests. Import this first in every test file.

Also points tempfile at one folder for this test run and removes it when the run ends.
"""
import atexit
import os
import shutil
import sys
import tempfile
import warnings

warnings.simplefilter("ignore", ResourceWarning)  # tests open files casually; keep the output readable

TESTS = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(TESTS)
for sub in ("core/app", "core/hooks", "wizard", "build"):
    p = os.path.join(KIT, *sub.split("/"))
    if p not in sys.path:
        sys.path.insert(0, p)

RUN_TMP = tempfile.mkdtemp(prefix="oskit tests ")
tempfile.tempdir = RUN_TMP
atexit.register(shutil.rmtree, RUN_TMP, True)
