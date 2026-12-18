# -*- coding: utf-8 -*-
"""Run the tools/tests suite: python -I -B tools/tests/run_tests.py [-v] [pattern ...]

Test modules are loaded by explicit file path (works under -I without touching sys.path for
tools/; only the upstream-oracle helper temporarily adds the upstream checkout to sys.path).
Environment: NTE_UPSTREAM_ROOT overrides the upstream checkout (default ../../upstream).
"""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, ValueError):
            pass
    verbosity = 2 if "-v" in argv else 1
    patterns = [a for a in argv if not a.startswith("-")]
    load("_support", HERE / "_support.py")
    suite = unittest.TestSuite()
    loader = unittest.TestLoader()
    for path in sorted(HERE.glob("test_*.py")):
        if patterns and not any(p in path.stem for p in patterns):
            continue
        module = load(path.stem, path)
        suite.addTests(loader.loadTestsFromModule(module))
    result = unittest.TextTestRunner(verbosity=verbosity, stream=sys.stdout).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
