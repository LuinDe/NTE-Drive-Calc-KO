"""Release gates for the KO v2.4.0-ko exe (ko-240-release, plan section E, task E0).

Proves that an NTE_Drive_Calc.exe rebuilt by rebuild_exe_l10n.py from an overlay commit differs from the verified
official 2.4.0 exe only where the commit says it should.  Nothing here starts an exe: both files are read as bytes,
the PE CheckSum is recomputed in Python and cross-checked with Windows' imagehlp!MapFileAndCheckSumW (it maps the
file as data), and the only code taken from an exe is PyInstaller's own archive reader (the CArchive module
pyimod01_archive), run only after gate 1 has shown that it is byte-identical to the official exe's copy.

The logic is ported, as new code, from the maintainer's tools: NTE-Drive-Calc-Global/build_tools rebuild_exe_l10n.py
and verify_exe_l10n_g231.py (archive layout, structural code equality, PE CheckSum, reader emulation) and the KO 2.3.1
kit's verify_exe.py, struct_match.py (code objects compared without filenames against sources read from git) and
pe_checksum_check_231.py (MapFileAndCheckSumW).

Gates
  1  Every CArchive entry other than the PYZ and every non-src PYZ entry is byte-identical to the official exe.
     Also: the PE image in front of the archive differs only in the 4-byte CheckSum field; the cookie fields, the TOC
     name records and the PYZ header are unchanged; the official PYZ entries come first, in the official order.
  2  The recompiled src records are exactly the Python modules the commit modified under src, the added records
     exactly the modules it added (plus any namespace folder they imply), in rebuild_exe_l10n.py's documented order;
     nothing is removed, and every change under src is a Python module the exe carries
     (git diff --name-status --no-renames <base> <commit> -- src).  The base itself is checked too: its src is exactly
     the official exe's src (the same names and kinds, every official code record == a fresh compile of the base
     source), so "modified since the base" means "changed against the official build".
  3  Every recompiled or added code object equals a fresh compile of the exported source under this interpreter
     (CPython 3.11.15), compared structurally without filenames.  The kept src records are checked the same way (a
     full struct match of the exe against the commit), and co_filename follows the official build.
  4  The PE CheckSum is correct (algorithm self-tested on the official exe, and MapFileAndCheckSumW), the PyInstaller
     cookie, the CArchive TOC and the PYZ TOC parse, every src record unmarshals, and PyInstaller's own reader reads
     the new PYZ.

usage (base CPython 3.11.15, isolated; checks an exe that is already built):
  python.exe -I -B exe_gates_ko240.py --exe NEW.exe [--official EXE] [--repo DIR] [--commit REV] [--base REV]
                                      [--json OUT.json] [--self-test]
  exit status: 0 every gate passed, 1 a gate failed, 2 usage or environment error, 3 the official exe was refused.
build_exe_ko240.py loads this file for its gates.  Reports name paths relative to WORK (the folder that holds
ko-240-release) and never a home folder.
"""
from __future__ import annotations

import argparse
import array
import ctypes
import hashlib
import importlib.util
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
import tempfile
import types
import zlib
from pathlib import Path, PurePosixPath

TOOLS_DIR = Path(__file__).resolve().parent
WORK = TOOLS_DIR.parents[1]                  # tools -> ko-240-release -> WORK

OFFICIAL_SHA256 = "3376f0cd526ea4b376600d53f756f2131e51991fef4c9a8e2b7c6da2ccd5eb83"   # official 2.4.0 exe
DEFAULT_OFFICIAL = WORK / "official240" / "app" / "NTE_Drive_Calc.exe"
DEFAULT_REPO = WORK / "overlay-240"
DEFAULT_BASE = "a681cd9"                     # upstream 2.4.0 (5a9e554) src, frozen modules only
EXPECTED_PYTHON = (3, 11, 15)
FIRST_ADDED = ("src.i18n_display", "src.i18n_desc")    # rebuild_exe_l10n.py: these first, then the rest sorted

MEI_MAGIC = b"MEI\x0c\x0b\x0a\x0b\x0e"
COOKIE = struct.Struct("!8sIIii64s")         # magic, package length, TOC offset, TOC length, python version, DLL
TOC_RECORD = struct.Struct("!iIIIBc")        # record length, data offset, stored size, size, compressed, typecode
PYZ_MAGIC = b"PYZ\0"
PYZ_MODULE, PYZ_PKG, PYZ_DATA, PYZ_NSPKG = 0, 1, 2, 3
CODE_KINDS = (PYZ_MODULE, PYZ_PKG)
NEUTRAL_FILENAME = "<struct-match>"
SEP = "\\"                                   # separator of the official build's co_filename (src\ui\app.py)

GATE_TITLES = {
    1: "every CArchive entry other than the PYZ and every non-src PYZ entry is byte-identical to the official exe",
    2: "recompiled == the modules the commit modified under src, added == the modules it added, nothing removed",
    3: "every recompiled or added code object == a fresh compile of the exported source (CPython 3.11.15, "
       "struct match without filenames)",
    4: "PE CheckSum correct; PyInstaller cookie, CArchive TOC and PYZ TOC parse",
}


class ArchiveError(Exception):
    """The file is not a PyInstaller exe that these gates can read."""


class GitError(RuntimeError):
    """A git command failed."""


class ExportError(RuntimeError):
    """The commit's src tree could not be exported faithfully."""


class Refused(Exception):
    """An input is not the one the release is built from."""


# ── environment and reporting ─────────────────────────────────────────────────────────────────────────────────────

def require_interpreter() -> None:
    """Stop unless this is base CPython 3.11.15 in isolated mode without bytecode files (-I -B)."""
    problems = []
    if platform.python_implementation() != "CPython" or tuple(sys.version_info[:3]) != EXPECTED_PYTHON \
            or sys.version_info.releaselevel != "final":
        problems.append(f"needs CPython {'.'.join(map(str, EXPECTED_PYTHON))}, this is "
                        f"{platform.python_implementation()} {platform.python_version()}")
    if sys.prefix != sys.base_prefix:
        problems.append("needs the base interpreter, not a virtual environment")
    if not (sys.flags.isolated and sys.flags.dont_write_bytecode):
        problems.append("run it with -I -B")
    if problems:
        print("REFUSED: " + "; ".join(problems), file=sys.stderr)
        raise SystemExit(2)


def rel(path) -> str:
    """A path for reports: relative to WORK with forward slashes, never an absolute path."""
    real = Path(os.path.realpath(path))
    try:
        return real.relative_to(Path(os.path.realpath(WORK))).as_posix()
    except ValueError:
        return "<outside WORK>/" + real.name


def _path_pattern(path: str) -> re.Pattern:
    parts = [re.escape(part) for part in re.split(r"[\\/]+", path) if part]
    return re.compile(r"[\\/]+".join(parts), re.IGNORECASE)


def scrub(text: str) -> str:
    """Replace WORK, the temp folder and the home folder (either separator, any case) with placeholders."""
    pairs: dict[str, str] = {}
    temp = tempfile.gettempdir()
    for path, label in ((os.path.realpath(WORK), "WORK"), (str(WORK), "WORK"),
                        (os.path.realpath(temp), "<temp>"), (temp, "<temp>"),
                        (os.path.realpath(Path.home()), "<home>"), (str(Path.home()), "<home>")):
        if len(path) > 3:
            pairs.setdefault(path, label)
    for path in sorted(pairs, key=len, reverse=True):
        label = pairs[path]
        text = _path_pattern(path).sub(lambda _match, label=label: label, text)
    return text


_HOME_PATH = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+(?!<)", re.IGNORECASE)
_SHORT_NAME = re.compile(r"(?<![\w\\])[A-Za-z]:[\\/]+[A-Z0-9]{1,6}~\d")
_MAIL = re.compile(r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}")


