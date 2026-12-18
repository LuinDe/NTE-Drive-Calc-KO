# KO overlay tests: KO locale preparation at startup, the KO updater rules and decision D-zh (unittest, offscreen Qt,
# no network).
"""Run from the overlay root with the test env:

    <WORK>\\testenv\\Scripts\\python.exe -B -m unittest tests.test_ko_runtime -v

or run this file directly.  Only temp data roots, temp game folders and fake preference files are written (system
temp folder); the zh-CN base catalog and the ko-KR pack are copied read-only from WORK, and the official 2.4.0
install is only read.  The update network layer is replaced by fakes, and urllib / subprocess entry points raise if
anything still reaches them.

Decision D-zh: with the UI catalog frozen as zh-CN the KO display and search layer is a strict no-op, while the
exe-level KO behaviour stays on (game-folder protection, no automatic official-update check, the KO confirmation
before an official update, the disabled reminder options).  The zh-CN tests below assert that behaviour explicitly.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

OVERLAY = Path(__file__).resolve().parents[1]
WORK = OVERLAY.parent
if sys.path[0] != str(OVERLAY):
    sys.path.insert(0, str(OVERLAY))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("NTE_TESTING", "1")
try:
    import cv2  # noqa: F401
except ImportError:  # the test env has no OpenCV; only cv2 constants are read at import time
    _cv2 = types.ModuleType("cv2")
    _cv2.__getattr__ = lambda name: 0
    sys.modules["cv2"] = _cv2

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QLabel, QLineEdit, QMessageBox,  # noqa: E402
                               QPushButton, QWidget)

from src import i18n_display  # noqa: E402  (imported only to read / pin its state; installs nothing)
from src.app.context import ApplicationPaths  # noqa: E402
from src.domain.localization.catalog import make_catalog  # noqa: E402
from src.features.settings.updates import controller as update_controller  # noqa: E402
from src.features.settings.updates import dialogs as update_dialogs  # noqa: E402
from src.i18n_ko_texts import KO_LOCALE, TEXTS, ko_text  # noqa: E402
from src.integrations.preferences import json_store, locale_files  # noqa: E402
from src.integrations.preferences.json_store import LocalPreferencesStore  # noqa: E402
from src.integrations.preferences.locale_files import LocaleFiles  # noqa: E402
from src.integrations.runtime import application_runtime_paths  # noqa: E402
from src.integrations.updates import mirror  # noqa: E402
from src.services.preferences.language_settings_service import LanguageSettingsService  # noqa: E402
from src.ui.common import display_projection  # noqa: E402
from src.ui.common.text_catalog import plain_tooltip  # noqa: E402
from src.ui.startup import application_runtime  # noqa: E402

BASE_CATALOG = next((path for path in (
    WORK / "official240" / "app" / "_internal" / "assets" / "locales" / "zh-CN.json",  # the official 2.4.0 base
    WORK / "upstream" / "assets" / "locales" / "zh-CN.json",
) if path.is_file()), None)
OFFICIAL_INTERNAL = WORK / "official240" / "app" / "_internal"
KO_PACK = WORK / "l10n-240" / "packs" / "ko-KR.json"
MARKER = ("ko_patch", "select_locale")
# Minimal valid ko-KR pack: every key the KO updater texts use from upstream's catalog.
SYNTHETIC_KO = {
    "common.cancel": "취소",
    "settings.page.build_settings_page.update_card": "소프트웨어 업데이트",
    "ui.settings.finished.self": "Mirror 다운로드를 취소했습니다.",
}
# The same pack as an older KO patch shipped it (valid, different content).
OLDER_KO = dict(SYNTHETIC_KO, **{"common.cancel": "취소 (이전 KO 패치)"})
HANGUL = re.compile("[가-힣]")
FALLBACK_ROOT = "LocalAppData/NTE Drive Calc"
_MODULE: dict = {}


def setUpModule():
    if BASE_CATALOG is None:
        raise unittest.SkipTest("zh-CN base catalog not found under WORK")
    _MODULE["qt"] = QApplication.instance() or QApplication([])
    # The overlay tree has no assets folder: point the bundled zh-CN fallback at a temp copy of the real base.
    temp = tempfile.TemporaryDirectory(prefix="ko-runtime-bundle-", ignore_cleanup_errors=True)
    bundle = Path(temp.name)
    (bundle / "assets" / "locales").mkdir(parents=True)
    shutil.copyfile(BASE_CATALOG, bundle / "assets" / "locales" / "zh-CN.json")
    patcher = mock.patch.object(locale_files, "bundled_root", lambda: bundle)
    patcher.start()
    locale_files.bundled_text_catalog.cache_clear()
    locale_files.literal_keys.cache_clear()
    _MODULE.update(temp=temp, patcher=patcher)
    _MODULE["zh"] = locale_files.bundled_text_catalog()
    _MODULE["ko"] = make_catalog(pack_payload(), base=_MODULE["zh"])


def tearDownModule():
    if "patcher" in _MODULE:
        _MODULE["patcher"].stop()
        locale_files.bundled_text_catalog.cache_clear()
        locale_files.literal_keys.cache_clear()
        _MODULE["temp"].cleanup()


def pack_payload(locale=KO_LOCALE, messages=None, **fields):
    payload = {"format_version": 1, "catalog_id": "nte-ui", "locale": locale, "display_name": "한국어",
               "messages": dict(SYNTHETIC_KO if messages is None else messages)}
    payload.update(fields)
    return payload


def pump(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.005)


def wait_until(predicate, timeout=5.0):
    end = time.monotonic() + timeout
    while not predicate() and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.005)
    if not predicate():
        raise AssertionError("condition not reached in time")


@contextlib.contextmanager
def zh_cn_display():
    """The display state of a zh-CN run: the KO layer inactive and upstream's projection off.

    In a real zh-CN run neither layer installs anything (``i18n_display.install("zh-CN")`` returns False,
    ``set_display_catalog`` gets the zh-CN catalog).  Suites that ran earlier in the same process
    (tests/run_all.py) may have left the process-wide Qt hooks installed; with both flags off every wrapper passes
    text through unchanged, the state the display suites' own tearDownModule restores."""
    with mock.patch.object(i18n_display, "_active", False), mock.patch.object(display_projection, "_active", None):
        yield


