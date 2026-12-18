# KO overlay: Qt surfaces of the KO display layer (shown text Korean, getters return the received text).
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


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = support.ko_display()
        cls.display = cls.state["display"]
        cls.name = support.official_name("character")
        cls.other = next(n for n in sorted(cls.state["excluded"])
                         if n != cls.name and len(n) >= 2 and cls.display.tr(n) != n
                         and cls.state["projection"].project(n) == n)
        cls.ko = cls.display.tr(cls.name)
        cls.ko_other = cls.display.tr(cls.other)

    def original(self, owner, name):
        return self.display._original(owner, name)


class ComboBoxTest(_Base):
    def test_items_show_korean_and_read_back_chinese(self):
        combo = QtWidgets.QComboBox()
        combo.addItem(self.name, "data-1")
        combo.addItems([self.other])
        shown = self.original(QtWidgets.QComboBox, "itemText")
        self.assertEqual(shown(combo, 0), self.ko)
        self.assertEqual(shown(combo, 1), self.ko_other)
        self.assertEqual(combo.itemText(0), self.name)
        self.assertEqual(combo.itemText(1), self.other)
        self.assertEqual(combo.currentText(), self.name)
        self.assertEqual(combo.findText(self.other), 1)
        self.assertEqual(combo.findText(self.ko_other), 1)
        combo.setCurrentText(self.other)
        self.assertEqual(combo.currentIndex(), 1)
        self.assertEqual(combo.currentData(), None)
        combo.setItemText(0, self.other)
        self.assertEqual(shown(combo, 0), self.ko_other)
        self.assertEqual(combo.itemText(0), self.other)
        combo.insertItem(0, QtGui.QIcon(), self.name)
        self.assertEqual(shown(combo, 0), self.ko)
        self.assertEqual(combo.itemText(0), self.name)

    def test_first_item_signal_handler_already_reads_chinese(self):
        combo = QtWidgets.QComboBox()
        seen = []
        combo.currentIndexChanged.connect(lambda _index: seen.append(combo.currentText()))
        combo.addItem(self.name)
        self.assertEqual(seen, [self.name])

    def test_editable_combo_edit_text_reads_back(self):
        combo = QtWidgets.QComboBox()
        combo.setEditable(True)
        combo.addItems([self.other, "Lv.90"])
        combo.setCurrentIndex(1)
        combo.setCurrentText(self.name)
        self.assertEqual(combo.lineEdit().displayText(), self.ko)
        self.assertEqual(combo.currentText(), self.name)
        combo.lineEdit().setText("typed")
        self.assertEqual(combo.currentText(), "typed")

    def test_searchable_combo_accepts_the_shown_completion(self):
        from src.ui.common.widgets import SearchableComboBox

        combo = SearchableComboBox()
        combo.addItem(self.other, self.other)
        combo.addItem(self.name, self.name)
        combo.refresh_search_items()
        completions = combo._completion_model.stringList()
        self.assertEqual(completions, [self.ko_other, self.ko])
        combo._on_completion_activated(self.ko)
        self.assertEqual(combo.currentIndex(), 1)
        self.assertEqual(combo.currentText(), self.name)
        self.assertEqual(combo.lineEdit().displayText(), self.ko)
        combo._commit_current_item(1)
        self.assertEqual(combo.lineEdit().displayText(), self.ko)
        self.assertEqual(combo.lineEdit().text(), self.name)