def personal_data_kinds(text: str) -> list[str]:
    """Kinds of personal data in a text (never the matches): home paths, 8.3 short names, e-mail addresses and this
    machine's user or home-folder name (read from the environment, never written down)."""
    kinds = [label for label, pattern in (("home path", _HOME_PATH), ("8.3 short name", _SHORT_NAME),
                                          ("e-mail address", _MAIL)) if pattern.search(text)]
    names = {os.environ.get("USERNAME") or "", os.environ.get("USER") or "", Path.home().name}
    names = sorted(name for name in names if len(name) >= 4 and name.lower() not in {"user", "admin", "public"})
    if names and re.search("|".join(map(re.escape, names)), text, re.IGNORECASE):
        kinds.append("user or home-folder name")
    return kinds


def write_text_checked(path: Path, text: str) -> None:
    """Write a report: local folders become placeholders, and a file that would hold personal data is not written."""
    text = scrub(text)
    kinds = personal_data_kinds(text)
    if kinds:
        raise RuntimeError(f"refusing to write {path.name}: it would contain personal data ({', '.join(kinds)})")
    path.write_text(text, encoding="utf-8", newline="\n")


def write_json_checked(path: Path, data: dict) -> None:
    write_text_checked(path, json.dumps(data, ensure_ascii=False, indent=1) + "\n")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_official(path: Path) -> bytes:
    """The official 2.4.0 exe, or Refused for any file with another sha256."""
    data = Path(path).read_bytes()
    digest = sha256_bytes(data)
    if digest != OFFICIAL_SHA256:
        raise Refused(f"{rel(path)} has sha256 {digest}; only the verified official 2.4.0 exe "
                      f"({OFFICIAL_SHA256}) is accepted")
    return data


# ── git ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def git(repo: Path, *args: str, stdin: bytes | None = None,
        ok_codes: tuple[int, ...] = (0,)) -> subprocess.CompletedProcess:
    """Run git on a repository (object reads only: nothing here touches a working tree or the index)."""
    cmd = ["git", "--no-pager", "--no-optional-locks", "-c", "core.quotepath=off", "-C", str(repo), *args]
    result = subprocess.run(cmd, input=stdin, capture_output=True)
    if result.returncode not in ok_codes:
        lines = result.stderr.decode("utf-8", "replace").strip().splitlines()
        raise GitError(f"git {args[0]} failed (exit {result.returncode}): {scrub(lines[-1] if lines else '')}")
    return result


def git_version() -> str:
    result = subprocess.run(["git", "--version"], capture_output=True)
    return result.stdout.decode("ascii", "replace").strip()


def resolve_commit(repo: Path, rev: str) -> str:
    result = git(repo, "rev-parse", "--verify", "--quiet", "--end-of-options", rev + "^{commit}", ok_codes=(0, 1))
    sha = result.stdout.decode("ascii", "replace").strip()
    if result.returncode or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha):
        raise GitError(f"not a commit in {rel(repo)}: {rev}")
    return sha


def require_ancestor(repo: Path, base: str, commit: str) -> None:
    if git(repo, "merge-base", "--is-ancestor", base, commit, ok_codes=(0, 1)).returncode:
        raise GitError(f"the base {base[:7]} is not an ancestor of {commit[:7]}")


def commit_subject(repo: Path, commit: str) -> str:
    return git(repo, "log", "-1", "--format=%s", commit).stdout.decode("utf-8", "replace").strip()


def module_of(path: str) -> tuple[str, int] | None:
    """src/a/b.py -> ('src.a.b', module), src/a/__init__.py -> ('src.a', package), anything else -> None."""
    pure = PurePosixPath(path)
    if pure.suffix.lower() != ".py" or not pure.parts or pure.parts[0] != "src" or "__pycache__" in pure.parts:
        return None
    parts = pure.with_suffix("").parts
    if parts[-1] == "__init__":
        return ".".join(parts[:-1]), PYZ_PKG
    return ".".join(parts), PYZ_MODULE


def git_src_changes(repo: Path, base: str, commit: str) -> dict:
    """What the commit changed under src since the base: modified and added modules (name -> typecode), deleted
    paths, and changes the exe cannot carry (other statuses, files that are not Python modules)."""
    raw = git(repo, "diff", "--name-status", "--no-renames", "--no-ext-diff", "--no-textconv", "-z",
              base, commit, "--", "src").stdout
    tokens = raw.split(b"\0")
    if tokens and tokens[-1] == b"":
        tokens.pop()
    if len(tokens) % 2:
        raise GitError("unexpected git diff --name-status output")
    modified: dict[str, int] = {}
    added: dict[str, int] = {}
    deleted: list[str] = []
    other: list[str] = []
    non_module: list[str] = []
    for status_raw, path_raw in zip(tokens[::2], tokens[1::2]):
        status, path = status_raw.decode("ascii"), path_raw.decode("utf-8")
        module = module_of(path)
        if status == "D":
            deleted.append(path)
        elif status not in ("A", "M"):
            other.append(f"{status} {path}")
        elif module is None:
            non_module.append(f"{status} {path}")
        else:
            (modified if status == "M" else added)[module[0]] = module[1]
    return {"command": "git diff --name-status --no-renames <base> <commit> -- src", "base": base,
            "commit": commit, "modified": modified, "added": added, "deleted": deleted, "other": other,
            "non_module": non_module}


def export_src(repo: Path, commit: str, dest: Path) -> dict:
    """Write the commit's src tree under dest/src as committed (git blobs, no attribute or line-ending conversion,
    never the working tree) and check every file against its git object id."""
    fmt = git(repo, "rev-parse", "--show-object-format").stdout.decode("ascii").strip() or "sha1"
    listing = git(repo, "ls-tree", "-r", "-z", "--full-tree", commit, "--", "src").stdout
    entries: list[tuple[PurePosixPath, str]] = []
    for record in listing.split(b"\0"):
        if not record:
            continue
        meta, _, raw_path = record.partition(b"\t")
        mode, otype, oid = meta.decode("ascii").split(" ")
        path = raw_path.decode("utf-8")
        pure = PurePosixPath(path)
        if otype != "blob" or mode not in ("100644", "100755"):
            raise ExportError(f"unsupported tree entry {path} ({mode} {otype})")
        if pure.parts[0] != "src" or any(part in ("", ".", "..") or ":" in part or "\\" in part
                                         for part in pure.parts):
            raise ExportError(f"unsafe path in the tree: {path!r}")
        entries.append((pure, oid))
    if not entries:
        raise ExportError(f"commit {commit[:7]} has no src tree")
    blobs = git(repo, "cat-file", "--batch", stdin="".join(oid + "\n" for _, oid in entries).encode("ascii")).stdout
    pos = total = 0
    lines = []
    for pure, oid in entries:
        newline = blobs.index(b"\n", pos)
        header = blobs[pos:newline].decode("ascii", "replace").split(" ")
        if len(header) != 3 or header[0] != oid or header[1] != "blob":
            raise ExportError(f"git cat-file returned {' '.join(header)!r} for {pure}")
        size = int(header[2])
        content = blobs[newline + 1:newline + 1 + size]
        if len(content) != size or blobs[newline + 1 + size:newline + 2 + size] != b"\n":
            raise ExportError(f"truncated blob for {pure}")
        pos = newline + 2 + size
        object_hash = hashlib.new(fmt)
        object_hash.update(b"blob %d\0" % size)
        object_hash.update(content)
        if object_hash.hexdigest() != oid:
            raise ExportError(f"{pure}: content does not match its git object id")
        target = dest.joinpath(*pure.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "xb") as handle:
            handle.write(content)
        lines.append(f"{pure}\0{sha256_bytes(content)}\n")
        total += size
    if pos != len(blobs):
        raise ExportError("unexpected trailing output from git cat-file")
    src_tree = git(repo, "rev-parse", "--verify", f"{commit}:src").stdout.decode("ascii").strip()
    return {"files": len(entries), "bytes": total, "src_tree": src_tree,
            "content_sha256": sha256_bytes("".join(sorted(lines)).encode("utf-8")),
            "python_files": sum(1 for pure, _ in entries if pure.suffix.lower() == ".py")}