class InstallFixture:
    """A temp installed layout: {app}\\_internal holds the bundled zh-CN catalog; the data root is {app} itself
    (normal install) unless ``data_root`` names another folder below the temp root (fallback data root)."""

    def __init__(self, test: unittest.TestCase, *, data_root: str | None = None):
        temp = tempfile.TemporaryDirectory(prefix="ko-runtime-", ignore_cleanup_errors=True)
        test.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        app = self.root / "NTE Drive Calc"
        package = app / "_internal"
        (package / "assets" / "locales").mkdir(parents=True)
        (package / "config").mkdir()
        shutil.copyfile(BASE_CATALOG, package / "assets" / "locales" / "zh-CN.json")
        data = app if data_root is None else self.root / data_root
        data.mkdir(parents=True, exist_ok=True)
        self.paths = ApplicationPaths.from_roots(
            root=package, app_dir=app, data_root=data, bundled_config_dir=package / "config",
            asset_dir=package / "assets", app_icon_path=package / "assets" / "app_icon.ico")
        self.app, self.package, self.data_root = self.paths.app_dir, self.paths.root, self.paths.data_root
        self.marker = self.app.joinpath(*MARKER)
        self.preferences = self.paths.global_ui_preferences_file
        self.pack = self.paths.locale_patch_dir / f"{KO_LOCALE}.json"  # the data root's pack
        self.shipped = self.app / "config" / "locales" / f"{KO_LOCALE}.json"  # where the KO installer puts it

    def service(self) -> LanguageSettingsService:
        return LanguageSettingsService(LocalPreferencesStore(self.preferences),
                                       LocaleFiles(self.paths.bundled_locale_dir, self.paths.locale_patch_dir))

    def write_marker(self):
        self.marker.parent.mkdir(parents=True, exist_ok=True)
        self.marker.write_bytes(b"")

    def write_pack(self, payload=None, *, raw: bytes | None = None, path: Path | None = None):
        target = self.pack if path is None else path
        target.parent.mkdir(parents=True, exist_ok=True)
        data = raw if raw is not None else json.dumps(payload or pack_payload(), ensure_ascii=False).encode("utf-8")
        target.write_bytes(data)
        return target

    def write_preferences(self, value=None, *, raw: bytes | None = None):
        self.preferences.parent.mkdir(parents=True, exist_ok=True)
        self.preferences.write_bytes(raw if raw is not None else json.dumps(value).encode("utf-8"))
        return self.preferences.read_bytes()

    def read_preferences(self):
        return json.loads(self.preferences.read_text(encoding="utf-8"))

    def read_pack(self):
        return json.loads(self.pack.read_text(encoding="utf-8"))

    def snapshot(self):
        return {str(path.relative_to(self.root)): path.read_bytes() if path.is_file() else None
                for path in self.root.rglob("*")}

    def select_once(self, language: LanguageSettingsService) -> str:
        return application_runtime._ko_select_locale_once(self.paths, language)

    def prepare(self, language: LanguageSettingsService) -> tuple[str, str]:
        """What _prepare_runtime() runs before the catalog freezes: (pack outcome, selection outcome)."""
        return application_runtime._ko_prepare_locale(self.paths, language)


class KoreanAutoSelectTests(unittest.TestCase):
    """_ko_select_locale_once / _ko_prepare_locale with upstream's own LanguageSettingsService on temp data roots."""

    def test_marker_without_user_locale_selects_korean_and_removes_marker(self):
        env = InstallFixture(self)
        env.write_pack()
        env.write_marker()
        language = env.service()
        self.assertEqual(env.prepare(language), ("same_root", "selected"))
        self.assertEqual(env.read_preferences(), {"locale": KO_LOCALE})
        self.assertFalse(env.marker.exists())
        self.assertTrue(env.marker.parent.is_dir())  # only the marker file is consumed
        selection = language.startup()
        self.assertEqual((selection.catalog.locale, selection.warning_code), (KO_LOCALE, ""))
        # A second start has nothing left to do and keeps the selection.
        again = env.service()
        self.assertEqual(env.prepare(again), ("same_root", "no_marker"))
        self.assertEqual(again.startup().catalog.locale, KO_LOCALE)

    def test_other_preference_fields_survive_the_selection(self):
        env = InstallFixture(self)
        env.write_pack()
        env.write_marker()
        env.write_preferences({"theme": "light", "extra": {"keep": True}})
        self.assertEqual(env.select_once(env.service()), "selected")
        self.assertEqual(env.read_preferences(), {"theme": "light", "extra": {"keep": True}, "locale": KO_LOCALE})
        self.assertFalse(env.marker.exists())

    def test_user_locale_is_never_overridden(self):
        for value in ("zh-CN", KO_LOCALE, "en-US", "ko-kr", None):
            with self.subTest(locale=value):
                env = InstallFixture(self)
                env.write_pack()
                env.write_marker()
                before = env.write_preferences({"theme": "dark", "locale": value})
                language = env.service()
                self.assertEqual(env.select_once(language), "user_locale")
                self.assertEqual(env.preferences.read_bytes(), before)
                self.assertFalse(env.marker.exists())  # the user's choice consumes the one-time request
                expected = KO_LOCALE if value == KO_LOCALE else "zh-CN"
                self.assertEqual(language.startup().catalog.locale, expected)

    def test_missing_pack_selects_nothing_and_keeps_marker(self):
        env = InstallFixture(self)
        env.write_marker()
        language = env.service()
        self.assertEqual(env.select_once(language), "pack_unavailable")
        self.assertFalse(env.preferences.exists())
        self.assertTrue(env.marker.is_file())
        selection = language.startup()
        self.assertEqual((selection.catalog.locale, selection.warning_code), ("zh-CN", ""))
        # Once a valid pack is installed (KO patch repair, or the settings page import), the kept marker applies.
        env.write_pack()
        self.assertEqual(env.select_once(env.service()), "selected")
        self.assertFalse(env.marker.exists())

    def test_rejected_pack_selects_nothing_and_keeps_marker(self):
        cases = {
            "invalid_json": dict(raw=b"{not json"),
            "unknown_key": dict(payload=pack_payload(messages={"ko.no_such_key": "x"})),
            "parameter_mismatch": dict(payload=pack_payload(messages={"ui.settings.finished.self": "{extra}"})),
            "locale_mismatch": dict(payload=pack_payload(locale="en-US")),
            "incompatible_catalog": dict(payload=pack_payload(catalog_id="other-ui")),
        }
        for name, pack in cases.items():
            with self.subTest(case=name):
                env = InstallFixture(self)
                env.write_pack(**pack)
                env.write_marker()
                language = env.service()
                self.assertEqual(env.select_once(language), "pack_unavailable")
                self.assertFalse(env.preferences.exists())
                self.assertTrue(env.marker.is_file())
                self.assertEqual(language.startup().catalog.locale, "zh-CN")

    def test_unreadable_preferences_select_nothing_and_keep_marker(self):
        env = InstallFixture(self)
        env.write_pack()
        env.write_marker()
        before = env.write_preferences(raw=b"{broken")
        language = env.service()
        self.assertEqual(env.select_once(language), "preferences_unreadable")
        self.assertEqual(env.preferences.read_bytes(), before)
        self.assertTrue(env.marker.is_file())
        selection = language.startup()
        self.assertEqual((selection.catalog.locale, selection.warning_code), ("zh-CN", "invalid_preferences"))

    def test_without_marker_nothing_changes(self):
        for preferences in (None, {"theme": "dark"}):
            with self.subTest(preferences=preferences):
                env = InstallFixture(self)
                env.write_pack()
                if preferences is not None:
                    env.write_preferences(preferences)
                before = env.snapshot()
                language = env.service()
                self.assertEqual(env.prepare(language), ("same_root", "no_marker"))
                self.assertEqual(env.snapshot(), before)
                self.assertEqual(language.startup().catalog.locale, "zh-CN")

    def test_marker_folder_without_marker_file_is_ignored(self):
        env = InstallFixture(self)
        env.write_pack()
        env.marker.mkdir(parents=True)  # a folder named like the marker is not a request
        self.assertEqual(env.select_once(env.service()), "no_marker")
        self.assertFalse(env.preferences.exists())

    def test_write_failure_never_blocks_startup(self):
        env = InstallFixture(self)
        env.write_pack()
        env.write_marker()
        language = env.service()

        def fail(*_args):
            raise OSError("synthetic replace failure")

        with mock.patch.object(json_store.os, "replace", fail):
            self.assertEqual(env.select_once(language), "error")
        self.assertFalse(env.preferences.exists())
        self.assertTrue(env.marker.is_file())
        self.assertEqual(language.startup().catalog.locale, "zh-CN")

    def test_marker_that_cannot_be_deleted_keeps_the_selection(self):
        env = InstallFixture(self)
        env.write_pack()
        env.write_marker()
        original = Path.unlink

        def unlink(path, *args, **kwargs):
            if Path(path) == env.marker:
                raise PermissionError("synthetic read-only install folder")
            return original(path, *args, **kwargs)

        language = env.service()
        with mock.patch.object(Path, "unlink", unlink):
            self.assertEqual(env.select_once(language), "selected")
        self.assertEqual(env.read_preferences(), {"locale": KO_LOCALE})
        self.assertTrue(env.marker.is_file())
        self.assertEqual(language.startup().catalog.locale, KO_LOCALE)
        # Next start: the selection is now the user's locale, so the leftover marker can change nothing.
        self.assertEqual(env.select_once(env.service()), "user_locale")
        self.assertFalse(env.marker.exists())

    def test_failed_pack_step_does_not_stop_the_selection(self):
        env = InstallFixture(self)
        env.write_pack()
        env.write_marker()
        language = env.service()
        with mock.patch.object(application_runtime, "_ko_provide_pack", side_effect=RuntimeError("synthetic")):
            self.assertEqual(env.prepare(language), ("error", "selected"))
        self.assertEqual(language.startup().catalog.locale, KO_LOCALE)

    def test_fallback_data_root_installs_pack_from_install_folder(self):
        env = InstallFixture(self, data_root=FALLBACK_ROOT)
        self.assertNotEqual(env.data_root, env.app)
        source = env.write_pack(path=env.shipped)
        env.write_marker()
        language = env.service()
        self.assertEqual(env.prepare(language), ("installed", "selected"))
        self.assertEqual(env.read_pack(), json.loads(source.read_text(encoding="utf-8")))
        self.assertTrue(source.is_file())
        self.assertEqual(env.read_preferences(), {"locale": KO_LOCALE})
        self.assertFalse(env.marker.exists())
        self.assertEqual(language.startup().catalog.locale, KO_LOCALE)

    def test_fallback_data_root_with_user_locale_only_adds_the_pack(self):
        env = InstallFixture(self, data_root=FALLBACK_ROOT)
        env.write_pack(path=env.shipped)
        env.write_marker()
        before = env.write_preferences({"locale": "zh-CN"})
        language = env.service()
        self.assertEqual(env.prepare(language), ("installed", "user_locale"))
        self.assertTrue(env.pack.is_file())  # offered in the language list; the language itself is unchanged
        self.assertEqual(env.preferences.read_bytes(), before)
        self.assertEqual(language.startup().catalog.locale, "zh-CN")
        self.assertIn(KO_LOCALE, [catalog.locale for catalog in language.choices()])

    def test_fallback_data_root_rejects_invalid_install_folder_pack(self):
        env = InstallFixture(self, data_root=FALLBACK_ROOT)
        env.write_pack(pack_payload(messages={"ko.no_such_key": "x"}), path=env.shipped)
        env.write_marker()
        self.assertEqual(env.prepare(env.service()), ("rejected", "pack_unavailable"))
        self.assertFalse(env.pack.exists())
        self.assertFalse(env.preferences.exists())
        self.assertTrue(env.marker.is_file())