class ItemTest(_Base):
    def test_table_widget_item(self):
        table = QtWidgets.QTableWidget(1, 2)
        changes = []
        table.itemChanged.connect(lambda item: changes.append(item.column()))
        item = QtWidgets.QTableWidgetItem(self.name)
        self.assertEqual(self.original(QtWidgets.QTableWidgetItem, "text")(item), self.ko)
        self.assertEqual(item.text(), self.name)
        table.setItem(0, 0, item)
        changes.clear()
        item.setText(self.other)
        self.assertEqual(changes, [0], "the KO record must not add an itemChanged signal")
        self.assertEqual(table.item(0, 0).text(), self.other)
        self.assertEqual(table.model().data(table.model().index(0, 0)), self.ko_other)
        # A user edit through the model replaces the display text: the getter returns what was typed.
        table.model().setData(table.model().index(0, 0), "edited", Qt.ItemDataRole.EditRole)
        self.assertEqual(item.text(), "edited")
        item.setToolTip(self.name)
        self.assertEqual(item.toolTip(), self.ko)

    def test_table_header_labels(self):
        table = QtWidgets.QTableWidget(1, 2)
        table.setHorizontalHeaderLabels([self.name, "Lv"])
        header = table.horizontalHeaderItem(0)
        self.assertEqual(table.model().headerData(0, Qt.Orientation.Horizontal), self.ko)
        self.assertEqual(header.text(), self.name)

    def test_tree_widget_item(self):
        tree = QtWidgets.QTreeWidget()
        tree.setColumnCount(2)
        changes = []
        tree.itemChanged.connect(lambda item, column: changes.append(column))
        item = QtWidgets.QTreeWidgetItem([self.name, "1"])
        tree.addTopLevelItem(item)
        shown = self.original(QtWidgets.QTreeWidgetItem, "text")
        self.assertEqual(shown(item, 0), self.ko)
        self.assertEqual(item.text(0), self.name)
        self.assertEqual(item.text(1), "1")
        changes.clear()
        item.setText(1, self.other)
        self.assertEqual(changes, [1])
        self.assertEqual(shown(item, 1), self.ko_other)
        self.assertEqual(item.text(1), self.other)
        item.setToolTip(0, self.other)
        self.assertEqual(item.toolTip(0), self.ko_other)

    def test_standard_item(self):
        model = QtGui.QStandardItemModel()
        item = QtGui.QStandardItem(self.name)
        model.appendRow(item)
        self.assertEqual(model.data(model.index(0, 0)), self.ko)
        self.assertEqual(item.text(), self.name)
        item.setText(self.other)
        self.assertEqual(model.data(model.index(0, 0)), self.ko_other)
        self.assertEqual(item.text(), self.other)

    def test_list_widget_add_item_text(self):
        widget = QtWidgets.QListWidget()
        widget.addItem(self.name)
        widget.addItems([self.other, "plain"])
        widget.insertItem(0, self.other)
        texts = [widget.item(i).text() for i in range(widget.count())]
        shown = [self.original(QtWidgets.QListWidgetItem, "text")(widget.item(i)) for i in range(widget.count())]
        self.assertEqual(texts, [self.other, self.name, self.other, "plain"])
        self.assertEqual(shown, [self.ko_other, self.ko, self.ko_other, "plain"])
        widget.item(1).setSelected(True)
        self.assertEqual([item.text() for item in widget.selectedItems()], [self.name])