def scan_tree(src: Path) -> dict[str, tuple[int, Path | None]]:
    """module name -> (typecode, file) of an exported src folder, the way rebuild_exe_l10n.py sees it."""
    out: dict[str, tuple[int, Path | None]] = {}
    for file in sorted(src.rglob("*.py")):
        relative = file.relative_to(src)
        if "__pycache__" in relative.parts:
            continue
        parts = ("src",) + relative.with_suffix("").parts
        if parts[-1] == "__init__":
            out[".".join(parts[:-1])] = (PYZ_PKG, file)
        else:
            out[".".join(parts)] = (PYZ_MODULE, file)
    for name in list(out):
        pieces = name.split(".")
        for i in range(1, len(pieces)):
            out.setdefault(".".join(pieces[:i]), (PYZ_NSPKG, None))
    return out


# ── PyInstaller archive ───────────────────────────────────────────────────────────────────────────────────────────

def is_src(name: str) -> bool:
    return name == "src" or name.startswith("src.")


def parse_exe(buf: bytes) -> dict:
    """The CArchive at the end of a PyInstaller exe: cookie, TOC records, entry data; layout anomalies in 'issues'."""
    issues: list[str] = []
    cookie_pos = buf.rfind(MEI_MAGIC)
    if cookie_pos < 0:
        raise ArchiveError("no PyInstaller cookie")
    if cookie_pos + COOKIE.size > len(buf):
        raise ArchiveError("truncated PyInstaller cookie")
    if cookie_pos + COOKIE.size != len(buf):
        issues.append(f"the cookie ends {len(buf) - cookie_pos - COOKIE.size} bytes before the end of the file")
    magic, pkglen, tocpos, toclen, pyver, pylib = COOKIE.unpack_from(buf, cookie_pos)
    start = cookie_pos + COOKIE.size - pkglen
    if not 0 < start <= cookie_pos:
        raise ArchiveError(f"package length {pkglen} out of range")
    if tocpos < 0 or toclen <= 0 or start + tocpos + toclen > cookie_pos:
        raise ArchiveError("CArchive TOC out of range")
    if tocpos + toclen + COOKIE.size != pkglen:
        issues.append("the CArchive TOC does not end at the cookie")
    toc = buf[start + tocpos:start + tocpos + toclen]
    entries: list[dict] = []
    pos = expected = 0
    while pos < len(toc):
        if pos + TOC_RECORD.size > len(toc):
            raise ArchiveError(f"truncated CArchive TOC record at {pos}")
        elen, off, clen, ulen, cflag, typ = TOC_RECORD.unpack_from(toc, pos)
        if elen <= TOC_RECORD.size or pos + elen > len(toc):
            raise ArchiveError(f"bad CArchive TOC record length {elen} at {pos}")
        record = toc[pos:pos + elen]
        try:
            name = record[TOC_RECORD.size:].rstrip(b"\0").decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ArchiveError(f"undecodable CArchive entry name at {pos}") from exc
        if not name:
            raise ArchiveError(f"empty CArchive entry name at {pos}")
        if off + clen > tocpos:
            raise ArchiveError(f"CArchive entry {name} runs into the TOC")
        data = buf[start + off:start + off + clen]
        if off != expected:
            issues.append(f"CArchive entry {name} at offset {off}, expected {expected}")
        if cflag not in (0, 1):
            issues.append(f"CArchive entry {name}: compression flag {cflag}")
        elif cflag == 0 and clen != ulen:
            issues.append(f"CArchive entry {name}: stored size {clen} != size {ulen} without compression")
        elif cflag == 1 and typ != b"z":
            try:
                if len(zlib.decompress(data)) != ulen:
                    issues.append(f"CArchive entry {name}: decompressed size != {ulen}")
            except zlib.error:
                issues.append(f"CArchive entry {name}: does not decompress")
        expected = off + clen
        entries.append({"name": name, "record": record, "off": off, "clen": clen, "ulen": ulen, "cflag": cflag,
                        "typ": typ, "data": data})
        pos += elen
    if expected != tocpos:
        issues.append("the CArchive TOC does not follow the data section directly")
    return {"cookie_pos": cookie_pos, "start": start, "pkglen": pkglen, "tocpos": tocpos, "toclen": toclen,
            "magic": magic, "pyver": pyver, "pylib": pylib, "entries": entries, "issues": issues}


def parse_pyz(arch: dict) -> dict:
    """The PYZ of a parsed exe: header, TOC items (name, typecode, offset, length) and records; anomalies in 'issues'."""
    issues: list[str] = []
    found = [entry for entry in arch["entries"] if entry["typ"] == b"z"]
    if len(found) != 1:
        raise ArchiveError(f"{len(found)} PYZ entries in the CArchive")
    entry = found[0]
    data = zlib.decompress(entry["data"]) if entry["cflag"] else entry["data"]
    if len(data) != entry["ulen"]:
        issues.append(f"PYZ size {len(data)} != its CArchive size {entry['ulen']}")
    if len(data) < 12 or data[:4] != PYZ_MAGIC:
        raise ArchiveError("no PYZ header")
    (tocpos,) = struct.unpack_from("!i", data, 8)
    if not 12 <= tocpos < len(data):
        raise ArchiveError(f"PYZ TOC pointer {tocpos} out of range")
    stream = io.BytesIO(data[tocpos:])
    toc = marshal.load(stream)
    if stream.tell() != len(data) - tocpos:
        issues.append(f"{len(data) - tocpos - stream.tell()} bytes after the PYZ TOC")
    kind = type(toc).__name__
    pairs = list(toc.items()) if isinstance(toc, dict) else toc
    if not isinstance(pairs, list):
        raise ArchiveError(f"the PYZ TOC is a {kind}")
    items: list[tuple[str, int, int, int]] = []
    seen: set[str] = set()
    for item in pairs:
        if not (isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], str)
                and isinstance(item[1], tuple) and len(item[1]) == 3 and all(type(v) is int for v in item[1])):
            raise ArchiveError(f"malformed PYZ TOC item {item!r:.80}")
        name, (typecode, off, length) = item
        if name in seen:
            issues.append(f"duplicate PYZ name {name}")
        seen.add(name)
        if typecode not in (PYZ_MODULE, PYZ_PKG, PYZ_DATA, PYZ_NSPKG):
            issues.append(f"PYZ entry {name}: unknown typecode {typecode}")
        if off < 0 or length < 0 or off + length > tocpos:
            raise ArchiveError(f"PYZ record {name} out of range")
        items.append((name, typecode, off, length))
    first = min((off for _, _, off, length in items if length), default=tocpos)
    pos = first
    for name, _, off, length in items:
        if off != pos:
            issues.append(f"PYZ record {name} at offset {off}, expected {pos}")
            break
        pos += length
    else:
        if pos != tocpos:
            issues.append("the PYZ TOC does not follow the last record")
    return {"entry": entry, "data": data, "tocpos": tocpos, "kind": kind, "items": items, "first": first,
            "records": {name: (typecode, data[off:off + length]) for name, typecode, off, length in items},
            "issues": issues}


# ── code objects ──────────────────────────────────────────────────────────────────────────────────────────────────

_CODE_ATTRS = ("co_code", "co_names", "co_varnames", "co_freevars", "co_cellvars", "co_flags", "co_argcount",
               "co_posonlyargcount", "co_kwonlyargcount", "co_nlocals", "co_stacksize", "co_name", "co_qualname",
               "co_firstlineno", "co_linetable", "co_exceptiontable")


