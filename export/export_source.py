"""Export the publishable AGPL source set of the Korean patch v2.4.0-ko and its deterministic source zip (task E2).

Plan section E (the AGPL bullet) and overlay-240's reports/source_release_todo.md.  The tool reads its inputs and
writes into --out only: it never publishes, pushes, commits or tags anything, and it never starts an exe.

What goes into the tree is decided file by file by export/allowlist.json:
  * include rules map files of an origin (a git commit, or a folder) into the tree; the first include rule of an
    origin that matches a file takes it;
  * exclude rules name what is left out, each with its reason, and always win over an include rule; "rest" rules
    close the secondary origins (upstream, Global, the KO repository), of which only named files are taken;
  * a file of a primary origin (overlay-240, l10n-240, ko-240-release) that no rule names stops the export, so that
    no new file is ever published or dropped without a decision.
Git origins are read from commit objects (git ls-tree and git cat-file, each blob checked against its id), never
from a working tree.  The release folder has no commit yet: it is read from its working tree unless --release-ref
names a commit.  Four files are generated: SOURCE_MANIFEST.json (size, SHA-256 and origin of every other file),
SOURCE_TREE.md (origins, layout, rebuild steps, exclusions), KO_MODIFICATIONS.diff (git diff of src against the
base) and l10n/data/nanoka/MANIFEST.json (URL, size and SHA-256 of the excluded nanoka copies of the pack work).

Gates, on every run (exit 1 when one fails; the zip is then deleted, the tree and the report stay for diagnosis):
  classify  every file of a primary origin has exactly one fate; destinations are unique and safe on Windows
  required  every required file is there, and no file of a rule marked release_required (the translation memory)
            was left out, by its condition, by an exclude rule or for want of a file (--purpose rehearsal lists
            missing release-folder files and the files a release_required rule left out as pending)
  pinned    the files with a recorded SHA-256 (LICENSE, rebuild_exe_l10n.py, frozen_tree.py, the guide images) have it
  types     text files hold no NUL byte; binaries only as PNG/BMP/ICO in their folders; no forbidden path
  docs      the release documents and payload texts (the allowlist's unfinished_docs rules) hold no unfilled
            {{...}} placeholder, no TODO box and no internal SYNC/REFRESH note, and the notice files no value still
            marked '확인 필요' (a marker with "files" applies to those tree paths only; --purpose rehearsal lists them
            as pending)
  tool      the export_source.py and allowlist.json that ran are export/export_source.py and export/allowlist.json
            of the exported tree; enforced with --release-ref, a working-tree export only reports a difference
  src       src/ is the overlay commit's src tree byte for byte: git's tree id, recomputed from the written files
  exe       (--exe) every src module of the exe's PYZ is a file of src/, and every src module file is in the PYZ;
            with tools/build_exe_ko240.py's build_record.json beside the exe, its output SHA-256 is the exe's, its
            commit and src tree are the exported ones (the names alone say nothing about the code) and the build
            scripts it ran are the tree's; --purpose release needs that record, of a passed release build
  installer (--installer-record) tools/build_installer_ko240.py's build_record.json reports a passed build (a
            release build for --purpose release), every payload file it lists is the tree file the allowlist maps
            it to, the --exe or a pinned file, its build and installer scripts are the tree's, and its exe was built
            from the exported overlay commit
  personal  overlay-240's tests/test_personal_data.py --scan over the whole output folder exits 0, and a direct
            search over every output file (PNG text chunks included), every tree path and the report finds no
            Windows account or profile name of this machine (derived at run time, never written down), no e-mail
            address, no home path and no absolute drive path outside the allowlist's documented exceptions; once
            the report is written, the scanner runs once more over the whole output folder, the report included
  kit       (--kit or NTE_KO_KIT) no tree file is byte-identical to a file of the KO 2.3.1 kit
  zip       a second, independent pass gives the same zip bytes; fixed time stamp, order and permissions; every
            entry equals the written tree file
  manifest  every tree file is listed with its size and SHA-256, and each origin still holds those bytes

usage (base CPython 3.11.15, isolated):
  <WORK>\\python\\cpython-3.11.15-windows-x86_64-none\\python.exe -I -B <WORK>\\ko-240-release\\export\\export_source.py
      --out DIR [--purpose release|rehearsal] [--overlay-commit REV] [--l10n-commit REV] [--release-dir DIR]
      [--release-ref REV] [--exe EXE] [--installer-record JSON] [--kit DIR] [--date YYYY-MM-DDTHH:MM:SS]
      [--work DIR] [--replace]
  --out             output folder: missing or empty, or holding only this tool's earlier output (with --replace);
                    inside the release folder only under export/out or build
  --purpose         release (default): every required file must be there, nothing release_required left out, the
                    release documents must be final, and --exe, --kit (or NTE_KO_KIT), --release-ref and
                    --installer-record must be given, the exe and the installer from passed release builds (checked
                    before anything is written; exit 2 otherwise); rehearsal: missing release-folder files, left-out
                    release_required files and unfinished documents are listed as pending, the other inputs are
                    optional, every other gate still applies
  --overlay-commit  default HEAD of WORK\\overlay-240;  --l10n-commit  default HEAD of WORK\\l10n-240
  --release-dir     default WORK\\ko-240-release;  --release-ref  read the release folder from this commit instead
                    (then the tool and allowlist that run must be the commit's export/export_source.py and
                    export/allowlist.json)
  --exe             a rebuilt NTE_Drive_Calc.exe whose PYZ must match src/ (read as bytes, never started)
  --installer-record  the build_record.json of tools/build_installer_ko240.py whose installer payload must be this
                    tree's files (only the record is read; no installer is opened or started)
  --kit             the KO 2.3.1 translation kit folder (default: the NTE_KO_KIT environment variable); read-only
  --date            time stamp of every zip entry (default: the allowlist's default_date)
  --work            the folder that holds the repositories (default: two levels above this file)
DIR afterwards: NTE_Drive_Calc_2.4.0_KO_source\\ (the tree), NTE_Drive_Calc_2.4.0_KO_source.zip (when every gate
passed), manifest.json (every file with size, SHA-256 and origin; the zip's size, SHA-256 and file list) and
export_report.json (inputs, counts, exclusions, gate results).  Their paths are relative to WORK; this machine's
names are never written, only counted.
exit status: 0 every gate passed, 1 a gate failed, 2 usage or environment error.
Stdlib only.
"""
from __future__ import annotations

import argparse
import bisect
import collections
import datetime as dt
import hashlib
import io
import json
import marshal
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_WORK = HERE.parents[1]                      # export -> ko-240-release -> WORK
DEFAULT_ALLOWLIST = HERE / "allowlist.json"
TOOL_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()   # the bytes of this tool as it was started
TOOL = "export/export_source.py"
ALLOWLIST_IN_TREE = "export/allowlist.json"
SCANNER = "tests/test_personal_data.py"             # overlay-240's scanner, as exported from the overlay commit
MANIFEST_NAME = "SOURCE_MANIFEST.json"
TREE_DOC_NAME = "SOURCE_TREE.md"
DIFF_NAME = "KO_MODIFICATIONS.diff"
NANOKA_MANIFEST = "l10n/data/nanoka/MANIFEST.json"
NANOKA_DIR = "data/nanoka/1.5.4/"                   # in l10n-240
NANOKA_URL = "https://static.nanoka.cc/nte/1.5.4/"
GENERATED = (MANIFEST_NAME, TREE_DOC_NAME, DIFF_NAME, NANOKA_MANIFEST)
PACK_REBUILD_INPUTS = ("l10n/packs/ko-KR.candidate.json",          # what tools/assemble_ko.py starts from, besides
                       *(f"l10n/work/ko_chunk_{n}.done.json" for n in range(1, 7)))      # the published data files
DOCS_TOOL = "tools/stamp_docs_ko240.py"
OUT_MANIFEST = "manifest.json"
OUT_REPORT = "export_report.json"
ZIP_ATTR = 0o644 << 16                              # as NTE-Drive-Calc-Global's make_source_zip_g231.py
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
COOKIE_MAGIC = b"MEI\x0c\x0b\x0a\x0b\x0e"           # PyInstaller CArchive cookie
EXIT_OK, EXIT_GATE, EXIT_USAGE = 0, 1, 2
GENERIC_NAMES = {"user", "users", "admin", "administrator", "public", "default", "guest", "owner", "home",
                 "all users", "default user", "defaultuser0", "wdagutilityaccount", "desktop.ini", "temp"}
WINDOWS_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


class UsageError(Exception):
    """Bad arguments, a missing input or a broken environment (exit 2)."""


# ---------------------------------------------------------------------------------------------------------------
# small helpers

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_blob_id(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def git_tree_id(files: dict[str, str]) -> str:
    """git's tree id of a tree of regular files (mode 100644): {posix path: blob id} -> tree id."""
    root: dict = {}
    for path, oid in files.items():
        node = root
        *folders, name = path.split("/")
        for folder in folders:
            node = node.setdefault(folder, {})
        node[name] = oid

    def tree(node: dict) -> bytes:
        items = []
        for name, value in node.items():
            if isinstance(value, dict):
                items.append(((name + "/").encode("utf-8"), b"40000 " + name.encode("utf-8") + b"\0" + tree(value)))
            else:
                items.append((name.encode("utf-8"), b"100644 " + name.encode("utf-8") + b"\0" + bytes.fromhex(value)))
        body = b"".join(entry for _key, entry in sorted(items))
        return hashlib.sha1(b"tree %d\0" % len(body) + body).digest()

    return tree(root).hex()


def dump_json(data: object, indent: int = 1) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=indent) + "\n").encode("utf-8")


def short_name(path: Path) -> str:
    """The 8.3 short form of the last part of ``path`` (Windows), or ''."""
    if os.name != "nt":
        return ""
    try:
        import ctypes

        buffer = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.kernel32.GetShortPathNameW(str(path), buffer, 1024):
            return Path(buffer.value).name
    except (OSError, AttributeError, ValueError):
        pass
    return ""


def personal_names() -> list[str]:
    """This machine's Windows account name and profile names (each profile folder beside the home folder, the home
    folder's 8.3 short name), when specific enough to search for.  Read at run time; never written anywhere."""
    found = {os.environ.get(var) or "" for var in ("USERNAME", "USER", "LOGNAME")}
    homes = {Path.home()}
    if os.environ.get("USERPROFILE"):
        homes.add(Path(os.environ["USERPROFILE"]))
    for home in homes:
        found.add(home.name)
        found.add(short_name(home))
        if home.parent.name.lower() in {"users", "home"}:          # the profiles folder
            try:
                found.update(child.name for child in home.parent.iterdir() if child.is_dir())
            except OSError:
                pass
    return sorted(name for name in found if len(name) >= 4 and name.lower() not in GENERIC_NAMES)


class Redactor:
    """Replaces WORK, the home folder, the temp folder and this machine's names in text meant for reports."""

    def __init__(self, work: Path, names: list[str]):
        roots = []
        for path, label in ((work, "<WORK>"), (Path.home(), "<HOME>"), (Path(os.environ.get("TEMP") or "."), "<TEMP>")):
            for variant in {str(path), os.path.realpath(path)}:
                if len(variant) > 3:
                    roots.append((variant, label))
        roots.sort(key=lambda item: -len(item[0]))
        self.patterns = [(re.compile(r"[\\/]+".join(re.escape(part) for part in re.split(r"[\\/]+", text) if part),
                                     re.I), label) for text, label in roots]
        self.names = re.compile("|".join(map(re.escape, names)), re.I) if names else None

    def __call__(self, text: str) -> str:
        for pattern, label in self.patterns:
            text = pattern.sub(label, text)
        return self.names.sub("<name>", text) if self.names else text


def rel(path: Path | str, work: Path) -> str:
    """A path for reports: relative to WORK with forward slashes, never absolute."""
    real = Path(os.path.realpath(path))
    try:
        return real.relative_to(Path(os.path.realpath(work))).as_posix() or "."
    except ValueError:
        return "<outside WORK>/" + real.name


# ---------------------------------------------------------------------------------------------------------------
# globs: '**' any number of folders, '*' and '?' inside one name, '{a,b}' alternatives

def expand_braces(pattern: str) -> list[str]:
    match = re.search(r"\{([^{}]*)\}", pattern)
    if not match:
        return [pattern]
    head, tail = pattern[:match.start()], pattern[match.end():]
    return [result for alternative in match.group(1).split(",") for result in expand_braces(head + alternative + tail)]


