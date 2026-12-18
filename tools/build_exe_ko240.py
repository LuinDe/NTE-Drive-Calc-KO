"""Build the KO v2.4.0-ko NTE_Drive_Calc.exe from an overlay commit (ko-240-release, plan section E, task E0).

Steps
  1. Refuse any official exe whose sha256 is not the verified 2.4.0 one (3376f0cd...eb83), any interpreter but
     base CPython 3.11.15 (no virtual environment) started with -I -B, and any rebuild tool that is not the copy the
     source set publishes: its sha256 must be the pin of the include rule rebuild-tool in export/allowlist.json (beside
     tools/), for rehearsals and releases alike, so that the published source rebuilds the same PatchHash.
  2. Export the commit's src tree twice, and the base commit's once, with git (committed blobs, each checked against
     its git object id; never the working tree).
  3. Run rebuild_exe_l10n.py twice under this interpreter (-I -B), each export into its own build folder, and require
     byte-identical output and the verified official sha256 in the tool's report.  By default the tool is read from
     git where the export reads it (the rule's origin and ref: NTE-Drive-Calc-Global at v2.3.7,
     build_tools/rebuild_exe_l10n.py), never from a working tree; what runs is a byte copy of the checked bytes.
  4. Run the release gates of exe_gates_ko240.py on the result (1 non-src identity, 2 change sets against git with
     the base checked against the official exe, 3 code against a fresh compile, 4 PE CheckSum and archive parse),
     then damage copies and inputs on purpose to show that each gate and the tool pin can fail.
  5. Write build_record.json: commit, input hashes, tool versions (the rebuild tool with its pin), module sets, gate
     results, and the output size and sha256 (= the installer's PatchHash).  Paths are relative to WORK (the folder
     that holds ko-240-release).
No exe is ever started (exe_gates_ko240.py names the one PyInstaller module it reads from the exe and runs).

usage:
  <WORK>\\python\\cpython-3.11.15-windows-x86_64-none\\python.exe -I -B <WORK>\\ko-240-release\\tools\\build_exe_ko240.py
      --out FOLDER [--commit REV] [--official EXE] [--purpose rehearsal|release] [--repo DIR] [--base REV]
      [--rebuild-tool PY] [--replace] [--keep-builds]
  --commit        default HEAD of WORK\\overlay-240
  --official      default WORK\\official240\\app\\NTE_Drive_Calc.exe (any file with another sha256 is refused)
  --base          default a681cd9 (upstream 2.4.0 = 5a9e554 src, frozen modules only)
  --rebuild-tool  a rebuild_exe_l10n.py file to run instead of the pinned blob from git (refused unless its sha256
                  is the pin)
  --replace       overwrite this tool's earlier output in FOLDER (FOLDER may hold nothing else)
  --keep-builds   keep build-a\\ and build-b\\ after a successful build

FOLDER afterwards: NTE_Drive_Calc.exe (only when every step passed), build_record.json, logs\\build-a.log and
logs\\build-b.log (the rebuild tool's output); build-a\\ and build-b\\ stay on failure or with --keep-builds.
exit status: 0 built and verified, 1 a build step or a gate failed, 2 usage or environment error, 3 input refused.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import json
import locale
import marshal
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import zlib
from pathlib import Path, PurePosixPath

TOOLS_DIR = Path(__file__).resolve().parent


def _load_gates():
    """exe_gates_ko240.py from this folder (-I keeps the script folder off sys.path, so load it by path)."""
    path = TOOLS_DIR / "exe_gates_ko240.py"
    spec = importlib.util.spec_from_file_location("exe_gates_ko240", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


G = _load_gates()
WORK = G.WORK
ALLOWLIST = TOOLS_DIR.parent / "export" / "allowlist.json"     # the source set's allowlist (export_source.py)
TOOL_RULE = "rebuild-tool"                                     # its include rule that publishes the rebuild tool
TOOL_NAME = "rebuild_exe_l10n.py"
_SHA256 = re.compile(r"[0-9a-f]{64}")
EXE_NAME = "NTE_Drive_Calc.exe"
RECORD_NAME = "build_record.json"
OUT_NAMES = {EXE_NAME, RECORD_NAME, "logs", "build-a", "build-b"}
RELEASE = "v2.4.0-ko"
LABELS = ("a", "b")

_TOOL_COUNTS = {
    "copied": re.compile(r"copied \(unchanged, original record kept\) (\d+)"),
    "recompiled": re.compile(r"\| recompiled (\d+)"),
    "namespace_kept": re.compile(r"namespace kept (\d+)"),
    "added": re.compile(r"\| added (\d+)"),
    "non_src": re.compile(r"PYZ non-src\s*:\s*(\d+) copied byte-for-byte"),
}
_TOOL_SHA = re.compile(r"^sha256\s*:\s*([0-9a-f]{64})\s*$", re.M)
_TOOL_ORIGINAL = re.compile(r"^original\s*:.*\ssha256 ([0-9a-f]{64})\s*$", re.M)
_TOOL_ADDED = re.compile(r"^\s+\+ (\S+)\s+\(typecode (\d+)\)\s*$", re.M)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build and verify the KO v2.4.0-ko NTE_Drive_Calc.exe.")
    parser.add_argument("--out", required=True, help="output folder (new, empty, or this tool's output with --replace)")
    parser.add_argument("--commit", default="HEAD", help="overlay commit to build (default: HEAD of --repo)")
    parser.add_argument("--official", default=str(G.DEFAULT_OFFICIAL), help="the official 2.4.0 exe")
    parser.add_argument("--purpose", choices=("rehearsal", "release"), default="rehearsal",
                        help="recorded in build_record.json (default rehearsal)")
    parser.add_argument("--repo", default=str(G.DEFAULT_REPO), help="overlay repository (default WORK/overlay-240)")
    parser.add_argument("--base", default=G.DEFAULT_BASE, help="frozen upstream src commit (default a681cd9)")
    parser.add_argument("--rebuild-tool", default=None,
                        help="a rebuild_exe_l10n.py file to run (default: the pinned blob from git, as the export "
                             "reads it); refused unless its sha256 is the pin in export/allowlist.json")
    parser.add_argument("--replace", action="store_true", help="overwrite this tool's earlier output in --out")
    parser.add_argument("--keep-builds", action="store_true", help="keep build-a and build-b after success")
    return parser.parse_args(argv)


def _inside(path: Path, folder: Path) -> bool:
    return path == folder or path.is_relative_to(folder)


def prepare_out(out: Path, replace: bool, protected: list[Path]) -> None:
    """Create (or, with --replace, empty) the output folder; refuse anything that could touch other files."""
    anchor = Path(out.anchor)
    if out == anchor:
        raise G.Refused("--out cannot be a drive root")
    missing, probe = None, out
    while not probe.exists():
        missing, probe = probe, probe.parent
    if missing is not None and missing.parent == anchor:
        raise G.Refused("--out would create a folder at a drive root")
    if "program files" in str(out).lower():
        raise G.Refused("--out cannot be under Program Files")
    for folder in protected:
        if _inside(out, folder) or _inside(folder, out):
            raise G.Refused(f"--out overlaps {G.rel(folder)}")
    if out.exists():
        if not out.is_dir():
            raise G.Refused(f"--out is a file: {G.rel(out)}")
        present = sorted(entry.name for entry in out.iterdir())
        unknown = [name for name in present if name not in OUT_NAMES]
        if unknown:
            raise G.Refused(f"{G.rel(out)} holds files this tool did not write: {', '.join(unknown[:5])}")
        if present and not replace:
            raise G.Refused(f"{G.rel(out)} already holds a build; pass --replace to overwrite it")
        for name in present:
            target = out / name
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
    out.mkdir(parents=True, exist_ok=True)


def run_build(label: str, tool: Path, tool_shown: str, official: Path, src: Path, out: Path, logs: Path) -> dict:
    """One rebuild_exe_l10n.py run (tool: the checked copy, shown as tool_shown) in its own folder; its output goes to
    logs/build-<label>.log (paths scrubbed)."""
    folder = out / f"build-{label}"
    folder.mkdir()
    exe = folder / EXE_NAME
    command = [sys.executable, "-I", "-B", str(tool), str(official), str(src), str(exe), "--list-added"]
    shown = (f"{G.rel(sys.executable)} -I -B {tool_shown} {G.rel(official)} <export {label}>/src {G.rel(exe)} "
             f"--list-added")
    started = time.monotonic()
    result = subprocess.run(command, capture_output=True, cwd=str(folder), timeout=3600)
    seconds = round(time.monotonic() - started, 1)
    encoding = locale.getpreferredencoding(False)
    stdout = G.scrub(result.stdout.decode(encoding, "replace").replace("\r\n", "\n"))
    stderr = G.scrub(result.stderr.decode(encoding, "replace").replace("\r\n", "\n"))
    log = logs / f"build-{label}.log"
    G.write_text_checked(log, f"# command: {shown}\n# exit {result.returncode}, {seconds} s\n{stdout}"
                         + (f"# stderr:\n{stderr}" if stderr.strip() else ""))
    return {"label": label, "exe": exe, "returncode": result.returncode, "stdout": stdout, "stderr": stderr,
            "seconds": seconds, "log": log, "command": shown}


def tool_summary(stdout: str) -> dict:
    summary: dict = {}
    for key, pattern in _TOOL_COUNTS.items():
        match = pattern.search(stdout)
        summary[key] = int(match.group(1)) if match else None
    match = _TOOL_SHA.search(stdout)
    summary["sha256"] = match.group(1) if match else None
    match = _TOOL_ORIGINAL.search(stdout)
    summary["original_sha256"] = match.group(1) if match else None
    summary["added_list"] = [m.group(1) for m in _TOOL_ADDED.finditer(stdout)]
    return summary


def summary_problems(summary: dict, facts: dict, sha: str) -> list[str]:
    """The rebuild tool's own report must agree with what the gates found in the exe, and the official exe it read
    must be the verified one."""
    src = facts["src"]
    expected = {"copied": src["kept"], "recompiled": len(src["recompiled"]), "added": len(src["added"]),
                "namespace_kept": src["namespace_entries"] - len(src["added_namespaces"]),
                "non_src": facts["non_src_pyz_entries_identical"], "sha256": sha,
                "original_sha256": G.OFFICIAL_SHA256}
    problems = [f"{key}: the tool printed {summary.get(key)}, the exe has {value}"
                for key, value in expected.items() if summary.get(key) != value]
    if summary["added_list"] != src["added"]:
        problems.append("the tool's list of added modules differs from the PYZ")
    return problems


def tool_pin(allowlist: Path = ALLOWLIST) -> dict:
    """The rebuild tool the source set publishes, as the include rule rebuild-tool of export/allowlist.json names it:
    its SHA-256 pin and, for a git origin, the repository folder (under WORK), ref and path the export reads it from.
    Refused when the pin cannot be read: the exe is never built with a tool the source set may not carry."""
    where = f"{G.rel(allowlist)} (include rule {TOOL_RULE})"
    try:
        raw = allowlist.read_bytes()
        data = json.loads(raw.decode("utf-8"))
        rules = [rule for rule in data["include"] if isinstance(rule, dict) and rule.get("id") == TOOL_RULE]
        origins = data["origins"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise G.Refused(f"cannot read the rebuild tool's pin from {where}: {type(exc).__name__}") from None
    if len(rules) != 1:
        raise G.Refused(f"{where}: {len(rules)} rules with that id, expected 1")
    rule = rules[0]
    sha, source = rule.get("sha256"), rule.get("from")
    if not isinstance(sha, str) or not _SHA256.fullmatch(sha):
        raise G.Refused(f"{where} has no SHA-256 pin")
    if not isinstance(source, str) or PurePosixPath(source).name != TOOL_NAME:
        raise G.Refused(f"{where} does not take {TOOL_NAME}")
    origin = origins.get(rule.get("origin")) if isinstance(origins, dict) else None
    git_origin = None
    if isinstance(origin, dict) and origin.get("kind") == "git" and isinstance(origin.get("folder"), str) \
            and isinstance(origin.get("ref"), str):
        git_origin = {"folder": origin["folder"], "ref": origin["ref"]}
    return {"sha256": sha, "allowlist": G.rel(allowlist), "allowlist_sha256": G.sha256_bytes(raw), "rule": TOOL_RULE,
            "origin": rule.get("origin"), "from": source, "git": git_origin}


def git_blob_id(data: bytes, fmt: str) -> str:
    digest = hashlib.new(fmt)
    digest.update(b"blob %d\0" % len(data))
    digest.update(data)
    return digest.hexdigest()


def git_tool(pin: dict, work: Path = WORK) -> tuple[bytes, dict, Path]:
    """The pinned rebuild tool where the export reads it: the committed blob at the rule origin's ref (never a working
    tree), checked against its git object id.  Returns its bytes, its record and the repository folder."""
    if pin["git"] is None:
        raise G.Refused(f"{pin['allowlist']}: the origin of rule {TOOL_RULE} is not a git repository with a ref; "
                        "pass --rebuild-tool")
    folder = PurePosixPath(pin["git"]["folder"])
    if not folder.parts or folder.is_absolute() or any(part in (".", "..") or ":" in part or "\\" in part
                                                       for part in folder.parts):
        raise G.Refused(f"{pin['allowlist']}: unsafe origin folder {pin['git']['folder']!r}")
    repo = work.joinpath(*folder.parts).resolve()
    ref = pin["git"]["ref"]
    shown = f"{G.rel(repo)}@{ref}:{pin['from']}"
    if not repo.is_dir():
        raise G.Refused(f"{G.rel(repo)} is missing: pass --rebuild-tool with a copy of {TOOL_NAME} "
                        f"(sha256 {pin['sha256']})")
    commit = G.resolve_commit(repo, ref)
    listing = G.git(repo, "ls-tree", "-z", "--full-tree", commit, "--", pin["from"]).stdout
    entries = [entry for entry in listing.split(b"\0") if entry]
    if len(entries) != 1:
        raise G.Refused(f"{shown} is not in git")
    meta, _, raw_path = entries[0].partition(b"\t")
    fields = meta.decode("ascii", "replace").split(" ")
    if len(fields) != 3 or raw_path.decode("utf-8", "replace") != pin["from"] or fields[1] != "blob" \
            or fields[0] not in ("100644", "100755"):
        raise G.Refused(f"{shown} is not a regular file in git ({' '.join(fields)})")
    oid = fields[2]
    data = G.git(repo, "cat-file", "blob", oid).stdout
    fmt = G.git(repo, "rev-parse", "--show-object-format").stdout.decode("ascii").strip() or "sha1"
    if git_blob_id(data, fmt) != oid:
        raise G.Refused(f"{shown}: git returned bytes that do not match the blob id {oid}")
    return data, {"source": "git", "path": shown, "repo": G.rel(repo), "ref": ref, "commit": commit,
                  "path_in_repo": pin["from"], "blob": oid}, repo


def git_state(path: Path) -> dict:
    """For a file in a git work tree: the repository, its HEAD, the file's blob at HEAD and whether the file on disk
    is the committed one."""
    try:
        top = Path(G.git(path.parent, "rev-parse", "--show-toplevel").stdout.decode("utf-8").strip()).resolve()
        relative = path.resolve().relative_to(top).as_posix()
        return {"repo": G.rel(top), "repo_head": G.git(top, "rev-parse", "HEAD").stdout.decode("ascii").strip(),
                "blob_at_head": G.git(top, "rev-parse", f"HEAD:{relative}").stdout.decode("ascii").strip(),
                "same_as_head": G.git(top, "diff", "--quiet", "HEAD", "--", relative,
                                      ok_codes=(0, 1)).returncode == 0}
    except (G.GitError, ValueError, OSError):
        return {"repo": None}


def file_tool(path: Path) -> tuple[bytes, dict, Path]:
    """A rebuild tool given with --rebuild-tool: its bytes, its record and its folder."""
    if not path.is_file():
        raise G.Refused(f"rebuild tool not found: {G.rel(path)}")
    return path.read_bytes(), {"source": "file", "path": G.rel(path), **git_state(path)}, path.parent


def check_tool(data: bytes, pin: dict, shown: str) -> str:
    """The rebuild tool's sha256, or Refused unless it is the pin (the copy the source set publishes)."""
    digest = G.sha256_bytes(data)
    if digest != pin["sha256"]:
        raise G.Refused(f"{shown} has sha256 {digest}; the exe is built only with the rebuild tool the source set "
                        f"publishes, sha256 {pin['sha256']} ({pin['allowlist']}, include rule {pin['rule']})")
    return digest


