# Build the shared translation memory (data/tm.json) for the 2.4.0 language packs.
"""Translation memory keyed by the exact Chinese source text.

Sources (all read-only; application modules are never imported):
  kit              KO kit translation_kit_231: mapping_231.json + new_translations.json (source-literal
                   bodies), glossary_231.json terms, delta/native_terms_ko_final.json, delta/db_text_ko.json
  ko231-literal    KO v2.3.1-ko src string constants aligned by AST against upstream 0e7a6b4 src
  ko231-terms      KO v2.3.1-ko src/i18n_display.py term tables + src/i18n_desc.py DESC
  global-S/-T      Global 2.3.7 src/i18n_data_{ko,en,ja}.py S (plain) / T (positional {0} templates)
  global-DISPLAY   Global 2.3.7 display tables: ko = src/i18n_display.py term tables + src/i18n_desc.py DESC,
                   en/ja = DISPLAY + DESC of i18n_data_{en,ja}.py

Entry kinds:
  text       zh is a runtime string (what the literal evaluates to; braces are literal)
  template   zh is a 2.4.0 catalog template ({name} parameters, literal braces doubled); candidates were
             aligned from positional/f-string sources by identical fixed text, fields renamed in order
  source-template  a positional/f-string source template that matches no catalog template (hint only)

Personal data: data/tm.json is published with the tools, so it holds no e-mail address.  scrub_personal_data()
replaces every address in an entry's Chinese key and in its fields by EMAIL_PLACEHOLDER before the entries are
written; every translation unit stays (the kit's mapping_231 holds one 2.3.1 message that names a contact address,
which the 2.4.0 catalog no longer has).  The pattern is the e-mail check of the overlay's personal-data scan
(overlay-240 tests/test_personal_data.py), so a scrubbed TM passes that scan.

usage: python -I -B tools/build_tm.py [--kit DIR] [--out data/tm.json]
       python -I -B tools/build_tm.py --scrub-only [--check] [--out data/tm.json]
  --kit         the kit folder translation_kit_231 (default: the NTE_KO_KIT environment variable; no built-in path)
  --scrub-only  apply only the personal-data scrub to the existing --out file and write it with the same serializer
                (entries re-sorted, meta.personal_data set); no source and no kit is read
  --check       with --scrub-only: write nothing; exit 1 when the scrub would change the file
"""
from __future__ import annotations

import argparse
import ast
import collections
import difflib
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from l10n_common import (  # noqa: E402
    CJK, GLOBAL_SRC, HANGUL, KIT_ENV, KO_REPO, KO_TAG, UPSTREAM, UPSTREAM_231, DATA, L10N, ContractError, GitBlobs,
    format_parts, format_tokens, git_show, git_tree, joined_tokens, kit_dir, literal_tables, load_catalog,
    parameter_names, render_named, render_plain, tokens_fields, tokens_segments, write_json, CATALOG_SHA256,
)

LANGS = ("ko", "en", "ja")
DISPLAY_GROUPS = ("NATIVE_TERMS", "CHARACTERS", "SUITS", "FORKS", "ATTRIBUTES", "REACTIONS", "MISC",
                  "EXTRA_TERMS", "OFFICIAL_TERMS")          # TERMS merge order in i18n_display.py
CURATED_GROUPS = ("CHARACTERS", "SUITS", "FORKS", "ATTRIBUTES", "REACTIONS", "MISC", "EXTRA_TERMS",
                  "OFFICIAL_TERMS")
SOURCE_ORDER = ("global-S", "global-T", "global-DISPLAY", "ko231-literal", "ko231-terms", "kit")