class FallbackPackRefreshTests(unittest.TestCase):
    """Finding R07: a fallback data root follows the pack the KO patch ships in {app}\\config\\locales."""

    def fallback(self, *, data_root_pack=None, shipped=None, preferences=None):
        env = InstallFixture(self, data_root=FALLBACK_ROOT)
        if data_root_pack is not None:
            env.write_pack(**data_root_pack)
        env.write_pack(**(shipped if shipped is not None else {}), path=env.shipped)
        before = env.write_preferences(preferences) if preferences is not None else None
        return env, before

    def test_stale_pack_is_replaced_on_every_start_without_marker(self):
        env, before = self.fallback(data_root_pack=dict(payload=pack_payload(messages=OLDER_KO)),
                                    preferences={"theme": "dark", "locale": KO_LOCALE})
        other = env.write_pack(pack_payload(locale="en-US", display_name="English", messages={"common.cancel": "Cancel"}),
                               path=env.paths.locale_patch_dir / "en-US.json").read_bytes()
        shipped = env.shipped.read_bytes()
        language = env.service()
        self.assertEqual(env.prepare(language), ("updated", "no_marker"))
        self.assertEqual(env.read_pack(), pack_payload())
        self.assertEqual(env.shipped.read_bytes(), shipped)
        self.assertEqual((env.paths.locale_patch_dir / "en-US.json").read_bytes(), other)  # no other pack touched
        self.assertEqual(env.preferences.read_bytes(), before)  # the locale choice is not touched
        self.assertEqual(sorted(path.name for path in env.paths.locale_patch_dir.iterdir()),
                         ["en-US.json", f"{KO_LOCALE}.json"])  # no temp file left behind
        selection = language.startup()
        self.assertEqual((selection.catalog.locale, selection.warning_code), (KO_LOCALE, ""))
        self.assertEqual(selection.catalog.render("common.cancel"), SYNTHETIC_KO["common.cancel"])
        # The next start finds the same content and writes nothing.
        with mock.patch.object(LocaleFiles, "install", side_effect=AssertionError("rewritten")):
            self.assertEqual(env.prepare(env.service()), ("up_to_date", "no_marker"))

    def test_refresh_never_overrides_the_users_locale(self):
        env, before = self.fallback(data_root_pack=dict(payload=pack_payload(messages=OLDER_KO)),
                                    preferences={"locale": "zh-CN"})
        env.write_marker()  # a KO patch update leaves the marker again
        language = env.service()
        self.assertEqual(env.prepare(language), ("updated", "user_locale"))
        self.assertEqual(env.preferences.read_bytes(), before)
        self.assertFalse(env.marker.exists())
        self.assertEqual(language.startup().catalog.locale, "zh-CN")
        offered = {catalog.locale: catalog for catalog in language.choices()}
        self.assertEqual(offered[KO_LOCALE].render("common.cancel"), SYNTHETIC_KO["common.cancel"])

    def test_same_content_in_another_layout_is_not_rewritten(self):
        env, _before = self.fallback(
            data_root_pack=dict(raw=json.dumps(pack_payload(), ensure_ascii=True, indent=4).encode("utf-8")),
            shipped=dict(raw=json.dumps(pack_payload(), ensure_ascii=False).encode("utf-8")))
        before = env.snapshot()
        with mock.patch.object(LocaleFiles, "install", side_effect=AssertionError("rewritten")):
            self.assertEqual(env.prepare(env.service()), ("up_to_date", "no_marker"))
        self.assertEqual(env.snapshot(), before)

    def test_damaged_pack_is_replaced(self):
        env, _before = self.fallback(data_root_pack=dict(raw=b'{"format_version": 1, "messag'))
        self.assertEqual(env.prepare(env.service()), ("updated", "no_marker"))
        self.assertEqual(env.read_pack(), pack_payload())

    def test_invalid_shipped_pack_keeps_the_installed_one(self):
        cases = {
            "unknown_key": dict(payload=pack_payload(messages={"ko.no_such_key": "x"})),
            "parameter_mismatch": dict(payload=pack_payload(messages={"ui.settings.finished.self": "{extra}"})),
            "invalid_json": dict(raw=b"{not json"),
            "not_an_object": dict(raw=b"[1, 2]"),
            "incompatible_catalog": dict(payload=pack_payload(catalog_id="other-ui")),
        }
        for name, shipped in cases.items():
            with self.subTest(case=name):
                env, before = self.fallback(data_root_pack=dict(payload=pack_payload(messages=OLDER_KO)),
                                            shipped=shipped, preferences={"locale": KO_LOCALE})
                installed = env.pack.read_bytes()
                language = env.service()
                self.assertEqual(env.prepare(language), ("rejected", "no_marker"))
                self.assertEqual(env.pack.read_bytes(), installed)
                self.assertEqual(env.preferences.read_bytes(), before)
                self.assertEqual(language.startup().catalog.render("common.cancel"), OLDER_KO["common.cancel"])

    def test_shipped_pack_for_another_locale_touches_no_pack(self):
        env, _before = self.fallback(data_root_pack=dict(payload=pack_payload(messages=OLDER_KO)),
                                     shipped=dict(payload=pack_payload(locale="en-US", display_name="English")))
        other = env.write_pack(pack_payload(locale="en-US", display_name="English", messages={"common.cancel": "Cancel"}),
                               path=env.paths.locale_patch_dir / "en-US.json").read_bytes()
        before = env.snapshot()
        self.assertEqual(env.prepare(env.service()), ("rejected", "no_marker"))
        self.assertEqual(env.snapshot(), before)
        self.assertEqual((env.paths.locale_patch_dir / "en-US.json").read_bytes(), other)

    def test_write_failure_keeps_the_installed_pack_and_never_blocks_startup(self):
        env, _before = self.fallback(data_root_pack=dict(payload=pack_payload(messages=OLDER_KO)),
                                     preferences={"locale": KO_LOCALE})
        installed = env.pack.read_bytes()

        def fail(*_args):
            raise OSError("synthetic replace failure")

        language = env.service()
        with mock.patch.object(json_store.os, "replace", fail):
            self.assertEqual(env.prepare(language), ("error", "no_marker"))
        self.assertEqual(env.pack.read_bytes(), installed)
        self.assertEqual(sorted(path.name for path in env.paths.locale_patch_dir.iterdir()), [f"{KO_LOCALE}.json"])
        self.assertEqual(language.startup().catalog.render("common.cancel"), OLDER_KO["common.cancel"])

    def test_without_shipped_pack_nothing_changes(self):
        env = InstallFixture(self, data_root=FALLBACK_ROOT)
        env.write_pack(pack_payload(messages=OLDER_KO))
        before = env.snapshot()
        self.assertEqual(env.prepare(env.service()), ("no_shipped_pack", "no_marker"))
        self.assertEqual(env.snapshot(), before)

    def test_normal_install_reads_no_pack(self):
        env = InstallFixture(self)
        env.write_pack(pack_payload(messages=OLDER_KO))  # {app}\config\locales is the data root's own folder
        before = env.snapshot()
        with mock.patch.object(application_runtime, "read_catalog_file", side_effect=AssertionError("read")):
            self.assertEqual(env.prepare(env.service()), ("same_root", "no_marker"))
        self.assertEqual(env.snapshot(), before)


