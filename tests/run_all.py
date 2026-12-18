# KO overlay: run every tests/test_*.py of the 2.4.0 overlay together in one process (integration runner).
"""Discover and run all overlay test suites in ONE interpreter process, the way they must coexist.

Usage (any working directory; the test env has PySide6, Pillow and pypinyin):

    <WORK>\\testenv\\Scripts\\python.exe -B tests\\run_all.py [-v] [-p PATTERN] [--failfast] [--no-tree-check]
    <WORK>\\testenv\\Scripts\\python.exe -B tests\\run_all.py --each [-p PATTERN] [--no-tree-check]
    <WORK>\\python\\cpython-3.11.15-windows-x86_64-none\\python.exe -I -B tests\\run_all.py --compile

``--compile`` (stdlib only, meant for the base interpreter): py_compile every .py file changed or added since the
base commit a681cd9 (git diff + untracked files) into a temporary folder, never into the tree.

``--each``: run every discovered module on its own, each in a fresh child process (``run_all.py -p <module>``),
and print one line per module; the tree check wraps all of them.

* Qt runs offscreen (``QT_QPA_PLATFORM=offscreen``), ``NTE_TESTING=1``, no bytecode is written, and the overlay
  root is first on ``sys.path`` so ``import src...`` loads the overlay tree (tests\\ is the discovery top level,
  as with ``python -m unittest discover -s tests``).
* The suites are discovered in name order and run in this one process: the KO display hooks are process-wide, so
  this is the run that proves the suites (and the overlay modules) coexist.  Suites that need a fresh process
  (zh-CN no-op, end-to-end scenarios) start their own children.
* Tree check: every file of the overlay tree (``.git`` and the git-ignored ``reports\\tmp`` excluded) is hashed
  before and after the run.  A test that adds, changes or removes a file fails the run.  Review renders (share
  images, e2e dumps) go only to the git-ignored ``reports\\tmp``; a file under ``reports\\share_samples`` (the
  phase D location of the NTEUID artwork renders, review R10) counts as an added file.  Another agent editing the
  tree during a run shows up here too: re-run once the tree is quiet.
* Exit code 0 only when every test passed and the tree check is clean.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import time
import unittest
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
OVERLAY = HERE.parent
BASE_COMMIT = "a681cd9"  # upstream 2.4.0 (5a9e554) src, exactly the modules the official exe freezes
# Files tests may rewrite on purpose: none since review round 1 (R10 moved the share renders to reports/tmp).
ALLOWED_CHANGES: tuple[str, ...] = ()
SKIPPED_DIRS = {".git", "__pycache__"}


def _bootstrap() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("NTE_TESTING", "1")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    sys.dont_write_bytecode = True
    for entry in (str(HERE), str(OVERLAY)):  # OVERLAY ends up first
        while entry in sys.path:
            sys.path.remove(entry)
        sys.path.insert(0, entry)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, ValueError):
            pass


def _check_interpreter() -> str | None:
    if sys.version_info[:2] != (3, 11):
        return f"needs CPython 3.11 (the exe embeds python311.dll); this is {sys.version.split()[0]}"
    try:
        import PySide6  # noqa: F401
        import PIL  # noqa: F401
    except ImportError as exc:
        return f"needs the test env (PySide6 + Pillow): {exc}"
    return None


def _tree_snapshot() -> dict[str, str]:
    """relative path -> sha256 of every file in the overlay tree (no .git, no reports/tmp, no __pycache__)."""
    snapshot: dict[str, str] = {}
    for root, dirs, files in os.walk(OVERLAY):
        rel_root = Path(root).relative_to(OVERLAY)
        dirs[:] = sorted(d for d in dirs if d not in SKIPPED_DIRS and (rel_root / d).as_posix() != "reports/tmp")
        for name in files:
            path = Path(root) / name
            rel = path.relative_to(OVERLAY).as_posix()
            digest = hashlib.sha256()
            with open("\\\\?\\" + str(path) if os.name == "nt" else path, "rb") as stream:
                for chunk in iter(lambda: stream.read(1 << 20), b""):
                    digest.update(chunk)
            snapshot[rel] = digest.hexdigest()
    return snapshot


def _changed_python_files() -> list[str]:
    """.py files changed or added since the base commit (working tree included), relative to the overlay root."""
    import subprocess

    def git(*args: str) -> list[str]:
        return subprocess.run(["git", "-C", str(OVERLAY), *args], capture_output=True, text=True, check=True,
                              encoding="utf-8").stdout.splitlines()

    changed = [line.split("\t")[-1] for line in git("diff", "--name-status", BASE_COMMIT)
               if line and not line.startswith("D")]
    untracked = git("ls-files", "--others", "--exclude-standard")
    return sorted({path for path in changed + untracked if path.endswith(".py")})


def _compile_changed() -> int:
    import py_compile
    import tempfile

    files = _changed_python_files()
    failed = []
    with tempfile.TemporaryDirectory(prefix="ko240_pyc_") as temp:
        for index, relative in enumerate(files):
            try:
                py_compile.compile(str(OVERLAY / relative), cfile=str(Path(temp) / f"{index:04d}.pyc"),
                                   dfile=relative, doraise=True)
            except py_compile.PyCompileError as exc:
                failed.append((relative, exc.msg))
    print(f"run_all --compile: python {sys.version.split()[0]}: {len(files) - len(failed)}/{len(files)} .py files "
          f"changed or added since {BASE_COMMIT} compile (bytecode written to a temp folder only)")
    for relative in files:
        print(f"  {relative}")
    for relative, message in failed:
        print(f"  FAILED {relative}: {message}")
    return 1 if failed or not files else 0


def _pycache_dirs() -> list[str]:
    found = []
    for root, dirs, _files in os.walk(OVERLAY):
        if ".git" in dirs:
            dirs.remove(".git")
        if "__pycache__" in dirs:
            found.append(Path(root, "__pycache__").relative_to(OVERLAY).as_posix())
    return sorted(found)


class _Result(unittest.TextTestResult):
    """TextTestResult that also keeps per-module counts and timings."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.per_module: dict[str, dict[str, float]] = defaultdict(
            lambda: {"run": 0, "failures": 0, "errors": 0, "skipped": 0, "seconds": 0.0})
        self._started: dict[str, float] = {}

    @staticmethod
    def _module(test) -> str:
        module = getattr(type(test), "__module__", "") or ""
        if module in ("unittest.suite", "unittest.loader"):  # import failures and module/class fixtures
            ident = str(test.id())
            if "(" in ident:  # e.g. "setUpModule (test_x)" or "setUpClass (test_x.SomeTests)"
                ident = ident[ident.index("(") + 1:].rstrip(")")
            return ident.split(".")[0]
        return module

    def startTest(self, test):
        self._started[test.id()] = time.perf_counter()
        self.per_module[self._module(test)]["run"] += 1
        super().startTest(test)

    def stopTest(self, test):
        started = self._started.pop(test.id(), None)
        if started is not None:
            self.per_module[self._module(test)]["seconds"] += time.perf_counter() - started
        super().stopTest(test)

    def addFailure(self, test, err):
        self.per_module[self._module(test)]["failures"] += 1
        super().addFailure(test, err)

    def addError(self, test, err):
        self.per_module[self._module(test)]["errors"] += 1
        super().addError(test, err)

    def addSubTest(self, test, subtest, err):
        if err is not None:
            key = "failures" if issubclass(err[0], test.failureException) else "errors"
            self.per_module[self._module(test)][key] += 1
        super().addSubTest(test, subtest, err)

    def addSkip(self, test, reason):
        self.per_module[self._module(test)]["skipped"] += 1
        super().addSkip(test, reason)