# ---------------------------------------------------------------- collection
class Collector:
    def __init__(self):
        # (lang, zh) -> {tr: {"src": set, "n": int, "via": set}}
        self.text = collections.defaultdict(lambda: collections.defaultdict(
            lambda: {"src": set(), "n": 0, "via": set()}))
        # template pairs: list of (lang, zh_tokens, tr_tokens, tag, via, zh_form)
        self.templates = []
        self.stats = collections.Counter()

    def add_text(self, lang, zh, tr, tag, via):
        if not isinstance(zh, str) or not isinstance(tr, str):
            self.stats[f"{tag}:{lang}:non_str"] += 1
            return
        if not CJK.search(zh):
            self.stats[f"{tag}:{lang}:zh_without_cjk"] += 1
            return
        if tr == zh:
            self.stats[f"{tag}:{lang}:identity"] += 1
            return
        if not tr.strip():
            self.stats[f"{tag}:{lang}:empty"] += 1
            return
        slot = self.text[(lang, zh)][tr]
        slot["src"].add(tag)
        slot["n"] += 1
        if via:
            slot["via"].add(via)
        self.stats[f"{tag}:{lang}:text"] += 1

    def add_template(self, lang, zh_tokens, tr_tokens, tag, via, zh_form):
        if not tokens_fields(zh_tokens):
            zh = "".join(v for _k, v in zh_tokens)
            if tokens_fields(tr_tokens):
                self.stats[f"{tag}:{lang}:field_added"] += 1
                return
            self.add_text(lang, zh, "".join(v for _k, v in tr_tokens), tag, via)
            return
        if zh_tokens == tr_tokens:
            self.stats[f"{tag}:{lang}:identity"] += 1
            return
        if not CJK.search("".join(v for k, v in zh_tokens if k == "lit")):
            # kept: punctuation-only templates such as '{0}：{1}' -> '{0}: {1}'
            self.stats[f"{tag}:{lang}:template_without_cjk_literal"] += 1
        self.templates.append((lang, tuple(zh_tokens), tuple(tr_tokens), tag, via, zh_form))
        self.stats[f"{tag}:{lang}:template"] += 1


# ---------------------------------------------------------------- literal bodies (kit)
_QUOTES = ('"', "'", '"""', "'''")


def body_runtime(body: str) -> str | None:
    if "\\" not in body:
        return body
    for q in _QUOTES:
        try:
            value = ast.literal_eval(q + body + q)
        except (SyntaxError, ValueError):
            continue
        if isinstance(value, str):
            return value
    return None


def body_tokens(body: str):
    """Template reading of a literal body: f-string first, then str.format fields."""
    if "{" not in body:
        return None
    for q in _QUOTES:
        try:
            node = ast.parse("f" + q + body + q, mode="eval").body
        except SyntaxError:
            continue
        if isinstance(node, ast.JoinedStr):
            toks = joined_tokens(node)
            if toks is not None and tokens_fields(toks):
                return toks
    runtime = body_runtime(body)
    if runtime is None:
        return None
    try:
        return numbered(format_tokens(runtime))
    except ValueError:
        return None


def numbered(tokens):
    """str.format auto-numbering: '' fields become '0', '1', ... in order."""
    out, i = [], 0
    for kind, val in tokens:
        if kind == "field" and val == "":
            out.append((kind, str(i)))
            i += 1
        else:
            out.append((kind, val))
    return out


def add_body_pair(col: Collector, zh_body: str, ko_body: str, via: str):
    if zh_body == ko_body:
        col.stats["kit:ko:identity"] += 1
        return
    zh_rt, ko_rt = body_runtime(zh_body), body_runtime(ko_body)
    if zh_rt is not None and ko_rt is not None:
        col.add_text("ko", zh_rt, ko_rt, "kit", via)
    zt, kt = body_tokens(zh_body), body_tokens(ko_body)
    if zt is not None and kt is not None and tokens_fields(zt):
        col.add_template("ko", zt, kt, "kit", via, zh_body)