class StartupIntegrationTests(unittest.TestCase):
    """The real prepare_application_runtime() on a temp install (data root = {app} unless stated otherwise)."""

    def setUp(self):
        environment = mock.patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)

    def start(self, env: InstallFixture):
        runtime = application_runtime.prepare_application_runtime(
            package_root=env.package, app_dir=env.app, data_root=env.data_root)
        self.addCleanup(runtime.close)
        return runtime

    @unittest.skipUnless(KO_PACK.is_file(), "l10n-240 ko-KR pack not found")
    def test_installed_ko_pack_is_selected_once_at_startup(self):
        env = InstallFixture(self)
        env.write_pack(raw=KO_PACK.read_bytes())
        env.write_marker()
        runtime = self.start(env)
        selection = runtime.language_settings.startup()
        self.assertEqual((selection.catalog.locale, selection.warning_code), (KO_LOCALE, ""))
        self.assertEqual(selection.catalog.render("common.cancel"), "취소")  # the real pack, via upstream's loader
        self.assertEqual(env.read_preferences(), {"locale": KO_LOCALE})
        self.assertFalse(env.marker.exists())
        # (A second full start needs a real game_static.sqlite3 for upstream's account migration; the unit test
        # test_marker_without_user_locale_selects_korean_and_removes_marker covers the next start instead.)

    def test_without_marker_startup_matches_upstream(self):
        env = InstallFixture(self)
        env.write_pack()
        runtime = self.start(env)
        selection = runtime.language_settings.startup()
        self.assertEqual((selection.catalog.locale, selection.warning_code), ("zh-CN", ""))
        self.assertFalse(env.preferences.exists())
        self.assertFalse((env.app / "ko_patch").exists())

    def test_user_choice_survives_startup_with_marker(self):
        env = InstallFixture(self)
        env.write_pack()
        env.write_marker()
        before = env.write_preferences({"locale": "zh-CN"})
        runtime = self.start(env)
        self.assertEqual(runtime.language_settings.startup().catalog.locale, "zh-CN")
        self.assertEqual(env.preferences.read_bytes(), before)
        self.assertFalse(env.marker.exists())

    def test_failed_auto_select_does_not_block_startup(self):
        env = InstallFixture(self)
        env.write_pack()
        env.write_marker()
        with mock.patch.object(LanguageSettingsService, "select", side_effect=RuntimeError("synthetic")):
            runtime = self.start(env)
        self.assertEqual(runtime.language_settings.startup().catalog.locale, "zh-CN")
        self.assertTrue(env.marker.is_file())

    def test_fallback_data_root_start_uses_the_pack_of_the_installed_ko_patch(self):
        env = InstallFixture(self, data_root=FALLBACK_ROOT)
        env.write_pack(pack_payload(messages=OLDER_KO))  # left by an older KO patch
        env.write_pack(path=env.shipped)  # what the KO patch now installed
        before = env.write_preferences({"locale": KO_LOCALE})
        runtime = self.start(env)
        selection = runtime.language_settings.startup()
        self.assertEqual((selection.catalog.locale, selection.warning_code), (KO_LOCALE, ""))
        self.assertEqual(selection.catalog.render("common.cancel"), SYNTHETIC_KO["common.cancel"])
        self.assertEqual(env.preferences.read_bytes(), before)


