# -*- coding: utf-8 -*-
"""Stand-alone re-implementation of the NTE Drive Calc 2.4.0 language-pack rules.

Upstream: github.com/NTE-tools/NTE-Drive-Calculator tag 2.4.0 = 5a9e554 (the shipped
2.4.0 exe bundles python311.dll 3.11.9; these rules were derived from that commit).

Pure standard library.  Nothing here imports upstream / KO / Global application modules;
every rule below was re-implemented from the upstream source and cites the upstream
file:line it comes from (paths relative to the upstream repository root).  The tests in
tools/tests/ diff this module against the upstream pure helpers (catalog.py, json_store.py,
locale_files.py) and re-check that every cited line still contains the cited code.

Shared by validate_pack.py, lint_pack.py and keymigrate.py.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import sqlite3
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from string import Formatter
from typing import Any, Iterable, Mapping

UPSTREAM_TAG = "2.4.0"
UPSTREAM_COMMIT = "5a9e554d1a126093a719fd3d23296108335f7a02"
KNOWN_BASES = {
    # sha256 of assets/locales/zh-CN.json -> description
    "9345ee65e7cc7c96c259529f8b099c50d769c57eb8d8093498596c6eb2e62878":
        "upstream 2.4.0 (5a9e554) assets/locales/zh-CN.json = shipped exe _internal/assets/locales/zh-CN.json",
}

# ---------------------------------------------------------------------------
# Constants mirrored from upstream (tests/test_upstream_drift.py re-reads them)
# ---------------------------------------------------------------------------
CAT = "src/domain/localization/catalog.py"
LF = "src/integrations/preferences/locale_files.py"
JS = "src/integrations/preferences/json_store.py"
DP = "src/ui/common/display_projection.py"
GN = "src/integrations/static_catalog/game_names.py"
CTL = "src/features/settings/language/controller.py"
PT = "src/app/page_tasks.py"
EKC = "tools/i18n/export_key_context.py"

BASE_LOCALE = "zh-CN"                                     # catalog.py:12
CATALOG_ID = "nte-ui"                                     # catalog.py:13
FORMAT_VERSION = 1                                        # catalog.py:14
MAX_CATALOG_MESSAGES = 16384                              # catalog.py:16
LOCALE_RE = re.compile(r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*")       # catalog.py:17
KEY_RE = re.compile(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+")     # catalog.py:18
NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")                    # catalog.py:19
MAX_LOCALE_CHARS = 40                                     # catalog.py:31
REQUIRED_FIELDS = frozenset({"format_version", "catalog_id", "locale", "display_name", "messages"})  # catalog.py:106
MAX_DISPLAY_NAME_CHARS = 80                               # catalog.py:115
MAX_MESSAGE_CHARS = 4096                                  # catalog.py:123
MAX_CATALOG_BYTES = 4 * 1024 * 1024                       # locale_files.py:13
MAX_LOCAL_CATALOGS = 64                                   # locale_files.py:14
PROJECTION_CJK_RE = re.compile("[" + chr(0x4E00) + "-" + chr(0x9FFF) + "]")   # display_projection.py:33
MIN_TEMPLATE_CJK = 2                                      # display_projection.py:34
GAME_NAME_SUFFIXES = ("name", "name_zh", "name_cn", "title", "title_zh")  # game_names.py:7

# CPython 3.11 pathlib._WindowsFlavour.reserved_names / is_reserved (Lib/pathlib.py:126-130, 205-216),
# used by locale_files.py:85 via PureWindowsPath(f"{locale}.json").is_reserved().
_WIN_RESERVED = frozenset(
    {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
    | {"COM%s" % c for c in "123456789\xb9\xb2\xb3"}
    | {"LPT%s" % c for c in "123456789\xb9\xb2\xb3"}
)

# ---------------------------------------------------------------------------
# Rule registry: rule id -> (upstream error code, summary, upstream references)
# ---------------------------------------------------------------------------
RULES: dict[str, dict[str, Any]] = {
    "file.suffix": dict(code="invalid_file_type", paths=("install",),
        summary="import source name must end in .json (case-insensitive: Path.suffix.casefold())",
        refs=[f"{LF}:121-122"]),
    "load.glob": dict(code="(not listed)", paths=("load",),
        summary="only *.json files in config/locales are considered by available()",
        refs=[f"{LF}:108"]),
    "load.stem": dict(code="invalid_locale", paths=("load",),
        summary="a file placed in config/locales is loaded as locale <stem>: stem must be a canonical, "
                "non-zh-CN, non-reserved locale (otherwise available() silently skips it)",
        refs=[f"{LF}:84-86", f"{LF}:94-97", f"{LF}:111-116"]),
    "load.base_stem": dict(code="(base returned)", paths=("load",),
        summary="a file named zh-CN.json in config/locales is never read: load('zh-CN') returns the built-in base",
        refs=[f"{LF}:95-96", f"{LF}:113"]),
    "file.read": dict(code="catalog_unavailable", paths=("install", "load"),
        summary="file must be readable", refs=[f"{LF}:58-62"]),
    "file.size": dict(code="too_large", paths=("install", "load"),
        summary=f"raw file must be <= {MAX_CATALOG_BYTES} bytes (4 MiB)", refs=[f"{LF}:13", f"{LF}:60", f"{LF}:63-64"]),
    "json.utf8": dict(code="invalid_json", paths=("install", "load"),
        summary="bytes must decode as strict UTF-8 (no UTF-16/ANSI)", refs=[f"{JS}:36", f"{JS}:40-41", f"{LF}:65-68"]),
    "json.bom": dict(code="invalid_json", paths=("install", "load"),
        summary="no UTF-8 BOM: data.decode('utf-8') keeps U+FEFF and json.loads rejects it",
        refs=[f"{JS}:36", f"{JS}:40-41", "CPython Lib/json/__init__.py:333-336 (loads)"]),
    "json.syntax": dict(code="invalid_json", paths=("install", "load"),
        summary="strict JSON text (no comments, trailing commas, single quotes, raw control characters in strings)",
        refs=[f"{JS}:36", f"{JS}:40-41"]),
    "json.constant": dict(code="invalid_json", paths=("install", "load"),
        summary="NaN / Infinity / -Infinity literals are rejected", refs=[f"{JS}:29-30", f"{JS}:37"]),
    "json.duplicate_key": dict(code="duplicate_key", paths=("install", "load"),
        summary="no duplicate member names in any JSON object (top level, messages, anywhere)",
        refs=[f"{JS}:19-25", f"{JS}:36"]),
    "json.depth": dict(code="invalid_json", paths=("install", "load"),
        summary="nesting deep enough to raise RecursionError is rejected", refs=[f"{JS}:40-41"]),
    "json.bigint": dict(code="invalid_json", paths=("install", "load"),
        summary="integers longer than 4300 digits (Python int max str digits) are rejected",
        refs=[f"{JS}:40-41"]),
    "schema.fields": dict(code="invalid_schema", paths=("install", "load"),
        summary="top level must be a JSON object with exactly the fields format_version, catalog_id, locale, "
                "display_name, messages (no extra/comment fields)", refs=[f"{CAT}:106-108"]),
    "schema.format_version": dict(code="unsupported_format", paths=("install", "load"),
        summary="format_version must be the JSON integer 1 (not 1.0, \"1\" or true)", refs=[f"{CAT}:14", f"{CAT}:109-110"]),
    "schema.catalog_id": dict(code="incompatible_catalog", paths=("install", "load"),
        summary='catalog_id must be "nte-ui"', refs=[f"{CAT}:13", f"{CAT}:111-112"]),
    "locale.syntax": dict(code="invalid_locale", paths=("install", "load"),
        summary="locale must be a string <= 40 chars matching [a-z]{2,3}(-[A-Za-z0-9]{2,8})* in canonical case "
                "(region upper, 4-letter script title, other subtags lower, qps-* all lower)",
        refs=[f"{CAT}:17", f"{CAT}:30-46", f"{CAT}:113-116"]),
    "display_name": dict(code="invalid_locale", paths=("install", "load"),
        summary="display_name must be a non-blank string (str.strip), <= 80 characters, without CR/LF",
        refs=[f"{CAT}:114-116"]),
    "messages.container": dict(code="invalid_messages", paths=("install", "load"),
        summary=f"messages must be a JSON object with <= {MAX_CATALOG_MESSAGES} entries",
        refs=[f"{CAT}:16", f"{CAT}:117-119"]),
    "message.key_syntax": dict(code="invalid_message", paths=("install", "load"),
        summary="message key must match [a-z][a-z0-9_]*(\\.[a-z][a-z0-9_]*)+", refs=[f"{CAT}:18", f"{CAT}:122-124"]),
    "message.value_type": dict(code="invalid_message", paths=("install", "load"),
        summary="message value must be a JSON string", refs=[f"{CAT}:122-124"]),
    "message.length": dict(code="invalid_message", paths=("install", "load"),
        summary=f"message value must be <= {MAX_MESSAGE_CHARS} characters (code points)", refs=[f"{CAT}:122-124"]),
    "message.placeholder": dict(code="invalid_placeholder", paths=("install", "load"),
        summary="only {name} fields (ASCII identifier) are allowed: no {0}/{}, attribute/index access, !conversion, "
                ":format spec; literal braces must be doubled {{ }}", refs=[f"{CAT}:19", f"{CAT}:49-63", f"{CAT}:125"]),
    "message.unknown_key": dict(code="unknown_key", paths=("install", "load"),
        summary="every key must exist in the base zh-CN catalog (a patch cannot add keys)", refs=[f"{CAT}:126-128"]),
    "message.parameters": dict(code="parameter_mismatch", paths=("install", "load"),
        summary="the set of {name} parameters must equal the base message's set (order/repetition free)",
        refs=[f"{CAT}:129-130"]),
    "locale.reserved_base": dict(code="reserved_locale", paths=("install", "load"),
        summary="a patch must not use the base locale zh-CN", refs=[f"{CAT}:12", f"{CAT}:134-135"]),
    "locale.target_name": dict(code="invalid_locale", paths=("install",),
        summary="the install target <locale>.json must not be a Windows reserved device name (con, prn, aux, nul)",
        refs=[f"{LF}:84-86", f"{LF}:125", "CPython Lib/pathlib.py:126-130,205-216"]),
    "load.locale_mismatch": dict(code="locale_mismatch", paths=("load",),
        summary="a file placed in config/locales must be named exactly <locale>.json",
        refs=[f"{LF}:98-99", f"{LF}:113"]),
    "install.serialize_encoding": dict(code="operation_failed", paths=("install",),
        summary="install re-serialises the payload and encodes it as UTF-8: lone surrogates (\\ud800-style escapes) "
                "raise UnicodeEncodeError, which the controller only reports as operation_failed",
        refs=[f"{LF}:129", f"{CTL}:22-30", f"{CTL}:73-74", f"{PT}:139", f"{PT}:150-151", f"{PT}:169"]),
    "install.serialized_size": dict(code="too_large", paths=("install",),
        summary="json.dumps(payload, ensure_ascii=False, indent=2)+'\\n' (what install writes) must be <= 4 MiB; "
                "a minified file can pass the raw-size check and still fail here", refs=[f"{LF}:129-131"]),
    "base.invalid": dict(code="invalid_base", paths=("install", "load"),
        summary="the base catalog itself must validate with locale zh-CN and at least one message",
        refs=[f"{CAT}:132-133", f"{LF}:79-82"]),
}

ENVIRONMENT_RULES = {
    "too_many_catalogs": f"at most {MAX_LOCAL_CATALOGS} *.json files may exist in config/locales ({LF}:14, {LF}:109-110, {LF}:126-127)",
    "invalid_path": f"config/locales and the target must resolve inside the configuration directory ({LF}:87-92, {LF}:106-107)",
}

# Stage ordering reproduces the order in which upstream raises (first error wins).
STAGE = {
    "file.suffix": 10, "load.glob": 11, "load.stem": 12, "load.base_stem": 12,
    "file.read": 20, "file.size": 21,
    "json": 30, "json.extra": 31,
    "catalog": 40,
    "locale.target_name": 50, "load.locale_mismatch": 51,
    "install.serialize_encoding": 60, "install.serialized_size": 61,
}


def rule_refs(rule: str) -> str:
    return ", ".join(RULES[rule]["refs"])


# ---------------------------------------------------------------------------
# Locale and placeholder helpers (catalog.py)
# ---------------------------------------------------------------------------
def canonical_locale(value: str) -> str:
    """catalog.py:33-46 canonical spelling of a locale string (only meaningful when LOCALE_RE matches)."""
    parts = value.split("-")
    canonical = [parts[0]]
    for part in parts[1:]:
        if parts[0] == "qps":
            canonical.append(part.lower())
        elif len(part) == 4 and part.isalpha():
            canonical.append(part.title())
        elif len(part) == 2 and part.isalpha():
            canonical.append(part.upper())
        else:
            canonical.append(part.lower())
    return "-".join(canonical)


def valid_locale(value: object) -> bool:
    """catalog.py:30-46."""
    if not isinstance(value, str) or len(value) > MAX_LOCALE_CHARS or not LOCALE_RE.fullmatch(value):
        return False
    return value == canonical_locale(value)


def locale_problem(value: object) -> str | None:
    """Human explanation of why valid_locale(value) is False (None when valid)."""
    if not isinstance(value, str):
        return f"locale must be a JSON string, got {json_type(value)}"
    if len(value) > MAX_LOCALE_CHARS:
        return f"locale is {len(value)} characters (> {MAX_LOCALE_CHARS})"
    if not LOCALE_RE.fullmatch(value):
        return (f"locale {value!r} does not match [a-z]{{2,3}}(-[A-Za-z0-9]{{2,8}})* "
                "(primary language lowercase, '-' separators, 2-8 character subtags)")
    canonical = canonical_locale(value)
    if value != canonical:
        return f"locale {value!r} is not in canonical case; upstream only accepts {canonical!r}"
    return None


def windows_reserved_file_name(name: str) -> bool:
    """PureWindowsPath(name).is_reserved() on CPython 3.11 for a single relative file name."""
    if name.startswith("\\\\"):
        return False
    stem = name.partition(".")[0].partition(":")[0].rstrip(" ")
    return stem.upper() in _WIN_RESERVED


class PlaceholderError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def parameter_names(text: str) -> frozenset[str]:
    """catalog.py:49-63 (raises PlaceholderError with a human reason instead of CatalogError)."""
    names = set()
    try:
        for _literal, fld, spec, conversion in Formatter().parse(text):
            if fld is None:
                continue
            if not NAME_RE.fullmatch(fld):
                if fld == "":
                    raise PlaceholderError("empty field '{}' (positional fields are not allowed; use {name})")
                if fld.isdigit():
                    raise PlaceholderError(f"positional field '{{{fld}}}' (use the base message's {{name}})")
                if "." in fld or "[" in fld:
                    raise PlaceholderError(f"attribute/index access '{{{fld}}}' is not allowed")
                raise PlaceholderError(f"invalid field name {fld!r} (must be an ASCII identifier, no spaces)")
            if conversion:
                raise PlaceholderError(f"conversion '!{conversion}' in '{{{fld}!{conversion}...}}' is not allowed")
            if spec:
                raise PlaceholderError(f"format spec ':{spec}' in '{{{fld}:{spec}}}' is not allowed")
            names.add(fld)
    except PlaceholderError:
        raise
    except ValueError as exc:
        raise PlaceholderError(f"{exc} (write literal braces as '{{{{' and '}}}}')") from exc
    return frozenset(names)


def placeholder_sequence(text: str) -> list[str]:
    """Field names in order of appearance (assumes parameter_names(text) succeeded)."""
    return [f for _l, f, _s, _c in Formatter().parse(text) if f is not None]


def json_type(value: object) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


# ---------------------------------------------------------------------------
# JSON decoding: exact replica of json_store.decode_json + a lenient diagnostic pass
# ---------------------------------------------------------------------------
class _Reject(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _unique_object(pairs):                 # json_store.py:19-25
    result = {}
    for key, value in pairs:
        if key in result:
            raise _Reject("duplicate_key")
        result[key] = value
    return result


def _reject_constant(_value):              # json_store.py:29-30
    raise _Reject("invalid_json")


def decode_json_upstream(data: bytes) -> object:
    """json_store.py:33-41; raises _Reject(code) exactly where upstream raises PreferencesError(code)."""
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=_unique_object,
                          parse_constant=_reject_constant)
    except _Reject:
        raise
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise _Reject("invalid_json") from exc


class _Pairs(list):
    __slots__ = ()


class _Const:
    __slots__ = ("text",)

    def __init__(self, text):
        self.text = text


class BigIntPlaceholder:
    """Stands for an integer literal that Python refuses to convert (more than 4300 digits)."""

    def __init__(self, digits: int):
        self.digits = digits

    def __repr__(self):
        return f"<integer with {self.digits} digits>"


def _pointer(path: str, key: str) -> str:
    return f"{path}[{json.dumps(key, ensure_ascii=False)}]"


def decode_json_lenient(text: str) -> tuple[object, dict[str, list]]:
    """Parse JSON text and *record* (instead of raising on) duplicates, NaN/Infinity and huge integers.

    Returns (object with duplicates resolved last-wins, findings). Raises ValueError /
    RecursionError on real syntax problems.  Iterative materialisation (no recursion).
    """
    findings: dict[str, list] = {"duplicates": [], "constants": [], "bigints": []}

    def parse_int(s):
        try:
            return int(s)
        except ValueError:
            return BigIntPlaceholder(len(s.lstrip("-")))

    raw = json.loads(text, object_pairs_hook=_Pairs, parse_constant=_Const, parse_int=parse_int)
    holder = [None]
    stack: list[tuple[object, str, Any]] = [(raw, "$", lambda v: holder.__setitem__(0, v))]
    while stack:
        node, path, setter = stack.pop()
        if isinstance(node, _Pairs):
            obj: dict = {}
            last: dict[str, int] = {}
            for index, (key, _value) in enumerate(node):
                if key in last:
                    findings["duplicates"].append((path, key))
                last[key] = index
                obj.setdefault(key, None)
            setter(obj)
            for index, (key, value) in enumerate(node):
                if last[key] == index:
                    stack.append((value, _pointer(path, key), (lambda o, k: (lambda v: o.__setitem__(k, v)))(obj, key)))
                else:  # still walk the discarded duplicate value for nested findings
                    stack.append((value, _pointer(path, key) + "(duplicate)", lambda v: None))
        elif isinstance(node, list):
            arr = [None] * len(node)
            setter(arr)
            for index, value in enumerate(node):
                stack.append((value, f"{path}[{index}]", (lambda a, i: (lambda v: a.__setitem__(i, v)))(arr, index)))
        elif isinstance(node, _Const):
            findings["constants"].append((path, node.text))
            setter(float(node.text))
        elif isinstance(node, BigIntPlaceholder):
            findings["bigints"].append((path, node.digits))
            setter(node)
        else:
            setter(node)
    return holder[0], findings


def line_of_offset(text: str, index: int) -> int:
    return text.count("\n", 0, max(0, index)) + 1


_KEY_LINE_RE = re.compile(r'^\s*"((?:[^"\\]|\\.)*)"\s*:')


def key_line_index(text: str) -> dict[str, list[int]]:
    """Approximate line numbers of object member names (for messages: good enough to navigate)."""
    lines: dict[str, list[int]] = defaultdict(list)
    for number, line in enumerate(text.splitlines(), 1):
        match = _KEY_LINE_RE.match(line)
        if match:
            try:
                key = json.loads(f'"{match.group(1)}"')
            except ValueError:
                continue
            lines[key].append(number)
    return lines


# ---------------------------------------------------------------------------
# Catalog model
# ---------------------------------------------------------------------------
@dataclass
class Catalog:
    locale: str
    display_name: str
    messages: dict[str, str]                 # insertion order = file order (catalog.py:120-131)
    parameters: dict[str, frozenset[str]]
    path: str = ""
    sha256: str = ""
    size: int = 0

    def render(self, key: str, values: Mapping[str, object] | None = None) -> str:
        """catalog.py:73-81 (without the value type checks)."""
        values = dict(values or {})
        if key not in self.messages:
            raise KeyError(key)
        if set(values) != self.parameters[key]:
            raise ValueError("parameter_mismatch")
        return self.messages[key].format_map(values)

    @property
    def known(self) -> str:
        return KNOWN_BASES.get(self.sha256, "")


class BaseError(Exception):
    pass


def read_bytes_limited(path: Path) -> bytes:
    """locale_files.py:57-64 read pattern (raises OSError, returns at most MAX+1 bytes)."""
    with Path(path).open("rb") as stream:
        return stream.read(MAX_CATALOG_BYTES + 1)


def load_base(path: str | Path) -> Catalog:
    """Load the base zh-CN catalog exactly like LocaleFiles.base (locale_files.py:79-82 + catalog.py:104-136, base=None)."""
    path = Path(path)
    try:
        data = read_bytes_limited(path)
    except OSError as exc:
        raise BaseError(f"cannot read base catalog {path}: {exc} (catalog_unavailable)") from exc
    if len(data) > MAX_CATALOG_BYTES:
        raise BaseError(f"base catalog {path} is larger than {MAX_CATALOG_BYTES} bytes (too_large)")
    try:
        payload = decode_json_upstream(data)
    except _Reject as exc:
        raise BaseError(f"base catalog {path} is not valid upstream JSON ({exc.code})") from exc
    violations = check_payload(payload, None)
    if violations:
        first = violations[0]
        raise BaseError(f"base catalog {path} fails upstream validation: {first.code}: {first.detail}")
    messages = dict(payload["messages"])
    parameters = {key: parameter_names(text) for key, text in messages.items()}
    return Catalog(payload["locale"], payload["display_name"], messages, parameters, str(path),
                   hashlib.sha256(data).hexdigest(), len(data))


# ---------------------------------------------------------------------------
# Violations and the full validation pipeline
# ---------------------------------------------------------------------------
@dataclass
class Violation:
    rule: str
    detail: str
    where: str = "$"
    line: int | None = None
    code: str = ""
    stage: int = 40
    paths: tuple[str, ...] = ("install", "load")
    seq: int = 0
    secondary: bool = False   # True when upstream would stop earlier and never reach this check

    def __post_init__(self):
        info = RULES[self.rule]
        if not self.code:
            self.code = info["code"]
        if self.paths == ("install", "load"):
            self.paths = tuple(info["paths"])

    @property
    def refs(self) -> str:
        return rule_refs(self.rule)

    def as_dict(self) -> dict:
        return dict(rule=self.rule, code=self.code, where=self.where, line=self.line, detail=self.detail,
                    paths=list(self.paths), upstream=RULES[self.rule]["refs"], secondary=self.secondary)


def check_payload(payload: object, base: Catalog | None, *, key_lines: Mapping[str, list[int]] | None = None,
                  suggest: bool = True) -> list[Violation]:
    """catalog.py:104-136 make_catalog, but collecting every violation in upstream order."""
    out: list[Violation] = []
    lines = key_lines or {}

    def add(rule, detail, where="$", line=None):
        out.append(Violation(rule, detail, where, line, stage=STAGE["catalog"], seq=len(out)))

    if not isinstance(payload, dict):
        add("schema.fields", f"top level is a JSON {json_type(payload)}, not an object")
        return out
    missing = sorted(REQUIRED_FIELDS - set(payload))
    extra = sorted(set(payload) - REQUIRED_FIELDS)
    if missing or extra:
        parts = []
        if missing:
            parts.append("missing field(s) " + ", ".join(missing))
        if extra:
            parts.append("extra field(s) " + ", ".join(repr(e) for e in extra) + " (no comments/metadata allowed)")
        add("schema.fields", "; ".join(parts))
    if "format_version" in payload:
        value = payload["format_version"]
        if type(value) is not int or value != FORMAT_VERSION:
            add("schema.format_version", f"format_version is {value!r} ({json_type(value)}); must be the integer {FORMAT_VERSION}",
                "$.format_version", _first(lines, "format_version"))
    if "catalog_id" in payload and payload["catalog_id"] != CATALOG_ID:
        add("schema.catalog_id", f"catalog_id is {payload['catalog_id']!r}; must be {CATALOG_ID!r}", "$.catalog_id",
            _first(lines, "catalog_id"))
    locale = payload.get("locale")
    if "locale" in payload:
        problem = locale_problem(locale)
        if problem:
            add("locale.syntax", problem, "$.locale", _first(lines, "locale"))
    if "display_name" in payload:
        name = payload["display_name"]
        where, line = "$.display_name", _first(lines, "display_name")
        if not isinstance(name, str):
            add("display_name", f"display_name must be a string, got {json_type(name)}", where, line)
        else:
            if not name.strip():
                add("display_name", "display_name is empty or whitespace only", where, line)
            if len(name) > MAX_DISPLAY_NAME_CHARS:
                add("display_name", f"display_name is {len(name)} characters (> {MAX_DISPLAY_NAME_CHARS})", where, line)
            if "\n" in name or "\r" in name:
                add("display_name", "display_name contains a line break (CR/LF)", where, line)
    if "messages" in payload:
        source = payload["messages"]
        if not isinstance(source, dict):
            add("messages.container", f"messages must be a JSON object, got {json_type(source)}", "$.messages",
                _first(lines, "messages"))
        else:
            if len(source) > MAX_CATALOG_MESSAGES:
                add("messages.container", f"messages has {len(source)} entries (> {MAX_CATALOG_MESSAGES})", "$.messages")
            hash_index = _hash_index(base) if (base is not None and suggest) else {}
            for key, text in source.items():
                where, line = f"messages[{json.dumps(key, ensure_ascii=False)}]", _first(lines, key)
                if not isinstance(key, str) or not KEY_RE.fullmatch(key):
                    add("message.key_syntax", f"key {key!r} does not match the key pattern", where, line)
                if not isinstance(text, str):
                    add("message.value_type", f"value is a JSON {json_type(text)}, not a string", where, line)
                    if base is not None and key not in base.messages:
                        add("message.unknown_key", _unknown_detail(key, base, hash_index), where, line)
                    continue
                if len(text) > MAX_MESSAGE_CHARS:
                    add("message.length", f"value is {len(text)} characters (> {MAX_MESSAGE_CHARS})", where, line)
                try:
                    names: frozenset[str] | None = parameter_names(text)
                except PlaceholderError as exc:
                    add("message.placeholder", exc.reason, where, line)
                    names = None
                if base is not None:
                    if key not in base.messages:
                        add("message.unknown_key", _unknown_detail(key, base, hash_index), where, line)
                    elif names is not None and names != base.parameters[key]:
                        expected = base.parameters[key]
                        bits = []
                        if expected - names:
                            bits.append("missing " + ", ".join("{%s}" % n for n in sorted(expected - names)))
                        if names - expected:
                            bits.append("unexpected " + ", ".join("{%s}" % n for n in sorted(names - expected)))
                        add("message.parameters", "; ".join(bits) + f" (base: {base.messages[key]!r})", where, line)
    if base is None:
        if locale != BASE_LOCALE or not (isinstance(payload.get("messages"), dict) and payload["messages"]):
            add("base.invalid", "a base catalog needs locale zh-CN and at least one message")
    elif locale == BASE_LOCALE:
        add("locale.reserved_base", "zh-CN is the built-in base locale; a patch must use another locale", "$.locale",
            _first(lines, "locale"))
    return out


def _first(lines: Mapping[str, list[int]], key: str) -> int | None:
    found = lines.get(key)
    return found[0] if found else None


def _hash_index(base: Catalog) -> dict[str, list[str]]:
    index: dict[str, list[str]] = defaultdict(list)
    for key in base.messages:
        index[key.rsplit(".", 1)[-1]].append(key)
    return index


def _unknown_detail(key: object, base: Catalog, hash_index: Mapping[str, list[str]]) -> str:
    detail = f"key {key!r} is not in the base catalog"
    if isinstance(key, str):
        same_hash = [k for k in hash_index.get(key.rsplit(".", 1)[-1], []) if k != key]
        if same_hash and re.fullmatch(r"[a-z]?[0-9a-f]{8,10}", key.rsplit(".", 1)[-1]):
            detail += f"; same text-hash suffix exists as {same_hash[0]!r} (key renamed upstream? run keymigrate.py)"
    return detail


@dataclass
class ValidationResult:
    pack_path: str
    file_name: str
    size: int | None = None
    sha256: str | None = None
    payload: object = None
    violations: list[Violation] = field(default_factory=list)
    serialized_size: int | None = None
    stats: dict = field(default_factory=dict)

    def first_error(self, path: str) -> Violation | None:
        relevant = [v for v in self.violations if path in v.paths]
        return min(relevant, key=lambda v: (v.stage, v.seq)) if relevant else None

    def accepted(self, mode: str) -> bool:
        paths = ("install", "load") if mode == "both" else (mode,)
        return all(self.first_error(p) is None for p in paths)

    def as_dict(self, mode: str) -> dict:
        return dict(pack=self.pack_path, file_name=self.file_name, size=self.size, sha256=self.sha256,
                    serialized_size=self.serialized_size, mode=mode, accepted=self.accepted(mode),
                    upstream_first_error={p: (lambda v: v.code if v else None)(self.first_error(p))
                                          for p in ("install", "load")},
                    violations=[v.as_dict() for v in self.violations], stats=self.stats)


def validate_pack_file(path: str | Path, base: Catalog, *, file_name: str | None = None) -> ValidationResult:
    """Every upstream acceptance rule for one pack file, in upstream order.

    install path = LocaleFiles.install (locale_files.py:119-133), the Settings import button;
    load path    = LocaleFiles.load/available (locale_files.py:94-117) for a file copied into config/locales.
    """
    path = Path(path)
    name = file_name if file_name is not None else path.name
    result = ValidationResult(str(path), name)
    try:
        _validate_into(result, path, name, base)
    finally:
        _finish_stats(result, base)
        _mark_secondary(result)
    return result


def _mark_secondary(result: ValidationResult) -> None:
    """A violation is primary when it is the error upstream raises first on some path."""
    firsts = {id(v) for v in (result.first_error("install"), result.first_error("load")) if v is not None}
    for v in result.violations:
        v.secondary = id(v) not in firsts


BOM = chr(0xFEFF)


def _validate_into(result: ValidationResult, path: Path, name: str, base: Catalog) -> None:
    seq = [0]

    def add(rule, detail, where="$", line=None, stage=None):
        v = Violation(rule, detail, where, line, stage=stage if stage is not None else STAGE.get(rule, 40),
                      seq=seq[0])
        seq[0] += 1
        result.violations.append(v)
        return v

    # --- install: LocaleFiles.install suffix check (locale_files.py:121-122)
    suffix = Path(name).suffix
    if suffix.casefold() != ".json":
        add("file.suffix", f"file name {name!r} has suffix {suffix!r}; the import dialog path must end in .json")
    # --- load: available() globs *.json and loads stem (locale_files.py:108-116, 84-86)
    stem = Path(name).stem if suffix.casefold() == ".json" else None
    if stem is None:
        add("load.glob", f"{name!r} would not be picked up from config/locales (needs a .json suffix)")
    elif stem == BASE_LOCALE:
        add("load.base_stem", "a file named zh-CN.json in config/locales is never read (load('zh-CN') returns the "
            "built-in base); rename it to <locale>.json")
    else:
        problem = None
        if not valid_locale(stem):
            problem = f"file stem {stem!r} is not a valid locale: {locale_problem(stem)}"
        elif windows_reserved_file_name(f"{stem}.json"):
            problem = f"file stem {stem!r} is a Windows reserved device name"
        if problem:
            add("load.stem", problem + "; available() would silently skip this file (rename it to <locale>.json)")
    # --- read (locale_files.py:57-64)
    try:
        data = read_bytes_limited(path)
    except OSError as exc:
        add("file.read", f"cannot read {path}: {exc}")
        return
    if len(data) > MAX_CATALOG_BYTES:
        try:
            result.size = path.stat().st_size
            # upstream stops here; keep diagnosing the whole file unless it is absurdly large
            full = path.read_bytes() if result.size <= 16 * MAX_CATALOG_BYTES else None
        except OSError:
            result.size, full = len(data), None
        add("file.size", f"file is {result.size} bytes (> {MAX_CATALOG_BYTES} = 4 MiB)")
        if full is None:
            return
        data = full
    else:
        result.size = len(data)
    result.sha256 = hashlib.sha256(data).hexdigest()

    # --- decode (json_store.py:33-41): the exact upstream code first, then every other JSON problem
    strict_code = None
    try:
        payload = decode_json_upstream(data)
    except _Reject as exc:
        strict_code = exc.code
        payload = None
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        hint = ""
        if data[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in data[:200]:
            hint = " (file looks UTF-16 encoded; save as UTF-8 without BOM)"
        bad_line = data.count(b"\n", 0, exc.start) + 1
        add("json.utf8", f"not UTF-8 at byte {exc.start} (line {bad_line}): {exc.reason}{hint}",
            line=bad_line, stage=STAGE["json"])
        return
    lenient_text = text
    if text.startswith(BOM):
        add("json.bom", "file starts with a UTF-8 BOM (EF BB BF); save as UTF-8 without BOM", stage=STAGE["json"])
        lenient_text = text[1:]
    try:
        lenient, findings = decode_json_lenient(lenient_text)
    except RecursionError:
        add("json.depth", "JSON nesting is too deep (RecursionError)", stage=STAGE["json"])
        return
    except ValueError as exc:
        if isinstance(exc, json.JSONDecodeError):
            add("json.syntax", f"invalid JSON at line {exc.lineno} column {exc.colno}: {exc.msg}",
                line=exc.lineno, stage=STAGE["json"])
        else:
            add("json.syntax", f"invalid JSON: {exc}", stage=STAGE["json"])
        return
    key_lines = key_line_index(lenient_text)
    for path_, key in findings["duplicates"]:
        add("json.duplicate_key", f"duplicate member {key!r} in {path_}", where=_pointer(path_, key),
            line=(key_lines.get(key) or [None])[-1], stage=STAGE["json"])
    for path_, literal in findings["constants"]:
        add("json.constant", f"non-JSON number literal {literal} at {path_}", where=path_, stage=STAGE["json"])
    for path_, digits in findings["bigints"]:
        add("json.bigint", f"integer with {digits} digits at {path_} (Python refuses > 4300 digits)", where=path_,
            stage=STAGE["json"])
    if strict_code is not None:
        # the violation upstream actually raises comes first; the others are listed as "also wrong"
        json_violations = [v for v in result.violations if v.stage == STAGE["json"]]
        primary = next((v for v in json_violations if v.code == strict_code), None)
        if primary is None:
            primary = add("json.syntax", f"upstream decode_json raises {strict_code}", stage=STAGE["json"])
        for v in json_violations:
            if v is not primary:
                v.stage = STAGE["json.extra"]
        primary.seq = -1
        payload = lenient
    result.payload = payload

    # --- make_catalog (catalog.py:104-136)
    for v in check_payload(payload, base, key_lines=key_lines):
        v.seq = seq[0]
        seq[0] += 1
        result.violations.append(v)
    locale = payload.get("locale") if isinstance(payload, dict) else None

    # --- install: _target(catalog.locale) (locale_files.py:84-86, 125)
    if isinstance(locale, str) and valid_locale(locale) and locale != BASE_LOCALE and \
            windows_reserved_file_name(f"{locale}.json"):
        add("locale.target_name", f"locale {locale!r} maps to the Windows reserved device name {locale}.json",
            "$.locale", _first(key_lines, "locale"))
    # --- load: locale_mismatch (locale_files.py:98-99)
    if stem is not None and isinstance(locale, str) and locale != stem:
        add("load.locale_mismatch", f"file is named {name!r} but declares locale {locale!r}; "
            f"name it {locale}.json if it is copied into config/locales", "$.locale", _first(key_lines, "locale"))
    # --- install: re-serialise (locale_files.py:129-131)
    if isinstance(payload, dict):
        try:
            serialized = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        except (TypeError, ValueError):
            serialized = None
        if serialized is not None:
            try:
                encoded = serialized.encode("utf-8")
            except UnicodeEncodeError as exc:
                bad = serialized[exc.start:exc.end]
                add("install.serialize_encoding",
                    f"lone surrogate {bad.encode('unicode_escape').decode()} cannot be encoded as UTF-8 "
                    "(write the real character or a valid surrogate pair)", where=_surrogate_where(payload))
            else:
                result.serialized_size = len(encoded)
                if len(encoded) > MAX_CATALOG_BYTES:
                    add("install.serialized_size",
                        f"re-serialised pack is {len(encoded)} bytes (> {MAX_CATALOG_BYTES}) although the file is "
                        f"{result.size} bytes")


def _surrogate_where(payload: dict) -> str:
    def has_surrogate(s):
        return isinstance(s, str) and any(0xD800 <= ord(c) <= 0xDFFF for c in s)
    for fld in ("locale", "display_name", "catalog_id"):
        if has_surrogate(payload.get(fld)):
            return f"$.{fld}"
    messages = payload.get("messages")
    if isinstance(messages, dict):
        for key, value in messages.items():
            if has_surrogate(key) or has_surrogate(value):
                return f"messages[{json.dumps(key)}]"
    return "$"


def _finish_stats(result: ValidationResult, base: Catalog) -> None:
    payload = result.payload
    stats: dict[str, Any] = {"base_messages": len(base.messages)}
    if isinstance(payload, dict):
        stats["locale"] = payload.get("locale")
        stats["display_name"] = payload.get("display_name")
        messages = payload.get("messages")
        if isinstance(messages, dict):
            known = [k for k in messages if k in base.messages]
            stats["messages"] = len(messages)
            stats["known_keys"] = len(known)
            stats["coverage_percent"] = round(100.0 * len(known) / max(1, len(base.messages)), 2)
            stats["identical_to_base"] = sum(1 for k in known if messages[k] == base.messages[k])
            lengths = [len(v) for v in messages.values() if isinstance(v, str)]
            stats["longest_message_chars"] = max(lengths) if lengths else 0
    stats["raw_bytes"] = result.size
    stats["serialized_bytes"] = result.serialized_size
    stats["byte_limit"] = MAX_CATALOG_BYTES
    result.stats = stats


# ---------------------------------------------------------------------------
# Display projection replica (display_projection.py + locale_files.literal_keys)
# ---------------------------------------------------------------------------
def literal_keys(base: Catalog) -> dict[str, str]:
    """locale_files.py:23-35: rendered param-less text -> first key in (common.* first, len, key) order."""
    keys: dict[str, str] = {}
    for key, text in sorted(base.messages.items(),
                            key=lambda row: (not row[0].startswith("common."), len(row[0]), row[0])):
        if text.strip() and not base.parameters[key]:
            keys.setdefault(text.format_map({}), key)
    return keys


@dataclass(frozen=True)
class Template:
    key: str
    regex: re.Pattern
    chunk: str
    length: int


def template_skip_reason(text: str, params: frozenset[str], excluded: frozenset[str] = frozenset()) -> str | None:
    """Why display_projection._compile_templates (display_projection.py:37-61) skips a message, or None."""
    if not params:
        return "no_parameters"
    if "\n" in text:
        return "multiline"
    if text in excluded:
        return "game_name_excluded"
    try:
        parts = list(Formatter().parse(text))
    except ValueError:
        return "unparsable"
    literal = "".join(part[0] for part in parts)
    if len(PROJECTION_CJK_RE.findall(literal)) < MIN_TEMPLATE_CJK:
        return "short_literal"
    return None


def compile_templates(base: Catalog, excluded: frozenset[str] = frozenset()) -> list[Template]:
    """display_projection.py:37-61."""
    compiled = []
    for key, text in base.messages.items():
        if not base.parameters[key] or "\n" in text or text in excluded:
            continue
        try:
            parts = list(Formatter().parse(text))
        except ValueError:
            continue
        literal = "".join(part[0] for part in parts)
        if len(PROJECTION_CJK_RE.findall(literal)) < MIN_TEMPLATE_CJK:
            continue
        pattern, seen = "", set()
        for literal_part, fld, _spec, _conversion in parts:
            pattern += re.escape(literal_part)
            if fld is None:
                continue
            pattern += f"(?P={fld})" if fld in seen else f"(?P<{fld}>.+?)"
            seen.add(fld)
        chunk = max((part[0] for part in parts), key=len)
        compiled.append(Template(key, re.compile(pattern + r"\Z"), chunk, len(literal)))
    compiled.sort(key=lambda row: -row.length)
    return compiled


class Projector:
    """display_projection.project() for one active catalog (base messages overridden by a pack).

    overrides=None models the zh-CN base catalog (projection disabled, display_projection.py:71-73).
    """

    def __init__(self, base: Catalog, overrides: Mapping[str, str] | None, excluded: frozenset[str] = frozenset(),
                 *, literal_index: Mapping[str, str] | None = None, templates: list[Template] | None = None):
        self.base = base
        self.disabled = overrides is None
        self.active = dict(base.messages)
        if overrides:
            self.active.update({k: v for k, v in overrides.items() if k in base.messages and isinstance(v, str)})
        index = literal_index if literal_index is not None else literal_keys(base)
        self.keys = {text: key for text, key in index.items() if text.strip() not in excluded}   # :74
        self.templates = templates if templates is not None else compile_templates(base, excluded)  # :75
        self._cache: dict[str, str] = {}

    def render(self, key: str, values: Mapping[str, str]) -> str:
        if set(values) != self.base.parameters[key]:
            raise ValueError("parameter_mismatch")
        return self.active[key].format_map(dict(values))

    def project(self, value):                                   # :80-84
        if self.disabled or not isinstance(value, str) or not value:
            return value
        return self._project(value, None)

    def explain(self, value) -> tuple[object, list[tuple[str, str, str]]]:
        """Like project() but also returns the steps [(rule, key, matched text)] (top-level step first)."""
        trace: list[tuple[str, str, str]] = []
        if self.disabled or not isinstance(value, str) or not value:
            return value, trace
        return self._project(value, trace), trace

    def _project(self, value: str, trace):                       # :105-120
        if trace is None and value in self._cache:
            return self._cache[value]
        key = self.keys.get(value)
        if key is not None:
            if trace is not None:
                trace.append(("literal", key, value))
            result = self.render(key, {})
        elif "\n" in value:
            lines = value.split("\n")
            projected = [self._project(line, trace) if line else line for line in lines]
            result = "\n".join(projected) if projected != lines else value
        else:
            stripped = value.strip()
            if stripped != value and stripped in self.keys:
                if trace is not None:
                    trace.append(("literal_stripped", self.keys[stripped], stripped))
                result = value.replace(stripped, self.render(self.keys[stripped], {}), 1)
            else:
                templated = self._match_template(stripped, trace)
                if templated is not None:
                    result = value.replace(stripped, templated, 1) if stripped != value else templated
                else:
                    result = value
        if trace is None:
            self._cache[value] = result
        return result

    def _match_template(self, value: str, trace):                # :87-102
        if "\n" in value or not PROJECTION_CJK_RE.search(value):
            return None
        for tpl in self.templates:
            if tpl.chunk and tpl.chunk not in value:
                continue
            match = tpl.regex.match(value)
            if match is None:
                continue
            if trace is not None:
                trace.append(("template", tpl.key, value))
            values = {name: self._project(text, trace) for name, text in match.groupdict().items()}
            try:
                return self.render(tpl.key, values)
            except (ValueError, KeyError, IndexError):
                return None
        return None


SAMPLE_VALUE = "⟦{name}⟧"   # ⟦name⟧: no CJK, never a registered text


def sample_values(params: Iterable[str]) -> dict[str, str]:
    return {name: SAMPLE_VALUE.format(name=name) for name in params}


@dataclass
class ProjectionStatus:
    key: str
    status: str            # ok | blank | game_name_excluded | duplicate_shadowed | template_multiline |
                           # template_short_literal | template_edge_whitespace | template_shadowed | template_unmatched
    winner: str | None = None
    explanation: str = ""


PROJECTION_EXPLANATIONS = {
    "blank": ("whitespace-only zh text is never indexed for whole-text projection", [f"{LF}:33"]),
    "game_name_excluded": ("zh text equals an official game name from the static database; set_display_catalog removes "
                           "it from projection so it always shows Chinese (upstream behaviour, not fixable in the pack)",
                           [f"{DP}:42", f"{DP}:74", f"{GN}:10-33", "src/ui/app.py:102-106"]),
    "duplicate_shadowed": ("another key has the same zh text and wins the literal index (common.* first, then shortest "
                           "key, then alphabetical); whole-text projection always shows the winner's translation",
                           [f"{LF}:29-34", f"{DP}:107-109"]),
    "template_multiline": ("parameterised zh text contains a line break; _compile_templates skips it, so it is only "
                           "translated where code renders the key with a catalog", [f"{DP}:42"]),
    "template_short_literal": ("literal part of the template has fewer than 2 CJK characters; _compile_templates skips "
                               "it to avoid matching arbitrary text", [f"{DP}:48-50"]),
    "template_edge_whitespace": ("template starts/ends with whitespace but _match_template is called with value.strip() "
                                 "while the regex keeps the whitespace and is anchored (match + \\Z)",
                                 [f"{DP}:53", f"{DP}:59", f"{DP}:114-119"]),
    "template_shadowed": ("another template with an equal or longer literal matches the same rendered line first "
                          "(templates are tried longest literal first, ties in catalog order)", [f"{DP}:60", f"{DP}:90-101"]),
    "template_unmatched": ("the rendered zh line is not matched by its own template", [f"{DP}:87-102"]),
}


def projection_status(key: str, base: Catalog, projector: Projector, excluded: frozenset[str]) -> ProjectionStatus:
    """What happens when the zh text of `key` reaches a Qt setter under an active (non-zh) catalog."""
    text = base.messages[key]
    params = base.parameters[key]
    if not params:
        rendered = text.format_map({})
        if not text.strip():
            return ProjectionStatus(key, "blank")
        if rendered.strip() in excluded:
            return ProjectionStatus(key, "game_name_excluded")
        _out, trace = projector.explain(rendered)
        top = trace[0] if trace else None
        if top and top[1] == key:
            return ProjectionStatus(key, "ok")
        if top and top[0].startswith("literal"):
            return ProjectionStatus(key, "duplicate_shadowed", top[1])
        return ProjectionStatus(key, "template_unmatched", top[1] if top else None)
    reason = template_skip_reason(text, params, excluded)
    if reason == "multiline":
        return ProjectionStatus(key, "template_multiline")
    if reason == "game_name_excluded":
        return ProjectionStatus(key, "game_name_excluded")
    if reason == "short_literal":
        return ProjectionStatus(key, "template_short_literal")
    if text != text.strip():
        return ProjectionStatus(key, "template_edge_whitespace")
    rendered = text.format_map(sample_values(params))
    _out, trace = projector.explain(rendered)
    top = trace[0] if trace else None
    if top and top[1] == key:
        return ProjectionStatus(key, "ok")
    if top:
        return ProjectionStatus(key, "template_shadowed" if top[0] == "template" else "duplicate_shadowed", top[1])
    return ProjectionStatus(key, "template_unmatched")


# ---------------------------------------------------------------------------
# Official game names (game_names.py) and upstream source usage (export_key_context.py)
# ---------------------------------------------------------------------------
def official_game_names(database_path: str | Path) -> frozenset[str]:
    """game_names.py:10-33 replica (read-only SQLite URI)."""
    path = Path(database_path)
    if not path.is_file():
        return frozenset()
    names: set[str] = set()
    try:
        connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    except sqlite3.Error:
        return frozenset()
    try:
        tables = [row[0] for row in connection.execute("select name from sqlite_master where type='table'")]
        for table in tables:
            columns = [row[1] for row in connection.execute(f'pragma table_info("{table}")')]
            for column in columns:
                if column.endswith(GAME_NAME_SUFFIXES):
                    for (value,) in connection.execute(f'select distinct "{column}" from "{table}"'):
                        if isinstance(value, str) and value.strip():
                            names.add(value.strip())
    except sqlite3.Error:
        return frozenset()
    finally:
        connection.close()
    return frozenset(names)


@dataclass
class SourceUsage:
    literals: dict[str, set[str]]            # stripped string constant -> files (export_key_context.py:33-45)
    none_catalog: dict[str, set[str]]        # key passed as localized_text(None, key, ...)

    def usage(self, key: str, text: str, params: frozenset[str]) -> str:
        """export_key_context.py:56-65 classification."""
        if key in self.literals:
            return "key"
        if text.strip() in self.literals and not params:
            return "whole_text_projection"
        if key.startswith("analysis_core."):
            return "analysis_core_output"
        return "unlocated"

    def needs_projection(self, key: str, text: str, params: frozenset[str]) -> bool:
        """True when the translation can only reach the screen through display projection."""
        if key in self.none_catalog:
            return True
        return self.usage(key, text, params) in ("whole_text_projection", "analysis_core_output")


def scan_source_usage(src_root: str | Path) -> SourceUsage:
    root = Path(src_root)
    literals: dict[str, set[str]] = defaultdict(set)
    none_catalog: dict[str, set[str]] = defaultdict(set)
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root.parent).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                literals[node.value.strip()].add(rel)
            elif isinstance(node, ast.Call):
                func = node.func
                name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
                if name == "localized_text" and len(node.args) >= 2 and isinstance(node.args[0], ast.Constant) \
                        and node.args[0].value is None and isinstance(node.args[1], ast.Constant) \
                        and isinstance(node.args[1].value, str):
                    none_catalog[node.args[1].value].add(rel)
    return SourceUsage(dict(literals), dict(none_catalog))


# ---------------------------------------------------------------------------
# Pack writing in upstream's own serialisation (locale_files.py:129)
# ---------------------------------------------------------------------------
def serialize_pack(payload: Mapping[str, Any]) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def char_category(ch: str) -> str:
    return unicodedata.category(ch)
