# KO overlay: Korean display layer for the Chinese game data of NTE Drive Calc (upstream 2.4.0).
"""Show Chinese game terms in Korean at the Qt display boundary; logic keeps the Chinese originals.

Contract (KO overlay phase D, review round 1):

* ``tr(text)``: pure function (no Qt).  Korean display form of the Chinese game terms in ``text``; the input is
  returned unchanged while the overlay is inactive or when nothing matches.
* ``desc(text)``: exact-match Korean text of a static-DB description/title (``src.i18n_desc.DESC``).
* ``is_active()``: True after ``install("ko-KR")`` activated the overlay.
* ``install(locale)``: installs the Qt hooks once when ``locale == "ko-KR"``; any other locale installs nothing
  and returns False.  With the UI catalog frozen as zh-CN this display layer is a strict no-op: no Qt hook, no
  projection guard, no data module loaded, identical output (coordinator decision D-zh, asserted by
  tests/test_display_zh_noop.py).  The exe-level KO behaviour that stays on in every UI language (game-folder
  protection, no update prompt, the KO confirmation, disabled reminder options, glyph fallback) lives elsewhere.

Hook order: ``src/ui/app.py`` calls ``install()`` right before upstream's ``set_display_catalog()``.  Upstream's
display projection therefore wraps the KO setters (upstream outer, KO inner).  On the attributes and argument
positions upstream's ``display_projection._install_once`` projects (``_UPSTREAM_PROJECTED``; tests parse upstream's
source and require an exact match) the KO wrapper receives text upstream already projected and applies the KO term
pass only: projecting a second time is not idempotent on mixed Korean/Chinese lines (review R01).  Every other
argument and surface (keyword arguments, ``QPainter.drawText``, ``QPlainTextEdit``, ``QFormLayout.addRow(str, ...)``,
models ...) gets upstream's projection and the KO term pass together (``_display``).  Getters (``text()``,
``currentText()``, ``itemText()``, ``tabText()``, ``toPlainText()`` ...) return the received text, so business code
keeps comparing Chinese game names; an editable field the user changed gives back the Chinese of every name KO
substituted there that is still shown unchanged (review R03, ``_map_back``).

Projection guard (ko-KR only, ``_install_projection_guard``): rules on upstream's ``_project_cached`` that keep whole
game texts whole, show KO's own service-layer lines in Korean, show a list of names joined with ``、`` (optionally
after a known short prefix such as the battle report's ``Buff：``) name by name, show a line of parts joined with
`` · `` that nothing matches whole, or whose only whole-line template swallows a separator, part by part (fix round 5,
CS; fix round 6, K01/K02/K04: every such line projects to itself again), keep two adjacent placeholders from splitting
a Chinese word, and keep a template from cutting a game term out of a line it does not fit (already projected Hangul
lines, and Chinese lines matched by a template that starts with a placeholder).

Punctuation: the Chinese marks ``；。，、：`` and (fix round 5, J04) the full-width parentheses ``（）`` are shown in
Korean/ASCII form (``_punct_marks``) on every shown line the term pass translated, and (fix round 6, K03) on every
other shown line that holds Hangul or no CJK ideograph, except inside an editable field (``_tr_field``: the user may
have typed it); never on a fully Chinese line, inside a kept-Chinese text, or from a path or URL to the end of its
line.  Getters and edited fields give the received marks back.

Data: ``src.i18n_data_ko`` (TERMS, CATEGORIES, EXACT_ONLY, STRICT_KEYS) and ``src.i18n_desc`` (DESC), loaded when
the overlay is activated.  Import cost is stdlib + PySide6 only; ``src`` modules are imported inside functions.
Log messages stay Chinese; loguru itself is never hooked.
"""

from __future__ import annotations

import re
import threading
from contextlib import contextmanager
from difflib import SequenceMatcher
from functools import lru_cache, wraps
from string import Formatter
from typing import Any, Callable, Iterator

from PySide6 import QtCore, QtGui, QtWidgets

__all__ = [
    "KO_LOCALE",
    "data_versions",
    "desc",
    "install",
    "install_report",
    "is_active",
    "tr",
]

KO_LOCALE = "ko-KR"

_CJK = re.compile("[一-鿿]")
_HANGUL = re.compile("[ᄀ-ᇿ㄰-㆏가-힣]")
# Item / combo data role holding [received text, shown text]; widgets keep the same pair in a dynamic property.
_ROLE = int(QtCore.Qt.ItemDataRole.UserRole) + 4242
_PROP = "_i18n_orig"
_TAB_PROP = "_i18n_tab"
_TIP_PROP = "_i18n_tip"
_DISPLAY_ROLES = (int(QtCore.Qt.ItemDataRole.DisplayRole), int(QtCore.Qt.ItemDataRole.EditRole))
_TOOLTIP_ROLE = int(QtCore.Qt.ItemDataRole.ToolTipRole)
_TR_CACHE_MAX_LENGTH = 4096

_KOREAN_FONT = "Malgun Gothic"
_UI_FONT = "Microsoft YaHei UI"
_STYLE_FONT = re.compile(r'font-family:\s*"Microsoft YaHei UI"')

_active = False
_installed = False
_install_lock = threading.Lock()
_steps: dict[str, str] = {}
_originals: dict[tuple[type, str], Any] = {}
_wrappers: dict[tuple[type, str], Any] = {}
_pending: list[tuple[object, int, list]] = []


def _identity(value: Any) -> Any:
    return value


# Upstream's display projection (src.ui.common.display_projection.project); bound in install().
_project: Callable[[Any], Any] = _identity


def _logger():
    try:
        from src.utils.logger import logger
    except Exception:  # pragma: no cover - only outside the application
        import logging

        return logging.getLogger("src.i18n_display")
    return logger


# ── what upstream's own projection wrapper already projects (review R01) ──────────────────────────────────

# Every attribute src/ui/common/display_projection.py::_install_once (upstream 2.4.0, 5a9e554) wraps, by class name,
# with the arguments its wrapper projects before calling the attribute it wrapped (the KO hook, KO inner):
#   ("args", positions)   _wrap_args: positional arguments at these indexes (counted after ``self``)
#   ("all",)              _wrap_all_str: every str positional argument and the str items of list arguments
#   ("list", position)    _wrap_list: the items of the list/tuple argument at that index
#   ("static", positions) _wrap_static_box: positional arguments of the static call at these indexes
# Keyword arguments are never projected by upstream.  tests/test_display_hook_order.py parses _install_once and
# requires this table to match it exactly, so an upstream change fails loudly instead of projecting twice or never.
_UPSTREAM_PROJECTED: dict[tuple[str, str], tuple] = {
    **{(cls, "setText"): ("args", (0,)) for cls in ("QLabel", "QAbstractButton", "QAction", "QLineEdit",
                                                    "QMessageBox")},
    **{(cls, "__init__"): ("all",) for cls in ("QLabel", "QPushButton", "QCheckBox", "QRadioButton", "QToolButton",
                                               "QGroupBox", "QAction", "QMenu", "QTableWidgetItem",
                                               "QListWidgetItem", "QTreeWidgetItem", "QStandardItem",
                                               "QProgressDialog", "QMessageBox")},
    ("QWidget", "setToolTip"): ("args", (0,)),
    ("QWidget", "setWindowTitle"): ("args", (0,)),
    ("QLineEdit", "setPlaceholderText"): ("args", (0,)),
    ("QGroupBox", "setTitle"): ("args", (0,)),
    ("QMenu", "setTitle"): ("args", (0,)),
    ("QMenu", "addAction"): ("args", (0,)),
    ("QMenu", "addMenu"): ("args", (0,)),
    ("QMessageBox", "setInformativeText"): ("args", (0,)),
    ("QMessageBox", "setDetailedText"): ("args", (0,)),
    **{("QMessageBox", name): ("static", (1, 2)) for name in ("warning", "information", "critical", "question")},
    ("QProgressDialog", "setLabelText"): ("args", (0,)),
    **{(cls, name): ("args", (0,)) for cls in ("QTableWidgetItem", "QListWidgetItem", "QStandardItem")
       for name in ("setText", "setToolTip")},
    ("QTreeWidgetItem", "setText"): ("args", (1,)),
    ("QTreeWidgetItem", "setToolTip"): ("args", (1,)),
    ("QComboBox", "addItem"): ("all",),
    ("QComboBox", "insertItem"): ("args", (1,)),
    ("QComboBox", "setItemText"): ("args", (1,)),
    ("QComboBox", "addItems"): ("list", 0),
    ("QTabWidget", "addTab"): ("args", (1, 2)),
    ("QTabWidget", "insertTab"): ("args", (2, 3)),
    ("QTabWidget", "setTabText"): ("args", (1,)),
    ("QTableWidget", "setHorizontalHeaderLabels"): ("list", 0),
    ("QTableWidget", "setVerticalHeaderLabels"): ("list", 0),
}


class _ArgDisplay:
    """Display forms of the string arguments of one hooked attribute ``owner.name``.

    Arguments upstream's wrapper already projected (``_UPSTREAM_PROJECTED``) get the KO term pass only; every other
    argument (other positions, keyword arguments, attributes upstream does not wrap) gets upstream's projection and
    the KO term pass (``_display``).
    """

    __slots__ = ("_all", "_positions", "_lists")

    def __init__(self, owner: type, name: str) -> None:
        spec = _UPSTREAM_PROJECTED.get((getattr(owner, "__name__", ""), name), ())
        kind = spec[0] if spec else None
        self._all = kind == "all"
        self._positions = frozenset(spec[1]) if kind in ("args", "static") else frozenset()
        self._lists = frozenset((spec[1],)) if kind == "list" else frozenset()

    def projected(self, index: int) -> bool:
        """True when upstream's wrapper projected the str positional argument ``index`` before the KO hook."""
        return self._all or index in self._positions

    def text(self, index: int, value: Any, field: bool = False) -> Any:
        """``field``: the text goes inside an editable field (fix round 6, K03: ``_tr_field``)."""
        return _display_projected(value, field) if self.projected(index) else _display(value, field)

    def texts(self, index: int, values: Any) -> list:
        projected = index in self._lists or (self._all and isinstance(values, list))
        show = _display_projected if projected else _display
        return [show(v) if isinstance(v, str) else v for v in values]


# ── tables ─────────────────────────────────────────────────────────────────────────────────────────────


class _Tables:
    """Read-only view of the generated data modules, prepared for the longest-first term scan."""

    __slots__ = ("terms", "scan", "first", "loose", "strict", "desc", "version", "desc_version", "categories")

    def __init__(self, data: Any, desc_module: Any) -> None:
        terms = {k: v for k, v in dict(getattr(data, "TERMS", {}) or {}).items()
                 if isinstance(k, str) and k and isinstance(v, str)}
        # Every single-character key is standalone-only, whatever the data module says (contract: EXACT_ONLY).
        exact_only = (frozenset(getattr(data, "EXACT_ONLY", ()) or ()) | {k for k in terms if len(k) == 1}) & terms.keys()
        strict = frozenset(getattr(data, "STRICT_KEYS", ()) or ()) & exact_only
        self.terms = terms
        self.categories = dict(getattr(data, "CATEGORIES", {}) or {})
        self.scan = {k: v for k, v in terms.items() if k not in exact_only}
        first: dict[str, set[int]] = {}
        for key in self.scan:
            first.setdefault(key[0], set()).add(len(key))
        self.first = {char: tuple(sorted(sizes, reverse=True)) for char, sizes in first.items()}
        loose = sorted(exact_only - strict, key=lambda k: (-len(k), k))
        strict_keys = sorted(strict, key=lambda k: (-len(k), k))
        # "Loose" standalone keys may touch Korean/Latin neighbours, "strict" ones (中/级/quality colours ...) also
        # need a non-word boundary so "전투中" is left alone (same rules as KO 2.3.1).
        self.loose = (re.compile("(?<![一-鿿])(?:" + "|".join(map(re.escape, loose)) + ")(?![一-鿿])")
                      if loose else None)
        self.strict = (re.compile(r"(?<![\w一-鿿가-힣])(?:" + "|".join(map(re.escape, strict_keys))
                                  + r")(?![\w一-鿿가-힣])") if strict_keys else None)
        self.desc = {k: v for k, v in dict(getattr(desc_module, "DESC", {}) or {}).items()
                     if isinstance(k, str) and k and isinstance(v, str)}
        self.version = str(getattr(data, "VERSION", "") or "")
        self.desc_version = str(getattr(desc_module, "VERSION", "") or "")


_tables: _Tables | None = None


def _load_tables() -> _Tables:
    global _tables
    if _tables is None:
        from src import i18n_data_ko as data

        try:
            from src import i18n_desc as desc_module
        except ImportError:
            desc_module = None
            _logger().warning("韩语显示层：缺少说明文本表 src.i18n_desc，静态库说明保持中文")
        _tables = _Tables(data, desc_module)
    return _tables


# ── pure translation ───────────────────────────────────────────────────────────────────────────────────

_PUNCT = {"；": "; ", "。": ". ", "，": ", ", "、": ", ", "：": ": "}
_PUNCT_RE = re.compile("[；。，、：]")
_NO_SPACE_AFTER = " \t\r\n)]}）」』"
# Fix round 5 (J04): the full-width parentheses too (l10n-240 data/style_ko.txt section 3: '（）' -> '()').  Spacing as
# the ko-KR pack writes the 349 （…） groups of its zh-CN base messages, all half-width: one space before '(' after a
# word or a number (an explanation: '카덴차 악장 (Lv.5 각성)', '{delta} ({gain})', '{value} (추정, {confidence})'), none
# at the start of a text (30 of its 31 suffix lines, which code appends to a value: '(돌파 전)'), and, as the style guide
# says, none for a unit ('E 쿨타임(초)') or, after a number, a short qualifier the pack attaches there ('Lv.80(돌파 전)',
# as its '아크 Lv.{level}{suffix}' renders its suffix line '(돌파 미상)').  Fix round 6 (K03b): after a digit only a unit
# or such a qualifier is attached (round 5 attached every group after a digit: '12,345(12.34%)'; the pack's two groups
# after a number are explanations with the space: '350 (이번 미리보기)', '= 10 (창조의 꽃이 …)').  Agreement with the 349
# groups (the pack's own words, the space before '(' removed; a placeholder counts as a word): 292 (83.7%), 97 of the
# 102 newly translated and 195 of the 247 filled from the KO 2.3.1 / Global 2.3.7 translation memory; of the other 57,
# 52 write an explanation without the space (47 from the memory), 4 a unit with one ('길이 (초)') and 1 starts with a
# space.  Round 5: 290 (83.1%), the difference being the two groups after a number.
_MARK_RE = re.compile("[；。，、：（）]")
_PAREN_OPEN, _PAREN_CLOSE = "（", "）"
# Units, attached after a word or a number (style guide sections 3 and 4: '최대 대기 시간(초)', '%', ASCII units; the
# pack itself is split: '(초)' 4 times attached and 4 times after a space, '(밀리초)' 3 times attached).
_PAREN_UNITS = frozenset(("초", "秒", "밀리초", "ms", "毫秒", "마이크로초", "s", "μs", "微秒", "분", "分钟", "시간",  # ui-text: internal
                          "小时", "일", "天", "%", "개", "个", "회", "次", "층", "层", "중첩", "배", "倍"))  # ui-text: internal
# Short qualifiers the pack attaches to a number: its suffix lines (돌파 전) / (돌파 후) / (돌파 미상), which its arc line
# '아크 Lv.{level}{suffix}/재련{refinement}' writes right after the level (TERMS 突破前 / 突破后 / 突破未知).
_PAREN_NUMBER_QUALIFIERS = frozenset(("돌파 전", "돌파 후", "돌파 미상"))  # ui-text: internal
_PAREN_GLUE_AFTER = "([{<（「『“‘《〈【)）"  # nothing is added after an opening bracket or quote, or after ')'
# Fix round 6 (K03): the punctuation step never touches a path or URL: from a drive letter, a backslash or '://' to the
# end of the line, the marks stay as given.
_PATH_IN_LINE = re.compile(r"[A-Za-z]:[\\/]|\\|[A-Za-z][A-Za-z0-9+.-]*://")
# What makes tr() look at a text at all: a CJK ideograph (game terms) or a Chinese mark (K03).
_WORK_RE = re.compile("[一-鿿；。，、：（）]")