class DataRootContractTests(unittest.TestCase):
    """How 2.4.0 finds {app} and the data root: the installer writes the pack to {app}\\config\\locales."""

    def temp(self) -> Path:
        temp = tempfile.TemporaryDirectory(prefix="ko-runtime-roots-", ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        return Path(temp.name).resolve()

    def test_frozen_build_takes_install_folder_from_executable(self):
        root = self.temp()
        exe = root / "NTE Drive Calc" / "NTE_Drive_Calc.exe"
        bundle = root / "NTE Drive Calc" / "_internal"
        with mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.object(sys, "_MEIPASS", str(bundle), create=True), \
                mock.patch.object(sys, "executable", str(exe)):
            self.assertEqual(application_runtime_paths.resolve_application_roots(), (bundle, exe.parent))

    def test_normal_install_uses_install_folder_as_data_root(self):
        root = self.temp()
        app, local = root / "NTE Drive Calc", root / "LocalAppData"
        app.mkdir()
        data_root = application_runtime_paths.select_runtime_data_root(app, packaged=True, local_appdata=str(local))
        self.assertEqual(data_root, app)
        paths = ApplicationPaths.from_roots(root=app / "_internal", app_dir=app, data_root=data_root,
                                            bundled_config_dir=app / "_internal" / "config",
                                            asset_dir=app / "_internal" / "assets", app_icon_path=app / "x.ico")
        self.assertEqual(paths.locale_patch_dir, app / "config" / "locales")
        self.assertEqual(paths.global_ui_preferences_file, app / "config" / "global_ui_preferences.json")
        self.assertEqual(paths.bundled_locale_dir, app / "_internal" / "assets" / "locales")
        self.assertFalse(local.exists())

    def test_unwritable_install_folder_falls_back_to_local_app_data(self):
        root = self.temp()
        app, local = root / "NTE Drive Calc", root / "LocalAppData"
        original = Path.mkdir

        def mkdir(path, *args, **kwargs):
            if path == app or app in path.parents:
                raise PermissionError("synthetic read-only install folder")
            return original(path, *args, **kwargs)

        with mock.patch.object(Path, "mkdir", mkdir):
            data_root = application_runtime_paths.select_runtime_data_root(
                app, packaged=True, local_appdata=str(local))
        self.assertEqual(data_root, local / "NTE Drive Calc")
        paths = ApplicationPaths.from_roots(root=app / "_internal", app_dir=app, data_root=data_root,
                                            bundled_config_dir=app / "_internal" / "config",
                                            asset_dir=app / "_internal" / "assets", app_icon_path=app / "x.ico")
        self.assertEqual(paths.locale_patch_dir, local / "NTE Drive Calc" / "config" / "locales")


class KoTextsTests(unittest.TestCase):
    def test_every_text_has_chinese_and_korean(self):
        base = _MODULE["zh"]
        for key, (chinese, korean) in TEXTS.items():
            with self.subTest(key=key):
                self.assertNotIn(key, base.messages)  # new texts never shadow a catalog key
                self.assertTrue(any("一" <= char <= "鿿" for char in chinese))
                self.assertFalse(any("가" <= char <= "힣" for char in chinese))
                self.assertTrue(any("가" <= char <= "힣" for char in korean))
                self.assertFalse(any("一" <= char <= "鿿" for char in korean))

    def test_korean_only_when_frozen_catalog_is_ko_kr(self):
        for key, (chinese, korean) in TEXTS.items():
            with self.subTest(key=key):
                self.assertEqual(ko_text(key, _MODULE["ko"]), korean)
                self.assertEqual(ko_text(key, _MODULE["zh"]), chinese)
                self.assertEqual(ko_text(key, None), chinese)
                self.assertEqual(ko_text(key, SimpleNamespace(locale="en-US")), chinese)

    def test_text_module_is_import_light(self):
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import src.i18n_ko_texts; "
                "print(sorted(m for m in sys.modules if m.startswith(('src.', 'PySide6'))))")
        result = subprocess.run([sys.executable, "-B", "-c", code, str(OVERLAY)], capture_output=True, text=True,
                                timeout=60, cwd=tempfile.gettempdir())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "['src.i18n_ko_texts']")

    def test_every_text_is_listed_in_the_runtime_report(self):
        """Finding R17: the module docstring points to the texts table of reports/ko_runtime.md for every key."""
        report = (OVERLAY / "reports" / "ko_runtime.md").read_text(encoding="utf-8")
        rows = {line.split("|")[1].strip().strip("`"): line for line in report.splitlines()
                if line.startswith("| `ko")}
        for key, (chinese, korean) in TEXTS.items():
            with self.subTest(key=key):
                self.assertIn(key, rows)
                self.assertIn(chinese.replace("\n", "⏎"), rows[key])
                self.assertIn(korean.replace("\n", "⏎"), rows[key])