def code_diff(a: types.CodeType, b: types.CodeType, path: str, *, filenames: bool) -> str | None:
    """None when two code objects are structurally equal (recursively), else where they first differ.
    filenames=False is struct_match.py's comparison: everything but co_filename."""
    for attr in _CODE_ATTRS + (("co_filename",) if filenames else ()):
        if getattr(a, attr) != getattr(b, attr):
            return f"{path}: {attr}"
    if len(a.co_consts) != len(b.co_consts):
        return f"{path}: number of constants"
    for i, (x, y) in enumerate(zip(a.co_consts, b.co_consts)):
        why = _const_diff(x, y, f"{path}/const{i}", filenames)
        if why:
            return why
    return None


def _const_diff(x, y, path: str, filenames: bool) -> str | None:
    if type(x) is not type(y):
        return f"{path}: type"
    if isinstance(x, types.CodeType):
        return code_diff(x, y, f"{path}<{x.co_name}>", filenames=filenames)
    if isinstance(x, tuple):
        if len(x) != len(y):
            return f"{path}: length"
        for i, (p, q) in enumerate(zip(x, y)):
            why = _const_diff(p, q, f"{path}[{i}]", filenames)
            if why:
                return why
        return None
    if isinstance(x, (float, complex)):
        return None if repr(x) == repr(y) else f"{path}: value"     # tells 0.0 from -0.0
    return None if x == y else f"{path}: value"


def code_filenames(code: types.CodeType, out: set[str] | None = None) -> set[str]:
    out = set() if out is None else out
    out.add(code.co_filename)
    for const in code.co_consts:
        if isinstance(const, types.CodeType):
            code_filenames(const, out)
    return out


def build_filename(name: str, typecode: int) -> str:
    """co_filename in the official build's style: src\\ui\\app.py, src\\ui\\__init__.py."""
    return SEP.join(name.split(".")) + (SEP + "__init__.py" if typecode == PYZ_PKG else ".py")


def load_record(blob: bytes) -> types.CodeType:
    code = marshal.loads(zlib.decompress(blob))
    if not isinstance(code, types.CodeType):
        raise TypeError("not a code object")
    return code


def base_match(po: dict, base_tree: dict, base: str, override: dict[str, Path] | None = None) -> dict:
    """Is the base commit's src exactly the official exe's src?  The same names and kinds, and every official src code
    record equal to a fresh compile of the base source (struct match without filenames, as struct_match.py does).
    po is the official exe's parsed PYZ, base_tree scan_tree() of the base commit's exported src."""
    tree = dict(base_tree)
    for name, path in (override or {}).items():
        tree[name] = (tree[name][0], path)
    official_src = {name: tc for name, (tc, _) in po["records"].items() if is_src(name)}
    only_exe = sorted(set(official_src) - set(tree))
    only_base = sorted(set(tree) - set(official_src))
    kind_changed = sorted(name for name in set(official_src) & set(tree) if official_src[name] != tree[name][0])
    identical, different = 0, []
    for name, typecode in official_src.items():
        if typecode not in CODE_KINDS or name not in tree or tree[name][0] != typecode:
            continue
        try:
            fresh = compile(tree[name][1].read_bytes(), NEUTRAL_FILENAME, "exec", dont_inherit=True, optimize=0)
            why = code_diff(load_record(po["records"][name][1]), fresh, name, filenames=False)
        except (SyntaxError, ValueError, TypeError, EOFError, zlib.error) as exc:
            why = f"{name}: {exc.__class__.__name__}"
        if why:
            different.append(why)
        else:
            identical += 1
    code = sum(1 for typecode in official_src.values() if typecode in CODE_KINDS)
    return {"base": base, "ok": not (only_exe or only_base or kind_changed or different) and identical == code,
            "official_src_entries": len(official_src), "base_src_names": len(tree), "code_records": code,
            "identical": identical, "different": different, "only_in_exe": only_exe, "only_in_base": only_base,
            "kind_changed": kind_changed}


def check_base(official: bytes, base_src_dir: Path, base: str) -> dict:
    """base_match() of the official exe against the exported src folder of the base commit."""
    return base_match(parse_pyz(parse_exe(official)), scan_tree(base_src_dir), base)


# ── PE CheckSum ───────────────────────────────────────────────────────────────────────────────────────────────────

def pe_layout(buf: bytes) -> dict:
    if buf[:2] != b"MZ":
        raise ValueError("no MZ header")
    e_lfanew = struct.unpack_from("<I", buf, 0x3C)[0]
    if buf[e_lfanew:e_lfanew + 4] != b"PE\0\0":
        raise ValueError("no PE signature")
    optional = e_lfanew + 24
    magic = struct.unpack_from("<H", buf, optional)[0]
    if magic not in (0x10B, 0x20B):
        raise ValueError(f"unknown optional header magic {magic:#x}")
    directories = optional + (112 if magic == 0x20B else 96)
    count = struct.unpack_from("<I", buf, directories - 4)[0]
    security = struct.unpack_from("<II", buf, directories + 8 * 4) if count > 4 else (0, 0)
    return {"checksum_offset": optional + 64, "pe32plus": magic == 0x20B, "security": security}


def pe_checksum(buf: bytes, checksum_offset: int) -> int:
    """CheckSumMappedFile: 16-bit one's-complement sum of the file without its CheckSum field, plus the file size."""
    if checksum_offset % 2:
        raise ValueError("odd CheckSum offset")
    words = array.array("H")
    words.frombytes(bytes(buf) + (b"\0" if len(buf) % 2 else b""))
    if sys.byteorder != "little":
        words.byteswap()
    total = sum(words) - words[checksum_offset // 2] - words[checksum_offset // 2 + 1]
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (total + len(buf)) & 0xFFFFFFFF


def os_checksum(path: Path) -> tuple[int, int, int] | None:
    """(return code, header CheckSum, computed CheckSum) from imagehlp!MapFileAndCheckSumW in System32, which maps the
    file as data; None off Windows."""
    if os.name != "nt":
        return None
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.GetSystemDirectoryW.argtypes = [wintypes.LPWSTR, wintypes.UINT]
    kernel32.GetSystemDirectoryW.restype = wintypes.UINT
    buffer = ctypes.create_unicode_buffer(260)
    if not kernel32.GetSystemDirectoryW(buffer, 260):
        return None
    function = ctypes.WinDLL(os.path.join(buffer.value, "imagehlp.dll")).MapFileAndCheckSumW
    function.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD)]
    function.restype = wintypes.DWORD
    header, computed = wintypes.DWORD(), wintypes.DWORD()
    code = function(str(path), ctypes.byref(header), ctypes.byref(computed))
    return code, header.value, computed.value


# ── gates ─────────────────────────────────────────────────────────────────────────────────────────────────────────

class Gate:
    def __init__(self, number: int):
        self.number, self.title, self.checks = number, GATE_TITLES[number], []

    def ok(self, msg: str) -> None:
        self.checks.append({"ok": True, "msg": msg})

    def bad(self, msg: str) -> None:
        self.checks.append({"ok": False, "msg": msg})

    @property
    def passed(self) -> bool:
        return bool(self.checks) and all(check["ok"] for check in self.checks)

    def as_dict(self) -> dict:
        return {"title": self.title, "ok": self.passed, "checks": self.checks}


def _short(names, limit: int = 8) -> str:
    names = list(names)
    return ", ".join(names[:limit]) + (f" (+{len(names) - limit} more)" if len(names) > limit else "")