def _paren_open(text: str, start: int, before: str) -> str:
    """The shown form of the full-width '（' at ``start`` of ``text``; ``before`` is the shown text just before it.

    '(' at the start of a line, after a space, a bracket or ')', before a unit (``시간(초)``) and, after a digit, before
    a short qualifier the pack attaches to a number (``Lv.80(돌파 전)``); else ' (' (an explanation after a word or a
    number: ``사냥 (Lv.0 각성)``, ``12,345 (12.34%)``)."""
    last = before[-1:]
    if not last or last.isspace() or last in _PAREN_GLUE_AFTER:
        return "("
    end = text.find(_PAREN_CLOSE, start + 1)
    inner = text[start + 1:end].strip() if end != -1 else None
    if inner in _PAREN_UNITS or ("0" <= last <= "9" and inner in _PAREN_NUMBER_QUALIFIERS):
        return "("
    return " ("


def _punct_marks(text: str, kept: Any = ()) -> dict[int, str]:
    """{position: shown form} of every Chinese mark in ``text`` outside the ``kept`` spans ((start, end) positions of
    kept-Chinese texts, see ``_scan_kept``), decided on the whole text: '；。，、：' as KO 2.3.1 shows them (no trailing
    space at the end or before a closing mark), '（' by ``_paren_open``, '）' as ')'."""
    marks: dict[int, str] = {}
    for match in _MARK_RE.finditer(text):
        start = match.start()
        if kept and any(low <= start < high for low, high in kept):
            continue
        mark = match.group(0)
        if mark == _PAREN_CLOSE:
            marks[start] = ")"
        elif mark == _PAREN_OPEN:
            marks[start] = _paren_open(text, start, marks.get(start - 1, text[start - 1:start]) if start else "")
        else:
            end = match.end()
            shown = _PUNCT[mark]
            marks[start] = shown.rstrip() if end >= len(text) or text[end] in _NO_SPACE_AFTER else shown
    return marks


def _with_marks(text: str, marks: dict[int, str]) -> str:
    """``text`` with the mark at each position of ``marks`` replaced by its shown form."""
    parts: list[str] = []
    cursor = 0
    for position in sorted(marks):
        parts += [text[cursor:position], marks[position]]
        cursor = position + 1
    parts.append(text[cursor:])
    return "".join(parts)


def _normalise_punct(text: str, kept: Any = ()) -> str:
    """Chinese punctuation left in a translated string becomes Korean/ASCII punctuation (as in KO 2.3.1; the
    full-width parentheses since fix round 5, J04).  Marks inside the ``kept`` spans stay as they are."""
    if _MARK_RE.search(text) is None:
        return text
    marks = _punct_marks(text, kept)
    return _with_marks(text, marks) if marks else text


def _shown_marks(received: str, out: str, kept: Any = (), field: bool = False) -> dict[int, str]:
    """{position in ``out``: shown form} of the Chinese marks the display shows in Korean/ASCII form; ``out`` is the
    term pass's output for ``received`` and ``kept`` its kept-Chinese spans (``_scan_kept``).

    Decided line by line (fix round 6, K03): a line the term pass changed shows its marks converted (round 5, J04); a
    line it left as it is does too when it holds Hangul or no CJK ideograph at all (a Korean line built by code, such
    as '…중…（3/10）', a number '+1,234（+5.00%）'), never when it is a fully Chinese line, and never in ``field`` mode
    (text inside an editable field, which the user may have typed).  Marks inside a kept-Chinese span and from a path
    or URL to the end of its line (``_PATH_IN_LINE``) are never touched.  When the term pass changed the number of
    lines (a key holding a line break), the text is decided as one line."""
    if _MARK_RE.search(out) is None:
        return {}
    out_lines = out.split("\n")
    received_lines = received.split("\n") if received is not out else out_lines
    if len(received_lines) != len(out_lines):
        out_lines, received_lines = [out], [received]
    protected = list(kept)
    offset = 0
    for line, before in zip(out_lines, received_lines):
        end = offset + len(line)
        if line != before or (not field and (_HANGUL.search(line) is not None or _CJK.search(line) is None)):
            path = _PATH_IN_LINE.search(line)
            if path is not None:
                protected.append((offset + path.start(), end))
        else:
            protected.append((offset, end))
        offset = end + 1
    return _punct_marks(out, protected)


def _desc_lookup(table: dict[str, str], text: str) -> str | None:
    key = text.replace("\r\n", "\n").replace("\r", "\n") if "\r" in text else text
    stripped = key.strip()
    hit = table.get(stripped)
    if hit is None:
        return None
    if stripped == text:
        return hit
    return text[: len(text) - len(text.lstrip())] + hit + text[len(text.rstrip()):]


def _scan_kept(text: str, scan: dict[str, str],
               first: dict[str, tuple[int, ...]]) -> tuple[str, list[tuple[int, int]]]:
    """Longest-first, left-to-right replacement of the multi-character keys (regex-alternation semantics).

    Also returns the (start, end) positions, in the result, of every key whose value is the key itself: a kept-Chinese
    name or text (identity TERMS key, decisions D-src/D-desc) found inside a longer string.  The later passes leave
    those spans exactly as stored (review round 2, N06)."""
    size_of_text = len(text)
    index = 0
    start = 0
    length = 0
    parts: list[str] | None = None
    kept: list[tuple[int, int]] = []
    while index < size_of_text:
        sizes = first.get(text[index])
        if sizes is not None:
            for size in sizes:
                if index + size <= size_of_text:
                    key = text[index:index + size]
                    value = scan.get(key)
                    if value is not None:
                        if parts is None:
                            parts = []
                        parts.append(text[start:index])
                        length += index - start
                        if value == key:
                            kept.append((length, length + size))
                        parts.append(value)
                        length += len(value)
                        index += size
                        start = index
                        break
            else:
                index += 1
            continue
        index += 1
    if parts is None:
        return text, kept
    parts.append(text[start:])
    return "".join(parts), kept


def _scan(text: str, scan: dict[str, str], first: dict[str, tuple[int, ...]]) -> str:
    """Longest-first, left-to-right replacement of the multi-character keys (regex-alternation semantics)."""
    return _scan_kept(text, scan, first)[0]


def _sub_outside(regex: re.Pattern[str], terms: dict[str, str], text: str,
                 kept: list[tuple[int, int]]) -> tuple[str, list[tuple[int, int]]]:
    """``regex.sub`` with the TERMS values over ``text``; a match that overlaps a ``kept`` span (a kept-Chinese text)
    is left alone.  Returns the new text and the kept spans' positions in it."""
    if not kept:
        return regex.sub(lambda match: terms[match.group(0)], text), kept
    parts: list[str] = []
    moved: list[tuple[int, int]] = []
    cursor = shift = at = 0
    for match in regex.finditer(text):
        start, end = match.span()
        while at < len(kept) and kept[at][1] <= start:
            moved.append((kept[at][0] + shift, kept[at][1] + shift))
            at += 1
        if at < len(kept) and kept[at][0] < end:
            continue  # inside a kept-Chinese text
        value = terms[match.group(0)]
        parts += [text[cursor:start], value]
        cursor = end
        shift += len(value) - (end - start)
    if not parts:
        return text, kept
    parts.append(text[cursor:])
    moved += [(low + shift, high + shift) for low, high in kept[at:]]
    return "".join(parts), moved


def _translate(text: str, field: bool = False) -> str:
    tables = _tables
    if tables is None:
        return text
    if _CJK.search(text) is None:  # no game term: the punctuation step alone (fix round 6, K03)
        marks = {} if field else _shown_marks(text, text)
        return _with_marks(text, marks) if marks else text
    hit = _desc_lookup(tables.desc, text)
    if hit is not None:
        return hit
    whole = tables.terms.get(text)
    if whole is not None:
        return whole
    out, kept = _scan_kept(text, tables.scan, tables.first)
    if _CJK.search(out) is not None:
        terms = tables.terms
        if tables.loose is not None:
            out, kept = _sub_outside(tables.loose, terms, out, kept)
        if tables.strict is not None and _CJK.search(out) is not None:
            out, kept = _sub_outside(tables.strict, terms, out, kept)
    marks = _shown_marks(text, out, kept, field)
    return _with_marks(out, marks) if marks else out


@lru_cache(maxsize=32768)
def _translate_cached(text: str) -> str:
    return _translate(text)


@lru_cache(maxsize=4096)
def _translate_field_cached(text: str) -> str:
    return _translate(text, True)


def tr(text: Any) -> Any:
    """Korean display form of the Chinese game terms in ``text`` (and, fix round 6 K03, of the Chinese punctuation of
    a line with Hangul or without CJK); unchanged when inactive or nothing matches."""
    if not _active or not isinstance(text, str) or not text or _WORK_RE.search(text) is None:
        return text
    if len(text) > _TR_CACHE_MAX_LENGTH:
        return _translate(text)
    return _translate_cached(text)


def _tr_field(text: Any) -> Any:
    """``tr()`` for text inside an editable field (QLineEdit, an editable combo box's edit text, text editors, an
    input dialog's default text): the term pass and the marks of the lines it changed, nothing else (fix round 6, K03:
    text the user may have typed is never touched)."""
    if not _active or not isinstance(text, str) or not text or _CJK.search(text) is None:
        return text
    if len(text) > _TR_CACHE_MAX_LENGTH:
        return _translate(text, True)
    return _translate_field_cached(text)


def desc(text: Any) -> Any:
    """Exact Korean text of a static-DB description/title (CRLF/CR → LF, outer whitespace kept)."""
    if not _active or not isinstance(text, str) or not text or _tables is None:
        return text
    hit = _desc_lookup(_tables.desc, text)
    return text if hit is None else hit


def is_active() -> bool:
    return _active


def install_report() -> dict[str, str]:
    """Outcome of every install step ("ok", "skipped: ..." or "failed: ..."), for tests and diagnostics."""
    return dict(_steps)


def data_versions() -> dict[str, Any]:
    tables = _tables
    if tables is None:
        return {}
    return {"terms_version": tables.version, "terms": len(tables.terms),
            "desc_version": tables.desc_version, "desc": len(tables.desc)}


# ── term pass as pieces (review R03: what KO substituted, for edited fields) ──────────────────────────────


def _scan_spans(text: str, scan: dict[str, str], first: dict[str, tuple[int, ...]]) -> list[tuple[int, int]]:
    """(start, end) of every key ``_scan`` replaces in ``text`` (the same longest-first, left-to-right walk)."""
    spans = []
    size_of_text = len(text)
    index = 0
    while index < size_of_text:
        sizes = first.get(text[index])
        if sizes is not None:
            for size in sizes:
                if index + size <= size_of_text and text[index:index + size] in scan:
                    spans.append((index, index + size))
                    index += size
                    break
            else:
                index += 1
            continue
        index += 1
    return spans


# Pieces of the step-by-step term pass: (received, shown, kept), ``kept`` marking a kept-Chinese text (identity key)
# that the later passes leave exactly as stored, as ``_translate`` does (review round 2, N06).
_Piece = tuple[str, str, bool]


def _sub_pieces(pieces: list[_Piece], regex: re.Pattern[str], terms: dict[str, str]) -> list[_Piece]:
    """``_sub_outside`` over the shown side of ``pieces`` (as ``_translate`` runs it over the whole text), keeping the
    pieces: a key found in untouched text becomes a piece of its own, one found inside a substituted value changes
    that value only, a kept piece is left alone.  A match across two pieces merges them (never seen with the
    standalone keys)."""
    out = "".join(shown for _received, shown, _kept in pieces)
    kept: list[tuple[int, int]] = []
    offset = 0
    for _received, shown, keep in pieces:
        if keep:
            kept.append((offset, offset + len(shown)))
        offset += len(shown)
    matches = [(match.start(), match.end(), terms[match.group(0)]) for match in regex.finditer(out)
               if not any(low < match.end() and match.start() < high for low, high in kept)]
    if not matches:
        return pieces
    result: list[_Piece] = []
    offset = 0
    at = 0
    for received, shown, keep in pieces:
        end = offset + len(shown)
        inside = []
        while at < len(matches) and matches[at][0] < end:
            start, stop, value = matches[at]
            if start < offset or stop > end:
                return [("".join(r for r, _s, _k in pieces), _sub_outside(regex, terms, out, kept)[0], False)]
            inside.append((start - offset, stop - offset, value))
            at += 1
        if not inside:
            result.append((received, shown, keep))
        elif received == shown:
            cursor = 0
            for start, stop, value in inside:
                if cursor < start:
                    result.append((shown[cursor:start], shown[cursor:start], False))
                result.append((shown[start:stop], value, False))
                cursor = stop
            if cursor < len(shown):
                result.append((shown[cursor:], shown[cursor:], False))
        else:
            parts, cursor = [], 0
            for start, stop, value in inside:
                parts += [shown[cursor:start], value]
                cursor = stop
            parts.append(shown[cursor:])
            result.append((received, "".join(parts), False))
        offset = end
    return result


def _punct_pieces(pieces: list[_Piece], marks: dict[int, str]) -> list[_Piece]:
    """The punctuation step over the shown side of ``pieces``: ``marks`` ({position in the shown text: shown form},
    decided on the whole text by ``_shown_marks`` as ``_translate`` does).  Kept pieces keep their punctuation.  A mark
    in an untouched piece becomes a piece of its own (received mark, shown mark), so an edited field gives it back
    (fix round 5: the parentheses too)."""
    if not marks:
        return pieces
    positions = sorted(marks)
    result: list[_Piece] = []
    offset = at = 0
    for received, shown, keep in pieces:
        end = offset + len(shown)
        local: dict[int, str] = {}
        while at < len(positions) and positions[at] < end:
            local[positions[at] - offset] = marks[positions[at]]
            at += 1
        if keep or not local:
            result.append((received, shown, keep))
        elif received == shown:
            cursor = 0
            for start in sorted(local):
                if cursor < start:
                    result.append((shown[cursor:start], shown[cursor:start], False))
                result.append((shown[start], local[start], False))
                cursor = start + 1
            if cursor < len(shown):
                result.append((shown[cursor:], shown[cursor:], False))
        else:
            result.append((received, _with_marks(shown, local), False))
        offset = end
    return result


def _translate_pieces(text: str, tables: _Tables, field: bool = False) -> list[tuple[str, str]]:
    """``_translate(text, field)`` step by step, as (received, shown) pieces."""
    if _CJK.search(text) is not None and (_desc_lookup(tables.desc, text) is not None or text in tables.terms):
        return [(text, _translate(text, field))]
    pieces: list[_Piece] = []
    position = 0
    for start, end in _scan_spans(text, tables.scan, tables.first):
        if position < start:
            pieces.append((text[position:start], text[position:start], False))
        key = text[start:end]
        value = tables.scan[key]
        pieces.append((key, value, value == key))
        position = end
    if position < len(text):
        pieces.append((text[position:], text[position:], False))
    out = "".join(shown for _received, shown, _kept in pieces)
    if _CJK.search(out) is not None:
        if tables.loose is not None:
            pieces = _sub_pieces(pieces, tables.loose, tables.terms)
            out = "".join(shown for _received, shown, _kept in pieces)
        if tables.strict is not None and _CJK.search(out) is not None:
            pieces = _sub_pieces(pieces, tables.strict, tables.terms)
            out = "".join(shown for _received, shown, _kept in pieces)
    kept: list[tuple[int, int]] = []
    offset = 0
    for _received, shown, keep in pieces:
        if keep:
            kept.append((offset, offset + len(shown)))
        offset += len(shown)
    marks = _shown_marks(text, out, kept, field)
    if out == text and not marks:
        return [(text, text)]
    return [(received, shown) for received, shown, _kept in _punct_pieces(pieces, marks)]


def _tr_pieces(text: str, field: bool = False) -> tuple[tuple[str, str], ...]:
    """``tr(text)`` (``field``: ``_tr_field(text)``) as (received, shown) pieces that concatenate to ``text`` and to
    the shown text; a piece whose two sides differ is something the term pass substituted (a term, a whole TERMS/DESC
    text, a punctuation mark).  Pieces that do not reproduce the shown text exactly collapse to one whole piece
    (coarser, never wrong)."""
    if not _active or not text:
        return ((text, text),) if text else ()
    return _tr_pieces_cached(text, field)