def load_kit(col: Collector, kit: Path):
    mapping = json.loads((kit / "mapping_231.json").read_text(encoding="utf-8"))
    for zh, ko in mapping.items():
        add_body_pair(col, zh, ko, "mapping_231")
    new = json.loads((kit / "new_translations.json").read_text(encoding="utf-8"))
    for zh, ko in new.items():
        add_body_pair(col, zh, ko, "new_translations")
    glossary = json.loads((kit / "glossary_231.json").read_text(encoding="utf-8"))
    for zh, row in glossary["terms"].items():
        col.add_text("ko", zh, row.get("ko"), "kit", "glossary_231:" + str(row.get("source")))
    native = json.loads((kit / "delta" / "native_terms_ko_final.json").read_text(encoding="utf-8"))
    for zh, ko in native["terms"].items():
        col.add_text("ko", zh, ko, "kit", "native_terms_ko_final")
    db = json.loads((kit / "delta" / "db_text_ko.json").read_text(encoding="utf-8"))
    for section in ("new_in_231", "preexisting_gaps"):
        for table in ("desc", "names"):
            for zh, ko in (db.get(section, {}).get(table) or {}).items():
                col.add_text("ko", zh, ko, "kit", f"db_text_ko:{section}.{table}")


# ---------------------------------------------------------------- display tables
def effective_display(tables: dict) -> dict[str, tuple[str, str]]:
    """Whole-string Korean lookup of i18n_display.tr(): EXACT > OFFICIAL > DESC > TERMS (merged in
    DISPLAY_GROUPS order, NATIVE values with Chinese names resolved against the curated groups)."""
    import re
    terms: dict[str, tuple[str, str]] = {}
    for group in DISPLAY_GROUPS:
        for k, v in (tables.get(group) or {}).items():
            terms[k] = (v, group)
    curated: dict[str, str] = {}
    for group in CURATED_GROUPS:
        curated.update(tables.get(group) or {})
    keys = sorted((k for k in curated if len(k) > 1), key=len, reverse=True)
    if keys:
        rx = re.compile("|".join(re.escape(k) for k in keys))
        for k, v in list((tables.get("NATIVE_TERMS") or {}).items()):
            if CJK.search(v):
                fixed = rx.sub(lambda m: curated[m.group(0)], v)
                if fixed != v and terms.get(k, (None,))[0] == v:
                    terms[k] = (fixed, "NATIVE_TERMS")
    out = dict(terms)
    for k, v in (tables.get("DESC") or {}).items():
        out[k] = (v, "DESC")
    for k, v in (tables.get("OFFICIAL_TERMS") or {}).items():
        out[k] = (v, "OFFICIAL_TERMS")
    for k, v in (tables.get("EXACT_TERMS") or {}).items():
        out[k] = (v, "EXACT_TERMS")
    return out


def load_global(col: Collector):
    groups = set(DISPLAY_GROUPS) | {"EXACT_TERMS"}
    ko = literal_tables((GLOBAL_SRC / "i18n_data_ko.py").read_text(encoding="utf-8"), {"S", "T"})
    tables = literal_tables((GLOBAL_SRC / "i18n_display.py").read_text(encoding="utf-8"), groups)
    tables.update(literal_tables((GLOBAL_SRC / "i18n_desc.py").read_text(encoding="utf-8"), {"DESC"}))
    per_lang = {"ko": (ko, effective_display(tables))}
    for lang in ("en", "ja"):
        mod = literal_tables((GLOBAL_SRC / f"i18n_data_{lang}.py").read_text(encoding="utf-8"),
                             {"S", "T", "DISPLAY", "DESC"})
        disp = {k: (v, "DISPLAY") for k, v in (mod.get("DISPLAY") or {}).items()}
        disp.update({k: (v, "DESC") for k, v in (mod.get("DESC") or {}).items()})   # _foreign_tables order
        per_lang[lang] = (mod, disp)
    for lang, (mod, disp) in per_lang.items():
        for zh, tr in (mod.get("S") or {}).items():
            col.add_text(lang, zh, tr, "global-S", "S")
        for zh, tr in (mod.get("T") or {}).items():
            try:
                zt, tt = numbered(format_tokens(zh)), numbered(format_tokens(tr))
            except ValueError:
                col.stats[f"global-T:{lang}:unparsable"] += 1
                continue
            col.add_template(lang, zt, tt, "global-T", "T", zh)
        for zh, (tr, table) in disp.items():
            col.add_text(lang, zh, tr, "global-DISPLAY", table)
            if "{" in zh and "{" in tr:       # a few DESC rows are positional templates ('{0}层')
                try:
                    zt, tt = numbered(format_tokens(zh)), numbered(format_tokens(tr))
                except ValueError:
                    continue
                if tokens_fields(zt):
                    col.add_template(lang, zt, tt, "global-DISPLAY", table, zh)