class _UpdaterHarness(unittest.TestCase):
    """CalcUpdateController with the network layer faked (no test methods here)."""

    INSTALLER_URL = "https://synthetic.invalid/setup"
    real_confirmation = False  # True: the real KO confirmation runs (its QMessageBox is scripted by the test)

    def setUp(self):
        self.events, self.closes, self.netdisk, self.warning_catalogs = [], [], [], []
        self.dialog_reminders = []
        self.answer, self.on_warning, self.dialog_action = True, None, "mirror"
        self.generation = 0
        self.settings = {"mirror_cdk": "fixture-cdk", "never_remind": False, "ignored_version": ""}
        self.parent = QWidget()
        self.addCleanup(self.parent.deleteLater)
        patches = [
            mock.patch.object(update_controller, "fetch_update_info", self.fake_fetch),
            mock.patch.object(update_controller, "download_update_installer", self.fake_download),
            mock.patch.object(update_controller, "launch_installer", self.fake_launch),
            mock.patch.object(update_controller, "discard_installer", lambda _receipt: self.events.append("discard")),
            mock.patch.object(mirror, "_open", self.no_network),
            mock.patch.object(mirror.subprocess, "Popen", self.no_network),
            mock.patch.object(update_dialogs, "show_update_dialog", self.fake_update_dialog),
            mock.patch.object(update_dialogs, "_show_mirror_cdk_required_dialog",
                              lambda *_args: self.events.append("cdk_required")),
            mock.patch.object(update_dialogs, "_show_mirror_project_download_dialog",
                              lambda *_args: self.events.append("download_failed")),
            mock.patch.object(update_controller.QMessageBox, "warning",
                              lambda *_args, **_kwargs: self.events.append("warning_box")),
            mock.patch.object(update_controller.QMessageBox, "information",
                              lambda *_args, **_kwargs: self.events.append("information_box")),
        ]
        if not self.real_confirmation:
            patches.append(mock.patch.object(update_dialogs, "_confirm_ko_official_update", self.fake_warning))
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    # -- fakes ---------------------------------------------------------------------------------------------------
    def fake_fetch(self, api_url, app_version, *, cdk="", cancel_check=None, **_kwargs):
        self.events.append(("fetch", cdk))
        info = {"has_release": True, "latest": "9.9.9", "newer": True, "url": "", "release_url": "",
                "message": "fixture notes", "name": "9.9.9", "artifact_sha256": ""}
        if cdk:
            info["url"] = self.INSTALLER_URL
        return info

    def fake_download(self, url, **_kwargs):
        self.events.append(("download", url))
        return SimpleNamespace(path=Path("never-used.exe"))

    def fake_launch(self, _receipt, *, cancel_check=None):
        self.events.append("launch")
        return True

    def no_network(self, *_args, **_kwargs):
        raise AssertionError("a real update request or process was attempted")

    def fake_update_dialog(self, _parent, _style, _info, _version, *, show_group, show_netdisk, start_download,
                           text_catalog=None, reminders=True):
        self.events.append("update_dialog")
        self.dialog_reminders.append(reminders)
        if self.dialog_action == "mirror":
            start_download()
        elif self.dialog_action == "netdisk":
            show_netdisk(("fixture-netdisk",))
        return {"changed": False}

    def fake_warning(self, _parent, *, text_catalog=None):
        self.events.append("ko_warning")
        self.warning_catalogs.append(text_catalog)
        if self.on_warning is not None:
            self.on_warning()
        return self.answer

    # -- helpers -------------------------------------------------------------------------------------------------
    def controller(self, catalog):
        control = update_controller.CalcUpdateController(
            identity_provider=lambda: ("default", self.generation),
            load_settings=lambda: dict(self.settings), save_settings=lambda values: self.settings.update(values),
            style_sheet=lambda: "", show_group=lambda: None, show_netdisk=lambda links: self.netdisk.append(links),
            request_close=lambda: self.closes.append(True), parent=self.parent, update_channel="installer",
            text_catalog=catalog)
        view = QLabel(), QPushButton(), QPushButton(), QLineEdit()
        control.bind_view(status=view[0], check_button=view[1], download_button=view[2], cdk_editor=view[3])

        def dispose():
            control.begin_close()
            wait_until(lambda: not control.is_running())
            for widget in view:
                widget.deleteLater()
            QApplication.processEvents()

        self.addCleanup(dispose)
        return control, view

    def settled(self, control):
        return control._check is None and control._download is None and not control.is_running()


class UpdaterTests(_UpdaterHarness):
    """No automatic check, warning before an official update (the warning itself faked)."""

    def test_automatic_check_is_off_in_every_ui_language(self):
        self.assertFalse(update_controller.KO_AUTOMATIC_UPDATE_CHECK)
        for name in ("zh", "ko"):
            with self.subTest(locale=name):
                self.events.clear()
                control, _view = self.controller(_MODULE[name])
                control.startup()
                self.assertFalse(control._startup_timer.isActive())
                control._startup_ready()  # even a stray timer tick starts nothing
                control.check(manual=False)  # nor does any other automatic caller
                pump(1.4)  # longer than upstream's 1.2 s startup delay
                self.assertEqual(self.events, [])
                self.assertTrue(self.settled(control))
                self.assertFalse(control._prompt_timer.isActive())

    def test_manual_check_reaches_update_flow_and_warns_before_download(self):
        control, _view = self.controller(_MODULE["zh"])
        control.check(manual=True)
        wait_until(lambda: self.closes)
        self.assertEqual(self.events, [("fetch", ""), "update_dialog", "ko_warning", ("fetch", "fixture-cdk"),
                                       ("download", self.INSTALLER_URL), "launch"])
        self.assertIs(self.warning_catalogs[0], _MODULE["zh"])
        self.assertEqual(self.dialog_reminders, [False])  # the dialog's reminder options are disabled

    def test_declining_the_warning_starts_no_official_update(self):
        self.answer = False
        control, view = self.controller(_MODULE["ko"])
        control.check(manual=True)
        wait_until(lambda: "ko_warning" in self.events and self.settled(control))
        pump(0.3)
        self.assertEqual(self.events, [("fetch", ""), "update_dialog", "ko_warning"])
        self.assertIs(self.warning_catalogs[0], _MODULE["ko"])
        self.assertEqual(view[0].text(), _MODULE["ko"].render("ui.settings.finished.self"))
        self.assertTrue(view[1].isEnabled() and view[2].isEnabled())
        self.assertEqual(self.closes, [])

    def test_mirror_button_warns_before_requesting_the_installer(self):
        for answer in (False, True):
            with self.subTest(answer=answer):
                self.events.clear()
                self.closes.clear()
                self.answer = answer
                control, _view = self.controller(_MODULE["zh"])
                control.start_download()
                if answer:
                    wait_until(lambda: self.closes)
                    self.assertEqual(self.events, ["ko_warning", ("fetch", "fixture-cdk"),
                                                   ("download", self.INSTALLER_URL), "launch"])
                else:
                    pump(0.3)
                    self.assertEqual(self.events, ["ko_warning"])
                    self.assertTrue(self.settled(control))

    def test_missing_cdk_keeps_upstream_prompt_and_skips_the_warning(self):
        self.settings["mirror_cdk"] = ""
        control, _view = self.controller(_MODULE["zh"])
        control.start_download()
        self.assertEqual(self.events, ["cdk_required"])
        self.assertTrue(self.settled(control))

    def test_netdisk_entry_of_update_dialog_warns_first(self):
        self.dialog_action = "netdisk"
        for answer in (False, True):
            with self.subTest(answer=answer):
                self.events.clear()
                self.netdisk.clear()
                self.answer = answer
                control, _view = self.controller(_MODULE["zh"])
                control.check(manual=True)
                wait_until(lambda: "update_dialog" in self.events and self.settled(control))
                self.assertEqual(self.events, [("fetch", ""), "update_dialog", "ko_warning"])
                self.assertEqual(self.netdisk, [("fixture-netdisk",)] if answer else [])

    def test_account_switch_during_warning_starts_nothing(self):
        self.on_warning = lambda: setattr(self, "generation", self.generation + 1)
        control, _view = self.controller(_MODULE["zh"])
        control.start_download()
        pump(0.3)
        self.assertEqual(self.events, ["ko_warning"])
        self.assertTrue(self.settled(control))


