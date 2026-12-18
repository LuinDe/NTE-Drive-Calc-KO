# KO overlay: one projection per text (review R01), KO-only surfaces and the projection guard's split rules.
"""Real widgets with the real ko-KR catalog and data (tests/test_display_support).

* R01: on every attribute upstream's display_projection wraps, the KO hook applies the term pass only to the text
  upstream projected; a second projection re-cut whole game names such as ``敌方光抗性提升`` (13 ``…提升`` names in
  the review evidence).  Surfaces and argument positions upstream does not project still get both passes.
* KO-only surfaces (review round 2, N03): ``_display`` is ``tr(project(text))`` for every text, so model data,
  ``QListWidget.addItem(str)`` and ``QPainter.drawText`` show a Chinese template line carrying a user's Hangul value
  exactly as upstream-wrapped setters do; an already projected line passed to them again stays whole (rule 4).
* Guard rule 4: an already projected (Hangul) line is never cut through a game term, also in upstream's own pass
  (directly rendered Korean catalog lines, ElidedTextLabel/TextActionButton which project and set again).  Round 2
  (N02): neither is a Chinese line by a template that starts with a placeholder (``{damage_type}提升`` on the
  battle report's ``Buff：伤害提升`` and ``暴击率提升、伤害提升``).  Round 3 (V3-M02): ``Buff：恶魔之血：伤害提升`` is a
  list of one registered rule-target name after ``Buff：`` and shows the catalog's Korean; since the game data's
  round 3 (TERMS 恶魔之血 = 악마의 피) the term pass alone shows it that way, so guard rule 5
  (``tests/test_display_namelist.py``) leaves it as received; rules 3 and 4 alone still leave it whole.
* Guard rule 3 (integration TODO 'A通'): two adjacent placeholders never split a Chinese word.
"""
from __future__ import annotations

import re
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from string import Formatter
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_display_support as support  # noqa: E402

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402

CJK = re.compile("[一-鿿]")
# The 13 game names the review found re-cut by the second projection (reports/review_round1.json R01), except that
# 全队攻击提升 keeps its Chinese as a whole since fix round 5 (coordinator ruling J01: an identity TERMS key, checked
# after the same prefixes in tests/test_integration_e2e.py); 防御力提升, another 提升 name with a Korean form whose
# wording a '{damage_type}提升' rendering cannot rebuild, stands in for it here.  It is a catalog text of its own (the
# guard's '返回{local_label}' rendering projects it as a variable), so the buff groups below use 敌方攻击力提升.
CUT_NAMES = ("伤害提升", "充能效率提升", "防御力提升", "敌方光抗性提升", "敌方咒抗性提升", "敌方攻击力提升",  # ui-text: internal
             "敌方暗抗性提升", "敌方灵抗性提升", "敌方生命值提升", "敌方相抗性提升", "敌方魂抗性提升", "暴击伤害提升",  # ui-text: internal
             "暴击率提升")  # ui-text: internal
PREFIXES = ("技能 · ", "说明：", "资产：")  # ui-text: internal
SKILL_CAPTION = "ui.static_catalog.detail_sections.caption_3"
FEAST = "auto.services.battle_report.targets.encounter.catalog.feast_candidates.fd875a0a9"
FEAST_HEALTH = "auto.services.battle_report.targets.encounter.catalog.feast_candidates.f131d101d"
IMPORT_FAILED = "ui.accounts.import_account.qmessagebox_3"
ELEMENT_BADGE = "ui.static_catalog.set_data.element_badge"
# Review round 2 (N02): '{damage_type}提升' starts with a placeholder, so it matches every line ending in 提升.
RESISTANCE_UP = "static_catalog.monster.feast.resistance_up"
TOPPLE_BUFF = "battle_report.topple.source.buff"  # 'Buff：{names}': the ko-KR pack leaves it to the Chinese base
HIT_SOURCES = "battle_report.hit_explanation.projection.line"  # '…\n  来源：{sources}'
BACK = "auto.features.static_catalog.page.update_navigation_buttons.fa031dfc1"  # '返回{local_label}'
MODULE_HELP = "warehouse.management.help.title"  # '{module}说明'
STAT_DAMAGE = "auto.features.allocation.results.results_bonus_view.display_bonus_stat_label.f86a97d66"  # '{value}属性伤害'
MISSING_ITEMS = "teams.loadout.issues"  # '缺项：{issues}'
REPLACEABLE = "ui.inventory.optimize_saved_equipment.loader"  # '可替换{value}'
# Buff-name groups of one projected modifier each, as the battle analysis names them (rule target names).
BUFF_GROUPS = (("伤害提升",), ("恶魔之血：伤害提升",), ("暴击率提升", "伤害提升"),  # ui-text: internal
               ("敌方攻击力提升", "敌方光抗性提升"), ("暴击率提升", "恶魔之血：伤害提升"))  # ui-text: internal
