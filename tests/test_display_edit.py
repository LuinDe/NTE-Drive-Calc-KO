# KO overlay: editable fields KO pre-filled give back the Chinese game names after a user edit (review R03).
"""A field KO filled with a Chinese name shows its Korean form.  When the user edits the field, the getter gives
back the Chinese for every name (and punctuation mark) KO itself substituted there that is still shown unchanged;
everything the user typed or changed stays as typed.  Runs on real widgets with the real data (support module)."""
from __future__ import annotations

import json
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_display_support as support  # noqa: E402

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402


def setUpModule():
    support.activate()


def tearDownModule():
    support.deactivate()


def _keys(widget, text):
    """Type ``text`` key by key, each key event carrying its character as an input method sends it.

    QTest.keyClicks cannot be used: PySide 6.12 aborts the process on characters outside Latin-1 (Hangul)."""
    for char in text:
        for kind in (QtCore.QEvent.Type.KeyPress, QtCore.QEvent.Type.KeyRelease):
            QtWidgets.QApplication.sendEvent(
                widget, QtGui.QKeyEvent(kind, 0, QtCore.Qt.KeyboardModifier.NoModifier, char))


def _type_at_end(widget, text):
    """What a user does: put the cursor at the end of the field and type."""
    if isinstance(widget, QtWidgets.QLineEdit):
        widget.setFocus()
        widget.end(False)
    else:
        cursor = widget.textCursor()
        cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
        widget.setTextCursor(cursor)
    _keys(widget, text)


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = support.ko_display()
        cls.display = cls.state["display"]
        cls.monster = support.official_name("monster")
        cls.character = support.official_name("character")
        cls.ko_monster = cls.display.tr(cls.monster)
        cls.ko_character = cls.display.tr(cls.character)
        assert cls.ko_monster != cls.monster and cls.ko_character != cls.character