class WidgetTest(_Base):
    def test_tab_widget(self):
        tabs = QtWidgets.QTabWidget()
        first, second = QtWidgets.QWidget(), QtWidgets.QWidget()
        tabs.addTab(first, self.name)
        tabs.insertTab(0, second, QtGui.QIcon(), self.other)
        bar_text = tabs.tabBar().tabText
        self.assertEqual([bar_text(0), bar_text(1)], [self.ko_other, self.ko])
        self.assertEqual([tabs.tabText(0), tabs.tabText(1)], [self.other, self.name])
        tabs.setTabText(1, self.other)
        self.assertEqual(bar_text(1), self.ko_other)
        self.assertEqual(tabs.tabText(1), self.other)

    def test_line_edit_and_paths(self):
        edit = QtWidgets.QLineEdit()
        edit.setText(self.name)
        self.assertEqual(edit.displayText(), self.ko)
        self.assertEqual(edit.text(), self.name)
        edit.selectAll()
        edit.insert("typed")
        self.assertEqual(edit.text(), "typed")
        path = f"C:\\Games\\{self.name}\\shot.png"
        edit.setText(path)
        self.assertEqual(edit.displayText(), path)

    def test_group_box_action_menu_and_form_row(self):
        box = QtWidgets.QGroupBox(self.name)
        self.assertEqual(self.original(QtWidgets.QGroupBox, "title")(box), self.ko)
        self.assertEqual(box.title(), self.name)
        menu = QtWidgets.QMenu()
        action = menu.addAction(self.name)
        self.assertEqual(self.original(QtGui.QAction, "text")(action), self.ko)
        self.assertEqual(action.text(), self.name)
        host = QtWidgets.QWidget()
        form = QtWidgets.QFormLayout(host)
        field = QtWidgets.QLineEdit()
        form.addRow(self.other, field)
        label = form.labelForField(field)
        self.assertEqual(self.original(QtWidgets.QLabel, "text")(label), self.ko_other)
        self.assertEqual(label.text(), self.other)
        self.assertIs(label.buddy(), field)
        check = QtWidgets.QCheckBox(self.other)
        self.assertEqual(self.original(QtWidgets.QAbstractButton, "text")(check), self.ko_other)
        self.assertEqual(check.text(), self.other)

    def test_message_box_constructor_setters_and_static(self):
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Icon.Information, self.name, self.other)
        self.assertEqual(box.windowTitle(), self.ko)
        self.assertEqual(box.text(), self.ko_other)
        box.setInformativeText(self.name)
        self.assertEqual(box.informativeText(), self.ko)
        seen = {}

        def close_box():
            dialog = QtWidgets.QApplication.activeModalWidget()
            if isinstance(dialog, QtWidgets.QMessageBox):
                seen["title"], seen["text"] = dialog.windowTitle(), dialog.text()
                dialog.done(0)
            else:
                QtCore.QTimer.singleShot(10, close_box)

        QtCore.QTimer.singleShot(0, close_box)
        QtWidgets.QMessageBox.warning(None, self.name, f"{self.other}!")
        self.assertEqual(seen, {"title": self.ko, "text": f"{self.ko_other}!"})

    def test_input_dialog_get_item_returns_the_original(self):
        chosen = {}

        def pick():
            dialog = QtWidgets.QApplication.activeModalWidget()
            if isinstance(dialog, QtWidgets.QInputDialog):
                chosen["items"] = list(dialog.comboBoxItems())
                dialog.setTextValue(chosen["items"][1])
                dialog.accept()
            else:
                QtCore.QTimer.singleShot(10, pick)

        QtCore.QTimer.singleShot(0, pick)
        value, accepted = QtWidgets.QInputDialog.getItem(None, self.name, self.name, [self.name, self.other], 0, False)
        self.assertTrue(accepted)
        self.assertEqual(chosen["items"], [self.ko, self.ko_other])
        self.assertEqual(value, self.other)


class TextEditTest(_Base):
    def test_plain_text_edit_reads_back_unchanged_and_edited_lines(self):
        for cls in (QtWidgets.QPlainTextEdit, QtWidgets.QTextEdit):
            with self.subTest(cls.__name__):
                edit = cls()
                source = f"{self.name}: 5.4%\n{self.other}: 12"
                edit.setPlainText(source)
                self.assertEqual(edit.document().toPlainText(), f"{self.ko}: 5.4%\n{self.ko_other}: 12")
                self.assertEqual(edit.toPlainText(), source)
                cursor = edit.textCursor()
                cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
                cursor.insertText("0")
                # Review R03: the edited line still gives back the Chinese name KO substituted there.
                self.assertEqual(edit.document().toPlainText(), f"{self.ko}: 5.4%\n{self.ko_other}: 120")
                self.assertEqual(edit.toPlainText(), f"{self.name}: 5.4%\n{self.other}: 120")

    def test_insert_plain_text_is_left_alone(self):
        # The log panel and the identification paste path use insertPlainText: never translated.
        edit = QtWidgets.QTextEdit()
        edit.insertPlainText(self.name)
        self.assertEqual(edit.document().toPlainText(), self.name)


