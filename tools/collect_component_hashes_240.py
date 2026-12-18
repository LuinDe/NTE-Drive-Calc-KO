"""Generate the KO overlay's table of calculator-shipped game-folder components (2.4.0).

Writes, deterministically (sorted, no timestamps):
  src/integrations/components/known_component_hashes.py   data module read by the game-folder guard
  data/component_hashes_240.json                         full provenance of every hash

Sources (all read-only):
  1. every upstream tag's third_party/native-capture/component-bundle.json: the files of the deployment roles
     (mapped to their game-folder paths through the bundle layout) and upgrade_from;
  2. every revision of that bundle reachable from the anchor (2.4.0) or a tag, including untagged release
     commits such as the official 2.3.1 build (0e7a6b4, bundle revision 8bba810);
  3. every blob ever committed at a component path (third_party/native-capture/capture/{d3d12.dll,
     NTE_Capture.dll,plugins/*}, third_party/mods-plugin/workspace/NTE_Capture.dll);
  4. the legacy dwmapi.dll proxies (dwmapi.dll, third_party/{equipment,mods}-plugin/bin/dwmapi.dll);
  5. the official 2.4.0 install: _internal/component-bundle.json (files + upgrade_from) and the bytes of every
     deployment file under _internal/native-capture (d3d12, Combat, User, HUD, Performance, Training + .sig),
     each checked against the declared SHA-256.
History is walked with `git log --raw -m --full-history --root` so that blobs introduced only on one side of a
merge are not missed.  Missing blobs are fetched lazily by git (the clone is blob:none); nothing is written to
the repository otherwise.

usage: python -I -B tools/collect_component_hashes_240.py --upstream <repo> --official240 <app/_internal>
           [--anchor 2.4.0] [--ko231 <KO 2.3.1 src dir>] [--check]
       paths default to the work-folder layout (overlay-240 next to upstream and official240).
exit:  0 ok | 1 --check found stale outputs | 2 a source failed verification
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

OVERLAY = pathlib.Path(__file__).resolve().parents[1]
WORK = OVERLAY.parent
MODULE = OVERLAY / "src" / "integrations" / "components" / "known_component_hashes.py"
PROVENANCE_JSON = OVERLAY / "data" / "component_hashes_240.json"

BUNDLE = "third_party/native-capture/component-bundle.json"
CAPTURE = "third_party/native-capture/capture/"
PROXY = "dwmapi.dll"
# game-folder path -> repository paths that ever held a build of it
BLOB_PATHS = {
    "d3d12.dll": (CAPTURE + "d3d12.dll",),
    "NTE_Capture.dll": (CAPTURE + "NTE_Capture.dll", "third_party/mods-plugin/workspace/NTE_Capture.dll"),
    PROXY: ("dwmapi.dll", "third_party/equipment-plugin/bin/dwmapi.dll", "third_party/mods-plugin/bin/dwmapi.dll"),
}
for _name in ("User", "Combat", "HUD", "Performance", "Training"):
    for _suffix in ("", ".sig"):
        BLOB_PATHS[f"plugins/NTE_Plugin{_name}.dll{_suffix}"] = (f"{CAPTURE}plugins/NTE_Plugin{_name}.dll{_suffix}",)
REPO_PATH_TO_TARGET = {source: target for target, sources in BLOB_PATHS.items() for source in sources}

# same mapping as src/integrations/components/native_plugin_bundle.native_deployment_paths (kept stdlib-only here)
_V1 = {"host": "d3d12.dll", "capture_plugin": "NTE_Capture.dll"}
_HOT = {"user_plugin": "plugins/NTE_PluginUser.dll", "user_signature": "plugins/NTE_PluginUser.dll.sig",
        "capture_plugin": "plugins/NTE_PluginCombat.dll", "capture_signature": "plugins/NTE_PluginCombat.dll.sig",
        "host": "d3d12.dll"}
_PERF = {"performance_plugin": "plugins/NTE_PluginPerformance.dll",
         "performance_signature": "plugins/NTE_PluginPerformance.dll.sig"}
_HUD = {"hud_plugin": "plugins/NTE_PluginHUD.dll", "hud_signature": "plugins/NTE_PluginHUD.dll.sig"}
_TRAIN = {"training_plugin": "plugins/NTE_PluginTraining.dll",
          "training_signature": "plugins/NTE_PluginTraining.dll.sig"}
_HASH = re.compile(r"[0-9a-f]{64}\Z")


def deployment_paths(layout: str, roles: dict) -> dict[str, str]:
    if layout == "native-plugins-v3":
        return {**_HOT, **_HUD, **_PERF, **(_TRAIN if set(roles) & _TRAIN.keys() else {})}
    if layout == "native-plugins-v2":
        return {**_HOT, **(_PERF if set(roles) & _PERF.keys() else {})}
    if layout == "native-capture-v1":
        return dict(_V1)
    raise ValueError(f"unsupported layout {layout!r}")


class SourceError(Exception):
    pass


class Git:
    def __init__(self, repo: pathlib.Path):
        self.repo = repo

    def run(self, *args: str, binary: bool = False):
        result = subprocess.run(["git", "-C", str(self.repo), *args], capture_output=True)
        if result.returncode != 0:
            raise SourceError(f"git {' '.join(args[:3])}: {result.stderr.decode('utf-8', 'replace').strip()[:200]}")
        return result.stdout if binary else result.stdout.decode("utf-8", "replace")

    def blob(self, oid: str) -> bytes:
        return self.run("cat-file", "blob", oid, binary=True)


def _version_key(tag: str):
    return tuple(int(part) if part.isdigit() else part for part in re.split(r"[.\-]", tag))


class Table:
    """target -> sha256 -> list of provenance records"""

    def __init__(self):
        self.entries: dict[str, dict[str, list[dict]]] = {}

    def add(self, target: str, digest: str, record: dict) -> None:
        digest = digest.strip().casefold()
        if not _HASH.fullmatch(digest):
            raise SourceError(f"invalid SHA-256 for {target}: {digest!r}")
        bucket = self.entries.setdefault(target, {}).setdefault(digest, [])
        if record not in bucket:
            bucket.append(record)


def collect(upstream: pathlib.Path, official: pathlib.Path, anchor: str) -> tuple[Table, dict]:
    git = Git(upstream)
    table = Table()
    anchor_commit = git.run("rev-parse", "--verify", anchor + "^{commit}").strip()
    tags = sorted(git.run("tag", "--list").split(), key=_version_key)
    tag_commits = {tag: git.run("rev-parse", "--verify", tag + "^{commit}").strip() for tag in tags}
    revisions = [anchor_commit, *tags]

    # -- every blob ever introduced at a watched path (bundle + components + proxies), merges included
    watched = [BUNDLE, *REPO_PATH_TO_TARGET]
    raw = git.run("log", "--raw", "--no-abbrev", "-m", "--full-history", "--root", "--format=C %H %cs",
                  *revisions, "--", *watched)
    first_seen: dict[tuple[str, str], tuple[str, str]] = {}   # (path, blob) -> (date, commit) earliest
    commit = day = ""
    for line in raw.splitlines():
        if line.startswith("C "):
            _, commit, day = line.split()
            continue
        if not line.startswith(":"):
            continue
        meta, path = line.split("\t", 1)
        parts = meta.split()
        new_blob, status = parts[3], parts[4]
        if status.startswith("D") or set(new_blob) == {"0"}:
            continue
        path = path.split("\t")[-1]
        if path not in watched:
            continue
        key = (path, new_blob)
        candidate = (day, commit)
        if key not in first_seen or candidate < first_seen[key]:
            first_seen[key] = candidate

    # which tags contain which blob at which path
    tag_blobs: dict[tuple[str, str], list[str]] = {}
    for tag, tag_commit in tag_commits.items():
        listing = git.run("ls-tree", "-r", tag_commit, "--", *watched)
        for line in listing.splitlines():
            meta, path = line.split("\t", 1)
            tag_blobs.setdefault((path, meta.split()[2]), []).append(tag)

    def where(path: str, blob: str) -> dict:
        day_, commit_ = first_seen.get((path, blob), ("", ""))
        record = {"first_commit": commit_[:12], "first_date": day_}
        tags_ = tag_blobs.get((path, blob), [])
        if tags_:
            record["tags"] = sorted(tags_, key=_version_key)
        return record

    # -- bundle revisions: files of the deployment roles and upgrade_from
    bundle_blobs = sorted({blob for (path, blob) in first_seen if path == BUNDLE} |
                          {blob for (path, blob) in tag_blobs if path == BUNDLE},
                          key=lambda blob: (first_seen.get((BUNDLE, blob), ("9999", ""))[0], blob))
    bundles_read = 0
    for blob in bundle_blobs:
        payload = json.loads(git.blob(blob).decode("utf-8"))
        bundles_read += 1
        origin = where(BUNDLE, blob)
        roles = payload.get("roles") or {}
        files = payload.get("files") or {}
        for role, target in deployment_paths(payload.get("layout"), roles).items():
            source = roles.get(role)
            if source in files:
                table.add(target, files[source], {"source": "bundle.files", "bundle_path": source, **origin})
        for target, hashes in (payload.get("upgrade_from") or {}).items():
            for digest in hashes:
                table.add(target, digest, {"source": "bundle.upgrade_from", **origin})

    # -- component and proxy blobs (bytes hashed here)
    blobs_read = 0
    component_blobs = sorted({key for key in (*first_seen, *tag_blobs) if key[0] in REPO_PATH_TO_TARGET},
                             key=lambda key: (first_seen.get(key, ("9999", ""))[0], key))
    for path, blob in component_blobs:
        data = git.blob(blob)
        blobs_read += 1
        table.add(REPO_PATH_TO_TARGET[path], hashlib.sha256(data).hexdigest(),
                  {"source": "git-blob", "repo_path": path, "bytes": len(data), **where(path, blob)})

    # -- the official 2.4.0 install
    manifest = official / "component-bundle.json"
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    roles, files, sizes = payload["roles"], payload["files"], payload["file_sizes"]
    shipped = {}
    for role, target in deployment_paths(payload["layout"], roles).items():
        source = roles[role]
        path = official.joinpath(*source.split("/"))
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != files[source].casefold() or len(data) != sizes[source]:
            raise SourceError(f"official 2.4.0 {source}: bytes do not match component-bundle.json")
        if not source.startswith("native-capture/"):
            raise SourceError(f"official 2.4.0 {role} is not under _internal/native-capture: {source}")
        shipped[target] = digest
        table.add(target, digest, {"source": "official-2.4.0", "file": "_internal/" + source, "bytes": len(data)})
    for target, hashes in (payload.get("upgrade_from") or {}).items():
        for digest in hashes:
            table.add(target, digest, {"source": "official-2.4.0.upgrade_from"})
    meta = {
        "anchor": anchor, "anchor_commit": anchor_commit,
        "tags": tags, "tags_with_bundle": sorted({tag for (path, _b), tags_ in tag_blobs.items()
                                                  if path == BUNDLE for tag in tags_}, key=_version_key),
        "bundle_revisions": bundles_read, "component_blobs": blobs_read,
        "official_2_4_0": {"layout": payload["layout"], "shipped": dict(sorted(shipped.items()))},
    }
    return table, meta


def ko231_tables(source_root: pathlib.Path) -> dict[str, set[str]]:
    """The 2.3.1 KO tables, for a superset check (read-only)."""
    text = (source_root / "services" / "native_plugin_deployment.py").read_text(encoding="utf-8")
    block = text[text.index("_KO_OFFICIAL_COMPONENT_SHA256 = {"):]
    block = block[:block.index("\n}\n")]
    tables: dict[str, set[str]] = {}
    current = None
    for line in block.splitlines():
        match = re.match(r"\s+'([^']+)': frozenset", line)
        if match:
            current = match.group(1)
            tables[current] = set()
            continue
        if current:
            tables[current].update(re.findall(r"'([0-9a-f]{64})'", line))
    proxy = (source_root / "integrations" / "legacy_game_proxy.py").read_text(encoding="utf-8")
    tables[PROXY] = set(re.findall(r"'([0-9a-f]{64})'", proxy[proxy.index("_KO_OFFICIAL_PROXY_SHA256"):
                                                              proxy.index("})", proxy.index("_KO_OFFICIAL_PROXY_SHA256"))]))
    return tables


_PRIORITY = {"official-2.4.0": 0, "bundle.files": 1, "git-blob": 2, "official-2.4.0.upgrade_from": 3,
             "bundle.upgrade_from": 4}


def _label(records: list[dict]) -> str:
    def rank(record):
        return (_PRIORITY[record["source"]], 0 if record.get("tags") else 1, record.get("first_date", ""))

    best = min(records, key=rank)
    if best["source"] == "official-2.4.0":
        text = "official 2.4.0 install " + best["file"]
    else:
        text = best["source"]
        if best.get("repo_path"):
            text += " " + best["repo_path"]
        if best.get("tags"):
            text += " @ tag " + ",".join(best["tags"])
        elif best.get("first_commit"):
            text += f" @ {best['first_commit'][:7]} ({best['first_date']})"
    others = len(records) - 1
    return text + (f" (+{others} more)" if others else "")


def render_module(table: Table, meta: dict) -> str:
    components = {target: hashes for target, hashes in table.entries.items() if target != PROXY}
    lines = [
        "# KO overlay: generated by tools/collect_component_hashes_240.py - do not edit by hand.",
        '"""SHA-256 of every file an official calculator build ever placed in the game folder (KO overlay).',
        "",
        "Read by src/integrations/components/game_folder_guard.py: a game-folder file whose hash is not listed here,",
        "not shipped by the running install (component-bundle.json files + upgrade_from) and not recorded by this",
        "app when it deployed, is not the calculator's file and is never overwritten, moved or deleted.",
        "Keys are paths relative to the folder of HTGame.exe.  Sources: upstream tags and every bundle revision",
        f"reachable from {meta['anchor']} ({meta['anchor_commit'][:7]}), every committed component/proxy blob, and the",
        "official 2.4.0 install (_internal/native-capture).  Full per-source provenance: data/component_hashes_240.json.",
        '"""',
        "",
        f"VERSION = {meta['anchor'] + ' (' + meta['anchor_commit'][:7] + ')'!r}",
        "",
        "COMPONENT_SHA256: dict[str, frozenset[str]] = {",
    ]
    for target in sorted(components):
        lines.append(f"    {target!r}: frozenset({{")
        for digest in sorted(components[target]):
            lines.append(f"        {digest!r},")
        lines.append("    }),")
    lines.append("}")
    lines.append("")
    lines.append("# the calculator's own legacy game-local loader (2.0 - 2.2.x)")
    lines.append("PROXY_SHA256: frozenset[str] = frozenset({")
    for digest in sorted(table.entries.get(PROXY, {})):
        lines.append(f"    {digest!r},")
    lines.append("})")
    lines.append("")
    lines.append("# one-line provenance per hash (strongest source first)")
    lines.append("PROVENANCE: dict[str, str] = {")
    for target in sorted(table.entries):
        for digest in sorted(table.entries[target]):
            lines.append(f"    {digest!r}: {target + ': ' + _label(table.entries[target][digest])!r},")
    lines.append("}")
    return "\n".join(lines) + "\n"


