# -*- coding: utf-8 -*-
"""Shared helpers for the tools/tests suite (stdlib only; loaded by path from run_tests.py)."""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
TOOLS_DIR = TESTS_DIR.parent
L10N_ROOT = TOOLS_DIR.parent
WORK_ROOT = L10N_ROOT.parent
UPSTREAM_ROOT = Path(os.environ.get("NTE_UPSTREAM_ROOT", WORK_ROOT / "upstream"))
OFFICIAL_BASE = WORK_ROOT / "official240" / "app" / "_internal" / "assets" / "locales" / "zh-CN.json"
OFFICIAL_GAME_DB = WORK_ROOT / "official240" / "app" / "_internal" / "data" / "game_static.sqlite3"
CPYTHON_LIB = Path(sys.executable).resolve().parent / "Lib"
HISTORY_CACHE = L10N_ROOT / "work" / "upstream_history"
TEST_TMP_ROOT = L10N_ROOT / "work" / "test_tmp"
UPSTREAM_COMMIT = "5a9e554d1a126093a719fd3d23296108335f7a02"
BASE_SHA256 = "9345ee65e7cc7c96c259529f8b099c50d769c57eb8d8093498596c6eb2e62878"


def load_tool(name: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, TOOLS_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


R = load_tool("nte_l10n_rules")

_BASE = None


def base():
    global _BASE
    if _BASE is None:
        _BASE = R.load_base(OFFICIAL_BASE)
    return _BASE


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(*args: str) -> bytes:
    return subprocess.run(["git", "-C", str(UPSTREAM_ROOT), *args], check=True, capture_output=True).stdout


def upstream_head() -> str | None:
    try:
        return git("rev-parse", "HEAD").decode().strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def history_file(rev: str, path: str) -> Path:
    """`git show rev:path` cached under work/upstream_history (read-only use of the upstream repo)."""
    target = HISTORY_CACHE / rev / path
    if not target.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(git("show", f"{rev}:{path}"))
    return target


def example_pack() -> Path:
    """Upstream's own example pack, from the 2.4.0 tag blob (not the working tree)."""
    return history_file(UPSTREAM_COMMIT, "docs/examples/locales/qps-ploc.json")


class TempDir:
    def __init__(self, prefix: str):
        TEST_TMP_ROOT.mkdir(parents=True, exist_ok=True)
        self.path = Path(tempfile.mkdtemp(prefix=prefix, dir=TEST_TMP_ROOT))

    def __enter__(self) -> Path:
        return self.path

    def __exit__(self, *exc):
        shutil.rmtree(self.path, ignore_errors=True)
        try:
            TEST_TMP_ROOT.rmdir()
        except OSError:
            pass


def write_json(path: Path, payload, *, indent=2, ensure_ascii=False) -> Path:
    path.write_text(json.dumps(payload, ensure_ascii=ensure_ascii, indent=indent), encoding="utf-8")
    return path


def pack(messages=None, **header):
    payload = dict(format_version=1, catalog_id="nte-ui", locale="ko-KR", display_name="한국어",
                   messages=dict(messages or {}))
    payload.update(header)
    return payload


def run_tool(name: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", "-B", str(TOOLS_DIR / f"{name}.py"), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Upstream oracle: the pure helpers catalog.py / json_store.py / locale_files.py (read before use;
# stdlib-only modules, no Qt, no app start).  Used only by tests, to diff against the re-implementation.
# ---------------------------------------------------------------------------
_ORACLE = None


def oracle():
    global _ORACLE
    if _ORACLE is not None:
        return _ORACLE or None
    src = UPSTREAM_ROOT / "src" / "integrations" / "preferences" / "locale_files.py"
    if not src.is_file() or upstream_head() != UPSTREAM_COMMIT:
        _ORACLE = False
        return None
    sys.path.insert(0, str(UPSTREAM_ROOT))
    try:
        catalog = importlib.import_module("src.domain.localization.catalog")
        json_store = importlib.import_module("src.integrations.preferences.json_store")
        locale_files = importlib.import_module("src.integrations.preferences.locale_files")
    finally:
        sys.path.remove(str(UPSTREAM_ROOT))
    for module in (catalog, json_store, locale_files):
        assert Path(module.__file__).resolve().is_relative_to(UPSTREAM_ROOT.resolve()), module.__file__
    _ORACLE = (catalog, json_store, locale_files)
    return _ORACLE


_ORACLE_BASE = None


def oracle_outcome(pack_path: Path, *, load_name: str | None = None) -> dict[str, str | None]:
    """What upstream LocaleFiles does with this file: {'install': code|None, 'load': code|None}."""
    catalog, _json_store, locale_files = oracle()
    global _ORACLE_BASE
    result: dict[str, str | None] = {}
    with TempDir("oracle_") as tmp:
        files = locale_files.LocaleFiles(OFFICIAL_BASE.parent, tmp / "config" / "locales")
        if _ORACLE_BASE is None:
            _ORACLE_BASE = files.base
        files._base = _ORACLE_BASE            # reuse the parsed base (cache attribute only)
        try:
            files.install(pack_path)
            result["install"] = None
        except catalog.CatalogError as exc:
            result["install"] = exc.code
        except Exception:                     # what LanguageController reports for anything else
            result["install"] = "operation_failed"
        patch_dir = tmp / "load" / "config" / "locales"
        patch_dir.mkdir(parents=True)
        name = load_name or pack_path.name
        shutil.copyfile(pack_path, patch_dir / name)
        loader = locale_files.LocaleFiles(OFFICIAL_BASE.parent, patch_dir)
        loader._base = _ORACLE_BASE
        loaded = [c for c in loader.available()[1:] if c is not loader.base]
        if loaded:
            result["load"] = None
        elif not name.casefold().endswith(".json"):
            result["load"] = "(not listed)"
        else:
            try:
                found = loader.load(Path(name).stem)
                result["load"] = "(base returned)" if found is loader.base else "(not listed)"
            except catalog.CatalogError as exc:
                result["load"] = exc.code
    return result