class PaintingTest(_Base):
    def _render(self, draw, text):
        image = QtGui.QImage(240, 40, QtGui.QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.white)
        painter = QtGui.QPainter(image)
        try:
            draw(painter, QtCore.QRect(0, 0, 240, 40), int(Qt.AlignmentFlag.AlignLeft), text)
        finally:
            painter.end()
        return image

    def test_draw_text_paints_the_korean_text(self):
        original = self.original(QtGui.QPainter, "drawText")
        hooked = self._render(lambda p, *args: p.drawText(*args), self.name)
        expected = self._render(lambda p, *args: original(p, *args), self.ko)
        untranslated = self._render(lambda p, *args: original(p, *args), self.name)
        self.assertEqual(hooked, expected)
        self.assertNotEqual(hooked, untranslated)

    def test_font_metrics_measure_the_shown_text(self):
        metrics = QtGui.QFontMetrics(QtWidgets.QApplication.font())
        advance = self.original(QtGui.QFontMetrics, "horizontalAdvance")
        self.assertEqual(metrics.horizontalAdvance(self.name), advance(metrics, self.ko))
        self.assertEqual(metrics.horizontalAdvance(self.name, 1), advance(metrics, self.name, 1))

    def test_elided_text_keeps_the_callers_text_when_it_fits(self):
        metrics = QtGui.QFontMetrics(QtWidgets.QApplication.font())
        self.assertEqual(metrics.elidedText(self.name, Qt.TextElideMode.ElideRight, 1000), self.name)
        width = self.original(QtGui.QFontMetrics, "horizontalAdvance")(metrics, self.ko) // 2
        elided = metrics.elidedText(self.name, Qt.TextElideMode.ElideRight, width)
        self.assertTrue(elided.endswith("…"), elided)
        self.assertTrue(self.ko.startswith(elided[:-1]), elided)

    def test_style_draw_item_text_paints_the_korean_text(self):
        style = QtWidgets.QApplication.style()
        original = self.original(QtWidgets.QStyle, "drawItemText")
        palette = QtGui.QPalette()

        def draw(painter, rect, flags, text, use_original=False):
            fn = original if use_original else type(style).drawItemText
            fn(style, painter, rect, flags, palette, True, text)

        hooked = self._render(lambda p, *args: draw(p, *args), self.name)
        expected = self._render(lambda p, *args: draw(p, *args, use_original=True), self.ko)
        self.assertEqual(hooked, expected)


class TooltipTest(_Base):
    def test_widget_tooltip_reads_back(self):
        widget = QtWidgets.QWidget()
        widget.setToolTip(self.name)
        self.assertEqual(self.original(QtWidgets.QWidget, "toolTip")(widget), self.ko)
        self.assertEqual(widget.toolTip(), self.name)
        widget.setToolTip("")
        self.assertEqual(widget.toolTip(), "")

    def test_upstream_button_elision_keeps_owning_its_tooltip(self):
        from src.ui.common.text_catalog import ElidedTextLabel, set_button_text

        button = QtWidgets.QPushButton()
        button.resize(600, 30)
        set_button_text(button, self.name)
        self.assertEqual(self.original(QtWidgets.QAbstractButton, "text")(button), self.ko)
        self.assertEqual(button.toolTip(), "", "a complete translated caption needs no tooltip")
        button.setMinimumWidth(0)
        button.resize(36, 30)
        button._catalog_text_filter.refresh(button)
        self.assertIn(self.ko, self.original(QtWidgets.QWidget, "toolTip")(button))
        button.resize(600, 30)
        button._catalog_text_filter.refresh(button)
        self.assertEqual(button.toolTip(), "", "the automatic tooltip is cleared again")
        set_button_text(button, self.other)
        self.assertEqual(self.original(QtWidgets.QAbstractButton, "text")(button), self.ko_other)
        label = ElidedTextLabel(self.other)
        label.resize(600, 20)
        label.show()
        label._elide()
        self.assertEqual(self.original(QtWidgets.QLabel, "text")(label), self.ko_other)
        self.assertEqual(label.toolTip(), "")
        label.hide()


if __name__ == "__main__":
    unittest.main()
