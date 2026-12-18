# KO overlay: exact DESC replacement at the static-DB reader boundary, through the real 2.4.0 readers.
from __future__ import annotations

import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_display_support as support  # noqa: E402


def setUpModule():
    support.activate()


def tearDownModule():
    support.deactivate()


def _norm(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


class DescReaderTest(unittest.TestCase):
    """Runs on a private copy of the official game_static.sqlite3 (the original is never opened)."""

    @classmethod
    def setUpClass(cls):
        cls.state = support.ko_display()
        cls.display = cls.state["display"]
        from src import i18n_desc
        from src.storage.sqlite.static_game_data_dao import StaticGameDataDao

        cls.DESC = i18n_desc.DESC
        cls.db_path = cls.state["game_db"]
        cls.assertNotEqual(cls, Path(cls.db_path).resolve(), support.OFFICIAL_GAME_DB.resolve())
        cls.dao = StaticGameDataDao(cls.db_path)
        cls.raw = sqlite3.connect(f"{Path(cls.db_path).as_uri()}?mode=ro", uri=True)

    @classmethod
    def tearDownClass(cls):
        cls.raw.close()
        cls.dao.close(force=True)

    def _character_with_desc(self):
        for character_id, title, description in self.raw.execute(
                "SELECT character_id, title_zh, description_zh FROM character_awaken_effect ORDER BY character_id"):
            if isinstance(description, str) and _norm(description) in self.DESC:
                return int(character_id)
        self.skipTest("no awakening description in DESC")

    def test_awakening_titles_and_descriptions_are_replaced(self):
        character_id = self._character_with_desc()
        raw = {row[0]: row[1:] for row in self.raw.execute(
            "SELECT effect_id, title_zh, description_zh FROM character_awaken_effect WHERE character_id = ?",
            (character_id,))}
        replaced = 0
        for effect in self.dao.list_character_awaken_effects(character_id):
            title, description = raw[effect["effect_id"]]
            for column, value in (("title_zh", title), ("description_zh", description)):
                expected = self.DESC.get(_norm(value), value) if isinstance(value, str) else value
                self.assertEqual(effect[column], expected, column)
                replaced += expected != value
            # Identifiers and machine columns are never touched.
            self.assertTrue(str(effect["description_text_key"] or "").isascii())
        self.assertGreater(replaced, 0)

    def test_static_catalog_reader_replaces_and_keeps_names(self):
        # The 资料库 readers (StaticCatalog*Dao/Queries) subclass StaticGameDataDao and share its _rows.
        from src.storage.sqlite.catalog.static_catalog_fork_queries import StaticCatalogForkDao

        fork_id = next(row[0] for row in self.raw.execute(
            "SELECT f.fork_id FROM fork_item f JOIN fork_star_level s ON lower(s.star_pack_id) = lower(f.star_pack_id)"
            " ORDER BY f.fork_id"))
        catalog_dao = StaticCatalogForkDao(self.db_path)
        self.addCleanup(catalog_dao.close, force=True)
        self.assertNotIn("_rows", type(catalog_dao).__dict__)
        rows = catalog_dao.list_fork_refinement_rows(fork_id)
        self.assertTrue(rows)
        raw = {row[0]: row[1:] for row in self.raw.execute(
            "SELECT s.star_level, s.title_zh, s.description_zh FROM fork_item f JOIN fork_star_level s "
            "ON lower(s.star_pack_id) = lower(f.star_pack_id) WHERE f.fork_id = ?", (fork_id,))}
        for row in rows:
            title, description = raw[row["star_level"]]
            self.assertEqual(row["title_zh"], self.DESC.get(_norm(title or ""), title))
            self.assertEqual(row["description_zh"], self.DESC.get(_norm(description or ""), description))
        name = next((row for row in self.raw.execute("SELECT ability_id, name_zh FROM gameplay_ability_catalog")
                     if isinstance(row[1], str) and _norm(row[1]) in self.DESC), None)
        if name is not None:
            self.assertEqual(self.dao.get_gameplay_ability(name[0])["name_zh"], name[1], "names are never replaced")

    def test_combat_effect_definitions_keep_chinese(self):
        """Battle-report buff inference reads these descriptions (target scope wording, stored labels)."""
        rows = self.dao.list_combat_effect_definitions()
        in_desc = [row for row in rows if isinstance(row.get("description_zh"), str)
                   and _norm(row["description_zh"]) in self.DESC]
        self.assertTrue(in_desc, "fixture: some combat effect descriptions are DESC keys")
        for row in in_desc:
            self.assertFalse(any("가" <= ch <= "힣" for ch in row["description_zh"]))

    def test_desc_and_tr_normalise_newlines_and_keep_outer_whitespace(self):
        key = next(k for k in sorted(self.DESC) if "\n" in k)
        value = self.DESC[key]
        crlf = "  " + key.replace("\n", "\r\n") + "\n"
        self.assertEqual(self.display.desc(crlf), "  " + value + "\n")
        self.assertEqual(self.display.desc(key), value)
        self.assertEqual(self.display.tr(key), value)
        self.assertEqual(self.display.desc("not a description"), "not a description")


if __name__ == "__main__":
    unittest.main()