@lru_cache(maxsize=4096)
def _tr_pieces_cached(text: str, field: bool = False) -> tuple[tuple[str, str], ...]:
    shown = _tr_field(text) if field else tr(text)
    if shown == text or _tables is None:
        return ((text, shown),)
    try:
        pieces = _translate_pieces(text, _tables, field)
    except Exception:  # pragma: no cover - a broken table must never break a getter
        return ((text, shown),)
    if ("".join(s for _r, s in pieces) != shown or "".join(r for r, _s in pieces) != text):
        return ((text, shown),)
    return tuple(pieces)


def _matching_pieces(text: str, shown: str) -> tuple[tuple[str, str], ...] | None:
    """The pieces of ``text`` in the mode (editable field first, then display) whose shown side is ``shown``."""
    for field in (True, False):
        pieces = _tr_pieces(text, field)
        if "".join(s for _r, s in pieces) == shown:
            return pieces
    return None


def _pieces_for(received: str, shown: str) -> tuple[tuple[str, str], ...]:
    """(received, shown) pieces of a text KO displayed: the term pass alone (KO hook inside upstream's projection; an
    editable field's form or the display form, whichever was shown), else line by line, a line upstream's projection
    replaced being one piece (KO-only surfaces)."""
    pieces = _matching_pieces(received, shown)
    if pieces is not None:
        return pieces
    received_lines, shown_lines = received.split("\n"), shown.split("\n")
    if len(received_lines) != len(shown_lines):
        return ((received, shown),)
    result: list[tuple[str, str]] = []
    for index, (line, display) in enumerate(zip(received_lines, shown_lines)):
        if index:
            result.append(("\n", "\n"))
        if line == display:
            if line:
                result.append((line, line))
            continue
        line_pieces = _matching_pieces(line, display)
        result.extend(line_pieces if line_pieces is not None else ((line, display),))
    return tuple(result)


_MAP_LINE_MAX = 4096
_MAP_TEXT_MAX = 200_000


def _map_line(current: str, pieces: Any) -> str:
    """One edited line: every substituted piece whose shown form is still there unchanged (aligned with
    difflib against the shown line) is given back as received; the rest stays as typed."""
    shown = "".join(s for _r, s in pieces)
    if current == shown:
        return "".join(r for r, _s in pieces)
    spans, position = [], 0
    for received, display in pieces:
        if received != display and display:
            spans.append((position, position + len(display), received))
        position += len(display)
    if not spans or not current or len(current) + len(shown) > _MAP_LINE_MAX:
        return current
    blocks = SequenceMatcher(None, shown, current, autojunk=False).get_matching_blocks()
    out: list[str] = []
    cursor = 0
    for start, end, received in spans:
        for a, b, size in blocks:
            if a <= start and end <= a + size:
                at = b + start - a
                out += [current[cursor:at], received]
                cursor = at + end - start
                break
    if not out:
        return current
    out.append(current[cursor:])
    return "".join(out)


