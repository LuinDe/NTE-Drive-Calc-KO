# -*- coding: utf-8 -*-
"""Every upstream file:line the tools cite still contains the cited code (2.4.0 tag blobs), the cited
files equal the verified exe tree, and the mirrored constants equal upstream's."""
from __future__ import annotations

import ast
import re
import unittest
from pathlib import Path

import _support as S

R = S.R
CAT, LF, JS, DP, GN = R.CAT, R.LF, R.JS, R.DP, R.GN
CTL, PT, EKC = R.CTL, R.PT, R.EKC
TC = "src/ui/common/text_catalog.py"
APP = "src/ui/app.py"
SYNC = "tools/i18n/sync_analysis_core_texts.py"
VERIFY_TREE = S.WORK_ROOT / "official240" / "verify" / "tree_5a9e554"

# ref -> substrings that must all occur inside the cited line range
ANCHORS = {
    f"{CAT}:12": ['BASE_LOCALE = "zh-CN"'],
    f"{CAT}:13": ['CATALOG_ID = "nte-ui"'],
    f"{CAT}:14": ["FORMAT_VERSION = 1"],
    f"{CAT}:16": ["MAX_CATALOG_MESSAGES = 16384"],
    f"{CAT}:17": ["_LOCALE = re.compile("],
    f"{CAT}:18": ["_KEY = re.compile("],
    f"{CAT}:19": ["_NAME = re.compile("],
    f"{CAT}:30-46": ["def valid_locale", "len(value) > 40", 'return value == "-".join(canonical)'],
    f"{CAT}:49-63": ["def parameter_names", "Formatter().parse(text)", 'raise CatalogError("invalid_placeholder")'],
    f"{CAT}:56": ["if not _NAME.fullmatch(field) or spec or conversion:"],
    f"{CAT}:106-108": ['fields = {"format_version", "catalog_id", "locale", "display_name", "messages"}',
                       "invalid_schema"],
    f"{CAT}:109-110": ['type(payload["format_version"]) is not int', "unsupported_format"],
    f"{CAT}:111-112": ["CATALOG_ID", "incompatible_catalog"],
    f"{CAT}:113-116": ['locale = payload["locale"]', "valid_locale(locale)", "invalid_locale"],
    f"{CAT}:114-116": ['name = payload["display_name"]', "not name.strip()", "len(name) > 80", "invalid_locale"],
    f"{CAT}:117-119": ["len(source) > MAX_CATALOG_MESSAGES", "invalid_messages"],
    f"{CAT}:122-124": ["_KEY.fullmatch(key)", "len(text) > 4096", "invalid_message"],
    f"{CAT}:125": ["names = parameter_names(text)"],
    f"{CAT}:126-128": ["key not in base.messages", "unknown_key"],
    f"{CAT}:129-130": ["names != base.parameters[key]", "parameter_mismatch"],
    f"{CAT}:132-133": ["invalid_base"],
    f"{CAT}:134-135": ["locale == BASE_LOCALE", "reserved_locale"],
    f"{LF}:13": ["MAX_CATALOG_BYTES = 4 * 1024 * 1024"],
    f"{LF}:14": ["MAX_LOCAL_CATALOGS = 64"],
    f"{LF}:29-34": ["sorted(", 'row[0].startswith("common.")', "keys.setdefault(base.render(key), key)"],
    f"{LF}:33": ["if text.strip() and not base.parameters[key]:"],
    f"{LF}:58-62": ["catalog_unavailable"],
    f"{LF}:60": ["stream.read(MAX_CATALOG_BYTES + 1)"],
    f"{LF}:63-64": ["len(data) > MAX_CATALOG_BYTES", "too_large"],
    f"{LF}:65-68": ["decode_json(data)", "CatalogError(exc.code)"],
    f"{LF}:79-82": ["def base(self)", 'make_catalog(read_catalog_file(self.bundled_dir / f"{BASE_LOCALE}.json"))'],
    f"{LF}:84-86": ['PureWindowsPath(f"{locale}.json").is_reserved()', "locale == BASE_LOCALE", "invalid_locale"],
    f"{LF}:87-92": ["invalid_path"],
    f"{LF}:94-97": ["def load(self, locale: str)", "base=self.base"],
    f"{LF}:95-96": ["if locale == BASE_LOCALE:", "return self.base"],
    f"{LF}:98-99": ["catalog.locale != locale", "locale_mismatch"],
    f"{LF}:106-107": ["invalid_path"],
    f"{LF}:108": ['self.patch_dir.glob("*.json")'],
    f"{LF}:109-110": ["MAX_LOCAL_CATALOGS", "too_many_catalogs"],
    f"{LF}:111-116": ["catalogs.append(self.load(path.stem))", "except CatalogError"],
    f"{LF}:113": ["self.load(path.stem)"],
    f"{LF}:121-122": ['source.suffix.casefold() != ".json"', "invalid_file_type"],
    f"{LF}:125": ["target = self._target(catalog.locale)"],
    f"{LF}:126-127": ["MAX_LOCAL_CATALOGS", "too_many_catalogs"],
    f"{LF}:129": ["json.dumps(payload, ensure_ascii=False, indent=2)", '.encode("utf-8")'],
    f"{LF}:129-131": ["json.dumps(payload, ensure_ascii=False, indent=2)", "len(data) > MAX_CATALOG_BYTES",
                      "too_large"],
    f"{JS}:19-25": ["def unique_object(pairs):", "duplicate_key"],
    f"{JS}:29-30": ["def _reject_constant", "invalid_json"],
    f"{JS}:36": ['json.loads(data.decode("utf-8"), object_pairs_hook=unique_object,'],
    f"{JS}:37": ["parse_constant=_reject_constant"],
    f"{JS}:40-41": ["except (UnicodeError, ValueError, RecursionError) as exc:", "invalid_json"],
    f"{DP}:33": ["_CJK = re.compile("],
    f"{DP}:34": ["_MIN_TEMPLATE_CJK = 2"],
    f"{DP}:37-61": ["def _compile_templates"],
    f"{DP}:42": ["if not base.parameters[key]", "or text in excluded:"],
    f"{DP}:48-50": ["literal = ", "_MIN_TEMPLATE_CJK"],
    f"{DP}:53": ["pattern += re.escape(literal_part)"],
    f"{DP}:59": ["compiled.append((key, re.compile(pattern + r"],
    f"{DP}:60": ["compiled.sort(key=lambda row: -row[3])"],
    f"{DP}:71-73": ["if catalog is None or catalog.locale == BASE_LOCALE:"],
    f"{DP}:74": ["_keys = {text: key for text, key in literal_keys().items() if text.strip() not in excluded}"],
    f"{DP}:80-84": ["def project(value):"],
    f"{DP}:87-102": ["def _match_template", "_active.render(key, **values)"],
    f"{DP}:88": ["not _CJK.search(value)"],
    f"{DP}:90-101": ["for key, regex, chunk, _length in _templates:", "match = regex.match(value)"],
    f"{DP}:105-120": ["def _project_cached"],
    f"{DP}:107-109": ["_keys.get(value)"],
    f"{DP}:110-113": ["lines = value.split("],
    f"{DP}:114-116": ["stripped = value.strip()", "stripped in _keys"],
    f"{DP}:114-119": ["stripped = value.strip()", "_match_template(stripped)"],
    f"{DP}:117-119": ["_match_template(stripped)"],
    f"{GN}:7": ['_NAME_SUFFIXES = ("name", "name_zh", "name_cn", "title", "title_zh")'],
    f"{GN}:10-33": ["def official_game_names", 'mode=ro', "value.strip()"],
    f"{CTL}:22-30": ["def _run_action", "except CatalogError", "except PreferencesError", "except OSError"],
    f"{CTL}:65-67": ["self._lane.submit(partial(_run_action, action)"],
    f"{CTL}:73-74": ["def _unexpected_failure", "operation_failed"],
    f"{PT}:139": ["worker.failed.connect(self._store_error)"],
    f"{PT}:150-151": ["def _store_error"],
    f"{PT}:169": ["failed(error)"],
    f"{APP}:102-106": ["set_display_catalog(self.text_catalog, excluded=(",
                       "official_game_names(self.app_context.paths.static_database_path)"],
    f"{TC}:17-24": ["def plain_label", "Qt.PlainText"],
    f"{TC}:120-194": ["class _ButtonTextFilter", "class TextActionButton", "elidedText"],
    f"{EKC}:33-45": ["def _index_sources", "node.value.strip()"],
    f"{EKC}:56-65": ['usage, files = "key", literals[key]', '"whole_text_projection"', '"analysis_core_output"',
                     '"unlocated"'],
    f"{SYNC}:110-112": ['hashlib.sha1(template.encode("utf-8")).hexdigest()[:10]', "analysis_core.{kind}.t{digest}"],
    "I18N.md:57": ["补丁内容按纯文本显示"],
    "I18N.md:78": ["同一句中文只对应一个 key"],
    "I18N.md:86-89": ["auto.<模块>.<函数>.t<摘要>", "analysis_core.text.*"],
    "I18N.md:89": ["analysis_core.text.*"],
}

