"""Build the KO 2.4.0 patch installer from installer/setup_240.iss (ko-240-release, plan section E, task E1).

Steps
  1. Refuse any interpreter but base CPython 3.11.15 started with -I -B, and inputs the patch is not made for: an
     official app folder that is not the verified 2.4.0 one (exe 3376f0cd..., catalog
     _internal/assets/locales/zh-CN.json 9345ee65..., the 7 tutorial images, the icon), a patched exe that is an
     official or old exe or disagrees with the build_record.json next to it, a ko-KR.json that fails the upstream
     catalog rules against that catalog, Korean tutorial images that are not 7 PNG files distinct from the official
     ones, and docs that would put personal data into the installer.  A release build also refuses unfinished docs
     ({{...}} placeholders or TODO( lines), an exe whose build record is not a passed release build, and an Inno
     Setup other than the verified 6.7.3.
  2. Stage the payload in OUT/payload (exe, ko-KR.json, the select_locale marker, the 4 docs - for a rehearsal
     without docs, placeholders - g1..g7.png and app_icon.ico) with one fixed modification time.
  3. Compile with ISCC, passing every hash as a /D define: the release variant and, with --test-variant, the TEST
     variant (/DTestBuild=1) and the TEST_OLDVERHASH variant (/DTestBuild=1 /DTestOldVerHash=<sha256 of a fixed
     stand-in text>) that tests/installer/run_matrix.py runs.
  4. Check the preprocessed scripts (/DSavePreprocessed): TEST may differ from the release only in the
     PrivilegesRequired and OutputBaseFilename lines, TEST_OLDVERHASH from TEST only in OutputBaseFilename and
     HashOldVer; the [Code] hash constants must equal the computed hashes, the old-version list must be exactly the
     documented 16 hashes, and the dialog of an already patched folder must name its buttons with the Korean.isl
     captions ([예] reinstall, [아니요] restore, [취소] close; the docs tell users to press 아니요(N)).
     --check-reproducible (always on for a release) compiles the release variant a second time and requires identical
     bytes.
  5. Write build_record.json (inputs, defines, staged payload, Inno Setup version and file hashes, outputs with size
     and sha256, checks).  Paths are relative to WORK (the folder that holds ko-240-release); local folders in the
     ISCC logs become placeholders, and no file is written that would contain personal data.
No installer or exe is ever started: ISCC only compiles.

Determinism: the installer bytes depend only on the payload bytes, the payload modification time (fixed here:
SOURCE_DATE_EPOCH if set, else --source-date, default 2026-12-01T00:00:00Z; TimeStampsInUTC=yes keeps the build
computer's time zone out), setup_240.iss, the defines and the Inno Setup installation (ISCC, compiler DLLs, Setup
stubs, LZMA compressor, Korean.isl: recorded by version and hash).  Where the payload folder lies does not matter, and
the compile time is not embedded.  Not covered: another Inno Setup version or a changed Inno file, and Authenticode
signing, which the maintainer does afterwards (a signed file differs from the unsigned one and carries the time).

usage:
  <WORK>\\python\\cpython-3.11.15-windows-x86_64-none\\python.exe -I -B <WORK>\\ko-240-release\\tools\\build_installer_ko240.py
      --exe EXE (--pack FILE | --pack-commit REV) --out FOLDER [--official DIR] [--docs DIR] [--guides DIR]
      [--test-variant] [--purpose rehearsal|release] [--check-reproducible] [--iscc ISCC.EXE] [--source-date ISO]
      [--prev-patch SHA256 ...] [--pack-repo DIR] [--pack-path PATH] [--replace]
  --exe           the patched NTE_Drive_Calc.exe (e.g. build\\exe-rehearsal\\NTE_Drive_Calc.exe from build_exe_ko240.py)
  --pack          ko-KR.json to ship, or --pack-commit REV to read --pack-path (default packs/ko-KR.json) from that
                  commit of --pack-repo (default WORK\\l10n-240) with git, never from the working tree
  --official      default WORK\\official240\\app (the official 2.4.0 install, read only)
  --docs          default WORK\\ko-240-release\\docs\\payload (README.txt, LICENSE.txt, SOURCE_OFFER.txt, NOTICE.txt)
  --guides        default WORK\\NTE-Drive-Calc-Global\\config\\templates\\guide (the Korean tutorial images 1..7.png)
  --test-variant  also build ..._TEST.exe and ..._TEST_OLDVERHASH.exe for tests\\installer\\run_matrix.py
  --prev-patch    sha256 of an earlier KO patch exe for 2.4.0 (none for the first 2.4.0 release)
  --replace       overwrite this tool's earlier output in --out (--out may hold nothing else)

OUT afterwards: build_record.json, payload\\, preprocessed\\<variant>.iss, logs\\iscc-<variant>.log and the
installers NTE_Drive_Calc_2.4.0_KO_Patch_Setup[_TEST[_OLDVERHASH]].exe (only when every check passed).
exit status: 0 built and checked, 1 a compile or a check failed, 2 usage or environment error, 3 input refused.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import locale
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from string import Formatter

TOOLS_DIR = Path(__file__).resolve().parent
RELEASE_DIR = TOOLS_DIR.parent                 # ko-240-release
WORK = RELEASE_DIR.parent
SCRIPT = RELEASE_DIR / "installer" / "setup_240.iss"
DEFAULT_OFFICIAL = WORK / "official240" / "app"
DEFAULT_DOCS = RELEASE_DIR / "docs" / "payload"
DEFAULT_GUIDES = WORK / "NTE-Drive-Calc-Global" / "config" / "templates" / "guide"
DEFAULT_PACK_REPO = WORK / "l10n-240"
DEFAULT_PACK_PATH = "packs/ko-KR.json"
DEFAULT_SOURCE_DATE = "2026-12-01T00:00:00Z"

EXPECTED_PYTHON = (3, 11, 15)
MIN_ISCC = (6, 7, 0)
VERIFIED_ISCC = "6.7.3"
RELEASE = "v2.4.0-ko"
APP_VERSION = "2.4.0"
EXE_NAME = "NTE_Drive_Calc.exe"
OUTPUT_BASE = f"NTE_Drive_Calc_{APP_VERSION}_KO_Patch_Setup"
RECORD_NAME = "build_record.json"
PACK_NAME = "ko-KR.json"
PACK_LOCALE = "ko-KR"
MARKER_NAME = "select_locale"
MARKER_BYTES = b"ko-KR\r\n"                     # setup_240.iss and the exe only test that the file exists
ICON_NAME = "app_icon.ico"
DOC_NAMES = ("README.txt", "LICENSE.txt", "SOURCE_OFFER.txt", "NOTICE.txt")
GUIDE_COUNT = 7
MANIFEST_NAMES = ("distribution.json", "release-files.json")
TEST_OLDVER_TEXT = ("KO 2.4.0 patch installer test: stand-in for an older NTE_Drive_Calc.exe. "
                    "It is never run.\r\n")

OFFICIAL_EXE_SHA256 = "3376f0cd526ea4b376600d53f756f2131e51991fef4c9a8e2b7c6da2ccd5eb83"
OFFICIAL_CATALOG_SHA256 = "9345ee65e7cc7c96c259529f8b099c50d769c57eb8d8093498596c6eb2e62878"
OFFICIAL_ICON_SHA256 = "20389ec46a66e0131e46d94b8f2a96c0039444d62b9c574f585a9d465b99ec56"
OFFICIAL_GUIDE_SHA256 = (                      # _internal/config/templates/guide/1..7.png (= upstream 5a9e554 blobs)
    "a1533cedc3851e1205ff7e04db621fcc8cf026350f440a911e8fffca35c1f070",
    "4ad210d888a80bdadc77d7acab876ff5e13344bba169517da21deef6ee5bbdaf",
    "d031d0bf39bbc0cb39cd6e4b834bfd4152686498a74c76412e93ae0df73ba5b2",
    "7b81ee4cf422fdd9a4660535c0873ab6de26398b2844483a7d61f4eb89eb72e5",
    "cb7b812f3c470536bcec1c45f38e5c58b255e03e0dbdcef506323ad2278fa954",
    "f09d0bf18ad1cce643470497618968866bf007d00ce88de962e4bce922ecf10b",
    "3b2858473e8fc36dbdf04dd566ea152b20dce3e0b524126af254f48f5ad1edff",
)
OLD_VERSIONS = (                               # OldVerList: refused with "update to the official 2.4.0 first"
    ("b9e2ffe49bd238b6d55932e395da2f7f09e14778ed134290c3229beae3db40c9", "official 2.3.0 (before the upstream replaced it)"),
    ("505950ca2261902df6c78a61c3f17c6e756b82bb9309689ac08114c4f3a1cbbf", "official 2.3.0 (after the replacement)"),
    ("37b5e2da2754c5f0cde1ba61d5e0ba10ffa9e58d91e7d6349f8f2eb0121f3c24", "KO 2.3.0 (ko)"),
    ("7df136920e2c1ccdda9a0b805c33f829e87ab526f2f228a4d16dce9368bc0c9c", "KO 2.3.0 (ko.1)"),
    ("3375bf292af5d1346b61dbdd3d81b1f8ffaf2c72cb989bf2a27bdf251b30e81a", "KO 2.3.0 (ko.2)"),
    ("efea6e8107c3ada4a19b898bd78756957925824e7ee2b933837c8c6cbd53e2df", "KO 2.3.0 (ko4, never released)"),
    ("63a10097c65f002969c7fda4c37a661f0691eb1223cd92f41eef277c28f22cec", "2.2.x official or KO patch"),
    ("7273d344e5ae046d95d8900e06f61fd2a6d2653234c5071ffb10ec36fb87ee69", "2.2.x official or KO patch"),
    ("2193227bbfaf2f89b9252d564ad958b0a195fa4f9188dec77c64d4d1cd2025d0", "2.2.x official or KO patch"),
    ("70fd920f72745336f7947b843926f06c80684aaf999be4ecd4fb2c09de515978", "2.2.x official or KO patch"),
    ("8c28f2c91af587d53d894f372728dcaf1f5e724890840b75b99d471bf00fb556", "2.2.x official or KO patch"),
    ("7f1874a4125f65e0f1a73c2ccb895af5818f8b45aadf3b397a4910c9628908f2", "2.2.x official or KO patch"),
    ("5b8fa8d2b7580bacd494c0f71e76d7b05cf1bee4f9b94bb945993a2e1c69e8c3", "official 2.3.1"),
    ("5392858a1e920dd05f437efb1730ba40619b80eb459bc181e11777973581aea1", "KO 2.3.1 (10-08 update)"),
    ("b2757a3e37995e445e87fcd64365d91bf9ca58388f6364fe03cc0a61a43d9d8a", "KO 2.3.1 (10-07 update)"),
    ("5b3e9cdd33e55560680224f23b62c9d202df74f89b5d6bb73ee777f5976b33f5", "KO 2.3.1 (first release)"),
)
VARIANTS = ("release", "TEST", "TEST_OLDVERHASH")
SUFFIX = {"release": "", "TEST": "_TEST", "TEST_OLDVERHASH": "_TEST_OLDVERHASH"}
OUT_NAMES = {"payload", "preprocessed", "logs", "repro", RECORD_NAME} | {
    f"{OUTPUT_BASE}{suffix}.exe" for suffix in SUFFIX.values()}
INNO_FILE_PATTERN = re.compile(r".*\.(exe|dll|e32|e64|isl|bmp|ico)$", re.IGNORECASE)
_SHA256 = re.compile(r"[0-9a-f]{64}")


class Refused(Exception):
    """An input is not the one the patch installer is built from."""


class BuildError(RuntimeError):
    """The environment or a tool failed."""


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
        raise BuildError(f"refusing to write {path.name}: it would contain personal data ({', '.join(kinds)})")
    path.write_text(text, encoding="utf-8", newline="\n")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git(repo: Path, *args: str) -> bytes:
    """Run a read-only git command; BuildError on failure."""
    cmd = ["git", "--no-pager", "--no-optional-locks", "-c", "core.quotepath=off", "-C", str(repo), *args]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BuildError(f"git {args[0]} could not run: {type(exc).__name__}") from exc
    if result.returncode:
        lines = result.stderr.decode("utf-8", "replace").strip().splitlines()
        raise BuildError(f"git {args[0]} failed (exit {result.returncode}): {scrub(lines[-1] if lines else '')}")
    return result.stdout


def git_file_state(path: Path) -> dict | None:
    """Whether a file in a git work tree equals its blob at HEAD (None outside a work tree or without commits)."""
    try:
        top = Path(git(path.parent, "rev-parse", "--show-toplevel").decode("utf-8").strip()).resolve()
        relative = path.resolve().relative_to(top).as_posix()
        head = git(top, "rev-parse", "--verify", "HEAD").decode("ascii").strip()
        blob = git(top, "rev-parse", "--verify", f"HEAD:{relative}").decode("ascii").strip()
        local = git(top, "hash-object", "--no-filters", "--", relative).decode("ascii").strip()
    except (BuildError, ValueError, OSError):
        return None
    return {"repo": rel(top), "head": head, "path": relative, "blob_at_head": blob, "same_as_head": blob == local}


# ── the upstream catalog rules (5a9e554 src/domain/localization/catalog.py make_catalog and
#    src/integrations/preferences/locale_files.py read_catalog_file + json_store.py decode_json) ──────────────────

BASE_LOCALE = "zh-CN"
CATALOG_ID = "nte-ui"
FORMAT_VERSION = 1
MAX_CATALOG_MESSAGES = 16384
MAX_CATALOG_BYTES = 4 * 1024 * 1024
_LOCALE = re.compile(r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*")
_KEY = re.compile(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+")
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class CatalogError(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def valid_locale(value: object) -> bool:
    if not isinstance(value, str) or len(value) > 40 or not _LOCALE.fullmatch(value):
        return False
    parts = value.split("-")
    canonical = [parts[0]]
    for part in parts[1:]:
        if parts[0] == "qps":
            canonical.append(part.lower())
        elif len(part) == 4 and part.isalpha():
            canonical.append(part.title())
        elif len(part) == 2 and part.isalpha():
            canonical.append(part.upper())
        else:
            canonical.append(part.lower())
    return value == "-".join(canonical)


def parameter_names(text: str) -> frozenset[str]:
    names = set()
    try:
        for _literal, field, spec, conversion in Formatter().parse(text):
            if field is None:
                continue
            if not _NAME.fullmatch(field) or spec or conversion:
                raise CatalogError("invalid_placeholder")
            names.add(field)
    except ValueError as exc:
        if isinstance(exc, CatalogError):
            raise
        raise CatalogError("invalid_placeholder") from exc
    return frozenset(names)


def decode_catalog(data: bytes) -> object:
    if len(data) > MAX_CATALOG_BYTES:
        raise CatalogError("too_large")

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise CatalogError("duplicate_key")
            result[key] = value
        return result

    def reject(_value):
        raise CatalogError("invalid_json")

    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject)
    except CatalogError:
        raise
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise CatalogError("invalid_json") from exc


def make_catalog(payload: object, *, base: dict | None = None) -> dict:
    fields = {"format_version", "catalog_id", "locale", "display_name", "messages"}
    if not isinstance(payload, dict) or set(payload) != fields:
        raise CatalogError("invalid_schema")
    if type(payload["format_version"]) is not int or payload["format_version"] != FORMAT_VERSION:
        raise CatalogError("unsupported_format")
    if payload["catalog_id"] != CATALOG_ID:
        raise CatalogError("incompatible_catalog")
    locale_tag = payload["locale"]
    name = payload["display_name"]
    if not valid_locale(locale_tag) or not isinstance(name, str) or not name.strip() or len(name) > 80 \
            or "\n" in name or "\r" in name:
        raise CatalogError("invalid_locale")
    source = payload["messages"]
    if not isinstance(source, dict) or len(source) > MAX_CATALOG_MESSAGES:
        raise CatalogError("invalid_messages")
    messages = dict(base["messages"]) if base else {}
    parameters = dict(base["parameters"]) if base else {}
    for key, text in source.items():
        if not isinstance(key, str) or not _KEY.fullmatch(key) or not isinstance(text, str) or len(text) > 4096:
            raise CatalogError("invalid_message")
        names = parameter_names(text)
        if base is not None:
            if key not in base["messages"]:
                raise CatalogError("unknown_key")
            if names != base["parameters"][key]:
                raise CatalogError("parameter_mismatch")
        messages[key], parameters[key] = text, names
    if base is None and (locale_tag != BASE_LOCALE or not messages):
        raise CatalogError("invalid_base")
    if base is not None and locale_tag == BASE_LOCALE:
        raise CatalogError("reserved_locale")
    return {"locale": locale_tag, "display_name": name, "messages": messages, "parameters": parameters,
            "own_messages": len(source)}


# ── inputs ────────────────────────────────────────────────────────────────────────────────────────────────────────

def check_official(folder: Path) -> dict:
    """The verified official 2.4.0 install: exe, catalog, tutorial images, icon; no distribution manifests."""
    exe = folder / EXE_NAME
    if not exe.is_file():
        raise Refused(f"{rel(folder)} has no {EXE_NAME}")
    found = {
        "exe": (exe, OFFICIAL_EXE_SHA256),
        "catalog": (folder / "_internal" / "assets" / "locales" / "zh-CN.json", OFFICIAL_CATALOG_SHA256),
        "icon": (folder / "_internal" / "assets" / ICON_NAME, OFFICIAL_ICON_SHA256),
    }
    info: dict = {"path": rel(folder)}
    for key, (path, expected) in found.items():
        if not path.is_file():
            raise Refused(f"{rel(path)} is missing")
        digest = sha256_file(path)
        if digest != expected:
            raise Refused(f"{rel(path)} has sha256 {digest}; the verified official 2.4.0 file is {expected}")
        info[f"{key}_sha256"] = digest
    guides = []
    for index, expected in enumerate(OFFICIAL_GUIDE_SHA256, 1):
        path = folder / "_internal" / "config" / "templates" / "guide" / f"{index}.png"
        digest = sha256_file(path) if path.is_file() else "missing"
        if digest != expected:
            raise Refused(f"{rel(path)}: sha256 {digest}; the official 2.4.0 image is {expected}")
        guides.append(digest)
    info["guide_sha256"] = guides
    present = [name for name in MANIFEST_NAMES if (folder / name).exists()]
    if present:
        raise Refused(f"{rel(folder)} has {', '.join(present)}: not an official installed copy")
    info["manifests_absent"] = list(MANIFEST_NAMES)
    return info


def check_exe(path: Path, purpose: str) -> tuple[bytes, dict]:
    """The patched exe: a PE file that is neither official nor old, consistent with its build record."""
    if not path.is_file():
        raise Refused(f"--exe {rel(path)} does not exist")
    data = path.read_bytes()
    digest = sha256_bytes(data)
    if data[:2] != b"MZ":
        raise Refused(f"--exe {rel(path)} is not a Windows executable")
    if digest == OFFICIAL_EXE_SHA256:
        raise Refused(f"--exe {rel(path)} is the official 2.4.0 exe, not a patched one")
    old = dict(OLD_VERSIONS)
    if digest in old:
        raise Refused(f"--exe {rel(path)} is an old exe ({old[digest]})")
    info: dict = {"path": rel(path), "size": len(data), "sha256": digest, "build_record": None}
    record_path = path.parent / RECORD_NAME
    if record_path.is_file():
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise Refused(f"{rel(record_path)} cannot be read: {type(exc).__name__}") from exc
        output = record.get("output") or {}
        recorded = output.get("sha256")
        if recorded != digest:
            raise Refused(f"{rel(path)} has sha256 {digest}, its {RECORD_NAME} says {recorded}")
        commit = record.get("commit") or {}
        info["build_record"] = {"path": rel(record_path), "ok": record.get("ok"), "purpose": record.get("purpose"),
                                "release": record.get("release"), "commit": commit.get("sha"),
                                "repo": commit.get("repo"), "sha256_matches": True}
    if purpose == "release":
        built = info["build_record"]
        if not built or built["ok"] is not True or built["purpose"] != "release":
            raise Refused(f"a release needs an exe from a passed release build (build_exe_ko240.py --purpose release);"
                          f" {rel(path)} has {'no build record' if not built else 'purpose ' + str(built['purpose'])}")
    return data, info


def read_pack(args) -> tuple[bytes, dict]:
    """ko-KR.json from a file, or from a commit with git (the committed blob, checked against its object id)."""
    if args.pack:
        path = Path(args.pack).resolve()
        if not path.is_file():
            raise Refused(f"--pack {rel(path)} does not exist")
        data = path.read_bytes()
        return data, {"source": "file", "path": rel(path), "shown": rel(path), "git": git_file_state(path)}
    repo = Path(args.pack_repo).resolve()
    commit = git(repo, "rev-parse", "--verify", "--end-of-options", args.pack_commit + "^{commit}").decode(
        "ascii").strip()
    blob = git(repo, "rev-parse", "--verify", f"{commit}:{args.pack_path}").decode("ascii").strip()
    data = git(repo, "cat-file", "blob", blob)
    fmt = git(repo, "rev-parse", "--show-object-format").decode("ascii").strip() or "sha1"
    object_hash = hashlib.new(fmt)
    object_hash.update(b"blob %d\0" % len(data))
    object_hash.update(data)
    if object_hash.hexdigest() != blob:
        raise BuildError(f"{args.pack_path} at {commit[:7]}: content does not match its git object id")
    subject = git(repo, "log", "-1", "--format=%s", commit).decode("utf-8", "replace").strip()
    return data, {"source": "git", "repo": rel(repo), "commit": commit, "subject": subject,
                  "path": args.pack_path, "blob": blob, "shown": f"{rel(repo)}@{commit[:7]}:{args.pack_path}"}


def check_pack(data: bytes, catalog_path: Path, info: dict) -> dict:
    """The upstream rules for a local language pack, against the official catalog it was made for."""
    if data[:3] == b"\xef\xbb\xbf":
        raise Refused("ko-KR.json starts with a UTF-8 BOM; upstream decode_json rejects it")
    try:
        base = make_catalog(decode_catalog(catalog_path.read_bytes()))
        pack = make_catalog(decode_catalog(data), base=base)
    except CatalogError as exc:
        raise Refused(f"ko-KR.json fails the upstream catalog rules: {exc.code}") from exc
    if pack["locale"] != PACK_LOCALE:
        raise Refused(f"ko-KR.json declares locale {pack['locale']!r}; the file name needs {PACK_LOCALE!r} "
                      "(upstream LocaleFiles.load: locale_mismatch)")
    info.update({"size": len(data), "sha256": sha256_bytes(data), "locale": pack["locale"],
                 "display_name": pack["display_name"], "messages": pack["own_messages"],
                 "base_messages": len(base["messages"]),
                 "rules": "upstream 5a9e554 make_catalog(pack, base=zh-CN) + read_catalog_file (<= 4 MiB, "
                          "strict UTF-8 without BOM, no duplicate keys, no NaN/Infinity)"})
    return info


def check_guides(folder: Path) -> tuple[list[Path], dict]:
    """The 7 Korean tutorial images: PNG files, distinct, none of them an official image."""
    paths, digests, files = [], [], {}
    for index in range(1, GUIDE_COUNT + 1):
        path = folder / f"{index}.png"
        if not path.is_file():
            raise Refused(f"{rel(path)} is missing")
        data = path.read_bytes()
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            raise Refused(f"{rel(path)} is not a PNG file")
        digest = sha256_bytes(data)
        if digest in OFFICIAL_GUIDE_SHA256:
            raise Refused(f"{rel(path)} is an official (Chinese) tutorial image, not a Korean one")
        paths.append(path)
        digests.append(digest)
        files[path.name] = {"size": len(data), "sha256": digest, "git": git_file_state(path)}
    if len(set(digests)) != GUIDE_COUNT:
        raise Refused(f"the Korean tutorial images in {rel(folder)} are not 7 different files")
    return paths, {"path": rel(folder), "files": files}


_UNRESOLVED = re.compile(r"\{\{[A-Z0-9_]+\}\}")


def check_docs(folder: Path, purpose: str, warnings: list[str]) -> tuple[dict[str, bytes], dict]:
    """The 4 docs for {app}\\ko_patch: all from --docs, or (rehearsal only, --docs empty or absent) placeholders."""
    present = [name for name in DOC_NAMES if (folder / name).is_file()]
    if present and len(present) != len(DOC_NAMES):
        missing = [name for name in DOC_NAMES if name not in present]
        raise Refused(f"{rel(folder)} has only some of the docs (missing {', '.join(missing)})")
    if not present:
        if purpose == "release":
            raise Refused(f"a release needs the docs in {rel(folder)}: {', '.join(DOC_NAMES)}")
        warnings.append(f"no docs in {rel(folder)}: rehearsal placeholders were staged instead")
        docs = {}
        for name in DOC_NAMES:
            text = (f"리허설용 자리 표시 파일입니다. 출시본에는 docs/payload/{name} 이 들어갑니다.\r\n"
                    f"(rehearsal placeholder: the release build ships docs/payload/{name})\r\n")
            docs[name] = b"\xef\xbb\xbf" + text.encode("utf-8")
        return docs, {"source": "placeholders", "path": rel(folder),
                      "files": {name: {"size": len(data), "sha256": sha256_bytes(data)} for name, data in docs.items()}}
    docs, files, unfinished = {}, {}, []
    for name in DOC_NAMES:
        data = (folder / name).read_bytes()
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise Refused(f"{rel(folder / name)} is not UTF-8") from exc
        kinds = personal_data_kinds(text)
        if kinds:
            raise Refused(f"{rel(folder / name)} contains personal data ({', '.join(kinds)})")
        markers = sorted(set(_UNRESOLVED.findall(text)))
        todo = sum(1 for line in text.splitlines() if "TODO(" in line)
        if markers or todo:
            unfinished.append(f"{name}: {', '.join(markers + ([f'{todo} TODO( lines'] if todo else []))}")
        crlf = data.count(b"\r\n")
        files[name] = {"size": len(data), "sha256": sha256_bytes(data), "bom": data[:3] == b"\xef\xbb\xbf",
                       "line_endings": "CRLF" if crlf and crlf == data.count(b"\n") else
                                       ("LF" if not crlf else "mixed"),
                       "unresolved": markers, "todo_lines": todo, "git": git_file_state(folder / name)}
        docs[name] = data
    if unfinished:
        if purpose == "release":
            raise Refused("the docs are not final: " + "; ".join(unfinished))
        warnings.append("docs not final (a release build refuses them): " + "; ".join(unfinished))
    return docs, {"source": "docs", "path": rel(folder), "files": files}


def source_epoch(value: str | None) -> tuple[int, str]:
    env = os.environ.get("SOURCE_DATE_EPOCH")
    if env:
        if not env.isdigit():
            raise Refused("SOURCE_DATE_EPOCH must be a whole number of seconds")
        stamp = int(env)
        origin = "SOURCE_DATE_EPOCH"
    else:
        text = value or DEFAULT_SOURCE_DATE
        try:
            moment = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError as exc:
            raise Refused(f"--source-date {text!r} is not an ISO date") from exc
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=datetime.timezone.utc)
        stamp = int(moment.timestamp())
        origin = "--source-date" if value else "default"
    if not 315532800 <= stamp <= 4102444800:            # 1980..2100: FAT and Inno time limits
        raise Refused("the payload time must lie between 1980 and 2100")
    iso = datetime.datetime.fromtimestamp(stamp, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return stamp, f"{iso} ({origin})"


# ── output folder, staging, ISCC ─────────────────────────────────────────────────────────────────────────────────

def _inside(path: Path, folder: Path) -> bool:
    return path == folder or path.is_relative_to(folder)


def prepare_out(out: Path, replace: bool, protected: list[Path]) -> None:
    """Create (or, with --replace, empty) the output folder; refuse anything that could touch other files."""
    anchor = Path(out.anchor)
    if out == anchor:
        raise Refused("--out cannot be a drive root")
    missing, probe = None, out
    while not probe.exists():
        missing, probe = probe, probe.parent
    if missing is not None and missing.parent == anchor:
        raise Refused("--out would create a folder at a drive root")
    if "program files" in str(out).lower():
        raise Refused("--out cannot be under Program Files")
    for folder in protected:
        if _inside(out, folder) or _inside(folder, out):
            raise Refused(f"--out overlaps {rel(folder)}")
    if out.exists():
        if not out.is_dir():
            raise Refused(f"--out is a file: {rel(out)}")
        present = sorted(entry.name for entry in out.iterdir())
        unknown = [name for name in present if name not in OUT_NAMES]
        if unknown:
            raise Refused(f"{rel(out)} holds files this tool did not write: {', '.join(unknown[:5])}")
        if present and not replace:
            raise Refused(f"{rel(out)} already holds a build; pass --replace to overwrite it")
        for name in present:
            target = out / name
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
    out.mkdir(parents=True, exist_ok=True)


def stage(payload: Path, files: list[tuple[str, bytes, str]], stamp: int) -> list[dict]:
    """Write the payload files, give them all the same modification time, and read each back."""
    payload.mkdir()
    staged = []
    for name, data, source in files:
        target = payload / name
        with open(target, "xb") as handle:
            handle.write(data)
        os.utime(target, ns=(stamp * 1_000_000_000, stamp * 1_000_000_000))
        digest = sha256_file(target)
        if digest != sha256_bytes(data):
            raise BuildError(f"staged {name} does not read back as written")
        staged.append({"name": name, "size": len(data), "sha256": digest, "source": source})
    return staged


def find_iscc(value: str | None) -> Path:
    if value:
        path = Path(value).resolve()
        if not path.is_file():
            raise BuildError(f"--iscc {rel(path)} does not exist")
        return path
    roots = [os.environ.get("LOCALAPPDATA", "") and Path(os.environ["LOCALAPPDATA"]) / "Programs",
             os.environ.get("ProgramFiles(x86)", "") and Path(os.environ["ProgramFiles(x86)"]),
             os.environ.get("ProgramFiles", "") and Path(os.environ["ProgramFiles"])]
    for root in roots:
        if root:
            path = Path(root) / "Inno Setup 6" / "ISCC.exe"
            if path.is_file():
                return path
    raise BuildError("ISCC.exe (Inno Setup 6.7 or later) was not found; pass --iscc")


def inno_files(iscc: Path) -> dict:
    """Hashes of the Inno Setup files that go into or make the installer (compiler, stubs, LZMA, languages)."""
    folder = iscc.parent
    korean = folder / "Languages" / "Korean.isl"
    if not korean.is_file():
        raise BuildError("the Inno Setup installation has no Languages\\Korean.isl")
    files = {path.name: sha256_file(path) for path in sorted(folder.iterdir())
             if path.is_file() and INNO_FILE_PATTERN.fullmatch(path.name)}
    files["Languages/Korean.isl"] = sha256_file(korean)
    return files


def decode_console(raw: bytes) -> str:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode(locale.getpreferredencoding(False), "replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


_ENGINE = re.compile(r"Compiler engine version: Inno Setup (\d+)\.(\d+)\.(\d+)")
_WARNING = re.compile(r"^\s*(warning|hint)\b", re.IGNORECASE)


def run_iscc(iscc: Path, out_dir: Path, defines: list[tuple[str, str]], preprocessed: Path, log: Path,
             label: str) -> dict:
    """One ISCC compile of setup_240.iss into out_dir; the scrubbed output goes to log."""
    command = [str(iscc), f"/O{out_dir}", *(f"/D{key}={value}" for key, value in defines),
               f"/DSavePreprocessed={preprocessed}", str(SCRIPT)]
    shown = " ".join([rel(iscc), f"/O{rel(out_dir)}", *(f"/D{key}={value}" for key, value in defines),
                      f"/DSavePreprocessed={rel(preprocessed)}", rel(SCRIPT)])
    started = time.monotonic()
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=str(SCRIPT.parent),
                                timeout=1800)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BuildError(f"ISCC could not run ({label}): {type(exc).__name__}") from exc
    seconds = round(time.monotonic() - started, 1)
    text = scrub(decode_console(result.stdout))
    write_text_checked(log, f"# command: {shown}\n# exit {result.returncode}, {seconds} s\n{text}")
    engine = _ENGINE.search(text)
    lines = [line.rstrip() for line in text.splitlines() if line.strip()]
    return {"label": label, "returncode": result.returncode, "seconds": seconds, "command": shown,
            "log": rel(log), "version": ".".join(engine.groups()) if engine else None,
            "warnings": [line.strip() for line in lines if _WARNING.match(line)],
            "tail": lines[-6:]}


# ── preprocessed-script checks ───────────────────────────────────────────────────────────────────────────────────

def read_lines(path: Path) -> list[str]:
    return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n").split("\n")


def line_diff(a: list[str], b: list[str]) -> list[tuple[str, str]] | None:
    """The changed line pairs of two scripts with the same line count (None if the counts differ)."""
    if len(a) != len(b):
        return None
    return [(x, y) for x, y in zip(a, b) if x != y]


def expect_diff(name: str, a: list[str], b: list[str], allowed: list[tuple[str, str]]) -> dict:
    pairs = line_diff(a, b)
    if pairs is None:
        return {"name": name, "ok": False, "detail": f"line counts differ ({len(a)} and {len(b)})"}
    ok = sorted(pairs) == sorted(allowed)
    shown = [f"{x.strip()} -> {y.strip()}" if len(x) + len(y) < 300 else f"{x.strip()[:60]}... -> {y.strip()[:60]}..."
             for x, y in pairs]
    return {"name": name, "ok": ok, "detail": f"{len(pairs)} line(s) differ: " + " | ".join(shown)}


_CONST = re.compile(r"^\s*(Hash\w+)\s*=\s*'([^']*)';\s*$")


def code_constants(lines: list[str]) -> dict[str, str]:
    found: dict[str, str] = {}
    for line in lines:
        match = _CONST.match(line)
        if match:
            found[match.group(1)] = match.group(2)
    return found


def static_checks(lines: list[str], defines: dict[str, str]) -> list[dict]:
    """[Code] constants of the preprocessed release script against the computed hashes and the documented lists."""
    constants = code_constants(lines)
    expected = {"HashOrig": defines["OrigList"], "HashPatch": defines["PatchHash"],
                "HashPrevPatch": defines["PrevPatchList"], "HashOldVer": defines["OldVerList"],
                "HashCatalog": defines["CatalogHash"], "HashPack": defines["PackHash"],
                "HashGuideKo": defines["GuideKoList"], "HashGuideZh": defines["GuideZhList"]}
    checks = [{"name": f"[Code] {key} = computed value", "ok": constants.get(key) == value,
               "detail": "equal" if constants.get(key) == value else f"script has {constants.get(key)!r}"}
              for key, value in expected.items()]
    old = constants.get("HashOldVer", "").split(",")
    documented = [sha for sha, _label in OLD_VERSIONS]
    checks.append({"name": "old-version list is exactly the documented 16 hashes",
                   "ok": len(old) == 16 and len(set(old)) == 16 and set(old) == set(documented),
                   "detail": f"{len(old)} hashes, {len(set(old) & set(documented))} of them documented"})
    lists = {key: set(filter(None, constants.get(key, "").split(","))) for key in expected}
    overlap = [f"{a}/{b}" for i, a in enumerate(("HashOrig", "HashPatch", "HashPrevPatch", "HashOldVer"))
               for b in ("HashOrig", "HashPatch", "HashPrevPatch", "HashOldVer")[i + 1:] if lists[a] & lists[b]]
    checks.append({"name": "exe hash lists do not overlap", "ok": not overlap,
                   "detail": "no overlap" if not overlap else "overlap: " + ", ".join(overlap)})
    checks.append({"name": "Korean and official tutorial image lists do not overlap",
                   "ok": not (lists["HashGuideKo"] & lists["HashGuideZh"]), "detail": "checked"})
    for key, value in (("PrivilegesRequired", "admin"), ("OutputBaseFilename", OUTPUT_BASE),
                       ("Uninstallable", "no")):
        present = f"{key}={value}" in lines
        checks.append({"name": f"release script has {key}={value}", "ok": present,
                       "detail": "present" if present else "missing"})
    return checks


_ISL_BUTTON = re.compile(r"^(ButtonYes|ButtonNo|ButtonCancel)=(.*?)\s*$", re.MULTILINE)
_ACCELERATOR = re.compile(r"\(&\w\)$|&")
CURRENT_DIALOG = (("ButtonYes", "다시 설치"), ("ButtonNo", "원본(중국어)으로 복원"), ("ButtonCancel", "닫기"))


def dialog_checks(lines: list[str], korean_isl: Path) -> list[dict]:
    """The dialog of an already patched folder ([예] reinstall / [아니요] restore / [취소] close) names each choice
    with the caption Korean.isl gives its button, without the accelerator (ButtonNo=아니요(&N) -> [아니요])."""
    captions = {key: _ACCELERATOR.sub("", value) for key, value in
                _ISL_BUTTON.findall(korean_isl.read_bytes().decode("utf-8-sig"))}
    script = "\n".join(lines)
    checks = []
    for key, action in CURRENT_DIALOG:
        caption = captions.get(key, "")
        found = bool(caption) and re.search(rf"'\[{re.escape(caption)}\] +{re.escape(action)}'", script) is not None
        checks.append({"name": f"'current' dialog labels a choice with the Korean.isl {key} caption",
                       "ok": found, "detail": f"[{caption}] {action}" + ("" if found else ": not in the script")})
    return checks


# ── main ──────────────────────────────────────────────────────────────────────────────────────────────────────────

def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build and check the KO 2.4.0 patch installer.")
    parser.add_argument("--exe", required=True, help="the patched NTE_Drive_Calc.exe (read only, never run)")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--pack", help="ko-KR.json to ship")
    source.add_argument("--pack-commit", help="read --pack-path from this commit of --pack-repo instead")
    parser.add_argument("--pack-repo", default=str(DEFAULT_PACK_REPO), help="default WORK/l10n-240")
    parser.add_argument("--pack-path", default=DEFAULT_PACK_PATH, help="default packs/ko-KR.json")
    parser.add_argument("--official", default=str(DEFAULT_OFFICIAL), help="the official 2.4.0 app folder")
    parser.add_argument("--docs", default=str(DEFAULT_DOCS), help="README.txt, LICENSE.txt, SOURCE_OFFER.txt, NOTICE.txt")
    parser.add_argument("--guides", default=str(DEFAULT_GUIDES), help="folder with the Korean 1.png..7.png")
    parser.add_argument("--out", required=True, help="output folder (new, empty, or this tool's output with --replace)")
    parser.add_argument("--test-variant", action="store_true", help="also build the TEST and TEST_OLDVERHASH variants")
    parser.add_argument("--purpose", choices=("rehearsal", "release"), default="rehearsal",
                        help="recorded in build_record.json; release adds the stricter checks (default rehearsal)")
    parser.add_argument("--check-reproducible", action="store_true",
                        help="compile the release variant twice and require identical bytes (always on for release)")
    parser.add_argument("--iscc", help="ISCC.exe (default: Inno Setup 6 under LocalAppData or Program Files)")
    parser.add_argument("--source-date", help=f"payload file time, ISO (default {DEFAULT_SOURCE_DATE}; "
                                              "SOURCE_DATE_EPOCH wins)")
    parser.add_argument("--prev-patch", action="append", default=[], metavar="SHA256",
                        help="an earlier KO patch exe for 2.4.0 (repeatable; none for the first release)")
    parser.add_argument("--replace", action="store_true", help="overwrite this tool's earlier output in --out")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    require_interpreter()
    for stream in (sys.stdout, sys.stderr):     # a redirected console uses the ANSI code page: never fail on Hangul
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    args = parse_args(argv)
    started = time.monotonic()
    warnings: list[str] = []
    try:
        if not SCRIPT.is_file():
            raise BuildError(f"{rel(SCRIPT)} is missing")
        for value in args.prev_patch:
            if not _SHA256.fullmatch(value):
                raise Refused(f"--prev-patch {value!r} is not a lowercase sha256")
        official_dir = Path(args.official).resolve()
        official = check_official(official_dir)
        exe_path = Path(args.exe).resolve()
        exe_data, exe_info = check_exe(exe_path, args.purpose)
        if exe_info["build_record"] is None:
            warnings.append(f"{rel(exe_path)} has no {RECORD_NAME} next to it (fine for a rehearsal)")
        elif exe_info["build_record"]["ok"] is not True:
            raise Refused(f"the build record of {rel(exe_path)} says the exe build did not pass")
        catalog_path = official_dir / "_internal" / "assets" / "locales" / "zh-CN.json"
        pack_data, pack_info = read_pack(args)
        pack_info = check_pack(pack_data, catalog_path, pack_info)
        if pack_info["messages"] != pack_info["base_messages"]:
            warnings.append(f"ko-KR.json has {pack_info['messages']} of the {pack_info['base_messages']} catalog "
                            "keys; the rest fall back to Chinese")
        guides_dir = Path(args.guides).resolve()
        guide_paths, guides_info = check_guides(guides_dir)
        docs_dir = Path(args.docs).resolve()
        docs, docs_info = check_docs(docs_dir, args.purpose, warnings)
        stamp, stamp_text = source_epoch(args.source_date)
        iscc = find_iscc(args.iscc)
        inno = inno_files(iscc)
        out = Path(args.out).resolve()
        protected = [SCRIPT.parent, TOOLS_DIR, official_dir, exe_path.parent, guides_dir, docs_dir]
        if args.pack:
            protected.append(Path(args.pack).resolve().parent)
        else:
            protected.append(Path(args.pack_repo).resolve())
        prepare_out(out, args.replace, protected)
    except Refused as exc:
        print(f"REFUSED: {scrub(str(exc))}", file=sys.stderr)
        return 3
    except (BuildError, OSError) as exc:
        print(f"ERROR: {scrub(str(exc))}", file=sys.stderr)
        return 2

    reproducible = args.check_reproducible or args.purpose == "release"
    variants = list(VARIANTS) if args.test_variant else ["release"]
    problems: list[str] = []
    checks: list[dict] = []
    results: list[dict] = []
    staged: list[dict] = []
    defines: dict[str, str | None] = {}
    version: str | None = None
    payload = out / "payload"
    logs = out / "logs"
    pre = out / "preprocessed"
    test_oldver = TEST_OLDVER_TEXT.encode("ascii")
    try:
        icon = official_dir / "_internal" / "assets" / ICON_NAME
        files = [(EXE_NAME, exe_data, exe_info["path"]), (PACK_NAME, pack_data, pack_info["shown"]),
                 (MARKER_NAME, MARKER_BYTES, "generated (the patched exe only tests that it exists)")]
        files += [(name, docs[name], f"{docs_info['path']}/{name}" if docs_info["source"] == "docs"
                   else "generated placeholder") for name in DOC_NAMES]
        files += [(f"g{index}.png", path.read_bytes(), rel(path)) for index, path in enumerate(guide_paths, 1)]
        files.append((ICON_NAME, icon.read_bytes(), rel(icon)))
        staged = stage(payload, files, stamp)
        digest = {entry["name"]: entry["sha256"] for entry in staged}
        defines = {
            "Payload": None,
            "OrigList": official["exe_sha256"],
            "PatchHash": exe_info["sha256"],
            "PrevPatchList": ",".join(args.prev_patch),
            "OldVerList": ",".join(sha for sha, _label in OLD_VERSIONS),
            "CatalogHash": official["catalog_sha256"],
            "PackHash": digest[PACK_NAME],
            "GuideKoList": ",".join(digest[f"g{index}.png"] for index in range(1, GUIDE_COUNT + 1)),
            "GuideZhList": ",".join(official["guide_sha256"]),
        }
        try:                                    # relative to installer\ keeps local folders out of every output
            defines["Payload"] = os.path.relpath(payload, SCRIPT.parent)
        except ValueError:
            defines["Payload"] = str(payload)
        logs.mkdir()
        pre.mkdir()
        extra = {"release": [], "TEST": [("TestBuild", "1")],
                 "TEST_OLDVERHASH": [("TestBuild", "1"), ("TestOldVerHash", sha256_bytes(test_oldver))]}
        compiled: dict[str, Path] = {}
        for name in variants:
            target = out / f"{OUTPUT_BASE}{SUFFIX[name]}.exe"
            result = run_iscc(iscc, out, list(defines.items()) + extra[name], pre / f"{name}.iss",
                              logs / f"iscc-{name}.log", name)
            result["variant"] = name
            result["extra_defines"] = [f"{key}={value}" for key, value in extra[name]]
            result["preprocessed"] = rel(pre / f"{name}.iss")
            if result["returncode"] != 0 or not target.is_file():
                problems.append(f"{name}: ISCC exit {result['returncode']}, see {result['log']}")
            else:
                compiled[name] = target
                result.update({"output": target.name, "size": target.stat().st_size,
                               "sha256": sha256_file(target)})
            if result["warnings"]:
                problems.append(f"{name}: ISCC reported {len(result['warnings'])} warning(s)")
            if (pre / f"{name}.iss").is_file():
                result["preprocessed_sha256"] = sha256_file(pre / f"{name}.iss")
            results.append(result)
            if result["returncode"] != 0:
                break
        version = next((r["version"] for r in results if r["version"]), None)
        if version is None:
            problems.append("the ISCC output names no compiler engine version")
        elif tuple(map(int, version.split("."))) < MIN_ISCC:
            problems.append(f"Inno Setup {version} is older than {'.'.join(map(str, MIN_ISCC))}")
        elif version != VERIFIED_ISCC:
            (problems if args.purpose == "release" else warnings).append(
                f"Inno Setup {version}: the script was verified with {VERIFIED_ISCC}")

        texts = {name: read_lines(pre / f"{name}.iss") for name in variants if (pre / f"{name}.iss").is_file()}
        if "release" in texts:
            checks += static_checks(texts["release"], defines)
            checks += dialog_checks(texts["release"], iscc.parent / "Languages" / "Korean.isl")
        if "release" in texts and "TEST" in texts:
            checks.append(expect_diff(
                "TEST differs from release only in PrivilegesRequired and OutputBaseFilename",
                texts["release"], texts["TEST"],
                [("PrivilegesRequired=admin", "PrivilegesRequired=lowest"),
                 (f"OutputBaseFilename={OUTPUT_BASE}", f"OutputBaseFilename={OUTPUT_BASE}_TEST")]))
        if "TEST" in texts and "TEST_OLDVERHASH" in texts:
            old_line = next((line for line in texts["TEST"] if _CONST.match(line)
                             and _CONST.match(line).group(1) == "HashOldVer"), "")
            checks.append(expect_diff(
                "TEST_OLDVERHASH differs from TEST only in OutputBaseFilename and HashOldVer (+ the test hash)",
                texts["TEST"], texts["TEST_OLDVERHASH"],
                [(f"OutputBaseFilename={OUTPUT_BASE}_TEST", f"OutputBaseFilename={OUTPUT_BASE}_TEST_OLDVERHASH"),
                 (old_line, old_line.replace("';", "," + sha256_bytes(test_oldver) + "';"))]))
        for name, lines in texts.items():           # the saved scripts may be shared: same personal-data rule
            text = "\n".join(lines)
            if personal_data_kinds(text):
                write_text_checked(pre / f"{name}.iss", text)
        if reproducible and "release" in compiled:
            again_dir = out / "repro"
            again_dir.mkdir()
            again = run_iscc(iscc, again_dir, list(defines.items()), again_dir / "release.iss",
                             logs / "iscc-release-again.log", "release (second compile)")
            target = again_dir / f"{OUTPUT_BASE}.exe"
            same = again["returncode"] == 0 and target.is_file() and sha256_file(target) == sha256_file(
                compiled["release"])
            checks.append({"name": "release variant compiled twice gives identical bytes", "ok": same,
                           "detail": f"second compile exit {again['returncode']}, "
                                     + ("identical" if same else "different or missing")})
            shutil.rmtree(again_dir)
        problems += [f"check failed: {check['name']} ({check['detail']})" for check in checks if not check["ok"]]
    except (BuildError, OSError) as exc:
        problems.append(f"error: {scrub(str(exc))}")

    ok = not problems
    if not ok:                                  # an installer that failed a check is never left behind
        for suffix in SUFFIX.values():
            (out / f"{OUTPUT_BASE}{suffix}.exe").unlink(missing_ok=True)
        for result in results:
            result.pop("output", None)
    record = {
        "format": 1,
        "record": "KO 2.4.0 patch installer build (ko-240-release/tools/build_installer_ko240.py)",
        "release": RELEASE,
        "purpose": args.purpose,
        "built_utc": utc_now(),
        "paths": "relative to WORK, the folder that holds ko-240-release",
        "ok": ok,
        "problems": problems,
        "warnings": warnings,
        "duration_seconds": round(time.monotonic() - started, 1),
        "inputs": {"exe": exe_info, "pack": pack_info, "official": official, "guides": guides_info,
                   "docs": docs_info},
        "tools": {
            "python": {"version": platform.python_version(), "implementation": platform.python_implementation(),
                       "path": rel(sys.executable), "flags": "-I -B"},
            "iscc": {"path": rel(iscc), "version": version,
                     "verified_version": VERIFIED_ISCC, "files": inno},
            "build_installer_ko240": {"path": rel(Path(__file__)), "sha256": sha256_file(Path(__file__))},
            "setup_240_iss": {"path": rel(SCRIPT), "sha256": sha256_file(SCRIPT), "git": git_file_state(SCRIPT)},
        },
        "payload": {"folder": rel(payload), "mtime_utc": stamp_text, "files": staged},
        "defines": defines,
        "old_versions": [{"sha256": sha, "label": label} for sha, label in OLD_VERSIONS],
        "test_oldver": {"text": TEST_OLDVER_TEXT, "encoding": "ascii", "sha256": sha256_bytes(test_oldver),
                        "used_by": "TEST_OLDVERHASH (/DTestOldVerHash) and run_matrix.py T4b"},
        "variants": results,
        "checks": checks,
        "determinism": {
            "reproducible_check": "on" if reproducible else "off (pass --check-reproducible)",
            "fixed": ["payload bytes and one fixed payload file time (TimeStampsInUTC=yes)",
                      "setup_240.iss and the defines", "Payload passed relative to installer\\ when possible"],
            "not_fixed": ["the Inno Setup installation (version and file hashes recorded under tools.iscc)",
                          "Authenticode signing, done by the maintainer after the build"],
        },
    }
    try:
        write_text_checked(out / RECORD_NAME, json.dumps(record, ensure_ascii=False, indent=1) + "\n")
    except (BuildError, OSError) as exc:
        print(f"ERROR: {scrub(str(exc))}", file=sys.stderr)
        return 2

    for result in results:
        size = f"{result['size']:,} bytes  sha256 {result['sha256']}" if "sha256" in result and ok else "not kept"
        print(f"{result['variant']:<16} exit {result['returncode']}  {result['seconds']:>6} s  "
              f"{result.get('output', '-')}  {size}")
        for line in result["tail"][-3:]:
            print(f"    | {line}")
    for check in checks:
        print(f"[{'ok  ' if check['ok'] else 'FAIL'}] {check['name']}: {check['detail']}")
    for warning in warnings:
        print(f"warning: {scrub(warning)}")
    for problem in problems:
        print(f"PROBLEM: {scrub(problem)}")
    print(f"record   {rel(out / RECORD_NAME)}")
    print("INSTALLER_BUILD_OK" if ok else "INSTALLER_BUILD_FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