def render_json(table: Table, meta: dict, ko231: dict | None) -> str:
    def order(record):
        return (_PRIORITY[record["source"]], record.get("first_date", ""), json.dumps(record, sort_keys=True))

    out = {
        "generator": "tools/collect_component_hashes_240.py",
        **meta,
        "counts": {target: len(hashes) for target, hashes in sorted(table.entries.items())},
        "hashes": {target: {digest: sorted(records, key=order) for digest, records in sorted(hashes.items())}
                   for target, hashes in sorted(table.entries.items())},
    }
    if ko231 is not None:
        missing = {target: sorted(hashes - set(table.entries.get(target, {})))
                   for target, hashes in sorted(ko231.items())}
        out["ko_2_3_1_table"] = {
            "superset": not any(missing.values()),
            "counts": {target: len(hashes) for target, hashes in sorted(ko231.items())},
            "missing_here": {target: hashes for target, hashes in missing.items() if hashes},
        }
    return json.dumps(out, ensure_ascii=False, indent=1, sort_keys=False) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--upstream", type=pathlib.Path, default=WORK / "upstream")
    parser.add_argument("--official240", type=pathlib.Path, default=WORK / "official240" / "app" / "_internal")
    parser.add_argument("--anchor", default="2.4.0")
    parser.add_argument("--ko231", type=pathlib.Path,
                        default=WORK / "ko-source-2.3.1" / "extracted" / "NTE_Drive_Calc_2.3.1_KO_source" / "src")
    parser.add_argument("--check", action="store_true", help="only verify that the outputs are up to date")
    args = parser.parse_args()
    try:
        table, meta = collect(args.upstream.resolve(), args.official240.resolve(), args.anchor)
    except (SourceError, OSError, ValueError, KeyError) as error:
        print(f"source failed verification: {error}", file=sys.stderr)
        return 2
    ko231 = ko231_tables(args.ko231) if args.ko231 and args.ko231.is_dir() else None
    module, provenance = render_module(table, meta), render_json(table, meta, ko231)
    outputs = ((MODULE, module), (PROVENANCE_JSON, provenance))
    stale = [path for path, text in outputs if not path.is_file() or path.read_bytes() != text.encode("utf-8")]
    for target, hashes in sorted(table.entries.items()):
        print(f"{target}: {len(hashes)}")
    if ko231 is not None:
        print("KO 2.3.1 table is a subset:", json.loads(provenance)["ko_2_3_1_table"]["superset"])
    if args.check:
        for path in stale:
            print("STALE", path.relative_to(OVERLAY))
        return 1 if stale else 0
    for path, text in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        print(("wrote " if path in stale else "unchanged ") + str(path.relative_to(OVERLAY)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