def tool_refusal_case(data: bytes, pin: dict) -> dict:
    """Self-test case for the pin: the rebuild tool with one byte changed must be refused."""
    damaged = bytearray(data)
    damaged[len(damaged) // 2] ^= 0xFF
    try:
        check_tool(bytes(damaged), pin, "a damaged copy of the rebuild tool")
        failed = []
    except G.Refused:
        failed = ["input"]
    return {"case": "the rebuild tool with one byte changed (sha256 pin)", "must_fail": ["input"], "failed": failed,
            "ok": failed == ["input"]}


def file_info(path: Path) -> dict:
    return {"path": G.rel(path), "sha256": G.sha256_file(path)}


def python_info() -> dict:
    """This interpreter (it also runs the rebuild tool): version, build, flags and the hashes of its binaries."""
    exe = Path(sys.executable).resolve()
    dll = exe.parent / f"python{sys.version_info[0]}{sys.version_info[1]}.dll"
    return {"version": platform.python_version(), "implementation": platform.python_implementation(),
            "build": sys.version, "path": G.rel(exe), "flags": "-I -B",
            "virtual_environment": sys.prefix != sys.base_prefix,
            "python_exe_sha256": G.sha256_file(exe), "python_dll": dll.name,
            "python_dll_sha256": G.sha256_file(dll) if dll.is_file() else None,
            "pyc_magic": importlib.util.MAGIC_NUMBER.hex(), "marshal_version": marshal.version,
            "zlib": zlib.ZLIB_RUNTIME_VERSION}


def main(argv: list[str] | None = None) -> int:
    G.require_interpreter()
    args = parse_args(argv)
    official_path = Path(args.official).resolve()
    out = Path(args.out).resolve()
    repo = Path(args.repo).resolve()
    try:
        official = G.read_official(official_path)
        commit = G.resolve_commit(repo, args.commit)
        base = G.resolve_commit(repo, args.base)
        G.require_ancestor(repo, base, commit)
        pin = tool_pin()
        if args.rebuild_tool is None:
            tool_data, tool_record, tool_home = git_tool(pin)
        else:
            tool_data, tool_record, tool_home = file_tool(Path(args.rebuild_tool).resolve())
        tool_sha = check_tool(tool_data, pin, tool_record["path"])
        prepare_out(out, args.replace, [official_path.parent, repo, tool_home, TOOLS_DIR, ALLOWLIST.parent])
        changes = G.git_src_changes(repo, base, commit)
        head = G.resolve_commit(repo, "HEAD")
        subject = G.commit_subject(repo, commit)
    except G.Refused as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 3
    except (OSError, G.GitError) as exc:
        print(f"ERROR: {G.scrub(str(exc))}", file=sys.stderr)
        return 2

    print(f"KO {RELEASE} exe build ({args.purpose}): commit {commit[:12]} of {G.rel(repo)}, base {base[:12]}",
          flush=True)
    print(f"  rebuild tool {tool_record['path']}: sha256 {tool_sha} = the pin ({pin['allowlist']}, include rule "
          f"{pin['rule']})", flush=True)
    logs = out / "logs"
    logs.mkdir()
    problems: list[str] = []
    exports: dict = {}
    builds: dict = {}
    result: dict | None = None
    selftest: dict | None = None
    base_check: dict | None = None
    summaries: dict = {}
    hashes: dict = {}
    started = time.monotonic()
    temp = Path(tempfile.mkdtemp(prefix="ko240-exe-"))
    tool_copy = temp / "tool" / TOOL_NAME           # the checked bytes are the bytes that run
    tool_shown = f"<copy of {tool_record['path']}>"
    try:
        tool_copy.parent.mkdir()
        tool_copy.write_bytes(tool_data)
        if G.sha256_file(tool_copy) != tool_sha:
            raise RuntimeError("the copy of the rebuild tool does not have the checked sha256")
        for label in LABELS:
            exports[label] = G.export_src(repo, commit, temp / label)
        if exports["a"] != exports["b"]:
            problems.append("the two exports of the commit differ")
        print(f"  exported src twice: {exports['a']['files']} files ({exports['a']['python_files']} Python), "
              f"tree {exports['a']['src_tree']}", flush=True)
        exports["base"] = G.export_src(repo, base, temp / "base")
        base_check = G.check_base(official, temp / "base" / "src", base)
        print(f"  base {base[:12]} exported: {exports['base']['files']} files; it is "
              f"{'' if base_check['ok'] else 'NOT '}the official exe's src ({base_check['identical']:,} of "
              f"{base_check['code_records']:,} code records identical)", flush=True)
        for label in LABELS:
            print(f"  build {label}: rebuild_exe_l10n.py ...", flush=True)
            builds[label] = run_build(label, tool_copy, tool_shown, official_path, temp / label / "src", out, logs)
            if builds[label]["returncode"] != 0 or not builds[label]["exe"].is_file():
                problems.append(f"build {label} failed (exit {builds[label]['returncode']}); see "
                                f"{G.rel(builds[label]['log'])}")
        if G.sha256_file(tool_copy) != tool_sha:
            problems.append("the copy of the rebuild tool changed during the builds")
        if not problems:
            data = {label: builds[label]["exe"].read_bytes() for label in LABELS}
            hashes = {label: G.sha256_bytes(data[label]) for label in LABELS}
            if data["a"] != data["b"]:
                problems.append(f"the two builds differ (a {hashes['a']}, b {hashes['b']})")
            print(f"  builds a and b {'byte-identical' if data['a'] == data['b'] else 'DIFFER'}: "
                  f"{len(data['a']):,} bytes, sha256 {hashes['a']}", flush=True)
            print("  gates ...", flush=True)
            result = G.run_gates(official, official_path, data["a"], builds["a"]["exe"], temp / "a" / "src", changes,
                                 base_check)
            if not result["ok"]:
                problems.append("gate(s) failed: " + ", ".join(n for n, gate in result["gates"].items()
                                                                 if not gate["ok"]))
            for label in LABELS:
                summaries[label] = tool_summary(builds[label]["stdout"])
                mismatch = summary_problems(summaries[label], result["facts"], hashes[label]) \
                    if "src" in result["facts"] else ["no gate facts"]
                summaries[label]["agrees_with_gates"] = not mismatch
                problems += [f"build {label}: {item}" for item in mismatch]
            print("  gate self-test (damaged copies and wrong inputs) ...", flush=True)
            selftest = G.self_test(official, official_path, data["a"], builds["a"]["exe"], temp / "a" / "src",
                                   changes, base_check, temp / "base" / "src", temp)
            selftest["cases"].insert(1, tool_refusal_case(tool_data, pin))
            selftest["ok"] = all(case["ok"] for case in selftest["cases"])
            if not selftest["ok"]:
                problems.append("gate self-test: a damaged copy or a wrong input passed a gate that had to fail")
    except Exception as exc:                          # noqa: BLE001 - record any failure, then report it
        traceback.print_exc()
        problems.append(f"internal error: {G.scrub(repr(exc))}")
    finally:
        shutil.rmtree(temp, ignore_errors=True)

    output = None
    if not problems:
        final = out / EXE_NAME
        if args.keep_builds:
            shutil.copyfile(builds["a"]["exe"], final)
        else:
            os.replace(builds["a"]["exe"], final)
            builds["b"]["exe"].unlink()
            for label in LABELS:
                (out / f"build-{label}").rmdir()
        final_sha = G.sha256_file(final)
        if final_sha != hashes["a"]:
            problems.append("the output file changed after the gates ran; it was deleted")
            final.unlink()
        else:
            output = {"exe": G.rel(final), "size": final.stat().st_size, "sha256": final_sha, "PatchHash": final_sha,
                      "pe_checksum": result["facts"]["pe_checksum"]["new"],
                      "pyz_entries": result["facts"]["pyz_entries"]}
    ok = not problems

    record = {
        "format": 1,
        "record": f"KO {RELEASE} exe build (ko-240-release/tools/build_exe_ko240.py)",
        "release": RELEASE,
        "purpose": args.purpose,
        "built_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "paths": "relative to WORK, the folder that holds ko-240-release",
        "ok": ok,
        "problems": problems,
        "duration_seconds": round(time.monotonic() - started, 1),
        "commit": {"repo": G.rel(repo), "sha": commit, "subject": subject, "repo_head_at_build": head,
                   "base": base, "src_export": exports.get("a"), "base_src_export": exports.get("base"),
                   "export_method": "git ls-tree + git cat-file --batch: the committed blobs, each checked against "
                                    "its object id; the commit exported twice, the base once (never the working "
                                    "tree)"},
        "inputs": {"official_exe": {"path": G.rel(official_path), "size": len(official),
                                    "sha256": G.sha256_bytes(official), "required_sha256": G.OFFICIAL_SHA256}},
        "tools": {
            "python": python_info(),
            "git": G.git_version(),
            "rebuild_exe_l10n": {**tool_record, "sha256": tool_sha, "pinned_sha256": pin["sha256"],
                                 "matches_pin": tool_sha == pin["sha256"],
                                 "pin_source": {key: pin[key] for key in ("allowlist", "allowlist_sha256", "rule",
                                                                          "origin", "from", "git")},
                                 "ran": "a byte copy of the checked bytes in the build's temp folder"},
            "build_exe_ko240": file_info(Path(__file__).resolve()),
            "exe_gates_ko240": file_info(Path(G.__file__).resolve()),
        },
        "builds": [{"label": label, "folder": G.rel(out / f"build-{label}"), "command": builds[label]["command"],
                    "exit": builds[label]["returncode"], "seconds": builds[label]["seconds"],
                    "sha256": hashes.get(label), "log": G.rel(builds[label]["log"]),
                    "exe_kept": (out / f"build-{label}" / EXE_NAME).is_file(),
                    "tool_summary": summaries.get(label)} for label in LABELS if label in builds],
        "reproducible": bool(hashes) and hashes.get("a") == hashes.get("b"),
        "sets": None if result is None else {"exe": result["facts"].get("src"), "git": result["facts"].get("git"),
                                             "base_vs_official": result["facts"].get("base_vs_official")},
        "gates": None if result is None else result["gates"],
        "gate_facts": None if result is None else {key: value for key, value in result["facts"].items()
                                                   if key not in ("src", "git", "base_vs_official")},
        "gate_self_test": selftest,
        "output": output,
    }
    try:
        G.write_json_checked(out / RECORD_NAME, record)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print()
    if result is not None:
        print(G.format_gates(result))
    for case in (selftest or {}).get("cases", []):
        print(f"[self-test] {'ok  ' if case['ok'] else 'FAIL'} {case['case']}: must fail {case['must_fail']}, "
              f"failed {case['failed']}")
    print()
    for problem in problems:
        print(f"PROBLEM: {problem}")
    if output:
        print(f"output   {output['exe']}  {output['size']:,} bytes")
        print(f"PatchHash {output['sha256']}")
    print(f"record   {G.rel(out / RECORD_NAME)}")
    print("BUILD_OK" if ok else "BUILD_FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