class LineEditTest(_Base):
    def test_prefilled_name_with_appended_text_reads_back_chinese(self):
        edit = QtWidgets.QLineEdit()
        edit.setText(self.monster)
        self.assertEqual(edit.text(), self.monster)
        _type_at_end(edit, " 2")
        self.assertEqual(edit.displayText(), f"{self.ko_monster} 2")
        self.assertEqual(edit.text(), f"{self.monster} 2")

    def test_text_typed_before_and_after_the_name_stays_as_typed(self):
        edit = QtWidgets.QLineEdit()
        edit.setText(self.monster)
        edit.setFocus()
        edit.home(False)
        _keys(edit, "새 ")
        edit.end(False)
        _keys(edit, " 연습")
        self.assertEqual(edit.displayText(), f"새 {self.ko_monster} 연습")
        self.assertEqual(edit.text(), f"새 {self.monster} 연습")

    def test_a_changed_name_is_returned_as_typed(self):
        edit = QtWidgets.QLineEdit()
        edit.setText(self.monster)
        edit.setFocus()
        edit.end(False)
        QTest.keyClick(edit, QtCore.Qt.Key.Key_Backspace)
        self.assertEqual(edit.text(), self.ko_monster[:-1], "a name the user changed is not mapped back")
        edit.selectAll()
        _keys(edit, "직접 입력")
        self.assertEqual(edit.text(), "직접 입력")
        edit.clear()
        self.assertEqual(edit.text(), "")

    def test_only_what_ko_substituted_in_this_field_goes_back(self):
        edit = QtWidgets.QLineEdit()
        edit.setText(f"{self.monster}，{self.character}")
        shown = edit.displayText()
        self.assertEqual(shown, self.display.tr(f"{self.monster}，{self.character}"))
        _type_at_end(edit, f" / {self.ko_monster}")  # the user types a Korean name KO did not put there
        self.assertEqual(edit.text(), f"{self.monster}，{self.character} / {self.ko_monster}")
        plain = QtWidgets.QLineEdit()
        plain.setText("abc")
        _type_at_end(plain, self.ko_monster)
        self.assertEqual(plain.text(), f"abc{self.ko_monster}", "no record: what the user typed")

    def test_editable_combo_edit_field(self):
        combo = QtWidgets.QComboBox()
        combo.setEditable(True)
        combo.addItem("Lv.90")
        combo.setEditText(self.monster)
        self.assertEqual(combo.currentText(), self.monster)
        _type_at_end(combo.lineEdit(), " 2")
        self.assertEqual(combo.lineEdit().displayText(), f"{self.ko_monster} 2")
        self.assertEqual(combo.currentText(), f"{self.monster} 2")
        self.assertEqual(combo.lineEdit().text(), f"{self.monster} 2")

    def test_searchable_combo_query_stays_a_query(self):
        from src.ui.common.widgets import SearchableComboBox

        combo = SearchableComboBox()
        combo.addItem(self.character, self.character)
        combo.addItem(self.monster, self.monster)
        combo.refresh_search_items()
        combo.setCurrentIndex(1)
        combo._commit_current_item(1)
        self.assertEqual(combo.lineEdit().displayText(), self.ko_monster)
        self.assertEqual(combo.lineEdit().text(), self.monster)
        self.assertEqual(combo.currentText(), self.monster)
        query = self.ko_monster[:2]  # the start of the shown name: a search query, not the name
        combo.lineEdit().selectAll()
        _keys(combo.lineEdit(), query)
        self.assertEqual(combo.lineEdit().text(), query)
        self.assertEqual(combo.currentText(), query)

    def test_input_dialog_default_edited_by_the_user(self):
        seen = {}

        def type_into_dialog():
            dialog = QtWidgets.QApplication.activeModalWidget()
            if isinstance(dialog, QtWidgets.QInputDialog):
                edit = dialog.findChild(QtWidgets.QLineEdit)
                seen["shown"] = edit.displayText()
                _type_at_end(edit, " 2")
                dialog.accept()
            else:
                QtCore.QTimer.singleShot(10, type_into_dialog)

        QtCore.QTimer.singleShot(0, type_into_dialog)
        value, accepted = QtWidgets.QInputDialog.getText(None, "title", "label", QtWidgets.QLineEdit.EchoMode.Normal,
                                                         self.monster)
        self.assertTrue(accepted)
        self.assertEqual(seen["shown"], self.ko_monster)
        self.assertEqual(value, f"{self.monster} 2")