BUFF_NAMES = ("伤害提升", "暴击率提升", "敌方攻击力提升", "敌方光抗性提升")  # ui-text: internal
# The lines the round-2 review saw cut ('Buff：伤害 증가', 'Buff：恶魔之血：伤害 증가', '치명 확률 상승, 伤害 증가').
N02_LINES = ("Buff：伤害提升", "Buff：恶魔之血：伤害提升", "暴击率提升、伤害提升")  # ui-text: internal
# Round 3 (V3-M02): the second one is 'Buff：' + a registered rule-target name, shown with the catalog's Korean (by
# the term pass alone since the game data has 恶魔之血 = 악마의 피; guard rule 5 then leaves it as received).
N02_RULE5_LINE = N02_LINES[1]
DEMON_RULE = "auto.services.battle_report.buffs.equipment_suits.module.t263dcad1"  # '恶魔之血：伤害提升'


def setUpModule():
    support.activate()


def tearDownModule():
    support.deactivate()


def battle_report_buff_lines(catalog) -> list[str]:
    """Buff labels and source names exactly as the 2.4.0 battle report builds them: ``topple._buff_terms`` (catalog
    line ``Buff：{names}``, names joined with ``、``) and ``replay.support.replay_source_terms`` (``f"Buff：{names}"``),
    for a projection stand-in that carries ``BUFF_GROUPS``."""
    from src.services.battle_report.replay import support as replay_support
    from src.services.battle_report.replay import topple

    projection = SimpleNamespace(modifiers=tuple(
        SimpleNamespace(property_id="DamageUp", buff_names=group, interval_ids=(str(index),), additive_value=0.1,
                        confidence=0.8, target_scope="self")
        for index, group in enumerate(BUFF_GROUPS)))
    baseline = SimpleNamespace(source="snapshot", source_stats=(), stats=())
    lines: list[str] = []
    for term in topple._buff_terms(projection, ("DamageUp",), text_catalog=catalog):
        lines += [term.label, term.source_name]
    for term in replay_support.replay_source_terms(baseline, projection, ("DamageUp",)):
        lines += [term.label, term.source_name]
    return list(dict.fromkeys(lines))


def inspection_cell(text):
    """A cell of the hit inspection table (``inspection_widget.table``): ``QTableWidgetItem(text)`` + its tooltip."""
    item = QtWidgets.QTableWidgetItem(text)
    item.setToolTip(text)
    return item


@contextmanager
def ko_projections(display):
    """Records every projection the KO layer itself runs (upstream's own wrapper calls are not counted)."""
    calls = []
    original = display._project

    def counted(value):
        calls.append(value)
        return original(value)

    display._project = counted
    try:
        yield calls
    finally:
        display._project = original


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = support.ko_display()
        cls.display = cls.state["display"]
        cls.projection = cls.state["projection"]
        cls.catalog = cls.state["catalog"]
        from src.integrations.preferences.locale_files import bundled_text_catalog

        cls.base = bundled_text_catalog()

    def single(self, text):
        """What a widget must show: upstream's projection once, then the KO term pass."""
        return self.display.tr(self.projection.project(text))

    def whole(self, name):
        """The Korean the term pass writes for the game name inside a line: its TERMS name (fix round 5, J02b: tr()
        of the exact text 暴击伤害提升 gives the level-hint label's DESC wording 치명 피해 증가, a line 치명 피해 상승)."""
        korean = self.display._tables.terms.get(name) or self.display.tr(name)
        self.assertNotEqual(korean, name, f"fixture: {name} has a Korean form")
        return korean


