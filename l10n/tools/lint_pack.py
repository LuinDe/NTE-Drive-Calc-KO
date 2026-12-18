# -*- coding: utf-8 -*-
"""Quality lint for a Korean (or other) NTE Drive Calc language pack - checks upstream does NOT enforce.

usage: python -I -B tools/lint_pack.py <pack.json> <zh-CN.json> [glossary_240.json]
           [--han-allowlist FILE ...] [--game-db game_static.sqlite3] [--src UPSTREAM/src]
           [--json REPORT.json] [--fail-on never|warning|info] [--max-per-check N]
           [--only CHECK[,CHECK]] [--skip CHECK[,CHECK]] [--all-keys] [--no-defaults]

Upstream acceptance is validate_pack.py's job; this tool reports the validation verdict and then
lints every pack entry whose key exists in the base and whose parameters match.

Checks (W = warning, I = info):
  han.leftover            W  Han characters left in the translation (allowlist terms removed first)
  translation.untranslated I entry identical to the zh source (omit it: missing keys fall back to zh)
  translation.empty       W  empty / whitespace-only translation of a non-empty source
  script.kana / script.jamo  W/I  Japanese kana / stray Hangul jamo in the translation
  glossary.drift          W  a glossary zh term occurs in the source but none of its ko renderings occur
  glossary.avoid          W  a ko rendering the glossary marks as avoid/deprecated occurs
  whitespace.leading/.trailing W  leading/trailing whitespace differs from zh (runtime joins glue or gap)
  linebreaks.count        W  number of line breaks differs from zh
  join.separator          W  separator between two placeholders lost or spaced differently from zh
  join.edge               W  a join separator at the start/end of zh (" / ", " · ", "：", " = " ...) is lost
  join.hangul_glued       I  Hangul written directly before a {placeholder}
  space.double            W  more internal double spaces than zh
  space.before_punct      W  space before , . : ; ! ? ) ] or after ( [
  space.after_punct       W  , : ; ! ? directly followed by a letter / Hangul / { / ( (Korean style: ", " ": ")
  punct.fullwidth         W  full-width ASCII-variant punctuation (：，。；！？（）％ ...) outside kept Chinese text
  punct.pairs             W  bracket pairs of mixed width or unbalanced while zh is balanced
  punct.ellipsis          I  zh uses … but the translation uses ...
  punct.sentence_end      I  sentence-final period added/dropped relative to zh
  markup.html             W  HTML-like tags/entities (patch text is shown as plain text, I18N.md:57)
  escape.literal          W  literal backslash escapes (\\n, \\t) instead of real characters
  chars.invisible         W  NBSP / zero-width / bidi / control characters not present in zh
  placeholder.empty_spec  I  "{name:}" (accepted by upstream, but unusual)
  length.ratio            I  short label translated very long (may be elided)
  projection.<status>     W/I  [upstream limitation] zh text the display projection can never match:
                             blank, game_name_excluded, template_multiline, template_short_literal,
                             template_edge_whitespace, template_unmatched (see the epilog)
  projection.shadowed     W/I  zh text duplicated by another key/template that wins the projection, and the
                             text actually shown differs from this entry's translation (winner untranslated
                             or translated differently)
  projection.reprojects   W  displaying the translation would be re-projected into another key's text
  (W when the key can only reach the screen through projection: localized_text(None, ...), whole-text
   projection or analysis_core output per --src; otherwise I)

Display projection rules (upstream src/ui/common/display_projection.py, 2.4.0):
  _project_cached (105-120): exact whole-value match of a registered param-less text (107-109); multi-line
  values are split and each line projected (110-113); whitespace-stripped whole match (114-116); otherwise a
  template match on the stripped single line (117-119).  _match_template (87-102) needs a single line with CJK
  and tries templates longest literal first (60).  _compile_templates (37-61) skips templates with a line
  break (42), whose literal has < 2 CJK characters (48-50) or that equal an official game name (42); the
  regex is anchored (59) and keeps edge whitespace (53).  Official game names are removed from the literal
  index (74).  Duplicated zh texts resolve to one key (locale_files.py:29-34).

Exit status: 0 (or 1 when --fail-on threshold findings exist), 2 = usage / input error.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import importlib.util
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from string import Formatter


def _load_rules():
    name = "nte_l10n_rules"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


R = _load_rules()

TOOLS_DIR = Path(__file__).resolve().parent
L10N_ROOT = TOOLS_DIR.parent
WORK_ROOT = L10N_ROOT.parent
DEFAULT_SRC = WORK_ROOT / "upstream" / "src"
DEFAULT_GAME_DB = WORK_ROOT / "official240" / "app" / "_internal" / "data" / "game_static.sqlite3"
DEFAULT_ALLOWLIST = L10N_ROOT / "data" / "han_allowlist.txt"


# ---------------------------------------------------------------------------
# Character classes (built from code points so the source stays ASCII-clean)
# ---------------------------------------------------------------------------
def _cls(*ranges: tuple[int, int]) -> str:
    out = []
    for lo, hi in ranges:
        out.append(re.escape(chr(lo)) if lo == hi else f"{re.escape(chr(lo))}-{re.escape(chr(hi))}")
    return "[" + "".join(out) + "]"


HAN_RANGES = ((0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF), (0x20000, 0x2FA1F), (0x3007, 0x3007))
HAN = _cls(*HAN_RANGES)
HAN_RE = re.compile(HAN)
HAN_RUN_RE = re.compile(HAN + "+")
HANGUL = _cls((0xAC00, 0xD7A3))
HANGUL_RE = re.compile(HANGUL)
JAMO_RE = re.compile(_cls((0x3131, 0x318C), (0x318E, 0x318E), (0x1100, 0x11FF), (0xA960, 0xA97F), (0xD7B0, 0xD7FF)))
KANA_RE = re.compile(_cls((0x3041, 0x3096), (0x30A1, 0x30FA), (0x31F0, 0x31FF), (0xFF66, 0xFF9D)))
# full-width forms Korean UI text writes half-width (FF01-FF5E, ideographic space/comma/full stop, wave dash)
FULLWIDTH = {chr(c): chr(c - 0xFEE0) for c in range(0xFF01, 0xFF5F)}
FULLWIDTH.update({chr(0x3000): " ", chr(0x3001): ",", chr(0x3002): ".", chr(0xFF61): ".", chr(0xFF64): ",",
                  chr(0x301C): "~"})
_FW_CLASS = "[" + "".join(re.escape(c) for c in FULLWIDTH) + "]"
FULLWIDTH_RE = re.compile(_FW_CLASS)
# a kept-Chinese run: optional full-width punctuation, a Han character, then any mix of both
CHINESE_RUN_RE = re.compile(_FW_CLASS + "*" + HAN + "(?:" + HAN + "|" + _FW_CLASS + ")*")
NO_SPACE_BEFORE = set(FULLWIDTH) | set(",.:;!?)]")
INVISIBLE = {0x00A0: "NO-BREAK SPACE", 0x00AD: "SOFT HYPHEN", 0x200B: "ZERO WIDTH SPACE",
             0x200C: "ZERO WIDTH NON-JOINER", 0x200D: "ZERO WIDTH JOINER", 0x200E: "LEFT-TO-RIGHT MARK",
             0x200F: "RIGHT-TO-LEFT MARK", 0x2028: "LINE SEPARATOR", 0x2029: "PARAGRAPH SEPARATOR",
             0x2060: "WORD JOINER", 0xFEFF: "ZERO WIDTH NO-BREAK SPACE (BOM)", 0x3164: "HANGUL FILLER"}
INVISIBLE.update({c: "BIDI CONTROL" for c in range(0x202A, 0x202F)})
PLACEHOLDER_RE = re.compile(r"\{[A-Za-z_][A-Za-z0-9_]*\}")
LETTERISH = "A-Za-z" + re.escape(chr(0xAC00)) + "-" + re.escape(chr(0xD7A3))
SPACE_AFTER_RE = re.compile(r"[,;:!?](?=[" + LETTERISH + r"{(\[])")
SPACE_BEFORE_RE = re.compile(r"(?<=\S) +(?:[,;:!?)\]]|\.(?=\s|$))|[(\[] +(?=\S)")
HTML_RE = re.compile(r"</?[A-Za-z][A-Za-z0-9]*(?:\s[^<>]*)?/?>|&(?:[A-Za-z]+|#\d+|#x[0-9A-Fa-f]+);")
ELLIPSIS = chr(0x2026)
JOIN_SEPS = set("/|=+~-:,") | {chr(0xFF0F), chr(0xFF5C), chr(0xFF1D), chr(0xFF0B), chr(0xFF5E), chr(0xFF0D),
                                chr(0xFF1A), chr(0xFF0C), chr(0x3001), chr(0x00B7), chr(0x30FB), chr(0x2192),
                                chr(0x2014), chr(0x2013)}
PAIRS = {"(": (")", "round", "half"), chr(0xFF08): (chr(0xFF09), "round", "full"),
         "[": ("]", "square", "half"), chr(0xFF3B): (chr(0xFF3D), "square", "full"),
         chr(0x300C): (chr(0x300D), "corner", "full"), chr(0x300E): (chr(0x300F), "white corner", "full"),
         chr(0x3010): (chr(0x3011), "lenticular", "full"), chr(0x300A): (chr(0x300B), "double angle", "full"),
         chr(0x3008): (chr(0x3009), "angle", "full"), chr(0x201C): (chr(0x201D), "double quote", "full")}
CLOSERS = {close: (open_, family, width) for open_, (close, family, width) in PAIRS.items()}


def norm_halfwidth(text: str) -> str:
    """Full-width -> half-width with Korean spacing: '：' -> ': ', '，'/'、' -> ', ', '；' -> '; ' ..."""
    out = []
    for i, ch in enumerate(text):
        if ch in FULLWIDTH:
            half = FULLWIDTH[ch]
            nxt = text[i + 1] if i + 1 < len(text) else ""
            if half in ",:;!?" and nxt and not nxt.isspace() and nxt not in NO_SPACE_BEFORE:
                half += " "
            out.append(half)
        else:
            out.append(ch)
    return "".join(out)


def is_sep_char(ch: str) -> bool:
    if ch.isspace():
        return True
    if ch in "{}":
        return False
    return unicodedata.category(ch)[0] in "PS"


def edge_ws(text: str) -> tuple[str, str]:
    return text[:len(text) - len(text.lstrip())], text[len(text.rstrip()):]


def short(text: str, limit: int = 70) -> str:
    text = text.replace("\n", "\\n")
    return text if len(text) <= limit else text[:limit - 1] + ELLIPSIS


# ---------------------------------------------------------------------------
# Glossary and allowlist loading
# ---------------------------------------------------------------------------
ZH_FIELDS = ("zh", "zh_CN", "zh-CN", "zh_cn", "zh-cn", "source", "src", "cn", "chinese", "term_zh")
KO_FIELDS = ("ko", "ko_KR", "ko-KR", "ko_kr", "ko-kr", "target", "tgt", "kr", "korean", "translation", "term_ko")
VARIANT_FIELDS = ("variants", "alt", "alts", "aliases", "accept", "accepted", "ko_variants", "also")
AVOID_FIELDS = ("avoid", "rejected", "forbidden", "deprecated", "banned", "ko_avoid", "do_not_use")
KEEP_FIELDS = ("keep_zh", "keep_chinese", "keep_source", "untranslated")
ENFORCE_FIELDS = ("check", "enforce", "strict")
LIST_FIELDS = ("terms", "entries", "glossary", "items", "data")
KEEP_POLICIES = {"keep_zh", "keep-zh", "keep", "keep_chinese", "keep-chinese", "kept-chinese", "kept_chinese",
                 "keep_source", "untranslated", "no_official_ko"}


@dataclass
class Term:
    zh: str
    ko: tuple[str, ...]
    avoid: tuple[str, ...] = ()
    keep_zh: bool = False
    origin: str = ""
    enforce: bool | None = None     # glossary "check" flag: False = informational only (drift reported as I)


class GlossaryError(Exception):
    pass


def _as_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value else []
    if isinstance(value, (list, tuple)):
        return [v for v in value if isinstance(v, str) and v]
    return []


def _pick(obj: dict, names) -> object:
    for name in names:
        if name in obj:
            return obj[name]
    return None


def _term_from_obj(zh: str | None, obj: dict, origin: str) -> Term | None:
    zh = zh if zh is not None else _pick(obj, ZH_FIELDS)
    if not isinstance(zh, str) or not zh.strip():
        return None
    ko = _as_list(_pick(obj, KO_FIELDS)) + _as_list(_pick(obj, VARIANT_FIELDS))
    policy = str(obj.get("policy") or obj.get("status") or obj.get("decision") or "").casefold()
    keep = bool(_pick(obj, KEEP_FIELDS)) or (len(ko) > 0 and ko[0] == zh) or policy in KEEP_POLICIES
    if not ko and not keep:
        return None
    enforce = _pick(obj, ENFORCE_FIELDS)
    return Term(zh.strip(), tuple(dict.fromkeys(k for k in ko if k)), tuple(_as_list(_pick(obj, AVOID_FIELDS))),
                keep, origin, enforce if isinstance(enforce, bool) else None)


def _looks_like_term(value) -> bool:
    return isinstance(value, dict) and any(f in value for f in KO_FIELDS + KEEP_FIELDS)


def _collect_terms(data, origin: str, out: list[Term], depth: int = 0) -> None:
    if depth > 4:
        return
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                term = _term_from_obj(None, item, origin)
                if term:
                    out.append(term)
                elif depth < 4:
                    _collect_terms(item, origin, out, depth + 1)
            elif isinstance(item, (list, tuple)) and len(item) >= 2 and all(isinstance(x, str) for x in item[:2]):
                out.append(Term(item[0].strip(), (item[1],), keep_zh=item[1] == item[0], origin=origin))
        return
    if not isinstance(data, dict):
        return
    for name in LIST_FIELDS:
        if name in data and isinstance(data[name], (list, dict)):
            _collect_terms(data[name], origin, out, depth + 1)
            return
    term = _term_from_obj(None, data, origin)
    if term:
        out.append(term)
        return
    for key, value in data.items():
        if not isinstance(key, str):
            continue
        if _looks_like_term(value) and not key.startswith(("_", "$")):   # {zh: {ko, status, ...}}
            term = _term_from_obj(key, value, origin)
            if term:
                out.append(term)
        elif HAN_RE.search(key):                       # {zh: ko} / {zh: [ko...]} / {zh: {...}}
            if isinstance(value, str):
                out.append(Term(key.strip(), (value,), keep_zh=value == key, origin=origin))
            elif isinstance(value, list):
                ko = _as_list(value)
                if ko:
                    out.append(Term(key.strip(), tuple(ko), keep_zh=ko[0] == key, origin=origin))
            elif isinstance(value, dict):
                term = _term_from_obj(key, value, origin)
                if term:
                    out.append(term)
        elif isinstance(value, (dict, list)) and not key.startswith(("_", "$")):
            _collect_terms(value, f"{origin}/{key}" if origin else key, out, depth + 1)


def load_glossary(path: str | Path) -> list[Term]:
    raw = Path(path).read_bytes()
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeError, ValueError) as exc:
        raise GlossaryError(f"glossary {path} is not UTF-8 JSON: {exc}") from exc
    terms: list[Term] = []
    _collect_terms(data, "", terms)
    merged: dict[str, Term] = {}
    for term in terms:
        if term.zh in merged:
            old = merged[term.zh]
            merged[term.zh] = Term(term.zh, tuple(dict.fromkeys(old.ko + term.ko)),
                                   tuple(dict.fromkeys(old.avoid + term.avoid)), old.keep_zh or term.keep_zh,
                                   old.origin or term.origin, old.enforce if old.enforce is not None else term.enforce)
        else:
            merged[term.zh] = term
    if not merged:
        raise GlossaryError(
            f"no terms recognised in {path}. Accepted shapes: {{zh: ko}}, {{zh: [ko, variant...]}}, "
            "{zh: {ko, variants, avoid, keep_zh}}, [{zh, ko, variants?, avoid?, keep_zh?}], "
            "{terms|entries|glossary|items: <any of these>}, or category objects {category: <any of these>}; "
            f"field aliases zh={ZH_FIELDS[:4]}..., ko={KO_FIELDS[:4]}...")
    return list(merged.values())


@dataclass
class Allow:
    term: str
    key_glob: str = "*"


def load_allowlist(path: str | Path) -> list[Allow]:
    """Text: one term per line, optional TAB + key glob, '#' comments.  JSON: [term | {term, keys}]."""
    path = Path(path)
    text = path.read_bytes().decode("utf-8-sig")
    out: list[Allow] = []
    if path.suffix.lower() == ".json":
        data = json.loads(text)
        items = data.get("terms", []) if isinstance(data, dict) else data
        for item in items:
            if isinstance(item, str) and item.strip():
                out.append(Allow(item.strip()))
            elif isinstance(item, dict) and isinstance(item.get("term"), str):
                out.append(Allow(item["term"].strip(), str(item.get("keys") or "*")))
        return out
    for line in text.splitlines():
        line = line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        term, _, glob = line.partition("\t")
        out.append(Allow(term.strip(), glob.strip() or "*"))
    return out


# ---------------------------------------------------------------------------
# Findings
# ---------------------------------------------------------------------------
@dataclass
class Finding:
    severity: str       # "W" | "I"
    check: str
    key: str
    message: str
    zh: str = ""
    ko: str = ""
    refs: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return dict(severity={"W": "warning", "I": "info"}[self.severity], check=self.check, key=self.key,
                    message=self.message, zh=self.zh, ko=self.ko, upstream=self.refs)


class Linter:
    def __init__(self, base, messages: dict[str, str], *, terms: list[Term] | None = None,
                 allow: list[Allow] | None = None, excluded: frozenset[str] = frozenset(), usage=None,
                 glossary_min_len: int = 2, only=None, skip=None):
        self.base = base
        self.messages = messages
        self.terms = [t for t in (terms or []) if len(t.zh) >= glossary_min_len]
        self.allow = list(allow or [])
        for term in terms or []:
            if term.keep_zh:
                self.allow.append(Allow(term.zh))
        self.allow.sort(key=lambda a: -len(a.term))
        self.excluded = excluded
        self.usage = usage
        self.only = set(only or [])
        self.skip = set(skip or [])
        self.findings: list[Finding] = []
        self._term_index = {t.zh: t for t in self.terms}
        self._term_re = (re.compile("|".join(re.escape(z) for z in sorted(self._term_index, key=len, reverse=True)))
                         if self._term_index else None)

    def enabled(self, check: str) -> bool:
        if self.only and not any(check == c or check.startswith(c + ".") for c in self.only):
            return False
        return not any(check == c or check.startswith(c + ".") for c in self.skip)

    def add(self, severity, check, key, message, zh="", ko="", refs=None):
        if self.enabled(check):
            self.findings.append(Finding(severity, check, key, message, short(zh), short(ko), list(refs or [])))

    # -- per entry ----------------------------------------------------------
    def lint_entry(self, key: str, zh: str, ko: str) -> None:
        if not ko.strip():
            if zh.strip():
                self.add("W", "translation.empty", key, "empty or whitespace-only translation", zh, ko)
            return
        if ko == zh:
            if HAN_RE.search(zh):
                self.add("I", "translation.untranslated", key,
                         "identical to the zh source (drop the entry to fall back to zh, or translate it)", zh, ko)
            return
        self.check_scripts(key, zh, ko)
        self.check_glossary(key, zh, ko)
        self.check_whitespace(key, zh, ko)
        self.check_joins(key, zh, ko)
        self.check_spacing(key, zh, ko)
        self.check_punctuation(key, zh, ko)
        self.check_misc(key, zh, ko)

    def allowed_stripped(self, key: str, ko: str) -> str:
        for allow in self.allow:
            if allow.term and allow.term in ko and fnmatch.fnmatchcase(key, allow.key_glob):
                ko = ko.replace(allow.term, " ")
        return ko

    def check_scripts(self, key, zh, ko):
        rest = self.allowed_stripped(key, ko)
        runs = list(dict.fromkeys(HAN_RUN_RE.findall(rest)))
        if runs:
            self.add("W", "han.leftover", key, "leftover Han: " + ", ".join(repr(r) for r in runs[:6]), zh, ko)
        kana = KANA_RE.findall(ko)
        if kana and not KANA_RE.search(zh):
            self.add("W", "script.kana", key, "Japanese kana in translation: " + "".join(dict.fromkeys(kana)), zh, ko)
        jamo = JAMO_RE.findall(ko)
        if jamo and not JAMO_RE.search(zh):
            self.add("I", "script.jamo", key, "isolated Hangul jamo (typo?): " + "".join(dict.fromkeys(jamo)), zh, ko)

    def check_glossary(self, key, zh, ko):
        if self._term_re is None:
            return
        seen = set()
        for match in self._term_re.finditer(zh):
            term = self._term_index[match.group(0)]
            if term.zh in seen:
                continue
            seen.add(term.zh)
            wanted = (term.zh,) if term.keep_zh else term.ko
            severity = "I" if term.enforce is False else "W"
            if wanted and not any(w in ko or w.casefold() in ko.casefold() for w in wanted):
                note = "" if term.enforce is not False else " (glossary check=false: informational)"
                self.add(severity, "glossary.drift", key,
                         f"glossary term {term.zh!r} -> {' / '.join(repr(w) for w in wanted[:3])} not found{note}",
                         zh, ko)
            if term.avoid and term.enforce is not False:
                rest = ko
                for good in sorted(wanted, key=len, reverse=True):     # a rejected variant may be part of the term
                    rest = rest.replace(good, " ")
                for bad in term.avoid:
                    if bad and bad in rest:
                        self.add("W", "glossary.avoid", key, f"rejected variant {bad!r} for {term.zh!r}; use "
                                 f"{wanted[0]!r}", zh, ko)

    def check_whitespace(self, key, zh, ko):
        zl, zt = edge_ws(zh)
        kl, kt = edge_ws(ko)
        if zl != kl:
            self.add("W", "whitespace.leading", key, f"leading whitespace {kl!r} differs from zh {zl!r}", zh, ko)
        if zt != kt:
            zend, kend = zh.rstrip()[-1:], ko.rstrip()[-1:]
            if not zt and kt == " " and zend in FULLWIDTH and FULLWIDTH[zend] == kend and kend in ".:;,!?":
                # '。/：/；/，' carry their own spacing; a half-width mark plus one space keeps runtime joins readable
                self.add("I", "whitespace.trailing", key, f"trailing space added after {kend!r} (zh ends with "
                         f"full-width {zend!r}); fine if a value is joined after it, otherwise drop it", zh, ko)
            else:
                self.add("W", "whitespace.trailing", key, f"trailing whitespace {kt!r} differs from zh {zt!r}", zh, ko)
        if zh.count("\n") != ko.count("\n"):
            self.add("W", "linebreaks.count", key, f"{ko.count(chr(10))} line break(s) vs {zh.count(chr(10))} in zh",
                     zh, ko)

    @staticmethod
    def _tokens(text: str) -> list[tuple[str, str]]:
        out = []
        for literal, fld, _spec, _conv in Formatter().parse(text):
            if literal:
                out.append(("lit", literal))
            if fld is not None:
                out.append(("ph", fld))
        return out

    @staticmethod
    def _sep_norm(sep: str) -> str:
        """Normalise a separator that sits between two placeholders (so text always follows it)."""
        sep = norm_halfwidth(sep + "x")[:-1]
        return re.sub(r"\s*([()\[\]])\s*", r"\1", sep)

    def check_joins(self, key, zh, ko):
        ztok, ktok = self._tokens(zh), self._tokens(ko)
        zph = [v for k, v in ztok if k == "ph"]
        kph = [v for k, v in ktok if k == "ph"]
        if zph and len(set(zph)) == len(zph) and len(set(kph)) == len(kph):
            kseps = {}
            for i in range(len(ktok) - 2):
                if ktok[i][0] == "ph" and ktok[i + 1][0] == "lit" and ktok[i + 2][0] == "ph":
                    kseps[(ktok[i][1], ktok[i + 2][1])] = ktok[i + 1][1]
                if ktok[i][0] == "ph" and ktok[i + 1][0] == "ph":
                    kseps[(ktok[i][1], ktok[i + 1][1])] = ""
            if len(ktok) >= 2 and ktok[-2][0] == "ph" and ktok[-1][0] == "ph":
                kseps[(ktok[-2][1], ktok[-1][1])] = ""
            for i in range(len(ztok) - 2):
                if not (ztok[i][0] == "ph" and ztok[i + 1][0] == "lit" and ztok[i + 2][0] == "ph"):
                    continue
                sep = ztok[i + 1][1]
                if not sep or not all(is_sep_char(c) for c in sep):
                    continue
                pair = (ztok[i][1], ztok[i + 2][1])
                if pair not in kseps:
                    continue
                ksep = kseps[pair]
                if not all(is_sep_char(c) for c in ksep):
                    continue
                if self._sep_norm(sep) != self._sep_norm(ksep):
                    self.add("W", "join.separator", key,
                             f"separator between {{{pair[0]}}} and {{{pair[1]}}} is {ksep!r}; zh has {sep!r} "
                             f"(expected {self._sep_norm(sep)!r})", zh, ko)
        for side in ("start", "end"):
            zrun, krun = self._edge_run(zh, side), self._edge_run(ko, side)
            if not any(c in JOIN_SEPS for c in zrun):
                continue
            want = re.sub(r"\s*([()\[\]])\s*", r"\1", norm_halfwidth(zrun)).strip()
            have = re.sub(r"\s*([()\[\]])\s*", r"\1", norm_halfwidth(krun)).strip()
            if want != have:
                self.add("W", "join.edge", key, f"{side} separator {krun.strip()!r} differs from zh {zrun.strip()!r} "
                         f"(expected {want!r})", zh, ko)
        if self.enabled("join.hangul_glued"):
            for match in re.finditer(HANGUL + r"(\{[A-Za-z_][A-Za-z0-9_]*\})", ko):
                name = match.group(1)
                if re.search(HAN + re.escape(name), zh):
                    self.add("I", "join.hangul_glued", key, f"Hangul glued to {name} (zh glues CJK there; "
                             "Korean usually needs a space unless a counter/particle follows)", zh, ko)
                    break

    @staticmethod
    def _edge_run(text: str, side: str) -> str:
        if side == "end":
            i = len(text)
            while i > 0 and is_sep_char(text[i - 1]) and text[i - 1] not in "。.!?！？" + ELLIPSIS + "\"'":
                i -= 1
            return text[i:]
        i = 0
        while i < len(text) and is_sep_char(text[i]) and text[i] not in "-" + chr(0x2022) + chr(0x00B7) + "*":
            i += 1
        return text[:i]

    def check_spacing(self, key, zh, ko):
        inner = ko.strip()
        zinner = zh.strip().replace(chr(0x3000), "  ")     # an ideographic space is two half-width spaces wide
        if len(re.findall(r" {2,}", inner)) > len(re.findall(r" {2,}", zinner)):
            self.add("W", "space.double", key, "double space inside the translation", zh, ko)
        zn = norm_halfwidth(zh)
        for match in SPACE_BEFORE_RE.finditer(ko):
            frag = match.group(0)
            if frag in zn or frag.replace(" ", chr(0x3000)) in zh:
                continue
            self.add("W", "space.before_punct", key, f"space before/after punctuation: {frag!r}", zh, ko)
            break
        if "://" not in ko:
            for match in SPACE_AFTER_RE.finditer(ko):
                pair = ko[match.start():match.start() + 2]
                if pair in zh or pair in zn:
                    continue
                self.add("W", "space.after_punct", key, f"no space after {pair[0]!r} in {pair!r}", zh, ko)
                break

    def check_punctuation(self, key, zh, ko):
        rest = ko
        for run in CHINESE_RUN_RE.findall(ko):          # kept Chinese text is reported by han.leftover
            rest = rest.replace(run, " ")
        rest = self.allowed_stripped(key, rest)
        fw = list(dict.fromkeys(FULLWIDTH_RE.findall(rest)))
        if fw:
            hint = ", ".join(f"{c!r}->{FULLWIDTH[c]!r}" for c in fw[:6])
            self.add("W", "punct.fullwidth", key, f"full-width punctuation: {hint}", zh, ko)
        problem = self._pair_problem(ko)
        if problem and not self._pair_problem(zh, balance_only=True):
            self.add("W", "punct.pairs", key, problem, zh, ko)
        if ELLIPSIS in zh and "..." in ko:
            self.add("I", "punct.ellipsis", key, "zh uses the ellipsis character; translation uses '...'", zh, ko)
        zend, kend = zh.rstrip(), ko.rstrip()
        if zend.endswith(chr(0x3002)) and not re.search(r"[.!?" + ELLIPSIS + r")\]\"'" + chr(0x300D) + "]$", kend):
            self.add("I", "punct.sentence_end", key, "zh ends with a full stop; translation does not", zh, ko)
        elif zend and not re.search("[" + chr(0x3002) + r".!?" + chr(0xFF01) + chr(0xFF1F) + ELLIPSIS + "]$", zend) \
                and re.search(r"[^.]\.$", kend) and not re.search(r"\b(?:Lv|etc|vs|No|Ver|ver|e\.g|i\.e)\.$", kend):
            self.add("I", "punct.sentence_end", key, "translation ends with '.' but zh has no sentence-final mark",
                     zh, ko)

    @staticmethod
    def _pair_problem(text: str, balance_only: bool = False) -> str | None:
        stack: list[tuple[str, str, str]] = []
        for ch in PLACEHOLDER_RE.sub("", text):
            if ch in PAIRS:
                close, family, width = PAIRS[ch]
                stack.append((ch, family, width))
            elif ch in CLOSERS:
                open_, family, width = CLOSERS[ch]
                if not stack:
                    return f"unopened {ch!r}"
                top = stack.pop()
                if top[1] != family:
                    return f"{top[0]!r} closed by {ch!r}"
                if top[2] != width and not balance_only:
                    return f"mixed-width pair {top[0]!r} ... {ch!r}"
        if stack:
            return f"unclosed {stack[-1][0]!r}"
        return None

    def check_misc(self, key, zh, ko):
        tags = set(HTML_RE.findall(ko)) - set(HTML_RE.findall(zh))
        if tags:
            self.add("W", "markup.html", key, "markup is shown literally (plain text only, I18N.md:57): "
                     + ", ".join(sorted(tags)[:4]), zh, ko, ["I18N.md:57", "src/ui/common/text_catalog.py:17-24"])
        for esc in ("\\n", "\\t", "\\r", '\\"'):
            if esc in ko and esc not in zh:
                self.add("W", "escape.literal", key, f"literal {esc!r} (two characters) in translation", zh, ko)
                break
        bad = sorted({ord(c) for c in ko if (ord(c) in INVISIBLE or (unicodedata.category(c) == "Cc" and c != "\n"))
                      and c not in zh})
        if bad:
            names = ", ".join(f"U+{c:04X} {INVISIBLE.get(c, unicodedata.name(chr(c), 'CONTROL'))}" for c in bad[:4])
            self.add("W", "chars.invisible", key, f"invisible/control character(s): {names}", zh, ko)
        if re.search(r"\{[A-Za-z_][A-Za-z0-9_]*:\}", ko):
            self.add("I", "placeholder.empty_spec", key, "'{name:}' is accepted upstream but unusual; write {name}",
                     zh, ko, [f"{R.CAT}:56"])
        visible = PLACEHOLDER_RE.sub("", zh).strip()
        if 0 < len(visible) <= 8 and "\n" not in zh:
            kvisible = PLACEHOLDER_RE.sub("", ko).strip()
            if len(kvisible) > 3 * len(visible) + 8:
                self.add("I", "length.ratio", key, f"short label ({len(visible)} chars) translated to "
                         f"{len(kvisible)} chars; buttons/labels may be elided", zh, ko,
                         ["src/ui/common/text_catalog.py:120-194"])

    # -- display projection -----------------------------------------------
    def lint_projection(self, keys: list[str], all_keys: bool = False) -> dict:
        """Report pack entries whose zh text the display projection can never turn into *their* translation."""
        base = self.base
        projector = R.Projector(base, self.messages, self.excluded)
        statuses = Counter()
        report_keys = list(base.messages) if all_keys else keys
        for key in report_keys:
            status = R.projection_status(key, base, projector, self.excluded)
            statuses[status.status] += 1
            if status.status == "ok":
                continue
            text, params = base.messages[key], base.parameters[key]
            needs, where = self._needs_projection(key, text, params)
            severity = "W" if needs else "I"
            explanation, refs = R.PROJECTION_EXPLANATIONS[status.status]
            if status.status in ("duplicate_shadowed", "template_shadowed"):
                samples = R.sample_values(params)
                own = self.messages.get(key, text).format_map(samples)
                shown = projector.project(text.format_map(samples))
                if own == shown:
                    continue            # the winner renders the same text: no visible effect
                if shown == text.format_map(samples):
                    detail = (f"projection resolves this zh text to {status.winner!r}, which this pack does not "
                              f"translate, so the line stays Chinese; give {status.winner!r} the same translation")
                else:
                    detail = f"projection resolves it to {status.winner!r} and shows {short(shown, 60)!r}"
                self.add(severity, "projection.shadowed", key, f"{explanation}; {detail}; {where}",
                         text, self.messages.get(key, ""), refs)
                continue
            winner = f" (first match: {status.winner})" if status.winner else ""
            self.add(severity, f"projection.{status.status}", key,
                     f"[upstream limitation] {explanation}{winner}; {where}", text, self.messages.get(key, ""), refs)
        self._reprojection(projector, keys)
        return dict(statuses)

    def _needs_projection(self, key, text, params) -> tuple[bool, str]:
        if self.usage is None:
            if key.startswith("analysis_core."):
                return True, "analysis_core.* text is only reachable through projection (I18N.md:89)"
            return False, "usage unknown (pass --src to classify)"
        if key in self.usage.none_catalog:
            files = ", ".join(sorted(self.usage.none_catalog[key])[:3])
            return True, f"rendered with localized_text(None, ...) in {files}: Chinese reaches the widget"
        usage = self.usage.usage(key, text, params)
        if usage in ("whole_text_projection", "analysis_core_output"):
            return True, f"usage={usage} (export_key_context.py:56-65): only projection can translate it"
        if usage == "key":
            return False, "key is referenced in src (rendered by key where a catalog is passed)"
        return False, "usage=unlocated (likely a legacy compatibility key)"

    def _reprojection(self, projector, keys) -> None:
        for key in keys:
            ko = self.messages.get(key)
            zh = self.base.messages[key]
            if ko is None or ko == zh:
                continue
            params = self.base.parameters[key]
            shown = ko.format_map(R.sample_values(params)) if params else ko.format_map({})
            if not shown:
                continue
            projected = projector.project(shown)
            if projected != shown:
                _o, trace = projector.explain(shown)
                via = trace[0][1] if trace else "?"
                self.add("W", "projection.reprojects", key,
                         f"the translation itself matches registered zh text of {via!r}; every Qt setter would "
                         f"replace it with {short(projected, 50)!r}", zh, ko, [f"{R.DP}:80-84", f"{R.DP}:105-120"])


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _configure_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, ValueError):
            pass


def _split(values) -> list[str]:
    out = []
    for value in values or []:
        out.extend(v.strip() for v in value.split(",") if v.strip())
    return out


def run(args) -> int:
    try:
        base = R.load_base(args.base)
    except R.BaseError as exc:
        print(f"ERROR base catalog: {exc}", file=sys.stderr)
        return 2
    result = R.validate_pack_file(args.pack, base)
    payload = result.payload
    if not isinstance(payload, dict) or not isinstance(payload.get("messages"), dict):
        print(f"ERROR pack {args.pack} has no readable messages object; run validate_pack.py", file=sys.stderr)
        for v in result.violations[:5]:
            print(f"  [{v.code}] {v.where}: {v.detail}", file=sys.stderr)
        return 2
    install, load = result.first_error("install"), result.first_error("load")
    verdict = "ACCEPTED (install+load)" if not install and not load else \
        f"install={'ok' if not install else install.code}, load={'ok' if not load else load.code}"
    # entries the lint can reason about: known key, string value, matching parameters
    messages: dict[str, str] = {}
    skipped = 0
    for key, value in payload["messages"].items():
        if key in base.messages and isinstance(value, str):
            try:
                if R.parameter_names(value) == base.parameters[key]:
                    messages[key] = value
                    continue
            except R.PlaceholderError:
                pass
        skipped += 1

    terms: list[Term] = []
    glossary_path = args.glossary
    if glossary_path:
        try:
            terms = load_glossary(glossary_path)
        except (OSError, GlossaryError) as exc:
            print(f"ERROR {exc}", file=sys.stderr)
            return 2
    allow_paths = list(args.han_allowlist or [])
    if not allow_paths and not args.no_defaults and DEFAULT_ALLOWLIST.is_file():
        allow_paths.append(str(DEFAULT_ALLOWLIST))
    allow: list[Allow] = []
    for path in allow_paths:
        try:
            allow.extend(load_allowlist(path))
        except (OSError, ValueError) as exc:
            print(f"ERROR allowlist {path}: {exc}", file=sys.stderr)
            return 2
    game_db = args.game_db or (str(DEFAULT_GAME_DB) if not args.no_defaults and DEFAULT_GAME_DB.is_file() else None)
    excluded = R.official_game_names(game_db) if game_db else frozenset()
    src = args.src or (str(DEFAULT_SRC) if not args.no_defaults and DEFAULT_SRC.is_dir() else None)
    usage = R.scan_source_usage(src) if src else None
    src_note = ""
    if src:
        tree_catalog = Path(src).parent / "assets" / "locales" / "zh-CN.json"
        if not tree_catalog.is_file() or hashlib.sha256(tree_catalog.read_bytes()).hexdigest() != base.sha256:
            src_note = "  WARNING: this source tree's assets/locales/zh-CN.json is not the base; usage may be stale"

    linter = Linter(base, messages, terms=terms, allow=allow, excluded=excluded, usage=usage,
                    glossary_min_len=args.glossary_min_len, only=_split(args.only), skip=_split(args.skip))
    keys = list(messages)
    for key in keys:
        linter.lint_entry(key, base.messages[key], messages[key])
    statuses = linter.lint_projection(keys, all_keys=args.all_keys)

    order = {"W": 0, "I": 1}
    position = {key: i for i, key in enumerate(base.messages)}
    findings = sorted(linter.findings, key=lambda f: (order[f.severity], f.check, position.get(f.key, -1)))
    print(f"lint_pack: {args.pack}")
    print(f"  base       : {base.path} ({len(base.messages)} messages{', ' + base.known if base.known else ''})")
    print(f"  validation : {verdict}" + ("" if not install and not load else "  -> run validate_pack.py"))
    print(f"  entries    : {len(messages)} linted, {skipped} skipped (unknown key / non-string / parameter mismatch)")
    print(f"  glossary   : {glossary_path or '-'} ({len(terms)} terms, {sum(t.keep_zh for t in terms)} keep-zh, "
          f"min length {args.glossary_min_len})")
    print(f"  allowlist  : {', '.join(allow_paths) or '-'} ({len(allow)} terms)")
    print(f"  game names : {game_db or '-'} ({len(excluded)} names excluded from projection)")
    print(f"  source     : {src or '-'}" + (f" ({len(usage.none_catalog)} keys rendered via localized_text(None, ...))"
                                             if usage else "") + src_note)
    print(f"  projection : " + ", ".join(f"{k}={v}" for k, v in sorted(statuses.items())))
    per_check = Counter()
    for f in findings:
        per_check[(f.severity, f.check)] += 1
        if per_check[(f.severity, f.check)] > args.max_per_check:
            continue
        print(f"{f.severity} {f.check:32s} {f.key}: {f.message}")
        if f.zh or f.ko:
            print(f"    zh: {f.zh!r}\n    ko: {f.ko!r}")
    for (severity, check), count in sorted(per_check.items()):
        if count > args.max_per_check:
            print(f"{severity} {check}: {count - args.max_per_check} more (see --json)")
    warnings = sum(1 for f in findings if f.severity == "W")
    infos = len(findings) - warnings
    by_check: dict[str, dict[str, int]] = defaultdict(lambda: {"W": 0, "I": 0})
    for (severity, check), count in per_check.items():
        by_check[check][severity] += count
    print("summary: " + f"{warnings} warning(s), {infos} info; " +
          ", ".join(f"{c}=" + "/".join(f"{s}{n}" for s, n in v.items() if n)
                    for c, v in sorted(by_check.items(), key=lambda kv: (-sum(kv[1].values()), kv[0]))))
    if args.json_out:
        report = dict(pack=args.pack, base=dict(path=base.path, sha256=base.sha256, known=base.known),
                      validation=result.as_dict("both"), linted=len(messages), skipped=skipped,
                      glossary=dict(path=glossary_path, terms=len(terms)), allowlist=allow_paths,
                      game_db=game_db, excluded_names=len(excluded), src=src, projection_statuses=statuses,
                      findings=[f.as_dict() for f in findings])
        report["validation"].pop("stats", None)
        Path(args.json_out).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.fail_on == "warning" and warnings:
        return 1
    if args.fail_on == "info" and findings:
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog="Display projection rules" + __doc__.split("Display projection rules", 1)[1])
    parser.add_argument("pack")
    parser.add_argument("base", help="base zh-CN.json of the target upstream version")
    parser.add_argument("glossary", nargs="?", help="glossary_240.json (optional)")
    parser.add_argument("--han-allowlist", action="append",
                        help=f"allowed Han terms (txt: term[TAB key-glob] per line; json list). "
                             f"Default: {DEFAULT_ALLOWLIST} if present")
    parser.add_argument("--game-db", help=f"static DB for official game names (default: {DEFAULT_GAME_DB} if present)")
    parser.add_argument("--src", help=f"upstream src/ to classify key usage (default: {DEFAULT_SRC} if present)")
    parser.add_argument("--no-defaults", action="store_true", help="do not use the default allowlist/game-db/src")
    parser.add_argument("--json", dest="json_out", help="write all findings as JSON")
    parser.add_argument("--fail-on", choices=("never", "warning", "info"), default="never")
    parser.add_argument("--max-per-check", type=int, default=25, help="printed findings per check (default 25)")
    parser.add_argument("--only", action="append", help="comma list of check ids/prefixes to run")
    parser.add_argument("--skip", action="append", help="comma list of check ids/prefixes to skip")
    parser.add_argument("--glossary-min-len", type=int, default=2)
    parser.add_argument("--all-keys", action="store_true", help="projection report for every base key")
    return parser


def main(argv=None) -> int:
    _configure_stdout()
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