def _gate1(gate: Gate, official: bytes, new: bytes, ao: dict, an: dict, po: dict, pn: dict, facts: dict) -> bool:
    """Returns whether PyInstaller's reader module (pyimod01_archive) is byte-identical to the official one."""
    try:
        co, cn = pe_layout(official)["checksum_offset"], pe_layout(new)["checksum_offset"]
    except (ValueError, struct.error) as exc:
        gate.bad(f"PE header: {exc}")
    else:
        if (ao["start"], co) != (an["start"], cn):
            gate.bad(f"the archive or the CheckSum field moved (archive at {ao['start']:,} -> {an['start']:,})")
        elif official[:co] + official[co + 4:ao["start"]] == new[:cn] + new[cn + 4:an["start"]]:
            gate.ok(f"PE image ({ao['start']:,} bytes in front of the archive) identical except the 4-byte "
                    f"CheckSum field")
        else:
            gate.bad("the PE image differs beyond the CheckSum field")
    if (ao["magic"], ao["pyver"], ao["pylib"]) == (an["magic"], an["pyver"], an["pylib"]):
        gate.ok("cookie magic, python version and python DLL name unchanged")
    else:
        gate.bad("cookie magic, python version or python DLL name changed")

    def shape(entries: list[dict]) -> list[tuple]:
        return [(e["name"], e["typ"], e["record"][TOC_RECORD.size:]) for e in entries]

    eo, en = ao["entries"], an["entries"]
    if shape(eo) == shape(en):
        gate.ok(f"{len(en)} CArchive entries: same names, order, typecodes and TOC name records")
    else:
        gate.bad("CArchive entry names, order, typecodes or TOC name records changed")
    new_by_name = {e["name"]: e for e in en}
    same, changed = [], []
    for a in eo:
        if a["typ"] == b"z":
            continue
        b = new_by_name.get(a["name"])
        if b is not None and (a["data"], a["clen"], a["ulen"], a["cflag"], a["typ"]) == \
                (b["data"], b["clen"], b["ulen"], b["cflag"], b["typ"]):
            same.append(a["name"])
        else:
            changed.append(a["name"])
    if changed:
        gate.bad(f"CArchive entries changed: {_short(changed)}")
    else:
        gate.ok(f"all {len(same)} CArchive entries other than PYZ.pyz byte-identical (data, sizes, compression "
                f"flag)")
    if po["entry"]["cflag"] != pn["entry"]["cflag"]:
        gate.bad("the PYZ entry's compression flag changed")
    if po["data"][:8] != pn["data"][:8]:
        gate.bad("PYZ magic or pyc magic changed")
    elif po["first"] != pn["first"] or po["data"][12:po["first"]] != pn["data"][12:pn["first"]]:
        gate.bad("the PYZ reserved header bytes or the offset of its first record changed")
    else:
        gate.ok(f"PYZ header identical apart from the TOC pointer (magic, pyc magic {pn['data'][4:8].hex()}, "
                f"{po['first'] - 12} reserved bytes, first record at offset {po['first']})")
    if po["kind"] != pn["kind"]:
        gate.bad(f"the PYZ TOC container changed ({po['kind']} -> {pn['kind']})")
    ro, rn = po["records"], pn["records"]
    nonsrc = [name for name in ro if not is_src(name)]
    changed_nonsrc = [name for name in nonsrc if rn.get(name) != ro[name]]
    added_nonsrc = [name for name in rn if not is_src(name) and name not in ro]
    if changed_nonsrc:
        gate.bad(f"{len(changed_nonsrc)} non-src PYZ entries changed or dropped: {_short(changed_nonsrc)}")
    if added_nonsrc:
        gate.bad(f"{len(added_nonsrc)} non-src PYZ entries added: {_short(added_nonsrc)}")
    if not changed_nonsrc and not added_nonsrc:
        gate.ok(f"all {len(nonsrc):,} non-src PYZ entries byte-identical (typecode and compressed record), none "
                f"added, none dropped")
    names_o = [name for name, *_ in po["items"]]
    names_n = [name for name, *_ in pn["items"]]
    if names_n[:len(names_o)] == names_o:
        gate.ok(f"the {len(names_o):,} official PYZ entries come first, in the official order "
                f"({len(names_o):,} -> {len(names_n):,} entries)")
    else:
        gate.bad("the official PYZ entries are not all kept in the official order")
    facts["carchive_entries"] = len(en)
    facts["pyz_entries"] = {"official": len(names_o), "new": len(names_n)}
    facts["non_src_pyz_entries_identical"] = len(nonsrc) - len(changed_nonsrc)
    facts["carchive_entries_identical"] = len(same)
    return "pyimod01_archive" in same


def _gate2(gate: Gate, po: dict, pn: dict, tree: dict, changes: dict, base: dict | None, facts: dict) -> dict:
    ro, rn = po["records"], pn["records"]
    official_src = {name: tc for name, (tc, _) in ro.items() if is_src(name)}
    new_src = {name: tc for name, (tc, _) in rn.items() if is_src(name)}
    removed = sorted(set(official_src) - set(new_src))
    kind_changed = sorted(n for n, tc in official_src.items() if n in new_src and new_src[n] != tc)
    kept = sorted(n for n, tc in official_src.items() if tc in CODE_KINDS and rn.get(n) == ro[n])
    recompiled = sorted(n for n, tc in official_src.items() if tc in CODE_KINDS and n in rn and rn[n] != ro[n])
    ns_changed = sorted(n for n, tc in official_src.items() if tc == PYZ_NSPKG and n in rn and rn[n] != ro[n])
    added = [name for name, *_ in pn["items"] if is_src(name) and name not in ro]
    added_code = [name for name in added if new_src[name] in CODE_KINDS]
    added_ns = [name for name in added if new_src[name] == PYZ_NSPKG]
    git_mod, git_add = changes["modified"], changes["added"]

    if base is None:
        gate.bad("base check not run: the base commit's src was not exported")
    elif base["base"] != changes["base"]:
        gate.bad(f"the base check is for {base['base'][:7]}, the git sets for {changes['base'][:7]}")
    elif base["ok"]:
        gate.ok(f"the base {base['base'][:7]} is the official exe's src: the same {base['official_src_entries']:,} "
                f"names and kinds, and all {base['code_records']:,} official code records == a fresh compile of the "
                f"base source (struct match without filenames)")
    else:
        details = [f"{label}: {_short(names, 4)}" for label, names in (
            ("only in the exe", base["only_in_exe"]), ("only in the base", base["only_in_base"]),
            ("kind changed", base["kind_changed"]), ("code differs", base["different"])) if names]
        gate.bad(f"the base {base['base'][:7]} is not the official exe's src ({base['identical']:,} of "
                 f"{base['code_records']:,} code records identical): " + "; ".join(details))
    if removed or changes["deleted"]:
        gate.bad(f"removed: {_short(removed + changes['deleted'])}")
    else:
        gate.ok(f"nothing removed: all {len(official_src):,} official src entries are in the new PYZ, and git lists "
                f"no deleted file under src")
    if kind_changed:
        gate.bad(f"kind (module/package/namespace) changed: {_short(kind_changed)}")
    if ns_changed:
        gate.bad(f"namespace records changed: {_short(ns_changed)}")
    cannot_carry = changes["other"] + changes["non_module"]
    if cannot_carry:
        gate.bad(f"changes under src that the exe cannot carry: {_short(cannot_carry)}")
    else:
        gate.ok(f"every change under src is a modified or added Python module ({len(git_mod)} modified, "
                f"{len(git_add)} added)")
    if recompiled == sorted(git_mod):
        gate.ok(f"recompiled ({len(recompiled)}) == the modules the commit modified under src ({len(git_mod)})")
    else:
        extra = sorted(set(recompiled) - set(git_mod))
        missing = sorted(set(git_mod) - set(recompiled))
        missing_kept = [name for name in missing if name in kept]
        missing_other = [name for name in missing if name not in kept]
        details = []
        if extra:
            details.append(f"recompiled but not modified by the commit: {_short(extra)}")
        if missing_kept:
            details.append(f"modified by the commit but the official record was kept, so the change leaves the "
                           f"compiled code as it was (comments or formatting only?): {_short(missing_kept)}")
        if missing_other:
            details.append(f"modified by the commit but not a recompiled record of the official PYZ: "
                           f"{_short(missing_other)}")
        gate.bad("recompiled != modified: " + "; ".join(details))
    if sorted(added_code) == sorted(git_add) and all(new_src[n] == git_add[n] for n in added_code):
        gate.ok(f"added ({len(added_code)}) == the modules the commit added under src ({len(git_add)}), same kinds")
    else:
        gate.bad(f"added != the commit's new modules: only in the exe {_short(sorted(set(added_code) - set(git_add)))}"
                 f"; only in git {_short(sorted(set(git_add) - set(added_code)))}")
    expected_ns = sorted(n for n, (tc, _) in tree.items() if tc == PYZ_NSPKG and n not in official_src)
    if sorted(added_ns) == expected_ns:
        gate.ok(f"added namespace folders ({len(added_ns)}) == the new folders without __init__.py that the added "
                f"modules imply ({len(expected_ns)})")
    else:
        gate.bad(f"added namespace folders {_short(sorted(added_ns))} != expected {_short(expected_ns)}")
    first = [name for name in FIRST_ADDED if name in added]
    if added == first + sorted(set(added) - set(first)):
        gate.ok(f"added entries in rebuild_exe_l10n.py's documented order ({', '.join(FIRST_ADDED)} first, then "
                f"sorted)")
    else:
        gate.bad("added entries are not in the documented order")
    facts["src"] = {"official_entries": len(official_src), "new_entries": len(new_src), "kept": len(kept),
                    "recompiled": recompiled, "added": added, "added_namespaces": added_ns, "removed": removed,
                    "namespace_entries": sum(1 for tc in new_src.values() if tc == PYZ_NSPKG)}
    facts["git"] = {"command": changes["command"], "base": changes["base"], "commit": changes["commit"],
                    "modified": sorted(git_mod), "added": sorted(git_add), "deleted": changes["deleted"],
                    "other": changes["other"], "non_module": changes["non_module"]}
    if base is not None:
        facts["base_vs_official"] = {
            "base": base["base"], "ok": base["ok"], "method": "names and kinds of the official PYZ's src entries == "
            "the base export's; each official src code record == compile() of the base source (struct match "
            "without filenames)", "official_src_entries": base["official_src_entries"],
            "base_src_names": base["base_src_names"], "code_records": base["code_records"],
            "identical": base["identical"], "different": len(base["different"]),
            "only_in_exe": base["only_in_exe"][:20], "only_in_base": base["only_in_base"][:20],
            "kind_changed": base["kind_changed"][:20], "examples": base["different"][:5]}
    return {"recompiled": recompiled, "added_code": added_code, "kept": kept}


