"""Sweep every display string of the 2.4.0 static game databases (read-only).

Opens the official 2.4.0 game DB and the role catalog DB with ``mode=ro&immutable=1`` (nothing is written and no
journal is created), decodes the xz-JSON battle-analysis catalog stored in the game DB, and records every text value
that contains CJK with ``table.column``, a row id, a category and a ``kind`` that says how the KO overlay handles it:

  name     a game name (character, arc, drive, stat, skill, monster ...): translated at the display boundary (TERMS)
  desc     a long description or a rich-text title: exact-match replacement at the DAO boundary (DESC)
  label    a short display label or value template stored in the DB: exact-match replacement at the DAO boundary
  payload  a string of the battle-analysis catalog (xz-JSON blob); it never passes the DAO hook, so only the
           display-boundary tr() can translate it
  internal not shown as game text (review notes, JSON, asset paths, diagnostics); listed for completeness only

Optionally (``--old``) the 2.3.1 databases are read the same way to mark strings that are new or changed in 2.4.0.

usage: python -I -B tools/sweep_game_db.py [--work WORK] [--old] [--out data/game_ko/sweep_240.json]
Stdlib only.  The output is deterministic (sorted, LF, UTF-8).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORK = ROOT.parent
CJK = re.compile("[㐀-鿿豈-﫿]")

DATABASES = {
    "game": "official240/app/_internal/data/game_static.sqlite3",
    "role": "official240/app/_internal/data/role_catalog/game_static.sqlite3",
}
OLD_DATABASES = {
    "game": "official/app/_internal/data/game_static.sqlite3",
    "role": "official/app/_internal/data/role_catalog/game_static.sqlite3",
}

# table -> (row key columns, {column: (kind, category)}).  A category of None is resolved per row by ROW_CATEGORY.
COLUMNS: dict[str, tuple[tuple[str, ...], dict[str, tuple[str, str | None]]]] = {
    "abyss_level": (("level_config_id", "level_id"), {"name_zh": ("name", "abyss-station")}),
    # the class path names the monster blueprint (mon_016_BP ...): gen_game_ko.py finds the nanoka monster by it when
    # the pool spells the name differently (售货附电灵 here, 贩售机附电灵 in monster_catalog and nanoka)
    "abyss_monster_pool_entry": (("monster_pool_id", "monster_ordinal", "monster_class_path"),
                                 {"monster_name_zh": ("name", "monster")}),
    "application_setting_default": (("setting_key",), {"description_zh": ("internal", "settings-default")}),
    "catalog_outer_realm_season": (("level_config_id", "buff_id"), {
        "season_name_zh": ("name", "season"), "buff_name_zh": ("name", "season-buff"),
        "description_zh": ("desc", "season-buff")}),
    "character": (("character_id",), {"name_zh": ("name", "character")}),
    "character_awaken_effect": (("character_id", "effect_id"), {
        "title_zh": ("name", None), "description_zh": ("desc", None)}),
    "character_cultivation_fork_recommendation": (("character_id", "ordinal"), {
        "description_zh": ("label", "ui-db")}),
    "clone_activity": (("clone_id",), {"name_zh": ("name", "clone"), "description_zh": ("desc", "clone")}),
    "clone_activity_category": (("category_id",), {"name_zh": ("name", "clone-category")}),
    "combat_blueprint_reference": (("source_asset_path", "property_path", "ordinal"), {
        "target_object_name": ("internal", "asset-path")}),
    "combat_blueprint_semantic_property": (("source_asset_path", "property_path", "ordinal"), {
        "value_json": ("internal", "asset-json")}),
    "combat_effect_constant": (("constant_id",), {"description_zh": ("label", "mechanic-constant")}),
    "combat_effect_definition": (("effect_definition_id",), {"description_zh": ("desc", "effect")}),
    "divination_buff": (("buff_id",), {"name_zh": ("name", "divination"), "description_zh": ("desc", "divination")}),
    "equipment_attribute": (("attribute_id",), {
        "display_name_zh": ("name", "stat"), "filter_name_zh": ("name", "stat"),
        "random_attribute_name_zh": ("label", "stat-template")}),
    "equipment_core_random_attribute": (("attribute_id",), {"content_zh": ("label", "stat-template")}),
    "equipment_item": (("item_id",), {"name_zh": ("name", "drive")}),
    "equipment_suit": (("suit_id",), {"name_zh": ("name", "suit")}),
    "equipment_suit_effect": (("suit_id", "required_count"), {"description_zh": ("desc", "suit")}),
    "equipment_suit_effect_review": (("suit_id", "required_count"), {"note": ("internal", "review-note")}),
    "feast_mechanism_detail": (("option_id",), {
        "description_zh": ("desc", "feast"), "option_node_text": ("internal", "feast-json")}),
    "feast_option": (("option_id",), {"description_zh": ("desc", "feast")}),
    # feast difficulty and option-category labels feed the battle-report target names: display boundary only
    "feast_stage": (("stage_id",), {"name_zh": ("name", "feast"), "mechanism_category_title": ("name", "feast-label")}),
    "feast_stage_difficulty": (("stage_id", "difficulty_id"), {
        "name_zh": ("name", "feast-label"), "boss_name_zh": ("name", "monster")}),
    "feast_stage_mechanism_option": (("stage_id", "option_ordinal"), {"category_name_zh": ("name", "feast-label")}),
    "feast_stage_option": (("stage_id", "category_ordinal", "option_ordinal"), {
        "category_name_zh": ("name", "feast-label")}),
    "fork_item": (("fork_id",), {"name_zh": ("name", "fork"), "description_zh": ("desc", "fork")}),
    "fork_permanent_review": (("fork_id",), {"detail": ("internal", "review-note")}),
    "fork_star_level": (("star_pack_id", "star_level"), {
        "title_zh": ("name", "fork-effect"), "description_zh": ("desc", "fork-effect")}),
    "fork_type": (("fork_type_id",), {"name_zh": ("name", "fork-type"), "description_zh": ("desc", "fork-type")}),
    "gameplay_ability_catalog": (("ability_id",), {"name_zh": ("name", "skill")}),
    "gameplay_ability_description": (("ability_id", "ordinal"), {
        "title_zh": ("desc", "skill-title"), "description_zh": ("desc", "skill"),
        "short_description_zh": ("desc", "skill"), "unlock_description_zh": ("desc", "skill")}),
    "gameplay_ability_level_hint": (("ability_id", "ordinal"), {
        "description_zh": ("label", "skill-hint"), "value_description_zh": ("label", "skill-hint-template")}),
    "high_risk_commission": (("commission_id",), {"name_zh": ("name", "high-risk")}),
    "item_quality_term": (("quality_id",), {
        "color_zh": ("name", "quality"), "color_names_json": ("internal", "names-json"),
        "grade_names_json": ("internal", "names-json")}),
    "localized_term_name": (("entity_kind", "canonical_id", "locale"), {"display_name": ("name", None)}),
    "monster_boss_support": (("monster_template_name",), {"description": ("internal", "boss-support-note")}),
    "monster_catalog": (("monster_manual_id",), {
        "name_zh": ("name", "monster"), "place_zh": ("name", "place"),
        "discovered_description_zh": ("desc", "monster"), "undiscovered_description_zh": ("desc", "monster")}),
    "outer_realm_season_buff": (("level_config_id", "buff_id"), {
        "season_name_zh": ("name", "season"), "buff_name_zh": ("name", "season-buff"),
        "description_zh": ("desc", "season-buff")}),
    "progression_item": (("item_id",), {"name_zh": ("name", "item"), "names_json": ("internal", "names-json")}),
    "reference_character": (("character_id",), {"name_zh": ("name", "character"), "reason_zh": ("internal", "note")}),
}

LOCALIZED_TERM_CATEGORY = {
    "item": "item", "item_quality": "quality", "item_quality_color": "quality",
    "character_acquisition_type": "acquisition", "fork_campaign": "banner",
    "damage_resistance": "stat", "outer_realm_fight_stage": "abyss-half",
}

# battle_analysis_catalog payload: path pattern (indices collapsed to []) -> (kind, category)
PAYLOAD_RULES: tuple[tuple[str, str, str], ...] = (
    (r"\.event_type$", "internal", "analysis-event"),
    (r"\.witch_buffs\[\]\.description_zh$", "payload", "divination-desc"),
    (r"season_buff\.description_zh$", "payload", "season-desc"),
    (r"\.feast\[\]\..*description_zh$", "payload", "feast-desc"),
    (r"\.activities\[\]\.description_zh$", "payload", "clone-desc"),
    (r"\.option_node_text$", "internal", "feast-json"),
    (r"\.value_confidence$", "payload", "confidence"),
    (r"^\.rules\..*\.target_name$", "payload", "analysis-rule"),
    (r"environment_name$", "payload", "environment"),
    (r"\.subtitle$", "payload", "place"),
    (r"(target_name|monster_name_zh|boss_name_zh)$", "payload", "monster"),
    (r"\.witch_buffs\[\]\.name_zh$", "payload", "divination"),
    (r"season_name_zh$", "payload", "season"),
    (r"buff_name_zh$", "payload", "season-buff"),
    (r"\.feast\[\]\.name_zh$", "payload", "feast"),
    (r"\.feast\[\]\..*difficulties\[\]\.name_zh$", "payload", "feast-label"),
    (r"\.feast\[\]\..*(category_name_zh|option_categories\[\]\.name_zh|mechanism_category_title)$", "payload",
     "feast-label"),
    (r"\.feast\[\]\..*targets\[\]\.name_zh$", "payload", "monster"),
    (r"\.feast\[\]\..*", "payload", "feast"),
    (r"\.clone_categories\[\]\.name_zh$", "payload", "clone-category"),
    (r"\.clone_categories\[\]\.activities\[\]\.name_zh$", "payload", "clone"),
    (r"\.spawn_members\[\]\.name_zh$", "payload", "monster"),
    (r"\.outer_realm\[\]\.levels\[\]\.name_zh$", "payload", "abyss-station"),
    (r"\.halves\[\]\.name_zh$", "payload", "abyss-half"),
    (r"\.halves\[\]\.targets\[\]\.name_zh$", "payload", "monster"),
    (r"\.open_world_categories\[\]\.name_zh$", "payload", "enemy-type"),
    (r"\.open_world(_categories\[\]\.targets)?\[\]\.name_zh$", "payload", "monster"),
)


def row_category(table: str, column: str, row: dict) -> str:
    if table == "character_awaken_effect":
        kind = "resonance" if str(row.get("awaken_type") or "").endswith("Resonance") else "awakening"
        return kind if column == "title_zh" else f"{kind}-desc"
    if table == "localized_term_name":
        return LOCALIZED_TERM_CATEGORY.get(str(row.get("entity_kind")), "term")
    raise KeyError(f"{table}.{column}")


def normalise(text: str) -> str:
    """The DESC key normalisation: CRLF/CR -> LF, outer whitespace stripped."""
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def connect(path: Path) -> sqlite3.Connection:
    """Read-only, immutable: SQLite never writes, locks or creates a journal next to the official file."""
    connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro&immutable=1", uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def table_columns(connection: sqlite3.Connection) -> dict[str, list[tuple[str, str]]]:
    tables = [r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    return {t: [(r[1], (r[2] or "").upper()) for r in connection.execute(f'PRAGMA table_info("{t}")')] for t in tables}


def payload_kind(pattern: str) -> tuple[str, str]:
    for regex, kind, category in PAYLOAD_RULES:
        if re.search(regex, pattern):
            return kind, category
    return "payload", "analysis-other"


def sweep_payload(connection: sqlite3.Connection, scope: str, occurrences: list[dict]) -> dict:
    try:
        row = connection.execute(
            "SELECT codec, decoded_bytes, decoded_sha256, payload FROM battle_analysis_catalog").fetchone()
    except sqlite3.Error:
        return {}
    if row is None or row["codec"] != "xz-json":
        return {}
    raw = lzma.decompress(row["payload"])
    meta = {"codec": row["codec"], "decoded_bytes": len(raw),
            "decoded_sha256_ok": hashlib.sha256(raw).hexdigest() == str(row["decoded_sha256"]).lower()}
    data = json.loads(raw.decode("utf-8"))
    seen: dict[tuple[str, str], dict] = {}

    def walk(node, concrete: str, pattern: str) -> None:
        if isinstance(node, dict):
            for key in node:
                generic = "#" if (len(str(key)) > 40 or str(key)[:1].isdigit() or ":" in str(key)) else str(key)
                walk(node[key], f"{concrete}.{key}", f"{pattern}.{generic}")
        elif isinstance(node, list):
            for index, item in enumerate(node):
                walk(item, f"{concrete}[{index}]", f"{pattern}[]")
        elif isinstance(node, str) and CJK.search(node):
            kind, category = payload_kind(pattern)
            entry = seen.get((pattern, node))
            if entry is None:
                seen[(pattern, node)] = {"db": scope, "table": "battle_analysis_catalog",
                                         "column": "payload" + pattern, "row": "payload" + concrete, "count": 1,
                                         "kind": kind, "category": category, "text": node}
            else:
                entry["count"] += 1

    walk(data, "", "")
    occurrences.extend(seen.values())
    return meta


def sweep_db(path: Path, scope: str, occurrences: list[dict], unclassified: set[str]) -> dict:
    connection = connect(path)
    try:
        columns = table_columns(connection)
        for table, cols in columns.items():
            if table in ("battle_analysis_catalog", "source_row", "source_file"):
                continue
            spec = COLUMNS.get(table)
            text_cols = [name for name, kind in cols if kind in ("TEXT", "")]
            present = {name for name, _kind in cols}
            for column in text_cols:
                handled = spec is not None and column in spec[1]
                key_cols = tuple(c for c in spec[0] if c in present) if spec else ()
                extra = ["awaken_type"] if table == "character_awaken_effect" else []
                select = list(dict.fromkeys([*key_cols, *extra, column]))
                sql = "SELECT " + ", ".join(f'"{c}"' for c in select) + f' FROM "{table}"'
                for row in connection.execute(sql):
                    value = row[column]
                    if not isinstance(value, str) or not CJK.search(value):
                        continue
                    record = dict(zip(select, row))
                    if key_cols:
                        row_id = ",".join(f"{k}={record[k]}" for k in key_cols)
                    else:
                        row_id = "?"
                    if handled:
                        kind, category = spec[1][column]
                        if category is None:
                            category = row_category(table, column, record)
                    else:
                        kind, category = "unclassified", "unclassified"
                        unclassified.add(f"{scope}:{table}.{column}")
                    occurrences.append({"db": scope, "table": table, "column": column, "row": row_id, "count": 1,
                                        "kind": kind, "category": category, "text": value})
        meta = {"payload": sweep_payload(connection, scope, occurrences)}
        dataset = connection.execute("SELECT dataset_id FROM dataset").fetchone()
        meta["dataset_id"] = dataset[0] if dataset else None
        meta["schema_version"] = connection.execute("SELECT MAX(version) FROM schema_migration").fetchone()[0]
        return meta
    finally:
        connection.close()


ASSET_ROOTS = ("official240/app/_internal/assets", "official240/app/_internal/data")
ASSET_FILES = ("official240/app/_internal/component-bundle.json",)


def sweep_asset_manifests(work: Path) -> dict:
    """CJK strings in the JSON manifests shipped next to the DBs (asset names, component notices).

    The UI catalog (assets/locales/zh-CN.json) is the ko-KR pack's job and is only counted."""
    files = sorted({p for root in ASSET_ROOTS for p in (work / root).rglob("*.json")} |
                   {work / rel for rel in ASSET_FILES if (work / rel).is_file()})
    result = {}
    for path in files:
        rel = path.relative_to(work).as_posix()
        data = json.loads(path.read_text(encoding="utf-8"))
        found: dict[str, int] = {}

        def walk(node, pattern: str) -> None:
            if isinstance(node, dict):
                for key, value in node.items():
                    generic = "#" if (len(str(key)) > 40 or str(key)[:1].isdigit() or "." in str(key)) else key
                    walk(value, f"{pattern}.{generic}")
            elif isinstance(node, list):
                for item in node:
                    walk(item, f"{pattern}[]")
            elif isinstance(node, str) and CJK.search(node):
                found[pattern] = found.get(pattern, 0) + 1

        walk(data, "")
        if rel.endswith("locales/zh-CN.json"):
            verdict = "UI catalog: translated by the ko-KR language pack, not by the game-data tables"
        elif not found:
            verdict = "no CJK text"
        elif rel.endswith("component-bundle.json"):
            verdict = "component protection notices (legal/UI text, not game data): outside the game-data tables"
        else:
            verdict = "CJK text found: review"
        result[rel] = {"cjk_strings": sum(found.values()), "fields": dict(sorted(found.items())[:20]),
                       "verdict": verdict}
    return result


