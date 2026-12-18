# KO overlay: the pure translation function tr() against the data contract (terms picked at runtime).
from __future__ import annotations

import random
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_display_support as support  # noqa: E402


def setUpModule():
    support.activate()


def tearDownModule():
    support.deactivate()


class TrTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = support.ko_display()
        cls.display = cls.state["display"]
        from src import i18n_data_ko

        cls.data = i18n_data_ko
        cls.terms = i18n_data_ko.TERMS
        cls.exact_only = set(i18n_data_ko.EXACT_ONLY) | {k for k in cls.terms if len(k) == 1}

    def _reference(self, text: str) -> str:
        """KO 2.3.1 semantics: one regex alternation, keys sorted longest first (EXACT_ONLY excluded)."""
        keys = sorted((k for k in self.terms if k not in self.exact_only), key=len, reverse=True)
        pattern = getattr(self, "_pattern", None)
        if pattern is None:
            pattern = self._pattern = re.compile("|".join(map(re.escape, keys)))
        return pattern.sub(lambda m: self.terms[m.group(0)], text)

    def test_scanner_matches_the_regex_semantics(self):
        tables = self.display._tables
        rng = random.Random(240)
        keys = sorted(k for k in self.terms if k not in self.exact_only)
        samples = [f"{rng.choice(keys)}的{rng.choice(keys)}，{rng.choice(keys)}{rng.choice(keys)}" for _ in range(400)]
        samples += [k[:-1] + rng.choice(keys) for k in rng.sample(keys, 200) if len(k) > 2]
        from src.integrations.preferences.locale_files import literal_keys

        samples += rng.sample(sorted(literal_keys()), 400)
        for text in samples:
            self.assertEqual(self.display._scan(text, tables.scan, tables.first), self._reference(text), text)

    def test_whole_term_and_longest_first(self):
        name = support.official_name("character")
        self.assertEqual(self.display.tr(name), self.terms[name])
        longer = next((k for k in sorted(self.terms, key=len, reverse=True)
                       if len(k) > 3 and k not in self.exact_only and any(
                           k[:n] in self.terms and k[:n] not in self.exact_only for n in range(2, len(k)))), None)
        if longer is not None:
            self.assertEqual(self.display.tr(f"[{longer}]"), f"[{self.terms[longer]}]")

    def test_single_character_keys_only_stand_alone(self):
        loose = sorted(k for k in self.exact_only if k in self.terms and k not in set(self.data.STRICT_KEYS))
        strict = sorted(k for k in set(self.data.STRICT_KEYS) & set(self.terms))
        if loose:
            key = loose[0]
            self.assertEqual(self.display.tr(key), self.terms[key])
            self.assertEqual(self.display.tr(f"{key} Lv.1"), f"{self.terms[key]} Lv.1")
            inside = f"一{key}一"
            self.assertNotIn(self.terms[key], self.display.tr(inside))
        if strict:
            key = strict[0]
            self.assertEqual(self.display.tr(f"[{key}]"), f"[{self.terms[key]}]")
            self.assertNotIn(self.terms[key], self.display.tr(f"전투{key}"))

    def test_translation_is_idempotent_on_the_korean_values(self):
        unstable = [k for k, v in self.terms.items() if self.display.tr(v) != v]
        self.assertLessEqual(len(unstable), len(self.terms) // 100, unstable[:20])

    def test_untouched_inputs(self):
        tr = self.display.tr
        for value in (None, 12, b"x", "", "plain ascii", "한국어 문장", ["早雾"]):  # ui-text: internal
            self.assertIs(tr(value), value)
        long_text = ("早雾" * 3000)  # ui-text: internal
        self.assertNotEqual(tr(long_text), long_text)

    def test_punctuation_after_a_translated_term(self):
        name = support.official_name("character")
        self.assertEqual(self.display.tr(f"{name}：{name}。"), f"{self.terms[name]}: {self.terms[name]}.")

    def test_paths_are_shown_unchanged(self):
        name = support.official_name("character")
        for path in (f"C:\\{name}\\a.png", f"\\\\server\\{name}", f"https://example.invalid/{name}"):
            self.assertEqual(self.display._display(path), path)
        self.assertNotEqual(self.display._display(f"目录 {name}"), f"目录 {name}")  # ui-text: internal


class KeptChineseSpanTest(unittest.TestCase):
    """Review round 2 (N06): a kept-Chinese text inside a longer line (identity TERMS key: an Exe (1074) text, a text
    with no Korean source; decisions D-src/D-desc) stays exactly as stored, its punctuation and the standalone keys
    in it included; the rest of the line is translated and its punctuation normalised as before."""

    @classmethod
    def setUpClass(cls):
        cls.state = support.ko_display()
        cls.display = cls.state["display"]
        from src import i18n_data_ko

        cls.terms = i18n_data_ko.TERMS
        cls.categories = i18n_data_ko.CATEGORIES
        cls.name = support.official_name("character")
        cls.ko = cls.terms[cls.name]

    def _kept(self, category=None, *, loose=False):
        """A kept-Chinese text the term scan finds inside a line, with Chinese punctuation (and a standalone key)."""
        tables = self.display._tables
        for key in sorted(self.terms):
            if (self.terms[key] != key or key not in tables.scan or "\n" in key or key.startswith("<")
                    or (category is not None and self.categories.get(key) != category)
                    or self.display._PUNCT_RE.search(key) is None):
                continue
            if loose and (tables.loose is None or tables.loose.search(key) is None):
                continue
            return key
        self.fail(f"fixture: no kept-Chinese text of category {category} with punctuation (loose key: {loose})")

    def test_exe_text_inside_a_line_keeps_its_punctuation(self):
        exe = self._kept("exe-todo")
        line = f"{self.name}：{exe}，{self.name}。"  # ui-text: internal
        self.assertEqual(self.display.tr(line), f"{self.ko}: {exe}, {self.ko}.")
        self.assertEqual(self.display._display(line), f"{self.ko}: {exe}, {self.ko}.")
        self.assertEqual(self.display.tr(exe), exe)
        # Pieces (edited fields map back with them): the Exe text is one unchanged piece, the rest as before.
        pieces = self.display._tr_pieces(line)
        self.assertIn((exe, exe), pieces)
        self.assertIn((self.name, self.ko), pieces)
        self.assertIn(("：", ": "), pieces)  # ui-text: internal
        self.assertEqual("".join(shown for _received, shown in pieces), self.display.tr(line))

    def test_standalone_keys_inside_a_kept_text_stay_chinese(self):
        kept = self._kept(loose=True)
        inside = [match.group(0) for match in self.display._tables.loose.finditer(kept)]
        self.assertTrue(inside, "fixture: the loose pass would translate a key inside the kept text")
        line = f"{self.name}：{kept}"  # ui-text: internal
        self.assertEqual(self.display.tr(line), f"{self.ko}: {kept}")
        self.assertEqual("".join(shown for _received, shown in self.display._tr_pieces(line)), f"{self.ko}: {kept}")
        # The same key outside the kept text is still translated.
        key = inside[0]
        self.assertEqual(self.display.tr(f"{line} {key}"), f"{self.ko}: {kept} {self.terms[key]}")


if __name__ == "__main__":
    unittest.main()
