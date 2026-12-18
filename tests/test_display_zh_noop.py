# KO overlay: with the zh-CN catalog the KO display layer installs nothing (checked in a fresh process).
"""Coordinator decision D-zh: with the UI catalog frozen as zh-CN the display layer is a strict no-op - no Qt hook,
no projection guard (upstream's own lru-cached _project_cached stays in place), no data module, identical output.
The exe-level KO behaviour that stays on in every UI language (game-folder protection, no update prompt, the KO
confirmation, disabled reminder options, share-image glyph fallback) is asserted by those modules' suites, not here."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _qt_attribute_snapshot() -> dict[str, int]:
    """Every Python-level function sitting on a Qt class (a monkeypatch always puts one there).

    PySide's own methods are builtin descriptors; enums and other attributes are created lazily, so only Python
    functions (plain or inside staticmethod/classmethod) are compared, by identity.
    """
    import types

    from PySide6 import QtCore, QtGui, QtWidgets

    snapshot = {}
    for module in (QtCore, QtGui, QtWidgets):
        for class_name, cls in list(vars(module).items()):
            if not isinstance(cls, type):
                continue
            for name, value in list(vars(cls).items()):
                function = value.__func__ if isinstance(value, (staticmethod, classmethod)) else value
                if isinstance(function, types.FunctionType):
                    snapshot[f"{module.__name__}.{class_name}.{name}"] = id(function)
    return snapshot


def _child_zh() -> dict:
    sys.path.insert(0, str(HERE))
    import test_display_support as support

    support.qt_app()
    before = _qt_attribute_snapshot()
    from src.app import theme
    from src.storage.sqlite.static_game_data_dao import StaticGameDataDao
    from src.ui.equipment import puzzle_board

    style_before = {name: theme.theme_style(name) for name in ("dark", "black", "light")}
    rows_before = StaticGameDataDao.__dict__["_rows"]
    # KO overlay (integration): inside the support temp root, which is removed at exit (no folder left per run).
    catalog = support.build_catalog("zh-CN", Path(tempfile.mkdtemp(prefix="ko_display_zh_", dir=support._temp_root())))
    from src import i18n_display
    from src.ui.common import display_projection
    from src.ui.common.display_projection import set_display_catalog
    from PySide6 import QtGui, QtWidgets

    cached_before = display_projection._project_cached
    # Same two calls, same order, as MainWindow.__init__ with a Chinese catalog.
    active = i18n_display.install(catalog.locale)
    set_display_catalog(catalog, excluded=frozenset())
    after = _qt_attribute_snapshot()
    changed = sorted(key for key in before.keys() | after.keys() if before.get(key) != after.get(key))
    name = "早雾"  # ui-text: internal
    label = QtWidgets.QLabel(name)
    combo = QtWidgets.QComboBox()
    combo.addItem(name)
    edit = QtWidgets.QLineEdit()
    edit.setText(name)
    edit.insert(" 2")
    font = puzzle_board.QFont("Microsoft YaHei UI", 8, puzzle_board.QFont.Bold)
    # Review round 3 (V3-M02): the battle report's name lists, built by its own code, show exactly as given (no rule
    # 5 under zh-CN): on an upstream-wrapped QLabel and a QListWidget, and through upstream's projection.
    from test_display_namelist import (DEMON_RULE, FEAST_RULE, RISHI_RULE, RISHI_VALUES, battle_report_lines)

    names = (catalog.messages[FEAST_RULE], catalog.messages[DEMON_RULE],
             catalog.messages[RISHI_RULE].format(**RISHI_VALUES))
    lists = list(battle_report_lines(catalog, [names[:1], names[2:], names, names[::-1]]))
    list_label, listed = QtWidgets.QLabel(), QtWidgets.QListWidget()
    lists_shown = []
    for line in lists:
        list_label.setText(line)
        listed.addItem(line)
        lists_shown.append([list_label.text(), listed.item(listed.count() - 1).text(), display_projection.project(line)])
    return {
        "name_lists": lists,
        "name_lists_shown": lists_shown,
        "project_cached_unchanged": display_projection._project_cached is cached_before,
        "project_cached_is_upstream_lru": type(display_projection._project_cached).__name__ == "_lru_cache_wrapper",
        "projection_guard_installed": hasattr(display_projection._project_cached, "_ko_template_rules"),
        "edited_line_edit": edit.text(),
        "locale": catalog.locale,
        "active": active,
        "is_active": i18n_display.is_active(),
        "report": i18n_display.install_report(),
        "changed_qt_attributes": changed,
        "data_modules_loaded": [m for m in ("src.i18n_data_ko", "src.i18n_desc") if m in sys.modules],
        "label": label.text(),
        "combo": [combo.currentText(), combo.itemText(0)],
        "tr": i18n_display.tr(name),
        "desc": i18n_display.desc(name),
        "styles_identical": all(theme.theme_style(n) is style_before[n] for n in style_before),
        "styles_have_malgun": any("Malgun" in s for s in style_before.values()),
        "board_font_is_qfont": puzzle_board.QFont is QtGui.QFont,
        "board_font_families": font.families(),
        "rows_unchanged": StaticGameDataDao.__dict__["_rows"] is rows_before,
        "theme_style_is_upstream": theme.theme_style.__module__ == "src.app.theme",
    }


def _child_ko_control() -> dict:
    """Control: the same snapshot does see the hooks once ko-KR is installed."""
    sys.path.insert(0, str(HERE))
    import test_display_support as support

    support.qt_app()
    before = _qt_attribute_snapshot()
    state = support.ko_display()
    after = _qt_attribute_snapshot()
    return {"active": state["active"],
            "changed_qt_attributes": sorted(k for k in after.keys() | before.keys() if before.get(k) != after.get(k))}


def _child_broken_data() -> dict:
    """ko-KR with an unloadable data module: nothing is installed and the failure is logged, not raised."""
    sys.path.insert(0, str(HERE))
    import test_display_support as support

    support.qt_app()
    before = _qt_attribute_snapshot()
    import importlib.abc

    class Broken(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if fullname == "src.i18n_data_ko":
                raise ImportError("synthetic broken data module")
            return None

    sys.meta_path.insert(0, Broken())
    from src import i18n_display

    logged = []
    i18n_display._logger = lambda: type("L", (), {
        "exception": lambda self, message, *a, **k: logged.append(message),
        "warning": lambda self, message, *a, **k: logged.append(message),
        "info": lambda self, message, *a, **k: logged.append(message)})()
    active = i18n_display.install("ko-KR")
    after = _qt_attribute_snapshot()
    return {"active": active, "report": i18n_display.install_report(), "logged": len(logged),
            "changed_qt_attributes": sorted(k for k in before if before[k] != after.get(k))}


def _run_child(mode: str) -> dict:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", NTE_TESTING="1", PYTHONIOENCODING="utf-8")
    completed = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), mode],
                               cwd=str(HERE.parent), env=env, capture_output=True, text=True,
                               encoding="utf-8", timeout=600)
    if completed.returncode != 0:
        raise AssertionError(f"child {mode} failed:\n{completed.stdout}\n{completed.stderr}")
    line = next(l for l in reversed(completed.stdout.splitlines()) if l.startswith("RESULT "))
    return json.loads(line[len("RESULT "):])


class ZhNoOpTest(unittest.TestCase):
    def test_zh_catalog_installs_nothing_and_display_is_upstream(self):
        result = _run_child("--child-zh")
        self.assertEqual(result["locale"], "zh-CN")
        self.assertFalse(result["active"])
        self.assertFalse(result["is_active"])
        self.assertEqual(result["report"], {})
        self.assertEqual(result["changed_qt_attributes"], [])
        self.assertEqual(result["data_modules_loaded"], [])
        self.assertEqual(result["label"], "早雾")  # ui-text: internal
        self.assertEqual(result["combo"], ["早雾", "早雾"])  # ui-text: internal
        self.assertEqual(result["tr"], "早雾")  # ui-text: internal
        self.assertEqual(result["desc"], "早雾")  # ui-text: internal
        self.assertTrue(result["styles_identical"])
        self.assertFalse(result["styles_have_malgun"])
        self.assertTrue(result["theme_style_is_upstream"])
        self.assertTrue(result["board_font_is_qfont"])
        self.assertEqual(result["board_font_families"], ["Microsoft YaHei UI"])
        self.assertTrue(result["rows_unchanged"])
        # D-zh: upstream's projection internals are untouched (no guard rules, no edit read-back mapping).
        self.assertTrue(result["project_cached_unchanged"])
        self.assertTrue(result["project_cached_is_upstream_lru"])
        self.assertFalse(result["projection_guard_installed"])
        self.assertEqual(result["edited_line_edit"], "早雾 2")  # ui-text: internal
        # Review round 3 (V3-M02): no guard rule 5 under zh-CN; the battle report's name lists show as built.
        self.assertGreaterEqual(len(result["name_lists"]), 10)
        self.assertTrue(any("、" in line for line in result["name_lists"]), "fixture: lists joined with '、'")
        for line, shown in zip(result["name_lists"], result["name_lists_shown"]):
            with self.subTest(line=line):
                self.assertEqual(shown, [line, line, line])

    def test_control_ko_install_is_visible_to_the_snapshot(self):
        result = _run_child("--child-ko")
        self.assertTrue(result["active"])
        changed = set(result["changed_qt_attributes"])
        for key in ("PySide6.QtWidgets.QLabel.setText", "PySide6.QtWidgets.QLabel.text",
                    "PySide6.QtWidgets.QComboBox.currentText", "PySide6.QtGui.QPainter.drawText"):
            self.assertIn(key, changed)

    def test_unloadable_data_installs_nothing_and_logs(self):
        result = _run_child("--child-broken-data")
        self.assertFalse(result["active"])
        self.assertTrue(result["report"]["tables"].startswith("failed: ImportError"))
        self.assertEqual(result["changed_qt_attributes"], [])
        self.assertGreaterEqual(result["logged"], 1)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1].startswith("--child"):
        sys.stdout.reconfigure(encoding="utf-8")
        children = {"--child-zh": _child_zh, "--child-ko": _child_ko_control,
                    "--child-broken-data": _child_broken_data}
        outcome = children[sys.argv[1]]()
        print("RESULT " + json.dumps(outcome, ensure_ascii=False))
    else:
        unittest.main()
