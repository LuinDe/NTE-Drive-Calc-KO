# Shared helpers for the 2.4.0 language-pack tooling (tm-builder).
# Re-implements the upstream catalog rules (src/domain/localization/catalog.py,
# src/integrations/preferences/locale_files.py, src/ui/common/display_projection.py at 5a9e554)
# without importing any application module.  Run every tool with `python -I -B`.
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from string import Formatter

# Every path derives from this file's location, <WORK>/l10n-240/tools/l10n_common.py, and none names a user folder:
# L10N is the repository holding tools/, WORK its parent folder (which also holds official240, upstream, ...).
L10N = Path(__file__).resolve().parents[1]
WORK = L10N.parent
DATA = L10N / "data"
PACKS = L10N / "packs"
WORKDIR = L10N / "work"

# Inputs (read-only)
CATALOG = WORK / "official240" / "app" / "_internal" / "assets" / "locales" / "zh-CN.json"
CATALOG_SHA256 = "9345ee65e7cc7c96c259529f8b099c50d769c57eb8d8093498596c6eb2e62878"
GAME_DB = WORK / "official240" / "app" / "_internal" / "data" / "game_static.sqlite3"
SRC_240 = WORK / "official240" / "verify" / "tree_5a9e554" / "src"      # == tag 2.4.0 (5a9e554)
UPSTREAM = WORK / "upstream"                                             # git, has 0e7a6b4 (2.3.1)
UPSTREAM_231 = "0e7a6b4"
KO_REPO = WORK / "NTE-Drive-Calc-KO"                                     # git, tag v2.3.1-ko
KO_TAG = "v2.3.1-ko"
GLOBAL_SRC = WORK / "NTE-Drive-Calc-Global" / "src"                      # == v2.3.7 src
NANOKA = DATA / "nanoka" / "1.5.4"
# The KO patch kit translation_kit_231 is the maintainer's private backup, outside every repository: its folder
# comes only from a tool's --kit option or this environment variable (kit_dir); there is no default path.
KIT_ENV = "NTE_KO_KIT"
KIT_FILES = ("mapping_231.json", "new_translations.json", "glossary_231.json",
             "delta/native_terms_ko_final.json", "delta/db_text_ko.json")

