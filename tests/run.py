#!/usr/bin/python3
"""Runs every test in its own process, several at once.

No network, root or real keyboard needed. Two processor threads are left free.
"""
import os
import pathlib
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor

here = pathlib.Path(__file__).resolve().parent


def names(suite):
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            yield from names(t)
        else:
            yield t.id()


def run(name):
    p = subprocess.run([sys.executable, "-m", "unittest", name], cwd=here, capture_output=True, text=True)
    return name, p.returncode, p.stderr


tests = list(names(unittest.TestLoader().discover(str(here))))
failed = skipped = 0
with ThreadPoolExecutor(max(1, (os.cpu_count() or 4) - 2)) as pool:
    for name, code, err in pool.map(run, tests):
        skipped += "skipped=1" in err
        failed += bool(code)
        if code or "Warning" in err:
            print(f"== {name}\n{err}")
print(f"{len(tests)} tests, {failed} failed, {skipped} skipped")
sys.exit(bool(failed) or not tests)