def load_ko_terms(col: Collector):
    groups = set(DISPLAY_GROUPS) | {"EXACT_TERMS"}
    tables = literal_tables(git_show(KO_REPO, KO_TAG, "src/i18n_display.py"), groups)
    tables.update(literal_tables(git_show(KO_REPO, KO_TAG, "src/i18n_desc.py"), {"DESC"}))
    for zh, (tr, table) in effective_display(tables).items():
        col.add_text("ko", zh, tr, "ko231-terms", table)


# ---------------------------------------------------------------- AST alignment (ko231-literal)
MIN_BLOCK = 6       # diff-aligned files: only string sites inside long exact token blocks are paired
_SALIENT = {
    ast.Name: "id", ast.Attribute: "attr", ast.FunctionDef: "name", ast.AsyncFunctionDef: "name",
    ast.ClassDef: "name", ast.arg: "arg", ast.keyword: "arg", ast.alias: "name",
}


def linearize(tree):
    """DFS pre-order signature tokens and the string sites (Constant str / JoinedStr) in order.
    A non-ASCII string site is the token ('STR',) so translated contents never break the alignment;
    ASCII-only strings are never translated by the KO patch and serve as exact anchors instead."""
    sig, sites = [], []
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", None)
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                docstrings.add(id(body[0].value))

    def visit(node):
        if isinstance(node, ast.JoinedStr):
            literal = "".join(v.value for v in node.values if isinstance(v, ast.Constant) and isinstance(v.value, str))
            if literal.isascii():
                sig.append(("FSTRA", ast.unparse(node)))
            else:
                sig.append(("STR",))
                sites.append(node)
            return
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str):
                if id(node) in docstrings:
                    sig.append(("DOC",))
                elif node.value.isascii():
                    sig.append(("STRA", node.value))
                else:
                    sig.append(("STR",))
                    sites.append(node)
            else:
                sig.append(("C", repr(node.value)))
            return
        attr = _SALIENT.get(type(node))
        sig.append((type(node).__name__, getattr(node, attr, None) if attr else None))
        for child in ast.iter_child_nodes(node):
            visit(child)

    visit(tree)
    return sig, sites


def site_pairs(a_src: str, b_src: str):
    try:
        a_tree, b_tree = ast.parse(a_src), ast.parse(b_src)
    except SyntaxError:
        return None, "syntax"
    a_sig, a_sites = linearize(a_tree)
    b_sig, b_sites = linearize(b_tree)
    a_idx = [i for i, t in enumerate(a_sig) if t == ("STR",)]
    b_idx = [i for i, t in enumerate(b_sig) if t == ("STR",)]
    if a_sig == b_sig:
        return list(zip(a_sites, b_sites)), "identical-structure"
    a_pos = {p: n for n, p in enumerate(a_idx)}
    b_pos = {p: n for n, p in enumerate(b_idx)}
    a_run, b_run = str_runs(a_sig), str_runs(b_sig)
    matcher = difflib.SequenceMatcher(None, a_sig, b_sig, autojunk=False)
    pairs = []
    for block in matcher.get_matching_blocks():
        if block.size < MIN_BLOCK:
            continue
        for k in range(block.size):
            i, j = block.a + k, block.b + k
            if i in a_pos and j in b_pos:
                # a run of adjacent string sites (dict/tuple literals) must have the same length and
                # offset on both sides, otherwise inserted/removed strings make the pairing ambiguous
                if a_run[i] != b_run[j]:
                    continue
                pairs.append((a_sites[a_pos[i]], b_sites[b_pos[j]]))
    return pairs, "diff-aligned"