def old_texts(work: Path) -> set[str] | None:
    texts: set[str] = set()
    for scope, rel in OLD_DATABASES.items():
        path = work / rel
        if not path.is_file():
            return None
        occurrences: list[dict] = []
        sweep_db(path, scope, occurrences, set())
        texts.update(normalise(o["text"]) for o in occurrences)
    return texts


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "game_ko" / "sweep_240.json")
    parser.add_argument("--old", action="store_true", help="mark strings missing from the 2.3.1 databases")
    args = parser.parse_args(argv)
    work = args.work.resolve()

    occurrences: list[dict] = []
    unclassified: set[str] = set()
    databases = {}
    for scope, rel in DATABASES.items():
        path = work / rel
        meta = sweep_db(path, scope, occurrences, unclassified)
        manifest = json.loads((path.parent / "manifest.json").read_text(encoding="utf-8"))["database"]
        meta.update({"path": rel, "sha256": sha256(path), "manifest_sha256": manifest["sha256"].upper(),
                     "manifest_dataset_id": manifest["dataset_id"]})
        databases[scope] = meta

    previous = old_texts(work) if args.old else None
    grouped: dict[str, dict] = {}
    for occ in occurrences:
        key = normalise(occ["text"])
        entry = grouped.setdefault(key, {"text": key, "raw_forms": set(), "kinds": set(), "categories": set(),
                                         "occurrences": []})
        entry["raw_forms"].add("crlf" if "\r\n" in occ["text"] else ("lf" if "\n" in occ["text"] else "single-line"))
        if occ["text"] != key and occ["text"].strip() != occ["text"]:
            entry["raw_forms"].add("outer-whitespace")
        entry["kinds"].add(occ["kind"])
        entry["categories"].add(occ["category"])
        entry["occurrences"].append([occ["db"], f'{occ["table"]}.{occ["column"]}', occ["row"], occ["kind"],
                                     occ["category"], occ["count"]])
    strings = []
    for key in sorted(grouped):
        entry = grouped[key]
        record = {"text": key, "kinds": sorted(entry["kinds"]), "categories": sorted(entry["categories"]),
                  "raw_forms": sorted(entry["raw_forms"]), "occurrences": sorted(entry["occurrences"])}
        if previous is not None:
            record["new_in_240"] = key not in previous
        strings.append(record)

    columns: dict[str, dict] = {}
    for occ in occurrences:
        col = columns.setdefault(f'{occ["db"]}:{occ["table"]}.{occ["column"]}',
                                 {"kind": occ["kind"], "category": set(), "rows": 0, "distinct": set()})
        col["rows"] += occ["count"]
        col["distinct"].add(normalise(occ["text"]))
        col["category"].add(occ["category"])
    column_summary = {k: {"kind": v["kind"], "categories": sorted(v["category"]), "rows": v["rows"],
                          "distinct": len(v["distinct"])} for k, v in sorted(columns.items())}
    payload = {
        "meta": {
            "generated_by": "tools/sweep_game_db.py",
            "databases": databases,
            "normalisation": "CRLF/CR -> LF, outer whitespace stripped (the DESC key rule)",
            "kinds": {"name": "TERMS (display boundary)", "desc": "DESC (DAO boundary)",
                      "label": "DESC (DAO boundary)", "payload": "tr() only (battle-analysis catalog blob)",
                      "internal": "not game text; listed only"},
            "unclassified_columns": sorted(unclassified),
            "asset_manifests": sweep_asset_manifests(work),
            "old_databases": sorted(OLD_DATABASES.values()) if previous is not None else None,
            "counts": {"distinct": len(strings), "occurrences": len(occurrences)},
        },
        "columns": column_summary,
        "strings": strings,
    }
    out = args.out if args.out.is_absolute() else (Path.cwd() / args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_records(out, payload)
    print(f"{out.name}: {len(strings)} distinct strings, {len(occurrences)} occurrences, "
          f"unclassified columns: {len(unclassified)}")
    return 0


def write_records(path: Path, payload: dict) -> None:
    """JSON with one string record per line (stable diffs); sorted, LF, UTF-8."""
    lines = ["{", f' "meta": {json.dumps(payload["meta"], ensure_ascii=False, sort_keys=True)},',
             f' "columns": {json.dumps(payload["columns"], ensure_ascii=False, sort_keys=True)},', ' "strings": [']
    records = payload["strings"]
    for index, record in enumerate(records):
        tail = "," if index + 1 < len(records) else ""
        lines.append("  " + json.dumps(record, ensure_ascii=False, sort_keys=True) + tail)
    lines += [" ]", "}", ""]
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    raise SystemExit(main())