def _tree_check(before: dict[str, str] | None, pycache_before: list[str]) -> bool:
    """Compare the tree with the snapshot taken before the run; print and return whether it is unchanged."""
    tree_ok = True
    if before is not None:
        after = _tree_snapshot()
        changed = sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path))
        allowed = [path for path in changed if ALLOWED_CHANGES and path.startswith(ALLOWED_CHANGES)]
        unexpected = [path for path in changed if path not in allowed]
        for path in allowed:
            print(f"run_all: rewritten review sample (allowed): {path}")
        for path in unexpected:
            state = "added" if path not in before else "removed" if path not in after else "changed"
            print(f"run_all: TREE {state.upper()} by the tests: {path}")
        tree_ok = not unexpected
    new_pycache = sorted(set(_pycache_dirs()) - set(pycache_before))
    for path in new_pycache:
        print(f"run_all: TREE bytecode cache created by the tests: {path}")
    return tree_ok and not new_pycache


def _run_each(args) -> int:
    """Every module alone, each in a fresh child process (the same runner with -p <module>)."""
    modules = sorted(path.name for path in HERE.glob(args.pattern))
    before = None if args.no_tree_check else _tree_snapshot()
    pycache_before = _pycache_dirs()
    env = dict(os.environ, QT_QPA_PLATFORM=os.environ.get("QT_QPA_PLATFORM", "offscreen"), NTE_TESTING="1",
               PYTHONIOENCODING="utf-8")
    print(f"run_all --each: {len(modules)} modules, one fresh process each (python {sys.version.split()[0]})")
    failed = []
    started_all = time.perf_counter()
    for name in modules:
        started = time.perf_counter()
        completed = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "-p", name, "--no-tree-check"],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
                                   cwd=str(OVERLAY))
        summary = next((line[len("run_all: "):].split("; tree check")[0]
                        for line in reversed(completed.stdout.splitlines())
                        if line.startswith("run_all: ") and " tests in " in line), "no summary")
        print(f"  {name:34} exit {completed.returncode}  {time.perf_counter() - started:6.1f} s  {summary}")
        if completed.returncode != 0:
            failed.append(name)
            print(completed.stdout[-3000:])
            print(completed.stderr[-3000:])
    tree_ok = _tree_check(before, pycache_before)
    print(f"\nrun_all --each: {len(modules) - len(failed)}/{len(modules)} modules OK in "
          f"{time.perf_counter() - started_all:.1f} s{' - FAILED: ' + ', '.join(failed) if failed else ''}; tree check "
          f"{'skipped' if before is None else 'clean' if tree_ok else 'FAILED'}")
    return 0 if not failed and tree_ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run every overlay test suite in one process.")
    parser.add_argument("-v", "--verbose", action="store_true", help="one line per test")
    parser.add_argument("-p", "--pattern", default="test_*.py", help="discovery pattern (default test_*.py)")
    parser.add_argument("--failfast", action="store_true")
    parser.add_argument("--no-tree-check", action="store_true", help="skip the before/after tree hash check")
    parser.add_argument("--compile", action="store_true",
                        help=f"only py_compile the .py files changed or added since {BASE_COMMIT} (temp output)")
    parser.add_argument("--each", action="store_true",
                        help="run every module alone, each in a fresh child process (tree check around all)")
    args = parser.parse_args(argv)

    if args.compile:
        sys.dont_write_bytecode = True
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, ValueError):
            pass
        return _compile_changed()
    _bootstrap()
    problem = _check_interpreter()
    if problem:
        print(f"run_all: {problem}", file=sys.stderr)
        return 2
    if args.each:
        return _run_each(args)

    before = None if args.no_tree_check else _tree_snapshot()
    pycache_before = _pycache_dirs()
    loader = unittest.TestLoader()
    suite = loader.discover(start_dir=str(HERE), pattern=args.pattern, top_level_dir=str(HERE))
    modules = sorted({path.stem for path in HERE.glob(args.pattern)})
    print(f"run_all: {suite.countTestCases()} tests from {len(modules)} modules ({', '.join(modules)})")
    print(f"run_all: python {sys.version.split()[0]} at {Path(sys.executable).name}, "
          f"QT_QPA_PLATFORM={os.environ.get('QT_QPA_PLATFORM')}")
    runner = unittest.TextTestRunner(stream=sys.stdout, verbosity=2 if args.verbose else 1,
                                     failfast=args.failfast, resultclass=_Result)
    started = time.perf_counter()
    result = runner.run(suite)
    elapsed = time.perf_counter() - started

    print("\nrun_all: per module")
    print(f"  {'module':34} {'run':>5} {'fail':>5} {'error':>6} {'skip':>5} {'seconds':>8}")
    for module, row in sorted(result.per_module.items()):
        print(f"  {module:34} {int(row['run']):5d} {int(row['failures']):5d} {int(row['errors']):6d} "
              f"{int(row['skipped']):5d} {row['seconds']:8.1f}")
    if result.skipped:
        print("run_all: skipped tests")
        for test, reason in result.skipped:
            print(f"  - {test.id()}: {reason}")

    tree_ok = _tree_check(before, pycache_before)

    passed = result.wasSuccessful()
    print(f"\nrun_all: {result.testsRun} tests in {elapsed:.1f} s - "
          f"{'OK' if passed else 'FAILED'} (failures {len(result.failures)}, errors {len(result.errors)}, "
          f"skipped {len(result.skipped)}); tree check "
          f"{'skipped' if before is None else 'clean' if tree_ok else 'FAILED'}")
    return 0 if passed and tree_ok else 1


if __name__ == "__main__":
    sys.exit(main())