def str_runs(sig):
    """For every ('STR',) token: (offset in its run of consecutive STR tokens, run length)."""
    out = {}
    i, n = 0, len(sig)
    while i < n:
        if sig[i] == ("STR",):
            j = i
            while j < n and sig[j] == ("STR",):
                j += 1
            for k in range(i, j):
                out[k] = (k - i, j - i)
            i = j
        else:
            i += 1
    return out


def load_ko_literals(col: Collector):
    up = git_tree(UPSTREAM, UPSTREAM_231, "src")
    ko = git_tree(KO_REPO, KO_TAG, "src")
    up_blobs, ko_blobs = GitBlobs(UPSTREAM), GitBlobs(KO_REPO)
    try:
        for path in sorted(set(up) & set(ko)):
            if not path.endswith(".py"):
                continue
            if up[path] == ko[path]:
                col.stats["ko231-literal:files_identical"] += 1
                continue
            a_src = up_blobs.get(up[path]).decode("utf-8")
            b_src = ko_blobs.get(ko[path]).decode("utf-8")
            pairs, how = site_pairs(a_src, b_src)
            col.stats[f"ko231-literal:files_{how}"] += 1
            if not pairs:
                continue
            for a, b in pairs:
                via = path.removeprefix("src/")
                if isinstance(a, ast.Constant) and isinstance(b, ast.Constant):
                    if b.value != a.value and CJK.search(b.value) and not HANGUL.search(b.value):
                        # a different Chinese string at the paired site: misalignment or a
                        # punctuation-only edit, never a translation
                        col.stats["ko231-literal:chinese_to_chinese"] += 1
                        continue
                    col.add_text("ko", a.value, b.value, "ko231-literal", via)
                elif isinstance(a, ast.JoinedStr) and isinstance(b, ast.JoinedStr):
                    zt, kt = joined_tokens(a), joined_tokens(b)
                    if zt is None or kt is None:
                        col.stats["ko231-literal:fstring_unreadable"] += 1
                        continue
                    if set(tokens_fields(kt)) - set(tokens_fields(zt)):
                        col.stats["ko231-literal:fstring_expr_changed"] += 1
                        continue
                    k_lit = "".join(v for k, v in kt if k == "lit")
                    if zt != kt and CJK.search(k_lit) and not HANGUL.search(k_lit):
                        col.stats["ko231-literal:chinese_to_chinese"] += 1
                        continue
                    col.add_template("ko", zt, kt, "ko231-literal", via, ast.unparse(a))
                else:
                    col.stats["ko231-literal:kind_changed"] += 1
    finally:
        up_blobs.close()
        ko_blobs.close()


# ---------------------------------------------------------------- catalog alignment
def catalog_index(messages: dict[str, str]):
    plain = collections.defaultdict(list)      # runtime text -> keys
    templates = collections.defaultdict(list)  # segments -> [(key, text, params_in_order)]
    for key, text in messages.items():
        names = parameter_names(text)
        if not names:
            plain[render_plain(text)].append(key)
            continue
        segments, fields = format_parts(text)
        templates[segments].append((key, text, [f[0] for f in fields]))
    return plain, templates