class ProjectedOnceTest(_Base):
    """R01: the KO hooks on upstream-wrapped attributes never project a second time."""

    def test_skill_line_renders_whole_on_label_and_combo(self):
        text = "技能 · 敌方光抗性提升"  # ui-text: internal
        expected = self.single(text)
        self.assertIn(self.whole("敌方光抗性提升"), expected)  # ui-text: internal
        label = QtWidgets.QLabel()
        label.setText(text)
        self.assertEqual(support.shown(label, "text"), expected)
        combo = QtWidgets.QComboBox()
        combo.addItem(text)
        self.assertEqual(support.shown(combo, "itemText", 0), expected)
        # Read-back: the text the KO hook received (upstream's projected line, the game name still Chinese).
        self.assertEqual(label.text(), self.projection.project(text))
        self.assertEqual(combo.itemText(0), self.projection.project(text))

    def test_thirteen_names_render_whole_with_three_prefixes(self):
        label = QtWidgets.QLabel()
        combo = QtWidgets.QComboBox()
        for name in CUT_NAMES:
            korean = self.whole(name)
            for prefix in PREFIXES:
                text = prefix + name
                with self.subTest(text=text):
                    expected = self.single(text)
                    self.assertIn(korean, expected)
                    self.assertIsNone(CJK.search(expected), expected)
                    label.setText(text)
                    combo.addItem(text)
                    self.assertEqual(support.shown(label, "text"), expected)
                    self.assertEqual(support.shown(combo, "itemText", combo.count() - 1), expected)

    def test_battle_report_buff_lines_render_whole(self):
        """Round 2 (N02): the battle report's Hangul-free buff lines keep every buff name whole on real widgets."""
        lines = battle_report_buff_lines(self.catalog)
        self.assertLessEqual(set(N02_LINES), set(lines), "fixture: the sources build the review's lines")
        label = QtWidgets.QLabel()
        combo = QtWidgets.QComboBox()
        listed = QtWidgets.QListWidget()
        for line in lines:
            with self.subTest(line=line):
                expected = self.single(line)
                for name in BUFF_NAMES:
                    if name in line:
                        self.assertIn(self.whole(name), expected)
                label.setText(line)
                combo.addItem(line)
                listed.addItem(line)
                cell = inspection_cell(line)
                self.assertEqual(support.shown(label, "text"), expected)
                self.assertEqual(support.shown(combo, "itemText", combo.count() - 1), expected)
                self.assertEqual(support.shown(listed.item(listed.count() - 1), "text"), expected)
                self.assertEqual(support.shown(cell, "text"), expected)
                self.assertEqual(support.shown(cell, "toolTip"), expected)
                self.assertEqual(label.text(), self.projection.project(line))
                self.assertEqual(cell.text(), self.projection.project(line))
        for line in N02_LINES:
            with self.subTest(line=line):
                # The review lines are left to the KO term pass whole, which translates every name it knows.
                self.assertEqual(self.projection.project(line), line)
                self.assertEqual(self.single(line), self.display.tr(line))
                if line == N02_RULE5_LINE:
                    # Round 3 (V3-M02): the registered rule-target name after 'Buff：' shows the catalog's Korean
                    # (the term pass knows 恶魔之血 since the game data's round 3, so rule 5 adds nothing).
                    self.assertEqual(self.single(line), "Buff: " + self.catalog.render(DEMON_RULE))
                    self.assertIsNone(CJK.search(self.single(line)), self.single(line))

    def test_every_upstream_wrapped_family_shows_the_single_chain(self):
        text = "技能 · 暴击率提升"  # ui-text: internal
        expected = self.single(text)
        self.assertIn(self.whole("暴击率提升"), expected)  # ui-text: internal
        shown = {}
        shown["QLabel()"] = support.shown(QtWidgets.QLabel(text), "text")
        button = QtWidgets.QPushButton()
        button.setText(text)
        shown["QPushButton.setText"] = support.shown(button, "text")
        shown["QCheckBox()"] = support.shown(QtWidgets.QCheckBox(text), "text")
        box = QtWidgets.QGroupBox()
        box.setTitle(text)
        shown["QGroupBox.setTitle"] = support.shown(box, "title")
        edit = QtWidgets.QLineEdit()
        edit.setText(text)
        shown["QLineEdit.setText"] = edit.displayText()
        action = QtGui.QAction()
        action.setText(text)
        shown["QAction.setText"] = support.shown(action, "text")
        menu = QtWidgets.QMenu()
        shown["QMenu.addAction"] = support.shown(menu.addAction(text), "text")
        widget = QtWidgets.QWidget()
        widget.setToolTip(text)
        shown["QWidget.setToolTip"] = support.shown(widget, "toolTip")
        widget.setWindowTitle(text)
        shown["QWidget.setWindowTitle"] = widget.windowTitle()
        message = QtWidgets.QMessageBox()
        message.setText(text)
        message.setInformativeText(text)
        shown["QMessageBox.setText"] = message.text()
        shown["QMessageBox.setInformativeText"] = message.informativeText()
        item = QtWidgets.QTableWidgetItem(text)
        shown["QTableWidgetItem()"] = support.shown(item, "text")
        item.setText(text)
        shown["QTableWidgetItem.setText"] = support.shown(item, "text")
        tree = QtWidgets.QTreeWidgetItem([text])
        shown["QTreeWidgetItem([])"] = support.shown(tree, "text", 0)
        tree.setText(0, text)
        shown["QTreeWidgetItem.setText"] = support.shown(tree, "text", 0)
        standard = QtGui.QStandardItem(text)
        shown["QStandardItem()"] = support.shown(standard, "text")
        combo = QtWidgets.QComboBox()
        combo.addItems([text])
        combo.insertItem(0, text)
        combo.addItem("x")
        combo.setItemText(2, text)
        shown["QComboBox.addItems"] = support.shown(combo, "itemText", 1)
        shown["QComboBox.insertItem"] = support.shown(combo, "itemText", 0)
        shown["QComboBox.setItemText"] = support.shown(combo, "itemText", 2)
        tabs = QtWidgets.QTabWidget()
        tabs.addTab(QtWidgets.QWidget(), text)
        tabs.insertTab(0, QtWidgets.QWidget(), QtGui.QIcon(), text)
        shown["QTabWidget.addTab"] = tabs.tabBar().tabText(1)
        shown["QTabWidget.insertTab"] = tabs.tabBar().tabText(0)
        table = QtWidgets.QTableWidget(1, 1)
        table.setHorizontalHeaderLabels([text])
        shown["QTableWidget.setHorizontalHeaderLabels"] = table.model().headerData(0, QtCore.Qt.Orientation.Horizontal)
        for surface, value in shown.items():
            with self.subTest(surface=surface):
                self.assertEqual(value, expected)

    def test_ko_hooks_on_wrapped_attributes_run_no_projection_of_their_own(self):
        text = "技能 · 敌方光抗性提升"  # ui-text: internal
        with ko_projections(self.display) as calls:
            QtWidgets.QLabel().setText(text)
            QtWidgets.QComboBox().addItem(text)
            QtWidgets.QTableWidgetItem(text)
            QtWidgets.QWidget().setToolTip(text)
        self.assertEqual(calls, [])
        # A surface upstream does not wrap gets upstream's projection from the KO hook (once).
        with ko_projections(self.display) as calls:
            widget = QtWidgets.QListWidget()
            widget.addItem(text)
        self.assertEqual(calls, [text])
        self.assertEqual(support.shown(widget.item(0), "text"), self.single(text))

    def test_positions_upstream_does_not_project_get_both_passes(self):
        line = self.base.messages["common.cancel"]
        korean = self.catalog.render("common.cancel")
        self.assertNotEqual(line, korean)
        menu = QtWidgets.QMenu()
        action = menu.addAction(QtGui.QIcon(), line)  # upstream wraps addAction position 0 only
        self.assertEqual(support.shown(action, "text"), korean)
        self.assertEqual(action.text(), line)
        combo = QtWidgets.QComboBox()
        combo.insertItem(0, QtGui.QIcon(), line)  # upstream wraps insertItem(index, text) only
        self.assertEqual(support.shown(combo, "itemText", 0), korean)
        label = QtWidgets.QLabel()
        label.setText(text=line)  # keyword arguments never pass upstream's projection
        self.assertEqual(support.shown(label, "text"), korean)

    def test_upstream_elision_helpers_show_the_name_whole(self):
        from src.ui.common.text_catalog import ElidedTextLabel, TextActionButton, plain_tooltip

        text = "技能 · 敌方魂抗性提升"  # ui-text: internal
        korean = self.whole("敌方魂抗性提升")  # ui-text: internal
        label = ElidedTextLabel(text)
        label.resize(900, 30)
        label.show()
        label._elide()
        self.assertIn(korean, support.shown(label, "text"))
        label.hide()
        button = TextActionButton(text)
        button.resize(900, 30)
        button._refresh()
        self.assertIn(korean, support.shown(button, "text"))
        widget = QtWidgets.QWidget()
        widget.setToolTip(plain_tooltip(text))
        self.assertIn(korean, support.shown(widget, "toolTip"))