# line numbers quoted in lint_pack.py's docstring (display_projection.py unless noted)
DOC_RANGES = {"105-120": "def _project_cached", "107-109": "_keys.get(value)", "110-113": "lines = value.split(",
              "114-116": "stripped = value.strip()", "117-119": "_match_template(stripped)",
              "87-102": "def _match_template", "60": "compiled.sort(", "37-61": "def _compile_templates",
              "42": "or text in excluded:", "48-50": "_MIN_TEMPLATE_CJK", "59": "compiled.append((key, re.compile(",
              "53": "pattern += re.escape(literal_part)", "74": "_keys = {text: key for text, key in literal_keys()"}

CPYTHON_ANCHORS = {"json/__init__.py:333-336": ["Unexpected UTF-8 BOM", "startswith("],
                   "pathlib.py:126-130": ["reserved_names = (", "'CON', 'PRN', 'AUX', 'NUL'"],
                   "pathlib.py:205-216": ["def is_reserved(self, parts):", "name.upper() in self.reserved_names"]}

REF_RE = re.compile(r"((?:src|tools)/[\w/.]+\.py|I18N\.md):(\d+)(?:-(\d+))?")


def blob_lines(path: str) -> list[str]:
    return S.history_file(S.UPSTREAM_COMMIT, path).read_text(encoding="utf-8").splitlines()