def align_templates(col: Collector, templates):
    """Positional/f-string pairs -> catalog named templates with identical fixed text."""
    aligned = collections.defaultdict(lambda: collections.defaultdict(
        lambda: {"src": set(), "n": 0, "via": set(), "from": set()}))
    unaligned = collections.defaultdict(lambda: collections.defaultdict(
        lambda: {"src": set(), "n": 0, "via": set()}))
    for lang, zt, tt, tag, via, zh_form in col.templates:
        segments = tokens_segments(zt)
        src_fields = tokens_fields(zt)
        hits = templates.get(segments, [])
        done = False
        for key, text, params in hits:
            if len(params) != len(src_fields):
                continue
            mapping, ok = {}, True
            for src_name, cat_name in zip(src_fields, params):
                if mapping.setdefault(src_name, cat_name) != cat_name:
                    ok = False
                    break
            if not ok:
                col.stats[f"align:{tag}:{lang}:inconsistent_mapping"] += 1
                continue
            if any(val not in mapping for kind, val in tt if kind == "field"):
                col.stats[f"align:{tag}:{lang}:unknown_field_in_translation"] += 1
                continue
            rendered = render_named(tt, mapping)
            try:
                if parameter_names(rendered) != frozenset(params):
                    col.stats[f"align:{tag}:{lang}:parameter_set_differs"] += 1
                    continue
            except ContractError:
                col.stats[f"align:{tag}:{lang}:invalid_placeholder"] += 1
                continue
            slot = aligned[(lang, text)][rendered]
            slot["src"].add(tag)
            slot["n"] += 1
            slot["via"].add(via)
            slot["from"].add(zh_form)
            done = True
        if done:
            col.stats[f"align:{tag}:{lang}:aligned"] += 1
        else:
            col.stats[f"align:{tag}:{lang}:unaligned"] += 1
            tr_form = "".join(v if k == "lit" else "{" + v + "}" for k, v in tt)
            slot = unaligned[(lang, zh_form)][tr_form]
            slot["src"].add(tag)
            slot["n"] += 1
            slot["via"].add(via)
    return aligned, unaligned


def candidate_rows(slots: dict, with_from: bool = False):
    rows = []
    for text, slot in slots.items():
        row = {"text": text, "src": sorted(slot["src"], key=SOURCE_ORDER.index), "n": slot["n"]}
        via = sorted(slot["via"])
        if via:
            row["via"] = via[:6] + ([f"+{len(via) - 6}"] if len(via) > 6 else [])
        if with_from and slot.get("from"):
            row["from"] = sorted(slot["from"])[:4]
        if CJK.search(text):
            row["has_cjk"] = True
        rows.append(row)
    rows.sort(key=lambda r: (min(SOURCE_ORDER.index(s) for s in r["src"]), -r["n"], r["text"]))
    return rows


# ---------------------------------------------------------------- personal data
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}")       # = MAIL of overlay-240 tests/test_personal_data.py
EMAIL_PLACEHOLDER = "<e-mail>"


def _scrubbed(value):
    if isinstance(value, str):
        return EMAIL.sub(EMAIL_PLACEHOLDER, value)
    if isinstance(value, list):
        return [_scrubbed(item) for item in value]
    if isinstance(value, dict):
        return {key: _scrubbed(item) for key, item in value.items()}
    return value


def scrub_personal_data(entries: dict[str, dict]) -> tuple[dict[str, dict], int]:
    """(entries with every e-mail address of a Chinese key or field replaced by EMAIL_PLACEHOLDER, number of entries
    changed), in the given order.  Every translation unit stays: SystemExit when a scrubbed key would merge two
    entries or two candidates of one language would read the same, and when the entry belongs to a catalog message
    (build_packs.py matches catalog texts exactly, so such a key must not change: decide by hand)."""
    out: dict[str, dict] = {}
    changed = 0
    for zh, row in entries.items():
        new_zh, new_row = _scrubbed(zh), _scrubbed(row)
        if new_zh != zh or new_row != row:
            changed += 1
            if row.get("catalog_keys"):
                raise SystemExit("an e-mail address in the TM entry of the catalog message(s) "
                                 f"{', '.join(row['catalog_keys'][:3])}: not scrubbed, decide by hand")
            for lang in LANGS:
                texts = [cand["text"] for cand in new_row.get(lang) or []]
                if len(set(texts)) != len(texts):
                    raise SystemExit(f"scrubbing an e-mail address would merge two {lang} candidates of one TM entry")
        if new_zh in out:
            raise SystemExit("scrubbing an e-mail address would merge two TM entries")
        out[new_zh] = new_row
    return out, changed


