# KO overlay: Korean-capable share images (font fallback and term translation).
"""Share images with Hangul: per-run Malgun Gothic fallback, translation chain, zh-CN pixel identity.

Run: testenv python -B -m unittest tests.test_share_ko   (cwd = overlay-240, QT_QPA_PLATFORM=offscreen)

Share textures/fonts are read from the extracted official 2.4.0 install (``work/official240/app/_internal``) or the
upstream clone; tests skip when neither is present.  Upstream's renderers are loaded from the upstream clone
(``work/upstream``, 2.4.0) to compare zh-CN output with upstream's:

* text MiSans covers: byte-identical PNGs (ZhCnIdentityTests);
* text with glyphs MiSans lacks (coordinator decision D-zh: the Malgun fallback stays on in every UI language):
  only those glyphs change, drawn with Malgun Gothic instead of upstream's missing-glyph boxes, inside that one
  text's line, at full size (ZhCnFallbackTests).

The loadout image's awakening badge (decision "share badge") reads 'Lv.N' in ko-KR instead of upstream's 'N觉',
whole and at upstream's size, and stays upstream's in zh-CN (AwakeningBadgeTests).

Sample PNGs (loadout and practice, Korean and Chinese, and two sheets of awakening-badge crops) are renders of the
NTEUID panel artwork: they are written only to ``reports/tmp/share_samples`` (git-ignored, outside the tracked
tree, never committed or published) with a ``manifest.json`` of their SHA-256 and sizes;
``reports/share_report.json`` keeps only those hashes and sizes.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import os
import re
import sys
import tempfile
import types
import unittest
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

OVERLAY = Path(__file__).resolve().parents[1]
WORK = OVERLAY.parent
if sys.path[:1] != [str(OVERLAY)]:
    sys.path.insert(0, str(OVERLAY))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image, ImageChops, ImageDraw  # noqa: E402

from src import i18n_data_ko as data  # noqa: E402
import src.integrations.sharing.loadout_share_assets as assets_module  # noqa: E402
import src.integrations.sharing.loadout_share_image as loadout  # noqa: E402
import src.integrations.sharing.practice_share_image as practice  # noqa: E402
from src.domain.sharing.loadout_share import LoadoutSharePanel, ShareEquipment, ShareStat  # noqa: E402
from src.domain.sharing.practice_share import PracticeEntry, PracticeSharePanel, PracticeValue  # noqa: E402

# NTEUID artwork renders: git-ignored scratch only (reports/tmp/ is in .gitignore and skipped by run_all's tree check).
SAMPLES = OVERLAY / "reports" / "tmp" / "share_samples"
CREDIT = "Wuyi / NTEUID"
_HANGUL = re.compile("[\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3]")
_CJK = re.compile("[\u4e00-\u9fff]")


def _asset_root() -> Path | None:
    for root in (WORK / "official240" / "app" / "_internal", WORK / "upstream"):
        if (root / "assets" / "loadout_share" / "manifest.json").is_file() and (root / "assets" / "app_icon.png").is_file():
            return root
    return None


ASSETS = _asset_root()
MALGUN = loadout._fallback_font_path()


def _load_upstream(name: str, relative: str, replacements=()) -> types.ModuleType | None:
    path = WORK / "upstream" / relative
    if not path.is_file():
        return None
    source = path.read_text(encoding="utf-8")
    for old, new in replacements:
        source = source.replace(old, new)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


UPSTREAM_LOADOUT = _load_upstream("upstream_loadout_share_image", "src/integrations/sharing/loadout_share_image.py")
UPSTREAM_PRACTICE = _load_upstream(
    "upstream_practice_share_image", "src/integrations/sharing/practice_share_image.py",
    (("from src.integrations.sharing.loadout_share_image import", "from upstream_loadout_share_image import"),),
) if UPSTREAM_LOADOUT is not None else None


@contextmanager
def shipped_assets():
    """Point every share module at the shipped assets (bundled_root is resolved from ``src`` otherwise)."""
    with ExitStack() as stack:
        for module in (assets_module, loadout, practice, UPSTREAM_LOADOUT, UPSTREAM_PRACTICE):
            if module is not None:
                stack.enter_context(patch.object(module, "bundled_root", lambda: ASSETS))
        yield


class _TermTranslator:
    """Stand-in for ``src.i18n_display.tr``: TERMS longest match; EXACT_ONLY keys (and every single-character
    key) only when they stand alone, STRICT_KEYS also at a non-word boundary (the display layer's rules)."""

    def __init__(self) -> None:
        terms = {key: value for key, value in data.TERMS.items() if isinstance(key, str) and key}
        standalone = (set(data.EXACT_ONLY) | {key for key in terms if len(key) == 1}) & terms.keys()
        strict = set(data.STRICT_KEYS) & standalone
        multi = sorted((key for key in terms if key not in standalone), key=len, reverse=True)
        self.terms = terms
        self.pattern = re.compile("|".join(re.escape(key) for key in multi)) if multi else None
        loose = "|".join(re.escape(key) for key in sorted(standalone - strict, key=lambda k: (-len(k), k)))
        tight = "|".join(re.escape(key) for key in sorted(strict, key=lambda k: (-len(k), k)))
        self.loose = re.compile(f"(?<![\\u4e00-\\u9fff])(?:{loose})(?![\\u4e00-\\u9fff])") if loose else None
        self.strict = re.compile(
            f"(?<![\\w\\u4e00-\\u9fff\\uac00-\\ud7a3])(?:{tight})(?![\\w\\u4e00-\\u9fff\\uac00-\\ud7a3])"
        ) if tight else None

    def __call__(self, text):
        if not isinstance(text, str) or not _CJK.search(text):
            return text
        hit = self.terms.get(text)
        if hit is not None:
            return hit
        out = self.pattern.sub(lambda m: self.terms[m.group(0)], text) if self.pattern else text
        for regex in (self.loose, self.strict):
            if regex is not None and _CJK.search(out):
                out = regex.sub(lambda m: self.terms[m.group(0)], out)
        return out


_TRANSLATOR = _TermTranslator()


def _probe_term() -> str | None:
    return next((key for key, value in data.TERMS.items()
                 if data.CATEGORIES.get(key) == "character" and len(key) > 1 and _HANGUL.search(value)), None)


@contextmanager
def overlay(active: bool):
    """Real ``src.i18n_display`` (is_active patched) when its ``tr`` then translates, else a fake module."""
    real = None
    try:
        real = importlib.import_module("src.i18n_display")
    except Exception:
        real = None
    probe = _probe_term()
    if real is not None and callable(getattr(real, "tr", None)) and callable(getattr(real, "is_active", None)):
        with patch.object(real, "is_active", lambda: True):
            try:
                usable = probe is None or real.tr(probe) == data.TERMS[probe]
            except Exception:
                usable = False
        if usable:
            with patch.object(real, "is_active", lambda: active):
                yield real
            return
    fake = types.ModuleType("src.i18n_display")
    fake.is_active = lambda: active
    fake.tr = lambda text: _TRANSLATOR(text) if active else text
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
def ko_projection():
    """Upstream's ``display_projection.project`` over the ko-KR pack, without installing its Qt hooks.

    Yields the projection callable (what the share dialog passes to ``share_text_translation``) or None when the
    pack or the base catalog is not available.
    """
    pack = WORK / "l10n-240" / "packs" / "ko-KR.json"
    if ASSETS is None or not pack.is_file():
        yield None
        return
    import src.ui.common.display_projection as projection
    from src.domain.localization.catalog import make_catalog
    from src.integrations.preferences.locale_files import read_catalog_file

    # Built here instead of through locale_files' cached loaders, so no shared cache is touched.
    base = make_catalog(read_catalog_file(ASSETS / "assets" / "locales" / "zh-CN.json"))
    catalog = make_catalog(json.loads(pack.read_text(encoding="utf-8")), base=base)
    keys: dict[str, str] = {}
    for key, text in sorted(base.messages.items(),
                            key=lambda row: (not row[0].startswith("common."), len(row[0]), row[0])):
        if text.strip() and not base.parameters[key]:  # same rule as locale_files.literal_keys()
            keys.setdefault(base.render(key), key)
    with patch.object(projection, "bundled_text_catalog", lambda: base):
        templates = projection._compile_templates(frozenset())
    with patch.object(projection, "_active", catalog), patch.object(projection, "_keys", keys), \
            patch.object(projection, "_templates", templates):
        projection._project_cached.cache_clear()
        try:
            yield projection.project
        finally:
            projection._project_cached.cache_clear()


def _names(category: str, count: int) -> list[str]:
    names = [key for key, value in data.TERMS.items()
             if data.CATEGORIES.get(key) == category and 1 < len(key) <= 8 and _HANGUL.search(value)
             and not re.search("[A-Za-z0-9\\s]", key)]
    return names[:count]


def chinese_loadout_panel(count: int = 3, **changes) -> LoadoutSharePanel:
    panel = LoadoutSharePanel(
        role_name="示例角色", slot_name="备用槽位", score=246.8, grade="SS",
        # The awakening value as upstream's share service writes it: '<level>觉' (the dialog passes no catalog).
        score_source="方案冻结评分", cultivation=(ShareStat("角色等级", "80 · 配置"), ShareStat("觉醒", "3觉")),
        attributes=(ShareStat("攻击力", "2,160"), ShareStat("暴击率", "68.2%", True), ShareStat("暴击伤害", "150.4%")),
        skills=(ShareStat("普攻", "Lv.10"), ShareStat("技能", "Lv.9")), fork_name="示例弧盘",
        fork_description="Lv.80 · 精炼 1", fork_icon=None, portrait=None, avatar=None,
        equipment=tuple(ShareEquipment(
            name=f"装备 {index}", kind="空幕" if index == 0 else "驱动", score=30.5 if index else None, grade="A",
            icon=None, main_stats=(ShareStat("攻击力", "10%"),),
            sub_stats=(ShareStat("暴击率", "3.2%", True), ShareStat("暴击伤害", "6.4%", True, locked=True)),
            virtual=index == 2,
        ) for index in range(count)), notes=("布局验证用示例数据",),
        fork_stats=(ShareStat("基础攻击力", "570"), ShareStat("暴击率", "24%")), fork_level=80, fork_refinement=3,
        likeability_level=10, loadout_kind="游戏配装",
    )
    return replace(panel, **changes) if changes else panel


def korean_loadout_panel() -> LoadoutSharePanel:
    """Chinese game names from TERMS (the KO term pass turns them Korean), plus a user-typed Korean slot name."""
    characters = _names("character", 2) or ["示例角色"]
    forks = _names("fork", 1) or ["示例弧盘"]
    suits = _names("suit", 3) or ["装备"]
    stats = _names("stat", 6) or ["攻击力"]
    stat = lambda index: stats[index % len(stats)]  # noqa: E731
    return chinese_loadout_panel(
        role_name=characters[-1], slot_name="내 슬롯 2", fork_name=forks[0],
        attributes=tuple(ShareStat(stat(i), value, i == 1) for i, value in enumerate(("2,160", "68.2%", "150.4%", "1,024"))),
        fork_stats=(ShareStat(stat(0), "570"), ShareStat(stat(1), "24%")),
        equipment=tuple(ShareEquipment(
            name=suits[index % len(suits)], kind="空幕" if index == 0 else "驱动", score=30.5, grade="S", icon=None,
            main_stats=(ShareStat(stat(index), "10%"),),
            sub_stats=(ShareStat(stat(index + 1), "3.2%", True), ShareStat(stat(index + 2), "6.4%")),
        ) for index in range(3)),
    )


def practice_panel(korean: bool) -> PracticeSharePanel:
    characters = (_names("character", 3) if korean else []) or ["示例角色", "示例二", "示例三"]
    forks = (_names("fork", 2) if korean else []) or ["示例弧盘", "另一弧盘"]
    rows = []
    for index, name in enumerate(characters):
        rows.append(PracticeEntry(
            index + 1, name, PracticeValue("90"), PracticeValue("6", index == 1), PracticeValue("10"),
            (PracticeValue("10"), PracticeValue("9", True), PracticeValue("8"), PracticeValue("7")),
            fork_name=forks[index % len(forks)], fork_refinement=PracticeValue(str(index + 1)),
            score=246.8 - index * 40, grade=("ACE", "SS", "A")[index % 3], active_set_count=4 - index,
        ))
    rows.append(PracticeEntry(99, characters[0] + ("" if korean else "（未知）")))
    if not korean:  # long Chinese names exercise upstream's truncation path, which must stay byte-identical
        rows.append(PracticeEntry(100, "非常非常非常非常非常长的角色名字", fork_name="很长很长很长很长很长的弧盘名称",
                                  fork_refinement=PracticeValue("5", True), score=12.5, grade="D"))
    return PracticeSharePanel(tuple(rows))


@contextmanager
def recorded_draws():
    """Record (text, font) for every ImageDraw.text call while rendering."""
    calls: list[tuple[str, object]] = []
    original = ImageDraw.ImageDraw.text

    def recording(self, xy, text, *args, **kwargs):
        font = kwargs.get("font", args[1] if len(args) > 1 else None)
        calls.append((text, font))
        return original(self, xy, text, *args, **kwargs)

    with patch.object(ImageDraw.ImageDraw, "text", recording):
        yield calls


def _pixels(data_bytes: bytes) -> Image.Image:
    with Image.open(BytesIO(data_bytes)) as image:
        return image.convert("RGB")


def _write_sample(name: str, payload: bytes) -> dict:
    """Write one review render into the git-ignored sample folder; returns its manifest row."""
    SAMPLES.mkdir(parents=True, exist_ok=True)
    target = SAMPLES / name
    if not target.is_file() or target.read_bytes() != payload:
        target.write_bytes(payload)
    with Image.open(BytesIO(payload)) as image:
        size = [image.width, image.height]
    return {"name": name, "sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload), "size": size}


def _line_box(before: bytes, after: bytes) -> tuple[int, int, int, int] | None:
    """Bounding box of the pixels that differ between two renders (None when they are identical)."""
    return ImageChops.difference(_pixels(before), _pixels(after)).getbbox()


@contextmanager
def recorded_lines(module):
    """Every ``_text`` line of a render through ``module`` (loadout or practice), in drawing order.

    Each line: xy, given (the text handed to ``_text``), size, kwargs, then drawn and font (what ``_draw_text``
    drew after projection, term pass, shrink and cut).
    """
    lines: list[dict] = []
    text, draw_text = module._text, loadout._draw_text

    def texting(draw, xy, value, size, *args, **kwargs):
        lines.append({"xy": tuple(xy), "given": value, "size": size, "kwargs": dict(kwargs)})
        return text(draw, xy, value, size, *args, **kwargs)

    def drawing(draw, xy, value, font, fill, anchor):
        if lines and "drawn" not in lines[-1]:
            lines[-1].update(drawn=value, font=font)
        return draw_text(draw, xy, value, font, fill, anchor)

    with patch.object(module, "_text", texting), patch.object(loadout, "_draw_text", drawing):
        yield lines


# Awakening badge (decision "share badge"): upstream's _hero pastes the 63x48 'jue' texture and centres the
# awakening value on it with _text(..., 26, width=59, anchor="mm").
BADGE_SIZE, BADGE_WIDTH = 26, 59
# The awakening levels 0..6, written the way upstream's share service writes them ('<level>觉', plus the source
# suffix that _level strips).
BADGE_VALUES = tuple(f"{level}觉" + ("", " · 配置", " · 模板")[level % 3] for level in range(7))
ZH_BADGE_VALUES = ("0觉", "3觉", "1觉 · 配置", "—")
_BADGE_RENDERS: dict[tuple[str, str], dict] = {}


def _with_awakening(panel: LoadoutSharePanel, value: str) -> LoadoutSharePanel:
    rows = tuple(row for row in panel.cultivation if "觉醒" not in row.label)
    return replace(panel, cultivation=(*rows, ShareStat("觉醒", value)))


def _d_rules_jue(text):
    """A term pass that also applies the D-rules wording '{n}觉 = Lv.{n} 각성' to a whole value."""
    match = re.fullmatch("([0-9]+)觉", text) if isinstance(text, str) else None
    return f"Lv.{match.group(1)} 각성" if match else text


def _badge_render(variant: str, value: str) -> dict:
    """One real loadout render with the awakening value ``value`` (cached for the run).

    Returns {"png", "badge", "texts"}: badge = the _text line drawn on the 'jue' texture plus that texture's box
    (left, top, right, bottom); texts = every drawn text.  Variants:
    'ko'        ko-KR as the share dialog renders it (upstream's projection over the ko-KR pack, KO term pass);
    'ko-blank'  the same with the badge text left empty (the reference the badge ink is measured against);
    'ko-upstream-value'  ko-KR handing the badge upstream's value, as e4e04d0 did;
    'ko-term-pass', 'ko-term-pass-upstream-value'  ko-KR with a term pass that also applies '{n}觉 = Lv.{n} 각성';
    'zh'        the overlay inactive (zh-CN);  'upstream'  upstream 2.4.0's own renderer.
    """
    key = (variant, value)
    if key in _BADGE_RENDERS:
        return _BADGE_RENDERS[key]
    korean = variant.startswith("ko")
    panel = _with_awakening(korean_loadout_panel() if korean else chinese_loadout_panel(), value)
    with ExitStack() as stack:
        stack.enter_context(shipped_assets())
        if variant == "upstream":
            result = {"png": UPSTREAM_LOADOUT.render_loadout_share_png(panel), "badge": {}, "texts": []}
        else:
            module = stack.enter_context(overlay(korean))
            project = stack.enter_context(ko_projection()) if korean else None
            if variant.startswith("ko-term-pass"):
                plain = module.tr
                stack.enter_context(patch.object(module, "tr", lambda text: _d_rules_jue(plain(text))))
            if variant.endswith("upstream-value"):
                stack.enter_context(patch.object(loadout, "_awakening_badge", lambda text: text))
            elif variant == "ko-blank":
                stack.enter_context(patch.object(loadout, "_awakening_badge", lambda text: ""))
            found: dict = {}
            paste = loadout._paste

            def pasting(canvas, name, xy, size=None):
                if name == "jue":
                    found.update(box=(xy[0], xy[1], xy[0] + size[0], xy[1] + size[1]), index=len(lines))
                return paste(canvas, name, xy, size)

            lines = stack.enter_context(recorded_lines(loadout))
            stack.enter_context(patch.object(loadout, "_paste", pasting))
            stack.enter_context(loadout.share_text_translation(project))  # what the share dialog's worker does
            png = loadout.render_loadout_share_png(panel)
            result = {"png": png, "badge": {**lines[found["index"]], "box": found["box"], "index": found["index"]},
                      "texts": [line.get("drawn") for line in lines]}
    _BADGE_RENDERS[key] = result
    return result


def _badge_sheet(renders: list[dict]) -> bytes:
    """Review sheet: the likeability heart and the awakening badge of each render, side by side, at 2x."""
    crops = []
    for render in renders:
        left, top, right, bottom = render["badge"]["box"]
        crop = _pixels(render["png"]).crop((left - 80, top - 20, right + 14, bottom + 20))
        crops.append(crop.resize((crop.width * 2, crop.height * 2), Image.Resampling.NEAREST))
    sheet = Image.new("RGB", (sum(crop.width for crop in crops) + 8 * (len(crops) - 1), crops[0].height))
    x = 0
    for crop in crops:
        sheet.paste(crop, (x, 0))
        x += crop.width + 8
    output = BytesIO()
    sheet.save(output, format="PNG")
    return output.getvalue()


@unittest.skipIf(ASSETS is None, "shipped share assets not available")
class ZhCnIdentityTests(unittest.TestCase):
    """zh-CN with text MiSans covers (all Chinese UI and game text): not one pixel (nor one PNG byte) changes.

    Text with glyphs MiSans lacks is the one deliberate zh-CN difference (D-zh); ZhCnFallbackTests pins it down.
    """

    def setUp(self) -> None:
        stack = ExitStack()
        stack.enter_context(shipped_assets())
        self.addCleanup(stack.close)

    @unittest.skipIf(UPSTREAM_LOADOUT is None, "upstream clone not available")
    def test_loadout_images_match_upstream(self) -> None:
        panels = [chinese_loadout_panel(count) for count in (1, 3, 9)] + [
            chinese_loadout_panel(role_name="非常非常非常非常长的示例角色名字", fork_name="很长很长很长很长的弧盘名称示例",
                                  slot_name="备用槽位" * 6),
        ]
        for state in ("no display module", "inactive"):
            for index, panel in enumerate(panels):
                with self.subTest(state=state, panel=index), shipped_assets():
                    if state == "inactive":
                        with overlay(False):
                            ours = loadout.render_loadout_share_png(panel)
                    else:
                        saved = sys.modules.pop("src.i18n_display", None)
                        try:
                            ours = loadout.render_loadout_share_png(panel)
                        finally:
                            if saved is not None:
                                sys.modules["src.i18n_display"] = saved
                    theirs = UPSTREAM_LOADOUT.render_loadout_share_png(panel)
                    self.assertEqual(ours, theirs)

    @unittest.skipIf(UPSTREAM_PRACTICE is None, "upstream clone not available")
    def test_practice_images_match_upstream(self) -> None:
        with shipped_assets(), overlay(False):
            ours = practice.render_practice_share_png(practice_panel(False))
            theirs = UPSTREAM_PRACTICE.render_practice_share_png(practice_panel(False))
        self.assertEqual(ours, theirs)

    @unittest.skipIf(UPSTREAM_LOADOUT is None, "upstream clone not available")
    def test_zh_cn_projection_context_matches_upstream(self) -> None:
        """The share dialog renders inside share_text_translation(project); zh-CN project is the identity."""
        identity = lambda text: text  # noqa: E731 - zh-CN display_projection.project
        with shipped_assets(), overlay(False):
            with loadout.share_text_translation(identity):
                ours = loadout.render_loadout_share_png(chinese_loadout_panel())
            theirs = UPSTREAM_LOADOUT.render_loadout_share_png(chinese_loadout_panel())
        self.assertEqual(ours, theirs)

    @unittest.skipIf(UPSTREAM_LOADOUT is None, "upstream clone not available")
    def test_real_display_module_present_but_inactive_is_upstream(self) -> None:
        try:
            real = importlib.import_module("src.i18n_display")
        except Exception as error:
            self.skipTest(f"src.i18n_display not importable: {type(error).__name__}")
        self.assertTrue(callable(getattr(real, "is_active", None)) and callable(getattr(real, "tr", None)))
        if real.is_active():
            self.skipTest("the overlay was installed by an earlier test in this process")
        saved = sys.modules.get("src.i18n_display")
        sys.modules["src.i18n_display"] = real
        try:
            self.assertEqual(real.tr("攻击力"), "攻击力")  # contract: unchanged while inactive
            ours = loadout.render_loadout_share_png(chinese_loadout_panel())
            board = practice.render_practice_share_png(practice_panel(False))
        finally:
            if saved is None:
                sys.modules.pop("src.i18n_display", None)
            else:
                sys.modules["src.i18n_display"] = saved
        self.assertEqual(ours, UPSTREAM_LOADOUT.render_loadout_share_png(chinese_loadout_panel()))
        if UPSTREAM_PRACTICE is not None:
            self.assertEqual(board, UPSTREAM_PRACTICE.render_practice_share_png(practice_panel(False)))

    @unittest.skipIf(UPSTREAM_LOADOUT is None, "upstream clone not available")
    def test_missing_malgun_keeps_misans_and_logs_once(self) -> None:
        caches = (loadout._fallback_font_path, loadout._fallback_font)
        warnings = []
        importlib.import_module("src.utils.logger")
        with tempfile.TemporaryDirectory() as empty, patch.dict(os.environ, {"WINDIR": empty, "SystemRoot": empty}), \
                patch("src.utils.logger.logger") as fake_logger:
            fake_logger.warning.side_effect = lambda *a, **k: warnings.append(a)
            for cache in caches:
                cache.cache_clear()
            try:
                font = loadout._font(28)
                self.assertEqual(loadout._runs("캐릭터 속성", font), [("캐릭터 속성", font)])
                with shipped_assets(), overlay(False):
                    korean = loadout.render_loadout_share_png(chinese_loadout_panel(slot_name="예비 슬롯"))
                    ours = loadout.render_loadout_share_png(chinese_loadout_panel())
                    theirs = UPSTREAM_LOADOUT.render_loadout_share_png(chinese_loadout_panel())
            finally:
                for cache in caches:
                    cache.cache_clear()
        self.assertTrue(korean.startswith(b"\x89PNG"))
        self.assertEqual(ours, theirs)
        self.assertEqual(len(warnings), 1)
        self.assertNotIn("Users", str(warnings[0]))


@unittest.skipIf(ASSETS is None, "shipped share assets not available")
@unittest.skipIf(MALGUN is None, "Malgun Gothic not installed")
@unittest.skipIf(UPSTREAM_LOADOUT is None, "upstream clone not available")
class ZhCnFallbackTests(unittest.TestCase):
    """D-zh: the Malgun fallback stays on in zh-CN, and it changes only text with glyphs MiSans lacks.

    Upstream draws such glyphs (Hangul typed into a slot name, for instance) as missing-glyph boxes.  Here they are
    drawn with Malgun Gothic: the PNG differs from upstream's only inside that text's line, the text keeps its
    full size (the KO 80% pre-shrink is ko-KR only), and with the fallback switched off it is upstream's PNG byte
    for byte, so the fallback is the only difference.
    """

    SLOT = "备用 슬롯 이름"

    def setUp(self) -> None:
        stack = ExitStack()
        stack.enter_context(shipped_assets())
        stack.enter_context(overlay(False))
        self.addCleanup(stack.close)

    @staticmethod
    def _upstream(**changes) -> bytes:
        return UPSTREAM_LOADOUT.render_loadout_share_png(chinese_loadout_panel(**changes))

    @staticmethod
    def _title_lines(**changes) -> list[tuple[str, object]]:
        """(text, font) of every _text line drawn (after cutting), in drawing order."""
        drawn: list[tuple[str, object]] = []
        original = loadout._draw_text

        def capture(draw, xy, text, font, fill, anchor):
            drawn.append((text, font))
            return original(draw, xy, text, font, fill, anchor)

        with patch.object(loadout, "_draw_text", capture):
            loadout.render_loadout_share_png(chinese_loadout_panel(**changes))
        return drawn

    def test_only_the_text_with_missing_glyphs_changes(self) -> None:
        misans = loadout._coverage(loadout._font(28).path)
        hangul = [ch for ch in self.SLOT if _HANGUL.match(ch)]
        self.assertTrue(hangul and all(ord(ch) not in misans for ch in hangul))  # upstream draws boxes for these
        with recorded_draws() as calls:
            ours = loadout.render_loadout_share_png(chinese_loadout_panel(slot_name=self.SLOT))
        theirs = self._upstream(slot_name=self.SLOT)
        self.assertNotEqual(ours, theirs)
        # The slot-name part of the title line: where upstream's own renders with an empty, this and a long (cut)
        # slot name differ.  Every pixel that the fallback changes lies inside it.
        empty = self._upstream(slot_name="")
        areas = [_line_box(empty, theirs), _line_box(empty, self._upstream(slot_name="备用槽位" * 20))]
        self.assertTrue(all(areas))
        left, top = min(box[0] for box in areas) - 4, min(box[1] for box in areas) - 4
        right, bottom = max(box[2] for box in areas) + 4, max(box[3] for box in areas) + 4
        changed = _line_box(theirs, ours)
        self.assertIsNotNone(changed)
        self.assertTrue(left <= changed[0] and top <= changed[1] and changed[2] <= right and changed[3] <= bottom,
                        (changed, (left, top, right, bottom)))
        self.assertLess(bottom - top, 60)  # one text line, nothing else
        # Hangul is drawn with Malgun Gothic, the rest of the line with MiSans, everything at the requested 28 px.
        runs = [(text, font) for text, font in calls if _HANGUL.search(text) or "游戏配装" in text]
        self.assertTrue(any(_HANGUL.search(text) for text, _font in runs))
        for text, font in runs:
            with self.subTest(run=text):
                self.assertEqual(font.size, 28)
                expected = MALGUN if _HANGUL.search(text) else loadout._font(28).path
                self.assertEqual(Path(font.path).name.casefold(), Path(expected).name.casefold())
                if _HANGUL.search(text):
                    self.assertTrue(all(_HANGUL.match(ch) or ch.isspace() for ch in text))
        # The fallback is the only difference: switched off, the PNG is upstream's byte for byte.
        with patch.object(loadout, "_fallback_font", lambda size: None):
            self.assertEqual(loadout.render_loadout_share_png(chinese_loadout_panel(slot_name=self.SLOT)), theirs)

    def test_text_with_missing_glyphs_is_cut_at_full_size(self) -> None:
        slot = "아주 긴 한국어 슬롯 이름 " * 4
        lines = [(text, font) for text, font in self._title_lines(slot_name=slot) if text.startswith("游戏配装 · ")]
        self.assertEqual(len(lines), 1)
        text, font = lines[0]
        self.assertTrue(text.endswith("…"))
        self.assertEqual(font.size, 28)  # upstream's size: no KO pre-shrink in zh-CN
        draw = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        self.assertLessEqual(loadout._textlength(draw, text, font), 416)  # cut by the width of the drawn glyphs
        full = "游戏配装 · " + slot
        self.assertGreater(loadout._textlength(draw, text[:-1] + full[len(text) - 1] + "…", font), 416)


@unittest.skipIf(ASSETS is None, "shipped share assets not available")
@unittest.skipIf(MALGUN is None, "Malgun Gothic not installed")
class KoreanRenderingTests(unittest.TestCase):
    def setUp(self) -> None:
        stack = ExitStack()
        stack.enter_context(shipped_assets())
        self.addCleanup(stack.close)

    def _render_korean(self):
        with shipped_assets(), overlay(True), ko_projection() as project, recorded_draws() as calls:
            with loadout.share_text_translation(project):  # what the share dialog's worker does
                image = loadout.render_loadout_share_png(korean_loadout_panel())  # translate=None keeps project
                board = practice.render_practice_share_png(practice_panel(True))
        return image, board, calls, project is not None

    def test_every_drawn_glyph_exists_in_its_font(self) -> None:
        _image, _board, calls, _projected = self._render_korean()
        hangul = 0
        for text, font in calls:
            path = getattr(font, "path", None)
            self.assertIsInstance(path, str)
            coverage = loadout._coverage(path)
            self.assertTrue(coverage)
            for ch in text:
                with self.subTest(text=text, ch=ch):
                    if ch.isspace():
                        continue
                    self.assertIn(ord(ch), coverage, f"{ch!r} drawn with {Path(path).name}")
                    if _HANGUL.match(ch):
                        hangul += 1
                        self.assertEqual(Path(path).name.casefold(), Path(MALGUN).name.casefold())
                        self.assertIsNotNone(font.getmask(ch).getbbox())
        self.assertGreater(hangul, 40)
        # MiSans really lacks Hangul: its cmap has none, and getmask() would only show the .notdef box.
        misans = loadout._font(28)
        self.assertNotIn(ord("한"), loadout._coverage(misans.path))
        self.assertIsNotNone(misans.getmask("한").getbbox())

    def test_game_names_and_ui_text_become_korean_credit_kept(self) -> None:
        _image, _board, calls, projected = self._render_korean()
        drawn = [text for text, _font in calls]
        role = _names("character", 2)[-1:] or []
        for name in role:
            self.assertIn(data.TERMS[name][:3], "".join(drawn))
            self.assertNotIn(name, "".join(drawn))
        credits = [text for text in drawn if CREDIT in text]
        self.assertGreaterEqual(len(credits), 1)
        if projected:
            self.assertIn("캐릭터 속성", drawn)  # "角色属性" via the ko-KR catalog projection
            self.assertTrue(any("단계" in text for text in drawn))  # "{stage}阶" via the ko-KR catalog
            self.assertTrue(any("점" in text for text in drawn))  # "{score}分"

    def test_baseline_and_widths(self) -> None:
        font = loadout._font(28)
        canvas = Image.new("L", (900, 120))
        draw = ImageDraw.Draw(canvas)
        text = "치명 피해 增加 120%"
        runs = loadout._runs(text, font)
        self.assertEqual([run for run, _font in runs], ["치명 피해", " 增加 120%"])
        width = loadout._textlength(draw, text, font)
        self.assertEqual(width, sum(draw.textlength(run, font=run_font) for run, run_font in runs))
        self.assertNotEqual(width, draw.textlength(text, font=font))  # MiSans alone would measure .notdef boxes
        for anchor, x in (("lm", 40), ("mm", 450), ("rm", 860)):
            with self.subTest(anchor=anchor):
                canvas = Image.new("L", (900, 120))
                draw = ImageDraw.Draw(canvas)
                loadout._draw_text(draw, (x, 60), text, font, 255, anchor)
                left, top, right, bottom = canvas.getbbox()
                start = {"lm": x, "mm": x - (width + 1) // 2, "rm": x - width}[anchor]
                self.assertLessEqual(abs(left - start), 3)
                self.assertLessEqual(abs(right - (start + width)), 3)
                # Same baseline as a pure MiSans line: compare against a reference glyph drawn by Pillow itself.
                reference = Image.new("L", (900, 120))
                ImageDraw.Draw(reference).text((x, 60), "增", font=font, fill=255, anchor=anchor[0] + "m")
                self.assertLessEqual(abs(bottom - reference.getbbox()[3]), 4)
                self.assertLessEqual(abs(top - reference.getbbox()[1]), 4)

    def test_truncation_and_shrink_fit_the_box(self) -> None:
        canvas = Image.new("RGBA", (600, 100))
        draw = ImageDraw.Draw(canvas)
        long_text = "아주 아주 긴 한국어 캐릭터 이름입니다"

        def drawn_lines(active: bool) -> list:
            drawn = []
            original = loadout._draw_text

            def capture(draw, xy, text, font, fill, anchor):
                drawn.append((text, font))
                return original(draw, xy, text, font, fill, anchor)

            with patch.object(loadout, "_draw_text", capture), overlay(active) as module, \
                    patch.object(module, "tr", lambda text: text):  # the fitting rules only, no term table
                loadout._text(draw, (10, 50), long_text, 28, width=200)
                loadout._text(draw, (10, 50), "공격력 증가 효과", 28, width=150, shrink=True)
                loadout._text(draw, (10, 50), "짧음", 28, width=200)
                loadout._text(draw, (10, 50), "很长很长很长很长很长的中文名字", 28, width=200)
            return drawn

        # ko-KR (overlay active): Korean that needs the fallback first shrinks to 80% (28 -> 22), then is cut.
        (cut, cut_font), (shrunk, shrunk_font), (short, short_font), (chinese, chinese_font) = drawn_lines(True)
        self.assertEqual(cut_font.size, 22)
        self.assertEqual(chinese_font.size, 28)  # Chinese text keeps upstream's cut at full size
        self.assertTrue(chinese.endswith("…"))
        self.assertTrue(cut.endswith("…"))
        self.assertLessEqual(loadout._textlength(draw, cut, cut_font), 200)
        self.assertGreater(loadout._textlength(draw, cut[:-1] + long_text[len(cut) - 1] + "…", cut_font), 200)
        self.assertLess(shrunk_font.size, 28)
        self.assertLessEqual(loadout._textlength(draw, shrunk, shrunk_font), 150)
        self.assertEqual((short, short_font.size), ("짧음", 28))
        # zh-CN (D-zh): the same Hangul text is cut at full size, like upstream cuts every text; only its glyphs
        # (Malgun Gothic instead of boxes) and therefore its cut point differ.  shrink=True is upstream's own rule.
        (zh_cut, zh_cut_font), (zh_shrunk, zh_shrunk_font), (zh_short, zh_short_font), (zh_chinese, zh_chinese_font) = \
            drawn_lines(False)
        self.assertEqual(zh_cut_font.size, 28)
        self.assertTrue(zh_cut.endswith("…"))
        self.assertLessEqual(loadout._textlength(draw, zh_cut, zh_cut_font), 200)
        self.assertGreater(loadout._textlength(draw, zh_cut[:-1] + long_text[len(zh_cut) - 1] + "…", zh_cut_font), 200)
        self.assertEqual((zh_shrunk, zh_shrunk_font.size), (shrunk, shrunk_font.size))
        self.assertEqual((zh_short, zh_short_font.size), ("짧음", 28))
        self.assertEqual((zh_chinese, zh_chinese_font.size), (chinese, 28))

    def test_projection_only_lines_never_go_through_the_term_table(self) -> None:
        calls = []

        def fake_tr(text):
            calls.append(text)
            return text.replace("飞行", "비행")

        with overlay(True) as module, patch.object(module, "tr", fake_tr):
            for line in (*loadout.HEADER_CONTACT_LINES, "配装生成 NTE DRIVE CALC · 面板模板 Wuyi / NTEUID"):
                self.assertEqual(loadout._display(line), line)
            self.assertEqual(loadout._display("飞行"), "비행")
        self.assertEqual(calls, ["飞行"])
        with overlay(False):
            self.assertEqual(loadout._display("飞行"), "飞行")

    def test_none_translate_keeps_the_callers_projection(self) -> None:
        seen = []
        with shipped_assets(), overlay(False), patch.object(loadout, "_text", side_effect=lambda d, xy, t, *a, **k: seen.append(loadout._display(t))):
            with loadout.share_text_translation(lambda text: "<" + text + ">"):
                loadout.render_loadout_share_png(chinese_loadout_panel(1))
        self.assertTrue(seen)
        self.assertTrue(all(text.startswith("<") for text in seen))

    def test_write_samples(self) -> None:
        """Review renders go to the git-ignored reports/tmp/share_samples only (R10), with a hash manifest."""
        image, board, _calls, _projected = self._render_korean()
        rows = [_write_sample("loadout_ko.png", image), _write_sample("practice_ko.png", board)]
        with shipped_assets(), overlay(False):
            rows.append(_write_sample("loadout_zh.png", loadout.render_loadout_share_png(chinese_loadout_panel())))
            rows.append(_write_sample("practice_zh.png", practice.render_practice_share_png(practice_panel(False))))
        # Awakening badge: ko-KR 'Lv.0'..'Lv.6' (BADGE_VALUES) and zh-CN upstream's badge (ZH_BADGE_VALUES).
        rows.append(_write_sample("badge_ko.png", _badge_sheet([_badge_render("ko", value) for value in BADGE_VALUES])))
        rows.append(_write_sample("badge_zh.png", _badge_sheet([_badge_render("zh", value) for value in ZH_BADGE_VALUES])))
        pack = WORK / "l10n-240" / "packs" / "ko-KR.json"
        manifest = {
            "note": "Review renders of the NTEUID panel artwork (git-ignored scratch): never commit or publish them. "
                    "reports/share_report.json keeps only these hashes and sizes.",
            "i18n_data_ko": getattr(data, "VERSION", ""),
            "ko_pack_sha256": hashlib.sha256(pack.read_bytes()).hexdigest() if pack.is_file() else None,
            "samples": rows,
        }
        payload = json.dumps(manifest, ensure_ascii=False, indent=1) + "\n"
        target = SAMPLES / "manifest.json"
        if not target.is_file() or target.read_text(encoding="utf-8") != payload:
            target.write_text(payload, encoding="utf-8", newline="\n")
        for row in rows:
            with Image.open(SAMPLES / row["name"]) as sample:
                sample.verify()
        self.assertEqual(_pixels(image).width, loadout.WIDTH)
        self.assertEqual(_pixels(board).width, practice.WIDTH)
        # Never inside the tracked tree: only under reports/tmp (git-ignored, skipped by run_all's tree check).
        self.assertTrue(SAMPLES.resolve().is_relative_to((OVERLAY / "reports" / "tmp").resolve()))
        self.assertIn("reports/tmp/", (OVERLAY / ".gitignore").read_text(encoding="utf-8").splitlines())
        self.assertFalse((OVERLAY / "reports" / "share_samples").exists())
        # The zh-CN renders are upstream's PNGs (ZhCnIdentityTests), so their hashes in the report stay valid.
        report = json.loads((OVERLAY / "reports" / "share_report.json").read_text(encoding="utf-8"))
        recorded = {row["name"]: row for row in report.get("samples", ())}
        for row in rows:
            if row["name"].endswith("_zh.png"):
                with self.subTest(sample=row["name"]):
                    self.assertEqual({k: recorded.get(row["name"], {}).get(k) for k in ("sha256", "bytes", "size")},
                                     {k: row[k] for k in ("sha256", "bytes", "size")})


@unittest.skipIf(ASSETS is None, "shipped share assets not available")
class AwakeningBadgeTests(unittest.TestCase):
    """Decision "share badge": in ko-KR the loadout image's awakening badge reads 'Lv.N' instead of upstream's 'N觉'.

    Upstream finds the row by its hard-coded label 觉醒 and centres the value ('<level>觉': 2.4.0's share dialog
    gives the share service no catalog) on the 63x48 'jue' texture at 26 px, cut with '…' beyond 59 px.  ko-KR:
    'Lv.0' .. 'Lv.6' are MiSans-only text of at most 57 px, drawn whole at 26 px inside the texture, whatever the
    term pass does with '觉', and nothing else in the image changes.  zh-CN: upstream's PNG byte for byte.  The
    practice board has no such value: its 觉醒 column holds the bare level.
    """

    def test_the_values_the_badge_reads(self) -> None:
        cases = {"3觉": "Lv.3", "0觉 · 配置": "Lv.0", "6觉 · 模板": "Lv.6", "3": "Lv.3", "10觉": "Lv.10",
                 "—": "—", "": "", "觉": "觉", "三觉": "三觉", "３觉": "３觉", "3觉醒": "3觉醒"}
        for value, korean in cases.items():
            level = loadout._level(_with_awakening(chinese_loadout_panel(1), value), "觉醒")
            with self.subTest(value=value):
                with overlay(True):
                    self.assertEqual(loadout._awakening_badge(level), korean)
                with overlay(False):
                    self.assertEqual(loadout._awakening_badge(level), level)  # zh-CN: upstream's value
        without_row = replace(chinese_loadout_panel(1), cultivation=(ShareStat("角色等级", "80"),))
        with overlay(True):
            self.assertEqual(loadout._awakening_badge(loadout._level(without_row, "觉醒")), "—")

    def test_ko_badge_reads_lv_n_whole_at_upstreams_size(self) -> None:
        draw = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        misans = loadout._font(BADGE_SIZE)
        blank = _badge_render("ko-blank", BADGE_VALUES[0])
        self.assertEqual(blank["badge"]["drawn"], "")
        for level, value in enumerate(BADGE_VALUES):
            with self.subTest(value=value):
                render = _badge_render("ko", value)
                badge = render["badge"]
                text, font = badge["drawn"], badge["font"]
                self.assertEqual((badge["given"], text), (f"Lv.{level}", f"Lv.{level}"))  # whole: no '…'
                self.assertEqual((badge["size"], badge["kwargs"]["width"]), (BADGE_SIZE, BADGE_WIDTH))
                self.assertEqual((font.size, font.path), (BADGE_SIZE, misans.path))  # upstream's size, MiSans
                self.assertEqual(loadout._runs(text, font), [(text, font)])  # the chain needs no Malgun run
                self.assertLessEqual(loadout._textlength(draw, text, font), BADGE_WIDTH)
                # Real pixels: the text's ink (this render against the one without badge text) lies inside the
                # 'jue' texture and is no wider than the 59 px box.
                ink = _line_box(blank["png"], render["png"])
                self.assertIsNotNone(ink)
                left, top, right, bottom = badge["box"]
                self.assertTrue(left <= ink[0] and top <= ink[1] and ink[2] <= right and ink[3] <= bottom,
                                (ink, badge["box"]))
                self.assertLessEqual(ink[2] - ink[0], BADGE_WIDTH)
                self.assertTrue(any(CREDIT in drawn for drawn in render["texts"] if drawn))

    def test_ko_badge_changes_nothing_but_the_badge(self) -> None:
        """Against the ko-KR image that hands the badge upstream's value (e4e04d0): only the badge pixels change."""
        ours, before = _badge_render("ko", "3觉"), _badge_render("ko-upstream-value", "3觉")
        self.assertEqual(before["badge"]["drawn"], "3觉")  # what ko-KR showed before: upstream's raw value
        self.assertEqual(ours["badge"]["drawn"], "Lv.3")
        changed = _line_box(before["png"], ours["png"])
        self.assertIsNotNone(changed)
        left, top, right, bottom = ours["badge"]["box"]
        self.assertTrue(left <= changed[0] and top <= changed[1] and changed[2] <= right and changed[3] <= bottom,
                        (changed, ours["badge"]["box"]))
        # Every other line (the NTEUID credit among them) is the same text as before.
        index = ours["badge"]["index"]
        self.assertEqual(before["badge"]["index"], index)
        self.assertEqual(ours["texts"][:index] + ours["texts"][index + 1:],
                         before["texts"][:index] + before["texts"][index + 1:])
        self.assertTrue(any(CREDIT in drawn for drawn in ours["texts"] if drawn))

    @unittest.skipIf(MALGUN is None, "Malgun Gothic not installed")
    def test_ko_badge_ignores_what_the_term_pass_does_with_jue(self) -> None:
        """'Lv.N' is chosen before the term pass sees the value.  A term pass that writes '3觉' the D-rules way
        ('Lv.3 각성', a Malgun run, 115 px) leaves the badge and the whole image unchanged; handed upstream's value,
        the same term pass gets the badge shrunk to 80% and still cut."""
        ours = _badge_render("ko-term-pass", "3觉")
        self.assertEqual((ours["badge"]["drawn"], ours["badge"]["font"].size), ("Lv.3", BADGE_SIZE))
        self.assertEqual(ours["png"], _badge_render("ko", "3觉")["png"])
        cut = _badge_render("ko-term-pass-upstream-value", "3觉")["badge"]
        self.assertTrue(cut["drawn"].startswith("Lv") and cut["drawn"].endswith("…"), cut["drawn"])
        self.assertEqual(cut["font"].size, round(BADGE_SIZE * 0.8))

    def test_ko_longer_level_shrinks_instead_of_being_cut(self) -> None:
        """Awakening stops at 6; a longer level would still be shown whole: shrunk (upstream's rule), never cut."""
        badge = _badge_render("ko", "10觉")["badge"]
        draw = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        self.assertEqual(badge["drawn"], "Lv.10")
        self.assertTrue(badge["kwargs"]["shrink"])
        self.assertLess(badge["font"].size, BADGE_SIZE)
        self.assertLessEqual(loadout._textlength(draw, badge["drawn"], badge["font"]), BADGE_WIDTH)

    @unittest.skipIf(UPSTREAM_LOADOUT is None, "upstream clone not available")
    def test_zh_cn_badge_is_upstreams(self) -> None:
        for value in ZH_BADGE_VALUES:
            with self.subTest(value=value):
                ours = _badge_render("zh", value)
                self.assertEqual(ours["badge"]["drawn"], value.split(" · ", 1)[0])
                self.assertFalse(ours["badge"]["kwargs"].get("shrink", False))  # upstream's cut rule, no shrink
                self.assertEqual(ours["png"], _badge_render("upstream", value)["png"])

    def test_practice_board_has_no_awakening_badge_value(self) -> None:
        """The practice board's 觉醒 column holds the bare level (the PracticeValue text, no '觉'), so there is
        nothing to turn into 'Lv.N': ko-KR draws each level exactly as given; only the column header is
        translated, and it fits the gap to its neighbours."""
        names = _names("character", 7) or ["示例角色"]
        entries = tuple(PracticeEntry(
            index + 1, names[index % len(names)], PracticeValue("90"), PracticeValue(str(index), index % 2 == 1),
            PracticeValue("10"), score=200.0 - index, grade="S", active_set_count=4,
        ) for index in range(7)) + (PracticeEntry(99, names[0], PracticeValue("80")),)  # awakening unknown: '—'
        with shipped_assets(), overlay(True), ko_projection() as project, recorded_lines(practice) as lines:
            with loadout.share_text_translation(project):
                practice.render_practice_share_png(PracticeSharePanel(entries))
        header_y = practice.BANNER_H + practice.COLHEAD_H // 2 - 2
        column = [line for line in lines if line["xy"][0] == 780]  # upstream's x of the 觉醒 column
        header = [line for line in column if line["xy"][1] == header_y]
        cells = [line for line in column if line["xy"][1] != header_y]
        self.assertEqual([line["given"] for line in header], ["觉醒"])
        shown = header[0]["drawn"]
        self.assertRegex(shown, _HANGUL)
        self.assertNotRegex(shown, _CJK)
        self.assertFalse(shown.endswith("…"))
        draw = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        self.assertLessEqual(loadout._textlength(draw, shown, header[0]["font"]), header[0]["kwargs"]["width"])
        self.assertEqual([(line["given"], line["drawn"]) for line in cells],
                         [(entry.awakening.text, entry.awakening.text) for entry in entries])
        self.assertEqual([line["drawn"] for line in lines if "觉" in (line.get("drawn") or "")], [])


class ArtworkUntouchedTests(unittest.TestCase):
    def test_no_artwork_or_font_is_copied_and_the_credit_stays(self) -> None:
        self.assertFalse((OVERLAY / "assets").exists())
        copied = [path for path in (OVERLAY / "src").rglob("*")
                  if path.suffix.casefold() in {".ttf", ".otf", ".ttc", ".png", ".jpg", ".webp"}]
        self.assertEqual(copied, [])
        for module in (loadout, practice):
            text = Path(module.__file__).read_text(encoding="utf-8")
            self.assertIn("配装生成 NTE DRIVE CALC · 面板模板 Wuyi / NTEUID", text)

    def test_no_render_in_the_tracked_tree(self) -> None:
        """R10: renders of the share artwork exist only under the git-ignored reports/tmp."""
        scratch = (OVERLAY / "reports" / "tmp").resolve()
        images = []
        for root, dirs, files in os.walk(OVERLAY):
            here = Path(root).resolve()
            dirs[:] = [name for name in dirs if name != ".git" and (here / name).resolve() != scratch]
            images += [str((here / name).relative_to(OVERLAY.resolve())) for name in files
                       if Path(name).suffix.casefold() in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}]
        self.assertEqual(images, [])


if __name__ == "__main__":
    unittest.main()