class TextEditorTest(_Base):
    def test_edited_line_reads_back_chinese(self):
        for cls in (QtWidgets.QPlainTextEdit, QtWidgets.QTextEdit):
            with self.subTest(cls.__name__):
                box = cls()
                box.setPlainText(f"{self.monster}\n{self.monster}")
                self.assertEqual(box.document().toPlainText(), f"{self.ko_monster}\n{self.ko_monster}")
                _type_at_end(box, "!")
                self.assertEqual(box.toPlainText(), f"{self.monster}\n{self.monster}!")

    def test_inserted_and_removed_lines(self):
        box = QtWidgets.QPlainTextEdit()
        box.setPlainText(f"{self.monster}: 1\n{self.character}: 2\nLv.90")
        cursor = box.textCursor()
        cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
        cursor.insertText(f"\n{self.ko_character}")  # a new line the user typed stays Korean
        self.assertEqual(box.toPlainText(), f"{self.monster}: 1\n{self.character}: 2\nLv.90\n{self.ko_character}")
        cursor = box.textCursor()
        cursor.movePosition(QtGui.QTextCursor.MoveOperation.Start)
        cursor.movePosition(QtGui.QTextCursor.MoveOperation.Down, QtGui.QTextCursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()  # the first line is gone
        self.assertEqual(box.toPlainText(), f"{self.character}: 2\nLv.90\n{self.ko_character}")


class TargetVitalsSaveTest(_Base):
    """src/features/battle_report/analysis/target_vitals.py stores the target name with the battle condition."""

    def _panel(self):
        from src.features.battle_report.analysis.target_vitals import BattleTargetVitalPanel

        panel = BattleTargetVitalPanel(text_catalog=self.state["catalog"])
        payloads = []
        panel.condition_save_requested.connect(payloads.append)
        panel._apply_preset({"target_name": self.monster, "enemy_level": 90, "scene": "outer_realm",
                             "resistances": {}})
        return panel, payloads

    def test_unchanged_and_edited_target_names_are_stored_in_chinese(self):
        panel, payloads = self._panel()
        edit = panel.target_name_edit
        self.assertEqual(edit.displayText(), self.ko_monster)
        panel._request_condition_save()
        self.assertEqual(payloads[-1]["target_name"], self.monster)
        _type_at_end(edit, " 2")
        panel._request_condition_save()
        self.assertEqual(payloads[-1]["target_name"], f"{self.monster} 2")
        edit.selectAll()
        _keys(edit, "직접 입력")
        panel._request_condition_save()
        self.assertEqual(payloads[-1]["target_name"], "직접 입력")


class PiecesTest(_Base):
    """The term pass as pieces reproduces tr() exactly; edits map back only through these pieces."""

    def test_pieces_reproduce_tr(self):
        from src.integrations.preferences.locale_files import literal_keys

        display = self.display
        sweep = json.loads((support.OVERLAY / "data" / "game_ko" / "sweep_240.json").read_text(encoding="utf-8"))
        texts = [row["text"] for row in sweep["strings"]]
        rng = random.Random(240)
        keys = sorted(k for k in display._tables.terms if not k.startswith("<"))
        texts += [f"{rng.choice(keys)}的{rng.choice(keys)}，{rng.choice(keys)}：{rng.choice(keys)}。"
                  for _ in range(600)]
        texts += rng.sample(sorted(literal_keys()), 600)
        collapsed = []
        for text in texts:
            pieces = display._tr_pieces(text)
            self.assertEqual("".join(r for r, _s in pieces), text)
            self.assertEqual("".join(s for _r, s in pieces), display.tr(text), text)
            # One substituted piece is right for a whole TERMS/DESC text; anything else means the step-by-step
            # pieces disagreed with tr() and fell back to the whole text.
            if (len(pieces) == 1 and pieces[0][0] != pieces[0][1] and text not in display._tables.terms
                    and display._desc_lookup(display._tables.desc, text) is None):
                collapsed.append(text)
        self.assertEqual(collapsed, [])

    def test_names_and_punctuation_are_pieces_of_their_own(self):
        text = f"{self.monster}，{self.character}"
        pieces = self.display._tr_pieces(text)
        self.assertIn((self.monster, self.ko_monster), pieces)
        self.assertIn((self.character, self.ko_character), pieces)
        self.assertIn(("，", ", "), pieces)

    def test_kept_chinese_text_in_an_edited_field(self):
        """Review round 2 (N06): a kept-Chinese (Exe 1074) text inside a pre-filled line is shown as stored, and an
        edit around it gives back the received line plus what the user typed."""
        terms, categories = support.terms()
        tables = self.display._tables
        exe = next(key for key in sorted(terms) if terms[key] == key and categories.get(key) == "exe-todo"
                   and key in tables.scan and "\n" not in key and not key.startswith("<")
                   and self.display._PUNCT_RE.search(key))
        text = f"{self.character}：{exe}"  # ui-text: internal
        edit = QtWidgets.QLineEdit()
        edit.setText(text)
        self.assertEqual(edit.displayText(), f"{self.ko_character}: {exe}")
        _type_at_end(edit, " 2")
        self.assertEqual(edit.displayText(), f"{self.ko_character}: {exe} 2")
        self.assertEqual(edit.text(), f"{text} 2")


if __name__ == "__main__":
    unittest.main()