def _gate3(gate: Gate, po: dict, pn: dict, tree: dict, sets: dict, full: bool, facts: dict) -> dict:
    ro, rn = po["records"], pn["records"]
    targets = set(sets["recompiled"]) | set(sets["added_code"])
    decoded: dict[str, types.CodeType] = {}
    undecodable: list[str] = []
    for name, typecode, _, _ in pn["items"]:
        if is_src(name) and typecode in CODE_KINDS:
            try:
                decoded[name] = load_record(rn[name][1])
            except (zlib.error, ValueError, EOFError, TypeError):
                undecodable.append(name)
    checked = sorted(decoded) if full else sorted(targets & set(decoded))
    identical: list[str] = []
    different: list[tuple[str, str]] = []
    missing: list[str] = []
    for name in checked:
        entry = tree.get(name)
        if entry is None or entry[1] is None or entry[0] != rn[name][0]:
            missing.append(name)
            continue
        try:
            fresh = compile(entry[1].read_bytes(), NEUTRAL_FILENAME, "exec", dont_inherit=True, optimize=0)
        except (SyntaxError, ValueError) as exc:
            different.append((name, f"{name}: the source does not compile ({exc.__class__.__name__})"))
            continue
        why = code_diff(decoded[name], fresh, name, filenames=False)
        if why:
            different.append((name, why))
        else:
            identical.append(name)
    t_identical = [name for name in identical if name in targets]
    t_problems = [why for name, why in different if name in targets] + \
        [f"{name}: no source in the export" for name in missing if name in targets] + \
        [f"{name}: record does not unmarshal" for name in sorted(targets & set(undecodable))]
    if not t_problems and len(t_identical) == len(targets):
        gate.ok(f"all {len(targets)} recompiled or added code objects == a fresh compile of the exported source "
                f"(CPython {platform.python_version()}, struct match without filenames)")
    else:
        gate.bad(f"recompiled or added code differs from the exported source: {_short(t_problems)}")
    absent = sorted(n for n, (tc, _) in tree.items() if tc in CODE_KINDS and n not in rn)
    if full:
        others = [why for name, why in different if name not in targets] + \
            [f"{name}: no source in the export" for name in missing if name not in targets] + \
            [f"{name}: record does not unmarshal" for name in undecodable if name not in targets] + \
            [f"{name}: module of the export is not in the exe" for name in absent]
        summary = (f"identical {len(identical)} | different {len(different)} | "
                   f"missing {len(missing) + len(undecodable) + len(absent)}")
        if others:
            gate.bad(f"full struct match against the commit: {summary}: {_short(others)}")
        else:
            gate.ok(f"full struct match of every src code entry against the commit: {summary} (the "
                    f"{len(identical) - len(t_identical):,} kept official records included)")
    elif absent:
        gate.bad(f"modules of the export missing from the exe: {_short(absent)}")
    filename_problems = []
    for name in sorted(targets & set(decoded)):
        style = build_filename(name, rn[name][0])
        if name in ro:
            try:
                official_names = code_filenames(load_record(ro[name][1]))
            except (zlib.error, ValueError, EOFError, TypeError):
                official_names = set()
            if official_names != {style}:
                filename_problems.append(f"{name}: official co_filename {sorted(official_names)} is not {style}")
                continue
        got = code_filenames(decoded[name])
        if got != {style}:
            filename_problems.append(f"{name}: co_filename {sorted(got)} != {style}")
    if filename_problems:
        gate.bad(f"co_filename: {_short(filename_problems)}")
    else:
        gate.ok(f"co_filename of the {len(targets)} recompiled or added modules follows the official build "
                f"(recompiled keep the official name, added use the same style, e.g. "
                f"{build_filename('src.ui.app', PYZ_MODULE)})")
    facts["struct_match"] = {"compiler": f"CPython {platform.python_version()}", "scope": "all src code entries"
                             if full else "recompiled and added only", "checked": len(checked),
                             "identical": len(identical), "different": len(different),
                             "missing": len(missing) + len(undecodable) + len(absent),
                             "targets": len(targets), "targets_identical": len(t_identical)}
    facts["_undecodable"] = undecodable
    return decoded


def _reader_check(gate: Gate, new_path: Path, an: dict, pn: dict, po: dict, decoded: dict) -> None:
    """PyInstaller's own ZlibArchiveReader (pyimod01_archive from the new exe, byte-identical to the official one)
    reads the new PYZ: same TOC, and extract() yields the expected code objects."""
    try:
        (m01,) = [entry for entry in an["entries"] if entry["name"] == "pyimod01_archive"]
        raw = zlib.decompress(m01["data"]) if m01["cflag"] else m01["data"]
        module = types.ModuleType("pyimod01_archive")
        exec(marshal.loads(raw), module.__dict__)      # PyInstaller's archive reader only (verified identical)
        reader = module.ZlibArchiveReader(f"{new_path}?{an['start'] + pn['entry']['off']}")
        if {name: tuple(value) for name, value in reader.toc.items()} != \
                {name: (tc, off, length) for name, tc, off, length in pn["items"]}:
            gate.bad("PyInstaller's reader sees a different PYZ TOC")
            return
        problems, read = [], 0
        for name, typecode, _, _ in pn["items"]:
            if not is_src(name):
                continue
            got = reader.extract(name)
            if typecode == PYZ_NSPKG:
                if got is not None:
                    problems.append(f"{name}: data for a namespace entry")
                continue
            expected = decoded.get(name)
            if not isinstance(got, types.CodeType) or expected is None or \
                    code_diff(got, expected, name, filenames=True):
                problems.append(f"{name}: extract() differs")
            else:
                read += 1
        sample = [name for name, tc, _, _ in po["items"][::97] if not is_src(name) and tc in CODE_KINDS]
        for name in sample:
            if not isinstance(reader.extract(name), types.CodeType):
                problems.append(f"{name}: extract() is not a code object")
        if problems:
            gate.bad(f"PyInstaller's reader: {_short(problems)}")
        else:
            gate.ok(f"PyInstaller's own reader (pyimod01_archive, identical to the official) reads the new PYZ: same "
                    f"TOC ({len(reader.toc):,} entries), extract() returns the expected code object for all {read:,} "
                    f"src modules and packages and for {len(sample)} sampled non-src modules")
    except Exception as exc:                          # noqa: BLE001 - any failure of the emulation fails the gate
        gate.bad(f"PyInstaller's reader failed: {exc!r}")