def glob_regex(pattern: str) -> str:
    out, i = [], 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:[^/]+/)*")
            i += 3
        elif pattern.startswith("/**", i) and i + 3 == len(pattern):
            out.append("(?:/.*)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return "".join(out)


class Glob:
    def __init__(self, patterns):
        self.patterns = tuple(patterns)
        alternatives = [glob_regex(p) for pattern in self.patterns for p in expand_braces(pattern)]
        self.regex = re.compile("(?:%s)\\Z" % "|".join(alternatives)) if alternatives else None

    def __call__(self, path: str) -> bool:
        return bool(self.regex and self.regex.match(path))


def is_literal(pattern: str) -> bool:
    return not any(char in pattern for char in "*?{[")


# ---------------------------------------------------------------------------------------------------------------
# allowlist

@dataclass
class IncludeRule:
    id: str
    origin: str
    source: str
    dest: str
    patterns: tuple
    single: bool
    required: bool
    condition: str | None
    pins: object
    title: str
    why: str
    if_not_clean: str = ""
    release_required: bool = False     # a release export fails when a file of this rule is left out
    glob: Glob | None = None

    def tree_path(self, path: str) -> str | None:
        """The tree path of an origin path, or None when this rule does not take it."""
        if self.single:
            return self.dest if path == self.source else None
        if self.source:
            if not path.startswith(self.source + "/"):
                return None
            rest = path[len(self.source) + 1:]
        else:
            rest = path
        if not self.glob(rest):
            return None
        return f"{self.dest}/{rest}" if self.dest else rest

    def inner(self, path: str) -> str:
        """The origin path relative to the rule's folder ('' for a single-file rule)."""
        if self.single:
            return ""
        return path[len(self.source) + 1:] if self.source else path

    def pin(self, path: str) -> str | None:
        if isinstance(self.pins, str):
            return self.pins
        if isinstance(self.pins, dict):
            return self.pins.get(self.inner(path))
        return None

    def wanted(self) -> list[tuple[str, bool, str]]:
        """What the rule asks for: (pattern, literal, origin path or pattern as reported) per pattern."""
        if self.single:
            return [(self.source, True, self.source)]
        return [(pattern, is_literal(pattern), f"{self.source}/{pattern}".lstrip("/")) for pattern in self.patterns]

    def covers(self, pattern: str, literal: bool, paths) -> bool:
        """Whether one of the origin ``paths`` is the file (or a file) the rule's ``pattern`` asks for."""
        if self.single:
            return self.source in paths
        if literal:
            return (f"{self.source}/{pattern}" if self.source else pattern) in paths
        glob = Glob([pattern])
        return any(glob(self.inner(path)) for path in paths)


@dataclass
class ExcludeRule:
    id: str
    origin: str
    patterns: tuple
    rest: bool
    title: str
    why: str
    glob: Glob | None = None

    def applies(self, origin: str) -> bool:
        return self.origin in ("*", origin)


@dataclass
class PathException:
    id: str
    files: Glob
    regex: re.Pattern
    why: str


@dataclass
class DocMarker:
    id: str
    regex: re.Pattern
    what: str
    files: Glob | None = None          # the tree paths it applies to (None: every release document)

    def applies(self, tree_path: str) -> bool:
        return self.files is None or self.files(tree_path)


class Allowlist:
    def __init__(self, path: Path):
        try:
            self.raw = path.read_bytes()
            data = json.loads(self.raw)
        except (OSError, ValueError) as exc:
            raise UsageError(f"allowlist {path.name} unreadable: {type(exc).__name__}") from exc
        if not isinstance(data, dict) or data.get("format") != 2:
            raise UsageError("allowlist format 2 expected")
        try:
            self._load(path, data)
        except (KeyError, TypeError, AttributeError, ValueError, re.error) as exc:
            raise UsageError(f"allowlist {path.name} malformed: {type(exc).__name__} {exc}") from exc

    def _load(self, path: Path, data: dict) -> None:
        self.path = path
        self.name = data["name"]
        self.release = data["release"]
        self.default_date = data["default_date"]
        self.upstream = data["upstream"]
        self.origins = data["origins"]
        self.includes: list[IncludeRule] = []
        self.excludes: list[ExcludeRule] = []
        ids = set()
        for item in data["include"]:
            single = "match" not in item
            if not isinstance(item.get("release_required", False), bool):
                raise ValueError(f"rule {item['id']}: release_required must be true or false")
            rule = IncludeRule(item["id"], item["origin"], item["from"], item["to"], tuple(item.get("match", ())),
                               single, bool(item.get("required")), item.get("condition"), item.get("sha256"),
                               item.get("title", ""), item["why"], item.get("if_not_clean", ""),
                               item.get("release_required", False))
            rule.glob = None if single else Glob(rule.patterns)
            self.includes.append(rule)
            ids.add(rule.id)
        for item in data["exclude"]:
            rule = ExcludeRule(item["id"], item["origin"], tuple(item.get("match", ())), bool(item.get("rest")),
                               item.get("title", ""), item["why"])
            rule.glob = Glob(rule.patterns)
            self.excludes.append(rule)
            ids.add(rule.id)
        if len(ids) != len(self.includes) + len(self.excludes):
            raise UsageError("allowlist rule ids are not unique")
        for rule in [*self.includes, *self.excludes]:
            if rule.origin != "*" and rule.origin not in self.origins:
                raise UsageError(f"allowlist rule {rule.id}: unknown origin {rule.origin}")
            if isinstance(rule, IncludeRule) and rule.condition not in (None, "clean"):
                raise UsageError(f"allowlist rule {rule.id}: unknown condition")
        self.text_suffixes = set(data["file_types"]["text_suffixes"])
        self.text_names = set(data["file_types"]["text_names"])
        self.binary = {suffix: tuple(prefixes) for suffix, prefixes in data["file_types"]["binary"].items()}
        self.forbidden = [(Glob(item["match"]), item["why"]) for item in data["forbidden_paths"]]
        self.path_exceptions = [PathException(item["id"], Glob(item["files"]), re.compile(item["regex"]), item["why"])
                                for item in data["absolute_path_exceptions"]]
        self.kit_allowed = [(Glob(item["match"]), item["why"]) for item in data.get("kit_identical_allowed", [])]
        unfinished = data["unfinished_docs"]                 # the documents a release export must have final
        self.doc_rules = tuple(unfinished["rules"])
        self.doc_markers = []
        for item in unfinished["markers"]:
            files = item.get("files")
            if files is not None and (not isinstance(files, list) or not files
                                      or not all(isinstance(pattern, str) and pattern for pattern in files)):
                raise ValueError(f"unfinished_docs marker {item['id']}: files must be a list of tree path patterns")
            self.doc_markers.append(DocMarker(item["id"], re.compile(item["regex"]), item["what"],
                                              None if files is None else Glob(files)))
        unknown = sorted(set(self.doc_rules) - {rule.id for rule in self.includes})
        if unknown or not self.doc_markers or len({marker.id for marker in self.doc_markers}) != len(self.doc_markers):
            raise UsageError(f"allowlist unfinished_docs: unknown rules {unknown}, no markers or a marker id twice")
        records = data.get("build_records", {})              # what the exe and installer build records must say
        self.exe_record_tools = dict(records.get("exe", {}).get("tools", {}))
        self.installer = records.get("installer")
        if self.installer is not None:
            for key in ("payload", "payload_exe", "payload_pinned", "tools"):
                if key not in self.installer:
                    raise UsageError(f"allowlist build_records.installer: no {key}")
            for name, item in self.installer["payload_pinned"].items():
                if not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) or not item.get("why"):
                    raise UsageError(f"allowlist build_records.installer.payload_pinned {name}: sha256 and why needed")

    def sha256(self) -> str:
        return sha256(self.raw)


# ---------------------------------------------------------------------------------------------------------------
# origins

def run_git(repo: Path, *args: str, data: bytes | None = None, codes: tuple = (0,)) -> bytes:
    command = ["git", "-C", str(repo), "-c", "core.quotepath=false", "-c", "core.autocrlf=false", *args]
    try:
        result = subprocess.run(command, input=data, capture_output=True, timeout=1800)
    except (OSError, subprocess.SubprocessError) as exc:
        raise UsageError(f"git could not run: {type(exc).__name__}") from exc
    if result.returncode not in codes:
        raise UsageError(f"git {args[0]} failed in {repo.name} (exit {result.returncode})")
    return result.stdout


def read_blobs(repo: Path, oids: list[str]) -> dict[str, bytes]:
    """{blob id: bytes} in one git cat-file --batch call; every blob is checked against its id."""
    unique = sorted(set(oids))
    if not unique:
        return {}
    output = run_git(repo, "cat-file", "--batch", data="".join(oid + "\n" for oid in unique).encode("ascii"))
    blobs, position = {}, 0
    for oid in unique:
        end = output.index(b"\n", position)
        header = output[position:end].split()
        position = end + 1
        if len(header) != 3 or header[1] != b"blob":
            raise UsageError(f"{repo.name}: object {oid[:12]} is not a blob")
        size = int(header[2])
        data = output[position:position + size]
        position += size + 1
        if git_blob_id(data) != oid:
            raise UsageError(f"{repo.name}: blob {oid[:12]} does not match its id")
        blobs[oid] = data
    return blobs


@dataclass
class OriginFile:
    path: str
    kind: str          # file | link | submodule | other
    oid: str = ""      # git blob id (git origins)


class GitOrigin:
    def __init__(self, oid: str, folder: str, root: Path, ref: str, role: str, what: str):
        self.id, self.folder, self.root, self.ref, self.role, self.what = oid, folder, root, ref, role, what
        if not root.is_dir():
            raise UsageError(f"origin {oid}: folder {folder} is missing")
        self.commit = run_git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").decode("ascii").strip()
        self.subject = run_git(root, "log", "-1", "--format=%s", self.commit).decode("utf-8", "replace").strip()
        self._files: dict[str, OriginFile] | None = None

    kind = "git"

    def files(self) -> dict[str, OriginFile]:
        if self._files is None:
            files = {}
            for entry in run_git(self.root, "ls-tree", "-r", "-z", "--full-tree", self.commit).split(b"\0"):
                if not entry:
                    continue
                meta, raw_path = entry.split(b"\t", 1)
                mode, kind, oid = meta.decode("ascii").split()
                path = raw_path.decode("utf-8")
                sort = {"100644": "file", "100755": "file", "120000": "link"}.get(mode, "submodule" if kind == "commit"
                                                                                  else "other")
                files[path] = OriginFile(path, sort, oid)
            self._files = files
        return self._files

    def read(self, paths: list[str]) -> dict[str, bytes]:
        files = self.files()
        blobs = read_blobs(self.root, [files[path].oid for path in paths])
        return {path: blobs[files[path].oid] for path in paths}

    def record(self, path: str) -> dict:
        return {"repo": self.folder, "commit": self.commit, "path": path}

    def describe(self) -> dict:
        return {"kind": "git", "folder": self.folder, "commit": self.commit}

    def head(self) -> str:
        return run_git(self.root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}", codes=(0, 1)).decode().strip()

    def dirty(self) -> list[str]:
        """``git status --porcelain`` lines of the working tree (not exported; for the report only)."""
        output = run_git(self.root, "status", "--porcelain=v1", "-z", "--untracked-files=normal")
        return [entry.decode("utf-8", "replace") for entry in output.split(b"\0") if len(entry) > 3]


