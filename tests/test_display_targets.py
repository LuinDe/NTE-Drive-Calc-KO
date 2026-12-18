# KO overlay: game-data hook targets of the KO display layer (2.4.0 modules).
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_display_support as support  # noqa: E402

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402

Qt = QtCore.Qt


def setUpModule():
    support.activate()


def tearDownModule():
    support.deactivate()


def _hangul(text: str) -> bool:
    return any("가" <= ch <= "힣" for ch in text)


class IdentificationManualTest(unittest.TestCase):
    """The manual identification box shows Korean while its parser keeps receiving Chinese names."""

    @classmethod
    def setUpClass(cls):
        cls.state = support.ko_display()
        cls.display = cls.state["display"]
        from src.domain.equipment.properties.stat_catalog import StatCatalog
        from src.features.identification.manual_parsing import IdentificationManualParsingMixin

        cls.mixin = IdentificationManualParsingMixin
        table, categories = support.terms()
        picked = []
        for key in sorted(table):
            if (categories.get(key) != "stat" or len(key) < 2 or "%" in key or " " in key
                    or not _hangul(cls.display.tr(key))):
                continue
            probe = StatCatalog(gold_base_values={key: 1.0})
            if cls.mixin._resolve_stat_name(None, key, percent=False, stat_catalog=probe) == key:
                picked.append(key)
            if len(picked) == 2:
                break
        assert len(picked) == 2, "no stat names in TERMS"
        cls.stats = picked
        cls.catalog = StatCatalog(gold_base_values={picked[0]: 1.0, picked[1]: 2.0})

    def _parse(self, text, parser=None):
        parser = parser or self.mixin._parse_manual_stats
        return parser(self.mixin(), text, quality="Gold", grid_equivalent=1, stat_catalog=self.catalog)

    def test_korean_lines_reach_the_parser_in_chinese(self):
        first, second = self.stats
        korean = f"{self.display.tr(first)} 12\n{self.display.tr(second)} 7"
        self.assertEqual(self._parse(korean), {first: 1.0, second: 2.0})
        upstream = self.display._original(self.mixin, "_parse_manual_stats")
        self.assertEqual(self._parse(korean, upstream), {}, "the upstream parser alone cannot read Korean names")
        self.assertEqual(self._parse(f"{first} 12\n{second} 7"), {first: 1.0, second: 2.0})

    def test_box_round_trip_unchanged_and_edited(self):
        from src.ui.common.plain_text_edit import PlainTextOnlyTextEdit

        first, second = self.stats
        box = PlainTextOnlyTextEdit()
        source = f"{first}: 12\n{second}: 7"
        box.setPlainText(source)
        self.assertNotEqual(box.document().toPlainText(), source)
        self.assertEqual(box.toPlainText(), source)
        cursor = box.textCursor()
        cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
        cursor.insertText("0")
        edited = box.toPlainText()
        # Review R03: the edited line keeps the Chinese stat name KO substituted there; typed text stays typed.
        self.assertEqual(edited, f"{first}: 12\n{second}: 70")
        self.assertEqual(self._parse(edited), {first: 1.0, second: 2.0})

    def test_paste_keeps_the_given_text(self):
        from src.ui.common.plain_text_edit import PlainTextOnlyTextEdit

        box = PlainTextOnlyTextEdit()
        mime = QtCore.QMimeData()
        mime.setText(f"{self.stats[0]} 12")
        box.insertFromMimeData(mime)
        self.assertEqual(box.document().toPlainText(), f"{self.stats[0]} 12")

    def test_suit_line_selects_the_chinese_suit(self):
        table, categories = support.terms()
        suit = next(k for k in sorted(table) if categories.get(k) == "suit" and len(k) >= 2
                    and _hangul(self.display.tr(k)) and "：" not in k)

        class Form(self.mixin):
            def __init__(self):
                self.ident_tape_rb, self.ident_drive_rb = QtWidgets.QRadioButton(), QtWidgets.QRadioButton()
                self.ident_quality_combo, self.ident_set_combo = QtWidgets.QComboBox(), QtWidgets.QComboBox()
                self.ident_main_combo = QtWidgets.QComboBox()
                self.ident_set_combo.addItem("-", "-")
                self.ident_set_combo.addItem(suit, suit)
                self._shape_areas, self.all_set_names = {}, [suit]

            def _set_combo_data(self, combo, value):
                index = combo.findData(value)
                if index >= 0:
                    combo.setCurrentIndex(index)

            def _get_tape_main_stats_pool(self):
                return []

            def _on_identify_type_changed(self):
                pass

        form = Form()
        keyword = self.display.tr("套装")  # ui-text: internal
        form._apply_identify_manual_fields(f"{keyword}: {self.display.tr(suit)}")
        self.assertEqual(form.ident_set_combo.currentData(), suit)


class ModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = support.ko_display()
        cls.display = cls.state["display"]
        cls.name = support.official_name("character")

    def test_warehouse_model_display_role(self):
        from src.features.inventory.warehouse.display.cards import WarehouseInventoryModel

        model = WarehouseInventoryModel()
        item = {"title": "Type", "item_name": self.name, "suit_name": "x"}
        model.set_items([item])
        index = model.index(0, 0)
        shown = model.data(index, Qt.ItemDataRole.DisplayRole)
        self.assertIn(self.display.tr(self.name), shown)
        self.assertNotIn(self.name, shown)
        self.assertEqual(model.data(index, Qt.ItemDataRole.UserRole)["item_name"], self.name)

    def test_history_material_model_display_role(self):
        from src.features.toolbox.cultivation.history.history_materials import HistoryMaterialModel

        host = QtWidgets.QWidget()
        model = HistoryMaterialModel(lambda _item_id: None, host)
        model.set_materials([{"item_id": "1", "name": self.name, "required": 3, "allocated_equivalent": 1,
                              "remaining": 2}])
        shown = model.data(model.index(0, 0), Qt.ItemDataRole.ToolTipRole)
        self.assertTrue(shown.startswith(self.display.tr(self.name)))
        self.assertEqual(model.data(model.index(0, 0), Qt.ItemDataRole.UserRole)["name"], self.name)


class DiagnosticReportTest(unittest.TestCase):
    """Internal diagnostics stay Chinese: the nte-core report is shown exactly as produced."""

    def test_report_text_is_not_translated(self):
        state = support.ko_display()
        display = state["display"]
        from src.ui.controllers.environment_controller import EnvironmentControllerMixin

        name = support.official_name("character")
        report = f"{name}\nnte-core: ok"
        host = QtWidgets.QWidget()
        host.text_catalog = state["catalog"]
        seen = {}

        def grab():
            dialog = QtWidgets.QApplication.activeModalWidget()
            if dialog is None:
                QtCore.QTimer.singleShot(10, grab)
                return
            seen["report"] = dialog.findChild(QtWidgets.QPlainTextEdit).document().toPlainText()
            dialog.reject()

        QtCore.QTimer.singleShot(0, grab)
        EnvironmentControllerMixin._show_nte_core_diagnostic_report(host, report)
        self.assertEqual(seen["report"], report)
        self.assertEqual(display._raw_texts, {})
        edit = QtWidgets.QPlainTextEdit()
        edit.setPlainText(report)
        self.assertNotEqual(edit.document().toPlainText(), report, "other viewers still translate")


class FontTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = support.ko_display()
        cls.display = cls.state["display"]

    def test_theme_stylesheet_puts_malgun_gothic_first(self):
        from src.app import theme

        upstream = self.display._originals[(theme, "theme_style")]
        for name in ("dark", "black", "light"):
            with self.subTest(name):
                original = upstream(name)
                patched = theme.theme_style(name)
                self.assertIn('font-family:"Microsoft YaHei UI","Segoe UI"', original)
                self.assertEqual(patched, original.replace('font-family:"Microsoft YaHei UI"',
                                                           'font-family:"Malgun Gothic","Microsoft YaHei UI"'))
        self.assertIn('"Malgun Gothic","Microsoft YaHei UI"', theme.current_style_sheet())
        app = support.qt_app()
        try:
            theme.apply_app_theme(app, "light")
            self.assertIn('"Malgun Gothic","Microsoft YaHei UI"', app.styleSheet())
        finally:
            app.setStyleSheet("")

    def test_puzzle_board_font(self):
        from src.ui.equipment import puzzle_board

        font = puzzle_board.QFont("Microsoft YaHei UI", 8, puzzle_board.QFont.Bold)
        self.assertEqual(font.families(), ["Malgun Gothic", "Microsoft YaHei UI"])
        self.assertEqual((font.pointSize(), font.bold()), (8, True))
        self.assertIsInstance(font, QtGui.QFont)
        other = puzzle_board.QFont("Consolas", 9)
        self.assertEqual(other.families(), ["Consolas"])
        board = puzzle_board.PuzzleBoardWidget([["H_2", "XX"], ["0", "TAPE_15"]], cell_size=24)
        self.assertFalse(board.grab().isNull())


if __name__ == "__main__":
    unittest.main()
