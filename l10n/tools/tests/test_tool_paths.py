# -*- coding: utf-8 -*-
"""Review V3-N01: the l10n tools take every path from their own location and name no user folder.

* no source under tools/ (these tests included) holds an absolute drive or home-folder path, an 8.3 short name, an
  e-mail address or this machine's profile-folder name;
* l10n_common: L10N is the checkout that holds tools/, WORK the folder next to it, and every input lies under WORK;
* the KO kit folder (translation_kit_231) comes only from a tool's --kit option or the NTE_KO_KIT environment
  variable (l10n_common.kit_dir); there is no default, and build_tm/build_glossary stop before any work without it;
* the tools with path constants of their own (apply_review_fixes, apply_alignment_fixes, apply_awakening_fixes,
  lint_pack) agree with it.
"""
from __future__ import annotations

import contextlib
import io
import os
import re
import unittest
from pathlib import Path
from unittest import mock

import _support as S

C = S.load_tool("l10n_common")

_BS = "\\"
_SEP = "[" + re.escape(_BS) + "/]"
FORBIDDEN = {
    "drive path": re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:" + _SEP),
    "home folder": re.compile(_SEP + "Users" + _SEP + r"|(?:^|[\"'\s(=])/home/"),
    "e-mail address": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b"),
}
SHORT_NAME = re.compile(r"(?<![A-Za-z0-9_~])([A-Za-z0-9_$-]{1,6}~[0-9])(?![A-Za-z0-9_~])")
GENERIC_PROFILES = {"user", "users", "admin", "administrator", "default", "public", "runner", "root", "guest"}
PATH_CONSTANTS = ("DATA", "PACKS", "WORKDIR", "CATALOG", "GAME_DB", "SRC_240", "UPSTREAM", "KO_REPO", "GLOBAL_SRC",
                  "NANOKA")


def tool_sources() -> list[Path]:
    return sorted(S.TOOLS_DIR.glob("*.py")) + sorted(S.TESTS_DIR.glob("*.py"))


@contextlib.contextmanager
def no_kit_variable():
    with mock.patch.dict(os.environ):
        os.environ.pop(C.KIT_ENV, None)
        yield


def fake_kit(folder: Path, names=None) -> Path:
    for name in names or C.KIT_FILES:
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("{}", encoding="utf-8")
    return folder


class SourcesNameNoUserFolder(unittest.TestCase):
    def test_no_absolute_or_personal_path_in_the_tool_sources(self):
        profile = Path.home().name
        hits = []
        for path in tool_sources():
            text = path.read_text(encoding="utf-8")
            for label, pattern in FORBIDDEN.items():
                hits += [(path.name, label, m.group(0)) for m in pattern.finditer(text)]
            hits += [(path.name, "8.3 short name", m.group(1)) for m in SHORT_NAME.finditer(text)
                     if sum(ch.isalpha() for ch in m.group(1)) >= 2]
            if len(profile) >= 4 and profile.lower() not in GENERIC_PROFILES:
                if re.search(r"(?<![A-Za-z0-9])" + re.escape(profile) + r"(?![A-Za-z0-9])", text, re.I):
                    hits.append((path.name, "profile folder name", "<profile>"))
        self.assertGreaterEqual(len(tool_sources()), 15)
        self.assertEqual(hits, [])

    def test_no_kit_constant_and_no_kit_default(self):
        self.assertFalse(hasattr(C, "KIT"), "l10n_common must not name the kit folder")
        for name in ("build_tm", "build_glossary"):
            with self.subTest(tool=name):
                tool = S.load_tool(name)
                self.assertFalse(hasattr(tool, "KIT"))


