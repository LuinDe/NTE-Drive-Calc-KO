# -*- coding: utf-8 -*-
"""validate_pack: upstream example pack, one synthetic bad pack per rule, boundaries, CLI, upstream oracle diff."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import _support as S

R = S.R
MAX = R.MAX_CATALOG_BYTES


def _keys():
    base = S.base()
    k0 = next(k for k in sorted(base.messages) if k.startswith("common.") and not base.parameters[k])
    kp = "settings.language.saved"
    assert base.parameters[kp] == frozenset({"language"}), base.parameters[kp]
    kp2 = next(k for k in sorted(base.messages) if len(base.parameters[k]) >= 2)
    return k0, kp, kp2


K0, KP, KP2 = _keys()
GOOD = {K0: "취소", KP: "{language} 저장됨"}


def j(payload, **kw) -> bytes:
    return json.dumps(payload, ensure_ascii=False, indent=kw.get("indent", 2)).encode("utf-8")


def raw(text: str) -> bytes:
    return text.encode("utf-8")


def good_text() -> str:
    return json.dumps(S.pack(GOOD), ensure_ascii=False)


def big_minified_pack() -> bytes:
    """Raw size <= 4 MiB, but install's indent=2 re-serialisation is > 4 MiB (locale_files.py:129-131)."""
    base = S.base()
    filler = chr(0xAC00)
    entries = {k: "".join("{%s}" % p for p in sorted(base.parameters[k])) for k in base.messages}

    def dump(n):
        msgs = {k: v + filler * n for k, v in entries.items()}
        return json.dumps(S.pack(msgs), ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    empty = len(dump(0))
    n = (MAX - 20000 - empty) // (3 * len(entries))          # U+AC00 is 3 bytes in UTF-8
    data = dump(n)
    assert len(data) <= MAX, len(data)
    assert len(R.serialize_pack(json.loads(data))) > MAX
    return data


# (name, bytes or callable, file name, expected install code, expected load code, expected rule id)
CASES = [
    ("valid_minimal", lambda: j(S.pack(GOOD)), "ko-KR.json", None, None, None),
    ("valid_empty_messages", lambda: j(S.pack({})), "ko-KR.json", None, None, None),
    ("valid_upper_suffix", lambda: j(S.pack(GOOD)), "ko-KR.JSON", None, None, None),
    ("valid_repeated_param", lambda: j(S.pack({KP: "{language} / {language}"})), "ko-KR.json", None, None, None),
    ("valid_empty_format_spec", lambda: j(S.pack({KP: "{language:} 저장됨"})), "ko-KR.json", None, None, None),
    ("valid_display_name_80", lambda: j(S.pack(GOOD, display_name="가" * 80)), "ko-KR.json", None, None, None),
    ("valid_message_4096", lambda: j(S.pack({K0: "가" * 4096})), "ko-KR.json", None, None, None),
    ("valid_locale_40", lambda: j(S.pack(GOOD, locale="kor-abcdefg-abcdefg-abcdefg-abcdefg-abc1")),
     "kor-abcdefg-abcdefg-abcdefg-abcdefg-abc1.json", None, None, None),
    ("valid_qps_lowercase", lambda: j(S.pack(GOOD, locale="qps-ploc")), "qps-ploc.json", None, None, None),
    ("valid_script_subtag", lambda: j(S.pack(GOOD, locale="zh-Hant")), "zh-Hant.json", None, None, None),
    ("valid_raw_size_exactly_4MiB", lambda: (lambda b: b + b" " * (MAX - len(b)))(j(S.pack(GOOD))),
     "ko-KR.json", None, None, None),
    ("file_suffix", lambda: j(S.pack(GOOD)), "ko-KR.txt", "invalid_file_type", "(not listed)", "file.suffix"),
    ("load_stem_invalid", lambda: j(S.pack(GOOD)), "candidate.json", None, "invalid_locale", "load.stem"),
    ("load_stem_base", lambda: j(S.pack(GOOD)), "zh-CN.json", None, "(base returned)", "load.base_stem"),
    ("load_locale_mismatch", lambda: j(S.pack(GOOD)), "en-US.json", None, "locale_mismatch", "load.locale_mismatch"),
    ("file_too_large", lambda: (lambda b: b + b" " * (MAX + 1 - len(b)))(j(S.pack(GOOD))),
     "ko-KR.json", "too_large", "too_large", "file.size"),
    ("json_not_utf8", lambda: raw(good_text()).replace("취소".encode(), b"\xc3\x28"), "ko-KR.json",
     "invalid_json", "invalid_json", "json.utf8"),
    ("json_utf16", lambda: good_text().encode("utf-16"), "ko-KR.json", "invalid_json", "invalid_json", "json.utf8"),
    ("json_bom", lambda: good_text().encode("utf-8-sig"), "ko-KR.json", "invalid_json", "invalid_json", "json.bom"),
    ("json_trailing_comma", lambda: raw(good_text()[:-1] + ",}"), "ko-KR.json", "invalid_json", "invalid_json",
     "json.syntax"),
    ("json_comment", lambda: raw("// comment\n" + good_text()), "ko-KR.json", "invalid_json", "invalid_json",
     "json.syntax"),
    ("json_raw_tab_in_string", lambda: raw(good_text().replace("취소", "취\t소")), "ko-KR.json", "invalid_json",
     "invalid_json", "json.syntax"),
    ("json_nan", lambda: raw(good_text().replace('"format_version": 1', '"format_version": NaN')), "ko-KR.json",
     "invalid_json", "invalid_json", "json.constant"),
    ("json_infinity_in_messages", lambda: raw(good_text().replace(f'"{K0}": "취소"', f'"{K0}": -Infinity')),
     "ko-KR.json", "invalid_json", "invalid_json", "json.constant"),
    ("json_duplicate_top", lambda: raw(good_text()[:-1] + ', "locale": "ko-KR"}'), "ko-KR.json",
     "duplicate_key", "duplicate_key", "json.duplicate_key"),
    ("json_duplicate_message", lambda: raw(good_text().replace(f'"{K0}": "취소"', f'"{K0}": "취소", "{K0}": "닫기"')),
     "ko-KR.json", "duplicate_key", "duplicate_key", "json.duplicate_key"),
    ("json_duplicate_before_nan", lambda: raw('{"messages": {"a.b": "x", "a.b": "y"}, "format_version": NaN}'),
     "ko-KR.json", "duplicate_key", "duplicate_key", "json.duplicate_key"),
    ("json_nan_before_duplicate", lambda: raw('{"format_version": NaN, "format_version": 1}'), "ko-KR.json",
     "invalid_json", "invalid_json", "json.constant"),
    ("json_too_deep", lambda: b'{"nested":' * 1100 + b"0" + b"}" * 1100, "ko-KR.json", "invalid_json",
     "invalid_json", "json.depth"),
    ("json_bigint", lambda: raw(good_text().replace('"format_version": 1', '"format_version": ' + "9" * 5000)),
     "ko-KR.json", "invalid_json", "invalid_json", "json.bigint"),
    ("schema_array", lambda: j([S.pack(GOOD)]), "ko-KR.json", "invalid_schema", "invalid_schema", "schema.fields"),
    ("schema_missing_field", lambda: j({k: v for k, v in S.pack(GOOD).items() if k != "display_name"}),
     "ko-KR.json", "invalid_schema", "invalid_schema", "schema.fields"),
    ("schema_extra_field", lambda: j(dict(S.pack(GOOD), **{"$schema": "x"})), "ko-KR.json", "invalid_schema",
     "invalid_schema", "schema.fields"),
    ("format_version_2", lambda: j(S.pack(GOOD, format_version=2)), "ko-KR.json", "unsupported_format",
     "unsupported_format", "schema.format_version"),
    ("format_version_string", lambda: j(S.pack(GOOD, format_version="1")), "ko-KR.json", "unsupported_format",
     "unsupported_format", "schema.format_version"),
    ("format_version_true", lambda: j(S.pack(GOOD, format_version=True)), "ko-KR.json", "unsupported_format",
     "unsupported_format", "schema.format_version"),
    ("format_version_float", lambda: j(S.pack(GOOD, format_version=1.0)), "ko-KR.json", "unsupported_format",
     "unsupported_format", "schema.format_version"),
    ("catalog_id", lambda: j(S.pack(GOOD, catalog_id="nte-ui2")), "ko-KR.json", "incompatible_catalog",
     "incompatible_catalog", "schema.catalog_id"),
    ("locale_lower_region", lambda: j(S.pack(GOOD, locale="ko-kr")), "ko-KR.json", "invalid_locale",
     "invalid_locale", "locale.syntax"),
    ("locale_underscore", lambda: j(S.pack(GOOD, locale="ko_KR")), "ko-KR.json", "invalid_locale", "invalid_locale",
     "locale.syntax"),
    ("locale_upper_language", lambda: j(S.pack(GOOD, locale="KO-KR")), "ko-KR.json", "invalid_locale",
     "invalid_locale", "locale.syntax"),
    ("locale_qps_upper", lambda: j(S.pack(GOOD, locale="qps-Ploc")), "ko-KR.json", "invalid_locale",
     "invalid_locale", "locale.syntax"),
    ("locale_script_lower", lambda: j(S.pack(GOOD, locale="zh-hant")), "ko-KR.json", "invalid_locale",
     "invalid_locale", "locale.syntax"),
    ("locale_one_letter", lambda: j(S.pack(GOOD, locale="k")), "ko-KR.json", "invalid_locale", "invalid_locale",
     "locale.syntax"),
    ("locale_41", lambda: j(S.pack(GOOD, locale="kor-abcdefg-abcdefg-abcdefg-abcdefg-abc12")), "ko-KR.json",
     "invalid_locale", "invalid_locale", "locale.syntax"),
    ("locale_number", lambda: j(S.pack(GOOD, locale=82)), "ko-KR.json", "invalid_locale", "invalid_locale",
     "locale.syntax"),
    ("display_name_empty", lambda: j(S.pack(GOOD, display_name="")), "ko-KR.json", "invalid_locale",
     "invalid_locale", "display_name"),
    ("display_name_blank", lambda: j(S.pack(GOOD, display_name=" \t ")), "ko-KR.json", "invalid_locale",
     "invalid_locale", "display_name"),
    ("display_name_81", lambda: j(S.pack(GOOD, display_name="가" * 81)), "ko-KR.json", "invalid_locale",
     "invalid_locale", "display_name"),
    ("display_name_newline", lambda: j(S.pack(GOOD, display_name="한국\n어")), "ko-KR.json", "invalid_locale",
     "invalid_locale", "display_name"),
    ("display_name_cr", lambda: j(S.pack(GOOD, display_name="한국\r어")), "ko-KR.json", "invalid_locale",
     "invalid_locale", "display_name"),
    ("display_name_number", lambda: j(S.pack(GOOD, display_name=1)), "ko-KR.json", "invalid_locale",
     "invalid_locale", "display_name"),
    ("messages_array", lambda: j(dict(S.pack(GOOD), messages=[[K0, "취소"]])), "ko-KR.json", "invalid_messages",
     "invalid_messages", "messages.container"),
    ("messages_too_many", lambda: j(S.pack({f"zz.k{i}": "x" for i in range(R.MAX_CATALOG_MESSAGES + 1)}), indent=None),
     "ko-KR.json", "invalid_messages", "invalid_messages", "messages.container"),
    ("messages_at_limit_unknown", lambda: j(S.pack({f"zz.k{i}": "x" for i in range(R.MAX_CATALOG_MESSAGES)}),
                                            indent=None),
     "ko-KR.json", "unknown_key", "unknown_key", "message.unknown_key"),
    ("key_syntax", lambda: j(S.pack({"Common.cancel": "취소"})), "ko-KR.json", "invalid_message", "invalid_message",
     "message.key_syntax"),
    ("value_number", lambda: j(S.pack({K0: 5})), "ko-KR.json", "invalid_message", "invalid_message",
     "message.value_type"),
    ("value_null", lambda: j(S.pack({K0: None})), "ko-KR.json", "invalid_message", "invalid_message",
     "message.value_type"),
    ("value_4097", lambda: j(S.pack({K0: "가" * 4097})), "ko-KR.json", "invalid_message", "invalid_message",
     "message.length"),
    ("placeholder_positional", lambda: j(S.pack({KP: "{0} 저장됨"})), "ko-KR.json", "invalid_placeholder",
     "invalid_placeholder", "message.placeholder"),
    ("placeholder_empty", lambda: j(S.pack({KP: "{} 저장됨"})), "ko-KR.json", "invalid_placeholder",
     "invalid_placeholder", "message.placeholder"),
    ("placeholder_attribute", lambda: j(S.pack({KP: "{language.name}"})), "ko-KR.json", "invalid_placeholder",
     "invalid_placeholder", "message.placeholder"),
    ("placeholder_index", lambda: j(S.pack({KP: "{language[0]}"})), "ko-KR.json", "invalid_placeholder",
     "invalid_placeholder", "message.placeholder"),
    ("placeholder_conversion", lambda: j(S.pack({KP: "{language!r}"})), "ko-KR.json", "invalid_placeholder",
     "invalid_placeholder", "message.placeholder"),
    ("placeholder_spec", lambda: j(S.pack({KP: "{language:>5}"})), "ko-KR.json", "invalid_placeholder",
     "invalid_placeholder", "message.placeholder"),
    ("placeholder_nested_spec", lambda: j(S.pack({KP: "{language:{other}}"})), "ko-KR.json", "invalid_placeholder",
     "invalid_placeholder", "message.placeholder"),
    ("placeholder_single_open", lambda: j(S.pack({KP: "{language} {"})), "ko-KR.json", "invalid_placeholder",
     "invalid_placeholder", "message.placeholder"),
    ("placeholder_single_close", lambda: j(S.pack({KP: "{language} }"})), "ko-KR.json", "invalid_placeholder",
     "invalid_placeholder", "message.placeholder"),
    ("placeholder_space", lambda: j(S.pack({KP: "{ language}"})), "ko-KR.json", "invalid_placeholder",
     "invalid_placeholder", "message.placeholder"),
    ("unknown_key", lambda: j(S.pack({"nonexistent.key": "x"})), "ko-KR.json", "unknown_key", "unknown_key",
     "message.unknown_key"),
    ("param_renamed", lambda: j(S.pack({KP: "{count} 저장됨"})), "ko-KR.json", "parameter_mismatch",
     "parameter_mismatch", "message.parameters"),
    ("param_missing", lambda: j(S.pack({KP: "저장됨"})), "ko-KR.json", "parameter_mismatch", "parameter_mismatch",
     "message.parameters"),
    ("param_extra_on_plain", lambda: j(S.pack({K0: "{x} 취소"})), "ko-KR.json", "parameter_mismatch",
     "parameter_mismatch", "message.parameters"),
    ("param_missing_one_of_two", lambda: j(S.pack({KP2: "{%s}" % sorted(S.base().parameters[KP2])[0]})),
     "ko-KR.json", "parameter_mismatch", "parameter_mismatch", "message.parameters"),
    ("reserved_base_locale", lambda: j(S.pack(GOOD, locale="zh-CN")), "ko-KR.json", "reserved_locale",
     "reserved_locale", "locale.reserved_base"),
    ("windows_reserved_locale", lambda: j(S.pack(GOOD, locale="con")), "pack.json", "invalid_locale",
     "invalid_locale", "locale.target_name"),
    ("windows_reserved_locale_nul", lambda: j(S.pack(GOOD, locale="nul")), "ko-KR.json", "invalid_locale",
     "locale_mismatch", "locale.target_name"),
    ("lone_surrogate", lambda: raw(good_text().replace("취소", "\\ud800")), "ko-KR.json", "operation_failed",
     None, "install.serialize_encoding"),
    ("serialized_too_large", big_minified_pack, "ko-KR.json", "too_large", None, "install.serialized_size"),
    ("order_catalog_id_before_locale", lambda: j(S.pack(GOOD, catalog_id="x", locale="ko-kr")), "ko-KR.json",
     "incompatible_catalog", "incompatible_catalog", "schema.catalog_id"),
    ("order_schema_first", lambda: j(dict(S.pack(GOOD, format_version=2), extra=1)), "ko-KR.json",
     "invalid_schema", "invalid_schema", "schema.fields"),
    ("order_placeholder_before_unknown", lambda: j(S.pack({"nonexistent.key": "{0}"})), "ko-KR.json",
     "invalid_placeholder", "invalid_placeholder", "message.placeholder"),
    ("order_messages_in_file_order", lambda: j(S.pack({KP: "{count}", "nonexistent.key": "x"})), "ko-KR.json",
     "parameter_mismatch", "parameter_mismatch", "message.parameters"),
    ("order_reserved_after_messages", lambda: j(S.pack({"nonexistent.key": "x"}, locale="zh-CN")), "ko-KR.json",
     "unknown_key", "unknown_key", "message.unknown_key"),
]


class ValidatePackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_ctx = S.TempDir("validate_")
        cls.tmp = cls.tmp_ctx.__enter__()
        cls.addClassCleanup(cls.tmp_ctx.__exit__, None, None, None)   # runs even if setUpClass fails
        cls.files = {}
        for name, builder, file_name, *_rest in CASES:
            folder = cls.tmp / name
            folder.mkdir()
            path = folder / file_name
            path.write_bytes(builder())
            cls.files[name] = path

    def test_base_is_the_verified_2_4_0_catalog(self):
        base = S.base()
        self.assertEqual(base.sha256, S.BASE_SHA256)
        self.assertEqual(len(base.messages), 10939)
        self.assertTrue(base.known)

    def test_upstream_example_pack_is_accepted(self):
        example = S.example_pack()
        result = R.validate_pack_file(example, S.base())
        self.assertEqual([v.as_dict() for v in result.violations], [])
        self.assertTrue(result.accepted("both"))
        self.assertEqual(result.stats["known_keys"], 10939)
        self.assertEqual(result.serialized_size, example.stat().st_size)   # upstream wrote it with the same dumps
        proc = S.run_tool("validate_pack", example, S.OFFICIAL_BASE)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("RESULT: ACCEPTED", proc.stdout)

    def test_every_case_matches_expected_first_errors(self):
        for name, _builder, file_name, install, load, rule in CASES:
            with self.subTest(case=name):
                result = R.validate_pack_file(self.files[name], S.base())
                got_install = result.first_error("install")
                got_load = result.first_error("load")
                self.assertEqual(got_install.code if got_install else None, install, self._dump(result))
                self.assertEqual(got_load.code if got_load else None, load, self._dump(result))
                if rule:
                    self.assertIn(rule, {v.rule for v in result.violations}, self._dump(result))
                    first = got_install or got_load
                    self.assertFalse(first.secondary)
                else:
                    self.assertEqual(result.violations, [], self._dump(result))

    def test_each_rule_has_a_case(self):
        covered = {case[5] for case in CASES if case[5]}
        not_pack_rules = {"file.read", "load.glob", "base.invalid"}
        self.assertEqual(set(R.RULES) - covered - not_pack_rules, set())

    def test_matches_upstream_locale_files_oracle(self):
        if S.oracle() is None:
            self.skipTest("upstream 5a9e554 checkout not available")
        for name, _builder, _file_name, install, load, _rule in CASES:
            with self.subTest(case=name):
                outcome = S.oracle_outcome(self.files[name])
                self.assertEqual(outcome, {"install": install, "load": load})

    def test_unreadable_file_and_missing_glob(self):
        result = R.validate_pack_file(self.tmp / "does-not-exist.json", S.base())
        self.assertEqual(result.first_error("install").code, "catalog_unavailable")
        result = R.validate_pack_file(self.files["file_suffix"], S.base())
        self.assertEqual(result.first_error("load").rule, "load.glob")

    def test_all_violations_listed_not_only_first(self):
        path = self.tmp / "multi.json"
        S.write_json(path, S.pack({KP: "{0}", "nonexistent.key": "x", K0: 3}, catalog_id="x", display_name=""))
        result = R.validate_pack_file(path, S.base(), file_name="ko-KR.json")
        rules = [v.rule for v in result.violations]
        for expected in ("schema.catalog_id", "display_name", "message.placeholder", "message.unknown_key",
                         "message.value_type"):
            self.assertIn(expected, rules)
        self.assertEqual(result.first_error("install").code, "incompatible_catalog")
        self.assertEqual(sum(not v.secondary for v in result.violations), 1)

    def test_unknown_key_suggests_renamed_hash(self):
        base = S.base()
        auto = next(k for k in base.messages if k.startswith("auto.") and len(k.rsplit(".", 1)[-1]) == 9)
        moved = "auto.moved.module." + auto.rsplit(".", 1)[-1]
        path = self.tmp / "moved.json"
        S.write_json(path, S.pack({moved: base.messages[auto]}))
        result = R.validate_pack_file(path, base, file_name="ko-KR.json")
        self.assertIn(auto, result.first_error("install").detail)

    def test_cli_exit_codes_and_report(self):
        proc = S.run_tool("validate_pack", self.files["param_renamed"], S.OFFICIAL_BASE, "--json",
                          self.tmp / "report.json")
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("REJECT [parameter_mismatch]", proc.stdout)
        self.assertIn("catalog.py:129-130", proc.stdout)
        report = json.loads((self.tmp / "report.json").read_text(encoding="utf-8"))
        self.assertFalse(report["accepted"])
        self.assertEqual(report["upstream_first_error"], {"install": "parameter_mismatch", "load": "parameter_mismatch"})
        proc = S.run_tool("validate_pack", self.files["load_stem_invalid"], S.OFFICIAL_BASE, "--mode", "install")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        proc = S.run_tool("validate_pack", self.files["load_stem_invalid"], S.OFFICIAL_BASE)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        proc = S.run_tool("validate_pack", self.files["load_stem_invalid"], S.OFFICIAL_BASE, "--as-name", "ko-KR.json")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        proc = S.run_tool("validate_pack", self.files["valid_minimal"], self.files["valid_minimal"])
        self.assertEqual(proc.returncode, 2, proc.stdout)     # a pack is not a valid base (invalid_base)

    @staticmethod
    def _dump(result) -> str:
        return json.dumps([v.as_dict() for v in result.violations], ensure_ascii=False)[:2000]


class HelperParityTests(unittest.TestCase):
    """Re-implemented helpers vs the upstream pure helpers on many inputs."""

    def setUp(self):
        if S.oracle() is None:
            self.skipTest("upstream 5a9e554 checkout not available")
        self.catalog, self.json_store, _lf = S.oracle()

    def test_valid_locale_parity(self):
        samples = ["ko-KR", "ko-kr", "ko", "kor", "k", "KO", "zh-Hant", "zh-hant", "zh-HANT", "qps-ploc", "qps-Ploc",
                   "es-419", "en-US-POSIX", "en-us-posix", "sr-Latn-RS", "sr-latn-RS", "de-CH-1996", "ab-12", "ab-1",
                   "ab-123456789", "a-bc", "ab--cd", "ab-", "", "con", "nul", "zh-CN", "x" * 41, "ko-KR ", " ko-KR",
                   "kor-abcdefg-abcdefg-abcdefg-abcdefg-abc1", "kor-abcdefg-abcdefg-abcdefg-abcdefg-abc12", 1, None,
                   "ja-JP", "en-GB", "ko-Kore-KR", "ko-kore-kr"]
        for value in samples:
            with self.subTest(value=value):
                self.assertEqual(R.valid_locale(value), self.catalog.valid_locale(value))

    def test_parameter_names_parity(self):
        import itertools
        alphabet = ["{", "}", "a", "0", ".", ":", "!", "r", "[", "]", " ", "x", "_"]
        samples = ["".join(p) for n in range(1, 5) for p in itertools.product(alphabet, repeat=n)]
        samples += ["{language}", "{a}{b}{a}", "{{literal}}", "{a:}", "{a!s}", "{a:{b}}", "{ä}", "{_x1}", "{1a}"]
        for text in samples:
            try:
                mine = R.parameter_names(text)
            except R.PlaceholderError:
                mine = "error"
            try:
                theirs = self.catalog.parameter_names(text)
            except self.catalog.CatalogError:
                theirs = "error"
            self.assertEqual(mine, theirs, text)

    def test_decode_json_parity(self):
        samples = [b'{"a": 1}', b'{"a": 1, "a": 2}', b'{"a": NaN}', b'{"a": Infinity}', b'\xef\xbb\xbf{}',
                   b'{"a": "\xff"}', b'{"a": 1,}', b'[1, 2]', b'{"a": {"b": 1, "b": 2}, "c": NaN}',
                   b'{"c": NaN, "a": {"b": 1, "b": 2}}', b'{"n": ' + b"9" * 5000 + b'}', b'{"x": 1e999}',
                   b'{"nested":' * 1100 + b'0' + b'}' * 1100, "{}".encode("utf-16"), b'{"s": "\\ud800"}', b"",
                   b"  {}  ", b'{"a":"\t"}', b"nul", b"true", b'"text"']
        for data in samples:
            with self.subTest(data=data[:30]):
                try:
                    mine = ("ok", R.decode_json_upstream(data))
                except R._Reject as exc:
                    mine = ("error", exc.code)
                try:
                    theirs = ("ok", self.json_store.decode_json(data))
                except self.json_store.PreferencesError as exc:
                    theirs = ("error", exc.code)
                if mine[0] == "ok" and theirs[0] == "ok":
                    self.assertEqual(json.dumps(mine[1], sort_keys=True), json.dumps(theirs[1], sort_keys=True))
                else:
                    self.assertEqual(mine, theirs)

    def test_windows_reserved_names_match_pathlib(self):
        from pathlib import PureWindowsPath
        for name in ["con", "CON", "nul", "aux", "prn", "com1", "lpt9", "conin$", "con-US", "ko-KR", "nul-x", "con.x",
                     "con ", "com" + chr(0xB9), "abc", "conout$"]:
            with self.subTest(name=name):
                self.assertEqual(R.windows_reserved_file_name(f"{name}.json"),
                                 PureWindowsPath(f"{name}.json").is_reserved())


if __name__ == "__main__":
    unittest.main()