def cited_refs() -> set[str]:
    refs: set[str] = set()
    for rule in R.RULES.values():
        refs.update(r for r in rule["refs"] if REF_RE.fullmatch(r))
    for text in R.ENVIRONMENT_RULES.values():
        refs.update(m.group(0) for m in REF_RE.finditer(text))
    for _text, rr in R.PROJECTION_EXPLANATIONS.values():
        refs.update(rr)
    names = {"CAT": CAT, "LF": LF, "JS": JS, "DP": DP, "GN": GN, "CTL": CTL, "PT": PT, "EKC": EKC}
    for tool in ("nte_l10n_rules.py", "validate_pack.py", "lint_pack.py", "keymigrate.py"):
        source = (S.TOOLS_DIR / tool).read_text(encoding="utf-8")
        for short, full in names.items():
            source = source.replace("{R." + short + "}", full).replace("{" + short + "}", full)
        refs.update(m.group(0) for m in REF_RE.finditer(source))
    return refs


class UpstreamDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if S.upstream_head() is None:
            raise unittest.SkipTest("upstream checkout not available")

    def test_upstream_checkout_is_the_2_4_0_tag(self):
        self.assertEqual(S.upstream_head(), S.UPSTREAM_COMMIT)
        self.assertEqual(S.git("rev-parse", "2.4.0^{commit}").decode().strip(), S.UPSTREAM_COMMIT)
        self.assertEqual(S.sha256(S.history_file(S.UPSTREAM_COMMIT, "assets/locales/zh-CN.json")), S.BASE_SHA256)
        self.assertEqual(S.sha256(S.OFFICIAL_BASE), S.BASE_SHA256)

    def test_every_cited_line_contains_the_cited_code(self):
        refs = cited_refs()
        self.assertGreater(len(refs), 60)
        missing = sorted(refs - set(ANCHORS))
        self.assertEqual(missing, [], "add an anchor for every cited upstream line")
        for ref in sorted(refs):
            with self.subTest(ref=ref):
                match = REF_RE.fullmatch(ref)
                path, start, end = match.group(1), int(match.group(2)), int(match.group(3) or match.group(2))
                lines = blob_lines(path)
                self.assertLessEqual(end, len(lines), ref)
                chunk = "\n".join(lines[start - 1:end])
                for anchor in ANCHORS[ref]:
                    self.assertIn(anchor, chunk, f"{ref} does not contain {anchor!r}:\n{chunk}")

    def test_lint_docstring_line_numbers(self):
        lines = blob_lines(DP)
        for rng, anchor in DOC_RANGES.items():
            start, _, end = rng.partition("-")
            chunk = "\n".join(lines[int(start) - 1:int(end or start)])
            self.assertIn(anchor, chunk, rng)
            self.assertIn(f"({rng})", (S.TOOLS_DIR / "lint_pack.py").read_text(encoding="utf-8"))

    def test_cpython_references(self):
        for ref, anchors in CPYTHON_ANCHORS.items():
            path, _, rng = ref.partition(":")
            start, _, end = rng.partition("-")
            lines = (S.CPYTHON_LIB / path).read_text(encoding="utf-8").splitlines()
            chunk = "\n".join(lines[int(start) - 1:int(end or start)])
            for anchor in anchors:
                self.assertIn(anchor, chunk, ref)

    def test_cited_files_equal_the_verified_exe_tree(self):
        if not VERIFY_TREE.is_dir():
            self.skipTest("verified exe tree not available")
        for path in sorted({REF_RE.fullmatch(r).group(1) for r in cited_refs()}):
            if not path.startswith("src/"):
                continue
            with self.subTest(path=path):
                self.assertEqual(S.sha256(VERIFY_TREE / path), S.sha256(S.history_file(S.UPSTREAM_COMMIT, path)))

    def test_mirrored_constants(self):
        def assigned(path):
            values = {}
            for node in ast.parse("\n".join(blob_lines(path))).body:
                if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                    values[node.targets[0].id] = node.value
            return values

        cat = assigned(CAT)
        self.assertEqual(ast.literal_eval(cat["BASE_LOCALE"]), R.BASE_LOCALE)
        self.assertEqual(ast.literal_eval(cat["CATALOG_ID"]), R.CATALOG_ID)
        self.assertEqual(ast.literal_eval(cat["FORMAT_VERSION"]), R.FORMAT_VERSION)
        self.assertEqual(ast.literal_eval(cat["MAX_CATALOG_MESSAGES"]), R.MAX_CATALOG_MESSAGES)
        for name, mine in (("_LOCALE", R.LOCALE_RE), ("_KEY", R.KEY_RE), ("_NAME", R.NAME_RE)):
            self.assertEqual(ast.literal_eval(cat[name].args[0]), mine.pattern, name)
        lf = assigned(LF)
        expr = lf["MAX_CATALOG_BYTES"]
        self.assertEqual(eval(compile(ast.Expression(expr), LF, "eval"), {"__builtins__": {}}), R.MAX_CATALOG_BYTES)
        self.assertEqual(ast.literal_eval(lf["MAX_LOCAL_CATALOGS"]), R.MAX_LOCAL_CATALOGS)
        dp = assigned(DP)
        self.assertEqual(ast.literal_eval(dp["_MIN_TEMPLATE_CJK"]), R.MIN_TEMPLATE_CJK)
        upstream_cjk = re.compile(ast.literal_eval(dp["_CJK"].args[0]))
        for cp in (0x4DFF, 0x4E00, 0x6C49, 0x9FFF, 0xA000, 0x3400, 0xF900, 0xAC00):
            self.assertEqual(bool(upstream_cjk.match(chr(cp))), bool(R.PROJECTION_CJK_RE.match(chr(cp))), hex(cp))
        gn = assigned(GN)
        self.assertEqual(ast.literal_eval(gn["_NAME_SUFFIXES"]), R.GAME_NAME_SUFFIXES)
        self.assertEqual(R.REQUIRED_FIELDS, {"format_version", "catalog_id", "locale", "display_name", "messages"})


if __name__ == "__main__":
    unittest.main()