# Catalog contract (catalog.py)
BASE_LOCALE = "zh-CN"
CATALOG_ID = "nte-ui"
FORMAT_VERSION = 1
MAX_CATALOG_MESSAGES = 16384
MAX_MESSAGE_CHARS = 4096
MAX_CATALOG_BYTES = 4 * 1024 * 1024        # locale_files.py
_LOCALE = re.compile(r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*")
_KEY = re.compile(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+")
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

# Same Han range as display_projection._CJK / check_ui_text_coverage.CJK ([一-鿿]).
CJK = re.compile("[\u4e00-\u9fff]")
HANGUL = re.compile("[\uac00-\ud7a3\u3131-\u318e]")
KANA = re.compile("[\u3040-\u30ff]")


class ContractError(ValueError):
    pass


def kit_dir(value: str | os.PathLike | None = None, need: tuple[str, ...] = KIT_FILES) -> Path:
    """The KO kit folder: `value` (a tool's --kit) or else the NTE_KO_KIT environment variable.
    SystemExit when neither is set or when the folder lacks one of the `need` files."""
    raw = (os.fspath(value) if value is not None else os.environ.get(KIT_ENV, "")).strip()
    if not raw:
        raise SystemExit(f"the KO kit folder (translation_kit_231) is needed: pass --kit DIR or set {KIT_ENV}")
    kit = Path(raw)
    missing = [name for name in need if not (kit / name).is_file()]
    if missing:
        raise SystemExit(f"not a KO kit folder (translation_kit_231): {kit} lacks {', '.join(missing)}")
    return kit


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def cjk_count(text: str) -> int:
    return len(CJK.findall(text))


def valid_locale(value: object) -> bool:
    if not isinstance(value, str) or len(value) > 40 or not _LOCALE.fullmatch(value):
        return False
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
    return value == "-".join(canonical)


def parameter_names(text: str) -> frozenset[str]:
    """catalog.parameter_names: only {name}; specs, conversions, indexes and attributes are invalid."""
    names = set()
    try:
        for _literal, field, spec, conversion in Formatter().parse(text):
            if field is None:
                continue
            if not _NAME.fullmatch(field) or spec or conversion:
                raise ContractError("invalid_placeholder")
            names.add(field)
    except ContractError:
        raise
    except ValueError as exc:
        raise ContractError("invalid_placeholder") from exc
    return frozenset(names)


def render_plain(text: str) -> str:
    """TextCatalog.render(key) for a parameterless message: format_map({}) (unescapes {{ }})."""
    return text.format_map({})


def escape_braces(text: str) -> str:
    return text.replace("{", "{{").replace("}", "}}")


def unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ContractError("duplicate_key")
        out[key] = value
    return out


def _reject_constant(_value):
    raise ContractError("invalid_json")


def decode_json_bytes(data: bytes) -> object:
    """json_store.decode_json: UTF-8, duplicate keys and NaN/Infinity rejected."""
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=_reject_constant)


def load_catalog() -> dict:
    data = CATALOG.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != CATALOG_SHA256:
        raise SystemExit(f"catalog hash mismatch: {digest}")
    payload = decode_json_bytes(data)
    return payload


def validate_pack(payload: object, base_messages: dict[str, str]) -> list[str]:
    """Re-implementation of make_catalog(payload, base=...) plus LocaleFiles.install size limit."""
    problems = []
    fields = {"format_version", "catalog_id", "locale", "display_name", "messages"}
    if not isinstance(payload, dict) or set(payload) != fields:
        return ["invalid_schema"]
    if type(payload["format_version"]) is not int or payload["format_version"] != FORMAT_VERSION:
        problems.append("unsupported_format")
    if payload["catalog_id"] != CATALOG_ID:
        problems.append("incompatible_catalog")
    locale, name = payload["locale"], payload["display_name"]
    if (not valid_locale(locale) or not isinstance(name, str) or not name.strip() or len(name) > 80
            or "\n" in name or "\r" in name):
        problems.append("invalid_locale")
    if locale == BASE_LOCALE:
        problems.append("reserved_locale")
    messages = payload["messages"]
    if not isinstance(messages, dict) or len(messages) > MAX_CATALOG_MESSAGES:
        return problems + ["invalid_messages"]
    base_params = {k: parameter_names(v) for k, v in base_messages.items()}
    for key, text in messages.items():
        if not isinstance(key, str) or not _KEY.fullmatch(key) or not isinstance(text, str) or len(text) > MAX_MESSAGE_CHARS:
            problems.append(f"invalid_message:{key}")
            continue
        try:
            names = parameter_names(text)
        except ContractError:
            problems.append(f"invalid_placeholder:{key}")
            continue
        if key not in base_messages:
            problems.append(f"unknown_key:{key}")
        elif names != base_params[key]:
            problems.append(f"parameter_mismatch:{key}")
    data = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if len(data) > MAX_CATALOG_BYTES:
        problems.append("too_large")
    return problems


# ---------------------------------------------------------------- templates
def format_parts(text: str):
    """Split a str.format-style template.  Returns (segments, fields) where segments are the
    runtime literal texts around the fields (len(fields)+1 items) and fields are
    (field_name, spec, conversion).  Raises ValueError on malformed braces."""
    segments, fields, cur = [], [], ""
    for literal, field, spec, conv in Formatter().parse(text):
        cur += literal
        if field is not None:
            segments.append(cur)
            cur = ""
            fields.append((field, spec or "", conv or ""))
    segments.append(cur)
    return tuple(segments), fields


def format_tokens(text: str):
    """Template as an ordered token list: ('lit', runtime text) / ('field', identity)."""
    out = []
    for literal, field, spec, conv in Formatter().parse(text):
        if literal:
            out.append(("lit", literal))
        if field is not None:
            out.append(("field", field))
    return out


def joined_tokens(node: ast.JoinedStr):
    """f-string AST as tokens; a field's identity is its expression source (conversion/spec dropped,
    because 2.4.0 catalog templates receive pre-formatted values)."""
    out = []
    for value in node.values:
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            if value.value:
                out.append(("lit", value.value))
        elif isinstance(value, ast.FormattedValue):
            out.append(("field", ast.unparse(value.value)))
        else:
            return None
    return out


def tokens_segments(tokens):
    segments, cur = [], ""
    for kind, val in tokens:
        if kind == "lit":
            cur += val
        else:
            segments.append(cur)
            cur = ""
    segments.append(cur)
    return tuple(segments)


def tokens_fields(tokens):
    return [val for kind, val in tokens if kind == "field"]


def tokens_plain(tokens):
    return "".join(val for kind, val in tokens if kind == "lit") if not tokens_fields(tokens) else None


def render_named(tokens, mapping: dict[str, str]) -> str:
    """Rebuild a translated template in catalog form: literal braces escaped, fields renamed."""
    out = []
    for kind, val in tokens:
        if kind == "lit":
            out.append(escape_braces(val))
        else:
            out.append("{" + mapping[val] + "}")
    return "".join(out)


# ---------------------------------------------------------------- python sources
def literal_tables(source: str, names: set[str]) -> dict[str, object]:
    """Module-level NAME = <literal> assignments, read with ast.literal_eval (never imported)."""
    tree = ast.parse(source)
    out: dict[str, object] = {}
    for node in tree.body:
        target, value = None, None
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            target, value = node.targets[0].id, node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            target, value = node.target.id, node.value
        if target in names:
            try:
                out[target] = ast.literal_eval(value)
            except ValueError:
                continue
    return out


def git_show(repo: Path, rev: str, path: str) -> str:
    out = subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{path}"], capture_output=True, check=True)
    return out.stdout.decode("utf-8")


def git_tree(repo: Path, rev: str, prefix: str) -> dict[str, str]:
    out = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", rev, "--", prefix], capture_output=True,
                         check=True).stdout.decode("utf-8")
    res = {}
    for line in out.splitlines():
        meta, path = line.split("\t", 1)
        res[path] = meta.split()[2]
    return res


class GitBlobs:
    """Read-only `git cat-file --batch` reader."""

    def __init__(self, repo: Path):
        self.proc = subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE)

    def get(self, sha: str) -> bytes:
        self.proc.stdin.write((sha + "\n").encode())
        self.proc.stdin.flush()
        header = self.proc.stdout.readline().split()
        size = int(header[2])
        data = self.proc.stdout.read(size)
        self.proc.stdout.read(1)
        return data

    def close(self):
        self.proc.stdin.close()
        self.proc.wait()


def write_json(path: Path, payload: object, *, indent: int | None = 2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=indent)
    path.write_bytes((text + "\n").encode("utf-8"))


def read_json(path: Path) -> object:
    return json.loads(Path(path).read_text(encoding="utf-8"))
