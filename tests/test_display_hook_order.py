# KO overlay: hook order of the KO display layer against upstream's display projection (2.4.0).
from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_display_support as support  # noqa: E402

from PySide6 import QtGui, QtWidgets  # noqa: E402

# upstream's display projection: the overlay's frozen copy (= upstream 5a9e554) and, when present, the upstream clone.
PROJECTION_SOURCES = [support.OVERLAY / "src" / "ui" / "common" / "display_projection.py",
                      support.WORK / "upstream" / "src" / "ui" / "common" / "display_projection.py"]
# The one attribute upstream wraps that KO does not hook: QToolButton(parent) takes no text.
NOT_HOOKED_BY_KO = {("QToolButton", "__init__")}


def setUpModule():
    support.activate()


def tearDownModule():
    support.deactivate()


def upstream_projected(path: Path) -> dict[tuple[str, str], tuple]:
    """What display_projection._install_once wraps, read from its source: {(class, attribute): spec}.

    spec as in src.i18n_display._UPSTREAM_PROJECTED: ("args", positions) for _wrap_args, ("all",) for _wrap_all_str,
    ("list", position) for _wrap_list, ("static", positions) for _wrap_static_box (positions read from its body).
    Any statement shape this reader does not know fails, so an upstream change cannot slip through unnoticed.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    static = [ast.literal_eval(node.comparators[0]) for node in ast.walk(functions["_wrap_static_box"])
              if isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.In)
              and isinstance(node.comparators[0], ast.Tuple)]
    if len(static) != 1:
        raise AssertionError(f"_wrap_static_box positions not found: {static}")
    static_positions = tuple(sorted(static[0]))

    def spec(call: ast.AST) -> tuple:
        if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
            raise AssertionError(f"unknown wrapper expression: {ast.unparse(call)}")
        name = call.func.id
        if name == "_wrap_args":
            return ("args", tuple(sorted(ast.literal_eval(call.args[1]))))
        if name == "_wrap_all_str" and len(call.args) == 1:
            return ("all",)
        if name == "_wrap_list":
            return ("list", ast.literal_eval(call.args[1]))
        if name == "_wrap_static_box" and len(call.args) == 1:
            return ("static", static_positions)
        raise AssertionError(f"unknown wrapper: {ast.unparse(call)}")

    table: dict[tuple[str, str], tuple] = {}

    def run(statements, env):
        for statement in statements:
            if isinstance(statement, ast.For):
                if not isinstance(statement.target, ast.Name) or not isinstance(statement.iter, ast.Tuple):
                    raise AssertionError(f"unknown loop: {ast.unparse(statement)}")
                for element in statement.iter.elts:
                    value = element.id if isinstance(element, ast.Name) else ast.literal_eval(element)
                    run(statement.body, {**env, statement.target.id: value})
            elif isinstance(statement, ast.Assign) and isinstance(statement.targets[0], ast.Attribute):
                target = statement.targets[0]
                owner = env.get(target.value.id, target.value.id)
                table[(owner, target.attr)] = spec(statement.value)
            elif (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call)
                  and getattr(statement.value.func, "id", "") == "setattr"):
                owner, attribute, call = statement.value.args
                name = env[attribute.id] if isinstance(attribute, ast.Name) else ast.literal_eval(attribute)
                table[(env.get(owner.id, owner.id), name)] = spec(call)
            elif isinstance(statement, (ast.Global, ast.If)) or (
                    isinstance(statement, ast.Assign) and isinstance(statement.targets[0], ast.Name)):
                continue  # `global _installed`, `if _installed: return`, `_installed = True`
            else:
                raise AssertionError(f"statement this reader does not know: {ast.unparse(statement)}")

    run(functions["_install_once"].body, {})
    return table


def _qt_class(name: str) -> type:
    return getattr(QtWidgets, name, None) or getattr(QtGui, name)


UPSTREAM_WRAPPED = [(_qt_class(owner), name) for owner, name in sorted(upstream_projected(PROJECTION_SOURCES[0]))
                    if (owner, name) not in NOT_HOOKED_BY_KO]


class UpstreamTableTest(unittest.TestCase):
    """KO's record of what upstream projects (src.i18n_display._UPSTREAM_PROJECTED) is upstream's _install_once."""

    def test_ko_table_is_exactly_what_upstream_install_once_wraps(self):
        from src import i18n_display

        for path in PROJECTION_SOURCES:
            if not path.is_file():
                continue
            with self.subTest(source=str(path.relative_to(support.WORK))):
                parsed = upstream_projected(path)
                self.assertEqual(len(parsed), 50)
                self.assertEqual(parsed, i18n_display._UPSTREAM_PROJECTED)

    def test_every_upstream_wrapped_attribute_except_qtoolbutton_has_a_ko_hook(self):
        from src import i18n_display

        hooked = {(owner.__name__, name) for owner, name in i18n_display._wrappers}
        missing = set(i18n_display._UPSTREAM_PROJECTED) - hooked - NOT_HOOKED_BY_KO
        self.assertEqual(missing, set())
        self.assertEqual(len(UPSTREAM_WRAPPED), 49)

    def test_arguments_upstream_projects_get_the_term_pass_only(self):
        from src import i18n_display

        show = i18n_display._ArgDisplay(QtWidgets.QMenu, "addAction")
        self.assertTrue(show.projected(0))
        self.assertFalse(show.projected(1), "addAction(icon, text): upstream projects position 0 only")
        show = i18n_display._ArgDisplay(QtWidgets.QComboBox, "insertItem")
        self.assertTrue(show.projected(1))
        self.assertFalse(show.projected(2))
        self.assertFalse(i18n_display._ArgDisplay(QtWidgets.QPlainTextEdit, "setPlainText").projected(0))
        self.assertTrue(i18n_display._ArgDisplay(QtWidgets.QLabel, "__init__").projected(3))


def _catalog_line_with_game_term(state):
    """A registered Chinese UI line that also contains a translatable game term, and its ko-KR catalog text."""
    from src.integrations.preferences.locale_files import literal_keys

    display, projection, catalog = state["display"], state["projection"], state["catalog"]
    for text, key in sorted(literal_keys().items(), key=lambda row: row[1]):
        if "\n" in text or text.strip() != text or text in state["excluded"]:
            continue
        translated = catalog.render(key)
        if translated == text or display._CJK.search(translated):
            continue
        if display.tr(text) != text and projection.project(text) == translated:
            return text, translated
    raise AssertionError("no catalog line containing a game term")


class HookOrderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = support.ko_display()
        cls.display = cls.state["display"]

    def test_install_activates_and_every_step_succeeds(self):
        self.assertTrue(self.state["active"])
        self.assertTrue(self.display.is_active())
        report = self.display.install_report()
        failed = {name: outcome for name, outcome in report.items() if outcome.startswith("failed")}
        self.assertEqual(failed, {}, report)
        self.assertEqual(report.get("tables"), "ok")
        self.assertEqual(report.get("projection"), "ok")
        # Installing again (any locale) changes nothing and keeps reporting the active state.
        self.assertTrue(self.display.install("ko-KR"))
        self.assertTrue(self.display.install("zh-CN"))

    def test_upstream_wrapper_is_outer_and_ko_wrapper_inner(self):
        for owner, name in UPSTREAM_WRAPPED:
            with self.subTest(f"{owner.__name__}.{name}"):
                ko = self.display._wrappers.get((owner, name))
                self.assertIsNotNone(ko, "KO hook missing")
                current = getattr(owner, name)
                self.assertIsNot(current, ko, "upstream projection did not wrap the KO hook")
                self.assertIs(getattr(current, "__wrapped__", None), ko, "upstream must wrap exactly the KO hook")

    def test_catalog_line_is_projected_before_the_ko_term_pass(self):
        text, translated = _catalog_line_with_game_term(self.state)
        # KO first would have broken upstream's whole-line match: the term pass alone gives another text.
        self.assertNotEqual(self.display.tr(text), translated)
        label = QtWidgets.QLabel(text)
        self.assertEqual(support.shown(label, "text"), translated)
        # The KO wrapper received upstream's projected line, and that is what the getter returns.
        self.assertEqual(label.text(), translated)
        button = QtWidgets.QPushButton()
        button.setText(text)
        self.assertEqual(support.shown(button, "text"), translated)
        self.assertEqual(button.text(), translated)

    def test_official_game_name_is_translated_and_read_back_in_chinese(self):
        name = support.official_name("character")
        expected = self.display.tr(name)
        self.assertNotEqual(expected, name)
        label = QtWidgets.QLabel()
        label.setText(name)
        self.assertEqual(support.shown(label, "text"), expected)
        self.assertEqual(label.text(), name)
        # Upstream never projects an official game name: its own pass leaves it untouched.
        self.assertEqual(self.state["projection"].project(name), name)

    def test_mixed_line_keeps_upstream_text_and_chinese_name_on_read_back(self):
        name = support.official_name("character")
        line = f"{name} · Lv.90"
        label = QtWidgets.QLabel(line)
        self.assertEqual(support.shown(label, "text"), f"{self.display.tr(name)} · Lv.90")
        self.assertEqual(label.text(), line)


class AppHookCallTest(unittest.TestCase):
    """The single edit in src/ui/app.py: install() right before upstream's set_display_catalog import."""

    @classmethod
    def setUpClass(cls):
        cls.source = (support.OVERLAY / "src" / "ui" / "app.py").read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)
        init = next(node for node in ast.walk(cls.tree)
                    if isinstance(node, ast.FunctionDef) and node.name == "__init__"
                    and any(isinstance(n, ast.ImportFrom) and n.module == "src.ui.common.display_projection"
                            for n in ast.walk(node)))
        cls.body = init.body

    def _index(self, predicate):
        return next(i for i, stmt in enumerate(self.body) if predicate(stmt))

    def test_install_call_precedes_set_display_catalog(self):
        try_index = self._index(lambda s: isinstance(s, ast.Try) and any(
            isinstance(n, ast.ImportFrom) and n.module == "src.i18n_display" for n in ast.walk(s)))
        import_index = self._index(lambda s: isinstance(s, ast.ImportFrom)
                                   and s.module == "src.ui.common.display_projection")
        dialog_index = self._index(lambda s: isinstance(s, ast.Expr) and isinstance(s.value, ast.Call)
                                   and getattr(s.value.func, "id", "") == "install_dialog_defaults")
        self.assertEqual(try_index, import_index - 1)
        self.assertLess(dialog_index, try_index)
        block = self.body[try_index]
        call = next(n for n in ast.walk(block) if isinstance(n, ast.Call)
                    and getattr(n.func, "id", "") == "_ko_install_display")
        self.assertEqual(ast.unparse(call.args[0]), "self.text_catalog.locale")
        (handler,) = block.handlers
        self.assertEqual(ast.unparse(handler.type), "Exception")
        logged = [n for n in ast.walk(handler) if isinstance(n, ast.Call)
                  and ast.unparse(n.func) == "logger.exception"]
        self.assertEqual(len(logged), 1, "a failed install must be logged with logger.exception")
        self.assertFalse(any(isinstance(n, ast.Raise) for n in ast.walk(handler)), "the app must keep starting")

    def test_failed_install_is_logged_and_the_app_continues(self):
        try_index = self._index(lambda s: isinstance(s, ast.Try) and any(
            isinstance(n, ast.ImportFrom) and n.module == "src.i18n_display" for n in ast.walk(s)))
        block = ast.Module(body=[self.body[try_index]], type_ignores=[])
        code = compile(ast.fix_missing_locations(block), "app_hook", "exec")

        class Logger:
            def __init__(self):
                self.calls = []

            def exception(self, message, *args, **kwargs):
                self.calls.append((message, sys.exc_info()[0]))

        class Catalog:
            locale = "ko-KR"

        class Window:
            text_catalog = Catalog()

        from src import i18n_display

        logger = Logger()
        original = i18n_display.install

        def broken(locale):
            raise RuntimeError("synthetic install failure")

        i18n_display.install = broken
        try:
            exec(code, {"logger": logger, "self": Window()})
        finally:
            i18n_display.install = original
        self.assertEqual(len(logger.calls), 1)
        self.assertIs(logger.calls[0][1], RuntimeError)
        self.assertTrue(any("一" <= ch <= "鿿" for ch in logger.calls[0][0]), "log messages stay Chinese")

    def test_failed_install_step_is_logged_and_reported(self):
        from src import i18n_display

        messages = []

        class Logger:
            def exception(self, message, *args, **kwargs):
                messages.append(message)

        original = i18n_display._logger
        i18n_display._logger = lambda: Logger()
        try:
            i18n_display._run_step("test.synthetic", lambda: 1 / 0)
        finally:
            i18n_display._logger = original
            outcome = i18n_display._steps.pop("test.synthetic", "")
        self.assertTrue(outcome.startswith("failed: ZeroDivisionError"), outcome)
        self.assertEqual(len(messages), 1)


if __name__ == "__main__":
    unittest.main()