class FoldersFollowTheCheckout(unittest.TestCase):
    def test_l10n_common_derives_work_from_its_location(self):
        self.assertEqual(C.L10N, S.L10N_ROOT)
        self.assertEqual(C.WORK, S.L10N_ROOT.parent)
        self.assertEqual(C.L10N, Path(C.__file__).resolve().parents[1])
        for name in PATH_CONSTANTS:
            with self.subTest(constant=name):
                value = getattr(C, name)
                self.assertTrue(value.is_absolute())
                self.assertTrue(value.is_relative_to(C.WORK), value)
        for name in ("DATA", "PACKS", "WORKDIR", "NANOKA"):
            self.assertTrue(getattr(C, name).is_relative_to(C.L10N), name)
        self.assertEqual(C.CATALOG, S.OFFICIAL_BASE)
        self.assertEqual(C.GAME_DB, S.OFFICIAL_GAME_DB)

    def test_tool_constants_agree_with_l10n_common(self):
        review = S.load_tool("apply_review_fixes")
        alignment = S.load_tool("apply_alignment_fixes")
        awakening = S.load_tool("apply_awakening_fixes")
        lint = S.load_tool("lint_pack")
        for tool in (review, alignment, awakening):
            with self.subTest(tool=tool.__name__):
                self.assertEqual(tool.L10N, C.L10N)
                self.assertEqual(tool.BASE, C.CATALOG)
                self.assertTrue(tool.FIXES.is_relative_to(C.DATA))
        self.assertEqual(awakening.FIXES, C.DATA / "ko_awakening_fixes.json")
        self.assertEqual(lint.WORK_ROOT, C.WORK)
        self.assertEqual(lint.L10N_ROOT, C.L10N)
        self.assertEqual(lint.DEFAULT_SRC, C.UPSTREAM / "src")
        self.assertEqual(lint.DEFAULT_GAME_DB, C.GAME_DB)
        self.assertEqual(lint.DEFAULT_ALLOWLIST, C.DATA / "han_allowlist.txt")


class KitFolderOnlyFromArgumentOrEnvironment(unittest.TestCase):
    def test_no_folder_given(self):
        with no_kit_variable():
            for value in (None, "", "   "):
                with self.subTest(value=value), self.assertRaises(SystemExit) as caught:
                    C.kit_dir(value)
                self.assertIn("--kit", str(caught.exception.code))
                self.assertIn(C.KIT_ENV, str(caught.exception.code))

    def test_argument_environment_and_missing_files(self):
        with S.TempDir("kit_") as tmp:
            by_arg = fake_kit(tmp / "arg")
            by_env = fake_kit(tmp / "env")
            partial = fake_kit(tmp / "partial", ("glossary_231.json",))
            with no_kit_variable():
                self.assertEqual(C.kit_dir(by_arg), by_arg)
                self.assertEqual(C.kit_dir(str(by_arg)), by_arg)
                os.environ[C.KIT_ENV] = f" {by_env} "
                self.assertEqual(C.kit_dir(), by_env)
                self.assertEqual(C.kit_dir(by_arg), by_arg, "the argument wins over the environment")
                self.assertEqual(C.kit_dir(partial, need=("glossary_231.json",)), partial)
                with self.assertRaises(SystemExit) as caught:
                    C.kit_dir(partial)
                self.assertIn("mapping_231.json", str(caught.exception.code))
                with self.assertRaises(SystemExit):
                    C.kit_dir(tmp / "missing")

    def test_kit_tools_stop_before_any_work_without_a_kit(self):
        for name in ("build_tm", "build_glossary"):
            tool = S.load_tool(name)
            with self.subTest(tool=name), no_kit_variable():
                with mock.patch.object(tool, "load_catalog", side_effect=AssertionError("work started")):
                    with self.assertRaises(SystemExit) as caught:
                        tool.main([])
                self.assertIn(C.KIT_ENV, str(caught.exception.code))
                out = io.StringIO()
                with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as caught:
                    tool.main(["--help"])
                self.assertEqual(caught.exception.code, 0)
                self.assertIn("--kit", out.getvalue())

    def test_every_tool_with_options_starts_without_a_kit(self):
        names = ("apply_alignment_fixes", "apply_awakening_fixes", "apply_review_fixes", "assemble_ko", "build_glossary",
                 "build_packs", "build_tm", "keymigrate", "lint_pack", "validate_pack")
        with no_kit_variable():
            for name in names:
                with self.subTest(tool=name):
                    result = S.run_tool(name, "--help")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("usage", result.stdout.lower())


if __name__ == "__main__":
    unittest.main()