class KoOnlySurfaceTest(_Base):
    """_display (surfaces upstream does not wrap) is upstream's projection, then the term pass, for every text.

    Review round 2 (N03) removed the Hangul shortcut that skipped the projection of a text with Hangul and no Chinese
    left after the term pass: it showed a Chinese template line carrying a user's Hangul value through the term pass
    alone (``队伍配装 · 김철수`` as ``팀장비 세팅 · 김철수``, the catalog says ``팀 장비 세팅 · 김철수``)."""

    USER = "김철수"
    # The round-2 review's three templates: team loadout title, growth line, direct-damage score.
    USER_TEMPLATES = ("teams.loadout.title", "teams.target_view.growth", "ui.official_role.refresh.damage_label")

    def _user_line(self):
        """A Chinese catalog line built from a template with a user-typed Korean name, which upstream projects."""
        user = "내 캐릭터"
        for key in sorted(self.base.messages):
            text = self.base.messages[key]
            if self.base.parameters[key] and len(self.base.parameters[key]) == 1 and "\n" not in text:
                (field,) = self.base.parameters[key]
                line = text.replace("{" + field + "}", user)
                if "{" in line or "}" in line:
                    continue
                projected = self.projection.project(line)
                if projected != line and CJK.search(self.display.tr(line)) and not CJK.search(projected):
                    return line, projected
        self.fail("no catalog template projects a line with a Korean user name")

    def _render(self, draw, text):
        image = QtGui.QImage(420, 40, QtGui.QImage.Format.Format_ARGB32)
        image.fill(QtCore.Qt.GlobalColor.white)
        painter = QtGui.QPainter(image)
        try:
            draw(painter, QtCore.QRect(0, 0, 420, 40), int(QtCore.Qt.AlignmentFlag.AlignLeft), text)
        finally:
            painter.end()
        return image

    def test_no_chinese_catalog_text_contains_hangul(self):
        """Rule 4's premise: Hangul in a line means it was projected (or carries a user's value)."""
        hangul = re.compile("[ᄀ-ᇿ㄰-㆏가-힣]")
        self.assertEqual([key for key, text in self.base.messages.items() if hangul.search(text)], [])

    def test_template_line_with_a_hangul_value_on_ko_only_surfaces(self):
        from src.features.inventory.warehouse.display.cards import WarehouseInventoryModel

        draw_text = self.display._original(QtGui.QPainter, "drawText")
        model = WarehouseInventoryModel()
        for key in self.USER_TEMPLATES:
            values = {field: self.USER for field in self.base.parameters[key]}
            line = self.base.messages[key].format(**values)
            expected = self.catalog.render(key, **values)
            with self.subTest(line=line):
                self.assertIsNone(CJK.search(expected), "fixture: the pack translates the whole template")
                self.assertNotEqual(self.display.tr(line), expected, "fixture: the term pass alone differs")
                self.assertEqual(self.display._display(line), expected)
                # Upstream-wrapped setter, for comparison: the same text.
                self.assertEqual(support.shown(QtWidgets.QLabel(line), "text"), expected)
                listed = QtWidgets.QListWidget()
                listed.addItem(line)
                self.assertEqual(support.shown(listed.item(0), "text"), expected)
                self.assertEqual(listed.item(0).text(), line)
                strings = QtCore.QStringListModel([line])
                self.assertEqual(strings.data(strings.index(0, 0)), expected)
                model.set_items([{"title": "Type", "item_name": line, "suit_name": "x"}])
                self.assertEqual(model.data(model.index(0, 0), QtCore.Qt.ItemDataRole.DisplayRole),
                                 f"Type\n{expected}\nx")
                painted = self._render(lambda painter, *args: painter.drawText(*args), line)
                self.assertEqual(painted, self._render(lambda painter, *args: draw_text(painter, *args), expected))

    def test_projected_line_passed_again_stays_whole(self):
        """A line upstream already projected (TextActionButton/_ButtonTextFilter hand it to elidedText) is
        projected again like any text; rule 4 keeps its game name whole."""
        line = self.catalog.render(SKILL_CAPTION, value="敌方光抗性提升")  # ui-text: internal
        with ko_projections(self.display) as calls:
            shown = self.display._display(line)
        self.assertEqual(calls, [line])
        self.assertEqual(shown, self.display.tr(line))
        self.assertEqual(shown, self.single(line))
        self.assertIn(self.whole("敌方光抗性提升"), shown)  # ui-text: internal
        widget = QtWidgets.QListWidget()
        widget.addItem(line)
        self.assertEqual(support.shown(widget.item(0), "text"), shown)
        self.assertEqual(widget.item(0).text(), line)
        metrics = QtGui.QFontMetrics(QtWidgets.QApplication.font())
        self.assertEqual(metrics.elidedText(line, QtCore.Qt.TextElideMode.ElideRight, 100000), line)
        advance = self.display._original(QtGui.QFontMetrics, "horizontalAdvance")
        self.assertEqual(metrics.horizontalAdvance(line), advance(metrics, shown))

    def test_chinese_line_with_user_typed_hangul_still_projects(self):
        line, projected = self._user_line()
        with ko_projections(self.display) as calls:
            shown = self.display._display(line)
        self.assertEqual(calls, [line])
        self.assertEqual(shown, self.display.tr(projected))
        self.assertIsNone(CJK.search(shown), shown)
        # Upstream's own pass (label) projects it the same way: guard rule 4 leaves such lines alone.
        self.assertEqual(support.shown(QtWidgets.QLabel(line), "text"), shown)