class FolderOrigin:
    kind = "folder"

    def __init__(self, oid: str, folder: str, root: Path, role: str, what: str, prune: list[Path] = (),
                 not_read: list[str] = ()):
        self.id, self.folder, self.root, self.role, self.what = oid, folder, root, role, what
        if not root.is_dir():
            raise UsageError(f"origin {oid}: folder {folder} is missing")
        self.prune = {os.path.normcase(os.path.realpath(path)) for path in prune}
        self.not_read = set(not_read)              # output folders, relative to the root
        self.commit = None
        self.skipped: list[str] = []

    def files(self) -> dict[str, OriginFile]:
        files: dict[str, OriginFile] = {}
        skipped: list[str] = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            keep = []
            for name in sorted(dirnames):
                full = os.path.join(dirpath, name)
                relative = os.path.relpath(full, self.root).replace(os.sep, "/")
                if name == ".git":
                    skipped.append(f"{relative}/ (repository metadata, not read)")
                elif relative in self.not_read:
                    skipped.append(f"{relative}/ (output folder, not read)")
                elif os.path.normcase(os.path.realpath(full)) in self.prune:
                    skipped.append(f"{relative}/ (this run's output folder, not read)")
                elif os.path.islink(full) or (hasattr(os.path, "isjunction") and os.path.isjunction(full)):
                    files[relative] = OriginFile(relative, "link")
                else:
                    keep.append(name)
            dirnames[:] = keep
            for name in sorted(filenames):
                full = os.path.join(dirpath, name)
                relative = os.path.relpath(full, self.root).replace(os.sep, "/")
                if name == ".git":
                    skipped.append(f"{relative} (repository metadata, not read)")
                    continue
                files[relative] = OriginFile(relative, "link" if os.path.islink(full) else "file")
        self.skipped = skipped
        return files

    def read(self, paths: list[str]) -> dict[str, bytes]:
        return {path: self.root.joinpath(*path.split("/")).read_bytes() for path in paths}

    def record(self, path: str) -> dict:
        return {"repo": self.folder, "commit": None, "path": path}

    def describe(self) -> dict:
        return {"kind": "folder", "folder": self.folder, "commit": None}


# ---------------------------------------------------------------------------------------------------------------
# personal-data search

HOME_PATH = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+(?!<)", re.I)            # as tests/test_personal_data.py
SHORT_NAME = re.compile(r"(?<![\w\\])[A-Za-z]:[\\/]+[A-Z0-9]{1,6}~\d")       # as tests/test_personal_data.py
MAIL = re.compile(r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}")                         # as tests/test_personal_data.py
POSIX_HOME = re.compile(r"(?<![\w.~-])/(?:cygdrive/|mnt/)?[A-Za-z]/Users/(?!<)|(?<![\w.~-])/(?:home|Users)/(?![<{$%])"
                        r"[A-Za-z0-9._-]+")
DRIVE_PATH = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]:(?:\\\\|\\|/)")
SEPARATORS = re.compile(r"[\\/]+")


class Lines:
    """Line numbers of offsets in a text (newline table built on first use)."""

    def __init__(self, text: str):
        self.text, self.table = text, None

    def __call__(self, offset: int) -> int:
        if self.table is None:
            self.table = [match.start() for match in re.finditer("\n", self.text)]
        return bisect.bisect_left(self.table, offset) + 1


@dataclass
class Scan:
    findings: list = field(default_factory=list)      # "path:line: kind" (never the matched text)
    allowed: dict = field(default_factory=lambda: collections.defaultdict(list))  # exception id -> ["path:line"]
    text_files: int = 0
    binary_files: int = 0
    png_chunks: int = 0

    def merge(self, other: "Scan") -> None:
        self.findings += other.findings
        for key, places in other.allowed.items():
            self.allowed[key] += places
        self.text_files += other.text_files
        self.binary_files += other.binary_files
        self.png_chunks += other.png_chunks


def scan_text(label: str, text: str, names: list[str], exceptions: list[PathException], tree_path: str | None = None,
              line_base: int = 0) -> Scan:
    """The direct search over one text: home paths, 8.3 short names, e-mail addresses, this machine's names and
    absolute drive paths (an allowlist exception lets a documented generic one through)."""
    scan = Scan()
    lines = Lines(text)
    tree_path = label if tree_path is None else tree_path
    claimed = set()
    for kind, pattern in (("home path", HOME_PATH), ("8.3 short name", SHORT_NAME), ("home path (posix)", POSIX_HOME)):
        for match in pattern.finditer(text):
            claimed.add(match.start())
            scan.findings.append(f"{label}:{line_base + lines(match.start())}: {kind}")
    for match in MAIL.finditer(text):
        scan.findings.append(f"{label}:{line_base + lines(match.start())}: e-mail")
    if names:
        for match in re.finditer("|".join(map(re.escape, names)), text, re.I):
            scan.findings.append(f"{label}:{line_base + lines(match.start())}: user or profile name")
    for match in DRIVE_PATH.finditer(text):
        if match.start() in claimed:
            continue
        end = text.find("\n", match.start())
        window = text[match.start():(end if end >= 0 else len(text))][:240]
        normal = SEPARATORS.sub("\\\\", window)
        line = line_base + lines(match.start())
        hit = next((item for item in exceptions if item.files(tree_path) and item.regex.match(normal)), None)
        if hit:
            scan.allowed[hit.id].append(f"{label}:{line}")
        else:
            scan.findings.append(f"{label}:{line}: absolute drive path")
    return scan


def png_text_chunks(data: bytes) -> tuple[list[tuple[str, str]], list[str]]:
    """The text of a PNG's tEXt, zTXt, iTXt and eXIf chunks: ([(chunk label, text)], [problems])."""
    texts, problems = [], []
    position, index = len(PNG_MAGIC), 0
    while position + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[position:position + 8])
        body = data[position + 8:position + 8 + length]
        label = f"{kind.decode('latin-1')}#{index}"
        try:
            if kind == b"tEXt":
                key, _, value = body.partition(b"\0")
                texts.append((label, key.decode("latin-1") + "=" + value.decode("latin-1")))
            elif kind == b"zTXt":
                key, _, rest = body.partition(b"\0")
                texts.append((label, key.decode("latin-1") + "=" + zlib.decompress(rest[1:]).decode("latin-1")))
            elif kind == b"iTXt":
                key, _, rest = body.partition(b"\0")
                compressed, rest = rest[0], rest[2:]
                _language, _, rest = rest.partition(b"\0")
                translated, _, value = rest.partition(b"\0")
                value = zlib.decompress(value) if compressed else value
                texts.append((label, key.decode("latin-1") + "=" + translated.decode("utf-8", "replace") + "="
                              + value.decode("utf-8", "replace")))
            elif kind == b"eXIf":
                texts.append((label, body.decode("latin-1")))
        except (zlib.error, IndexError, ValueError):
            problems.append(f"{label}: unreadable text chunk")
        index += 1
        position += 12 + length
        if kind == b"IEND":
            break
    return texts, problems


def scan_binary(label: str, data: bytes, names: list[str], exceptions: list[PathException], tree_path: str,
                whole_text: bool) -> Scan:
    """A binary file: the full search over its PNG text chunks; its raw bytes (as latin-1 and as UTF-16) for this
    machine's names and home paths (``whole_text`` False, e.g. a zip, searches the names only)."""
    scan = Scan(binary_files=1)
    if data.startswith(PNG_MAGIC):
        texts, problems = png_text_chunks(data)
        scan.png_chunks += len(texts)
        for chunk, text in texts:
            part = scan_text(f"{label}[{chunk}]", text, names, exceptions, tree_path)
            scan.findings += part.findings
            for key, places in part.allowed.items():
                scan.allowed[key] += places
        scan.findings += [f"{label}[{problem}]: unreadable PNG text" for problem in problems]
    views = [data.decode("latin-1"), data.decode("utf-16-le", "replace"), data[1:].decode("utf-16-le", "replace")]
    for view in views:
        if names:
            for _match in re.finditer("|".join(map(re.escape, names)), view, re.I):
                scan.findings.append(f"{label}:0: user or profile name (binary)")
        if whole_text:
            for kind, pattern in (("home path", HOME_PATH), ("home path (posix)", POSIX_HOME)):
                for _match in pattern.finditer(view):
                    scan.findings.append(f"{label}:0: {kind} (binary)")
    return scan


def scan_bytes(label: str, data: bytes, names: list[str], exceptions: list[PathException],
               tree_path: str | None = None) -> Scan:
    tree_path = label if tree_path is None else tree_path
    if b"\0" in data:
        return scan_binary(label, data, names, exceptions, tree_path, whole_text=not label.endswith(".zip"))
    scan = scan_text(label, data.decode("utf-8", errors="replace"), names, exceptions, tree_path)
    scan.text_files = 1
    return scan


def scan_paths(paths: list[str], names: list[str]) -> list[str]:
    """Tree paths themselves: no name, e-mail address or drive in a file or folder name."""
    found = []
    pattern = re.compile("|".join(map(re.escape, names)), re.I) if names else None
    for path in paths:
        if pattern and pattern.search(path):
            found.append(f"{path}: user or profile name in the path")
        if MAIL.search(path):
            found.append(f"{path}: e-mail address in the path")
        if DRIVE_PATH.search(path):
            found.append(f"{path}: drive in the path")
    return found


# ---------------------------------------------------------------------------------------------------------------
# collection: one pass over every origin

@dataclass
class Collected:
    files: dict = field(default_factory=dict)        # tree path -> bytes
    origin: dict = field(default_factory=dict)       # tree path -> origin record
    rule: dict = field(default_factory=dict)         # tree path -> rule id
    source: dict = field(default_factory=dict)       # tree path -> (origin id, origin path)
    excluded: dict = field(default_factory=lambda: collections.defaultdict(list))   # rule id -> ["origin:path"]
    shadowed: list = field(default_factory=list)
    shadowed_by: dict = field(default_factory=lambda: collections.defaultdict(list))  # include id -> [(path, exclude)]
    left_out: list = field(default_factory=list)     # files a release_required rule lost (see check_release_required)
    unclassified: list = field(default_factory=list)
    special: list = field(default_factory=list)
    clashes: list = field(default_factory=list)
    unsafe: list = field(default_factory=list)
    conditional: list = field(default_factory=list)
    missing: list = field(default_factory=list)
    pins: list = field(default_factory=list)
    listed: dict = field(default_factory=dict)       # origin id -> files listed
    skipped: dict = field(default_factory=dict)      # origin id -> folders not read
    src_changes: dict = field(default_factory=dict)


@dataclass
class Ctx:
    work: Path
    allow: Allowlist
    origins: dict
    names: list
    purpose: str
    base: str
    redact: Redactor


def unsafe_reason(path: str) -> str | None:
    if not path or path.startswith("/") or "\\" in path or ":" in path:
        return "not a relative POSIX path"
    for part in path.split("/"):
        if part in ("", ".", ".."):
            return "empty, '.' or '..' part"
        if any(char in part for char in '<>"|?*') or any(ord(char) < 32 for char in part):
            return "a character Windows does not allow"
        if part != part.rstrip(". "):
            return "a name ending in a dot or a space"
        if part.split(".")[0].lower() in WINDOWS_RESERVED:
            return "a reserved Windows name"
    return None


def classify(ctx: Ctx, col: Collected) -> list[tuple[IncludeRule, str, str, str]]:
    """Every file of every origin gets one fate; returns the chosen (rule, origin id, origin path, tree path)."""
    chosen = []
    for origin_id, origin in ctx.origins.items():
        files = origin.files()
        col.listed[origin_id] = len(files)
        if isinstance(origin, FolderOrigin) and origin.skipped:
            col.skipped[origin_id] = list(origin.skipped)
        includes = [rule for rule in ctx.allow.includes if rule.origin == origin_id]
        excludes = [rule for rule in ctx.allow.excludes if rule.applies(origin_id) and not rule.rest]
        rest = next((rule for rule in ctx.allow.excludes if rule.applies(origin_id) and rule.rest), None)
        for path in sorted(files):
            strong = next((rule for rule in excludes if rule.glob(path)), None)
            include, dest = None, None
            for rule in includes:
                dest = rule.tree_path(path)
                if dest is not None:
                    include = rule
                    break
            if strong:
                col.excluded[strong.id].append(f"{origin_id}:{path}")
                if include:
                    col.shadowed.append(f"{origin_id}:{path} (include {include.id}, exclude {strong.id})")
                    col.shadowed_by[include.id].append((path, strong.id))
            elif include:
                if files[path].kind != "file":
                    col.special.append(f"{origin_id}:{path} ({files[path].kind})")
                else:
                    chosen.append((include, origin_id, path, dest))
            elif rest:
                col.excluded[rest.id].append(f"{origin_id}:{path}")
            else:
                col.unclassified.append(f"{origin_id}:{path}")
    return chosen