def _map_back(current: str, received: str, shown: str) -> str:
    """Text for logic from a field KO filled with ``received`` (displayed as ``shown``) that now holds ``current``.

    Unchanged: ``received``.  Edited by the user (review R03): only what KO itself substituted in this widget and
    is still shown unchanged at its place goes back to the received (Chinese) text; everything the user typed or
    changed stays as typed.  Lines are aligned first (difflib), then each edited line character by character.
    """
    if current == shown:
        return received
    if not current or len(current) + len(shown) > _MAP_TEXT_MAX:
        return current
    try:
        pieces = _pieces_for(received, shown)
        if all(r == s for r, s in pieces):
            return current
        lines: list[list[tuple[str, str]]] = [[]]
        for piece_received, piece_shown in pieces:
            if piece_received == piece_shown:
                for index, part in enumerate(piece_received.split("\n")):
                    if index:
                        lines.append([])
                    if part:
                        lines[-1].append((part, part))
            elif "\n" in piece_received or "\n" in piece_shown:
                return _map_line(current, pieces)
            else:
                lines[-1].append((piece_received, piece_shown))
        current_lines = current.split("\n")
        if len(lines) == 1 and len(current_lines) == 1:
            return _map_line(current, lines[0])
        shown_lines = ["".join(s for _r, s in line) for line in lines]
        received_lines = ["".join(r for r, _s in line) for line in lines]
        back: dict[str, str] = {}
        for display, line in zip(shown_lines, received_lines):
            back.setdefault(display, line)
        out: list[str] = []
        matcher = SequenceMatcher(None, shown_lines, current_lines, autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                out.extend(received_lines[i1:i2])
                continue
            for offset, j in enumerate(range(j1, j2)):
                line = current_lines[j]
                paired = i1 + offset if tag == "replace" and i1 + offset < i2 else None
                if paired is not None and line == shown_lines[paired]:
                    out.append(received_lines[paired])
                elif line in back:
                    out.append(back[line])
                elif paired is not None:
                    out.append(_map_line(line, lines[paired]))
                else:
                    out.append(line)
        return "\n".join(out)
    except Exception:  # pragma: no cover - a getter never fails because of the mapping
        return current


# ── display ────────────────────────────────────────────────────────────────────────────────────────────

# File paths and URLs (path edits, game folder, clipboard paths) are shown exactly as given.
_PATH_LIKE = re.compile(r"(?:[A-Za-z]:[\\/]|\\\\|[A-Za-z][A-Za-z0-9+.-]*://)")
# Texts that must be shown exactly as given while a call is running (internal diagnostic reports stay Chinese).
_raw_texts: dict[str, int] = {}


@contextmanager
def _shown_raw(text: Any) -> Iterator[None]:
    if not isinstance(text, str) or not text:
        yield
        return
    _raw_texts[text] = _raw_texts.get(text, 0) + 1
    try:
        yield
    finally:
        remaining = _raw_texts.get(text, 1) - 1
        if remaining > 0:
            _raw_texts[text] = remaining
        else:
            _raw_texts.pop(text, None)


def _display(value: Any, field: bool = False) -> Any:
    """Upstream projection, then the KO term pass: surfaces and arguments upstream's own wrapper does not project.

    ``_display(text) == tr(project(text))`` (paths and raw texts aside): a KO-only surface (model data,
    ``QListWidget.addItem``, ``QPainter.drawText``, ``elidedText`` ...) shows what an upstream-wrapped setter shows for
    the same text, a Chinese catalog line carrying a user's Hangul value (a team, account or plan name) included.  A
    line upstream already projected can reach these surfaces too (``TextActionButton`` and ``_ButtonTextFilter``
    project, then call ``elidedText``); projecting it again never cuts one of its game terms, because the projection
    guard keeps such a line from being cut (rule 4).  Review round 2 (N03) removed the earlier Hangul shortcut here,
    which skipped the projection of user-value lines (``队伍配装 · 김철수`` showed ``팀장비 세팅`` instead of the
    catalog's ``팀 장비 세팅``).  ``field``: text inside an editable field (``_tr_field``, fix round 6 K03).
    """
    if not isinstance(value, str) or not value or _PATH_LIKE.match(value) is not None:
        return value
    if _raw_texts and value in _raw_texts:
        return value
    try:
        projected = _project(value)
    except Exception:  # pragma: no cover - upstream projection never raises for strings
        projected = value
    try:
        return (_tr_field if field else tr)(projected if isinstance(projected, str) else value)
    except Exception:  # pragma: no cover - a broken table must never break a widget
        return value


def _display_projected(value: Any, field: bool = False) -> Any:
    """The KO term pass only: text upstream's own wrapper (outer) has just projected (review R01).  ``field``: text
    inside an editable field (``_tr_field``)."""
    if not isinstance(value, str) or not value or _PATH_LIKE.match(value) is not None:
        return value
    if _raw_texts and value in _raw_texts:
        return value
    try:
        return (_tr_field if field else tr)(value)
    except Exception:  # pragma: no cover - a broken table must never break a widget
        return value


# ── patch helpers ──────────────────────────────────────────────────────────────────────────────────────

_set_property = QtCore.QObject.setProperty
_get_property = QtCore.QObject.property


def _patch(owner: type, name: str, factory: Callable[[Any, _ArgDisplay], Any], *, static: bool = False) -> None:
    """Replace ``owner.name`` by ``factory(original, show)``; ``show`` tells which arguments upstream projects."""
    original = getattr(owner, name)
    wrapper = factory(original, _ArgDisplay(owner, name))
    _originals[(owner, name)] = original
    _wrappers[(owner, name)] = wrapper
    setattr(owner, name, staticmethod(wrapper) if static else wrapper)


def _original(owner: type, name: str) -> Any:
    """The callable that was in place before the KO hook (tests and the performance probe use it)."""
    return _originals.get((owner, name), getattr(owner, name))


def _first_str_index(args: tuple) -> int | None:
    for index, value in enumerate(args):
        if isinstance(value, str):
            return index
    return None


def _with(args: tuple, index: int, value: Any) -> tuple:
    return (*args[:index], value, *args[index + 1:])


def _record_of(widget: Any, prop: str = _PROP) -> Any:
    record = _get_property(widget, prop)
    return record if isinstance(record, list) and len(record) == 2 else None


def _remember(widget: Any, received: str, shown: str, prop: str = _PROP) -> None:
    if shown != received:
        _set_property(widget, prop, [received, shown])
    elif _get_property(widget, prop) is not None:
        _set_property(widget, prop, None)


def _translating(*positions: int, keywords: tuple[str, ...] = ("text",),
                 field: bool = False) -> Callable[[Any, _ArgDisplay], Any]:
    """Factory for setters that only display text: the given argument positions (after ``self``) are shown; no
    position means every string argument (lists of strings included).  ``field``: the setter fills an editable field
    (text editors; fix round 6, K03)."""

    def factory(original, show):
        @wraps(original)
        def wrapper(self, *args, **kwargs):
            if _active:
                if positions:
                    args = tuple(show.text(i, a, field) if i in positions and isinstance(a, str) else a
                                 for i, a in enumerate(args))
                else:
                    args = tuple(show.text(i, a, field) if isinstance(a, str) else
                                 show.texts(i, a) if isinstance(a, list) else a for i, a in enumerate(args))
                for key in keywords:
                    if isinstance(kwargs.get(key), str):
                        kwargs[key] = _display(kwargs[key], field)
            return original(self, *args, **kwargs)

        return wrapper

    return factory


def _translating_static(*positions: int, keywords: tuple[str, ...] = ()) -> Callable[[Any, _ArgDisplay], Any]:
    def factory(original, show):
        @wraps(original)
        def wrapper(*args, **kwargs):
            if _active:
                args = tuple(show.text(i, a) if (not positions or i in positions) and isinstance(a, str) else a
                             for i, a in enumerate(args))
                for key in keywords:
                    if isinstance(kwargs.get(key), str):
                        kwargs[key] = _display(kwargs[key])
            return original(*args, **kwargs)

        return wrapper

    return factory


def _recording_setter(original, show, prop: str = _PROP, field: bool = False):
    """Setter with read-back: shows the display form, remembers [received, shown] before the Qt call so signal
    handlers that run inside it already read the received text back.  ``field``: an editable field's setter."""

    @wraps(original)
    def setter(self, *args, **kwargs):
        if _active:
            if args and isinstance(args[0], str):
                text = args[0]
                shown = show.text(0, text, field)
                _remember(self, text, shown, prop)
                return original(self, shown, *args[1:], **kwargs)
            if not args and isinstance(kwargs.get("text"), str):
                text = kwargs.pop("text")
                shown = _display(text, field)  # keyword arguments never pass upstream's projection
                _remember(self, text, shown, prop)
                return original(self, shown, **kwargs)
        return original(self, *args, **kwargs)

    return setter


def _field_setter(original, show):
    """``_recording_setter`` of an editable field (QLineEdit.setText, the text editors' setPlainText): the term pass
    and the marks of the lines it changed only (fix round 6, K03: text the user may have typed is never touched)."""
    return _recording_setter(original, show, _PROP, True)


def _recording_getter(original, _show, prop: str = _PROP):
    @wraps(original)
    def getter(self, *args, **kwargs):
        current = original(self, *args, **kwargs)
        if _active and current:
            record = _record_of(self, prop)
            if record is not None and current == record[1]:
                return record[0]
        return current

    return getter


def _editable_getter(original, _show, prop: str = _PROP):
    """Getter of a user-editable field (QLineEdit.text): the received text while unchanged, and after a user edit
    the Chinese of every name KO substituted that is still shown unchanged (review R03, ``_map_back``)."""

    @wraps(original)
    def getter(self, *args, **kwargs):
        current = original(self, *args, **kwargs)
        if _active and current:
            record = _record_of(self, prop)
            if record is not None:
                return _map_back(current, record[0], record[1])
        return current

    return getter


def _recording_ctor(original, show):
    """Constructor whose first string argument is the widget text: shown translated, received text remembered."""

    @wraps(original)
    def init(self, *args, **kwargs):
        if _active:
            index = _first_str_index(args)
            if index is not None:
                received = args[index]
                shown = show.text(index, received)
                if shown != received:
                    original(self, *_with(args, index, shown), **kwargs)
                    _set_property(self, _PROP, [received, shown])
                    return
        original(self, *args, **kwargs)

    return init


def _translating_ctor(original, show):
    """Constructor whose string arguments are display texts only (titles, label texts, list items)."""

    @wraps(original)
    def init(self, *args, **kwargs):
        if _active:
            args = tuple(show.text(i, a) if isinstance(a, str) else show.texts(i, a) if isinstance(a, list) else a
                         for i, a in enumerate(args))
        original(self, *args, **kwargs)

    return init


@contextmanager
def _quiet(model: Any) -> Iterator[None]:
    """Block a model's signals while the KO record role is written (no display change, no itemChanged)."""
    if model is None:
        yield
        return
    blocked = model.blockSignals(True)
    try:
        yield
    finally:
        model.blockSignals(blocked)


# ── Qt hooks: widgets with read-back ───────────────────────────────────────────────────────────────────


def _install_text_widgets() -> None:
    W = QtWidgets
    for cls, setter, getter in ((W.QLabel, "setText", "text"), (W.QAbstractButton, "setText", "text"),
                                (W.QLineEdit, "setText", "text"), (W.QGroupBox, "setTitle", "title"),
                                (QtGui.QAction, "setText", "text")):
        _patch(cls, setter, _field_setter if cls is W.QLineEdit else _recording_setter)
        # A QLineEdit is the one text the user can edit: its getter maps edits back (review R03).
        _patch(cls, getter, _editable_getter if cls is W.QLineEdit else _recording_getter)
    for cls in (W.QLabel, W.QPushButton, W.QCheckBox, W.QRadioButton, W.QGroupBox, QtGui.QAction):
        _patch(cls, "__init__", _recording_ctor)


def _install_simple_widgets() -> None:
    W = QtWidgets
    # Setters upstream also wraps (KO inner).  Tooltips read back too: upstream's elision helpers compare
    # toolTip() with the tooltip they set to decide whether they still own it.
    _patch(W.QWidget, "setToolTip", lambda original, show: _recording_setter(original, show, _TIP_PROP))
    _patch(W.QWidget, "toolTip", lambda original, show: _recording_getter(original, show, _TIP_PROP))
    _patch(W.QWidget, "setWindowTitle", _translating(0))
    _patch(W.QLineEdit, "setPlaceholderText", _translating(0))
    _patch(W.QMenu, "setTitle", _translating(0))
    _patch(W.QMenu, "addMenu", _translating_first_text)
    _patch(W.QMenu, "addAction", _menu_add_action)
    _patch(W.QMenu, "__init__", _translating_ctor)
    _patch(W.QProgressDialog, "__init__", _translating_ctor)
    _patch(W.QProgressDialog, "setLabelText", _translating(0))
    # KO-only setters.
    _patch(W.QWidget, "setStatusTip", _translating(0))
    _patch(W.QWidget, "setWhatsThis", _translating(0))
    _patch(W.QMenu, "addSection", _translating_first_text)
    _patch(W.QProgressDialog, "setCancelButtonText", _translating(0))
    for name in ("setToolTip", "setStatusTip", "setIconText", "setWhatsThis"):
        _patch(QtGui.QAction, name, _translating(0))
    _patch(W.QAbstractSpinBox, "setSpecialValueText", _translating(0))
    for cls in (W.QSpinBox, W.QDoubleSpinBox):
        _patch(cls, "setPrefix", _translating(0))
        _patch(cls, "setSuffix", _translating(0))
    _patch(W.QProgressBar, "setFormat", _translating(0))
    _patch(W.QStatusBar, "showMessage", _translating(0))
    _patch(W.QSystemTrayIcon, "showMessage", _translating(0, 1))
    _patch(W.QSystemTrayIcon, "setToolTip", _translating(0))
    _patch(W.QDialogButtonBox, "addButton", _translating_first_text)
    _patch(W.QToolTip, "showText", _translating_static(1), static=True)


def _translating_first_text(original, show):
    """addMenu/addSection/addButton style: the text is the first argument, or the second after a QIcon."""

    @wraps(original)
    def wrapper(self, *args, **kwargs):
        if _active:
            index = _first_str_index(args)
            if index == 0 or (index == 1 and isinstance(args[0], QtGui.QIcon)):
                args = _with(args, index, show.text(index, args[index]))
        return original(self, *args, **kwargs)

    return wrapper


def _menu_add_action(original, show):
    """QMenu.addAction(text ...) creates the QAction in C++; the returned action gets the read-back record.

    Upstream projects position 0 only: ``addAction(icon, text)`` reaches KO unprojected and gets both passes."""

    @wraps(original)
    def wrapper(self, *args, **kwargs):
        if _active:
            index = _first_str_index(args)
            if index == 0 or (index == 1 and isinstance(args[0], QtGui.QIcon)):
                received = args[index]
                shown = show.text(index, received)
                result = original(self, *_with(args, index, shown), **kwargs)
                if shown != received and isinstance(result, QtGui.QAction):
                    _set_property(result, _PROP, [received, shown])
                return result
        return original(self, *args, **kwargs)

    return wrapper


def _install_message_boxes() -> None:
    box = QtWidgets.QMessageBox
    _patch(box, "__init__", _translating_ctor)
    for name in ("setText", "setInformativeText", "setDetailedText"):
        _patch(box, name, _translating(0))
    _patch(box, "addButton", _translating_first_text)
    for name in ("warning", "information", "critical", "question"):
        _patch(box, name, _translating_static(1, 2, keywords=("title", "text")), static=True)
    _patch(box, "about", _translating_static(1, 2, keywords=("title", "text")), static=True)


def _install_input_dialogs() -> None:
    dialog = QtWidgets.QInputDialog
    for name in ("getInt", "getDouble"):
        _patch(dialog, name, _translating_static(1, 2, keywords=("title", "label")), static=True)
    _patch(dialog, "getText", _input_with_default(4), static=True)
    _patch(dialog, "getMultiLineText", _input_with_default(3), static=True)
    _patch(dialog, "getItem", _input_get_item, static=True)
    for name in ("setLabelText", "setOkButtonText", "setCancelButtonText"):
        _patch(dialog, name, _translating(0))


def _input_with_default(default_position: int):
    """getText/getMultiLineText: translated title/label and default text; the returned text gives back the received
    default (and, after a user edit, the Chinese of every name KO substituted that is still unchanged)."""

    def factory(original, show):
        @wraps(original)
        def wrapper(*args, **kwargs):
            if not _active:
                return original(*args, **kwargs)
            args = tuple(show.text(i, a) if i in (1, 2) and isinstance(a, str) else a for i, a in enumerate(args))
            for key in ("title", "label"):
                if isinstance(kwargs.get(key), str):
                    kwargs[key] = _display(kwargs[key])
            received = shown = None
            if isinstance(kwargs.get("text"), str):
                received = kwargs["text"]
                shown = kwargs["text"] = _display(received, True)
            elif len(args) > default_position and isinstance(args[default_position], str):
                received = args[default_position]
                shown = show.text(default_position, received, True)
                args = _with(args, default_position, shown)
            result = original(*args, **kwargs)
            if (received is not None and shown != received and isinstance(result, tuple) and result
                    and isinstance(result[0], str)):
                return (_map_back(result[0], received, shown), *result[1:])
            return result

        return wrapper

    return factory


def _input_get_item(original, show):
    @wraps(original)
    def wrapper(*args, **kwargs):
        if not _active:
            return original(*args, **kwargs)
        args = tuple(show.text(i, a) if i in (1, 2) and isinstance(a, str) else a for i, a in enumerate(args))
        for key in ("title", "label"):
            if isinstance(kwargs.get(key), str):
                kwargs[key] = _display(kwargs[key])
        back: dict[str, str] = {}
        if len(args) > 3 and isinstance(args[3], (list, tuple)):
            items = list(args[3])
            shown = [show.text(3, i) if isinstance(i, str) else i for i in items]
            for received, display in zip(items, shown):
                if isinstance(received, str):
                    back.setdefault(display, received)
            args = _with(args, 3, shown)
        result = original(*args, **kwargs)
        if back and isinstance(result, tuple) and result and isinstance(result[0], str):
            return (back.get(result[0], result[0]), *result[1:])
        return result

    return wrapper


# ── Qt hooks: item classes ─────────────────────────────────────────────────────────────────────────────


def _item_view_model(item: Any) -> Any:
    for owner in ("tableWidget", "listWidget", "treeWidget"):
        getter = getattr(item, owner, None)
        if getter is not None:
            view = getter()
            return view.model() if view is not None else None
    model = getattr(item, "model", None)
    return model() if callable(model) else None


def _install_items() -> None:
    for cls in (QtWidgets.QTableWidgetItem, QtWidgets.QListWidgetItem, QtGui.QStandardItem):
        _install_flat_item(cls)
    _install_tree_item()


def _install_flat_item(cls: type) -> None:
    o_set_data, o_data = cls.setData, cls.data
    if cls is QtGui.QStandardItem:
        def write(item, value):
            o_set_data(item, value, _ROLE)
    else:
        def write(item, value):
            o_set_data(item, _ROLE, value)

    def remember(item, received, shown):
        if shown != received:
            with _quiet(_item_view_model(item)):
                write(item, [received, shown])
        elif o_data(item, _ROLE) is not None:
            with _quiet(_item_view_model(item)):
                write(item, None)

    def set_text_factory(original, show):
        @wraps(original)
        def set_text(self, text):
            if _active and isinstance(text, str):
                shown = show.text(0, text)
                remember(self, text, shown)
                return original(self, shown)
            return original(self, text)

        return set_text

    def text_factory(original, _show):
        @wraps(original)
        def text(self):
            current = original(self)
            if _active and current:
                record = o_data(self, _ROLE)
                if isinstance(record, list) and len(record) == 2 and current == record[1]:
                    return record[0]
            return current

        return text

    def init_factory(original, show):
        @wraps(original)
        def init(self, *args, **kwargs):
            if _active:
                index = _first_str_index(args)
                if index is not None:
                    received = args[index]
                    shown = show.text(index, received)
                    if shown != received:
                        original(self, *_with(args, index, shown), **kwargs)
                        with _quiet(_item_view_model(self)):
                            write(self, [received, shown])
                        return
            original(self, *args, **kwargs)

        return init

    _patch(cls, "setText", set_text_factory)
    _patch(cls, "text", text_factory)
    _patch(cls, "__init__", init_factory)
    _patch(cls, "setToolTip", _translating(0))
    _patch(cls, "setStatusTip", _translating(0))
    _patch(cls, "setWhatsThis", _translating(0))


def _install_tree_item() -> None:
    cls = QtWidgets.QTreeWidgetItem
    o_set_data, o_data = cls.setData, cls.data

    def remember(item, column, received, shown):
        if shown != received:
            with _quiet(_item_view_model(item)):
                o_set_data(item, column, _ROLE, [received, shown])
        elif o_data(item, column, _ROLE) is not None:
            with _quiet(_item_view_model(item)):
                o_set_data(item, column, _ROLE, None)

    def set_text_factory(original, show):
        @wraps(original)
        def set_text(self, column, text):
            if _active and isinstance(text, str):
                shown = show.text(1, text)
                remember(self, column, text, shown)
                return original(self, column, shown)
            return original(self, column, text)

        return set_text

    def text_factory(original, _show):
        @wraps(original)
        def text(self, column):
            current = original(self, column)
            if _active and current:
                record = o_data(self, column, _ROLE)
                if isinstance(record, list) and len(record) == 2 and current == record[1]:
                    return record[0]
            return current

        return text

    def init_factory(original, show):
        @wraps(original)
        def init(self, *args, **kwargs):
            if _active:
                for index, value in enumerate(args):
                    if isinstance(value, (list, tuple)) and value and all(isinstance(v, str) for v in value):
                        # Upstream projects a list argument, never a tuple (_wrap_all_str).
                        shown = show.texts(index, value)
                        if shown != list(value):
                            original(self, *_with(args, index, shown), **kwargs)
                            with _quiet(_item_view_model(self)):
                                for column, (received, display) in enumerate(zip(value, shown)):
                                    if received != display:
                                        o_set_data(self, column, _ROLE, [received, display])
                            return
                        break
            original(self, *args, **kwargs)

        return init

    _patch(cls, "setText", set_text_factory)
    _patch(cls, "text", text_factory)
    _patch(cls, "__init__", init_factory)
    _patch(cls, "setToolTip", _translating(1))
    _patch(cls, "setStatusTip", _translating(1))
    _patch(cls, "setWhatsThis", _translating(1))


# ── Qt hooks: combo boxes ──────────────────────────────────────────────────────────────────────────────


def _install_combo() -> None:
    C = QtWidgets.QComboBox
    o_count, o_item_data, o_set_item_data = C.count, C.itemData, C.setItemData
    o_current_index, o_is_editable, o_line_edit = C.currentIndex, C.isEditable, C.lineEdit

    def write(combo, index, value):
        with _quiet(combo.model()):
            o_set_item_data(combo, index, value, _ROLE)

    def record_at(combo, index):
        record = o_item_data(combo, index, _ROLE)
        if isinstance(record, list) and len(record) == 2:
            return record
        for owner, at, pending in _pending:
            if owner is combo and at == index:
                return pending
        return None

    def inserting(combo, at, pairs, call):
        """Run an insertion with the records announced in advance: a currentIndexChanged handler that runs
        inside the Qt call (first item of an empty combo) already reads the received text back."""
        announced = [(combo, at + offset, [received, shown]) for offset, (received, shown) in enumerate(pairs)
                     if isinstance(received, str) and received != shown]
        _pending.extend(announced)
        try:
            result = call()
        finally:
            for entry in announced:
                _pending.remove(entry)
        for _combo, index, record in announced:
            write(combo, index, record)
        return result

    def add_item_factory(original, show):
        @wraps(original)
        def add_item(self, *args, **kwargs):
            if not _active:
                return original(self, *args, **kwargs)
            index = _first_str_index(args)
            if index is None or index > 1:
                return original(self, *args, **kwargs)
            received = args[index]
            shown = show.text(index, received)
            at = o_count(self)
            return inserting(self, at, [(received, shown)],
                             lambda: original(self, *_with(args, index, shown), **kwargs))

        return add_item

    def add_items_factory(original, show):
        @wraps(original)
        def add_items(self, texts):
            if not _active:
                return original(self, texts)
            received = list(texts)
            shown = show.texts(0, received)
            return inserting(self, o_count(self), list(zip(received, shown)), lambda: original(self, shown))

        return add_items

    def insert_item_factory(original, show):
        @wraps(original)
        def insert_item(self, index, *args, **kwargs):
            if not _active:
                return original(self, index, *args, **kwargs)
            position = _first_str_index(args)
            if position is None or position > 1:
                return original(self, index, *args, **kwargs)
            received = args[position]
            # Upstream projects insertItem(index, text) only, not insertItem(index, icon, text).
            shown = show.text(position + 1, received)
            at = max(0, min(int(index), o_count(self)))
            return inserting(self, at, [(received, shown)],
                             lambda: original(self, index, *_with(args, position, shown), **kwargs))

        return insert_item

    def insert_items_factory(original, show):
        @wraps(original)
        def insert_items(self, index, texts):
            if not _active:
                return original(self, index, texts)
            received = list(texts)
            shown = show.texts(1, received)
            at = max(0, min(int(index), o_count(self)))
            return inserting(self, at, list(zip(received, shown)), lambda: original(self, index, shown))

        return insert_items

    def set_item_text_factory(original, show):
        @wraps(original)
        def set_item_text(self, index, text):
            if _active and isinstance(text, str):
                shown = show.text(1, text)
                if shown != text:
                    write(self, index, [text, shown])
                elif o_item_data(self, index, _ROLE) is not None:
                    write(self, index, None)
                return original(self, index, shown)
            return original(self, index, text)

        return set_item_text

    def set_item_data_factory(original, show):
        @wraps(original)
        def set_item_data(self, index, value, role=QtCore.Qt.ItemDataRole.UserRole):
            if _active and isinstance(value, str):
                role_value = int(role)
                if role_value in _DISPLAY_ROLES:
                    shown = show.text(1, value)
                    write(self, index, [value, shown] if shown != value else None)
                    return original(self, index, shown, role)
                if role_value == _TOOLTIP_ROLE:
                    return original(self, index, show.text(1, value), role)
            return original(self, index, value, role)

        return set_item_data

    def item_text_factory(original, _show):
        @wraps(original)
        def item_text(self, index):
            current = original(self, index)
            if _active and current:
                record = record_at(self, index)
                if record is not None and current == record[1]:
                    return record[0]
            return current

        return item_text

    def current_text_factory(original, _show):
        @wraps(original)
        def current_text(self):
            current = original(self)
            if not _active or not current:
                return current
            index = o_current_index(self)
            item = record_at(self, index) if index >= 0 else None
            if item is not None and current == item[1]:
                return item[0]
            if o_is_editable(self):
                # The edit field of an editable combo: unchanged or edited text (review R03, _map_back).
                edit = o_line_edit(self)
                for record in (_record_of(edit) if edit is not None else None, item):
                    if record is not None:
                        mapped = _map_back(current, record[0], record[1])
                        if mapped != current:
                            return mapped
            return current

        return current_text

    def find_text_factory(original, _show):
        @wraps(original)
        def find_text(self, text, *args, **kwargs):
            found = original(self, text, *args, **kwargs)
            if found >= 0 or not _active or not isinstance(text, str) or not text:
                return found
            for index in range(o_count(self)):
                record = o_item_data(self, index, _ROLE)
                if isinstance(record, list) and len(record) == 2 and record[0] == text:
                    return index
            shown = _display(text)
            return original(self, shown, *args, **kwargs) if shown != text else found

        return find_text

    def set_edit_text_factory(original, show):
        @wraps(original)
        def set_edit_text(self, text):
            if _active and isinstance(text, str):
                shown = show.text(0, text, True)  # the edit field (fix round 6, K03)
                edit = o_line_edit(self)
                if edit is not None:
                    _remember(edit, text, shown)
                return original(self, shown)
            return original(self, text)

        return set_edit_text

    def set_current_text_factory(original, _show):
        @wraps(original)
        def set_current_text(self, text):
            if not _active or not isinstance(text, str):
                return original(self, text)
            if o_is_editable(self):
                return C.setEditText(self, text)
            index = C.findText(self, text)
            if index >= 0:
                self.setCurrentIndex(index)
            return None

        return set_current_text

    _patch(C, "addItem", add_item_factory)
    _patch(C, "addItems", add_items_factory)
    _patch(C, "insertItem", insert_item_factory)
    _patch(C, "insertItems", insert_items_factory)
    _patch(C, "setItemText", set_item_text_factory)
    _patch(C, "setItemData", set_item_data_factory)
    _patch(C, "itemText", item_text_factory)
    _patch(C, "currentText", current_text_factory)
    _patch(C, "findText", find_text_factory)
    _patch(C, "setEditText", set_edit_text_factory)
    _patch(C, "setCurrentText", set_current_text_factory)
    _patch(C, "setPlaceholderText", _translating(0))


# ── Qt hooks: tabs, headers, lists, forms, string models ───────────────────────────────────────────────


def _install_tabs() -> None:
    tabs = QtWidgets.QTabWidget
    o_widget = tabs.widget

    def remember_page(page, received, shown):
        if page is None:
            return
        if shown != received:
            _set_property(page, _TAB_PROP, [received, shown])
        elif _get_property(page, _TAB_PROP) is not None:
            _set_property(page, _TAB_PROP, None)

    def add_tab_factory(original, show):
        @wraps(original)
        def add_tab(self, page, *args, **kwargs):
            if _active:
                index = _first_str_index(args)
                if index is not None:
                    received = args[index]
                    shown = show.text(index + 1, received)
                    remember_page(page, received, shown)
                    return original(self, page, *_with(args, index, shown), **kwargs)
            return original(self, page, *args, **kwargs)

        return add_tab

    def insert_tab_factory(original, show):
        @wraps(original)
        def insert_tab(self, index, page, *args, **kwargs):
            if _active:
                position = _first_str_index(args)
                if position is not None:
                    received = args[position]
                    shown = show.text(position + 2, received)
                    remember_page(page, received, shown)
                    return original(self, index, page, *_with(args, position, shown), **kwargs)
            return original(self, index, page, *args, **kwargs)

        return insert_tab

    def set_tab_text_factory(original, show):
        @wraps(original)
        def set_tab_text(self, index, text):
            if _active and isinstance(text, str):
                shown = show.text(1, text)
                remember_page(o_widget(self, index), text, shown)
                return original(self, index, shown)
            return original(self, index, text)

        return set_tab_text

    def tab_text_factory(original, _show):
        @wraps(original)
        def tab_text(self, index):
            current = original(self, index)
            if _active and current:
                page = o_widget(self, index)
                if page is not None:
                    record = _get_property(page, _TAB_PROP)
                    if isinstance(record, list) and len(record) == 2 and current == record[1]:
                        return record[0]
            return current

        return tab_text

    _patch(tabs, "addTab", add_tab_factory)
    _patch(tabs, "insertTab", insert_tab_factory)
    _patch(tabs, "setTabText", set_tab_text_factory)
    _patch(tabs, "tabText", tab_text_factory)
    _patch(tabs, "setTabToolTip", _translating(1))
    bar = QtWidgets.QTabBar
    _patch(bar, "addTab", _translating())
    _patch(bar, "insertTab", _translating())
    _patch(bar, "setTabText", _translating(1))
    _patch(bar, "setTabToolTip", _translating(1))


def _install_headers() -> None:
    table = QtWidgets.QTableWidget
    o_set_item_data = QtWidgets.QTableWidgetItem.setData

    def header_factory(item_getter_name):
        item_getter = getattr(table, item_getter_name)

        def factory(original, show):
            @wraps(original)
            def set_labels(self, labels):
                if not _active:
                    return original(self, labels)
                received = list(labels)
                shown = show.texts(0, received)
                result = original(self, shown)
                with _quiet(self.model()):
                    for index, (text, display) in enumerate(zip(received, shown)):
                        if isinstance(text, str) and text != display:
                            item = item_getter(self, index)
                            if item is not None:
                                o_set_item_data(item, _ROLE, [text, display])
                return result

            return set_labels

        return factory

    _patch(table, "setHorizontalHeaderLabels", header_factory("horizontalHeaderItem"))
    _patch(table, "setVerticalHeaderLabels", header_factory("verticalHeaderItem"))
    _patch(QtWidgets.QTreeWidget, "setHeaderLabels", _translating())
    _patch(QtWidgets.QTreeWidget, "setHeaderLabel", _translating(0))
    for name in ("setHorizontalHeaderLabels", "setVerticalHeaderLabels"):
        _patch(QtGui.QStandardItemModel, name, _translating())


def _ko_list_item(text: str) -> QtWidgets.QListWidgetItem:
    """A QListWidgetItem for a text given to QListWidget.addItem(str): shown translated, caller's text read back."""
    item = QtWidgets.QListWidgetItem()
    shown = _display(text)
    _original(QtWidgets.QListWidgetItem, "setText")(item, shown)
    if shown != text:
        QtWidgets.QListWidgetItem.setData(item, _ROLE, [text, shown])
    return item


def _install_list_widgets() -> None:
    lists = QtWidgets.QListWidget

    def add_item_factory(original, _show):
        @wraps(original)
        def add_item(self, item, *args, **kwargs):
            if _active and isinstance(item, str):
                item = _ko_list_item(item)
            return original(self, item, *args, **kwargs)

        return add_item

    def insert_item_factory(original, _show):
        @wraps(original)
        def insert_item(self, row, item, *args, **kwargs):
            if _active and isinstance(item, str):
                item = _ko_list_item(item)
            return original(self, row, item, *args, **kwargs)

        return insert_item

    def add_items_factory(original, _show):
        @wraps(original)
        def add_items(self, labels):
            if not _active:
                return original(self, labels)
            for label in list(labels):
                lists.addItem(self, label)
            return None

        return add_items

    def insert_items_factory(original, _show):
        @wraps(original)
        def insert_items(self, row, labels):
            if not _active:
                return original(self, row, labels)
            for offset, label in enumerate(list(labels)):
                lists.insertItem(self, row + offset, label)
            return None

        return insert_items

    _patch(lists, "addItem", add_item_factory)
    _patch(lists, "insertItem", insert_item_factory)
    _patch(lists, "addItems", add_items_factory)
    _patch(lists, "insertItems", insert_items_factory)


def _ko_label(text: str, buddy: Any) -> QtWidgets.QLabel | None:
    """QFormLayout.addRow(str, field) builds its QLabel in C++; build it here when the text is translated."""
    shown = _display(text)
    if shown == text:
        return None
    label = QtWidgets.QLabel()
    _set_property(label, _PROP, [text, shown])
    _original(QtWidgets.QLabel, "setText")(label, shown)
    if isinstance(buddy, QtWidgets.QWidget):
        label.setBuddy(buddy)
    return label


def _install_form_layouts() -> None:
    form = QtWidgets.QFormLayout

    def add_row_factory(original, _show):
        @wraps(original)
        def add_row(self, *args, **kwargs):
            if _active and len(args) == 2 and isinstance(args[0], str) and args[0]:
                label = _ko_label(args[0], args[1])
                if label is not None:
                    return original(self, label, args[1], **kwargs)
            return original(self, *args, **kwargs)

        return add_row

    def insert_row_factory(original, _show):
        @wraps(original)
        def insert_row(self, row, *args, **kwargs):
            if _active and len(args) == 2 and isinstance(args[0], str) and args[0]:
                label = _ko_label(args[0], args[1])
                if label is not None:
                    return original(self, row, label, args[1], **kwargs)
            return original(self, row, *args, **kwargs)

        return insert_row

    _patch(form, "addRow", add_row_factory)
    _patch(form, "insertRow", insert_row_factory)


def _install_string_models() -> None:
    _patch(QtCore.QStringListModel, "setStringList", _translating())
    _patch(QtCore.QStringListModel, "__init__", _translating_ctor)
    _patch(QtWidgets.QCompleter, "__init__", _translating_ctor)


# ── Qt hooks: text editors ─────────────────────────────────────────────────────────────────────────────


def _plain_text_getter(original, _show):
    """toPlainText(): the received text while the document is unchanged; an edited document gives back every line
    still exactly as shown and, inside edited lines, every name KO substituted that is still unchanged (review R03,
    ``_map_back``); typed text stays as typed."""

    @wraps(original)
    def to_plain_text(self):
        current = original(self)
        if not _active:
            return current
        record = _record_of(self)
        if record is None:
            return current
        return _map_back(current, record[0], record[1])

    return to_plain_text


def _install_text_edits() -> None:
    # insertPlainText/insertHtml stay untouched: the log panel (Chinese by contract) and the identification
    # box's paste path (PlainTextOnlyTextEdit.insertFromMimeData) must keep the text exactly as given.
    for cls in (QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit):
        _patch(cls, "setPlainText", _field_setter)
        _patch(cls, "toPlainText", _plain_text_getter)
        _patch(cls, "setPlaceholderText", _translating(0))
    for name in ("setText", "setHtml", "setMarkdown", "append"):
        _patch(QtWidgets.QTextEdit, name, _translating(0, field=True))
    for name in ("appendPlainText", "appendHtml"):
        _patch(QtWidgets.QPlainTextEdit, name, _translating(0, field=True))


# ── Qt hooks: painting and font metrics ────────────────────────────────────────────────────────────────


def _install_painting() -> None:
    _patch(QtGui.QPainter, "drawText", _translating())
    # Python calls only: application styles are created in C++, so Qt's own label drawing never reaches this.
    for cls in (QtWidgets.QStyle, QtWidgets.QProxyStyle):
        if "drawItemText" in cls.__dict__:
            _patch(cls, "drawItemText", _translating())
    for cls in (QtGui.QFontMetrics, QtGui.QFontMetricsF):
        for name in ("boundingRect", "size", "tightBoundingRect"):
            if hasattr(cls, name):
                _patch(cls, name, _translating())
        _patch(cls, "elidedText", _elided_factory)
        _patch(cls, "horizontalAdvance", _advance_factory)


def _elided_factory(original, _show):
    """Elide the shown text; when it fits, hand back the caller's own text (every text surface translates it).

    Upstream's ElidedTextLabel/TextActionButton/_ButtonTextFilter compare the result with the full text to decide
    whether an automatic tooltip is needed: a translated-but-complete text must still compare equal.
    """

    @wraps(original)
    def elided_text(self, text, *args, **kwargs):
        if not _active or not isinstance(text, str) or not text:
            return original(self, text, *args, **kwargs)
        shown = _display(text)
        result = original(self, shown, *args, **kwargs)
        return text if result == shown else result

    return elided_text


def _advance_factory(original, _show):
    @wraps(original)
    def horizontal_advance(self, *args, **kwargs):
        # horizontalAdvance(text, len) counts characters of the given text: keep that call untouched.
        if _active and args and isinstance(args[0], str) and not (len(args) > 1 and isinstance(args[1], int)):
            args = (_display(args[0]), *args[1:])
        return original(self, *args, **kwargs)

    return horizontal_advance


# ── game-data targets ──────────────────────────────────────────────────────────────────────────────────


def _install_searchable_combo() -> str:
    """src/ui/common/widgets.py: a completion picked from the (translated) completer is a display text."""
    from src.ui.common import widgets

    cls = widgets.SearchableComboBox
    original = cls._set_current_by_text
    shown_item_text = _original(QtWidgets.QComboBox, "itemText")

    @wraps(original)
    def set_current_by_text(self, text):
        if original(self, text):
            return True
        if not _active or not isinstance(text, str) or not text:
            return False
        for index in range(self.count()):
            if shown_item_text(self, index) == text:
                self.setCurrentIndex(index)
                return True
        return False

    _originals[(cls, "_set_current_by_text")] = original
    cls._set_current_by_text = set_current_by_text
    return "ok"


def _wrap_model_data(cls: type) -> None:
    original = cls.data
    shown_roles = (int(QtCore.Qt.ItemDataRole.DisplayRole), _TOOLTIP_ROLE,
                   int(QtCore.Qt.ItemDataRole.AccessibleTextRole))

    @wraps(original)
    def data(self, index, role=QtCore.Qt.ItemDataRole.DisplayRole):
        value = original(self, index, role)
        if _active and isinstance(value, str) and value:
            try:
                role_value = int(role)
            except (TypeError, ValueError):
                return value
            if role_value in shown_roles:
                return _display(value)
        return value

    _originals[(cls, "data")] = original
    cls.data = data


def _install_models() -> str:
    """Python item models whose display/tooltip strings carry game names (cards.py and the cultivation history)."""
    from src.features.inventory.warehouse.display.cards import WarehouseInventoryModel

    _wrap_model_data(WarehouseInventoryModel)
    try:
        from src.features.toolbox.cultivation.history.history_materials import HistoryMaterialModel
    except ImportError as exc:
        return f"ok (HistoryMaterialModel skipped: {type(exc).__name__})"
    _wrap_model_data(HistoryMaterialModel)
    return "ok"


# The identification parser recognises these Chinese words; a Korean line must reach it in Chinese.
_MANUAL_KEYWORDS = ("卡带", "驱动", "套装", "主词条", "主属性", "副词条", "词条", "品质", "类型", "形状",  # ui-text: internal
                    "紫", "蓝", "金")  # ui-text: internal
_MANUAL_PATTERNS: dict[tuple[str, ...], tuple[re.Pattern[str] | None, dict[str, str]]] = {}
_MANUAL_SEPARATOR = re.compile(r"\s*([:：=])\s*")


def _manual_text_to_chinese(text: str, names: Any) -> str:
    """Korean display names of the given Chinese names back to Chinese, in lines that contain Hangul only."""
    key = tuple(n for n in names if isinstance(n, str) and n)
    cached = _MANUAL_PATTERNS.get(key)
    if cached is None:
        back: dict[str, str] = {}
        for name in key:
            shown = tr(name)
            if shown != name and _HANGUL.search(shown) is not None:
                back.setdefault(shown, name)
        parts = []
        for shown in sorted(back, key=lambda s: (-len(s), s)):
            escaped = re.escape(shown)
            # A one-syllable form ("금", "청") must stand alone, never inside a longer Korean word.
            parts.append(f"(?<![가-힣]){escaped}(?![가-힣])" if len(shown) == 1 else escaped)
        cached = (re.compile("|".join(parts)) if parts else None, back)
        if len(_MANUAL_PATTERNS) > 64:
            _MANUAL_PATTERNS.clear()
        _MANUAL_PATTERNS[key] = cached
    pattern, back = cached
    lines = []
    for line in text.split("\n"):
        if _HANGUL.search(line) is not None:
            if pattern is not None:
                line = pattern.sub(lambda m: back[m.group(0)], line)
            # Typed Korean lines read "세트: 이름"; the parser splits tokens on whitespace, so "key:value" it is.
            line = _MANUAL_SEPARATOR.sub(r"\1", line)
        lines.append(line)
    return "\n".join(lines)


def _install_identification_manual() -> str:
    """The manual identification box shows Korean; its parser keeps receiving Chinese stat/suit names."""
    from src.features.identification.manual_parsing import IdentificationManualParsingMixin as mixin

    o_apply = mixin._apply_identify_manual_fields
    o_parse = mixin._parse_manual_stats

    @wraps(o_apply)
    def apply_fields(self, text):
        if _active and isinstance(text, str) and _HANGUL.search(text) is not None:
            names = [*_MANUAL_KEYWORDS, *(getattr(self, "all_set_names", None) or ())]
            try:
                names.extend(self._get_tape_main_stats_pool() or ())
            except Exception:  # the pool is optional for the keyword pass
                pass
            text = _manual_text_to_chinese(text, names)
        return o_apply(self, text)

    @wraps(o_parse)
    def parse_stats(self, text, *args, **kwargs):
        if _active and isinstance(text, str) and _HANGUL.search(text) is not None:
            catalog = kwargs.get("stat_catalog")
            names = list(_MANUAL_KEYWORDS)
            if catalog is not None:
                names.extend(getattr(catalog, "gold_base_values", None) or ())
                names.extend(getattr(catalog, "stat_alias_mapping", None) or ())
            text = _manual_text_to_chinese(text, names)
        return o_parse(self, text, *args, **kwargs)

    _originals[(mixin, "_apply_identify_manual_fields")] = o_apply
    _originals[(mixin, "_parse_manual_stats")] = o_parse
    mixin._apply_identify_manual_fields = apply_fields
    mixin._parse_manual_stats = parse_stats
    return "ok"


# Static-DB description/title columns (description_zh, short_description_zh, value_description_zh, title_zh ...).
_DESC_COLUMN = re.compile(r"(?:^|_)(?:description|title)(?:_zh)?$")
# Combat effect definitions/constants feed battle-report buff inference (scope from the Chinese wording, labels
# stored with analyses) and the mechanics family grouping: rows read FROM them keep the Chinese text.
_DESC_SKIP_SQL = re.compile(r"\bFROM\s+combat_effect_(?:definition|constant)\b", re.IGNORECASE)
_desc_columns_cache: dict[tuple[str, tuple[str, ...]], tuple[str, ...]] = {}


def _desc_columns(sql: str, row: dict) -> tuple[str, ...]:
    key = (sql, tuple(row))
    cached = _desc_columns_cache.get(key)
    if cached is None:
        if not isinstance(sql, str) or _DESC_SKIP_SQL.search(sql) is not None:
            cached = ()
        else:
            cached = tuple(column for column in row if isinstance(column, str) and _DESC_COLUMN.search(column))
        if len(_desc_columns_cache) > 4096:
            _desc_columns_cache.clear()
        _desc_columns_cache[key] = cached
    return cached


def _wrap_rows(cls: type) -> None:
    original = cls.__dict__["_rows"]

    @wraps(original)
    def _rows(self, sql, parameters=()):
        rows = original(self, sql, parameters)
        if _active and rows and _tables is not None and _tables.desc:
            first = rows[0]
            if isinstance(first, dict):
                columns = _desc_columns(sql, first)
                if columns:
                    table = _tables.desc
                    for row in rows:
                        for column in columns:
                            value = row.get(column)
                            if isinstance(value, str) and value:
                                hit = _desc_lookup(table, value)
                                if hit is not None:
                                    row[column] = hit
        return rows

    _originals[(cls, "_rows")] = original
    _wrappers[(cls, "_rows")] = _rows
    cls._rows = _rows


def _install_static_dao() -> str:
    """DESC at the DAO boundary: StaticGameDataDao._rows (game DB and role catalog DB share this reader)."""
    from src.storage.sqlite.static_game_data_dao import StaticGameDataDao

    _wrap_rows(StaticGameDataDao)
    try:
        # Only used by tools/game_data (not frozen into the 2.4.0 exe); hooked when present.
        from src.storage.sqlite.static_game_data_build_dao import StaticGameDataBuildDao
    except ImportError:
        return "ok (StaticGameDataBuildDao not frozen in this build)"
    _wrap_rows(StaticGameDataBuildDao)
    return "ok"


def _install_diagnostic_report() -> str:
    """The nte-core diagnostic report (a QPlainTextEdit) is internal diagnostics: shown exactly as produced."""
    from src.ui.controllers.environment_controller import EnvironmentControllerMixin as mixin

    original = mixin._show_nte_core_diagnostic_report

    @wraps(original)
    def show_report(self, report, *args, **kwargs):
        with _shown_raw(report):
            return original(self, report, *args, **kwargs)

    _originals[(mixin, "_show_nte_core_diagnostic_report")] = original
    mixin._show_nte_core_diagnostic_report = show_report
    return "ok"


# ── projection guard ───────────────────────────────────────────────────────────────────────────────────


def _whole_game_text(value: Any, literal_lines: Any) -> bool:
    """A complete game-data string KO shows as a whole (a TERMS key, or a DESC text) that is not a registered
    catalog line itself (registered lines keep upstream's whole-line projection).  A kept-Chinese name (identity
    TERMS key: Exe 1074 texts, names with no Korean source; decisions D-src/D-desc) counts too, so no catalog
    template can half-translate it."""
    tables = _tables
    if tables is None or not isinstance(value, str) or not value or value in literal_lines:
        return False
    stripped = value.strip()
    if not stripped or stripped in literal_lines:
        return False
    if stripped in tables.terms:
        return True
    return _desc_lookup(tables.desc, value) is not None


def _ko_text_lines() -> tuple[tuple[str, re.Pattern[str], str], ...]:
    """KO's own parameterised texts (src.i18n_ko_texts, e.g. the game-folder protection lines) as
    (first literal, whole-line pattern of the Chinese template, Korean template)."""
    from src import i18n_ko_texts

    lines = []
    for chinese, korean in i18n_ko_texts.TEXTS.values():
        parts = list(Formatter().parse(chinese))
        fields = [field for _literal, field, _spec, _conversion in parts if field]
        if not fields or len(set(fields)) != len(fields) or "\n" in chinese:
            continue
        pattern = "".join(re.escape(literal) + (f"(?P<{field}>.+?)" if field else "")
                          for literal, field, _spec, _conversion in parts)
        lines.append((parts[0][0], re.compile(pattern + r"\Z"), korean))
    return tuple(lines)


def _adjacent_runs(parts: Any) -> tuple[tuple[str, ...], ...]:
    """Runs of two or more placeholders with no literal text between them (``{value_2}{option_suffix}``)."""
    runs: list[tuple[str, ...]] = []
    run: list[str] = []
    for literal, field, _spec, _conversion in parts:
        if literal or field is None:
            if len(run) > 1:
                runs.append(tuple(run))
            run = []
        if field is not None:
            run.append(field)
    if len(run) > 1:
        runs.append(tuple(run))
    return tuple(runs)


def _splits_cjk_word(text: str, run: tuple[str, ...], match: re.Match[str]) -> bool:
    """True when a boundary between two adjacent placeholders of ``run`` falls between two CJK characters."""
    for left in run[:-1]:
        at = match.end(left)
        if 0 < at < len(text) and _CJK.match(text, at - 1) is not None and _CJK.match(text, at) is not None:
            return True
    return False


def _kept_together(template: str, run: tuple[str, ...]) -> bool:
    """The translated template keeps the placeholders of ``run`` adjacent and in the same order."""
    try:
        fields = [(literal, field) for literal, field, _spec, _conversion in Formatter().parse(template)
                  if field is not None]
    except ValueError:
        return False
    for start in range(len(fields) - len(run) + 1):
        if (all(fields[start + k][1] == run[k] for k in range(len(run)))
                and not any(fields[start + k][0] for k in range(1, len(run)))):
            return True
    return False


def _part_bounds(parts: Any, match: re.Match[str]) -> list[int]:
    """Positions in the matched text where two parts of the template meet (literal/placeholder edges)."""
    bounds: list[int] = []
    position = 0
    for literal, field, _spec, _conversion in parts:
        if literal:
            bounds += [position, position + len(literal)]
            position += len(literal)
        if field is not None:
            start, end = match.span(field)
            bounds += [start, end]
            position = end
    return bounds


def _term_spans(text: str) -> list[tuple[int, int]]:
    """Spans of the multi-character game terms the KO term pass would find in ``text``."""
    tables = _tables
    if tables is None:
        return []
    spans = _scan_spans(text, tables.scan, tables.first)
    for regex in (tables.loose, tables.strict):
        if regex is None:
            continue
        for match in regex.finditer(text):
            start, end = match.span()
            if end - start > 1 and not any(s < end and start < e for s, e in spans):
                spans.append((start, end))
    return spans


def _cut_terms(text: str, spans: list[tuple[int, int]], bounds: list[int]) -> set[str]:
    """The game terms of ``text`` (``spans`` from ``_term_spans``) that a part edge in ``bounds`` falls inside."""
    return {text[start:end] for start, end in spans if any(start < bound < end for bound in bounds)}


def _literal_spans(parts: Any, match: re.Match[str]) -> list[tuple[int, int]]:
    """(start, end) in the matched text of every non-empty literal part of the template."""
    spans: list[tuple[int, int]] = []
    position = 0
    for literal, field, _spec, _conversion in parts:
        if literal:
            spans.append((position, position + len(literal)))
            position += len(literal)
        if field is not None:
            position = match.end(field)
    return spans


def _stolen_terms(text: str, spans: list[tuple[int, int]], parts: Any, match: re.Match[str]) -> set[str]:
    """The game terms of ``text`` that strictly contain a literal part of the template: the template would take that
    part of a game name for its own text (``{damage_type}提升`` on ``…伤害提升``).  A term that only overlaps a literal
    (``传说`` in ``前传说明`` against ``{module}说明``) is the term scanner's guess across a word edge, not a name the
    template cuts: there the template's own split is kept."""
    literals = _literal_spans(parts, match)
    return {text[start:end] for start, end in spans
            if any(start <= low and high <= end and end - start > high - low for low, high in literals)}


def _inline_korean(term: str) -> str:
    """The Korean the term pass writes for the game term ``term`` inside a longer line: its TERMS value.  tr() of the
    exact text looks DESC up first, which may hold another wording for a skill level-hint label (fix round 5,
    coordinator ruling J02b: the label 暴击伤害提升 reads 치명 피해 증가, the TERMS name 치명 피해 상승 stays for every
    other path; integration fix, so that rule 4 still sees '{damage_type}提升' cut 森林萤火之心：暴击伤害提升)."""
    tables = _tables
    korean = tables.terms.get(term) if tables is not None else None
    return korean if korean is not None else tr(term)


def _lost_terms(left: str, shown: str, cut: set[str]) -> list[str]:
    """The ``cut`` game terms whose Korean ``shown`` (a template's rendering, then the term pass) shows fewer times
    than ``left`` (the term pass alone) does: the template broke these names.  A term's Korean is the one the term
    pass writes inside a line (``_inline_korean``)."""
    return [term for term in cut if shown.count(_inline_korean(term)) < left.count(_inline_korean(term))]


def _rule4_choice(broken: str, kept_text: bool, alternative: str) -> str:
    """Rule 4: upstream's choice ``broken`` (rendered) breaks a game name; ``alternative`` is the next template that
    fits, or the line left as it is.  The alternative is shown unless it leaves more Chinese than upstream's choice
    does, so a template is never passed over for a worse line; a broken kept-Chinese text (identity key, decisions
    D-src/D-desc: never half-translated) always takes the alternative."""
    if kept_text or len(_CJK.findall(tr(alternative))) <= len(_CJK.findall(tr(broken))):
        return alternative
    return broken


def _placeholder_led(parts: Any) -> bool:
    """The template starts with a placeholder (``{damage_type}提升``): its lazy leading group absorbs any prefix, so
    it matches every line that ends in its literal text, whatever built that line."""
    return bool(parts) and not parts[0][0] and parts[0][1] is not None


# Rule 5 (review round 3, V3-M02): a line listing names joined with '、'.  The battle report joins the buff names of a
# projected modifier, analysis-rule names that are a registered catalog line (or a line a registered template
# renders) only on their own: upstream cannot project the joined line, and 'Buff：{names}' is not even compiled (fewer
# than two CJK characters of literal text), so the term pass alone showed '폭식의 연회: 队友공격력'.  (catalog key,
# placeholder) of the lines that put such a list after a short prefix: topple._buff_terms renders 'Buff：{names}'
# (the ko-KR pack leaves it to the Chinese base), the hit explanation's sources line is '  来源：{sources}' ('  출처:
# {sources}' in the ko-KR pack); replay.support builds f"Buff：{names}" without a catalog.
_NAME_LIST_SOURCES = (("battle_report.topple.source.buff", "names"),
                      ("battle_report.hit_explanation.projection.line", "sources"))
_NAME_LIST_PREFIXES = ("Buff：",)  # replay.support.replay_source_terms: f"Buff：{names}"
_NAME_SEPARATOR = "、"
_NAME_LIST_JOIN = _PUNCT[_NAME_SEPARATOR]  # ', ': what _normalise_punct shows for '、'
_NAME_LIST_MAX_SEGMENTS = 24
_NAME_LIST_MAX_LENGTH = 2048
_NAME_MIN_CJK = 2  # as upstream's _MIN_TEMPLATE_CJK: a shorter catalog line ('普') is no name of a list
# Rule 6 (fix round 5, CS): a line of parts joined with ' · '.  The battle editor's change summary
# (features/battle_report/marginal/page.py, _refresh_change_summary) joins character_level_summary's 'Lv.80（突破前）',
# the catalog's 'Lv.3 각성', the hard-coded '好感10' / '未启用好感10' (registered lines of their own), fork_level_summary
# called without the catalog ('弧盘 Lv.60（突破未知）/精1': its own template '弧盘 Lv.{level}{suffix}/精{refinement}'),
# '技能 10/10/10' (the template '技能 {skill_id}') and the catalog's '콘솔 1/드라이브 2', and may append the registered
# suffix line ' · 配置已变化，待重算'.  No catalog line or template matches the joined line, so upstream leaves it as it
# is, and the term pass alone showed 好感10, 精1 and 技能 in Chinese.
_PART_JOIN = " · "
_JOINED_MAX_PARTS = 24
_JOINED_MAX_LENGTH = 2048
_UPSTREAM_HITS_MAX = 16384  # remembered upstream template choices (one compiled template list)
# Fix round 6 (K04): a part that is a registered line ending in whitespace followed only by a number ('精炼 1', the
# share image's fork line: equipment.share.fork.refinement '精炼 ' + the refinement level).
_NUMBER_TAIL = re.compile(r"[0-9]+(?:[.,][0-9]+)*\Z")


def _spans_separator(match: re.Match[str]) -> bool:
    """Fix round 6 (K02): upstream's whole-line template match ``match`` (of the stripped line ``match.string``)
    swallows one of the line's `` · `` separators: a captured value takes a character of it.  A template starting
    with a placeholder takes whole parts into its value (``{value}属性伤害`` on ``倾陷伤害 · 被动伤害 · 光属性伤害``), a
    template starting with literal text a value holding `` · `` (``正在{title}…`` on ``正在… · …``) or cutting into
    one (``目标 {index} · {value}`` on ``目标 · 放到第 3 位 · …``: the literal takes the separator's space, the value
    starts with its '·').  Such a line is split into parts by rule 6, never left to the template; the template's
    own `` · `` (its literal between two values) is no separator it swallows."""
    text = match.string
    if _PART_JOIN not in text:
        return False
    # A separator overlapping the value [start, end) lies wholly inside [start - 2, end + 2): one find per value.
    reach = len(_PART_JOIN) - 1
    for start, end in match.regs[1:]:
        if start < end and text.find(_PART_JOIN, max(0, start - reach), end + reach) != -1:
            return True
    return False


def _relaxed_pattern(fields: Any) -> str:
    """Fix round 6 (K01): a template's whole-line pattern as upstream compiles it (``_compile_templates``), except that
    a placeholder directly following another placeholder may be empty (``{level}{suffix}``: upstream's ``(.+?)``
    cannot give ``弧盘 Lv.{level}{suffix}/精{refinement}`` a one-digit level and the empty suffix fork_level_summary
    writes below a breakthrough level)."""
    pattern = ""
    after_field = False
    for literal, field, _spec, _conversion in fields:
        pattern += re.escape(literal)
        if field is None:
            continue
        pattern += f"(?P<{field}>.*?)" if after_field and not literal else f"(?P<{field}>.+?)"
        after_field = True
    return pattern + r"\Z"


def _split_prefix(prefix: str) -> tuple[str, str, str]:
    """(prefix, label, colon) of a list prefix: ``Buff：`` → ``("Buff：", "Buff", "：")``."""
    colon = prefix[-1] if prefix[-1:] in ("：", ":") else ""
    return prefix, prefix[: len(prefix) - len(colon)].rstrip(), colon


def _list_prefix(message: Any, field: str) -> tuple[str, str, str] | None:
    """The prefix of the line of ``message`` that ends with the placeholder ``{field}`` (the literal text before it,
    outer whitespace stripped: ``Buff：``, ``来源：``, ``출처:``), split by ``_split_prefix``; None without one."""
    if not isinstance(message, str):
        return None
    marker = "{" + field + "}"
    for line in message.split("\n"):
        before, found, after = line.partition(marker)
        if found and not after.strip() and before.strip() and "{" not in before and "}" not in before:
            return _split_prefix(before.strip())
    return None


def _shown_prefix(label: str, colon: str, gap: str) -> str:
    """A list prefix as the term pass shows it in a translated line (``Buff：`` → ``Buff: ``)."""
    if colon in _PUNCT:
        return label + _PUNCT[colon].rstrip() + (gap or " ")
    return label + colon + gap


def _literal_bounded(parts: Any) -> bool:
    """The template starts and ends with literal text, so a match is anchored on its own words at both ends (an
    analysis-rule name such as ``休息日：日蚀持续 {duration} 秒、…（…）``)."""
    return bool(parts) and bool(parts[0][0]) and parts[-1][1] is None and bool(parts[-1][0])


def _name_groups(segments: list[str], is_name: Callable[[str], bool],
                 several: bool = False) -> list[tuple[int, int]] | None:
    """Split ``segments`` (a line split on '、') into consecutive groups that are each a name (``is_name`` of the
    group joined with '、' again, stripped), as (start, end) segment ranges; the longest group is tried first, so a
    name that contains '、' itself stays whole.  ``several``: at least two groups.  None when no such split exists."""
    count = len(segments)
    failed: set[int] = set()

    def solve(start: int) -> list[tuple[int, int]] | None:
        if start == count:
            return []
        if start in failed:
            return None
        for end in range(count - 1 if several and not start else count, start, -1):
            if is_name(_NAME_SEPARATOR.join(segments[start:end]).strip()):
                tail = solve(end)
                if tail is not None:
                    return [(start, end), *tail]
        failed.add(start)
        return None

    return solve(0)


def _install_projection_guard() -> str:
    """KO overlay: rules on upstream's projection, every projected value, line and template variable passing
    through its ``_project_cached`` (ko-KR only; a zh-CN run never installs this, decision D-zh).

    1. A whole game-data string is never cut by a catalog template.  ``set_display_catalog(excluded=...)`` only drops
       catalog entries whose own text is a game name; a template such as ``{damage_type}提升`` still matches the game
       name ``敌方光抗性提升`` (or a Chinese DESC text of the battle-analysis payload) and leaves ``敌方光抗性 증가`` for
       the KO term pass, which can then no longer translate it as a whole.  Such a string is returned unchanged, so
       the inner KO wrapper shows its Korean form and reads back the Chinese; registered catalog lines still project.
    2. A line matching one of KO's own Chinese templates (src.i18n_ko_texts; the game-folder protection lines are
       built in Chinese in the service layer, outside any catalog) is shown with its Korean template, the parameter
       values kept as given.
    3. Two adjacent placeholders never split a Chinese word (integration TODO 'A通').  Upstream's lazy matcher gives
       the first of two adjacent placeholders one character, e.g. ``争锋赏宴 · {value} · {value_2}{option_suffix}``
       turns ``普通 积分倍率x2`` into ``value_2='普'`` and the one-character catalog line ``普`` projects it to ``A``.
       When such a boundary falls between two CJK characters, those placeholders keep their text unprojected (their
       concatenation is the original text, translated as a whole by the KO term pass); the other placeholders
       project as upstream does.  If the translated template separates them, the line is left unprojected.
    4. A line is never cut through a game term by a template that does not fit it (review R01, round 2 N02).  A
       catalog template whose text starts with a placeholder matches any line ending in its literal:
       ``{damage_type}提升`` matches ``스킬 · 敌方光抗性提升`` (upstream's own ElidedTextLabel/TextActionButton/
       plain_tooltip project and then set the text again, and directly rendered Korean catalog lines carry Chinese
       game names), and just as well the Hangul-free lines ``Buff：伤害提升`` (``battle_report.topple.source.buff``,
       which the pack leaves to the Chinese base) or ``暴击率提升、伤害提升`` (buff names joined by the battle
       report).  A template breaks a line with Hangul (already projected, or a user's Hangul value) when one of its
       part edges falls inside a game term (``_cut_terms``, as in round 1).  It breaks a Chinese line when it starts
       with a placeholder, one of its literal parts lies inside a game term (``_stolen_terms``) and its rendering
       shows that term's Korean fewer times than the term pass alone (``_lost_terms``).  Then upstream's next
       matching templates are tried with the same check; the first that fits, else the line left as it is for the KO
       term pass (which translates the term whole), is shown instead, unless it leaves more Chinese than upstream's
       choice (``_rule4_choice``; a broken kept-Chinese text is always replaced).  Chinese lines carrying user-typed
       Hangul still project when the template fits them.
    5. A list of names joined with ``、`` is shown name by name (review round 3, V3-M02; checked after rules 1 and 2,
       before rules 3 and 4).  The battle report joins analysis-rule names that are a registered catalog line only
       on their own (``Buff：`` + ``、``.join(names) in ``topple._buff_terms`` and ``replay.support``, the hit
       explanation's ``来源：`` line, the plain joined labels), which upstream cannot project.  When the line, after
       an optional known short prefix (``_NAME_LIST_SOURCES``/``_NAME_LIST_PREFIXES``: ``Buff：``, ``来源：`` and the
       active catalog's form ``출처:``), splits on ``、`` into names that are each a TERMS key or a registered
       catalog line (a literal line, or a line that a template with literal text at both ends renders whole, no
       placeholder taking a ``、``; at least two CJK characters), every name is projected on its own through this
       guard and the names are joined with ``, `` (what ``_normalise_punct`` shows for ``、``); the prefix's label is
       projected too and its colon shown as the term pass shows it (``Buff: ``).  A name (or label) whose projection
       the term pass shows no differently than the received text (a TERMS name, or a registered line with the same
       Korean such as ``伤害提升``) stays as received.  Without a prefix two or more names are needed (one name alone
       is upstream's whole-line match).  A name containing ``、`` itself (a rendered rule template) stays whole: the
       longest group is tried first (``_name_groups``).  The line is left alone when a part is no such name (an
       ordinary sentence), when a game term found in the line holds one of the separators, or when the projection
       adds nothing to any name or label (TERMS names only: the term pass shows them as before).  Template variables
       pass through this guard too, so a list inside a template (``赛季 Buff：{names}``) is shown name by name; the
       renderings rule 4 checks project their variables without rule 5 (``project_plain``), so a value a template
       cut out of a line (``Buff：伤害`` of ``Buff：伤害提升``) never rebuilds the cut name's Korean and rule 4 decides
       as before.
    6. A line of parts joined with `` · `` that no registered line and no template matches whole is shown part by part
       (fix round 5, CS; checked after rule 5, only where upstream would leave the line as it is), and so is a line
       whose only whole-line template swallows a separator (fix round 6, K02, ``_spans_separator``: a value of the
       template takes a character of a `` · ``, as ``{value}属性伤害`` on render_battle_event_type's ``倾陷伤害 · 被动伤害
       · 光属性伤害`` or ``正在{title}…`` on ``正在… · …``); such a line is never left to that template, which renders
       a line that projects differently a second time.  The battle editor's change summary joins ``Lv.80（突破前）``,
       ``好感10``, ``弧盘 Lv.60（突破未知）/精1``, ``技能 10/10/10`` ... with `` · `` (``_PART_JOIN``).  A part (at least two
       CJK characters, as rule 5's names) is projected on its own through this guard only when upstream's projection
       would project it as a whole line: it is a registered catalog line, or upstream's first matching template for
       it starts with literal text (``技能 {skill_id}``; a template starting with a placeholder matches any part ending
       in its literal, so it is never used here) and its rendering adds something to the term pass; a part after a
       `` · `` whose separator-led form is a registered suffix line (`` · 配置已变化，待重算``) shows that line's Korean
       after the separator.  Fix round 6: a part that is a registered line ending in whitespace followed only by a
       number shows that line's Korean and the number (K04: the share image's ``精炼 1``, equipment.share.fork.
       refinement ``精炼 `` + the level, as ``재련 1``); a part no template matches usefully may match the first
       literal-led template ahead of upstream's choice whose placeholder directly following another placeholder is
       empty (K01, ``relaxed_part``: ``弧盘 Lv.5/精1`` is ``弧盘 Lv.{level}{suffix}/精{refinement}`` with a one-digit
       level and no suffix, which upstream's ``(.+?)`` cannot give, so it chose ``弧盘 {name}``).  Every other part (a
       term-pass part such as ``Lv.80（突破前）``, a name, a sentence fragment, a part that is no exact match) stays
       exactly as received for the term pass, as do the parts whose projection the term pass shows no differently (a
       part is projected through this guard, so a whole game text stays whole by rule 1).  The line is left alone
       when no part changes, and when a game term found in the line holds a separator (as rule 5); a line whose
       template swallows a separator is then returned as received.  Each part is projected once, inside upstream's
       single projection of the line (upstream's wrapper stays the outer one, the KO setter adds the term pass only);
       the result projects to itself again (asserted over every render_battle_event_type line, every registered and
       template line holding `` · `` and 6000 synthetic lines).  Like rule 5, rule 6 is not used by
       ``project_plain``; rules 3 and 4 never leave a joined line to a template swallowing a separator either.

    A line the rules look at and leave to upstream's choice is rendered here exactly as upstream's _match_template
    renders it (same template, variables projected through this guard, the active catalog), so upstream does not
    match it a second time.
    """
    from src.domain.localization.catalog import CatalogError
    from src.integrations.preferences.locale_files import bundled_text_catalog
    from src.ui.common import display_projection as projection

    cached = getattr(projection, "_project_cached", None)
    if (not callable(cached) or not callable(getattr(cached, "cache_clear", None))
            or not isinstance(getattr(projection, "_templates", None), list)
            or not isinstance(getattr(projection, "_keys", None), dict)):
        return "skipped: upstream projection internals changed"
    try:
        ko_lines = _ko_text_lines()
    except Exception as exc:  # the KO text module is optional for rule 1
        ko_lines = ()
        _logger().warning(f"韩语显示层：韩语补丁自有文本表不可用（{type(exc).__name__}），保护提示保持中文")

    state: dict[str, Any] = {"source": None, "parts": {}, "runs": {}, "adjacent": (), "by_first": {},
                             "led": frozenset(), "prefixes": (), "bounded": {}, "positions": {}, "relaxed": (),
                             "hits": {}}

    def template_info() -> dict[str, Any]:
        """Template parts per key of upstream's compiled list, rebuilt whenever set_display_catalog() compiles (with
        rule 5's list prefixes of the base and the active catalog)."""
        source = projection._templates
        if state["source"] is not source:
            base = bundled_text_catalog()
            prefixes = {_split_prefix(prefix) for prefix in _NAME_LIST_PREFIXES}
            for messages in (base.messages, getattr(projection._active, "messages", None) or {}):
                for list_key, field in _NAME_LIST_SOURCES:
                    found = _list_prefix(messages.get(list_key), field)
                    if found is not None:
                        prefixes.add(found)
            parts, runs, adjacent, by_first, led, bounded = {}, {}, [], {}, set(), {}
            positions, relaxed = {}, []
            for position, (key, regex, chunk, _length) in enumerate(source):
                # Upstream skips a template whose longest literal chunk is not in the text: index by its first
                # character so a lookup only tries templates that can pass that check, in upstream's order.
                by_first.setdefault(chunk[:1] if chunk else "", []).append(position)
                positions.setdefault(key, position)
                try:
                    fields = tuple(Formatter().parse(base.messages[key]))
                except (KeyError, ValueError):
                    continue
                names = [field for _literal, field, _spec, _conversion in fields if field is not None]
                if len(names) != len(set(names)):
                    continue  # a repeated placeholder is a backreference: left to upstream
                parts[key] = fields
                if _placeholder_led(fields):
                    led.add(key)
                elif _literal_bounded(fields):  # rule 5: the words a name such a template renders starts/ends with
                    bounded.setdefault(fields[0][0][0], set()).add((fields[0][0], fields[-1][0]))
                key_runs = _adjacent_runs(fields)
                if key_runs:
                    runs[key] = key_runs
                    adjacent.append((regex, chunk))
                    if key not in led:  # rule 6 (K01): a literal-led template whose follower may be empty
                        relaxed.append((position, key, re.compile(_relaxed_pattern(fields)), chunk))
            state.update(source=source, parts=parts, runs=runs, adjacent=tuple(adjacent), by_first=by_first,
                         led=frozenset(led), prefixes=tuple(sorted(prefixes, key=lambda row: (-len(row[0]), row))),
                         bounded={char: tuple(sorted(ends)) for char, ends in bounded.items()},
                         positions=positions, relaxed=tuple(relaxed), hits={})
        return state

    def upstream_templates(text: str) -> Iterator[tuple[str, re.Match[str]]]:
        """(key, match) of every template upstream's _match_template would try for ``text``, in its order: those whose
        chunk is in the text and whose pattern matches (the same checks, fewer candidates).  Upstream uses the first."""
        info = template_info()
        source, by_first = info["source"], info["by_first"]
        candidates = set(by_first.get("", ()))
        for char in set(text):
            bucket = by_first.get(char)
            if bucket:
                candidates.update(bucket)
        for position in sorted(candidates):
            key, regex, chunk, _length = source[position]
            if chunk and chunk not in text:
                continue
            match = regex.match(text)
            if match is not None:
                yield key, match

    def upstream_template(text: str):
        """(key, match) of the template upstream's _match_template uses for ``text``, or None.  Remembered per text
        for the compiled list (rules 3-6 ask for the same line and part more than once)."""
        hits = template_info()["hits"]
        hit = hits.get(text, hits)
        if hit is hits:
            if len(hits) >= _UPSTREAM_HITS_MAX:
                hits.clear()
            hit = hits[text] = next(upstream_templates(text), None)
        return hit

    def split_runs(key: str, stripped: str, match: re.Match[str]) -> list[tuple[str, ...]]:
        """Rule 3: the runs of adjacent placeholders of ``key`` whose lazy boundary splits a Chinese word."""
        return [run for run in template_info()["runs"].get(key, ()) if _splits_cjk_word(stripped, run, match)]

    def render(key: str, match: re.Match[str], value: str, stripped: str, split: list[tuple[str, ...]],
               lists: bool = True) -> str:
        """``value`` through template ``key`` as upstream's _match_template renders it (each variable projected, the
        current catalog's translation), with rule 3 applied to the ``split`` runs.  ``lists=False`` projects the
        variables without rule 5 (``project_plain``), for rule 4's check of a template."""
        catalog = projection._active
        if catalog is None:
            return value
        if split and not all(_kept_together(catalog.messages.get(key, ""), run) for run in split):
            return value  # rule 3, translated template reorders the placeholders: left unprojected
        keep = {field for run in split for field in run}
        project = projection._project_cached if lists else project_plain
        values = {field: text if field in keep or not text else project(text)
                  for field, text in match.groupdict().items()}
        try:
            rendered = catalog.render(key, **values)
        except CatalogError:
            return value  # upstream leaves the line as it is
        return value.replace(stripped, rendered, 1) if stripped != value else rendered

    def template_rules(value: str, render_upstream: bool = False) -> str | None:
        """Rules 3 and 4: the text to show for ``value``, or None to leave it to upstream's projection.

        With ``render_upstream`` a line these rules looked at and left to upstream's choice is rendered here (as
        upstream renders it) instead of None, and a line no template matches is returned as it is.  A line of parts
        joined with `` · `` is never left to a template that swallows its separators (fix round 6, K02,
        ``_spans_separator``): when upstream's own choice does, the line is returned as it is (rule 6 shows it part
        by part before these rules are asked; ``project_plain`` has no rule 6), and such a template is never the
        alternative rule 4 picks."""
        if "\n" in value or value in projection._keys:
            return None
        stripped = value.strip()
        if not stripped or (stripped != value and stripped in projection._keys) or _CJK.search(stripped) is None:
            return None
        joined = _PART_JOIN in stripped
        if joined:
            first = upstream_template(stripped)
            if first is not None and _spans_separator(first[1]):
                return value
        info = template_info()
        hangul = _HANGUL.search(stripped) is not None
        spans = _term_spans(stripped)
        # A Chinese line without a game term can only meet rule 3 (adjacent placeholders).
        if not hangul and not spans and not any((not chunk or chunk in stripped) and regex.match(stripped) is not None
                                                for regex, chunk in info["adjacent"]):
            return None
        left = None
        broken = None  # rule 4: upstream's own choice when it breaks a game name, (rendering, kept text broken)
        alternative = value  # the next template that fits, else the line as it is (the KO term pass shows it)
        for key, match in upstream_templates(stripped):
            if joined and _spans_separator(match):
                continue  # K02: an alternative swallowing the separators (upstream's own choice was checked above)
            parts = info["parts"].get(key)
            if parts is None:  # a repeated placeholder (backreference): rendered by upstream, as it always was
                if broken is None:
                    return None
                break
            split = split_runs(key, stripped, match)
            shown = None
            # Rule 4 on a Hangul line, on a template that starts with a placeholder, and on every template tried
            # after upstream's own choice broke a game name.  Its renderings project the variables without rule 5:
            # a value cut out of a line is no list of its own ('Buff：伤害' of 'Buff：伤害提升' must not rebuild the
            # name's Korean from 伤害 = 피해 and let '{damage_type}提升' cut it), so rule 4 decides as before.
            if spans and (hangul or broken is not None or key in info["led"]):
                if hangul:  # already projected (or a user's Hangul value): any cut term breaks the line (R01)
                    lost = list(_cut_terms(stripped, spans, _part_bounds(parts, match)))
                    if lost:
                        shown = render(key, match, value, stripped, split, lists=False)
                else:  # a Chinese line: a literal inside a term, and the rendering loses the term's Korean
                    lost = []
                    cut = _stolen_terms(stripped, spans, parts, match)
                    if cut:
                        shown = render(key, match, value, stripped, split, lists=False)
                        if left is None:
                            left = tr(value)
                        lost = _lost_terms(left, tr(shown), cut)
                if lost:
                    if broken is None:
                        broken = (shown, any(tr(term) == term for term in lost))
                    continue  # this template breaks a game name; upstream's next one may fit
            if broken is None:  # upstream's own choice fits the line
                if not split and not render_upstream:
                    return None  # rendered by upstream
                return render(key, match, value, stripped, split) if shown is None else shown
            alternative = render(key, match, value, stripped, split) if shown is None else shown
            break
        if broken is None:  # no template matches the line: upstream shows it as it is
            return value if render_upstream else None
        return _rule4_choice(broken[0], broken[1], alternative)

    @lru_cache(maxsize=8192)
    def list_name(text: str) -> bool:
        """Rule 5: ``text`` (stripped) is one name of a list: a TERMS key, or a registered catalog line with at least
        two CJK characters (a literal line, or a line upstream's first matching template renders whole when that
        template has literal text at both ends and none of its placeholders takes a '、' of the text)."""
        tables = _tables
        if tables is None or not text:
            return False
        if text in tables.terms:
            return True
        if len(_CJK.findall(text)) < _NAME_MIN_CJK:
            return False
        if text in projection._keys:
            return True
        info = template_info()
        if not any(text.startswith(first) and text.endswith(last) for first, last in info["bounded"].get(text[0], ())):
            return False  # no template with literal text at both ends can render it (the cheap test first)
        hit = upstream_template(text)
        parts = None if hit is None else info["parts"].get(hit[0])
        return (parts is not None and _literal_bounded(parts)
                and sum(literal.count(_NAME_SEPARATOR) for literal, *_rest in parts) == text.count(_NAME_SEPARATOR))

    def name_list(value: str) -> str | None:
        """Rule 5: the text to show for a line listing names joined with '、' (after an optional known prefix), each
        name projected on its own and the names joined with ', '; None leaves the line to the other rules."""
        if "\n" in value or len(value) > _NAME_LIST_MAX_LENGTH:
            return None  # upstream projects a multi-line value line by line, each line coming back here
        stripped = value.strip()
        if not stripped or _CJK.search(stripped) is None or stripped in projection._keys:
            return None
        head = label = colon = ""
        for prefix, prefix_label, prefix_colon in template_info()["prefixes"]:
            if stripped.startswith(prefix) and len(stripped) > len(prefix):
                head, label, colon = prefix, prefix_label, prefix_colon
                break
        rest = stripped[len(head):]
        names = rest.lstrip()
        gap = rest[: len(rest) - len(names)]
        if not names or (not head and _NAME_SEPARATOR not in names):
            return None
        segments = names.split(_NAME_SEPARATOR)
        if len(segments) > _NAME_LIST_MAX_SEGMENTS or not all(segment.strip() for segment in segments):
            return None
        groups = _name_groups(segments, list_name, several=not head)
        if groups is None or list_name(stripped):
            return None  # an ordinary sentence, or a line that is one name itself (upstream's whole-line match)
        starts = [0]
        for segment in segments:
            starts.append(starts[-1] + len(segment) + len(_NAME_SEPARATOR))
        cuts = [starts[end] - len(_NAME_SEPARATOR) for _start, end in groups[:-1]]
        if any(low <= cut < high for low, high in _term_spans(names) for cut in cuts):
            return None  # a game term (a kept-Chinese text among them) holds one of the separators
        texts = [_NAME_SEPARATOR.join(segments[start:end]).strip() for start, end in groups]
        # Each name, and the prefix's label (来源 is a registered line), as the projection shows it on its own; one
        # the projection shows no differently from the term pass (a TERMS name, also one that is a registered line
        # with the same Korean, such as 伤害提升) stays as received, for the term pass, as before.
        shown = []
        for text in (*texts, label):
            projected = projection._project_cached(text) if _CJK.search(text) is not None else text
            shown.append(projected if tr(projected) != tr(text) else text)
        shown_label = shown.pop()
        if shown == texts and shown_label == label:
            return None  # the projection adds nothing: the term pass shows the line as before
        lead = value[: len(value) - len(value.lstrip())]
        trail = value[len(value.rstrip()):]
        prefix = _shown_prefix(shown_label, colon, gap) if head else ""
        return lead + prefix + _NAME_LIST_JOIN.join(shown) + trail

    def relaxed_part(text: str, before: int) -> str | None:
        """Rule 6 (fix round 6, K01): the part ``text`` (stripped) as the first literal-led template ahead of position
        ``before`` of upstream's list renders it when a placeholder directly following another placeholder may be
        empty (``_relaxed_pattern``: ``弧盘 Lv.{level}{suffix}/精{refinement}`` on ``弧盘 Lv.5/精1``; upstream's
        ``(.+?)`` needs two characters for ``{level}{suffix}``, so it chose the shorter ``弧盘 {name}``); None when
        no such template matches the whole part exactly."""
        for position, key, pattern, chunk in template_info()["relaxed"]:
            if position >= before:
                break
            if chunk and chunk not in text:
                continue
            match = pattern.match(text)
            if match is not None:
                rendered = render(key, match, text, text, split_runs(key, text, match))
                return rendered if rendered != text else None
        return None

    def joined_part(part: str, after_join: bool) -> str:
        """Rule 6: one part of a joined line as the projection (this guard) shows it on its own, when upstream's
        projection would project it as a whole line (a registered line, a template starting with literal text, or,
        after a separator, a registered suffix line ' · …'), as a registered line ending in whitespace followed only
        by a number (K04), or as a literal-led template with an empty follower renders it (K01); else the part
        itself."""
        text = part.strip()
        if len(_CJK.findall(text)) < _NAME_MIN_CJK:
            return part
        keys = projection._keys
        if after_join and _PART_JOIN + part in keys:
            rendered = projection._project_cached(_PART_JOIN + part)
            return rendered[len(_PART_JOIN):] if rendered.startswith(_PART_JOIN) else part
        if part in keys or text in keys:
            return projection._project_cached(part)
        hit = upstream_template(text)
        if hit is not None:
            fields = template_info()["parts"].get(hit[0])
            if fields is not None and not _placeholder_led(fields):
                projected = projection._project_cached(part)
                if tr(projected) != tr(part):
                    return projected  # upstream's own choice adds something to the term pass
            # A template starting with a placeholder would match any part ending in its literal: never used here.
        number = _NUMBER_TAIL.search(text)
        if number is not None and number.start() and text[number.start() - 1].isspace():
            line = text[:number.start()]
            if line in keys:  # K04: '精炼 1' = the registered line '精炼 ' (equipment.share.fork.refinement) + 1
                shown = projection._project_cached(line) + number.group()
                return part.replace(text, shown, 1) if text != part else shown
        info = template_info()
        relaxed = relaxed_part(text, len(info["source"]) if hit is None else info["positions"].get(hit[0], 0))
        if relaxed is not None:
            return part.replace(text, relaxed, 1) if text != part else relaxed
        return part

    def joined_parts(value: str) -> str | None:
        """Rule 6: the text to show for a line of parts joined with ' · ' that no registered line and no template
        matches whole (or whose only whole-line match swallows a separator, K02), every part as ``joined_part``
        shows it; None leaves the line to the other rules."""
        if "\n" in value or _PART_JOIN not in value:
            return None
        stripped = value.strip()
        keys = projection._keys
        if (not stripped or _CJK.search(stripped) is None or value in keys or stripped in keys
                or _whole_game_text(value, keys)):
            return None  # nothing to project, a registered line, or a whole game text (rule 1 keeps it whole)
        hit = upstream_template(stripped)
        if hit is not None and not _spans_separator(hit[1]):
            return None  # upstream's whole-line match (rules 3 and 4 look at it)
        # Fix round 6 (K02): a line upstream would leave to a template that swallows its separators is shown part by
        # part, or as received when no part changes (the term pass shows it), never through that template.
        keep = None if hit is None else value
        if len(value) > _JOINED_MAX_LENGTH:
            return keep
        parts = stripped.split(_PART_JOIN)
        if not 2 <= len(parts) <= _JOINED_MAX_PARTS:
            return keep
        cuts, position = [], 0
        for part in parts[:-1]:
            position += len(part)
            cuts.append(position)
            position += len(_PART_JOIN)
        if any(low < cut + len(_PART_JOIN) and cut < high for low, high in _term_spans(stripped) for cut in cuts):
            return keep  # a game term (a kept-Chinese text among them) holds a separator: left whole, as rule 5 does
        shown = []
        for index, part in enumerate(parts):
            projected = joined_part(part, index > 0)
            # A part the term pass shows no differently after the projection stays as received (read-back).
            shown.append(projected if projected != part and tr(projected) != tr(part) else part)
        if shown == parts:
            return keep
        lead = value[: len(value) - len(value.lstrip())]
        trail = value[len(value.rstrip()):]
        return lead + _PART_JOIN.join(shown) + trail

    def whole_rules(value: str) -> tuple[bool, str | None]:
        """Rules 1 and 2: (True, the text to show or None for upstream's projection) when one of them decides."""
        if _whole_game_text(value, projection._keys):
            return True, value
        for first, pattern, korean in ko_lines:
            if value.startswith(first):
                match = pattern.match(value)
                if match is not None:
                    try:
                        return True, korean.format(**match.groupdict())
                    except (KeyError, IndexError, ValueError):  # a broken Korean template shows the Chinese
                        return True, None
        return False, None

    @lru_cache(maxsize=16384)
    def _replacement(value: str) -> str | None:
        """The text to show for ``value`` under rules 1-6, or None to leave it to upstream's projection."""
        decided, text = whole_rules(value)
        if decided:
            return text
        listed = name_list(value)
        if listed is not None:
            return listed
        joined = joined_parts(value)
        if joined is not None:
            return joined
        return template_rules(value, True)

    @lru_cache(maxsize=4096)
    def _replacement_plain(value: str) -> str | None:
        """``_replacement`` without rules 5 and 6 (the guard as it was before review round 3)."""
        decided, text = whole_rules(value)
        return text if decided else template_rules(value, True)

    def project_plain(value):
        """A variable of a template rule 4 checks, projected without rules 5 and 6."""
        if _active and isinstance(value, str):
            replacement = _replacement_plain(value)
            if replacement is not None:
                return replacement
        return cached(value)

    def _project_cached(value):
        if _active and isinstance(value, str):
            replacement = _replacement(value)
            if replacement is not None:
                return replacement
        return cached(value)

    def cache_clear() -> None:
        state["hits"] = {}
        _replacement.cache_clear()
        _replacement_plain.cache_clear()
        list_name.cache_clear()
        cached.cache_clear()

    # set_display_catalog() (and tests) clear the projection cache through this module attribute; the KO decisions
    # depend on the registered lines (projection._keys), templates and catalog, so they are cleared with it.
    _project_cached.cache_clear = cache_clear
    _project_cached.__wrapped__ = cached
    # For tests: rules 1-6 together (None: upstream's projection), rules 3/4 alone, rule 5 alone and its name test,
    # rule 6 alone (a line, one part, K01's relaxed template match), the guard without rules 5 and 6, and the
    # template upstream would pick.
    _project_cached._ko_replacement = _replacement
    _project_cached._ko_template_rules = template_rules
    _project_cached._ko_name_list = name_list
    _project_cached._ko_list_name = list_name
    _project_cached._ko_joined_parts = joined_parts
    _project_cached._ko_joined_part = joined_part
    _project_cached._ko_relaxed_part = relaxed_part
    _project_cached._ko_project_plain = project_plain
    _project_cached._ko_upstream_template = upstream_template
    _originals[(projection, "_project_cached")] = cached
    projection._project_cached = _project_cached
    return "ok"


_font_styles: dict[str, str] = {}


def korean_font_style(style: str) -> str:
    """The global stylesheet with Malgun Gothic first in the UI font-family (unchanged when inactive)."""
    if not _active or not isinstance(style, str):
        return style
    cached = _font_styles.get(style)
    if cached is None:
        cached = _STYLE_FONT.sub(f'font-family:"{_KOREAN_FONT}","{_UI_FONT}"', style)
        _font_styles[style] = cached
    return cached


def _install_theme_font() -> str:
    """src/app/theme.py: theme_style() (global stylesheet and every dialog via current_style_sheet) puts Malgun
    Gothic first; the stylesheet applied before the window was built is applied again."""
    from src.app import theme

    original = theme.theme_style

    @wraps(original)
    def theme_style(name):
        return korean_font_style(original(name))

    _originals[(theme, "theme_style")] = original
    theme.theme_style = theme_style
    app = QtWidgets.QApplication.instance()
    if app is not None and app.styleSheet():
        app.setStyleSheet(theme.current_style_sheet(app))
    return "ok"


def _install_board_font() -> str:
    """src/ui/equipment/puzzle_board.py paints with QFont("Microsoft YaHei UI", ...): Malgun Gothic first."""
    from src.ui.equipment import puzzle_board

    base = puzzle_board.QFont

    class KoreanBoardFont(base):  # type: ignore[misc, valid-type]
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            if _active and args and args[0] == _UI_FONT:
                self.setFamilies([_KOREAN_FONT, _UI_FONT])

    KoreanBoardFont.__name__ = KoreanBoardFont.__qualname__ = "QFont"
    _originals[(puzzle_board, "QFont")] = base
    puzzle_board.QFont = KoreanBoardFont
    return "ok"


# ── install ────────────────────────────────────────────────────────────────────────────────────────────

_QT_STEPS: tuple[tuple[str, Callable[[], Any]], ...] = (
    ("qt.text_widgets", _install_text_widgets),
    ("qt.simple_widgets", _install_simple_widgets),
    ("qt.message_boxes", _install_message_boxes),
    ("qt.input_dialogs", _install_input_dialogs),
    ("qt.items", _install_items),
    ("qt.combo_boxes", _install_combo),
    ("qt.tabs", _install_tabs),
    ("qt.headers", _install_headers),
    ("qt.list_widgets", _install_list_widgets),
    ("qt.form_layouts", _install_form_layouts),
    ("qt.string_models", _install_string_models),
    ("qt.text_edits", _install_text_edits),
    ("qt.painting", _install_painting),
)

_TARGET_STEPS: tuple[tuple[str, Callable[[], Any]], ...] = (
    ("target.projection_guard", _install_projection_guard),  # KO overlay (integration): game texts, KO lines
    ("target.searchable_combo", _install_searchable_combo),
    ("target.models", _install_models),
    ("target.identification_manual", _install_identification_manual),
    ("target.static_dao", _install_static_dao),
    ("target.diagnostic_report", _install_diagnostic_report),
    ("target.theme_font", _install_theme_font),
    ("target.board_font", _install_board_font),
)


def _run_step(name: str, step: Callable[[], Any]) -> None:
    try:
        outcome = step()
    except Exception as exc:
        _steps[name] = f"failed: {type(exc).__name__}: {exc}"
        _logger().exception(f"韩语显示层：安装步骤 {name} 失败，已跳过")
        return
    _steps[name] = outcome if isinstance(outcome, str) else "ok"


def install(locale: str) -> bool:
    """Install the Korean display layer once when ``locale`` is ko-KR; returns whether the overlay is active.

    Must run before upstream's ``set_display_catalog()`` so that upstream's projection wraps the KO setters.
    Any other locale installs nothing (a zh-CN run stays exactly upstream, decision D-zh).
    """
    global _active, _installed, _project
    with _install_lock:
        if _installed or locale != KO_LOCALE:
            return _active
        _installed = True
        try:
            tables = _load_tables()
        except Exception as exc:
            _steps["tables"] = f"failed: {type(exc).__name__}: {exc}"
            _logger().exception("韩语显示层：游戏名称数据表加载失败，界面保持中文游戏名称")
            return False
        _steps["tables"] = "ok"
        try:
            from src.ui.common.display_projection import project
        except Exception as exc:
            _steps["projection"] = f"skipped: {type(exc).__name__}"
            _logger().warning("韩语显示层：无法载入界面目录投影，仅翻译游戏名称")
        else:
            _project = project
            _steps["projection"] = "ok"
        _active = True
        for name, step in _QT_STEPS + _TARGET_STEPS:
            _run_step(name, step)
        failed = sorted(name for name, outcome in _steps.items() if outcome.startswith("failed"))
        _logger().info(
            f"韩语显示层已启用：术语 {len(tables.terms)} 条（{tables.version}），说明 {len(tables.desc)} 条"
            f"（{tables.desc_version}），失败步骤 {failed or '无'}"
        )
        return True