class ZhCnUpdaterTests(_UpdaterHarness):
    """Decision D-zh, updater: under a zh-CN UI the KO exe still never checks on its own, and the real KO
    confirmation appears - in Chinese - before any official update is requested."""

    real_confirmation = True

    def scripted_box(self, click):
        test = self

        class Scripted(QMessageBox):
            def exec(box):
                roles = {box.buttonRole(button): button for button in box.buttons()}
                test.events.append(("confirmation", {
                    "title": box.windowTitle(), "text": box.text(), "detail": box.informativeText(),
                    "proceed": roles[QMessageBox.ButtonRole.AcceptRole].text(),
                    "cancel": roles[QMessageBox.ButtonRole.RejectRole].text(),
                    "default": box.defaultButton().text(),
                }))
                roles[QMessageBox.ButtonRole.AcceptRole if click == "proceed"
                      else QMessageBox.ButtonRole.RejectRole].click()
                return 0

        return Scripted

    def chinese_confirmation(self):
        zh = _MODULE["zh"]
        return ("confirmation", {
            "title": zh.render("settings.page.build_settings_page.update_card"),
            "text": TEXTS["ko.updates.official_installer.text"][0],
            "detail": TEXTS["ko.updates.official_installer.detail"][0],
            "proceed": TEXTS["ko.updates.official_installer.proceed"][0],
            "cancel": zh.render("common.cancel"), "default": zh.render("common.cancel"),
        })

    def test_no_automatic_update_check_under_zh_cn(self):
        self.dialog_action = None
        with zh_cn_display():
            # Control: with upstream's behaviour switched back on, this harness sees the automatic check + prompt.
            with mock.patch.object(update_controller, "KO_AUTOMATIC_UPDATE_CHECK", True):
                control, _view = self.controller(_MODULE["zh"])
                control.startup()
                self.assertTrue(control._startup_timer.isActive())
                wait_until(lambda: "update_dialog" in self.events and self.settled(control))
                self.assertEqual(self.events, [("fetch", ""), "update_dialog"])
                self.assertEqual(self.dialog_reminders, [True])
                control.begin_close()
            # The KO exe as shipped, same zh-CN catalog and settings: nothing happens, nothing is stored.
            self.events.clear()
            control, _view = self.controller(_MODULE["zh"])
            control.startup()
            self.assertFalse(control._startup_timer.isActive())
            pump(1.5)  # longer than upstream's 1.2 s startup delay
            self.assertEqual(self.events, [])
            self.assertTrue(self.settled(control))
            self.assertEqual(self.settings, {"mirror_cdk": "fixture-cdk", "never_remind": False, "ignored_version": ""})

    def test_official_update_is_confirmed_in_chinese_first(self):
        for entry in ("mirror", "netdisk"):
            for click in ("proceed", "cancel"):
                with self.subTest(entry=entry, click=click):
                    self.events.clear()
                    self.closes.clear()
                    self.netdisk.clear()
                    self.dialog_action = entry
                    with zh_cn_display(), mock.patch.object(update_dialogs, "QMessageBox", self.scripted_box(click)):
                        self.assertFalse(i18n_display.is_active())
                        control, view = self.controller(_MODULE["zh"])
                        control.check(manual=True)
                        if entry == "mirror" and click == "proceed":
                            wait_until(lambda: self.closes)
                        else:
                            wait_until(lambda: any(event[0] == "confirmation" for event in self.events
                                                   if isinstance(event, tuple)) and self.settled(control))
                            pump(0.3)
                    confirmation = self.chinese_confirmation()
                    expected = [("fetch", ""), "update_dialog", confirmation]
                    if entry == "mirror" and click == "proceed":
                        expected += [("fetch", "fixture-cdk"), ("download", self.INSTALLER_URL), "launch"]
                    self.assertEqual(self.events, expected)
                    self.assertFalse(any(HANGUL.search(text) for text in confirmation[1].values()))
                    self.assertEqual(self.netdisk, [("fixture-netdisk",)] if (entry, click) == ("netdisk", "proceed")
                                     else [])
                    if entry == "mirror" and click == "cancel":
                        self.assertEqual(view[0].text(), _MODULE["zh"].render("ui.settings.finished.self"))