def collect(ctx: Ctx) -> Collected:
    """One complete, independent pass: classify, read, apply conditions and pins, generate."""
    for origin in ctx.origins.values():
        if isinstance(origin, GitOrigin):
            origin._files = None                  # list every commit again
    col = Collected()
    chosen = classify(ctx, col)
    by_origin = collections.defaultdict(list)
    for item in chosen:
        by_origin[item[1]].append(item)
    seen_lower: dict[str, str] = {}
    for origin_id, items in by_origin.items():
        origin = ctx.origins[origin_id]
        data = origin.read([path for _rule, _oid, path, _dest in items])
        for rule, _oid, path, dest in items:
            content = data[path]
            if rule.condition == "clean":
                scan = scan_bytes(dest, content, ctx.names, ctx.allow.path_exceptions)
                kinds = collections.Counter(finding.rsplit(": ", 1)[1] for finding in scan.findings)
                col.conditional.append({"rule": rule.id, "file": f"{origin_id}:{path}",
                                        "decision": "excluded" if kinds else "included", "findings": dict(kinds)})
                if kinds:
                    col.excluded[rule.id].append(f"{origin_id}:{path}")
                    continue
            reason = unsafe_reason(dest)
            if reason:
                col.unsafe.append(f"{dest}: {reason}")
                continue
            if dest in col.files or dest.lower() in seen_lower:
                col.clashes.append(f"{dest}: {col.rule.get(dest) or seen_lower.get(dest.lower())} and {rule.id}")
                continue
            pin = rule.pin(path)
            if pin and sha256(content) != pin:
                col.pins.append(f"{dest}: sha256 differs from the recorded {pin[:12]}...")
            seen_lower[dest.lower()] = rule.id
            col.files[dest] = content
            col.origin[dest] = origin.record(path)
            col.rule[dest] = rule.id
            col.source[dest] = (origin_id, path)
    check_required(ctx, col)
    check_release_required(ctx, col)
    generate(ctx, col)
    return col


def taken_paths(col: Collected) -> dict[str, set]:
    """rule id -> the origin paths it put into the tree."""
    taken = collections.defaultdict(set)
    for dest, rule_id in col.rule.items():
        if dest in col.source:
            taken[rule_id].add(col.source[dest][1])
    return taken


def check_required(ctx: Ctx, col: Collected) -> None:
    taken = taken_paths(col)
    for rule in ctx.allow.includes:
        if not rule.required:
            continue
        for pattern, literal, shown in rule.wanted():
            if not rule.covers(pattern, literal, taken[rule.id]):
                col.missing.append({"rule": rule.id, "origin": rule.origin, "file": shown})


def check_release_required(ctx: Ctx, col: Collected) -> None:
    """ER2-01: a rule marked release_required (the translation memory) may lose no file in a release: not one that its
    condition left out, not one that an exclude rule took, and no pattern may go without a file (for a rule that is
    also required, check_required already lists that).  gate_required fails a release on each and lists them as
    pending in a rehearsal."""
    taken = taken_paths(col)
    for rule in ctx.allow.includes:
        if not rule.release_required:
            continue
        lost = []
        for decision in col.conditional:
            if decision["rule"] == rule.id and decision["decision"] == "excluded":
                found = ", ".join(f"{kind} {count}" for kind, count in sorted(decision["findings"].items()))
                lost.append((decision["file"].split(":", 1)[1],
                             f"left out by its condition '{rule.condition}' (found: {found})"))
        for path, exclude_id in col.shadowed_by.get(rule.id, ()):
            lost.append((path, f"left out by the exclude rule {exclude_id}"))
        col.left_out += [{"rule": rule.id, "origin": rule.origin, "file": path, "reason": reason}
                         for path, reason in sorted(lost)]
        if rule.required:
            continue
        lost_paths = {path for path, _reason in lost}
        for pattern, literal, shown in rule.wanted():
            if not rule.covers(pattern, literal, taken[rule.id]) and not rule.covers(pattern, literal, lost_paths):
                col.left_out.append({"rule": rule.id, "origin": rule.origin, "file": shown,
                                     "reason": "no such file in the origin"})


# ---------------------------------------------------------------------------------------------------------------
# generated files

def generate(ctx: Ctx, col: Collected) -> None:
    for name in GENERATED:
        if name in col.files:
            col.clashes.append(f"{name}: an origin file and the generated file")
    overlay = ctx.origins["overlay-240"]
    diff, changes = src_diff(ctx, overlay)
    col.src_changes = changes
    put(col, DIFF_NAME, diff, {"repo": "generated", "commit": None, "path": None, "by": TOOL,
                                 "from": {"repo": overlay.folder, "base": ctx.base, "commit": overlay.commit,
                                          "command": "git diff --no-renames <base> <commit> -- src"}})
    l10n = ctx.origins["l10n-240"]
    nanoka = nanoka_manifest(l10n)
    if nanoka is not None:
        put(col, NANOKA_MANIFEST, nanoka, {"repo": "generated", "commit": None, "path": None, "by": TOOL,
                                           "from": {"repo": l10n.folder, "commit": l10n.commit,
                                                    "path": NANOKA_DIR.rstrip("/")}})
    put(col, TREE_DOC_NAME, tree_doc(ctx, col), {"repo": "generated", "commit": None, "path": None, "by": TOOL,
                                                 "from": {"allowlist": "export/allowlist.json"}})
    put(col, MANIFEST_NAME, source_manifest(ctx, col), {"repo": "generated", "commit": None, "path": None, "by": TOOL,
                                                        "from": {"files": "every other file of this tree"}})


def put(col: Collected, name: str, data: bytes, origin: dict) -> None:
    col.files[name] = data
    col.origin[name] = origin
    col.rule[name] = "generated"


def src_diff(ctx: Ctx, overlay: GitOrigin) -> tuple[bytes, dict]:
    base = run_git(overlay.root, "rev-parse", "--verify", "--quiet", f"{ctx.base}^{{commit}}").decode("ascii").strip()
    status = run_git(overlay.root, "diff", "--name-status", "--no-renames", "-z", base, overlay.commit, "--", "src")
    parts = [part.decode("utf-8") for part in status.split(b"\0") if part]
    pairs = list(zip(parts[0::2], parts[1::2]))
    counts = collections.Counter(code[0] for code, _path in pairs)
    options = ("-c", "diff.noprefix=false", "-c", "diff.mnemonicPrefix=false", "-c", "diff.relative=false",
               "-c", "diff.renames=false", "-c", "color.diff=never", "-c", "diff.suppressBlankEmpty=false")
    body = run_git(overlay.root, *options, "diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames",
                   "--diff-algorithm=myers", "--indent-heuristic", "--unified=3", "--full-index",
                   "--src-prefix=a/", "--dst-prefix=b/", base, overlay.commit, "--", "src")
    up = ctx.allow.upstream
    header = (f"Korean patch {ctx.allow.release}: the changes to the src tree of NTE Drive Calc {up['tag']} "
              f"({up['repository']}, tag {up['tag']} = {up['commit']}).\n"
              f"Base: the upstream src modules the official {up['tag']} exe froze (tools/frozen_tree.py); "
              f"{counts.get('M', 0)} modified, {counts.get('A', 0)} added, {counts.get('D', 0)} deleted.\n"
              f"git diff --no-renames <base> <overlay commit {overlay.commit[:7]}> -- src\n\n")
    changes = {"base": base, "commit": overlay.commit, "modified": counts.get("M", 0), "added": counts.get("A", 0),
               "deleted": counts.get("D", 0), "other": sum(n for code, n in counts.items() if code not in "MAD"),
               "files": [f"{code} {path}" for code, path in pairs]}
    return header.encode("utf-8") + body, changes