class AlreadyProjectedLineTest(_Base):
    """Guard rule 4: upstream's own pass never cuts a Korean line through a game term."""

    def test_directly_rendered_korean_lines_keep_the_name_whole(self):
        rules = self.projection._project_cached._ko_template_rules
        for name in CUT_NAMES:
            line = self.catalog.render(SKILL_CAPTION, value=name)
            with self.subTest(line=line):
                hit = self.projection._project_cached._ko_upstream_template(line)
                self.assertIsNotNone(hit, "fixture: a catalog template matches the Korean line")
                self.assertEqual(rules(line), line)
                self.assertEqual(self.projection.project(line), line)
                label = QtWidgets.QLabel()
                label.setText(line)
                self.assertEqual(support.shown(label, "text"), self.display.tr(line))
                self.assertIn(self.whole(name), support.shown(label, "text"))

    def test_chinese_lines_are_left_to_upstream(self):
        rules = self.projection._project_cached._ko_template_rules
        for name in CUT_NAMES[:3]:
            for prefix in PREFIXES:
                with self.subTest(line=prefix + name):
                    self.assertIsNone(rules(prefix + name))


class ChineseLineCutTest(_Base):
    """Guard rule 4 on lines without Hangul (review round 2, N02): a template that starts with a placeholder never
    takes the end of a game name for its own literal."""

    def setUp(self):
        self.rules = self.projection._project_cached._ko_template_rules
        self.choose = self.projection._project_cached._ko_upstream_template
        self.upstream = self.projection._project_cached.__wrapped__  # upstream's own projection, unguarded

    def test_review_lines_are_left_to_the_term_pass(self):
        """Rules 3 and 4 leave the review's lines whole.  Round 3 (V3-M02): the second one shows the catalog's Korean
        of its rule-target name (the term pass alone, since the game data has 恶魔之血 = 악마의 피, so guard rule 5
        leaves it as received); rule 4 still decides on variables projected without rule 5 (``_ko_project_plain``),
        so '{damage_type}提升' does not get to cut 伤害提升 through a rebuilt 'Buff: 피해'."""
        plain = self.projection._project_cached._ko_project_plain
        for line in N02_LINES:
            with self.subTest(line=line):
                key, match = self.choose(line)
                self.assertEqual(key, RESISTANCE_UP, "fixture: upstream picks '{damage_type}提升'")
                cut = self.catalog.render(key, **{field: plain(text) for field, text in match.groupdict().items()})
                self.assertIn(self.catalog.messages[RESISTANCE_UP].split("}")[-1], cut, "fixture: upstream cuts")
                self.assertEqual(self.rules(line), line)
                shown = support.shown(QtWidgets.QLabel(line), "text")
                self.assertEqual(self.projection.project(line), line)
                self.assertEqual(shown, self.display.tr(line))
                if line == N02_RULE5_LINE:
                    self.assertEqual(shown, "Buff: " + self.catalog.render(DEMON_RULE))
                    self.assertIsNone(CJK.search(shown), shown)
                self.assertNotEqual(shown, self.display.tr(cut))
                self.assertIn(self.whole("伤害提升"), shown)  # ui-text: internal
                self.assertNotIn("伤害", shown)  # ui-text: internal
        self.assertEqual(self.base.messages[TOPPLE_BUFF].format(names="伤害提升"), N02_LINES[0])  # ui-text: internal

    def test_hit_explanation_source_line(self):
        """``hit_explanation`` lists a modifier's buff names joined with ``、`` under the catalog line ``来源：…``
        (Korean ``출처: …`` with the ko-KR pack, Chinese without a catalog).  Round 3 (V3-M02): without a catalog the
        label 来源, a registered line, shows the catalog's 출처 (guard rule 5); the TERMS names stay the term pass's."""
        from src.services.battle_report.buffs import hit_explanation

        sources = "、".join(BUFF_GROUPS[2])  # ui-text: internal
        values = {"label": "Buff", "value": "+10%", "property": "DamageUp", "scope": "self", "confidence": "0.8",
                  "sources": sources}
        fallback = self.base.messages[HIT_SOURCES]
        korean_label = self.catalog.messages[HIT_SOURCES].split("\n")[-1].split("{")[0]  # '  출처: '
        for catalog in (self.catalog, None):
            text = hit_explanation._text(catalog, "projection.line", fallback, **values)
            last = text.split("\n")[-1]
            with self.subTest(line=last):
                label = QtWidgets.QLabel(text)
                shown = support.shown(label, "text").split("\n")[-1]
                self.assertEqual(shown, korean_label + self.display.tr(sources))
                if catalog is None:  # the term pass alone keeps the Chinese label
                    self.assertIn("来源", self.display.tr(last))  # ui-text: internal
                else:
                    self.assertEqual(shown, self.display.tr(last))
                for name in BUFF_GROUPS[2]:
                    self.assertIn(self.whole(name), shown)

    def test_next_template_that_fits_is_used(self):
        """``返回伤害提升``: upstream's first match ``{damage_type}提升`` cuts the name; its next one, ``返回{local_label}``,
        fits, so the line shows the button text with the name whole."""
        for name in BUFF_NAMES:
            line = self.base.messages[BACK].format(local_label=name)
            with self.subTest(line=line):
                self.assertEqual(self.choose(line)[0], RESISTANCE_UP, "fixture: upstream picks '{damage_type}提升'")
                self.assertEqual(self.rules(line), self.catalog.render(BACK, local_label=name))
                shown = support.shown(QtWidgets.QLabel(line), "text")
                self.assertEqual(shown, self.catalog.render(BACK, local_label=self.whole(name)))
                self.assertNotEqual(shown, self.display.tr(self.upstream(line)))

    def test_template_split_is_kept_when_no_name_is_cut(self):
        """A term that only overlaps a literal is the term scanner's guess across a word edge: ``前传说明`` is
        ``{module}说明`` with ``前传`` (a resonance), not ``传说``; upstream's template stays."""
        line = self.base.messages[MODULE_HELP].format(module="前传")  # ui-text: internal
        spans = [line[start:end] for start, end in self.display._term_spans(line)]
        self.assertEqual(spans, ["传说"], "fixture: the scanner reads 传说 across the word edge")  # ui-text: internal
        self.assertEqual(self.choose(line)[0], MODULE_HELP)
        self.assertIsNone(self.rules(line))
        shown = support.shown(QtWidgets.QLabel(line), "text")
        self.assertEqual(shown, self.catalog.render(MODULE_HELP, module=self.whole("前传")))  # ui-text: internal

    def test_template_that_keeps_the_name_is_used(self):
        """A literal inside a game name is no break when the rendering still shows the name's Korean:
        ``{value}属性伤害`` takes ``属性伤害`` out of ``相属性伤害`` and renders ``…상속성 피해``, the name whole."""
        name = "相属性伤害"  # ui-text: internal
        self.assertEqual(self.base.messages[STAT_DAMAGE][0], "{", "fixture: the template starts with a placeholder")
        for key in (MISSING_ITEMS, REPLACEABLE):
            line = self.base.messages[key].format(**{field: name for field in self.base.parameters[key]})
            with self.subTest(line=line):
                hit = self.choose(line)
                self.assertEqual(hit[0], STAT_DAMAGE, "fixture: upstream picks '{value}属性伤害'")
                parts = tuple(Formatter().parse(self.base.messages[STAT_DAMAGE]))
                stolen = self.display._stolen_terms(line, self.display._term_spans(line), parts, hit[1])
                self.assertEqual(stolen, {name}, "fixture: the template's literal lies inside the name")
                self.assertIsNone(self.rules(line))
                shown = support.shown(QtWidgets.QLabel(line), "text")
                self.assertEqual(shown, self.display.tr(self.upstream(line)))
                self.assertIn(self.whole(name), shown)
                self.assertIsNone(CJK.search(shown), shown)

    def test_upstream_choice_is_rendered_once(self):
        """A line the guard looks at and leaves to upstream's template is rendered by the guard as upstream would,
        so upstream does not match it a second time."""
        lines = [prefix + name for name in CUT_NAMES[:4] for prefix in PREFIXES]
        lines.append(self.base.messages[MISSING_ITEMS].format(issues="相属性伤害"))  # ui-text: internal
        for line in lines:
            with self.subTest(line=line):
                self.assertIsNone(self.rules(line))
                self.assertEqual(self.rules(line, True), self.upstream(line))