def _gate4(gate: Gate, official: bytes, official_path: Path, new: bytes, new_path: Path, ao: dict, an: dict,
           po: dict, pn: dict, decoded: dict, undecodable: list, reader: bool, reader_ok: bool, facts: dict) -> None:
    issues = an["issues"] + pn["issues"]
    if issues:
        gate.bad(f"archive layout: {_short(issues, 5)}")
    else:
        gate.ok(f"cookie at the end of the file; CArchive TOC parses ({len(an['entries'])} records, contiguous, TOC "
                f"right after the data); PYZ TOC parses ({len(pn['items']):,} records in a {pn['kind']}, unique "
                f"names, contiguous from offset {pn['first']}, TOC pointer right after the last record, read to "
                f"its end)")
    pylib = an["pylib"].rstrip(b"\0").decode("ascii", "replace")
    if an["pyver"] == 311 and pylib == "python311.dll":
        gate.ok("cookie: python 311, python311.dll")
    else:
        gate.bad(f"cookie: python {an['pyver']}, {pylib}")
    if pn["data"][4:8] == importlib.util.MAGIC_NUMBER:
        gate.ok(f"PYZ pyc magic {pn['data'][4:8].hex()} == CPython {platform.python_version()}'s (3.11 bytecode)")
    else:
        gate.bad(f"PYZ pyc magic {pn['data'][4:8].hex()} != {importlib.util.MAGIC_NUMBER.hex()}")
    src_code = [name for name, tc, _, _ in pn["items"] if is_src(name) and tc in CODE_KINDS]
    if undecodable:
        gate.bad(f"src records that do not unmarshal: {_short(undecodable)}")
    else:
        gate.ok(f"all {len(src_code):,} src code records decompress and unmarshal to code objects")
    namespaces = [(name, length) for name, tc, _, length in pn["items"] if is_src(name) and tc == PYZ_NSPKG]
    if any(length for _, length in namespaces):
        gate.bad("src namespace records with data")
    else:
        gate.ok(f"the {len(namespaces)} src namespace records are empty, as in the official build")
    try:
        lo, ln = pe_layout(official), pe_layout(new)
        stored_o = struct.unpack_from("<I", official, lo["checksum_offset"])[0]
        stored_n = struct.unpack_from("<I", new, ln["checksum_offset"])[0]
        computed_o = pe_checksum(official, lo["checksum_offset"])
        computed_n = pe_checksum(new, ln["checksum_offset"])
    except (ValueError, struct.error) as exc:
        gate.bad(f"PE header: {exc}")
        return
    if computed_o == stored_o:
        gate.ok(f"the CheckSum algorithm reproduces the official exe's stored value {stored_o:#010x}")
    else:
        gate.bad(f"CheckSum algorithm self-test failed on the official exe ({computed_o:#010x} != {stored_o:#010x})")
    if stored_n == computed_n and stored_n:
        gate.ok(f"new PE CheckSum {stored_n:#010x} == computed (CheckSumMappedFile algorithm)")
    else:
        gate.bad(f"new PE CheckSum wrong: stored {stored_n:#010x}, computed {computed_n:#010x}")
    os_new, os_official = os_checksum(new_path), os_checksum(official_path)
    if os_new is None or os_official is None:
        gate.bad("imagehlp!MapFileAndCheckSumW is not available")
    else:
        rc_n, header_n, comp_n = os_new
        rc_o, header_o, comp_o = os_official
        if rc_n == 0 and header_n == comp_n == stored_n and rc_o == 0 and header_o == comp_o == stored_o:
            gate.ok(f"imagehlp!MapFileAndCheckSumW agrees: new header {header_n:#010x} == computed {comp_n:#010x}; "
                    f"official header == computed {comp_o:#010x}")
        else:
            gate.bad(f"MapFileAndCheckSumW: new rc {rc_n} header {header_n:#010x} computed {comp_n:#010x}; official "
                     f"rc {rc_o} header {header_o:#010x} computed {comp_o:#010x}")
    if ln["security"][1] == 0 and lo["security"][1] == 0:
        gate.ok("no Authenticode certificate table in the official or the new exe (no signature to invalidate)")
    else:
        gate.bad(f"certificate table present (official {lo['security']}, new {ln['security']}): appending to a signed "
                 f"exe breaks its signature")
    facts["pe_checksum"] = {"official": f"{stored_o:#010x}", "new": f"{stored_n:#010x}",
                            "new_os": f"{os_new[2]:#010x}" if os_new else None}
    if reader:
        if reader_ok:
            _reader_check(gate, new_path, an, pn, po, decoded)
        else:
            gate.bad("PyInstaller's reader not run: pyimod01_archive is not byte-identical to the official one")


def run_gates(official: bytes, official_path: Path, new: bytes, new_path: Path, src_dir: Path, changes: dict,
              base: dict | None, *, full_struct: bool = True, reader: bool = True,
              tree_override: dict[str, Path] | None = None) -> dict:
    """The four release gates for new (at new_path) against the official exe, the exported src folder of the commit,
    its git change sets and check_base() of the base commit (None fails gate 2).
    Returns {"ok", "gates": {"1".."4": {"title", "ok", "checks"}}, "facts"}."""
    gates = {number: Gate(number) for number in (1, 2, 3, 4)}
    facts: dict = {}
    ao = parse_exe(official)
    po = parse_pyz(ao)
    if ao["issues"] or po["issues"]:
        raise ArchiveError("the official exe does not parse cleanly: " + "; ".join(ao["issues"] + po["issues"]))
    try:
        an = parse_exe(new)
        pn = parse_pyz(an)
    except (ArchiveError, ValueError, TypeError, EOFError, struct.error, zlib.error) as exc:
        gates[4].bad(f"the new exe does not parse: {exc}")
        for number in (1, 2, 3):
            gates[number].bad("not evaluated: the new exe does not parse")
        return _result(gates, facts)
    tree = scan_tree(src_dir)
    for name, path in (tree_override or {}).items():
        tree[name] = (tree[name][0], path)
    reader_ok = _gate1(gates[1], official, new, ao, an, po, pn, facts)
    sets = _gate2(gates[2], po, pn, tree, changes, base, facts)
    decoded = _gate3(gates[3], po, pn, tree, sets, full_struct, facts)
    undecodable = facts.pop("_undecodable")
    _gate4(gates[4], official, official_path, new, new_path, ao, an, po, pn, decoded, undecodable, reader, reader_ok,
           facts)
    return _result(gates, facts)


def _result(gates: dict, facts: dict) -> dict:
    return {"ok": all(gate.passed for gate in gates.values()),
            "gates": {str(number): gate.as_dict() for number, gate in gates.items()}, "facts": facts}


def format_gates(result: dict) -> str:
    lines = []
    for number, gate in result["gates"].items():
        lines.append(f"[gate {number}] {'PASS' if gate['ok'] else 'FAIL'}  {gate['title']}")
        for check in gate["checks"]:
            lines.append(f"    {'ok  ' if check['ok'] else 'FAIL'} {check['msg']}")
    return "\n".join(lines)