def personal_data_note(entries: dict[str, dict]) -> str:
    holding = sum(1 for zh, row in entries.items() if EMAIL_PLACEHOLDER in json.dumps([zh, row], ensure_ascii=False))
    return (f"every e-mail address of an entry's Chinese key or fields reads {EMAIL_PLACEHOLDER} (scrub_personal_data; "
            "the e-mail check of overlay-240 tests/test_personal_data.py); entries holding the placeholder: "
            f"{holding}; every translation unit kept")


def scrub_file(path: Path, check: bool = False) -> int:
    """--scrub-only: scrub_personal_data() on an existing TM file, entries re-sorted and meta.personal_data set as
    main() does, written with the same serializer (write_json, indent 1); check: write nothing, 1 = would change."""
    try:
        shown = path.resolve().relative_to(L10N).as_posix()
    except ValueError:
        shown = path.name
    old = path.read_bytes()
    payload = json.loads(old.decode("utf-8"))
    entries, changed = scrub_personal_data(payload["entries"])
    payload["entries"] = dict(sorted(entries.items(), key=lambda kv: kv[0]))
    payload["meta"]["personal_data"] = personal_data_note(payload["entries"])
    same = (json.dumps(payload, ensure_ascii=False, indent=1) + "\n").encode("utf-8") == old
    addresses = len(EMAIL.findall(old.decode("utf-8")))
    if check:
        state = "scrubbed" if same else f"the scrub would change it ({addresses} addresses in {changed} entries)"
        print(f"{shown}: {state}, {len(payload['entries'])} entries")
        return 0 if same else 1
    if same:
        print(f"{shown}: already scrubbed, not rewritten ({len(payload['entries'])} entries)")
        return 0
    write_json(path, payload, indent=1)
    print(f"{shown}: {addresses} addresses in {changed} entries scrubbed, all {len(payload['entries'])} entries kept")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kit", type=Path,
                        help=f"KO kit folder translation_kit_231 (default: the {KIT_ENV} environment variable)")
    parser.add_argument("--out", type=Path, default=DATA / "tm.json")
    parser.add_argument("--scrub-only", action="store_true",
                        help="only apply the personal-data scrub to the existing --out file (no source, no kit)")
    parser.add_argument("--check", action="store_true",
                        help="with --scrub-only: write nothing, exit 1 when the scrub would change the file")
    args = parser.parse_args(argv)
    if args.check and not args.scrub_only:
        parser.error("--check needs --scrub-only")
    sys.stdout.reconfigure(encoding="utf-8")
    if args.scrub_only:
        return scrub_file(args.out, check=args.check)
    kit = kit_dir(args.kit)
    started = time.time()
    catalog = load_catalog()
    messages = catalog["messages"]
    plain, templates = catalog_index(messages)

    col = Collector()
    load_global(col)
    print("global loaded", round(time.time() - started, 1))
    load_ko_terms(col)
    load_kit(col, kit)
    print("kit loaded", round(time.time() - started, 1))
    load_ko_literals(col)
    print("ko literals aligned", round(time.time() - started, 1))
    aligned, unaligned = align_templates(col, templates)

    entries: dict[str, dict] = {}

    def entry(zh: str, kind: str) -> dict:
        row = entries.get(zh)
        if row is None:
            row = entries[zh] = {"kind": kind}
        elif row["kind"] != kind:
            kinds = set(row["kind"].split("+")) | {kind}
            row["kind"] = "+".join(sorted(kinds))
        return row

    for (lang, zh), slots in col.text.items():
        row = entry(zh, "text")
        row[lang] = candidate_rows(slots)
    for (lang, zh), slots in aligned.items():
        row = entry(zh, "template")
        row.setdefault(lang, [])
        existing = {c["text"]: c for c in row[lang]}
        for cand in candidate_rows(slots, with_from=True):
            if cand["text"] in existing:      # same text already present as a plain S key
                merged = existing[cand["text"]]
                merged["src"] = sorted(set(merged["src"]) | set(cand["src"]), key=SOURCE_ORDER.index)
                merged["n"] += cand["n"]
            else:
                row[lang].append(cand)
    for (lang, zh), slots in unaligned.items():
        if zh in entries and lang in entries[zh]:
            continue
        row = entry(zh, "source-template")
        row[lang] = candidate_rows(slots)

    # catalog cross-reference
    for runtime, keys in plain.items():
        if runtime in entries:
            entries[runtime]["catalog_keys"] = sorted(keys)
    for segments, rows in templates.items():
        for key, text, params in rows:
            if text in entries:
                e = entries[text]
                e.setdefault("catalog_keys", [])
                if key not in e["catalog_keys"]:
                    e["catalog_keys"].append(key)
                e["params"] = sorted(set(params))

    # conflicts: the same zh with several distinct ko texts (resolved later by build_packs.py)
    conflicts = 0
    for zh, row in entries.items():
        ko = row.get("ko") or []
        if len({c["text"] for c in ko}) > 1:
            row["ko_conflict"] = True
            conflicts += 1

    entries, _scrubbed_entries = scrub_personal_data(entries)
    ordered = dict(sorted(entries.items(), key=lambda kv: kv[0]))
    stats = dict(sorted(col.stats.items()))
    summary = collections.Counter()
    for zh, row in ordered.items():
        summary[f"entries:{row['kind']}"] += 1
        for lang in LANGS:
            if row.get(lang):
                summary[f"entries_with_{lang}"] += 1
        if row.get("catalog_keys"):
            summary["entries_in_catalog"] += 1
    payload = {
        "meta": {
            "format": "nte-l10n-tm/1",
            "generated_by": "tools/build_tm.py",
            "catalog": {"path": "assets/locales/zh-CN.json (upstream tag 2.4.0 = 5a9e554, identical to the shipped copy)",
                        "sha256": CATALOG_SHA256, "messages": len(messages)},
            "sources": {
                "kit": "KO patch kit translation_kit_231 (maintainer's private backup): mapping_231.json, "
                       "new_translations.json, glossary_231.json, delta/native_terms_ko_final.json, "
                       "delta/db_text_ko.json - translation pairs only",
                "ko231-literal": f"NTE-Drive-Calc-KO {KO_TAG} src vs upstream {UPSTREAM_231} src (AST string-site alignment)",
                "ko231-terms": f"NTE-Drive-Calc-KO {KO_TAG} src/i18n_display.py tables + src/i18n_desc.py DESC",
                "global-S": "NTE-Drive-Calc-Global v2.3.7 src/i18n_data_{ko,en,ja}.py S",
                "global-T": "NTE-Drive-Calc-Global v2.3.7 src/i18n_data_{ko,en,ja}.py T (positional templates)",
                "global-DISPLAY": "NTE-Drive-Calc-Global v2.3.7 src/i18n_display.py + src/i18n_desc.py (ko); "
                                  "DISPLAY + DESC of src/i18n_data_{en,ja}.py",
            },
            "source_priority": list(SOURCE_ORDER),
            "kinds": {
                "text": "runtime Chinese string (braces literal)",
                "template": "2.4.0 catalog template ({name} params, literal braces doubled); aligned by identical fixed text",
                "source-template": "positional/f-string source template without a catalog counterpart (hint only)",
            },
            "candidate_fields": {"text": "translation", "src": "source tags", "n": "supporting occurrences",
                                 "via": "file/table detail", "from": "aligned source template(s)",
                                 "has_cjk": "translation still contains Han characters"},
            "summary": dict(sorted(summary.items())),
            "ko_conflicts": conflicts,
            "stats": stats,
            "personal_data": personal_data_note(ordered),
        },
        "entries": ordered,
    }
    write_json(args.out, payload, indent=1)
    print(json.dumps(payload["meta"]["summary"], ensure_ascii=False, indent=1))
    print("ko_conflicts", conflicts)
    for k, v in stats.items():
        print(f"  {k}: {v}")
    print("done", round(time.time() - started, 1), "s ->", args.out, args.out.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