class KeptChineseTest(_Base):
    """D-src/D-desc: a kept-Chinese name (identity TERMS key) is never half-translated by a catalog template."""

    def test_identity_terms_are_not_projected(self):
        identity = sorted(k for k, v in self.display._tables.terms.items() if k == v and CJK.search(k))
        self.assertTrue(identity, "fixture: the data module keeps some names Chinese")
        projected = [key for key in identity if self.projection.project(key) != key]
        self.assertEqual(projected, [])
        label = QtWidgets.QLabel()
        for key in identity[:40]:
            label.setText(key)
            self.assertEqual(support.shown(label, "text"), self.display.tr(key))

    def test_kept_text_in_a_buff_line_stays_whole(self):
        """Round 2 (N02/N06): a kept-Chinese text joined into a battle-report buff line is shown as stored.  Since the
        game data's round 3 (D-src amended: level-hint labels take the Global 2.3.7 wording) no kept text ends in
        提升, so the first one holding 提升 is used when none does."""
        terms = self.display._tables.terms
        kept_texts = [key for key in sorted(terms) if terms[key] == key and "提升" in key  # ui-text: internal
                      and "\n" not in key and not key.startswith("<")]
        self.assertTrue(kept_texts, "fixture: a kept-Chinese text holding 提升")
        kept = next((key for key in kept_texts if key.endswith("提升")), kept_texts[0])  # ui-text: internal
        for line in (f"Buff：{kept}", f"{kept}、伤害提升", f"Buff：伤害提升、{kept}"):  # ui-text: internal
            with self.subTest(line=line):
                shown = support.shown(QtWidgets.QLabel(line), "text")
                self.assertEqual(shown, self.display.tr(line))
                self.assertIn(kept, shown)