# ── self-test: every gate must be able to fail ────────────────────────────────────────────────────────────────────

def self_test(official: bytes, official_path: Path, new: bytes, new_path: Path, src_dir: Path, changes: dict,
              base: dict, base_src_dir: Path, workdir: Path) -> dict:
    """Run the gates on damaged copies of the verified exe and on wrong inputs; each case names the gates that must
    fail ("input": the input check must refuse).  Uses quick gates (no full struct match, no reader); copies go to
    workdir and are deleted."""
    an = parse_exe(new)
    pn = parse_pyz(an)
    po = parse_pyz(parse_exe(official))
    tree = scan_tree(src_dir)
    cases: list[dict] = []

    def run(label: str, must_fail: list[int], data: bytes | None = None, changes_: dict | None = None,
            override: dict | None = None, base_: dict | None = None) -> None:
        path = new_path
        if data is not None:
            path = workdir / "gate-self-test.exe"
            path.write_bytes(data)
        try:
            result = run_gates(official, official_path, new if data is None else data, path, src_dir,
                               changes if changes_ is None else changes_, base if base_ is None else base_,
                               full_struct=False, reader=False, tree_override=override)
        finally:
            if data is not None:
                path.unlink()
        failed = sorted(int(number) for number, gate in result["gates"].items() if not gate["ok"])
        cases.append({"case": label, "must_fail": must_fail, "failed": failed, "ok": set(must_fail) <= set(failed)})

    try:
        read_official(new_path)
        refused = []
    except Refused:
        refused = ["input"]
    cases.append({"case": "the rebuilt exe offered as the official exe (sha256 check)", "must_fail": ["input"],
                  "failed": refused, "ok": refused == ["input"]})

    def flipped(offset: int) -> bytes:
        buf = bytearray(new)
        buf[offset] ^= 0xFF
        return bytes(buf)

    victim = [e for e in an["entries"] if e["typ"] != b"z" and e["clen"] > 16][-1]
    run(f"one byte flipped in CArchive entry {victim['name']}", [1],
        flipped(an["start"] + victim["off"] + victim["clen"] // 2))
    if pn["entry"]["cflag"] == 0:
        name, _, off, length = next(item for item in pn["items"] if not is_src(item[0]) and item[3] > 64)
        run(f"one byte flipped in non-src PYZ record {name}", [1],
            flipped(an["start"] + pn["entry"]["off"] + off + length // 2))
    offset = pe_layout(new)["checksum_offset"]
    buf = bytearray(new)
    struct.pack_into("<I", buf, offset, (struct.unpack_from("<I", new, offset)[0] + 1) & 0xFFFFFFFF)
    run("PE CheckSum field + 1", [4], bytes(buf))
    buf = bytearray(new)
    struct.pack_into("!i", buf, an["cookie_pos"] + 20, 312)
    run("cookie python version 311 -> 312", [1, 4], bytes(buf))
    run("last byte cut off (the cookie is no longer at the end)", [4], new[:-1])
    kept = next(name for name, tc, _, _ in po["items"] if is_src(name) and tc in CODE_KINDS
                and name not in changes["modified"] and pn["records"].get(name) == po["records"][name])
    more = dict(changes, modified=dict(changes["modified"], **{kept: po["records"][kept][0]}))
    run(f"git diff names one more modified module ({kept})", [2], changes_=more)
    if changes["added"]:
        dropped = sorted(changes["added"])[-1]
        fewer = dict(changes, added={n: tc for n, tc in changes["added"].items() if n != dropped})
        run(f"git diff misses an added module ({dropped})", [2], changes_=fewer)
    if changes["modified"]:
        target = sorted(changes["modified"])[0]
        altered = workdir / "gate-self-test-source.py"
        altered.write_bytes(tree[target][1].read_bytes() + b"\n_ko240_gate_self_test = 1\n")
        try:
            run(f"exported source of {target} differs from its compiled record", [3], override={target: altered})
        finally:
            altered.unlink()
    base_tree = scan_tree(base_src_dir)
    target = next(name for name, tc, _, _ in po["items"] if is_src(name) and tc in CODE_KINDS
                  and name not in changes["modified"])
    altered = workdir / "gate-self-test-base.py"
    altered.write_bytes(base_tree[target][1].read_bytes() + b"\n_ko240_gate_self_test = 1\n")
    try:
        wrong_base = base_match(po, base_tree, base["base"], override={target: altered})
    finally:
        altered.unlink()
    run(f"the base export of {target} differs from the official record", [2], base_=wrong_base)
    return {"ok": bool(cases) and all(case["ok"] for case in cases), "cases": cases}


# ── command line ──────────────────────────────────────────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    require_interpreter()
    parser = argparse.ArgumentParser(description="Release gates for a rebuilt KO 2.4.0 NTE_Drive_Calc.exe.")
    parser.add_argument("--exe", required=True, help="the rebuilt exe to check (read only, never run)")
    parser.add_argument("--official", default=str(DEFAULT_OFFICIAL), help="the official 2.4.0 exe (sha256 3376f0cd...)")
    parser.add_argument("--repo", default=str(DEFAULT_REPO), help="the overlay repository (default WORK/overlay-240)")
    parser.add_argument("--commit", default="HEAD", help="the commit the exe was built from (default HEAD)")
    parser.add_argument("--base", default=DEFAULT_BASE, help="frozen upstream src commit (default a681cd9)")
    parser.add_argument("--json", help="write the results as JSON here (paths relative to WORK)")
    parser.add_argument("--self-test", action="store_true", help="also show that every gate can fail")
    args = parser.parse_args(argv)
    try:
        official_path = Path(args.official).resolve()
        official = read_official(official_path)
        new_path = Path(args.exe).resolve()
        new = new_path.read_bytes()
        repo = Path(args.repo).resolve()
        commit = resolve_commit(repo, args.commit)
        base = resolve_commit(repo, args.base)
        require_ancestor(repo, base, commit)
        changes = git_src_changes(repo, base, commit)
    except Refused as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 3
    except (OSError, GitError) as exc:
        print(f"ERROR: {scrub(str(exc))}", file=sys.stderr)
        return 2
    temp = Path(tempfile.mkdtemp(prefix="ko240-gates-"))
    try:
        export = export_src(repo, commit, temp / "export")
        export_src(repo, base, temp / "base")
        base_result = check_base(official, temp / "base" / "src", base)
        result = run_gates(official, official_path, new, new_path, temp / "export" / "src", changes, base_result)
        if args.self_test:
            result["self_test"] = self_test(official, official_path, new, new_path, temp / "export" / "src",
                                            changes, base_result, temp / "base" / "src", temp)
    except (ExportError, GitError, ArchiveError, OSError) as exc:
        print(f"ERROR: {scrub(str(exc))}", file=sys.stderr)
        return 2
    finally:
        shutil.rmtree(temp, ignore_errors=True)
    ok = result["ok"] and result.get("self_test", {"ok": True})["ok"]
    print(f"exe      {rel(new_path)}  sha256 {sha256_bytes(new)}  {len(new):,} bytes")
    print(f"official {rel(official_path)}  sha256 {OFFICIAL_SHA256}")
    print(f"commit   {commit} ({rel(repo)}), base {base}, src tree {export['src_tree']}")
    print(format_gates(result))
    for case in result.get("self_test", {}).get("cases", []):
        print(f"[self-test] {'ok  ' if case['ok'] else 'FAIL'} {case['case']}: must fail {case['must_fail']}, "
              f"failed {case['failed']}")
    print("GATES_OK" if ok else "GATES_FAILED")
    if args.json:
        write_json_checked(Path(args.json), {
            "exe": {"path": rel(new_path), "size": len(new), "sha256": sha256_bytes(new)},
            "official": {"path": rel(official_path), "sha256": OFFICIAL_SHA256},
            "commit": commit, "base": base, "repo": rel(repo), "src_export": export,
            "python": sys.version, "ok": ok, **result})
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
