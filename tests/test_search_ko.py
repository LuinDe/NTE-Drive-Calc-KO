# KO overlay: Hangul / choseong search tests.
"""Korean search over Chinese names (src/i18n_search.py and its call sites).

Run: testenv python -B -m unittest tests.test_search_ko   (cwd = overlay-240, QT_QPA_PLATFORM=offscreen)

Names are picked from ``src.i18n_data_ko.TERMS`` at runtime, so the tests follow the regenerated data.  The
overlay is switched on and off through ``src.i18n_display.is_active``: the real module (with ``is_active``
patched) when it imports and exposes ``is_active``/``tr``, otherwise a small fake put into ``sys.modules``.
"""

from __future__ import annotations

import ast
import importlib
import json
import os
import random
import re
import sys
import time
import types
import unittest
from collections import OrderedDict
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import MagicMock, patch

OVERLAY = Path(__file__).resolve().parents[1]
WORK = OVERLAY.parent
if sys.path[:1] != [str(OVERLAY)]:
    sys.path.insert(0, str(OVERLAY))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src import i18n_data_ko as data  # noqa: E402
from src import i18n_search as search  # noqa: E402
from src.domain.catalog.static_catalog import (  # noqa: E402
    CatalogDomain, CatalogItem, CatalogPage, StaticCatalogRelease,
)
from src.domain.inventory.warehouse_filter import WarehouseFilterSpec, filter_projected_warehouse_items  # noqa: E402
from src.domain.names import name_search  # noqa: E402

_HANGUL_SYLLABLE = re.compile("[\uac00-\ud7a3]")
_CJK = re.compile("[\u4e00-\u9fff]")
_NAME_CATEGORIES = ("character", "fork", "suit", "monster", "item", "stat")
_INITIALS = "\u3131\u3132\u3134\u3137\u3138\u3139\u3141\u3142\u3143\u3145\u3146\u3147\u3148\u3149\u314a\u314b\u314c\u314d\u314e"
_QT_APP: list = []


def reference_pattern(query: str) -> re.Pattern[str]:
    """The squashed, casefolded query as a regex; each initial consonant also stands for every syllable that
    starts with it (written out here, independent of src/i18n_search.py)."""
    parts = []
    for ch in "".join(query.casefold().split()):
        index = _INITIALS.find(ch)
        first = 0xAC00 + 588 * index
        parts.append(re.escape(ch) if index < 0 else f"[{ch}{chr(first)}-{chr(first + 587)}]")
    return re.compile("".join(parts))


def pre_r05_rule(name: str, query: str) -> bool:
    """The rule of a3d8449 (before R05) for a text without CJK, whose Korean form is the text itself: the squashed
    query occurs in the squashed text, initial consonants included."""
    return reference_pattern(query).search("".join(name.casefold().split())) is not None


def qt_app():
    from PySide6.QtWidgets import QApplication

    if not _QT_APP:
        _QT_APP.append(QApplication.instance() or QApplication([]))
    return _QT_APP[0]


def upstream_match_pinyin(name: str, filt: str) -> bool:
    """Verbatim copy of upstream 2.4.0 src/domain/names/name_search.py:match_pinyin (the baseline)."""
    if not filt:
        return True
    keyword = filt.lower()
    text = str(name or "").lower()
    if keyword in text:
        return True
    try:
        from pypinyin import Style, lazy_pinyin

        parts = lazy_pinyin(str(name), style=Style.NORMAL)
        if keyword in "".join(parts).lower():
            return True
        return keyword in "".join(part[0] for part in parts if part).lower()
    except ImportError:
        return False


def _real_display():
    try:
        module = importlib.import_module("src.i18n_display")
    except Exception:
        return None
    if not callable(getattr(module, "is_active", None)) or not callable(getattr(module, "tr", None)):
        return None
    return module


@contextmanager
def overlay(active: bool):
    """Switch the overlay for the duration of the block (see module docstring)."""
    real = _real_display()
    if real is not None:
        with patch.object(real, "is_active", lambda: active):
            yield real
        return
    fake = types.ModuleType("src.i18n_display")
    fake.is_active = lambda: active
    fake.tr = lambda text: text
    saved = sys.modules.get("src.i18n_display")
    sys.modules["src.i18n_display"] = fake
    try:
        yield fake
    finally:
        if saved is None:
            sys.modules.pop("src.i18n_display", None)
        else:
            sys.modules["src.i18n_display"] = saved


@contextmanager
def no_display_module():
    saved = sys.modules.pop("src.i18n_display", None)
    try:
        yield
    finally:
        if saved is not None:
            sys.modules["src.i18n_display"] = saved


@contextmanager
def custom_terms(terms: dict[str, str], categories: dict[str, str] | None = None, exact_only=(), strict=()):
    """Run the search helpers over a small, fixed TERMS table (deterministic data for the paging/ranking tests)."""
    search._reset_cache()
    search._INDEX = search._TermIndex(terms, categories or {}, exact_only, strict)
    try:
        yield
    finally:
        search._reset_cache()  # the real src.i18n_data_ko is read again on next use


def sample_names(limit: int = 8) -> list[tuple[str, str]]:
    """(chinese, korean) display names from TERMS: name categories first, two or more Hangul syllables."""
    picked: list[tuple[str, str]] = []
    for category in (*_NAME_CATEGORIES, None):
        for key, value in data.TERMS.items():
            if category is not None and data.CATEGORIES.get(key) != category:
                continue
            if len(key) < 2 or len(key) > 12 or re.search("[A-Za-z0-9\\s]", key) or search._SENTENCE_RE.search(key):
                continue
            if len(_HANGUL_SYLLABLE.findall(value)) < 2 or len(value) > 16 or not value[0].strip():
                continue
            # the Korean form of the key must be exactly its value (no longer key containing it wins)
            if search.korean_form(key) != value.casefold():
                continue
            if all(key != other for other, _ in picked):
                picked.append((key, value))
            if len(picked) >= limit:
                return picked
    return picked


class KoreanMatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.names = sample_names()
        if len(self.names) < 3:
            self.skipTest("TERMS has too few Korean names")

    def test_hangul_query_matches_display_name_only_when_active(self) -> None:
        for zh, ko in self.names:
            with self.subTest(zh=zh, ko=ko):
                with overlay(False):
                    self.assertFalse(name_search.match_pinyin(zh, ko))
                    self.assertFalse(search.matches(zh, ko))
                with overlay(True):
                    self.assertTrue(name_search.match_pinyin(zh, ko))
                    self.assertTrue(name_search.match_pinyin(zh, ko[:2]))  # prefix while typing
                    self.assertTrue(name_search.match_pinyin(zh, ko.upper()))  # casefolded like upstream
                    self.assertTrue(name_search.match_pinyin(f"{zh} · 其他", ko))  # haystacks too
                    self.assertTrue(name_search.match_pinyin(zh, ko.replace(" ", "")))  # space-insensitive
                    self.assertFalse(name_search.match_pinyin(zh, "뷁뷁뷁"))

    def test_choseong_and_mixed_queries(self) -> None:
        with overlay(True):
            for zh, ko in self.names:
                initials = search.choseong(ko).replace(" ", "")
                with self.subTest(zh=zh, initials=initials):
                    self.assertTrue(re.fullmatch("[ㄱ-ㅎ]+", re.sub("[^ㄱ-ㅎ]", "", initials)))
                    self.assertTrue(name_search.match_pinyin(zh, initials))
                    self.assertTrue(name_search.match_pinyin(zh, initials[:1]))
                    first = ko.strip()[0]
                    if _HANGUL_SYLLABLE.match(first) and len(initials) > 1:
                        self.assertTrue(name_search.match_pinyin(zh, first + initials[1:]))  # "일ㄹㅇ"
                    own = search.choseong(search.korean_form(zh)).replace(" ", "")
                    for _other_zh, other in self.names:
                        other_initials = search.choseong(other).replace(" ", "")
                        if other_initials not in own:
                            self.assertFalse(name_search.match_pinyin(zh, other_initials), other_initials)
            with overlay(False):
                zh, ko = self.names[0]
                self.assertFalse(name_search.match_pinyin(zh, search.choseong(ko)))

    def test_chinese_and_pinyin_matching_is_upstream_in_both_states(self) -> None:
        names = [zh for zh, _ in self.names] + ["伊洛伊", "示例角色", "Team A", "팀 메인", ""]
        queries = ["", "a", "A", "yi", "yly", "team", "1", "示例", "角色", "伊洛", "z", "?"]
        for zh, _ in self.names:
            try:
                from pypinyin import Style, lazy_pinyin
                parts = lazy_pinyin(zh, style=Style.NORMAL)
                queries += ["".join(parts), "".join(p[0] for p in parts if p), zh[:1], zh[-1:]]
            except ImportError:
                queries += [zh[:1]]
        for active in (False, True):
            with overlay(active):
                for name in names:
                    for query in queries:
                        with self.subTest(active=active, name=name, query=query):
                            self.assertEqual(name_search.match_pinyin(name, query), upstream_match_pinyin(name, query))

    def test_inactive_without_display_module(self) -> None:
        zh, ko = self.names[0]
        with no_display_module():
            self.assertFalse(search.matches(zh, ko))
            self.assertEqual(search.expand_query(ko), [ko])
            self.assertEqual(name_search.match_pinyin(zh, ko), upstream_match_pinyin(zh, ko))
            self.assertNotIn("src.i18n_display", sys.modules)  # never imported from a search box

    def test_user_written_korean_names_still_match_in_both_states(self) -> None:
        for active in (False, True):
            with overlay(active):
                self.assertTrue(name_search.match_pinyin("메인 팀", "메인"))
                self.assertEqual(name_search.match_pinyin("메인 팀", "ㅁㅇ"), active)

    def test_standalone_keys_follow_the_display_rules(self) -> None:
        standalone = sorted((key for key in data.EXACT_ONLY if key in data.TERMS and len(key) > 1
                             and _HANGUL_SYLLABLE.search(data.TERMS[key]) and key not in data.STRICT_KEYS))[:5]
        singles = sorted(key for key in data.EXACT_ONLY if len(key) == 1 and key in data.TERMS
                         and key not in data.STRICT_KEYS and _HANGUL_SYLLABLE.search(data.TERMS[key]))[:3]
        for key in standalone + singles:
            korean = data.TERMS[key]
            with self.subTest(key=key):
                self.assertEqual(search.korean_form(key), korean)  # whole text
                self.assertIn(korean, search.korean_form(f"{key} · 3"))  # standalone inside a line
                self.assertIn(key, search.korean_form(f"中{key}文"))  # never inside a longer Chinese word
        with overlay(True):
            for key in standalone[:2]:
                self.assertTrue(name_search.match_pinyin(f"{key} · 3", data.TERMS[key]))

    def test_upstream_baseline_copy_is_verbatim(self) -> None:
        source = WORK / "upstream" / "src" / "domain" / "names" / "name_search.py"
        if not source.is_file():
            self.skipTest("upstream clone not available")
        upstream_lines = [line.strip() for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
        import inspect
        copy_lines = [line.strip() for line in inspect.getsource(upstream_match_pinyin).splitlines()
                      if line.strip() and not line.strip().startswith(('"""', "def upstream"))]
        body = upstream_lines[upstream_lines.index('"""共享名称检索规则，缺少拼音依赖时仍保留原文匹配。"""') + 1:]
        self.assertEqual(copy_lines, body)


class ExpandQueryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.names = sample_names()
        if len(self.names) < 3:
            self.skipTest("TERMS has too few Korean names")

    def test_inactive_or_non_korean_query_is_identity(self) -> None:
        zh, ko = self.names[0]
        with overlay(False):
            result = search.expand_query(ko)
            self.assertEqual(result, [ko])
            self.assertIs(result[0], ko)
        with overlay(True):
            for query in ("", "攻击", "gongji", "Lv80"):
                self.assertEqual(search.expand_query(query), [query])

    def test_korean_name_expands_to_its_chinese_key(self) -> None:
        with overlay(True):
            for zh, ko in self.names:
                with self.subTest(zh=zh, ko=ko):
                    every = search.expand_query(ko, limit=None)
                    self.assertIs(every[0], ko)
                    self.assertIn(zh, every)
                    best = every[1]
                    self.assertEqual("".join(data.TERMS[best].split()).casefold(), "".join(ko.split()).casefold())
                    self.assertIn(zh, search.expand_query(search.choseong(ko).replace(" ", ""), limit=None))

    def test_limit_and_superstring_pruning(self) -> None:
        with overlay(True):
            for query in ("공격", "피해", "ㄱ"):
                terms = search.expand_query(query, limit=5)
                self.assertLessEqual(len(terms), 6)
                picked = terms[1:]
                for index, key in enumerate(picked):
                    self.assertFalse(any(earlier in key for earlier in picked[:index]), (query, picked))
                    self.assertIn(key, data.TERMS)

    def test_merge_expanded_is_the_upstream_call_when_inactive(self) -> None:
        calls = []
        sentinel = ("upstream result",)

        def fetch(term):
            calls.append(term)
            return sentinel

        zh, ko = self.names[0]
        with overlay(False):
            self.assertIs(search.merge_expanded(fetch, ko, key=lambda c: c, limit=30), sentinel)
        self.assertEqual(calls, [ko])

    def test_merge_expanded_merges_unique_results_when_active(self) -> None:
        zh, ko = self.names[0]
        rows = {zh: ("card-1", "card-2"), "其他": ("card-9",)}

        def fetch(term):
            return tuple(card for key, cards in rows.items() if term and term in key for card in cards)

        with overlay(True):
            merged = search.merge_expanded(fetch, ko, key=lambda card: card, limit=30, sort_key=lambda c: c)
        self.assertEqual(merged, ("card-1", "card-2"))


class _FakeCatalogService:
    MAX_PAGE_SIZE = 100

    def __init__(self, titles: list[str]) -> None:
        self.items = [CatalogItem("skills", f"id-{i}", title) for i, title in enumerate(titles)]
        self.calls: list[dict] = []

    def start_request(self):
        return "request"

    def search(self, request, *, domain_key, query, offset, limit):
        self.calls.append(dict(request=request, domain_key=domain_key, query=query, offset=offset, limit=limit))
        found = [item for item in self.items if query.strip() in item.title]
        return CatalogPage(items=tuple(found[offset:offset + limit]), total=len(found), offset=offset, limit=limit)


class StaticCatalogSearchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.names = sample_names()
        if len(self.names) < 3:
            self.skipTest("TERMS has too few Korean names")
        from src.features.static_catalog.controller import StaticCatalogController
        self.controller_type = StaticCatalogController

    def test_controller_is_upstream_when_inactive(self) -> None:
        zh, ko = self.names[0]
        service = _FakeCatalogService([zh, "无关"])
        controller = self.controller_type(service)
        with overlay(False):
            page = controller.search(domain_key="skills", query=ko, offset=0)
        self.assertEqual(service.calls, [dict(request="request", domain_key="skills", query=ko, offset=0, limit=50)])
        self.assertEqual(page.items, ())

    def test_controller_finds_chinese_rows_for_a_korean_query(self) -> None:
        zh, ko = self.names[0]
        titles = [f"{zh} 技能 {index}" for index in range(120)] + ["无关条目"]
        service = _FakeCatalogService(titles)
        controller = self.controller_type(service)
        with overlay(True):
            first = controller.search(domain_key="skills", query=ko, offset=0)
            second = controller.search(domain_key="skills", query=ko, offset=50)
            initials = controller.search(domain_key="skills", query=search.choseong(ko).replace(" ", ""), offset=0)
        self.assertEqual(first.total, 120)
        self.assertEqual(len(first.items), 50)
        self.assertEqual([item.record_id for item in second.items], [f"id-{i}" for i in range(50, 100)])
        self.assertGreaterEqual(initials.total, 120)
        self.assertTrue(all(call["limit"] <= service.MAX_PAGE_SIZE for call in service.calls))
        self.assertTrue(any(call["query"] == zh for call in service.calls))
        self.assertIsInstance(first, CatalogPage)


class WarehouseSearchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.names = sample_names()
        if len(self.names) < 3:
            self.skipTest("TERMS has too few Korean names")

    def items(self):
        return [
            {"kind": "core", "item_type_id": f"core:{index}", "quality": "gold",
             "search_text": f"{zh} 卡带 +3.2% 已装备".casefold()}
            for index, (zh, _ko) in enumerate(self.names)
        ]

    def test_projected_filter(self) -> None:
        items = self.items()
        zh, ko = self.names[1]
        with overlay(False):
            self.assertEqual(filter_projected_warehouse_items(items, WarehouseFilterSpec(search=ko)), [])
            chinese = filter_projected_warehouse_items(items, WarehouseFilterSpec(search=zh))
        with overlay(True):
            found = filter_projected_warehouse_items(items, WarehouseFilterSpec(search=ko))
            initials = filter_projected_warehouse_items(
                items, WarehouseFilterSpec(search=search.choseong(ko).replace(" ", "")))
            self.assertEqual(filter_projected_warehouse_items(items, WarehouseFilterSpec(search=zh)), chinese)
        self.assertTrue(any(zh.casefold() in row["search_text"] for row in found))
        self.assertTrue(all("".join(ko.casefold().split()) in "".join(search.korean_form(row["search_text"]).casefold().split())
                            for row in found))
        self.assertTrue(any(zh.casefold() in row["search_text"] for row in initials))

    def test_legacy_card_filter(self) -> None:
        try:
            from src.features.inventory.warehouse.display.cards import filter_warehouse_items
        except Exception as error:  # pragma: no cover - environment without the Qt stack
            self.skipTest(f"cards module unavailable: {type(error).__name__}")
        items = self.items()
        zh, ko = self.names[2]
        with overlay(False):
            self.assertEqual(filter_warehouse_items(items, search=ko), [])
        with overlay(True):
            found = filter_warehouse_items(items, search=ko)
        self.assertTrue(found and zh.casefold() in found[0]["search_text"])

    def test_two_thousand_items_stay_fast(self) -> None:
        keys = [k for k in data.TERMS if 1 < len(k) < 10][:4000]
        items = [{"kind": "core", "search_text": " ".join(keys[i:i + 4]).casefold()} for i in range(0, 4000, 2)]
        with overlay(True):
            start = time.perf_counter()
            filter_projected_warehouse_items(items, WarehouseFilterSpec(search="공격"))
            cold = time.perf_counter() - start
            start = time.perf_counter()
            filter_projected_warehouse_items(items, WarehouseFilterSpec(search="공격력"))
            warm = time.perf_counter() - start
        self.assertLess(cold, 3.0)
        self.assertLess(warm, 1.0)


class CatalogPageFilterTests(unittest.TestCase):
    """The four static-catalog pages and the mechanics page, driven with stub ``self`` objects."""

    def setUp(self) -> None:
        self.names = sample_names()
        if len(self.names) < 3:
            self.skipTest("TERMS has too few Korean names")

    def test_character_gallery(self) -> None:
        from src.features.static_catalog.domain_pages.characters.page import CharacterCatalogPage
        stub = MagicMock()
        stub._controller.release_metadata.return_value = None
        zh, ko = self.names[0]
        summary = types.SimpleNamespace(classification="available_character", character_id=1001,
                                        name_zh=zh, element_label="咒")
        stub._controller.variants.return_value = (summary,)

        def visible(query):
            return CharacterCatalogPage._matches(stub, summary, query=query.strip().casefold(), availability="all",
                                                 element="all", quality="all", acquisition="all")

        with overlay(False):
            self.assertFalse(visible(ko))
            self.assertTrue(visible(zh))
            self.assertTrue(visible("1001"))
        with overlay(True):
            self.assertTrue(visible(ko))
            self.assertTrue(visible(search.choseong(ko).replace(" ", "")))
            self.assertFalse(visible("뷁뷁"))

    def test_fork_gallery(self) -> None:
        import src.features.static_catalog.domain_pages.forks.page as module
        summaries = tuple(types.SimpleNamespace(fork_id=f"fork_{i}", name_zh=zh, fork_type_id=1, quality="ORANGE")
                          for i, (zh, _ko) in enumerate(self.names))

        def visible(query):
            stub = MagicMock()
            stub._gallery_sections = []
            stub._gallery.count.return_value = 0
            stub._summaries = summaries
            stub._type_filter = None
            stub._quality_filter = None
            stub._search_query = query
            stub._campaigns_by_featured_fork = {}
            with patch.object(module, "plain_label", MagicMock()):
                module.ForkCatalogPage._render_gallery(stub)
            return [item.name_zh for item in stub._visible]

        zh, ko = self.names[1]
        with overlay(False):
            self.assertEqual(visible(ko), [])
            self.assertIn(zh, visible(zh))
        with overlay(True):
            self.assertIn(zh, visible(ko))
            self.assertIn(zh, visible(search.choseong(ko).replace(" ", "")))

    def test_monster_browser(self) -> None:
        import src.features.static_catalog.domain_pages.monsters.page as module
        from src.features.static_catalog.domain_pages.monsters.browse_models import (
            BrowseCard, BrowseSection, BrowseState,
        )
        cards = tuple(BrowseCard(title=zh, subtitle="区域", badge="", icon=None, action=None, formal_id=f"M{i}")
                      for i, (zh, _ko) in enumerate(self.names))
        state = BrowseState("怪物", "", (BrowseSection("全部", "", cards),))

        def visible(query):
            stub = MagicMock()
            stub._updating_filters = False
            stub._active_state = state
            stub.browser_search.text.return_value = query
            for combo in (stub.difficulty_filter, stub.region_filter, stub.period_filter):
                combo.currentData.return_value = ""
            stub._category_filter = ""
            stub._expanded_sections = set()
            stub.width.return_value = 1200
            drawn = []
            with patch.object(module, "clear_layout"), patch.object(module, "section_title"), \
                    patch.object(module, "QWidget"), patch.object(module, "QGridLayout"), \
                    patch.object(module, "ArchiveCard", side_effect=lambda model, *a, **k: drawn.append(model.title)):
                module.MonsterCatalogPage._render_browser_state(stub)
            return drawn

        zh, ko = self.names[2]
        with overlay(False):
            self.assertEqual(visible(ko), [])
            self.assertIn(zh, visible(zh))
        with overlay(True):
            self.assertIn(zh, visible(ko))

    def test_equipment_gallery(self) -> None:
        import src.features.static_catalog.domain_pages.equipment.page as module
        suits = tuple(types.SimpleNamespace(suit_id=f"Suit{i:02d}", name=zh) for i, (zh, _ko) in enumerate(self.names))

        def visible(query):
            stub = MagicMock()
            stub.grid.count.return_value = 0
            stub.search.text.return_value = query
            stub.quality.currentData.return_value = "all"
            stub.ownership.currentData.return_value = "all"
            stub.category_key = "suit"
            stub._controller.archive.suits = suits
            stub._controller.owned_count.return_value = 1
            stub.width.return_value = 1200
            module.EquipmentCatalogPage._refresh_cards(stub)
            return [call.args[0].name for call in stub._suit_card.call_args_list]

        zh, ko = self.names[0]
        with overlay(False):
            self.assertEqual(visible(ko), [])
            self.assertEqual(visible(zh), [zh])
        with overlay(True):
            self.assertIn(zh, visible(ko))

    def test_mechanics_gallery(self) -> None:
        import src.features.static_catalog.domain_pages.mechanics.page as module
        zh, ko = self.names[0]
        records = {f"formula:{i}": f"{zh}公式" if i == 0 else f"其他公式{i}" for i in range(3)}
        browse_calls = []

        def browse(family, query="", *, limit=30):
            browse_calls.append(query)
            needle = query.strip().casefold()
            return tuple(types.SimpleNamespace(record_id=rid, title=title) for rid, title in records.items()
                         if not needle or needle in title)

        def shown(query):
            stub = MagicMock()
            stub._family_key = "damage"
            stub.search.text.return_value = query
            stub._service.browse = browse
            stub._service._card_sort_key = lambda card: card.record_id
            browse_calls.clear()
            with patch.object(module, "MechanicsGalleryCard"), patch.object(module, "_clear_layout"), \
                    patch.object(module, "plain_label"):
                module.CombatMechanicsCatalogPage._refresh_gallery(stub)
            return [card.title for card in stub._cards], list(browse_calls)

        with overlay(False):
            self.assertEqual(shown(ko), ([], [ko]))
        with overlay(True):
            titles, calls = shown(ko)
        self.assertEqual(titles, [f"{zh}公式"])
        self.assertEqual(calls[0], ko)
        self.assertIn(zh, calls)


class FieldMatchTests(unittest.TestCase):
    """R05: multi-field haystacks match field by field (the text's own whitespace separates the fields)."""

    TERMS = {"暴击率": "치명 확률", "攻击力": "공격력", "困难 积分倍率x3": "어려움 점수 배율x3", "光": "빛", "暗": "암"}

    def test_a_query_word_never_spans_two_fields(self) -> None:
        with custom_terms(self.TERMS), overlay(True), patch.object(search, "_projected", lambda text: None):
            haystack = "暴击率 攻击力".casefold()  # the reviewer's example (warehouse search_text style)
            self.assertEqual(search._search_forms(haystack), ("치명확률\x1f공격력",))
            for query in ("률공", "ㄹㄱ", "확률공격", "ㅎㄹㄱㄱ"):
                with self.subTest(query=query):
                    self.assertFalse(search.matches(haystack, query))
            for query in ("치명확률", "치명 확률", "ㅊㅁㅎㄹ", "공격력", "ㄱㄱㄹ", "확률 공격", "ㅎㄹ ㄱㄱ"):
                with self.subTest(query=query):  # inside a field, or a typed space at the boundary
                    self.assertTrue(search.matches(haystack, query))
            # A key that itself contains a space is one field; standalone keys still translate between fields.
            self.assertEqual(search._search_forms("困难 积分倍率x3"), ("어려움점수배율x3",))
            self.assertTrue(search.matches("困难 积分倍率x3", "어려움점수"))
            self.assertEqual(search._search_forms("光 暗"), ("빛\x1f암",))
            self.assertFalse(search.matches("光 暗", "빛암"))
            self.assertTrue(search.matches("光 暗", "빛 암"))
            # Korean user text (no CJK) is one field since V2-N04, see UserTextMatchTests.
            self.assertTrue(search.matches("메인 팀", "ㅁㅇ"))
            self.assertTrue(search.matches("메인 팀", "메인 팀"))
            self.assertTrue(search.matches("메인 팀", "인팀"))

    def test_real_terms_and_the_warehouse_filter(self) -> None:
        names = sample_names()
        if len(names) < 2:
            self.skipTest("TERMS has too few Korean names")
        (zh_a, ko_a), (zh_b, ko_b) = names[:2]
        haystack = f"{zh_a} {zh_b}".casefold()
        form_a = "".join(search.korean_form(zh_a).casefold().split())
        form_b = "".join(search.korean_form(zh_b).casefold().split())
        bridge = form_a[-1] + form_b[0]
        with overlay(True):
            self.assertTrue(search.matches(haystack, ko_a))
            self.assertTrue(search.matches(haystack, ko_b))
            self.assertTrue(search.matches(haystack, f"{form_a[-1]} {form_b[0]}"))
            if bridge not in form_a and bridge not in form_b:
                self.assertFalse(search.matches(haystack, bridge))
            items = [{"kind": "core", "item_type_id": "core:1", "quality": "gold", "search_text": haystack}]
            self.assertEqual(filter_projected_warehouse_items(items, WarehouseFilterSpec(search=ko_b)), items)
            if bridge not in form_a and bridge not in form_b:
                self.assertEqual(filter_projected_warehouse_items(items, WarehouseFilterSpec(search=bridge)), [])
            # The reviewer's literal example, while TERMS still renders it that way.
            if (search.korean_form("暴击率"), search.korean_form("攻击力")) == ("치명 확률", "공격력"):
                self.assertFalse(search.matches("暴击率 攻击力", "률공"))
                self.assertFalse(search.matches("暴击率 攻击力", "ㄹㄱ"))


class UserTextMatchTests(unittest.TestCase):
    """V2-N04: a text without CJK (a name the user typed: team names, custom role names, tab texts) is one field,
    so its spaces never stop a squashed or initial-consonant query; a text with CJK keeps R05's fields."""

    NAME = "고양이 탐정"
    USER_QUERIES = ("고양이탐정", "ㄱㅇㅇㅌㅈ", "양이탐")

    def member(self) -> tuple[str, str]:
        """A real TERMS name that no USER_QUERIES query finds and whose Korean form does not find NAME."""
        with overlay(True):
            for zh, ko in sample_names(20):
                if not any(search.matches(zh, query) for query in self.USER_QUERIES) and not search.matches(self.NAME, ko):
                    return zh, ko
        self.skipTest("no suitable TERMS name")

    def test_squashed_and_initial_queries_cross_the_spaces_of_user_text(self) -> None:
        with overlay(True):
            self.assertEqual(search._search_forms(self.NAME), ("고양이탐정",))
            for query in ("고양이탐정", "ㄱㅇㅇㅌㅈ", "ㄱㅇㅇ ㅌㅈ", "고양ㅇㅌㅈ", "이탐", "ㅇㅌ", "양이 탐", "고양이 탐정"):
                with self.subTest(query=query):
                    self.assertTrue(search.matches(self.NAME, query))
                    self.assertTrue(name_search.match_pinyin(self.NAME, query))
            for name in ("고양이\u3000탐정", "고양이  탐정", " 고양이\t탐정 ", "Team 고양이 탐정 2"):
                with self.subTest(name=name):
                    self.assertTrue(search.matches(name, "고양이탐정"))
                    self.assertTrue(search.matches(name, "ㄱㅇㅇㅌㅈ"))
            self.assertTrue(search.matches("Team 고양이 탐정 2", "M고양"))  # casefolded; Latin and Hangul together
            self.assertTrue(search.matches("Team 고양이 탐정 2", "ㅌㅈ2"))
            for query in ("탐정고양이", "ㅌㅈㄱㅇㅇ", "고양이탐정단", "뷁"):
                with self.subTest(query=query):
                    self.assertFalse(search.matches(self.NAME, query))
                    self.assertFalse(name_search.match_pinyin(self.NAME, query))
        with overlay(False):  # D-zh: the Korean match is off, match_pinyin is upstream's
            for query in ("고양이탐정", "ㄱㅇㅇㅌㅈ", "고양이 탐정"):
                with self.subTest(inactive=query):
                    self.assertFalse(search.matches(self.NAME, query))
                    self.assertEqual(name_search.match_pinyin(self.NAME, query),
                                     upstream_match_pinyin(self.NAME, query))

    def test_user_text_follows_the_rule_from_before_r05(self) -> None:
        rng = random.Random(2404)
        words = sorted({value for value in data.TERMS.values()
                        if _HANGUL_SYLLABLE.search(value) and not _CJK.search(value) and len(value) <= 12})
        texts = [self.NAME, "메인 팀", "Team 고양이 탐정 2", " 공백  많은\t이름 "]
        texts += [" ".join(rng.sample(words, rng.randint(1, 3))) + rng.choice(("", " 2", " Team", "\u3000팀"))
                  for _ in range(120)]
        checked = 0
        with overlay(True):
            for text in texts:
                squashed = "".join(text.casefold().split())
                queries = {"뷁", "ㄱ", "ㅎㅎ", "가 나"}
                for _ in range(10):
                    start = rng.randrange(len(squashed))
                    piece = squashed[start:start + rng.randint(1, 6)]
                    cut = rng.randint(0, len(piece))
                    queries |= {piece, search.choseong(piece), f"{piece[:cut]} {piece[cut:]}",
                                piece[:cut] + search.choseong(piece[cut:])}
                for query in sorted(query for query in queries if search.is_korean_query(query)):
                    checked += 1
                    self.assertEqual(search.matches(text, query), pre_r05_rule(text, query), (text, query))
        self.assertGreater(checked, 1000)

    def test_game_text_keeps_its_fields(self) -> None:
        """R05 stays for every text with CJK, also when Korean tags (rendered by the ko-KR catalog) are joined in."""
        with custom_terms(FieldMatchTests.TERMS), overlay(True), patch.object(search, "_projected", lambda text: None):
            for query in ("률공", "ㄹㄱ"):
                with self.subTest(query=query):
                    self.assertFalse(search.matches("暴击率 攻击力", query))
            mixed = "暴击率 攻击力 잠김 장착됨"
            self.assertEqual(search._search_forms(mixed), ("치명확률\x1f공격력\x1f잠김\x1f장착됨",))
            for query in ("률공", "ㄹㄱ", "력잠", "김장", "ㄱㅈ"):
                with self.subTest(mixed=query):
                    self.assertFalse(search.matches(mixed, query))
            for query in ("잠김", "ㅈㄱ", "잠김 장착", "ㄱ ㅈ", "공격력"):
                with self.subTest(mixed=query):
                    self.assertTrue(search.matches(mixed, query))
            # The same Korean words without any CJK are user text: one field.
            self.assertEqual(search._search_forms("잠김 장착됨"), ("잠김장착됨",))
            self.assertTrue(search.matches("잠김 장착됨", "김장"))

    def test_real_game_names_never_match_across_fields(self) -> None:
        names = sample_names(40)
        if len(names) < 10:
            self.skipTest("TERMS has too few Korean names")
        rng = random.Random(2405)
        checked = 0
        with overlay(True), patch.object(search, "_projected", lambda text: None):
            for _ in range(150):
                (zh_a, _ko_a), (zh_b, _ko_b) = rng.sample(names, 2)
                haystack = f"{zh_a} {zh_b}".casefold()  # warehouse search_text style
                fields = search._search_forms(haystack)[0].split("\x1f")
                if len(fields) != 2:
                    continue
                left, right = fields
                for size_left, size_right in ((1, 1), (2, 1), (1, 2)):
                    if len(left) < size_left or len(right) < size_right:
                        continue
                    bridge = left[-size_left:] + right[:size_right]
                    for query in (bridge, search.choseong(bridge)):
                        pattern = reference_pattern(query)
                        if not search.is_korean_query(query) or any(pattern.search(field) for field in fields):
                            continue
                        checked += 1
                        self.assertFalse(search.matches(haystack, query), (haystack, query))
                        spaced = f"{query[:size_left]} {query[size_left:]}"  # a typed space crosses the boundary
                        self.assertTrue(search.matches(haystack, spaced), (haystack, spaced))
        self.assertGreater(checked, 100)

    def test_team_axis_dialog_finds_team_names_the_user_typed(self) -> None:
        from src.features.allocation.team_axis.team_axis_dialog import TeamAxisDialog

        zh, ko = self.member()

        def shown(query: str) -> list[str]:
            cards = {self.NAME: MagicMock(), "Team B": MagicMock()}
            stub = MagicMock()
            stub.search.text.return_value = query
            stub._rows = [{"team": types.SimpleNamespace(name=self.NAME, character_ids=()), "card": cards[self.NAME]},
                          {"team": types.SimpleNamespace(name="Team B", character_ids=(1001,)), "card": cards["Team B"]}]
            stub._names = {1001: zh}
            TeamAxisDialog._filter_rows(stub)  # team_axis_dialog.py:182: match_pinyin(team.name, query) or members
            return [name for name, card in cards.items() if card.setVisible.call_args.args[0]]

        with overlay(True):
            for query in self.USER_QUERIES:
                with self.subTest(query=query):
                    self.assertEqual(shown(query), [self.NAME])
            self.assertEqual(shown(ko), ["Team B"])  # a member's Korean name still finds its team
        with overlay(False):
            self.assertEqual(shown("고양이탐정"), [])
            self.assertEqual(shown(self.NAME), [self.NAME])  # upstream's own substring test

    def test_role_tabs_find_names_the_user_typed(self) -> None:
        import src.features.official_role.role_shell as module
        from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget

        qt_app()
        zh, ko = self.member()
        host = QWidget()
        self.addCleanup(host.deleteLater)
        window = types.SimpleNamespace(
            text_catalog=types.SimpleNamespace(render=lambda key, **_kwargs: key), my_role_form_widget=host,
            my_role_form_layout=QVBoxLayout(host), official_role_search=QLineEdit(host))
        roles = [{"character_id": 1001, "name_zh": zh}, {"character_id": 1002, "name_zh": self.NAME}]
        with patch.object(module, "_populate_role_tab"):
            module._apply_role_index(window, roles)
            tabs = window.official_role_tabs

            def shown(query: str) -> list[str]:
                window.official_role_search.setText(query)  # textChanged -> filter_tabs (role_shell.py:593)
                return [tabs.tabText(index) for index in range(tabs.count()) if tabs.isTabVisible(index)]

            with overlay(True):
                for query in self.USER_QUERIES:
                    with self.subTest(query=query):
                        self.assertEqual(shown(query), [self.NAME])
                self.assertEqual(shown(ko), [zh])
            with overlay(False):
                self.assertEqual(shown("고양이탐정"), [])
                self.assertEqual(shown(self.NAME), [self.NAME])
                self.assertEqual(shown(""), [zh, self.NAME])


class _CountingReader:
    """StaticCatalogReleaseReader stand-in: a fixed release; counts the per-call release checks."""

    def __init__(self) -> None:
        self.checks = 0

    def freeze(self, path):
        return StaticCatalogRelease(database_path=Path(path), dataset_id="test", schema_version=1,
                                    importer_version=1, built_at_utc="2026-01-01T00:00:00Z",
                                    source_payloads_omitted=False)

    def ensure_unchanged(self, release) -> None:
        self.checks += 1


class _ListProvider:
    """A provider of the 2.4.0 contract that searches its titles by substring and records every call."""

    def __init__(self, key: str, order: int, titles: list[str]) -> None:
        self.domain = CatalogDomain(key, key, "", order)
        self.items = [CatalogItem(key, f"{key}-{index}", title) for index, title in enumerate(titles)]
        self.calls: list[tuple[str, int, int]] = []

    def search(self, release, *, query, offset, limit):
        self.calls.append((query, offset, limit))
        needle = query.strip()
        found = [item for item in self.items if needle in item.title]
        return CatalogPage(items=tuple(found[offset:offset + limit]), total=len(found), offset=offset, limit=limit)

    def detail(self, release, record_id):
        return None

    def close(self) -> None:
        pass


class PagedCatalogSearchTests(unittest.TestCase):
    """R02/R06: the static-catalog search over a Korean query's terms, through upstream's real StaticCatalogService.

    Fixed TERMS: "가나" stands for 甲名, 乙名 and 丙名 (three terms plus the query itself).
    """

    TERMS = {"甲名": "가나 하나", "乙名": "가나 둘", "丙名": "가나 셋", "丁名": "다른 이름"}

    def setUp(self) -> None:
        from src.features.static_catalog.controller import StaticCatalogController
        from src.services.static_catalog.service import StaticCatalogService

        stack = ExitStack()
        # Categories fix the candidate order: character (甲名), fork (乙名), suit (丙名).
        stack.enter_context(custom_terms(self.TERMS, {"甲名": "character", "乙名": "fork", "丙名": "suit", "丁名": "item"}))
        stack.enter_context(overlay(True))
        self.addCleanup(stack.close)
        self.controller_type = StaticCatalogController
        self.service_type = StaticCatalogService

    def build(self, rows: int = 500, *, domains=("skills",)):
        titles = ([f"甲名 条目 {i}" for i in range(rows)] + [f"乙名 条目 {i}" for i in range(rows)]
                  + [f"丙名 条目 {i}" for i in range(3)] + ["丁名 条目", "无关条目"])
        providers = [_ListProvider(key, 10 * (index + 1), titles) for index, key in enumerate(domains)]
        reader = _CountingReader()
        service = self.service_type(static_database_path=OVERLAY / "no-such-file.sqlite3", providers=providers,
                                    release_reader=reader)
        controller = self.controller_type(service)
        controller.request  # frozen once, as the page does
        return controller, providers, reader

    def test_terms(self) -> None:
        self.assertEqual(search.catalog_terms("가나"), ("甲名", "乙名", "丙名", "가나"))
        self.assertEqual(search.catalog_terms("甲名"), ("甲名",))
        with overlay(False):
            self.assertEqual(search.catalog_terms("가나"), ("가나",))

    def test_one_read_per_term_whatever_the_result_size(self) -> None:
        for rows in (60, 500, 5000):
            with self.subTest(rows=rows):
                controller, (provider,), reader = self.build(rows)
                page = controller.search(domain_key="skills", query="가나", offset=0)
                # One read per term (offset + limit rows each) and one release check: nothing pages through rows.
                self.assertEqual(provider.calls, [("甲名", 0, 50), ("乙名", 0, 50), ("丙名", 0, 50), ("가나", 0, 50)])
                self.assertEqual(reader.checks, 1)
                self.assertEqual([item.title for item in page.items], [f"甲名 条目 {i}" for i in range(50)])
                self.assertEqual(page.total, 2 * rows + 3)
                self.assertIsInstance(page, CatalogPage)

    def test_paging_reads_only_the_rows_it_needs_and_reuses_the_merge(self) -> None:
        controller, (provider,), reader = self.build(120)
        controller.search(domain_key="skills", query="가나", offset=0)
        provider.calls.clear()
        second = controller.search(domain_key="skills", query="가나", offset=50)
        self.assertEqual(provider.calls, [("甲名", 50, 50)])
        self.assertEqual([item.title for item in second.items], [f"甲名 条目 {i}" for i in range(50, 100)])
        provider.calls.clear()
        third = controller.search(domain_key="skills", query="가나", offset=100)
        # The rest of 甲名 (one read), then 乙名's buffered first page: no read for it.
        self.assertEqual(provider.calls, [("甲名", 100, 50)])
        self.assertEqual([item.title for item in third.items],
                         [f"甲名 条目 {i}" for i in range(100, 120)] + [f"乙名 条目 {i}" for i in range(30)])
        provider.calls.clear()
        again = controller.search(domain_key="skills", query="가나", offset=0)  # paging back: cached merge
        self.assertEqual(provider.calls, [])
        self.assertEqual([item.title for item in again.items], [f"甲名 条目 {i}" for i in range(50)])
        self.assertEqual(reader.checks, 4)  # the frozen release is still checked once per search call
        self.assertEqual(again.total, 243)
        controller.refresh_release()  # a new frozen release never reuses merged rows
        controller.search(domain_key="skills", query="가나", offset=0)
        self.assertEqual(len(provider.calls), 4)

    def test_global_search_reads_every_provider_once_per_term(self) -> None:
        controller, providers, reader = self.build(80, domains=("skills", "effects"))
        page = controller.search(domain_key="", query="가나", offset=0)
        for provider in providers:
            self.assertEqual(provider.calls, [("甲名", 0, 50), ("乙名", 0, 50), ("丙名", 0, 50), ("가나", 0, 50)])
        self.assertEqual(reader.checks, 1)
        self.assertEqual(page.total, 2 * (2 * 80 + 3))
        # Upstream's global order inside a term: title, then domain, then record id.
        self.assertEqual([(item.title, item.domain_key) for item in page.items[:4]],
                         [("甲名 条目 0", "effects"), ("甲名 条目 0", "skills"),
                          ("甲名 条目 1", "effects"), ("甲名 条目 1", "skills")])

    def test_chinese_query_is_the_upstream_call(self) -> None:
        controller, (provider,), reader = self.build(60)
        page = controller.search(domain_key="skills", query="甲名", offset=0)
        self.assertEqual(provider.calls, [("甲名", 0, 50)])
        self.assertEqual((page.total, len(page.items), reader.checks), (60, 50, 1))
        self.assertEqual(controller._ko_results, {})

    def test_time_budget_stops_adding_terms_and_paging_stays_consistent(self) -> None:
        now = [0.0]
        reads = []

        def fetch(term, offset, limit):  # every read "takes" 0.1 s
            reads.append((term, offset, limit))
            now[0] += 0.1
            found = [CatalogItem("skills", f"{term}-{i}", f"{term} {i}") for i in range(70)]
            return CatalogPage(items=tuple(found[offset:offset + limit]), total=len(found), offset=offset, limit=limit)

        cache = OrderedDict()
        page = search.search_expanded_pages(fetch, "가나", offset=0, limit=50, key=lambda item: item.record_id,
                                            cache=cache, cache_key="k", budget=0.25, clock=lambda: now[0])
        # 甲名 (0.1 s), then 乙名 (0.1 + 0.1 <= 0.25), then 丙名 would end at 0.3 > 0.25: left out.
        self.assertEqual(reads, [("甲名", 0, 50), ("乙名", 0, 50)])
        self.assertEqual(page.total, 140)
        self.assertEqual(cache["k"].dropped, ("丙名", "가나"))
        reads.clear()
        last = search.search_expanded_pages(fetch, "가나", offset=100, limit=50, key=lambda item: item.record_id,
                                            cache=cache, cache_key="k", budget=0.25, clock=lambda: now[0])
        # Only the rest of the kept terms (jumping to rows 100-150 needs 甲名's tail too); dropped terms stay out.
        self.assertEqual(reads, [("甲名", 50, 100), ("乙名", 50, 50)])
        self.assertEqual([item.record_id for item in last.items], [f"乙名-{i}" for i in range(30, 70)])
        self.assertEqual(last.total, 140)
        # The first term is always read, even when it alone exceeds the budget.
        reads.clear()
        search.search_expanded_pages(fetch, "가나", offset=0, limit=50, key=lambda item: item.record_id,
                                     budget=0.0, clock=lambda: now[0])
        self.assertEqual(reads, [("甲名", 0, 50)])

    def test_cache_is_bounded(self) -> None:
        cache = OrderedDict()

        def fetch(term, offset, limit):
            return CatalogPage(items=(), total=0, offset=offset, limit=limit)

        for index in range(search.CATALOG_CACHE_SIZE + 5):
            search.search_expanded_pages(fetch, "가나", offset=0, limit=50, key=id, cache=cache, cache_key=index)
        self.assertEqual(len(cache), search.CATALOG_CACHE_SIZE)
        self.assertEqual(next(iter(cache)), 5)


class RankingTests(unittest.TestCase):
    """R06: a domain's own names first; covering words stand for many names at once."""

    def test_domain_categories_rank_first(self) -> None:
        terms = {"甲角": "가 몬스터", "甲技": "가 스킬", "甲物": "가 아이템"}
        categories = {"甲角": "monster", "甲技": "skill", "甲物": "item"}
        with custom_terms(terms, categories), overlay(True):
            self.assertEqual(search.catalog_terms("가")[:3], ("甲角", "甲物", "甲技"))  # plain category order
            self.assertEqual(search.catalog_terms("가", domain="skills")[0], "甲技")
            self.assertEqual(search.catalog_terms("ㄱ", domain="equipment")[0], "甲物")
            self.assertEqual(search.expand_query("ㄱ", domain="skills")[1], "甲技")

    def test_a_broader_later_term_replaces_the_names_it_contains(self) -> None:
        terms = {"零和博弈": "제로섬 게임", "零示": "제로 시야", "零": "제로", "零件": "부품"}
        categories = {"零和博弈": "skill", "零示": "resonance", "零": "character", "零件": "item"}
        with custom_terms(terms, categories), overlay(True):
            # effects ranks skill/resonance names before the character 零; 零 finds all their rows, so it is read
            # once, in the first name's place.
            self.assertEqual(search._rank_candidates("제로", "effects")[0][0], "零和博弈")
            self.assertEqual(search.catalog_terms("제로", domain="effects"), ("零", "제로"))
            self.assertEqual(search.catalog_terms("제로"), ("零", "제로"))

    def test_real_character_domain_reads_every_character_first(self) -> None:
        with overlay(True):
            for query in ("ㄱ", "ㅇ", "ㄴ", "ㅈ"):
                with self.subTest(query=query):
                    terms = search.catalog_terms(query, domain="character", limit=None)[:-1]
                    characters = [key for key, _tier in search._rank_candidates(search._normalise_query(query))
                                  if data.CATEGORIES.get(key) == "character"]
                    head = terms[:len(characters)]
                    # every character name (or a shorter term contained in it) comes before any other name
                    for name in characters:
                        self.assertTrue(any(term in name for term in head), (name, head))

    def test_covering_word(self) -> None:
        terms = {"伤害增加": "피해 증가", "暴击伤害": "치명 피해", "光属性伤害": "빛속성 피해", "直伤": "직접 피해"}
        with custom_terms(terms), overlay(True):
            self.assertEqual(search.catalog_terms("피해"), ("伤害", "直伤", "피해"))
        # One translation that renders 伤害 otherwise, or leaves it Chinese inside Korean, and the word is no
        # longer a safe stand-in: every name is searched on its own.
        for other in ({"受到伤害": "받는 대미지"}, {"伤害测试": "伤害 테스트"}):
            with self.subTest(other=other), custom_terms({**terms, **other}), overlay(True):
                self.assertEqual(set(search.catalog_terms("피해")), {*terms, "피해"})
        # A text kept in Chinese on purpose (value == key: Exe kit names, descriptions without a Korean source)
        # translates nothing, so it does not count against the word.
        with custom_terms({**terms, "造成伤害的描述，保留中文。": "造成伤害的描述，保留中文。"}), overlay(True):
            self.assertEqual(search.catalog_terms("피해"), ("伤害", "直伤", "피해"))

    def test_merge_expanded_uses_every_term(self) -> None:
        terms = {f"名{index:03d}": f"가나 {index:03d}" for index in range(200)}
        seen = []
        with custom_terms(terms), overlay(True):
            search.merge_expanded(lambda term: seen.append(term) or (), "가나")
        self.assertEqual(seen[0], "가나")
        self.assertEqual(len(seen), 201)  # in-memory filters get every candidate (no cap)


# Placeholders whose ko-KR text promises Korean (or pinyin) search, and where their filter lives.
_DELEGATES = {
    "src/features/inventory/warehouse/controller.py": "src/domain/inventory/warehouse_filter.py",
    "src/features/static_catalog/page.py": "src/features/static_catalog/controller.py",
    "src/features/toolbox/cultivation/history/history_view.py":
        "src/storage/sqlite/progression/cultivation_history_dao.py",
    "src/features/identification/dialogs.py": "src/ui/common/widgets.py",
}
_MECHANISMS = (
    ("match_pinyin(", "match_pinyin (src/domain/names/name_search.py)"),
    ("_match_pinyin(", "match_pinyin (src/domain/names/name_search.py)"),
    ("_ko_matches(", "i18n_search.matches"),
    ("_ko_merge_expanded(", "i18n_search.merge_expanded"),
    ("_ko_search_pages(", "i18n_search.search_expanded_pages"),
)


def placeholder_audit() -> list[dict]:
    pack_path = WORK / "l10n-240" / "packs" / "ko-KR.json"
    pack = json.loads(pack_path.read_text(encoding="utf-8"))["messages"]
    base_path = WORK / "official240" / "app" / "_internal" / "assets" / "locales" / "zh-CN.json"
    base = json.loads(base_path.read_text(encoding="utf-8"))["messages"] if base_path.is_file() else {}
    def promise(key: str) -> str:
        text = str(pack.get(key, ""))
        korean = "한글" in text and "검색" in text  # "(한글·병음 지원)", "이름(한글/중국어)"
        pinyin = "拼音" in str(base.get(key, ""))  # zh "（支持拼音）"
        return "korean+pinyin" if korean and pinyin else "korean" if korean else "pinyin" if pinyin else "none"

    # The other static-catalog search boxes make no promise but get Korean search too.
    extra = ("ui.static_catalog.build_gallery.search_2", "ui.static_catalog.build_gallery.search_edit",
             "ui.static_catalog.build_browser.browser_search", "ui.static_catalog.resizeevent.search")
    keys = sorted({key for key in pack if promise(key) != "none"} | {key for key in extra if key in pack})
    sources = {path.relative_to(OVERLAY).as_posix(): path.read_text(encoding="utf-8")
               for path in (OVERLAY / "src").rglob("*.py")}
    rows = []
    for key in keys:
        users = sorted(rel for rel, text in sources.items() if f"'{key}'" in text or f'"{key}"' in text)
        for rel in users:
            target = _DELEGATES.get(rel, rel)
            mechanisms = sorted({label for token, label in _MECHANISMS if token in sources.get(target, "")})
            rows.append({"key": key, "ko": pack[key], "zh": base.get(key, ""), "promise": promise(key),
                         "file": rel, "filter": target, "korean_search": mechanisms})
    return rows


class PlaceholderCoverageTests(unittest.TestCase):
    def test_every_korean_search_placeholder_has_a_korean_filter(self) -> None:
        if not (WORK / "l10n-240" / "packs" / "ko-KR.json").is_file():
            self.skipTest("ko-KR pack not available")
        rows = placeholder_audit()
        self.assertGreaterEqual(len({row["key"] for row in rows if row["promise"] != "none"}), 10)
        missing = [row for row in rows if not row["korean_search"]]
        self.assertEqual(missing, [])
        pages = {row["file"] for row in rows}
        for page in ("characters", "equipment", "forks", "monsters", "mechanics"):
            self.assertIn(f"src/features/static_catalog/domain_pages/{page}/page.py", pages)
        report = OVERLAY / "reports" / "search_placeholders.json"
        report.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(rows, ensure_ascii=False, indent=1) + "\n"
        if not report.is_file() or report.read_text(encoding="utf-8") != payload:
            report.write_text(payload, encoding="utf-8", newline="\n")

    def test_page_edits_are_marked_and_bound_to_i18n_search(self) -> None:
        files = {
            "src/domain/names/name_search.py": "_korean_match",
            "src/features/static_catalog/domain_pages/characters/page.py": "_ko_matches",
            "src/features/static_catalog/domain_pages/equipment/page.py": "_ko_matches",
            "src/features/static_catalog/domain_pages/forks/page.py": "_ko_matches",
            "src/features/static_catalog/domain_pages/monsters/page.py": "_ko_matches",
            "src/features/static_catalog/domain_pages/mechanics/page.py": "_ko_merge_expanded",
            "src/features/static_catalog/controller.py": "_ko_search_pages",
            "src/domain/inventory/warehouse_filter.py": "_ko_matches",
            "src/features/inventory/warehouse/display/cards.py": "_ko_matches",
        }
        for rel, name in files.items():
            with self.subTest(file=rel):
                text = (OVERLAY / rel).read_text(encoding="utf-8")
                ast.parse(text)
                lines = [line for line in text.splitlines() if name in line]
                self.assertTrue(lines)
                self.assertTrue(any("# KO overlay" in line for line in lines))


if __name__ == "__main__":
    unittest.main()