class AdjacentPlaceholderTest(_Base):
    """Guard rule 3 (integration TODO 'A通'): adjacent placeholders never split a Chinese word."""

    def _feast(self, stage, member, health=None):
        suffix = "" if health is None else self.base.messages[FEAST_HEALTH].format(value=health)
        return self.base.messages[FEAST].format(value=stage, value_2=member, option_suffix=suffix)

    def test_upstream_lazy_match_splits_the_difficulty(self):
        line = self._feast("你的名字是？", "普通 积分倍率x2")  # ui-text: internal
        key, match = self.projection._project_cached._ko_upstream_template(line)
        self.assertEqual(key, FEAST)
        self.assertEqual(match.group("value_2"), "普")  # ui-text: internal
        self.assertNotEqual(self.projection.project("普"), "普", "fixture: the column head 普 projects")  # ui-text: internal

    def test_feast_candidate_line_renders_sensibly(self):
        """Fix round 6 (K02): with the health suffix (' · 生命 +50%', a value holding ' · ') the template's
        '{value_2}{option_suffix}' swallows a separator, so the line is shown part by part (here every part as
        received: the term pass shows each one as the projection would) and projects to itself again."""
        prefix = self.catalog.messages[FEAST].split("{")[0]
        cut = self.projection.project("普") + "通"  # ui-text: internal
        for member in ("普通 积分倍率x2", "无首铁驭"):  # ui-text: internal
            for health in (None, "50"):
                line = self._feast("你的名字是？", member, health)  # ui-text: internal
                with self.subTest(line=line):
                    projected = self.projection.project(line)
                    self.assertTrue(projected.startswith(prefix) if health is None else projected == line, projected)
                    self.assertEqual(self.projection.project(projected), projected, "no second projection")
                    self.assertIn(member, projected, "the adjacent placeholders keep the Chinese word whole")
                    label = QtWidgets.QLabel(line)
                    shown = support.shown(label, "text")
                    self.assertTrue(shown.startswith(prefix), shown)
                    self.assertEqual(shown, self.display.tr(projected))
                    self.assertNotIn(cut, shown)
                    self.assertNotIn(self.projection.project("无") + "首", shown)  # ui-text: internal
                    self.assertIn(self.display.tr(member), shown)
                    self.assertEqual(label.text(), projected)
        shown = support.shown(QtWidgets.QLabel(self._feast("你的名字是？", "普通 积分倍率x2")), "text")  # ui-text: internal
        self.assertIsNone(CJK.search(shown), shown)

    def test_error_detail_keeps_its_first_character(self):
        template = self.base.messages[IMPORT_FAILED]
        self.assertIn("}{", template, "fixture: two adjacent placeholders")
        detail = "无法读取账号文件（权限不足）"  # ui-text: internal
        line = template.replace("{exc}", "").replace("{detail}", detail)
        projected = self.projection.project(line)
        self.assertTrue(projected.startswith(self.catalog.messages[IMPORT_FAILED].split("{")[0]), projected)
        self.assertIn(detail, projected)
        self.assertNotIn(self.projection.project("无") + "法", projected)  # ui-text: internal

    def test_single_character_value_before_a_literal_still_projects(self):
        rules = self.projection._project_cached._ko_template_rules
        light = "光"  # ui-text: internal
        badge = self.base.messages[ELEMENT_BADGE].format(element_label=light)
        self.assertIsNone(rules(badge))
        shown = support.shown(QtWidgets.QLabel(badge), "text")
        self.assertEqual(shown, self.catalog.render(ELEMENT_BADGE, element_label=self.display.tr(light)))
        # A '{x}<literal>' line that is neither a game name nor a catalog line goes through upstream's template.
        checked = 0
        for key in sorted(self.base.messages):
            text = self.base.messages[key]
            if not text.startswith("{") or len(self.base.parameters[key]) != 1 or "\n" in text:
                continue
            (field,) = self.base.parameters[key]
            line = text.replace("{" + field + "}", light)
            if (not CJK.match(line, 1) or "{" in line or line in self.display._tables.terms
                    or line in self.projection._keys):
                continue
            projected = self.projection.project(line)
            if projected == line:
                continue
            with self.subTest(line=line):
                self.assertIsNone(rules(line))
                self.assertEqual(projected, self.projection._project_cached.__wrapped__(line))
            checked += 1
        self.assertGreater(checked, 5)

    def test_template_choice_is_upstreams(self):
        """The guard's indexed lookup picks the template upstream's _match_template picks."""
        import json

        choose = self.projection._project_cached._ko_upstream_template
        sweep = json.loads((support.OVERLAY / "data" / "game_ko" / "sweep_240.json").read_text(encoding="utf-8"))
        lines = [row["text"].strip() for row in sweep["strings"]]
        for key in sorted(self.base.messages)[::7]:
            text = self.base.messages[key]
            if self.base.parameters[key] and "\n" not in text:
                values = {field: "早雾" for field in self.base.parameters[key]}  # ui-text: internal
                lines.append(text.format(**values))
                lines.append(self.catalog.render(key, **values))
        compared = 0
        for line in lines:
            if "\n" in line or not CJK.search(line):
                continue
            expected = None
            for key, regex, chunk, _length in self.projection._templates:
                if chunk and chunk not in line:
                    continue
                if regex.match(line) is not None:
                    expected = key
                    break
            hit = choose(line)
            self.assertEqual(hit[0] if hit else None, expected, line)
            compared += 1
        self.assertGreater(compared, 3000)


if __name__ == "__main__":
    unittest.main()