def nanoka_manifest(l10n: GitOrigin) -> bytes | None:
    files = l10n.files()
    saved = sorted(path for path in files if path.startswith(NANOKA_DIR))
    if not saved:
        return None
    data = l10n.read(saved)
    entries = {path[len(NANOKA_DIR):]: {"bytes": len(data[path]), "sha256": sha256(data[path]),
                                        "url": NANOKA_URL + path[len(NANOKA_DIR):]} for path in saved}
    derived = sorted(path for path in files if path.startswith("data/nanoka/") and not path.startswith(NANOKA_DIR))
    notes = {path[len("data/nanoka/"):]: ("tools/nanoka_names.py output: the official zh -> ko name pairs it extracts "
                                          "from the files above" if path.endswith("names_zh_ko.json") else
                                          "another file of the saved nanoka folder") for path in derived}
    document = {
        "commit": l10n.commit,
        "files": entries,
        "not_included": notes,
        "purpose": ("the nanoka 1.5.4 JSON files that l10n/tools (nanoka_names.py, build_glossary.py) and "
                    "tools/gen_game_ko.py read from l10n-240/data/nanoka/1.5.4; third-party data with unknown "
                    "redistribution terms, so not published: fetch each from its url and check its bytes and sha256 "
                    "(those of the copies saved in the l10n-240 commit named here)"),
        "source": "https://nte.nanoka.cc/ data host https://static.nanoka.cc/nte/1.5.4/ (JSON only)",
    }
    return (json.dumps(document, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8")


def tree_doc(ctx: Ctx, col: Collected) -> bytes:
    allow, up = ctx.allow, ctx.allow.upstream
    changes = col.src_changes
    folders = [origin.folder for origin in ctx.origins.values() if origin.commit is None]
    sources = "fixed commits of the repositories below" + (
        f" and from the files of {' and '.join(folders)} as they were at the export (no commit)" if folders else "")
    notice = next((name for name in ("NOTICE", "NOTICE.md", "NOTICE.txt") if name in col.files), None)
    lines = [
        f"# NTE Drive Calc {up['tag']} Korean patch {allow.release}: source tree",
        "",
        f"The Corresponding Source of the Korean patch {allow.release} for NTE Drive Calc {up['tag']} "
        f"({up['repository']}, tag `{up['tag']}` = commit `{up['commit']}`), licensed under the GNU AGPL-3.0 "
        f"(`LICENSE`{f'; notices in `{notice}`' if notice else ''}).",
        "",
        f"Exported by `{TOOL}` with `export/allowlist.json` from {sources}. No repository history is included. "
        f"`{MANIFEST_NAME}` lists the size, SHA-256 and origin of every other file of this tree.",
        "",
        "## Origins",
        "",
        "| Origin | Commit | What |",
        "|---|---|---|",
    ]
    for origin_id, origin in ctx.origins.items():
        state = f"`{origin.commit}`" if origin.commit else "files as exported (no commit)"
        lines.append(f"| {origin.folder} | {state} | {origin.what} |")
    counts = collections.Counter(col.rule.values())
    lines += ["", "## Layout", "", "| Path | Files | Origin | What |", "|---|---:|---|---|"]
    for rule in allow.includes:
        if not counts.get(rule.id):
            continue
        where = f"`{rule.dest}`" if rule.single else f"`{rule.dest + '/' if rule.dest else './'}`"
        if not rule.single and rule.patterns != ("**",):
            where += " " + ", ".join(f"`{pattern}`" for pattern in rule.patterns)
        lines.append(f"| {where} | {counts[rule.id]} | {ctx.origins[rule.origin].folder} | {rule.title} |")
    build_tools = sorted(dest for dest, rule_id in col.rule.items()
                         if rule_id in ("release-tools", "release-tool-helpers") and dest.endswith(".py"))
    build_note = (" The release builds and their checks are " + ", ".join(f"`{dest}`" for dest in build_tools)
                  + " (they export src from a commit of the overlay repository; see their usage)."
                  if build_tools else "")
    if "tools/frozen_tree.py" in col.files:
        build_note += (" `tools/frozen_tree.py` made the base of `src/` from upstream's tree: only the src modules the "
                       "official exe froze.")
    tm_note = ("" if "l10n/data/tm.json" in col.files else
               "; the translation memory itself is not in this tree, see Not included")
    pack_steps = ("`l10n/tools/build_packs.py` fills a candidate pack from the translation memory and the glossary, "
                  "`l10n/tools/assemble_ko.py` assembles the pack from the signed-off candidate, the six translator "
                  "outputs and the fix records, and `apply_review_fixes.py`, `apply_alignment_fixes.py` and "
                  "`apply_awakening_fixes.py` then apply the later fix records")
    if all(path in col.files for path in PACK_REBUILD_INPUTS):
        pack_rebuild = f"{pack_steps}; with the signed-off candidate and the translator outputs here, they rebuild it"
    else:
        pack_rebuild = (f"How it was made: {pack_steps}. The signed-off candidate and the translator outputs are not "
                        "in this tree (see Not included), so the published tools check and edit the pack but do not "
                        "rebuild it from scratch")
    docs_step = ([f"5. **The release documents.** `{DOCS_TOOL}` fills the release date and the hashes from the exe "
                  "and installer build records into the documents and the payload texts and writes the GitHub release "
                  "text. It works on the release folder's layout (`docs/README.md` and the other documents, which this "
                  "tree keeps at its top); its tests are in `tests/docs`."] if DOCS_TOOL in col.files else [])
    lines += [
        f"| `{DIFF_NAME}` | 1 | generated | the changes to upstream's src: {changes.get('modified', 0)} modified, "
        f"{changes.get('added', 0)} added, {changes.get('deleted', 0)} deleted (git diff against the base) |",
        f"| `{NANOKA_MANIFEST}` | 1 | generated | URL, size and SHA-256 of the nanoka copies of the pack work, which "
        "are not published |",
        f"| `{TREE_DOC_NAME}` | 1 | generated | this file |",
        f"| `{MANIFEST_NAME}` | 1 | generated | size, SHA-256 and origin of every other file |",
        "",
        "## Rebuilding",
        "",
        f"1. **The exe.** Take `NTE_Drive_Calc.exe` (SHA-256 `{up['official_exe']['sha256']}`) from the official "
        f"installer `{up['official_installer']['name']}` (SHA-256 `{up['official_installer']['sha256']}`), then run "
        "with CPython 3.11, the version the exe embeds:",
        "",
        "   ```",
        "   python -I -B tools/rebuild_exe_l10n.py <official NTE_Drive_Calc.exe> src <new NTE_Drive_Calc.exe> --list-added",
        "   ```",
        "",
        f"   It recompiles the {changes.get('modified', 0)} modified upstream modules, adds the "
        f"{changes.get('added', 0)} new ones and copies every other part of the exe unchanged, with a new PE "
        f"checksum.{build_note}",
        "2. **The installer.** `installer/setup_240.iss`, compiled with Inno Setup 6.7.3 (Korean.isl) by "
        "`tools/build_installer_ko240.py`, which passes the payload folder and the hashes as /D definitions (the "
        "script's header lists them); the payload texts are in `docs/payload` and the Korean guide images in "
        "`assets/guide_ko`.",
        "3. **The language pack.** `l10n/packs/ko-KR.json` is the pack itself and is edited directly; "
        f"`l10n/tools/validate_pack.py` and `l10n/tools/lint_pack.py` check it. {pack_rebuild} (see each tool's "
        "usage; they read upstream 2.4.0's base catalog from `official240/app/_internal/assets/locales/zh-CN.json` "
        f"beside `l10n/`{tm_note}).",
        "4. **The game data.** `tools/gen_game_ko.py` regenerates `src/i18n_data_ko.py`, `src/i18n_desc.py` and "
        "`data/game_ko/provenance.json` and `todo.json`. It also needs `data/game_ko/sweep_240.json` "
        "(`tools/sweep_game_db.py`, from upstream 2.4.0's databases), the nanoka files listed in "
        f"`data/nanoka-cache/MANIFEST.json` and `{NANOKA_MANIFEST}`, the glossary and the pack in `l10n/`, and the "
        "Global 2.3.7 and KO 2.3.1 sources; its usage describes the folder layout (`--work`).",
        *docs_step,
        "",
        "## Not included",
        "",
        "Every rule of `export/allowlist.json` that leaves files out (file counts are in each export's report, not "
        "here, so that this file depends only on the exported inputs):",
        "",
    ]
    for rule in allow.excludes:
        if rule.rest:
            what = f"every other file of {ctx.origins[rule.origin].folder}"
        else:
            where = "in every origin" if rule.origin == "*" else f"of {ctx.origins[rule.origin].folder}"
            what = ", ".join(f"`{pattern}`" for pattern in rule.patterns) + " " + where
        lines.append(f"- **{rule.title}** ({what}): {rule.why}")
    for origin_id, origin in ctx.origins.items():
        spec = allow.origins[origin_id]
        if isinstance(origin, FolderOrigin) and spec.get("not_read"):
            folders = ", ".join(f"`{folder}/`" for folder in spec["not_read"])
            lines.append(f"- **output folders** ({folders} of {origin.folder}, not read): {spec.get('not_read_why', '')}")
    for decision in col.conditional:
        if decision["decision"] == "excluded":
            rule = next(item for item in allow.includes if item.id == decision["rule"])
            found = ", ".join(f"{kind} {count}" for kind, count in sorted(decision["findings"].items()))
            lines.append(f"- **{rule.title}** (`{decision['file'].split(':', 1)[1]}` of "
                         f"{ctx.origins[rule.origin].folder}): {rule.if_not_clean} Found: {found}.")
    lines.append("- **the KO 2.3.1 translation kit**: the maintainer's private working folder, which the l10n tools read "
                 "only from --kit or NTE_KO_KIT; no file of it is part of this tree.")
    return ("\n".join(lines) + "\n").encode("utf-8")


def source_manifest(ctx: Ctx, col: Collected) -> bytes:
    entries = [{"path": path, "size": len(col.files[path]), "sha256": sha256(col.files[path]),
                "origin": col.origin[path]} for path in sorted(col.files) if path != MANIFEST_NAME]
    document = {
        "format": 1,
        "name": ctx.allow.name,
        "release": ctx.allow.release,
        "generated_by": TOOL,
        "note": ("every file of this tree except this one, with its size in bytes, SHA-256 and origin: the "
                 "repository or folder (named as in the maintainer's work folder), the commit (none for the release "
                 "folder's files as exported, and for generated files) and the path there. Repository histories are "
                 "never published; the commits are recorded to identify the exported state."),
        "upstream": {key: ctx.allow.upstream[key] for key in ("repository", "tag", "commit")},
        "origins": {origin_id: origin.describe() for origin_id, origin in ctx.origins.items()},
        "files_count": len(entries),
        "bytes": sum(entry["size"] for entry in entries),
        "files": entries,
    }
    return dump_json(document)


# ---------------------------------------------------------------------------------------------------------------
# tree and zip

def write_tree(root: Path, files: dict[str, bytes]) -> None:
    root.mkdir(parents=True)
    for name in sorted(files):
        target = root.joinpath(*name.split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "wb") as stream:
            stream.write(files[name])


def read_tree(root: Path) -> dict[str, bytes]:
    files = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            full = Path(dirpath) / name
            files[full.relative_to(root).as_posix()] = full.read_bytes()
    return files


def build_zip(top: str, files: dict[str, bytes], stamp: tuple) -> bytes:
    """The deterministic zip: entries sorted by name under one top folder, one fixed time stamp, permissions 0644,
    deflate level 9, no folder entries, no comment (as make_source_zip_g231.py)."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(f"{top}/{name}", date_time=stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = ZIP_ATTR
            info.create_system = 0
            archive.writestr(info, files[name], compresslevel=9)
    return buffer.getvalue()


def parse_date(text: str) -> tuple:
    try:
        stamp = dt.datetime.fromisoformat(text)
    except ValueError as exc:
        raise UsageError("--date must be YYYY-MM-DDTHH:MM:SS") from exc
    if stamp.tzinfo is not None or not 1980 <= stamp.year <= 2107 or stamp.second % 2:
        raise UsageError("--date: local time without zone, 1980..2107, even seconds (zip time stamps)")
    return stamp.timetuple()[:6]


# ---------------------------------------------------------------------------------------------------------------
# PyInstaller archive (read as bytes; nothing from the exe is ever run)

def pyz_src_names(exe: bytes) -> dict[str, int]:
    """{src module name: PYZ type code} (0 module, 1 package, 3 namespace) from the exe's PYZ table of contents."""
    cookie = exe.rfind(COOKIE_MAGIC)
    if cookie < 0 or cookie + 88 > len(exe):
        raise ValueError("no PyInstaller archive")
    _magic, package_length, toc_offset, toc_length, _pyver, _pylib = struct.unpack("!8sIIii64s", exe[cookie:cookie + 88])
    start = cookie + 88 - package_length
    toc = exe[start + toc_offset:start + toc_offset + toc_length]
    position, pyz = 0, None
    while position + 18 <= len(toc):
        length, offset, compressed_length, _length, compressed, kind = struct.unpack("!IIIIBc", toc[position:position + 18])
        if length < 18:
            raise ValueError("broken CArchive table of contents")
        if kind == b"z":
            payload = exe[start + offset:start + offset + compressed_length]
            pyz = zlib.decompress(payload) if compressed else payload
            break
        position += length
    if pyz is None or pyz[:4] != b"PYZ\0":
        raise ValueError("no PYZ archive in the exe")
    table = marshal.loads(pyz[struct.unpack("!I", pyz[8:12])[0]:])
    items = table.items() if isinstance(table, dict) else table
    return {name: int(entry[0]) for name, entry in items if name == "src" or name.startswith("src.")}


# ---------------------------------------------------------------------------------------------------------------
# gates

def gate_classify(col: Collected) -> dict:
    ok = not (col.unclassified or col.special or col.clashes or col.unsafe)
    return {"ok": ok, "unclassified": col.unclassified, "links_or_submodules": col.special,
            "destination_clashes": col.clashes, "unsafe_paths": col.unsafe,
            "excluded_although_an_include_rule_matched": col.shadowed}


def gate_required(col: Collected, purpose: str) -> dict:
    """Every required file is there and no release_required rule lost a file.  A rehearsal lists the missing files of
    the release folder (not committed yet) and the files a release_required rule left out as pending."""
    rehearsal = purpose == "rehearsal"
    pending = [item for item in col.missing if rehearsal and item["origin"] == "ko-240-release"]
    missing = [item for item in col.missing if item not in pending]
    left_out = [] if rehearsal else list(col.left_out)
    pending += list(col.left_out) if rehearsal else []
    return {"ok": not (missing or left_out), "missing": missing, "left_out": left_out, "pending": pending}


def gate_pinned(col: Collected, allow: Allowlist) -> dict:
    pinned = sorted(dest for dest, rule_id in col.rule.items()
                    if any(rule.id == rule_id and rule.pin(col.source[dest][1]) for rule in allow.includes))
    return {"ok": not col.pins, "checked": pinned, "mismatches": col.pins}


def gate_types(files: dict[str, bytes], allow: Allowlist) -> dict:
    text = binary = 0
    not_allowed, with_nul, not_utf8, forbidden = [], [], [], []
    for path, data in sorted(files.items()):
        name = path.rsplit("/", 1)[-1]
        suffix = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if suffix in allow.text_suffixes or name in allow.text_names:
            text += 1
            if b"\0" in data:
                with_nul.append(path)
            else:
                try:
                    data.decode("utf-8")
                except UnicodeDecodeError:
                    not_utf8.append(path)
        elif suffix in allow.binary and path.startswith(allow.binary[suffix]):
            binary += 1
            if suffix == ".png" and not data.startswith(PNG_MAGIC):
                not_allowed.append(f"{path} (not a PNG file)")
        else:
            not_allowed.append(path)
        for pattern, why in allow.forbidden:
            if pattern(path):
                forbidden.append(f"{path} ({why})")
    return {"ok": not (not_allowed or with_nul or forbidden), "text_files": text, "binary_files": binary,
            "not_allowed": not_allowed, "text_with_nul": with_nul, "forbidden": forbidden,
            "warning_not_utf8": not_utf8}


def gate_docs(col: Collected, allow: Allowlist, purpose: str) -> dict:
    """The release documents go into the tag and the zip as exported: no file of the allowlist's unfinished_docs rules
    may hold one of its markers (an unfilled {{...}} placeholder, a TODO box, an internal SYNC/REFRESH note; in the
    notice files also a value still marked '확인 필요').  A marker with "files" applies to those tree paths only.  The
    whole text is searched, so that a note whose keyword sits on the line after its '<!--' is found too.  A
    rehearsal lists the unfinished files as pending instead of failing."""
    entries, places, checked = [], [], 0
    for dest in sorted(col.files):
        rule_id = col.rule.get(dest)
        if rule_id not in allow.doc_rules:
            continue
        checked += 1
        text = col.files[dest].decode("utf-8", "replace")
        lines = Lines(text)
        counts, found = collections.Counter(), []
        for marker in allow.doc_markers:
            if not marker.applies(dest):
                continue
            for match in marker.regex.finditer(text):
                counts[marker.id] += 1
                shown = " ".join(match.group(0).split())[:60]
                found.append((match.start(), f"{dest}:{lines(match.start())}: {marker.id} {shown}"))
        places += [place for _start, place in sorted(found)]
        if counts:
            origin_id, path = col.source[dest]
            entries.append({"rule": rule_id, "origin": origin_id, "file": path, "tree_path": dest,
                            "unfinished": dict(sorted(counts.items()))})
    rehearsal = purpose == "rehearsal"
    return {"ok": rehearsal or not entries, "files_checked": checked,
            "markers": {marker.id: marker.what + (f" (in {', '.join(marker.files.patterns)} only)" if marker.files
                                                  else "") for marker in allow.doc_markers},
            "unfinished": [] if rehearsal else entries, "pending": entries if rehearsal else [],
            "places": places[:200], "places_count": len(places)}


def gate_src(disk: dict[str, bytes], overlay: GitOrigin) -> dict:
    expected = {path: item for path, item in overlay.files().items() if path.startswith("src/")}
    actual = {path: git_blob_id(data) for path, data in disk.items() if path.startswith("src/")}
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    differ = sorted(path for path in set(expected) & set(actual) if expected[path].oid != actual[path])
    modes = sorted(path for path, item in expected.items() if item.kind != "file")
    tree = run_git(overlay.root, "rev-parse", "--verify", "--quiet", f"{overlay.commit}:src").decode("ascii").strip()
    computed = git_tree_id({path[len("src/"):]: oid for path, oid in actual.items()})
    return {"ok": not (missing or extra or differ or modes) and computed == tree, "files": len(actual),
            "bytes": sum(len(data) for path, data in disk.items() if path.startswith("src/")),
            "commit": overlay.commit, "git_tree": tree, "computed_tree": computed,
            "missing": missing[:50], "extra": extra[:50], "different": differ[:50], "not_regular": modes}


def gate_tool(disk: dict[str, bytes], allow: Allowlist, enforced: bool) -> dict:
    """ER2-03: the export_source.py and the allowlist.json that ran are export/export_source.py and
    export/allowlist.json of the exported tree, so that the published tool and allowlist are the ones that made this
    tree and its zip.  Enforced with --release-ref (the release folder read from a commit, as for every release); an
    export of the working tree only reports a difference."""
    ran = ((TOOL, "export_source.py", TOOL_SHA256), (ALLOWLIST_IN_TREE, "allowlist.json", allow.sha256()))
    checked, problems = [], []
    for tree_path, what, digest in ran:
        if tree_path not in disk:
            problems.append(f"{tree_path} is not in the tree, so the {what} that ran is not the published one")
        elif sha256(disk[tree_path]) != digest:
            problems.append(f"the {what} that ran (sha256 {digest[:12]}...) is not the tree's {tree_path} (sha256 "
                            f"{sha256(disk[tree_path])[:12]}...)")
        else:
            checked.append(f"the {what} that ran = {tree_path}")
    return {"ok": not (enforced and problems), "enforced": enforced, "tool_sha256": TOOL_SHA256,
            "allowlist_sha256": allow.sha256(), "checked": checked, "problems": problems if enforced else [],
            "not_enforced": [] if enforced else problems,
            "note": ("--release-ref: the tool and the allowlist that ran must be the exported commit's" if enforced else
                     "no --release-ref: the release folder was read from its working tree, so a difference is only "
                     "reported")}


def gate_exe(exe: Path, disk: dict[str, bytes], work: Path, commit: str | None = None,
             src_tree: str | None = None, purpose: str = "rehearsal", tools: dict | None = None) -> dict:
    data = exe.read_bytes()
    result = {"exe": rel(exe, work), "size": len(data), "sha256": sha256(data)}
    try:
        names = pyz_src_names(data)
    except (ValueError, struct.error, zlib.error, EOFError, TypeError) as exc:
        return {**result, "ok": False, "error": f"unreadable archive: {exc}"}
    modules = {path for path in disk if path.startswith("src/") and path.endswith(".py")}
    folders = {path.rsplit("/", 1)[0] for path in disk if path.startswith("src/")}
    folders |= {"/".join(folder.split("/")[:depth]) for folder in list(folders) for depth in range(1, folder.count("/") + 1)}
    expected, missing, odd = set(), [], []
    for name, code in sorted(names.items()):
        base = name.replace(".", "/")
        if code == 0:
            path = base + ".py"
        elif code == 1:
            path = base + "/__init__.py"
        elif code == 3:
            if base not in folders:
                missing.append(name)
            continue
        else:
            odd.append(f"{name} (type {code})")
            continue
        expected.add(path)
        if path not in modules:
            missing.append(name)
    not_in_pyz = sorted(modules - expected)
    counts = collections.Counter(names.values())
    record = build_record_check(exe, result["sha256"], commit, src_tree, purpose, tools, disk)
    return {**result, "ok": not (missing or not_in_pyz or odd) and record["ok"], "pyz_src_names": len(names),
            "modules": counts.get(0, 0), "packages": counts.get(1, 0), "namespace": counts.get(3, 0),
            "src_module_files": len(modules), "missing_in_src": missing[:50], "missing_in_src_count": len(missing),
            "not_in_pyz": not_in_pyz[:50], "not_in_pyz_count": len(not_in_pyz), "unexpected_types": odd,
            "build_record": record}


def build_record_check(exe: Path, digest: str, commit: str | None, src_tree: str | None,
                       purpose: str = "rehearsal", tools: dict | None = None, disk: dict | None = None) -> dict:
    """The module names above say nothing about the code: when tools/build_exe_ko240.py's build_record.json lies
    beside the exe, its output SHA-256 must be the exe's, its commit and src tree those of this export, and the
    scripts it records having run (``tools``: record key -> tree path) the tree's.  --purpose release needs the
    record, of a passed release build."""
    path = exe.parent / "build_record.json"
    if not path.is_file():
        if purpose == "release":
            return {"ok": False, "present": False, "error": "no build_record.json beside the exe: a release export "
                    "needs the record of its release build (tools/build_exe_ko240.py --purpose release)"}
        return {"ok": True, "present": False, "note": "no build_record.json beside the exe: the commit it was built "
                "from is not checked here (only its module names)"}
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        built, output = record["commit"], record["output"]
        found = {"commit": built["sha"], "src_tree": (built.get("src_export") or {}).get("src_tree"),
                 "exe_sha256": output["sha256"], "record_ok": record.get("ok"), "purpose": record.get("purpose")}
        recorded_tools = record.get("tools") or {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return {"ok": False, "present": True, "error": f"build_record.json unreadable: {type(exc).__name__}"}
    problems = []
    if found["exe_sha256"] != digest:
        problems.append("the record's output SHA-256 is not the exe's")
    if commit and found["commit"] != commit:
        problems.append(f"built from {str(found['commit'])[:12]}, not from the exported overlay commit {commit[:12]}")
    if src_tree and found["src_tree"] not in (None, src_tree):
        problems.append("the record's src tree is not the exported src tree")
    if found["record_ok"] is not True:
        problems.append("the record does not report a successful build")
    if purpose == "release" and found["purpose"] != "release":
        problems.append("the record is not of a release build (tools/build_exe_ko240.py --purpose release)")
    tools_checked = check_recorded_tools(recorded_tools, tools or {}, disk or {}, problems)
    return {"ok": not problems, "present": True, **found, "tools_checked": tools_checked, "problems": problems}


def check_recorded_tools(recorded: dict, wanted: dict, disk: dict[str, bytes], problems: list) -> list[str]:
    """A build record's ``tools`` ({key: {"sha256": ...}}) against the tree files ``wanted`` maps the keys to."""
    checked = []
    for key, tree_path in sorted(wanted.items()):
        entry = recorded.get(key) if isinstance(recorded, dict) else None
        digest = entry.get("sha256") if isinstance(entry, dict) else None
        if tree_path not in disk:
            problems.append(f"{tree_path} (the script the record names as {key}) is not in the tree")
        elif not digest:
            problems.append(f"the record names no SHA-256 for {key} ({tree_path})")
        elif digest != sha256(disk[tree_path]):
            problems.append(f"the record's {key} is not the tree's {tree_path} (another version of the script ran)")
        else:
            checked.append(f"{key} = {tree_path}")
    return checked


def gate_installer(path: Path, disk: dict[str, bytes], allow: Allowlist, purpose: str, exe_digest: str | None,
                   commit: str, work: Path) -> dict:
    """tools/build_installer_ko240.py's build_record.json (only the record is read): the installer was built from this
    tree.  Every payload file it lists is the tree file the allowlist maps it to, the --exe, or a file pinned by its
    SHA-256 (the marker, upstream's icon); a file the allowlist does not name fails.  The build and installer scripts
    it ran are the tree's, and its exe was built from the exported overlay commit."""
    spec = allow.installer
    result = {"record": rel(path, work)}
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        listed, twice = {}, []
        for item in record["payload"]["files"]:
            (twice if item["name"] in listed else []).append(item["name"])
            listed[item["name"]] = item
        recorded_tools = record.get("tools") or {}
        built = ((record.get("inputs") or {}).get("exe") or {}).get("build_record") or {}
        variants = [item for item in record.get("variants") or [] if isinstance(item, dict)]
        built_commit = built.get("commit") if isinstance(built, dict) else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return {**result, "ok": False, "error": f"build_record.json unreadable: {type(exc).__name__}"}
    problems, checked, pinned = [f"payload {name} is listed twice" for name in twice], [], []
    if record.get("ok") is not True:
        problems.append("the record does not report a successful build")
    if purpose == "release" and record.get("purpose") != "release":
        problems.append("the record is not of a release build (tools/build_installer_ko240.py --purpose release)")
    if record.get("release") != allow.release:
        problems.append(f"the record is of release {str(record.get('release'))[:40]}, not {allow.release}")
    for name, item in sorted(listed.items()):
        digest = item.get("sha256") if isinstance(item, dict) else None
        if name in spec["payload"]:
            tree_path = spec["payload"][name]
            if tree_path not in disk:
                problems.append(f"payload {name}: {tree_path} is not in the tree")
            elif digest != sha256(disk[tree_path]):
                problems.append(f"payload {name} is not the tree's {tree_path}")
            else:
                checked.append(f"{name} = {tree_path}")
        elif name == spec["payload_exe"]:
            if exe_digest is None:
                pinned.append(f"{name}: not compared (no --exe)")
            elif digest != exe_digest:
                problems.append(f"payload {name} is not the --exe")
            else:
                checked.append(f"{name} = --exe")
        elif name in spec["payload_pinned"]:
            if digest != spec["payload_pinned"][name]["sha256"]:
                problems.append(f"payload {name} is not the pinned file ({spec['payload_pinned'][name]['why']})")
            else:
                pinned.append(f"{name} = pinned {digest[:12]}")
        else:
            problems.append(f"payload {name}: export/allowlist.json does not account for it")
    absent = sorted({*spec["payload"], spec["payload_exe"], *spec["payload_pinned"]} - set(listed))
    problems += [f"the record's payload has no {name}" for name in absent]
    tools_checked = check_recorded_tools(recorded_tools, spec["tools"], disk, problems)
    if built_commit is None:
        note = "the record does not name the overlay commit its exe was built from"
        (problems if purpose == "release" else pinned).append(note)
    elif built_commit != commit:
        problems.append(f"the installer's exe was built from {str(built_commit)[:12]}, not from the exported overlay "
                        f"commit {commit[:12]}")
    setup = next((item for item in variants if item.get("label") == "release"), None)
    return {**result, "ok": not problems, "purpose": record.get("purpose"), "built_utc": record.get("built_utc"),
            "payload_checked": checked, "payload_other": pinned, "tools_checked": tools_checked,
            "exe_commit": built_commit, "problems": problems,
            "setup": ({key: setup.get(key) for key in ("output", "size", "sha256")} if setup else None),
            "setup_note": "the release installer as the record lists it, before any signing (not checked)"}


def gate_zip(zip_path: Path, zip_a: bytes, zip_b: bytes, disk: dict[str, bytes], col_b: Collected, top: str,
             stamp: tuple) -> dict:
    problems = []
    if zip_path.read_bytes() != zip_a:
        problems.append("the written zip differs from the built bytes")
    differences = []
    if zip_a != zip_b:
        names = set(disk) | set(col_b.files)
        differences = sorted(name for name in names if disk.get(name) != col_b.files.get(name))
        problems.append(f"the second pass gave other zip bytes ({len(differences)} entries differ: an input changed "
                        "during the export, or the export is not deterministic)")
    with zipfile.ZipFile(io.BytesIO(zip_a)) as archive:
        if archive.testzip() is not None:
            problems.append("zip CRC check failed")
        infos = archive.infolist()
        names = [info.filename for info in infos]
        if names != sorted(names) or len(set(names)) != len(names):
            problems.append("entries not sorted or not unique")
        expected = {f"{top}/{name}" for name in disk}
        if set(names) != expected:
            problems.append(f"entries differ from the tree: {len(set(names) ^ expected)}")
        for info in infos:
            if (info.date_time != stamp or info.external_attr != ZIP_ATTR or info.create_system != 0
                    or info.compress_type != zipfile.ZIP_DEFLATED or info.is_dir()):
                problems.append(f"entry attributes: {info.filename}")
                break
        for info in infos:
            if archive.read(info) != disk.get(info.filename[len(top) + 1:]):
                problems.append(f"entry differs from the tree file: {info.filename}")
                break
        comment = archive.comment
    if comment:
        problems.append("zip comment present")
    return {"ok": not problems, "deterministic": zip_a == zip_b, "size": len(zip_a), "sha256": sha256(zip_a),
            "entries": len(names), "date_time": "%04d-%02d-%02dT%02d:%02d:%02d" % stamp,
            "permissions": "0644", "compression": "deflate level 9", "problems": problems,
            "entries_differing_between_passes": differences[:50]}


def gate_manifest(manifest: dict, disk: dict[str, bytes], ctx: Ctx) -> dict:
    listed = {entry["path"]: entry for entry in manifest["files"]}
    missing = sorted(set(disk) - set(listed))
    extra = sorted(set(listed) - set(disk))
    wrong = sorted(path for path, entry in listed.items() if path in disk
                   and (entry["size"] != len(disk[path]) or entry["sha256"] != sha256(disk[path])))
    unverified, changed = [], []
    by_origin = collections.defaultdict(list)
    for path, entry in listed.items():
        origin = entry["origin"]
        if origin.get("repo") == "generated":
            continue
        origin_id = next((key for key, item in ctx.origins.items() if item.folder == origin["repo"]), None)
        if origin_id is None:
            unverified.append(path)
            continue
        by_origin[origin_id].append((path, origin["path"], entry["sha256"]))
    for origin_id, items in by_origin.items():
        origin = ctx.origins[origin_id]
        if isinstance(origin, GitOrigin):
            origin._files = None                  # list the commit again
        try:
            data = origin.read([source for _path, source, _digest in items])
        except (OSError, KeyError, UsageError):
            changed += [path for path, _source, _digest in items]
            continue
        changed += [path for path, source, digest in items if sha256(data[source]) != digest]
    return {"ok": not (missing or extra or wrong or unverified or changed), "files": len(listed),
            "not_listed": missing, "listed_but_absent": extra, "size_or_sha256_wrong": wrong,
            "origin_unknown": unverified, "origin_changed": sorted(changed)}


def gate_kit(kit: Path | None, disk: dict[str, bytes], allow: Allowlist, purpose: str = "rehearsal") -> dict:
    if kit is None:
        return {"ok": purpose != "release", "run": False,
                "note": "no --kit and no NTE_KO_KIT: the kit identity check did not run"
                        + (" (a release export needs it)" if purpose == "release" else "")}
    if not kit.is_dir():
        raise UsageError("--kit is not a folder")
    digests, count = set(), 0
    for dirpath, dirnames, filenames in os.walk(kit):
        dirnames.sort()
        for name in filenames:
            data = Path(dirpath, name).read_bytes()
            count += 1
            if data:
                digests.add(sha256(data))
    identical = sorted(path for path, data in disk.items() if data and sha256(data) in digests)
    allowed = [path for path in identical if any(pattern(path) for pattern, _why in allow.kit_allowed)]
    blocked = [path for path in identical if path not in allowed]
    return {"ok": not blocked, "run": True, "kit_files": count, "identical": len(identical),
            "identical_allowed": allowed, "identical_not_allowed": blocked}


def gate_scanner(scanner: Path, folder: Path, ctx: Ctx) -> dict:
    command = [sys.executable, "-I", "-B", str(scanner), "--scan", str(folder)]
    try:
        result = subprocess.run(command, capture_output=True, timeout=3600)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"ok": False, "error": f"the scanner could not run: {type(exc).__name__}"}
    text = result.stdout.decode("utf-8", "replace")
    summary = [ctx.redact(line) for line in text.splitlines() if line.startswith("personal-data scan:")]
    findings = [ctx.redact(line.strip()) for line in text.splitlines() if line.startswith("  ")]
    return {"ok": result.returncode == 0 and bool(summary), "exit": result.returncode, "scanner": SCANNER,
            "scanner_sha256": sha256(scanner.read_bytes()), "summary": summary, "findings": findings[:100],
            "findings_count": len(findings)}


def gate_direct(ctx: Ctx, folder: Path, tree_root: Path) -> dict:
    total = Scan()
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames.sort()
        for name in sorted(filenames):
            full = Path(dirpath) / name
            label = full.relative_to(folder).as_posix()
            try:
                tree_path = full.relative_to(tree_root).as_posix()
            except ValueError:
                tree_path = "<outside the tree>/" + label
            total.merge(scan_bytes(label, full.read_bytes(), ctx.names, ctx.allow.path_exceptions, tree_path))
    paths = [path.relative_to(folder).as_posix() for path in folder.rglob("*")]
    path_findings = scan_paths(paths, ctx.names)
    kinds = collections.Counter(finding.rsplit(": ", 1)[1] for finding in total.findings + path_findings)
    return {"ok": not (total.findings or path_findings), "names_searched": len(ctx.names),
            "text_files": total.text_files, "binary_files": total.binary_files, "png_text_chunks": total.png_chunks,
            "findings": (total.findings + path_findings)[:200], "findings_count": len(total.findings + path_findings),
            "findings_by_kind": dict(kinds),
            "allowed_absolute_paths": {key: {"count": len(places), "places": places[:40]}
                                       for key, places in sorted(total.allowed.items())}}


# ---------------------------------------------------------------------------------------------------------------
# run

def build_origins(work: Path, allow: Allowlist, args, release_dir: Path, out: Path) -> dict:
    origins = {}
    overrides = {"overlay_commit": args.overlay_commit, "l10n_commit": args.l10n_commit, "global_ref": args.global_ref,
                 "ko_ref": args.ko_ref}
    for origin_id, spec in allow.origins.items():
        role, what = spec["role"], spec["what"]
        if spec["kind"] == "git":
            ref = overrides.get(spec.get("option")) or spec["ref"]
            origins[origin_id] = GitOrigin(origin_id, spec["folder"], work / spec["folder"], ref, role, what)
        elif spec["kind"] == "folder":
            origins[origin_id] = FolderOrigin(origin_id, spec["folder"], work / spec["folder"], role, what)
        elif spec["kind"] == "release":
            if args.release_ref:
                origins[origin_id] = GitOrigin(origin_id, spec["folder"], release_dir, args.release_ref, role, what)
            else:
                origins[origin_id] = FolderOrigin(origin_id, spec["folder"], release_dir, role, what, prune=[out],
                                                  not_read=spec.get("not_read", []))
        else:
            raise UsageError(f"origin {origin_id}: unknown kind")
    for needed in ("overlay-240", "l10n-240"):
        if not isinstance(origins.get(needed), GitOrigin):
            raise UsageError(f"origin {needed} must be a git origin")
    return origins


def prepare_out(out: Path, top: str, replace: bool, work: Path, release_dir: Path, origins: dict) -> None:
    real = Path(os.path.realpath(out))
    for origin in origins.values():
        root = Path(os.path.realpath(origin.root))
        if real == root or root.is_relative_to(real):
            raise UsageError("--out must not be an origin folder or contain one")
        if real.is_relative_to(root):
            inside = real.relative_to(root).as_posix() + "/"
            if not (root == Path(os.path.realpath(release_dir)) and inside.startswith(("export/out/", "build/"))):
                raise UsageError("--out may lie inside an origin folder only under export/out or build of the release "
                                 "folder")
    names = {top, f"{top}.zip", OUT_MANIFEST, OUT_REPORT}
    if out.exists():
        if not out.is_dir():
            raise UsageError("--out is not a folder")
        present = set(os.listdir(out))
        if present and not replace:
            raise UsageError("--out is not empty (use --replace to overwrite this tool's earlier output)")
        if present - names:
            raise UsageError("--out holds files this tool did not write; refusing to replace them")
        for name in present:
            target = out / name
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
    out.mkdir(parents=True, exist_ok=True)


def out_manifest(ctx: Ctx, col: Collected, disk: dict[str, bytes], zip_info: dict, stamp: tuple) -> dict:
    files = [{"path": path, "size": len(disk[path]), "sha256": sha256(disk[path]), "origin": col.origin[path]}
             for path in sorted(disk)]
    return {
        "format": 1,
        "name": ctx.allow.name,
        "release": ctx.allow.release,
        "purpose": ctx.purpose,
        "generated_by": TOOL,
        "paths": "file paths are relative to the tree's top folder; origin paths to their repository or folder",
        "upstream": {key: ctx.allow.upstream[key] for key in ("repository", "tag", "commit")},
        "origins": {origin_id: origin.describe() for origin_id, origin in ctx.origins.items()},
        "zip": zip_info,
        "files_count": len(files),
        "bytes": sum(entry["size"] for entry in files),
        "files": files,
    }


def counts_by_top(files: dict[str, bytes]) -> dict:
    counts = collections.OrderedDict()
    for path in sorted(files):
        top = path.split("/", 1)[0] + "/" if "/" in path else path
        entry = counts.setdefault(top, {"files": 0, "bytes": 0})
        entry["files"] += 1
        entry["bytes"] += len(files[path])
    return dict(counts)


def describe_inputs(ctx: Ctx) -> dict:
    inputs = {}
    for origin_id, origin in ctx.origins.items():
        item = {"kind": origin.kind, "folder": origin.folder, "role": origin.role}
        if isinstance(origin, GitOrigin):
            head = origin.head()
            item.update({"ref": origin.ref, "commit": origin.commit, "subject": origin.subject,
                         "commit_is_head": head == origin.commit})
            if origin.role == "primary":
                dirty = origin.dirty()
                item["working_tree_changes_not_exported"] = {"count": len(dirty), "entries": dirty[:60]}
        else:
            item["state"] = "working tree (no commit)"
        inputs[origin_id] = item
    return inputs


def tool_versions() -> dict:
    try:
        git_version = subprocess.run(["git", "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        git_version = "unavailable"
    return {"python": platform.python_version(), "implementation": platform.python_implementation(),
            "flags": {"isolated": bool(sys.flags.isolated), "dont_write_bytecode": bool(sys.flags.dont_write_bytecode)},
            "zlib": zlib.ZLIB_RUNTIME_VERSION, "git": git_version, "platform": platform.platform(terse=True)}


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Export the KO v2.4.0-ko AGPL source set and its deterministic zip.")
    parser.add_argument("--out", required=True, help="output folder")
    parser.add_argument("--purpose", choices=("release", "rehearsal"), default="release")
    parser.add_argument("--overlay-commit", help="overlay-240 commit (default HEAD)")
    parser.add_argument("--l10n-commit", help="l10n-240 commit (default HEAD)")
    parser.add_argument("--global-ref", help="NTE-Drive-Calc-Global ref (default v2.3.7)")
    parser.add_argument("--ko-ref", help="NTE-Drive-Calc-KO ref (default: the allowlist's commit cc222b2)")
    parser.add_argument("--release-dir", help="the release folder (default WORK/ko-240-release)")
    parser.add_argument("--release-ref", help="read the release folder from this commit instead of its working tree")
    parser.add_argument("--exe", help="rebuilt NTE_Drive_Calc.exe to compare with src/ (never started)")
    parser.add_argument("--installer-record", help="build_record.json of tools/build_installer_ko240.py, whose "
                        "installer payload must be this tree's files")
    parser.add_argument("--kit", help="KO 2.3.1 translation kit folder (default: NTE_KO_KIT)")
    parser.add_argument("--date", help="time stamp of every zip entry, YYYY-MM-DDTHH:MM:SS")
    parser.add_argument("--work", help="folder holding the repositories (default: two levels above this file)")
    parser.add_argument("--allowlist", default=str(DEFAULT_ALLOWLIST), help=argparse.SUPPRESS)
    parser.add_argument("--replace", action="store_true", help="overwrite this tool's earlier output in --out")
    return parser.parse_args(argv)


def run(args) -> int:
    names = personal_names()
    work = Path(args.work).resolve() if args.work else DEFAULT_WORK
    redact = Redactor(work, names)
    allow = Allowlist(Path(args.allowlist))
    release_dir = Path(args.release_dir).resolve() if args.release_dir else work / allow.origins["ko-240-release"]["folder"]
    out = Path(args.out).resolve()
    stamp = parse_date(args.date or allow.default_date)
    kit_value = args.kit or os.environ.get("NTE_KO_KIT") or ""
    kit = Path(kit_value) if kit_value.strip() else None
    if kit is not None and not kit.is_dir():
        raise UsageError("--kit (or NTE_KO_KIT) is not a folder")
    exe = Path(args.exe) if args.exe else None
    if exe is not None and not exe.is_file():
        raise UsageError("--exe is not a file")
    installer = Path(args.installer_record) if args.installer_record else None
    if installer is not None and not installer.is_file():
        raise UsageError("--installer-record is not a file")
    if installer is not None and allow.installer is None:
        raise UsageError("--installer-record: the allowlist has no build_records.installer to check it with")
    if args.purpose == "release":
        check_release_inputs(args, kit, exe, installer)               # before anything is written
    origins = build_origins(work, allow, args, release_dir, out)
    prepare_out(out, allow.name, args.replace, work, release_dir, origins)
    ctx = Ctx(work, allow, origins, names, args.purpose, allow.origins["overlay-240"]["base"], redact)
    zip_path = out / f"{allow.name}.zip"
    try:
        return export_tree(ctx, args, out, stamp, kit, exe, installer)
    except BaseException:
        if zip_path.exists():                       # a zip is kept only when every gate passed, never after an error
            zip_path.unlink()
        raise


def export_tree(ctx: Ctx, args, out: Path, stamp: tuple, kit: Path | None, exe: Path | None,
                installer: Path | None) -> int:
    work, allow, origins, names = ctx.work, ctx.allow, ctx.origins, ctx.names
    started = dt.datetime.now(dt.timezone.utc)
    print(f"export: purpose {args.purpose}; " + ", ".join(
        f"{origin.folder} {origin.commit[:7]}" if origin.commit else f"{origin.folder} (working tree)"
        for origin in origins.values()))

    col = collect(ctx)                                                      # pass A
    gates = {"classify": gate_classify(col), "required": gate_required(col, args.purpose),
             "pinned": gate_pinned(col, allow), "types": gate_types(col.files, allow),
             "docs": gate_docs(col, allow, args.purpose)}
    tree_root = out / allow.name
    zip_path = out / f"{allow.name}.zip"
    disk: dict[str, bytes] = {}
    manifest = None
    if gates["classify"]["ok"]:
        write_tree(tree_root, col.files)
        disk = read_tree(tree_root)
        gates["tool"] = gate_tool(disk, allow, bool(args.release_ref))
        gates["src"] = gate_src(disk, origins["overlay-240"])
        if exe is not None:
            gates["exe"] = gate_exe(exe, disk, work, origins["overlay-240"].commit, gates["src"]["git_tree"],
                                    args.purpose, allow.exe_record_tools)
        if installer is not None:
            gates["installer"] = gate_installer(installer, disk, allow, args.purpose,
                                                gates["exe"]["sha256"] if exe is not None else None,
                                                origins["overlay-240"].commit, work)
        zip_a = build_zip(allow.name, disk, stamp)
        zip_path.write_bytes(zip_a)
        col_b = collect(ctx)                                                # pass B: fresh reads of every input
        zip_b = build_zip(allow.name, col_b.files, stamp)
        gates["zip"] = gate_zip(zip_path, zip_a, zip_b, disk, col_b, allow.name, stamp)
        zip_info = {"name": zip_path.name, "size": len(zip_a), "sha256": sha256(zip_a), "entries": len(disk),
                    "top": allow.name, "entry_names": "<top>/<path> for each item of files, in the same order",
                    "date_time": gates["zip"]["date_time"], "permissions": "0644",
                    "compression": "deflate level 9", "order": "sorted by name", "zlib": zlib.ZLIB_RUNTIME_VERSION}
        manifest = out_manifest(ctx, col, disk, zip_info, stamp)
        (out / OUT_MANIFEST).write_bytes(dump_json(manifest))
        tree_manifest = json.loads(disk[MANIFEST_NAME])
        gates["manifest"] = gate_manifest(manifest, disk, ctx)
        listed = {entry["path"] for entry in tree_manifest["files"]}
        if listed != set(disk) - {MANIFEST_NAME}:
            gates["manifest"]["ok"] = False
            gates["manifest"]["tree_manifest_mismatch"] = sorted(listed ^ (set(disk) - {MANIFEST_NAME}))[:50]
        gates["kit"] = gate_kit(kit, disk, allow, args.purpose)
        scanner = tree_root.joinpath(*SCANNER.split("/"))
        gates["personal"] = {"scanner": gate_scanner(scanner, out, ctx) if scanner.is_file() else
                             {"ok": False, "error": f"{SCANNER} is not in the tree"},
                             "direct": gate_direct(ctx, out, tree_root)}
        gates["personal"]["ok"] = gates["personal"]["scanner"]["ok"] and gates["personal"]["direct"]["ok"]
    else:
        gates["export"] = {"ok": False, "note": "nothing written: the classification failed"}

    ok = all(gate["ok"] for gate in gates.values())
    report = {
        "format": 1,
        "tool": TOOL,
        "tool_sha256": TOOL_SHA256,
        "allowlist_sha256": allow.sha256(),
        "purpose": args.purpose,
        "started_utc": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "paths": "relative to WORK (the folder that holds ko-240-release)",
        "ok": ok,
        "out": rel(out, work),
        "tree": rel(tree_root, work),
        "zip": rel(zip_path, work) if ok else None,
        "inputs": describe_inputs(ctx),
        "kit": "given (path not recorded)" if kit else "not given",
        "exe": rel(exe, work) if exe else None,
        "installer_record": rel(installer, work) if installer else None,
        "tools": tool_versions(),
        "counts": {"files": len(col.files), "bytes": sum(map(len, col.files.values())),
                   "by_top": counts_by_top(col.files),
                   "by_rule": dict(sorted(collections.Counter(col.rule.values()).items())),
                   "listed_per_origin": col.listed, "not_read": col.skipped},
        "src_changes": col.src_changes,
        "excluded": {rule.id: {"title": rule.title, "why": rule.why, "count": len(col.excluded.get(rule.id, ())),
                               "files": [] if rule.rest else col.excluded.get(rule.id, [])}
                     for rule in allow.excludes},
        "conditional": col.conditional,
        "pending": gates["required"]["pending"] + gates["docs"]["pending"],
        "gates": gates,
        "final_scan": (f"after this report is written, {SCANNER} --scan runs once more over the whole output folder, "
                       "this report included; if it fails, the zip is deleted and this report is replaced"),
        "warnings": run_warnings(args, kit, exe, installer),
    }
    text = json.dumps(report, ensure_ascii=False, indent=1)
    leaks = scan_text(OUT_REPORT, text, names, allow.path_exceptions, f"<outside the tree>/{OUT_REPORT}").findings
    if leaks:
        ok = False
        report = {"format": 1, "ok": False, "error": "the report itself failed the personal-data search; details "
                  "withheld", "findings": leaks[:50]}
        text = json.dumps(report, ensure_ascii=False, indent=1)
    (out / OUT_REPORT).write_bytes((text + "\n").encode("utf-8"))
    final = None
    if ok:                                                                  # the whole output, this report included
        final = gate_scanner(tree_root.joinpath(*SCANNER.split("/")), out, ctx)
        if not final["ok"]:
            ok = False
            report = {"format": 1, "ok": False, "error": "the final personal-data scan of the whole output folder "
                      "(this report included) failed", "scanner": final}
            (out / OUT_REPORT).write_bytes((json.dumps(report, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    if not ok and zip_path.exists():
        zip_path.unlink()
    print_summary(report, gates, ok, work, out, final)
    return EXIT_OK if ok else EXIT_GATE


def read_record(path: Path, label: str) -> dict:
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise UsageError(f"{label} unreadable: {type(exc).__name__}") from exc
    if not isinstance(record, dict):
        raise UsageError(f"{label} is not a JSON object")
    return record


def check_release_inputs(args, kit: Path | None, exe: Path | None, installer: Path | None) -> None:
    """--purpose release: the checks a rehearsal may skip are required, and the exe and the installer must come from
    passed release builds (their build records say so).  Raises UsageError before anything is written."""
    missing = [option for option, given in (
        ("--exe (the released NTE_Drive_Calc.exe, with the build_record.json of its release build beside it)", exe),
        ("--kit or NTE_KO_KIT (the kit identity check)", kit),
        ("--release-ref (the commit of the release folder to export)", args.release_ref),
        ("--installer-record (the build_record.json of the release installer build)", installer)) if not given]
    if missing:
        raise UsageError("--purpose release needs " + "; ".join(missing))
    for label, path in (("the exe's build_record.json", exe.parent / "build_record.json"),
                        ("--installer-record", installer)):
        if not path.is_file():
            raise UsageError(f"--purpose release: {label} is missing")
        record = read_record(path, label)
        if record.get("ok") is not True or record.get("purpose") != "release":
            raise UsageError(f"--purpose release needs {label} of a passed release build; it says ok "
                             f"{str(record.get('ok'))[:12]}, purpose {str(record.get('purpose'))[:20]}")


def run_warnings(args, kit, exe, installer=None) -> list[str]:
    notes = []
    if not args.release_ref:
        notes.append("the release folder was read from its working tree: SOURCE_MANIFEST.json records no commit for "
                     "its files (commit it and pass --release-ref for the release export)")
    if kit is None:
        notes.append("the kit identity check did not run (no --kit, no NTE_KO_KIT)")
    if exe is None:
        notes.append("no --exe: the PYZ of the released exe was not compared with src/")
    if installer is None:
        notes.append("no --installer-record: the installer's payload and scripts were not compared with this tree")
    return notes


def print_summary(report, gates, ok, work, out, final=None) -> None:
    if report and "counts" in report:
        counts = report["counts"]
        print(f"tree: {counts['files']} files, {counts['bytes']:,} bytes; excluded: "
              + ", ".join(f"{key} {value['count']}" for key, value in report["excluded"].items() if value["count"]))
        for item in report["conditional"]:
            print(f"conditional: {item['file']} {item['decision']} {item['findings'] or ''}".rstrip())
        for item in report["pending"]:
            unfinished = ", ".join(f"{key} {count}" for key, count in item.get("unfinished", {}).items())
            print(f"pending: {item['origin']}:{item['file']} ({item['rule']})"
                  + (f" {item['reason']}" if item.get("reason") else "")
                  + (f" unfinished: {unfinished}" if unfinished else ""))
    for name, gate in gates.items():
        print(f"gate {name}: {'ok' if gate['ok'] else 'FAILED'}")
        if not gate["ok"]:
            for problem in failure_lines(gate)[:8]:
                print(f"    {problem}")
        for note in gate.get("not_enforced") or ():
            print(f"    not enforced without --release-ref: {note}")
    if final is not None:
        print(f"final scan of the output folder (report included): {'ok' if final['ok'] else 'FAILED'}")
    if ok and "zip" in gates:
        print(f"zip: {rel(out, work)}/{report['zip'].rsplit('/', 1)[-1]}  {gates['zip']['size']:,} bytes  "
              f"sha256 {gates['zip']['sha256']}")
    print("result: " + ("every gate passed" if ok else "a gate failed (no zip kept); see export_report.json"))


FAILURE_KEYS = {"unclassified", "links_or_submodules", "destination_clashes", "unsafe_paths", "missing", "left_out",
                "mismatches",
                "not_allowed", "text_with_nul", "forbidden", "unfinished", "extra", "different", "not_regular",
                "missing_in_src", "not_in_pyz", "unexpected_types", "problems", "not_listed", "listed_but_absent",
                "size_or_sha256_wrong", "origin_unknown", "origin_changed", "tree_manifest_mismatch",
                "identical_not_allowed", "findings"}


def failure_lines(gate: dict) -> list[str]:
    """Why a gate failed, in a few console lines (paths, rules and kinds only, as in the report)."""
    lines = []
    for key, value in gate.items():
        if key in ("error", "note") and isinstance(value, str):
            lines.append(value)
        elif key in FAILURE_KEYS and isinstance(value, list):
            lines += [json.dumps(item, ensure_ascii=False) if isinstance(item, dict) else str(item) for item in value]
        elif isinstance(value, dict) and value.get("ok") is False:
            lines += failure_lines(value)
    return lines


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    except (AttributeError, ValueError):
        pass
    args = parse_args(argv)
    try:
        return run(args)
    except UsageError as exc:
        work = Path(args.work).resolve() if args.work else DEFAULT_WORK
        print(f"export_source: {Redactor(work, personal_names())(str(exc))}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    raise SystemExit(main())