@unittest.skipUnless((OFFICIAL_INTERNAL / "component-bundle.json").is_file(), "official 2.4.0 install not found")
class ZhCnGameFolderProtectionTests(unittest.TestCase):
    """Decision D-zh, protection: under a zh-CN UI the game-folder guard is active and speaks Chinese.

    Real deploy and cleanup code on a temp game folder (plain bytes, no DLL is loaded); the official 2.4.0 install
    is only read for its component bundle."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="ko-runtime-game-", ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.game = Path(temp.name) / "Win64"
        self.game.mkdir()
        (self.game / "HTGame.exe").write_bytes(b"MZ fake game")
        self.foreign = b"MZ ReShade-like d3d12 proxy " + os.urandom(4096)
        (self.game / "d3d12.dll").write_bytes(self.foreign)

    def files(self):
        return {path.relative_to(self.game).as_posix(): path.read_bytes()
                for path in self.game.rglob("*") if path.is_file()}

    def test_game_folder_protection_is_active_under_zh_cn(self):
        from src.integrations.components import game_folder_guard as guard
        from src.integrations.components import native_files
        from src.integrations.components.native_plugin_bundle import inspect_native_plugin_bundle
        from src.ui.controllers.native_plugin_deployment_ui import _deployment_error_hint

        zh = _MODULE["zh"]
        self.assertIs(guard.PROTECTION_ENABLED, True)
        kept = TEXTS["ko_overlay.protection.kept"][0].format(files="d3d12.dll")
        with zh_cn_display():
            self.assertFalse(i18n_display.is_active())
            # 1. Native deploy over a file this app did not install: refused before anything is written.
            before = self.files()
            with self.assertRaises(native_files.ForeignGameFileError) as caught:
                native_files.deploy_native_plugin(
                    application_root=OFFICIAL_INTERNAL, game_executable_path=self.game / "HTGame.exe",
                    operation_guard=lambda _capability: None, game_running=lambda: False)
            self.assertEqual(self.files(), before)
            self.assertEqual(caught.exception.files, ("d3d12.dll",))
            shown = display_projection.project(_deployment_error_hint(caught.exception))  # the dialog text
            self.assertEqual(shown.split("\n"), [
                TEXTS["ko_overlay.protection.deploy_refused"][0].format(files="d3d12.dll"),
                zh.render(guard.TEXT_LOADER_HINT[0]),
            ])
            self.assertIsNone(HANGUL.search(shown))
            # 2. Manual cleanup: the calculator's own plugin goes, the foreign d3d12.dll stays and is named.
            bundle = inspect_native_plugin_bundle(OFFICIAL_INTERNAL)
            role = next(role for role, relative in bundle.deployment_paths.items()
                        if relative == "plugins/NTE_PluginUser.dll")
            own = self.game / "plugins" / "NTE_PluginUser.dll"
            own.parent.mkdir()
            own.write_bytes((OFFICIAL_INTERNAL / bundle.roles[role]).read_bytes())
            result = native_files.cleanup_manual_native_plugin(
                application_root=OFFICIAL_INTERNAL, game_executable_path=self.game / "HTGame.exe",
                managed_files={}, game_running=lambda: False)
            self.assertEqual(result.status, "cleaned")
            self.assertEqual(result.detail.split("\n")[-1], kept)
            self.assertIsNone(HANGUL.search(display_projection.project(result.detail)))
            self.assertFalse(own.exists())
            self.assertEqual((self.game / "d3d12.dll").read_bytes(), self.foreign)
            # 3. Upgrade guide evidence for the kept file: Chinese reason and loader hint from the zh-CN catalog.
            self.assertEqual(guard.upgrade_reason(["d3d12.dll"], zh),
                             TEXTS["ko_overlay.protection.upgrade_foreign"][0].format(files="d3d12.dll"))
            self.assertEqual(guard.loader_hint(zh), zh.render(guard.TEXT_LOADER_HINT[0]))


class WarningDialogTests(unittest.TestCase):
    """The real confirmation box, answered by a scripted QMessageBox (no event loop, no screen needed).

    Run with the display layers inert (zh_cn_display): the texts are checked exactly as the code sets them, whatever
    process-wide hooks earlier suites left installed; Korean text has no Han characters, so the KO hooks would leave
    the ko-KR box unchanged anyway."""

    def show(self, catalog, click):
        seen = []

        class Scripted(QMessageBox):
            def exec(box):
                roles = {box.buttonRole(button): button for button in box.buttons()}
                seen.append({
                    "title": box.windowTitle(), "text": box.text(), "detail": box.informativeText(),
                    "format": box.textFormat(), "icon": box.icon(),
                    "proceed": roles[QMessageBox.ButtonRole.AcceptRole].text(),
                    "cancel": roles[QMessageBox.ButtonRole.RejectRole].text(),
                    "default": box.defaultButton().text(), "escape": box.escapeButton().text(),
                })
                roles[QMessageBox.ButtonRole.AcceptRole if click == "proceed"
                      else QMessageBox.ButtonRole.RejectRole].click()
                return 0

        parent = QWidget()
        parent._current_style_sheet = lambda: ""
        self.addCleanup(parent.deleteLater)
        with zh_cn_display(), mock.patch.object(update_dialogs, "QMessageBox", Scripted):
            result = update_dialogs._confirm_ko_official_update(parent, text_catalog=catalog)
        return result, seen[0]

    def test_texts_follow_the_frozen_catalog_and_cancel_is_default(self):
        for name, column in (("zh", 0), ("ko", 1)):
            catalog = _MODULE[name]
            for click, expected in (("proceed", True), ("cancel", False)):
                with self.subTest(locale=catalog.locale, click=click):
                    result, seen = self.show(catalog, click)
                    self.assertIs(result, expected)
                    cancel = catalog.render("common.cancel")
                    self.assertEqual(seen, {
                        "title": catalog.render("settings.page.build_settings_page.update_card"),
                        "text": TEXTS["ko.updates.official_installer.text"][column],
                        "detail": TEXTS["ko.updates.official_installer.detail"][column],
                        "format": Qt.TextFormat.PlainText, "icon": QMessageBox.Icon.Warning,
                        "proceed": TEXTS["ko.updates.official_installer.proceed"][column],
                        "cancel": cancel, "default": cancel, "escape": cancel,
                    })


class UpdateDialogReminderTests(unittest.TestCase):
    """The real update dialog: in the KO exe its two reminder options are disabled with a tooltip (no automatic
    reminder exists); with upstream's default they work and store what upstream stores."""

    def show(self, catalog, reminders):
        seen = []

        class Scripted(QDialog):
            def exec(dialog):
                boxes = dialog.findChildren(QCheckBox)
                seen.append(sorted((box.text(), box.isEnabled(), box.isChecked(), box.toolTip()) for box in boxes))
                for box in boxes:
                    box.click()  # a user ticking both options (a disabled box ignores it)
                return 0

        parent = QWidget()
        self.addCleanup(parent.deleteLater)
        info = {"latest": "9.9.9", "message": "fixture notes", "release_url": ""}
        with zh_cn_display(), mock.patch.object(update_dialogs, "QDialog", Scripted):
            result = update_dialogs.show_update_dialog(
                parent, "", info, "2.4.0", show_group=lambda: None, show_netdisk=lambda _links: None,
                start_download=lambda: None, text_catalog=catalog, reminders=reminders)
        return result, seen[0]

    def labels(self, catalog):
        return sorted(catalog.render(f"ui.settings.show_update_dialog.{name}") for name in ("ignore_cb", "never_cb"))

    def test_reminder_options_are_disabled_in_every_ui_language(self):
        for name in ("zh", "ko"):
            catalog = _MODULE[name]
            with self.subTest(locale=catalog.locale):
                result, boxes = self.show(catalog, reminders=False)
                tooltip = plain_tooltip(ko_text("ko.updates.reminder_options.unavailable", catalog))
                self.assertEqual(boxes, [(label, False, False, tooltip) for label in self.labels(catalog)])
                self.assertEqual(result, {"changed": False})  # nothing reaches the stored settings
                if name == "zh":
                    self.assertIsNone(HANGUL.search(tooltip))

    def test_upstream_default_keeps_the_options(self):
        catalog = _MODULE["zh"]
        result, boxes = self.show(catalog, reminders=True)
        self.assertEqual(boxes, [(label, True, False, "") for label in self.labels(catalog)])
        self.assertEqual(result, {"changed": True, "never_remind": True, "ignored_version": "9.9.9"})


class SourceReleaseDocsTests(unittest.TestCase):
    """Finding R14: the source-release checklist and the 2.4.0 source-offer draft."""

    TODO = OVERLAY / "reports" / "source_release_todo.md"
    OFFER = OVERLAY / "reports" / "SOURCE_OFFER_240.draft.md"

    def test_offer_names_the_base_and_only_existing_modules(self):
        text = self.OFFER.read_text(encoding="utf-8")
        self.assertIn("5a9e554d1a126093a719fd3d23296108335f7a02", text)
        self.assertIn("https://github.com/NTE-tools/NTE-Drive-Calculator", text)
        modules = set(re.findall(r"src/[\w/]+\.py", text))
        self.assertGreaterEqual(len(modules), 28)  # the 21 recompiled + 7 added modules of reports/integration.md
        self.assertEqual(sorted(module for module in modules if not (OVERLAY / module).is_file()), [])

    def test_checklist_covers_the_release_obligations(self):
        text = self.TODO.read_text(encoding="utf-8")
        for needle in ("5a9e554", "LICENSE", "NOTICE", "5(a)", "rebuild_exe_l10n.py", "gen_game_ko.py",
                       "sweep_game_db.py", "collect_component_hashes_240.py", "static.nanoka.cc", "Global 2.3.7",
                       "KO 2.3.1", "hxwd94666", "NTE-tools", "NTEUID", "MiSans", "reports/tmp",
                       "reports/share_samples", "reports/review_tmp", "data/nanoka-cache"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_documents_carry_no_personal_paths_or_addresses(self):
        for path in (self.TODO, self.OFFER):
            text = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                self.assertIsNone(re.search(r"[A-Za-z]:[\\/]+Users[\\/]", text, re.IGNORECASE))
                self.assertIsNone(re.search(r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}", text))


if __name__ == "__main__":
    unittest.main()
