# KO overlay: shared setup for the tests/test_display_*.py suites (no test cases in this module).
"""Builds the real application state the display core runs in, once per process.

* The UI catalog comes from upstream's own loaders (ApplicationPaths, LocalPreferencesStore, LocaleFiles,
  LanguageSettingsService) pointed at a temporary data root whose config\\locales holds the ko-KR pack and whose
  global_ui_preferences.json selects ko-KR; the base catalog is the official 2.4.0 assets\\locales\\zh-CN.json.
* The KO layer is installed exactly like src/ui/app.py does it: install(locale) first, then upstream's
  set_display_catalog(catalog, excluded=official_game_names(...)).
* The game DB is a temporary copy of the official game_static.sqlite3 (the original is never opened).

Run with the testenv interpreter, e.g. ``python -B -m unittest discover -s tests -p "test_display_*.py"`` from the
overlay root (QT_QPA_PLATFORM defaults to offscreen here).
"""
from __future__ import annotations

import atexit
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("NTE_TESTING", "1")

OVERLAY = Path(__file__).resolve().parents[1]
WORK = OVERLAY.parent
OFFICIAL_INTERNAL = WORK / "official240" / "app" / "_internal"
PACK = WORK / "l10n-240" / "packs" / "ko-KR.json"
OFFICIAL_GAME_DB = OFFICIAL_INTERNAL / "data" / "game_static.sqlite3"

if str(OVERLAY) not in sys.path:
    sys.path.insert(0, str(OVERLAY))

_state: dict[str, object] = {}

# Third-party modules the frozen exe ships but testenv lacks; only imported (never used) by the hooked modules.
STUBBED_IF_MISSING = ("mss", "mss.tools", "cv2")


def stub_missing_modules() -> list[str]:
    import importlib.util
    import types

    class _Stub(types.ModuleType):
        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            value = type(name, (), {"__init__": lambda self, *args, **kwargs: None})
            setattr(self, name, value)
            return value

    stubbed = []
    for name in STUBBED_IF_MISSING:
        if name in sys.modules:
            continue
        parent, _, leaf = name.rpartition(".")
        if parent:
            if not isinstance(sys.modules.get(parent), _Stub):
                continue  # the real package is installed: its submodules are real too
        elif importlib.util.find_spec(name) is not None:
            continue
        module = _Stub(name)
        module.__path__ = []
        sys.modules[name] = module
        if parent:
            setattr(sys.modules[parent], leaf, module)
        stubbed.append(name)
    return stubbed


def qt_app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _temp_root() -> Path:
    root = _state.get("tmp")
    if root is None:
        root = Path(tempfile.mkdtemp(prefix="ko_display_tests_"))
        atexit.register(shutil.rmtree, root, ignore_errors=True)
        _state["tmp"] = root
    return root  # type: ignore[return-value]


def use_official_bundle() -> None:
    """Upstream resolves assets beside the src package; point it at the official 2.4.0 _internal (read-only)."""
    import src.integrations.preferences.locale_files as locale_files

    locale_files.bundled_root = lambda: OFFICIAL_INTERNAL


def game_db_copy() -> Path:
    """A private copy of the official game DB for this process (the original is never opened)."""
    path = _state.get("game_db")
    if path is None:
        target = _temp_root() / "data" / "game_static.sqlite3"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(OFFICIAL_GAME_DB, target)
        _state["game_db"] = path = target
    return path  # type: ignore[return-value]


def build_catalog(locale: str, data_root: Path):
    """The frozen UI catalog exactly as the app's runtime builds it, for a data root that selected ``locale``."""
    use_official_bundle()
    from src.app.context import ApplicationPaths
    from src.integrations.preferences.json_store import LocalPreferencesStore
    from src.integrations.preferences.locale_files import LocaleFiles
    from src.services.preferences.language_settings_service import LanguageSettingsService

    (data_root / "config" / "locales").mkdir(parents=True, exist_ok=True)
    if locale != "zh-CN":
        shutil.copyfile(PACK, data_root / "config" / "locales" / f"{locale}.json")
    (data_root / "config" / "global_ui_preferences.json").write_text(json.dumps({"locale": locale}), encoding="utf-8")
    paths = ApplicationPaths.from_roots(
        root=data_root, app_dir=data_root, data_root=data_root, bundled_config_dir=data_root / "bundled_config",
        asset_dir=OFFICIAL_INTERNAL / "assets", app_icon_path=data_root / "app_icon.ico",
        static_database_path=data_root / "data" / "game_static.sqlite3",
    )
    service = LanguageSettingsService(LocalPreferencesStore(paths.global_ui_preferences_file),
                                      LocaleFiles(paths.bundled_locale_dir, paths.locale_patch_dir))
    selection = service.startup()
    if selection.catalog.locale != locale:
        raise AssertionError(f"catalog for {locale} not loaded: {selection.warning_code}")
    return selection.catalog


def ko_display():
    """Install the KO layer and upstream's projection in app.py order (once per process); returns the state."""
    state = _state.get("ko")
    if state is not None:
        return state
    qt_app()
    stub_missing_modules()
    game_db = game_db_copy()
    catalog = build_catalog("ko-KR", _temp_root())
    from src import i18n_display
    from src.integrations.static_catalog.game_names import official_game_names
    from src.ui.common import display_projection

    # Same two calls, same order, as MainWindow.__init__ (src/ui/app.py).
    active = i18n_display.install(catalog.locale)
    excluded = official_game_names(game_db)
    display_projection.set_display_catalog(catalog, excluded=excluded)
    state = {"catalog": catalog, "active": active, "excluded": excluded, "game_db": game_db,
             "display": i18n_display, "projection": display_projection}
    _state["ko"] = state
    return state


def activate():
    """setUpModule of every in-process display suite: KO layer and upstream projection on (ko-KR)."""
    state = ko_display()
    state["display"]._active = True
    state["projection"].set_display_catalog(state["catalog"], excluded=state["excluded"])
    return state


def deactivate():
    """tearDownModule: both layers inert again, so suites discovered after these see upstream's zh-CN state.

    The hooks stay installed (process-wide) but every KO wrapper passes through while inactive, and
    set_display_catalog(None) is how upstream's own tests reset its projection.
    """
    state = _state.get("ko")
    if state is None:
        return
    state["display"]._active = False
    state["projection"].set_display_catalog(None)


def terms():
    from src import i18n_data_ko

    return i18n_data_ko.TERMS, i18n_data_ko.CATEGORIES


def official_name(category: str = "character", *, min_length: int = 2) -> str:
    """A Chinese game name of ``category`` that the game DB lists and TERMS translates (picked at runtime)."""
    state = ko_display()
    table, categories = terms()
    for key in sorted(table):
        if (categories.get(key) == category and len(key) >= min_length and key in state["excluded"]
                and any("가" <= ch <= "힣" for ch in table[key])):
            return key
    raise AssertionError(f"no translated official {category} name in TERMS")


def shown(obj, getter: str, *args):
    """The text Qt really displays (the Qt getter in place before the KO hooks)."""
    from src import i18n_display

    for cls in type(obj).__mro__:
        original = i18n_display._originals.get((cls, getter))
        if original is not None:
            return original(obj, *args)
    return getattr(obj, getter)(*args)
