"""Scenario matrix for the KO 2.4.0 patch installer (ko-240-release, plan section E, task E1).

What it runs: NTE_Drive_Calc_2.4.0_KO_Patch_Setup_TEST.exe (and, for T4b, ..._TEST_OLDVERHASH.exe) from the output
folder of tools/build_installer_ko240.py --test-variant.  The TEST variant is the release script with
PrivilegesRequired=lowest and another output name (the build checks that on the preprocessed scripts), so it runs
without UAC against skeleton installs in C:\\Temp\\nte_ko240_setup_test\\<scenario>\\.  A skeleton holds only the files
the installer reads or writes, copied from WORK\\official240\\app and the build payload (plus the official 2.3.1 and
Global 2.3.7 exes for T4a and T6).  No skeleton exe is ever started.  The installer is started only as
  <installer> /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG="<root>\\logs\\<run>.log" /TARGET="<folder>" [/RESTORE]
always with /TARGET, so it never looks for a real installation.  <folder> is the scenario folder as a Windows path;
T11b passes it as a plain string with forward slashes and a trailing slash, which setup_240.iss must normalise.

Checks per run: the exit code (0 for an install; not 0 for a refusal and for /RESTORE, which ends in InitializeSetup),
every file of the scenario folder against the expected state (named hashes from build_record.json; a file that is not
named must be unchanged, so a refused run must change nothing), the 'KO patch:' log lines in order plus lines that
must not appear, and that nothing outside the scenario folder changed: the rest of the root, the build and input
folders, and the real install and data folders whether they exist or not (Program Files, Program Files (x86) and
LocalAppData\\Programs\\NTE Drive Calc, LocalAppData\\NTE Drive Calc).  Close NTE Drive Calc before a run.
Static check T4c: the old-version list of the build record and of the release, TEST and TEST_OLDVERHASH scripts is
exactly the documented 16 hashes (+ the test hash for TEST_OLDVERHASH).

usage:
  <WORK>\\python\\cpython-3.11.15-windows-x86_64-none\\python.exe -I -B <WORK>\\ko-240-release\\tests\\installer\\run_matrix.py
      [--plan | --self-test] [--build DIR] [--only T1,T5a] [--official DIR] [--official231 EXE] [--global237 EXE]
      [--timeout SECONDS]
  (no mode)    run the scenarios; writes C:\\Temp\\nte_ko240_setup_test\\results.json and summary.txt
  --plan       print the scenarios and the exact commands; runs nothing and writes nothing
  --self-test  build every skeleton and run every check on fake after-states (a simulated installer, also broken
               ones that the checks must catch) in a new folder under the system temp folder (never C:\\Temp),
               then delete it; no installer is run
  --build      default WORK\\ko-240-release\\build\\installer-rehearsal
  --official231 default WORK\\official\\app\\NTE_Drive_Calc.exe, --global237 default WORK\\NTE_Drive_Calc_237.exe
exit status: 0 everything passed, 1 a scenario or check failed, 2 usage or environment error.
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable

TESTS_DIR = Path(__file__).resolve().parent
RELEASE_DIR = TESTS_DIR.parents[1]              # tests/installer -> tests -> ko-240-release
WORK = RELEASE_DIR.parent
DEFAULT_BUILD = RELEASE_DIR / "build" / "installer-rehearsal"
DEFAULT_OFFICIAL = WORK / "official240" / "app"
DEFAULT_OFFICIAL231 = WORK / "official" / "app" / "NTE_Drive_Calc.exe"
DEFAULT_GLOBAL237 = WORK / "NTE_Drive_Calc_237.exe"
ROOT = Path("C:/Temp/nte_ko240_setup_test")
ROOT_MARK = ".nte_ko240_matrix"
EXPECTED_PYTHON = (3, 11, 15)
OUTPUT_BASE = "NTE_Drive_Calc_2.4.0_KO_Patch_Setup"
INSTALLERS = {"TEST": f"{OUTPUT_BASE}_TEST.exe", "TEST_OLDVERHASH": f"{OUTPUT_BASE}_TEST_OLDVERHASH.exe"}
SWITCHES = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART"
OFFICIAL231_SHA256 = "5b8fa8d2b7580bacd494c0f71e76d7b05cf1bee4f9b94bb945993a2e1c69e8c3"
GLOBAL237_SHA256 = "edf815960aa8aa3f3a46c813d9e543bd5f9c3d9c7e848daae45eeab4faac6a63"
DOCUMENTED_OLD = {                               # kept apart from the build script on purpose (T4c compares the two)
    "b9e2ffe49bd238b6d55932e395da2f7f09e14778ed134290c3229beae3db40c9": "official 2.3.0 (before the replacement)",
    "505950ca2261902df6c78a61c3f17c6e756b82bb9309689ac08114c4f3a1cbbf": "official 2.3.0 (after the replacement)",
    "37b5e2da2754c5f0cde1ba61d5e0ba10ffa9e58d91e7d6349f8f2eb0121f3c24": "KO 2.3.0 (ko)",
    "7df136920e2c1ccdda9a0b805c33f829e87ab526f2f228a4d16dce9368bc0c9c": "KO 2.3.0 (ko.1)",
    "3375bf292af5d1346b61dbdd3d81b1f8ffaf2c72cb989bf2a27bdf251b30e81a": "KO 2.3.0 (ko.2)",
    "efea6e8107c3ada4a19b898bd78756957925824e7ee2b933837c8c6cbd53e2df": "KO 2.3.0 (ko4, never released)",
    "63a10097c65f002969c7fda4c37a661f0691eb1223cd92f41eef277c28f22cec": "2.2.x",
    "7273d344e5ae046d95d8900e06f61fd2a6d2653234c5071ffb10ec36fb87ee69": "2.2.x",
    "2193227bbfaf2f89b9252d564ad958b0a195fa4f9188dec77c64d4d1cd2025d0": "2.2.x",
    "70fd920f72745336f7947b843926f06c80684aaf999be4ecd4fb2c09de515978": "2.2.x",
    "8c28f2c91af587d53d894f372728dcaf1f5e724890840b75b99d471bf00fb556": "2.2.x",
    "7f1874a4125f65e0f1a73c2ccb895af5818f8b45aadf3b397a4910c9628908f2": "2.2.x",
    "5b8fa8d2b7580bacd494c0f71e76d7b05cf1bee4f9b94bb945993a2e1c69e8c3": "official 2.3.1",
    "5392858a1e920dd05f437efb1730ba40619b80eb459bc181e11777973581aea1": "KO 2.3.1 (10-08 update)",
    "b2757a3e37995e445e87fcd64365d91bf9ca58388f6364fe03cc0a61a43d9d8a": "KO 2.3.1 (10-07 update)",
    "5b3e9cdd33e55560680224f23b62c9d202df74f89b5d6bb73ee777f5976b33f5": "KO 2.3.1 (first release)",
}
DOCS = ("README.txt", "LICENSE.txt", "SOURCE_OFFER.txt", "NOTICE.txt")
NUMS = range(1, 8)
INTERNAL = "_internal/config/templates"         # skeleton paths (forward slashes)
DATA = "config/templates"
P_INT = "_internal\\config\\templates"           # the same places as setup_240.iss logs them
P_DATA = "config\\templates"
CATALOG = "_internal/assets/locales/zh-CN.json"
PREFS = "config/global_ui_preferences.json"
PACK = "config/locales/ko-KR.json"
RESTORED = "ko_patch/restored_locale"           # written by a restore that changed the locale ko-KR -> zh-CN
LOG_CATALOG = "_internal\\assets\\locales\\zh-CN.json"
RESTORED_MARKER = b"ko-KR -> zh-CN\r\n"         # the bytes setup_240.iss writes (it only tests that the file exists)

# Stand-in contents written by this harness (never run, never published)
UNKNOWN_EXE = b"MZ" + bytes(62) + b"KO 2.4.0 installer matrix: an exe the installer does not know. Never run.\r\n"
OLD_DOC = b"KO 2.3.1 patch document (stand-in written by run_matrix.py)\r\n"
USER_LOG = b"2026-12-01 00:00:00 a user log line (stand-in written by run_matrix.py)\r\n"
USER_PROFILE = b'{\n  "name": "matrix stand-in account"\n}\n'
USER_PNG = b"\x89PNG\r\n\x1a\n" + b"a user's own tutorial image (stand-in written by run_matrix.py)"
USER_TXT = b"a user file in a folder without NTE_Drive_Calc.exe (stand-in)\r\n"
USER_PACK_EN = b'{\n  "stand-in": "a user-installed en-US.json"\n}\n'
USER_PACK_KO = b'{\n  "stand-in": "a ko-KR.json the user edited after installing"\n}\n'
OLD_PACK_KO = b'{\n  "stand-in": "an older ko-KR.json"\n}\n'
MANIFEST = b'{\n  "stand-in": "a portable build manifest"\n}\n'
PREFS_PLAIN = b'{\n  "ui_scale": 100\n}\n'
PREFS_KO = b'{\n  "ui_scale": 100,\n  "locale": "ko-KR"\n}\n'
PREFS_ZH = b'{\n  "ui_scale": 100,\n  "locale": "zh-CN"\n}\n'
PREFS_ZH_ONLY = b'{\n  "locale": "zh-CN"\n}\n'
PREFS_EN_UI = b'{\n  "ui_scale": 100,\n  "locale": "en-US"\n}\n'
PREFS_CRLF_KO = b'{\r\n  "theme": "dark",\r\n  "locale": "ko-KR"\r\n}\r\n'
PREFS_CRLF_ZH = b'{\r\n  "theme": "dark",\r\n  "locale": "zh-CN"\r\n}\r\n'
PREFS_MINIFIED = b'{"locale": "ko-KR", "theme": "dark"}'
PREFS_TWICE = b'{\n  "recent": {\n    "locale": "ko-KR"\n  },\n  "locale": "ko-KR"\n}\n'
PREFS_EN = b'{\n  "locale": "en-US"\n}\n'
PREFS_LARGE = b'{\n  "locale": "ko-KR",\n  "pad": "' + b"x" * 70000 + b'"\n}\n'
PREFS_ARRAY = b'[\n  "locale"\n]\n'


class Stop(Exception):
    """The harness cannot run (usage, environment, inputs)."""


# ── helpers ───────────────────────────────────────────────────────────────────────────────────────────────────────

def require_interpreter() -> None:
    problems = []
    if platform.python_implementation() != "CPython" or tuple(sys.version_info[:3]) != EXPECTED_PYTHON:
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
    """Relative to WORK for reports; a path elsewhere keeps only its name unless it is under the test root."""
    real = Path(os.path.realpath(path))
    try:
        return real.relative_to(Path(os.path.realpath(WORK))).as_posix()
    except ValueError:
        return str(real) if str(real).lower().startswith(str(ROOT).lower()) else "<outside WORK>/" + real.name


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _path_pattern(path: str) -> re.Pattern:
    parts = [re.escape(part) for part in re.split(r"[\\/]+", path) if part]
    return re.compile(r"[\\/]+".join(parts), re.IGNORECASE)


def scrub(text: str) -> str:
    """WORK, the temp folder and the home folder become placeholders (results never carry local account paths)."""
    pairs: dict[str, str] = {}
    for path, label in ((os.path.realpath(WORK), "WORK"), (str(WORK), "WORK"),
                        (os.path.realpath(tempfile.gettempdir()), "<temp>"), (tempfile.gettempdir(), "<temp>"),
                        (os.path.realpath(Path.home()), "<home>"), (str(Path.home()), "<home>")):
        if len(path) > 3:
            pairs.setdefault(path, label)
    for path in sorted(pairs, key=len, reverse=True):
        text = _path_pattern(path).sub(lambda _match, label=pairs[path]: label, text)
    return text


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def expand(spec: dict) -> dict:
    """Keys and string values with {n} stand for the 7 tutorial images."""
    out: dict = {}
    for key, value in spec.items():
        if "{n}" in key:
            for n in NUMS:
                out[key.format(n=n)] = value.format(n=n) if isinstance(value, str) else value
        else:
            out[key] = value
    return out


def remove_tree(path: Path) -> None:
    def retry(func, target, _info):
        os.chmod(target, stat.S_IWRITE)
        func(target)
    for attempt in range(5):
        if not path.exists():
            return
        try:
            shutil.rmtree(path, onerror=retry)
        except OSError:
            if attempt == 4:
                raise
            time.sleep(1)


# ── named contents ────────────────────────────────────────────────────────────────────────────────────────────────

class Inputs:
    """Named file contents: where each comes from and its sha256 (from build_record.json, checked on the files)."""

    def __init__(self) -> None:
        self.paths: dict[str, Path] = {}
        self.data: dict[str, bytes] = {}
        self.hashes: dict[str, str] = {}

    def add_file(self, name: str, path: Path, expected: str | None) -> None:
        if not path.is_file():
            raise Stop(f"{name}: {rel(path)} is missing")
        digest = sha256_file(path)
        if expected is not None and digest != expected:
            raise Stop(f"{name}: {rel(path)} has sha256 {digest}, expected {expected}")
        self.paths[name], self.hashes[name] = path, digest

    def add_bytes(self, name: str, data: bytes) -> None:
        self.data[name], self.hashes[name] = data, sha256_bytes(data)

    def sha(self, value) -> str:
        return sha256_bytes(value) if isinstance(value, bytes) else self.hashes[value]

    def write(self, value, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, bytes):
            target.write_bytes(value)
        elif value in self.paths:
            shutil.copyfile(self.paths[value], target)
        else:
            target.write_bytes(self.data[value])

    def fmt(self, folder: Path) -> dict[str, str]:
        names = {key: value for key, value in self.hashes.items() if re.fullmatch(r"[a-z_0-9]+", key)}
        return {**names, "folder": str(folder)}


def load_record(build: Path) -> dict:
    path = build / "build_record.json"
    if not path.is_file():
        raise Stop(f"{rel(path)} is missing: build with tools/build_installer_ko240.py --test-variant first")
    record = json.loads(path.read_text(encoding="utf-8"))
    if record.get("ok") is not True:
        raise Stop(f"{rel(path)} records a failed build")
    defines = record.get("defines") or {}
    for key in ("OrigList", "PatchHash", "PackHash", "CatalogHash", "GuideKoList", "GuideZhList", "OldVerList"):
        if not defines.get(key):
            raise Stop(f"{rel(path)} has no define {key}")
    if len(defines["GuideKoList"].split(",")) != 7 or len(defines["GuideZhList"].split(",")) != 7:
        raise Stop(f"{rel(path)}: the tutorial image lists do not have 7 hashes")
    return record


def load_inputs(record: dict, build: Path, official: Path, official231: Path, global237: Path, *,
                expect231: str = OFFICIAL231_SHA256, expect237: str = GLOBAL237_SHA256) -> Inputs:
    defines = record["defines"]
    staged = {entry["name"]: entry["sha256"] for entry in record["payload"]["files"]}
    payload = build / "payload"
    inputs = Inputs()
    orig = defines["OrigList"].split(",")
    inputs.add_file("orig", official / "NTE_Drive_Calc.exe", None)
    if inputs.hashes["orig"] not in orig:
        raise Stop(f"{rel(official)}: its exe is not in the OrigList of the build")
    inputs.add_file("catalog", official / CATALOG, defines["CatalogHash"])
    inputs.add_file("stats", official / "config" / "stats.json", None)
    for n, digest in zip(NUMS, defines["GuideZhList"].split(",")):
        inputs.add_file(f"zh{n}", official / INTERNAL / "guide" / f"{n}.png", digest)
    inputs.add_file("patch", payload / "NTE_Drive_Calc.exe", defines["PatchHash"])
    inputs.add_file("pack", payload / "ko-KR.json", defines["PackHash"])
    inputs.add_file("marker", payload / "select_locale", staged.get("select_locale"))
    for n, digest in zip(NUMS, defines["GuideKoList"].split(",")):
        inputs.add_file(f"ko{n}", payload / f"g{n}.png", digest)
    for name in DOCS:
        inputs.add_file(f"doc:{name}", payload / name, staged.get(name))
    inputs.add_file("o231", official231, expect231)
    inputs.add_file("g237", global237, expect237)
    oldver = record.get("test_oldver") or {}
    text = oldver.get("text", "").encode(oldver.get("encoding", "ascii"))
    if not text or sha256_bytes(text) != oldver.get("sha256"):
        raise Stop("build_record.json test_oldver does not match its sha256")
    inputs.add_bytes("oldfake", text)
    inputs.add_bytes("unknown", UNKNOWN_EXE)
    inputs.add_bytes("pack_user", USER_PACK_KO)
    catalog = official / CATALOG
    inputs.add_bytes("catalog_mod", catalog.read_bytes() + b"\n")
    return inputs


def check_installers(record: dict, build: Path) -> dict[str, Path]:
    """The TEST installers named in the record, with the recorded sha256 (anything else is never started)."""
    variants = {entry.get("variant"): entry for entry in record.get("variants", [])}
    found = {}
    for variant, name in INSTALLERS.items():
        entry = variants.get(variant) or {}
        path = build / name
        if entry.get("output") != name or not path.is_file():
            raise Stop(f"{rel(path)} is missing (build with --test-variant)")
        digest = sha256_file(path)
        if digest != entry.get("sha256"):
            raise Stop(f"{rel(path)} has sha256 {digest}, the build record says {entry.get('sha256')}")
        found[variant] = path
    return found


# ── scenarios ─────────────────────────────────────────────────────────────────────────────────────────────────────

@dataclasses.dataclass
class Step:
    """A change made to the scenario folder before a run (what the patched exe or the user would have done)."""
    note: str
    apply: Callable[[Path, Inputs], None]


@dataclasses.dataclass
class Run:
    label: str
    expect: dict
    log: list[str]
    forbid: list[str]
    exit: str = "zero"                   # zero | nonzero
    variant: str = "TEST"
    restore: bool = False
    before: Step | None = None


@dataclasses.dataclass
class Scenario:
    sid: str
    title: str
    skeleton: dict
    runs: list[Run]
    target: str = ""                     # subfolder of the scenario folder used as /TARGET
    target_form: str = "path"            # path | slashes (see target_argument)


def target_argument(scenario: Scenario, folder: Path) -> Path | str:
    """The /TARGET value for a scenario folder: the folder itself (a Windows path), or for target_form 'slashes' (T11b)
    the same folder as a plain string with forward slashes and a trailing slash, which setup_240.iss must turn back
    into the folder (ExpandFileName, RemoveBackslashUnlessRoot) before PrepareToInstall compares it with {app}."""
    if scenario.target_form == "slashes":
        return folder.as_posix() + "/"
    if scenario.target_form != "path":
        raise Stop(f"{scenario.sid}: unknown target_form {scenario.target_form!r}")
    return folder


def fresh() -> dict:
    """Official 2.4.0 installed and never started (what WORK/official240/app holds, reduced to what matters)."""
    spec = {"NTE_Drive_Calc.exe": "orig", CATALOG: "catalog", "config/stats.json": "stats",
            f"{INTERNAL}/guide/{{n}}.png": "zh{n}"}
    return spec


def started(spec: dict) -> dict:
    """Official 2.4.0 started once: the data-root guide is seeded, preferences and user data exist."""
    spec = dict(spec)
    spec.update({f"{DATA}/guide/{{n}}.png": "zh{n}", PREFS: PREFS_PLAIN, "logs/app.log": USER_LOG,
                 "config/accounts/default/profile.json": USER_PROFILE})
    return spec


def patched(spec: dict) -> dict:
    """The state an install leaves, put together from the build payload (for scenarios about /RESTORE only)."""
    spec = dict(spec)
    spec.update({"NTE_Drive_Calc.exe": "patch", "NTE_Drive_Calc.original.exe": "orig",
                 "config/locales/ko-KR.json": "pack", "ko_patch/select_locale": "marker",
                 f"{INTERNAL}/guide/{{n}}.png": "ko{n}", f"{INTERNAL}/guide_zh/{{n}}.png": "zh{n}"})
    spec.update({f"ko_patch/{name}": f"doc:{name}" for name in DOCS})
    return spec


def installed(places: tuple[str, ...], created_zh: tuple[str, ...], backup: str = "orig") -> dict:
    """After every install the restored_locale marker is gone (consumed, or never there)."""
    expect = {"NTE_Drive_Calc.exe": "patch", "NTE_Drive_Calc.original.exe": backup,
              PACK: "pack", "ko_patch/select_locale": "marker", RESTORED: "absent"}
    expect.update({f"ko_patch/{name}": f"doc:{name}" for name in DOCS})
    for place in places:
        expect[f"{place}/guide/{{n}}.png"] = "ko{n}"
    for place in created_zh:
        expect[f"{place}/guide_zh/{{n}}.png"] = "zh{n}"
    return expect


def restored(places: tuple[str, ...]) -> dict:
    """A restore that does not change the locale writes no restored_locale marker (a scenario whose restore changes
    ko-KR -> zh-CN overrides RESTORED with RESTORED_MARKER)."""
    expect = {"NTE_Drive_Calc.exe": "orig", PACK: "absent", "ko_patch/select_locale": "absent", RESTORED: "absent"}
    for place in places:
        expect[f"{place}/guide/{{n}}.png"] = "zh{n}"
    return expect


def created(place: str, files: int = 7, other: int = 0) -> str:
    return (f"guide backup {place}: guide_zh created ({files} files, {other} of them official copies from the other "
            f"place, 0 skipped, 0 failed)")


def kept(place: str) -> str:
    return f"guide backup {place}: guide_zh exists, kept unchanged"


def no_guide(place: str) -> str:
    return f"guide backup {place}: no guide folder, nothing to back up"


def back(place: str, zh: int, other: int = 0, left: int = 0) -> str:
    return (f"restore: guide {place}: {zh} from guide_zh, {other} Korean images replaced by official copies from the "
            f"other place, {left} Korean images left")


CHECKS_OK = ["manifest check: distribution.json=no release-files.json=no",
             f"catalog check: {LOG_CATALOG} sha256={{catalog}} result=ok"]
INSTALLED = ["installed: exe sha256={patch} patch=yes",
             "installed: pack config\\locales\\ko-KR.json sha256={pack} shipped=yes",
             "installed: marker ko_patch\\select_locale present=yes"]
FORBID_INSTALL = ["refused", "restore", "repatch: marker", "repatch: preferences"]   # no restored_locale marker
FORBID_REPATCH = ["refused", "restore"]                                              # with the marker
FORBID_RESTORE = ["installed:", "refused", "backup:", "guide backup", "reinstall", "repatch"]
FORBID_REFUSED = ["installed:", "backup:", "guide backup", "restore", "reinstall", "repatch"]

# The locale after a restore (R-Q0): a restore that changes ko-KR -> zh-CN leaves ko_patch\restored_locale; a later
# install sets zh-CN back to ko-KR only with that marker, keeps any other locale, and deletes the marker either way.
RESTORED_WRITTEN = "restore: marker ko_patch\\restored_locale written"
RESTORED_NOT_WRITTEN = "restore: locale not changed; no marker ko_patch\\restored_locale written"
REPATCH_NONE = ("repatch: no marker ko_patch\\restored_locale; preferences not touched",)
REPATCH_FOUND = "repatch: marker ko_patch\\restored_locale found (an earlier restore set the locale ko-KR -> zh-CN)"
REPATCH_DELETED = "repatch: marker ko_patch\\restored_locale deleted"
REPATCH_FLIP = (REPATCH_FOUND, "repatch: preferences locale zh-CN -> ko-KR", REPATCH_DELETED)
REPATCH_OTHER = (REPATCH_FOUND, "repatch: preferences locale is not zh-CN; left unchanged", REPATCH_DELETED)


def install_log(state: str, sha: str, backup: str, guides: list[str], data_root: bool, extra: list[str] = (),
                repatch: tuple[str, ...] = REPATCH_NONE) -> list[str]:
    return (["setup 2.4.0 restore=no", f"folder={{folder}} sha256={{{sha}}} state={state}", *extra, *CHECKS_OK,
             backup, *guides, *repatch, *INSTALLED,
             f"installed: guide _internal=yes data_root={'yes' if data_root else 'no'}",
             f"install finished state={state}"])


def restore_log(sha: str, state: str, guides: list[str], pack: str, marker: str, prefs: str,
                restored_line: str = RESTORED_NOT_WRITTEN) -> list[str]:
    return (["setup 2.4.0 restore=yes", f"folder={{folder}} sha256={{{sha}}} state={state}",
             f"restore requested state={state}",
             "restore: backup sha256={orig} is the official 2.4.0 exe",
             "restore: exe <- NTE_Drive_Calc.original.exe sha256={orig}", *guides, pack, marker, prefs,
             restored_line, "restore result=ok"])


def refused_log(sha: str, state: str, reason: str, middle: list[str] = ()) -> list[str]:
    return ["setup 2.4.0 restore=no", f"folder={{folder}} sha256={{{sha}}} state={state}", *middle,
            f"refused reason={reason} (nothing was changed)"]


PACK_DELETED = "restore: pack config\\locales\\ko-KR.json deleted (sha256={pack} shipped=yes)"
PACK_KEPT = "restore: pack config\\locales\\ko-KR.json kept (modified: sha256={pack_user} is not the shipped file)"
MARKER_DELETED = "restore: marker ko_patch\\select_locale deleted (sha256={marker})"
MARKER_ABSENT = "restore: marker ko_patch\\select_locale absent"
BACKUP_NEW = "backup: NTE_Drive_Calc.original.exe <- official exe"
BACKUP_SAME = "backup: NTE_Drive_Calc.original.exe <- official exe (it was already the official exe)"
BACKUP_KEPT = "backup: state=current, NTE_Drive_Calc.original.exe left as is (sha256={orig})"


def _first_start(folder: Path, _inputs: Inputs) -> None:
    """What the patched exe does at its first start: 2.4.0 seeds missing data-root templates from _internal, the KO
    overlay selects ko-KR once (no locale chosen yet) and deletes the marker."""
    source, target = folder / INTERNAL / "guide", folder / DATA / "guide"
    if source.is_dir():
        target.mkdir(parents=True, exist_ok=True)
        for png in sorted(source.glob("*.png")):
            if not (target / png.name).exists():
                shutil.copyfile(png, target / png.name)
    marker = folder / "ko_patch" / "select_locale"
    if marker.is_file():
        marker.unlink()
    (folder / PREFS).parent.mkdir(parents=True, exist_ok=True)
    (folder / PREFS).write_bytes(PREFS_KO)


FIRST_START = Step("first start of the patched exe: missing data-root guide images seeded from _internal, marker "
                   "consumed, locale ko-KR written to the preferences", _first_start)


def _first_start_then_zh(folder: Path, inputs: Inputs) -> None:
    _first_start(folder, inputs)
    (folder / PREFS).write_bytes(PREFS_ZH)


FIRST_START_ZH = Step("first start of the patched exe (as FIRST_START), then the user chose Simplified Chinese "
                      "(zh-CN) in Settings", _first_start_then_zh)
CHOSE_EN = Step("after the restore the user chose English (en-US) in Settings",
                lambda folder, _inputs: (folder / PREFS).write_bytes(PREFS_EN_UI))


def scenarios() -> list[Scenario]:
    install_t1 = Run("install on official 2.4.0", installed((INTERNAL,), (INTERNAL,)),
                     install_log("original", "orig", BACKUP_NEW, [created(P_INT), no_guide(P_DATA)], False),
                     FORBID_INSTALL)
    restore_plain = Run("/RESTORE", restored((INTERNAL,)),
                        restore_log("patch", "current", [back(P_INT, 7), f"restore: guide {P_DATA}: no guide folder, skipped"],
                                    PACK_DELETED, MARKER_DELETED,
                                    f"restore: preferences {PREFS.replace('/', chr(92))} absent, nothing to change"),
                        FORBID_RESTORE, exit="nonzero", restore=True)

    def prefs_restore(sid: str, title: str, prefs: bytes, after, line: str, changed: bool = False) -> Scenario:
        """changed: the restore sets ko-KR -> zh-CN and so leaves the restored_locale marker."""
        spec = patched(fresh())
        spec[PREFS] = prefs
        expect = restored((INTERNAL,))
        expect[PREFS] = after
        if changed:
            expect[RESTORED] = RESTORED_MARKER
        return Scenario(sid, title, spec, [Run(
            "/RESTORE", expect,
            restore_log("patch", "current", [back(P_INT, 7), f"restore: guide {P_DATA}: no guide folder, skipped"],
                        PACK_DELETED, MARKER_DELETED, line, RESTORED_WRITTEN if changed else RESTORED_NOT_WRITTEN),
            FORBID_RESTORE, exit="nonzero", restore=True)])

    # T3, T3e: /RESTORE after the first start of the patched exe sets ko-KR -> zh-CN and leaves the marker
    restore_used = Run("/RESTORE after the first start", {**restored((INTERNAL, DATA)), PREFS: PREFS_ZH,
                                                          RESTORED: RESTORED_MARKER},
                       restore_log("patch", "current",
                                   [back(P_INT, 7), f"restore: guide {P_DATA}: no guide_zh backup", back(P_DATA, 0, 7)],
                                   PACK_DELETED, MARKER_ABSENT, "restore: preferences locale ko-KR -> zh-CN",
                                   RESTORED_WRITTEN),
                       FORBID_RESTORE, exit="nonzero", restore=True, before=FIRST_START)

    def repatch(label: str, prefs: bytes, lines: tuple[str, ...], before: Step | None = None) -> Run:
        """Install again over a restored folder that had been started (both guide places; _internal keeps guide_zh)."""
        return Run(label, {**installed((INTERNAL, DATA), (DATA,)), PREFS: prefs},
                   install_log("original", "orig", BACKUP_SAME, [kept(P_INT), created(P_DATA)], True, repatch=lines),
                   FORBID_INSTALL if lines == REPATCH_NONE else FORBID_REPATCH, before=before)

    t9k_skeleton = patched(fresh())
    t9k_skeleton.update({PACK: "pack_user", PREFS: PREFS_KO})

    t5_skeleton = fresh()
    t5_skeleton.update({"NTE_Drive_Calc.original.exe": "o231", f"{INTERNAL}/guide_zh/{{n}}.png": "zh{n}",
                        f"{DATA}/guide/{{n}}.png": "ko{n}", f"{DATA}/guide_zh/{{n}}.png": "zh{n}",
                        "ko_patch/README.txt": OLD_DOC, "ko_patch/LICENSE.txt": OLD_DOC,
                        "ko_patch/SOURCE_OFFER.txt": OLD_DOC, PREFS: PREFS_PLAIN, "logs/app.log": USER_LOG})
    t5b_skeleton = {key: value for key, value in t5_skeleton.items() if not key.startswith(f"{DATA}/guide_zh/")}
    t5_restore = Run("/RESTORE after the upgrade install", restored((INTERNAL, DATA)),
                     restore_log("patch", "current", [back(P_INT, 7), back(P_DATA, 7)], PACK_DELETED, MARKER_DELETED,
                                 "restore: preferences have no locale key; left unchanged"),
                     FORBID_RESTORE, exit="nonzero", restore=True)
    stale = "backup: NTE_Drive_Calc.original.exe <- official exe (replaced a stale backup sha256={o231})"

    t8b_skeleton = started(fresh())
    t8b_skeleton[f"{DATA}/guide/extra_user.png"] = USER_PNG
    t8b_install = installed((INTERNAL, DATA), (INTERNAL, DATA))
    t8b_install[f"{DATA}/guide_zh/extra_user.png"] = USER_PNG

    t9c_skeleton = started(fresh())
    t9c_skeleton.update({PREFS: PREFS_ZH_ONLY, "config/locales/en-US.json": USER_PACK_EN,
                         "config/locales/ko-KR.json": OLD_PACK_KO})

    korean = "NTE Drive Calc 설치 (사용자 지정)"
    stale_backup = patched(fresh())
    stale_backup["NTE_Drive_Calc.original.exe"] = "o231"
    no_backup = patched(fresh())
    del no_backup["NTE_Drive_Calc.original.exe"]

    return [
        Scenario("T1", "official 2.4.0 -> patched", fresh(), [install_t1]),
        Scenario("T2", "reinstall over the patch (state current)", fresh(), [install_t1, Run(
            "reinstall after the first start", {"ko_patch/select_locale": "marker",
                                                f"{DATA}/guide_zh/{{n}}.png": "zh{n}", PREFS: PREFS_KO,
                                                RESTORED: "absent"},
            install_log("current", "patch", BACKUP_KEPT, [kept(P_INT), created(P_DATA, 7, 7)], True,
                        extra=["reinstall"]),
            FORBID_INSTALL, before=FIRST_START)]),
        Scenario("T3", "restore (/RESTORE) after use; T3b patch again: locale back to ko-KR", fresh(), [
            install_t1, restore_used,
            repatch("T3b: patch again after the restore (marker present, locale zh-CN)", PREFS_KO, REPATCH_FLIP)]),
        Scenario("T3e", "restore, then the user chose en-US; patching again keeps en-US", fresh(), [
            install_t1, restore_used,
            repatch("patch again after the user chose en-US (marker present)", PREFS_EN_UI, REPATCH_OTHER,
                    before=CHOSE_EN)]),
        Scenario("T3f", "the user chose zh-CN before the restore: no marker, patching again keeps zh-CN", fresh(), [
            install_t1,
            Run("/RESTORE with locale zh-CN chosen by the user", {**restored((INTERNAL, DATA)), PREFS: PREFS_ZH},
                restore_log("patch", "current",
                            [back(P_INT, 7), f"restore: guide {P_DATA}: no guide_zh backup", back(P_DATA, 0, 7)],
                            PACK_DELETED, MARKER_ABSENT, "restore: preferences locale is zh-CN; left unchanged"),
                FORBID_RESTORE, exit="nonzero", restore=True, before=FIRST_START_ZH),
            repatch("patch again (no marker)", PREFS_ZH, REPATCH_NONE)]),
        Scenario("T3c", "/RESTORE refused: the backup is the official 2.3.1 exe", stale_backup, [Run(
            "/RESTORE with a stale backup", {},
            ["setup 2.4.0 restore=yes", "folder={folder} sha256={patch} state=current",
             "restore requested state=current",
             "restore refused: backup sha256={o231} is not the official 2.4.0 exe (nothing was changed)"],
            FORBID_RESTORE + ["restore: exe", "restore result"], exit="nonzero", restore=True)]),
        Scenario("T3d", "/RESTORE refused: no backup", no_backup, [Run(
            "/RESTORE without a backup", {},
            ["setup 2.4.0 restore=yes", "folder={folder} sha256={patch} state=current",
             "restore requested state=current",
             "restore refused: NTE_Drive_Calc.original.exe is missing (nothing was changed)"],
            FORBID_RESTORE + ["restore: exe", "restore result"], exit="nonzero", restore=True)]),
        Scenario("T4a", "official 2.3.1 refused", {**fresh(), "NTE_Drive_Calc.exe": "o231"}, [Run(
            "install on official 2.3.1", {}, refused_log("o231", "oldver", "oldver"),
            FORBID_REFUSED + ["manifest check", "catalog check"], exit="nonzero")]),
        Scenario("T4b", "test hash: unknown to TEST, old version to TEST_OLDVERHASH",
                 {**fresh(), "NTE_Drive_Calc.exe": "oldfake"}, [
            Run("TEST", {}, refused_log("oldfake", "", "unknown"), FORBID_REFUSED + ["manifest check"],
                exit="nonzero"),
            Run("TEST_OLDVERHASH", {}, refused_log("oldfake", "oldver", "oldver"), FORBID_REFUSED + ["manifest check"],
                exit="nonzero", variant="TEST_OLDVERHASH")]),
        Scenario("T5a", "folder the official 2.4.0 installer upgraded from KO 2.3.1", t5_skeleton, [
            Run("install over the upgraded folder", {**installed((INTERNAL, DATA), ()), PREFS: "same"},
                install_log("original", "orig", stale, [kept(P_INT), kept(P_DATA)], True), FORBID_INSTALL),
            t5_restore]),
        Scenario("T5b", "upgraded from KO 2.3.1, Korean data-root guide without guide_zh", t5b_skeleton, [
            Run("install over the upgraded folder", installed((INTERNAL, DATA), (DATA,)),
                install_log("original", "orig", stale, [kept(P_INT), created(P_DATA, 7, 7)], True), FORBID_INSTALL),
            t5_restore]),
        Scenario("T6", "Global 2.3.7 exe refused", {**fresh(), "NTE_Drive_Calc.exe": "g237"}, [Run(
            "install on Global 2.3.7", {}, refused_log("g237", "", "unknown"),
            FORBID_REFUSED + ["manifest check", "catalog check"], exit="nonzero")]),
        Scenario("T7a", "unknown exe refused", {**fresh(), "NTE_Drive_Calc.exe": "unknown"}, [Run(
            "install on an unknown exe", {}, refused_log("unknown", "", "unknown"),
            FORBID_REFUSED + ["manifest check", "catalog check"], exit="nonzero")]),
        Scenario("T7b", "/TARGET without NTE_Drive_Calc.exe refused", {"notes.txt": USER_TXT}, [Run(
            "install into a folder without the exe", {},
            ["setup 2.4.0 restore=no", "refused reason=no_exe (nothing was changed)"],
            FORBID_REFUSED + ["folder="], exit="nonzero")]),
        Scenario("T8a", "tutorial images in both places", started(fresh()), [
            Run("install with a seeded data root", installed((INTERNAL, DATA), (INTERNAL, DATA)),
                install_log("original", "orig", BACKUP_NEW, [created(P_INT), created(P_DATA)], True), FORBID_INSTALL),
            Run("/RESTORE", restored((INTERNAL, DATA)),
                restore_log("patch", "current", [back(P_INT, 7), back(P_DATA, 7)], PACK_DELETED, MARKER_DELETED,
                            "restore: preferences have no locale key; left unchanged"),
                FORBID_RESTORE, exit="nonzero", restore=True)]),
        Scenario("T8b", "a user's own image in the data-root guide survives", t8b_skeleton, [
            Run("install", t8b_install,
                install_log("original", "orig", BACKUP_NEW, [created(P_INT), created(P_DATA, 8)], True),
                FORBID_INSTALL),
            Run("/RESTORE", restored((INTERNAL, DATA)),
                restore_log("patch", "current", [back(P_INT, 7), back(P_DATA, 8)], PACK_DELETED, MARKER_DELETED,
                            "restore: preferences have no locale key; left unchanged"),
                FORBID_RESTORE, exit="nonzero", restore=True)]),
        Scenario("T9a", "catalog hash differs -> refused", {**fresh(), CATALOG: "catalog_mod"}, [Run(
            "install with a changed zh-CN.json", {},
            refused_log("orig", "original", "catalog", [
                CHECKS_OK[0],
                f"catalog check: {LOG_CATALOG} sha256={{catalog_mod}} expected={{catalog}} result=mismatch"]),
            FORBID_REFUSED, exit="nonzero")]),
        Scenario("T9b", "catalog missing -> refused", {key: value for key, value in fresh().items() if key != CATALOG}, [Run(
            "install without zh-CN.json", {},
            refused_log("orig", "original", "catalog", [
                CHECKS_OK[0],
                f"catalog check: {LOG_CATALOG} missing or unreadable expected={{catalog}} result=missing"]),
            FORBID_REFUSED, exit="nonzero")]),
        Scenario("T9c", "install keeps the preferences and other packs, replaces an old ko-KR.json", t9c_skeleton, [Run(
            "install", {**installed((INTERNAL, DATA), (INTERNAL, DATA)), PREFS: "same",
                        "config/locales/en-US.json": "same"},
            install_log("original", "orig", BACKUP_NEW, [created(P_INT), created(P_DATA)], True), FORBID_INSTALL)]),
        prefs_restore("T9d", "restore: CRLF preferences, ko-KR as the last member -> zh-CN", PREFS_CRLF_KO,
                      PREFS_CRLF_ZH, "restore: preferences locale ko-KR -> zh-CN", changed=True),
        prefs_restore("T9e", "restore: minified preferences left unchanged", PREFS_MINIFIED, "same",
                      "restore: preferences unexpected shape (locale is not a top-level key in the indent-2 layout);"
                      " left unchanged"),
        prefs_restore("T9f", "restore: 'locale' twice left unchanged", PREFS_TWICE, "same",
                      'restore: preferences unexpected shape ("locale" appears 2 times); left unchanged'),
        prefs_restore("T9g", "restore: locale en-US left unchanged", PREFS_EN, "same",
                      "restore: preferences locale is not ko-KR; left unchanged"),
        prefs_restore("T9h", "restore: locale zh-CN left unchanged", PREFS_ZH_ONLY, "same",
                      "restore: preferences locale is zh-CN; left unchanged"),
        prefs_restore("T9i", "restore: preferences over 64 KiB left unchanged", PREFS_LARGE, "same",
                      "restore: preferences unexpected shape (larger than 64 KiB); left unchanged"),
        prefs_restore("T9j", "restore: preferences that are not an object left unchanged", PREFS_ARRAY, "same",
                      "restore: preferences unexpected shape (not a JSON object); left unchanged"),
        Scenario("T9k", "restore keeps a ko-KR.json the user edited (locale step still runs); patching again "
                        "installs the shipped pack", t9k_skeleton, [
            Run("/RESTORE with an edited pack", {**restored((INTERNAL,)), PACK: "pack_user", PREFS: PREFS_ZH,
                                                 RESTORED: RESTORED_MARKER},
                restore_log("patch", "current", [back(P_INT, 7), f"restore: guide {P_DATA}: no guide folder, skipped"],
                            PACK_KEPT, MARKER_DELETED, "restore: preferences locale ko-KR -> zh-CN", RESTORED_WRITTEN),
                FORBID_RESTORE + ["restore: pack config\\locales\\ko-KR.json deleted"], exit="nonzero", restore=True),
            Run("patch again", {**installed((INTERNAL,), ()), PREFS: PREFS_KO},
                install_log("original", "orig", BACKUP_SAME, [kept(P_INT), no_guide(P_DATA)], False,
                            repatch=REPATCH_FLIP),
                FORBID_REPATCH)]),
        Scenario("T10a", "distribution.json present -> refused", {**fresh(), "distribution.json": MANIFEST}, [Run(
            "install next to distribution.json", {},
            refused_log("orig", "original", "manifest",
                        ["manifest check: distribution.json=yes release-files.json=no"]),
            FORBID_REFUSED + ["catalog check"], exit="nonzero")]),
        Scenario("T10b", "release-files.json present -> refused", {**fresh(), "release-files.json": MANIFEST}, [Run(
            "install next to release-files.json", {},
            refused_log("orig", "original", "manifest",
                        ["manifest check: distribution.json=no release-files.json=yes"]),
            FORBID_REFUSED + ["catalog check"], exit="nonzero")]),
        Scenario("T11", "custom /TARGET with spaces and Korean", fresh(), [install_t1, restore_plain], target=korean),
        Scenario("T11b", "/TARGET as a plain string with forward slashes and a trailing slash (normalised)", fresh(),
                 [install_t1], target_form="slashes"),
    ]


# ── snapshots and checks ──────────────────────────────────────────────────────────────────────────────────────────

def snapshot(path: Path, hashed: bool, exclude: tuple[Path, ...] = ()) -> dict:
    """path -> entries: 'a/b.txt' -> ('file', size, sha256 or mtime_ns), 'a/' -> ('dir',).  A missing path is
    {'': ('missing',)} so that creating it shows as a change."""
    if not path.exists():
        return {"": ("missing",)}
    if path.is_file():
        info = path.stat()
        return {path.name: ("file", info.st_size, sha256_file(path) if hashed else info.st_mtime_ns)}
    skip = {os.path.normcase(os.path.realpath(item)) for item in exclude}
    result: dict = {}
    for dirpath, dirnames, filenames in os.walk(path):
        here = Path(dirpath)
        dirnames[:] = sorted(name for name in dirnames
                             if os.path.normcase(os.path.realpath(here / name)) not in skip)
        relative = here.relative_to(path).as_posix()
        if relative != ".":
            result[relative + "/"] = ("dir",)
        for name in sorted(filenames):
            file = here / name
            if os.path.normcase(os.path.realpath(file)) in skip:
                continue
            info = file.stat()
            key = file.relative_to(path).as_posix()
            result[key] = ("file", info.st_size, sha256_file(file) if hashed else info.st_mtime_ns)
    return result


def check(name: str, ok: bool, detail: str = "") -> dict:
    return {"name": name, "ok": bool(ok), "detail": detail}


def check_skeleton(folder_state: dict, spec: dict, inputs: Inputs) -> dict:
    expanded = expand(spec)
    files = {key: value for key, value in folder_state.items() if not key.endswith("/")}
    wrong = [key for key, value in expanded.items()
             if key not in files or files[key][2] != inputs.sha(value)]
    extra = sorted(set(files) - set(expanded))
    return check("skeleton matches its spec", not wrong and not extra,
                 f"{len(expanded)} files" + (f"; wrong: {', '.join(wrong[:5])}" if wrong else "")
                 + (f"; extra: {', '.join(extra[:5])}" if extra else ""))


def check_files(before: dict, after: dict, expect: dict, inputs: Inputs) -> list[dict]:
    expanded = expand(expect)
    results = []
    present: set[str] = set()
    for key, value in expanded.items():
        old, new = before.get(key), after.get(key)
        if value == "absent":
            ok, detail = new is None, "absent" if new is None else "still present"
        elif value == "same":
            ok, detail = new == old, "unchanged" if new == old else f"changed ({'removed' if new is None else 'new content'})"
        else:
            want = inputs.sha(value)
            ok = new is not None and new[0] == "file" and new[2] == want
            detail = (f"= {value if isinstance(value, str) else 'expected bytes'}" if ok else
                      ("missing" if new is None else f"sha256 {new[2]}, expected {want} ({value if isinstance(value, str) else 'bytes'})"))
        if (value != "absent" and (value != "same" or old is not None)):
            present.add(key)
        results.append(check(key, ok, detail))
    allowed_dirs = {parent + "/" for key in present for parent in _parents(key)}
    changed = []
    for key in sorted((set(before) | set(after)) - set(expanded)):
        old, new = before.get(key), after.get(key)
        if old == new:
            continue
        if key.endswith("/") and old is None and key in allowed_dirs:
            continue
        changed.append(f"{key} ({'created' if old is None else 'removed' if new is None else 'changed'})")
    results.append(check("every other file and folder is unchanged", not changed,
                         "none changed" if not changed else ", ".join(changed[:8])
                         + (f" (+{len(changed) - 8} more)" if len(changed) > 8 else "")))
    return results


def _parents(key: str) -> list[str]:
    parts = key.split("/")[:-1]
    return ["/".join(parts[:index]) for index in range(1, len(parts) + 1)]


def read_ko_lines(log: Path) -> list[str] | None:
    if not log.is_file():
        return None
    raw = log.read_bytes()
    for encoding in ("utf-8-sig", "mbcs" if os.name == "nt" else "latin-1"):
        try:
            text = raw.decode(encoding)
            break
        except (UnicodeDecodeError, LookupError):
            continue
    else:
        text = raw.decode("utf-8", "replace")
    lines = []
    for line in text.splitlines():
        index = line.find("KO patch: ")
        if index >= 0:
            lines.append(line[index + len("KO patch: "):].rstrip())
    return lines


def check_log(lines: list[str] | None, expected: list[str], forbid: list[str], fmt: dict) -> list[dict]:
    if lines is None:
        return [check("log written", False, "the /LOG file is missing")]
    position, missing = 0, []
    for template in expected:
        want = template.format(**fmt)
        found = next((index for index in range(position, len(lines)) if lines[index] == want), None)
        if found is None:
            missing.append(want)
        else:
            position = found + 1
    bad = [line for line in lines if any(line.startswith(prefix) for prefix in forbid)]
    states = [line for line in lines if " state=" in line and line.startswith("folder=")]
    return [check("KO patch log lines in order", not missing,
                  f"{len(expected)} expected, {len(lines)} logged" + (f"; missing: {missing[0]}" if missing else "")
                  + (f" (+{len(missing) - 1} more)" if len(missing) > 1 else "")),
            check("no forbidden log lines", not bad, "none" if not bad else bad[0]),
            check("at most one state line", len(states) <= 1, f"{len(states)} state line(s)")]


def check_exit(code: int | None, want: str) -> dict:
    if code is None:
        return check("exit code", False, "timed out (the installer was killed)")
    ok = code == 0 if want == "zero" else code != 0
    return check("exit code", ok, f"{code} (expected {'0' if want == 'zero' else 'not 0'})")


def diff_outside(before: dict, after: dict) -> dict:
    changed = []
    for label in before:
        old, new = before[label], after.get(label, {})
        keys = sorted(key for key in set(old) | set(new) if old.get(key) != new.get(key))
        if keys:
            changed.append(f"{label}: {', '.join(keys[:3]) or '(created or removed)'}")
    return check("nothing outside the scenario folder changed", not changed,
                 "unchanged" if not changed else "; ".join(changed[:4]))


def static_checks(record: dict, build: Path) -> list[dict]:
    """T4c: the old-version list of the record and the preprocessed scripts against the documented 16 hashes."""
    documented = set(DOCUMENTED_OLD)
    results = []
    listed = record["defines"]["OldVerList"].split(",")
    results.append(check("T4c build record OldVerList = documented 16 hashes",
                         len(listed) == 16 and set(listed) == documented, f"{len(listed)} hashes"))
    test_hash = (record.get("test_oldver") or {}).get("sha256", "")
    for variant, extra in (("release", set()), ("TEST", set()), ("TEST_OLDVERHASH", {test_hash})):
        path = build / "preprocessed" / f"{variant}.iss"
        if not path.is_file():
            results.append(check(f"T4c {variant} script HashOldVer", False, f"{rel(path)} is missing"))
            continue
        text = path.read_bytes().decode("utf-8-sig")
        match = re.search(r"^\s*HashOldVer\s*=\s*'([^']*)';", text, re.M)
        hashes = match.group(1).split(",") if match else []
        want = documented | extra
        results.append(check(f"T4c {variant} script HashOldVer = documented 16 hashes"
                             + (" + the test hash" if extra else ""),
                             len(hashes) == len(want) and set(hashes) == want, f"{len(hashes)} hashes"))
    return results


# ── running ───────────────────────────────────────────────────────────────────────────────────────────────────────

def command_line(installer: Path, log: Path, target: Path | str, restore: bool) -> str:
    """The installer command line; target is written as given (a Path in Windows form, or T11b's plain string)."""
    for value in (installer, log, target):
        if '"' in str(value) or str(value).endswith("\\"):
            raise Stop(f"cannot quote {value!s} on a command line")
    return f'"{installer}" {SWITCHES} /LOG="{log}" /TARGET="{target}"' + (" /RESTORE" if restore else "")


def inside_root(argument: Path | str, root: Path) -> bool:
    """Whether a /TARGET value (a Path, or a plain string with either separator) names a folder inside the root."""
    real = os.path.normcase(os.path.realpath(argument))
    return real.startswith(os.path.normcase(os.path.realpath(root)) + os.sep)


class RealRunner:
    """Starts a TEST installer: only one of the two checked files, only with /TARGET under the test root."""

    def __init__(self, installers: dict[str, Path], root: Path, timeout: int) -> None:
        self.installers, self.root, self.timeout = installers, root, timeout

    def run(self, run: Run, log: Path, target: Path, argument: Path | str, fmt: dict,
            outside_probe: Path | None) -> tuple[int | None, str]:
        """target: the scenario folder; argument: the /TARGET value naming it (see target_argument)."""
        if not inside_root(target, self.root) or not inside_root(argument, self.root):
            raise Stop(f"refusing to run with /TARGET outside {self.root}")
        cmd = command_line(self.installers[run.variant], log, argument, run.restore)
        try:
            result = subprocess.run(cmd, capture_output=True, timeout=self.timeout)
            return result.returncode, cmd
        except subprocess.TimeoutExpired:
            return None, cmd


class FakeRunner:
    """Self-test only: plays a correct installer by writing the expected after-state and log lines; an optional
    sabotage then breaks one thing that the checks must catch."""

    def __init__(self, inputs: Inputs, sabotage: Callable | None = None, at: tuple[str, int] | None = None) -> None:
        self.inputs, self.sabotage, self.at = inputs, sabotage, at
        self.calls: list[tuple[str, int]] = []

    def run(self, run: Run, log: Path, target: Path, argument: Path | str, fmt: dict,
            outside_probe: Path | None) -> tuple[int | None, str]:
        for key, value in expand(run.expect).items():
            path = target / key
            if value == "absent":
                path.unlink(missing_ok=True)
            elif value != "same":
                self.inputs.write(value, path)
        stamp = "2026-12-08 00:00:00.000   "
        lines = ["Setup version: (self-test, no installer)"] + [stamp + "KO patch: " + line.format(**fmt)
                                                                 for line in run.log]
        log.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8-sig")
        code = 0 if run.exit == "zero" else 1
        key = (fmt.get("_sid", ""), fmt.get("_index", -1))
        self.calls.append(key)
        if self.sabotage is not None and key == self.at:
            code = self.sabotage(target, log, outside_probe, code)
        return code, command_line(Path("<installer>"), log, argument, run.restore)


def outside_locations(root: Path, scenario_dir: Path, fixed: list[tuple[str, Path]]) -> list[tuple[str, Path, tuple]]:
    places = [("test root (other scenarios)", root, (scenario_dir, root / "logs", root / "results.json",
                                                     root / "summary.txt"))]
    places += [(label, path, ()) for label, path in fixed]
    return places


def system_locations() -> list[tuple[str, Path]]:
    env = os.environ
    places = []
    for label, base, tail in (("Program Files\\NTE Drive Calc", env.get("ProgramFiles"), ("NTE Drive Calc",)),
                              ("Program Files (x86)\\NTE Drive Calc", env.get("ProgramFiles(x86)"), ("NTE Drive Calc",)),
                              ("LocalAppData\\Programs\\NTE Drive Calc", env.get("LOCALAPPDATA"),
                               ("Programs", "NTE Drive Calc")),
                              ("LocalAppData\\NTE Drive Calc (data root fallback)", env.get("LOCALAPPDATA"),
                               ("NTE Drive Calc",))):
        if base:
            places.append((label, Path(base).joinpath(*tail)))
    return places


def prepare_root(root: Path) -> None:
    if root.parent == Path(root.anchor):
        raise Stop(f"{root} would be a folder at a drive root")
    if not root.parent.is_dir():
        raise Stop(f"{root.parent} does not exist (this harness never creates a folder at a drive root)")
    if root.exists():
        entries = [entry.name for entry in root.iterdir()]
        if entries and ROOT_MARK not in entries:
            raise Stop(f"{root} exists and was not made by this harness; move it away first")
    root.mkdir(exist_ok=True)
    (root / ROOT_MARK).write_text("made by ko-240-release/tests/installer/run_matrix.py\n", encoding="utf-8")
    (root / "logs").mkdir(exist_ok=True)


def run_scenario(scenario: Scenario, root: Path, inputs: Inputs, runner, fixed: list[tuple[str, Path]],
                 outside_probe: Path | None = None) -> dict:
    scenario_dir = root / scenario.sid
    remove_tree(scenario_dir)
    for old in (root / "logs").glob(f"{scenario.sid}-*.log"):
        old.unlink()
    target = scenario_dir / scenario.target if scenario.target else scenario_dir
    argument = target_argument(scenario, target)
    target.mkdir(parents=True)
    for key, value in expand(scenario.skeleton).items():
        inputs.write(value, target / key)
    skeleton = check_skeleton(snapshot(target, True), scenario.skeleton, inputs)
    result = {"id": scenario.sid, "title": scenario.title, "folder": str(target), "skeleton": skeleton, "runs": []}
    places = outside_locations(root, scenario_dir, fixed)
    for index, run in enumerate(scenario.runs, 1):
        if run.before is not None:
            run.before.apply(target, inputs)
        log = root / "logs" / f"{scenario.sid}-{index}.log"
        fmt = {**inputs.fmt(target), "_sid": scenario.sid, "_index": index}
        before = snapshot(target, True)
        outside_before = {label: snapshot(path, False, exclude) for label, path, exclude in places}
        started = time.monotonic()
        code, cmd = runner.run(run, log, target, argument, fmt, outside_probe)
        seconds = round(time.monotonic() - started, 1)
        after = snapshot(target, True)
        outside_after = {label: snapshot(path, False, exclude) for label, path, exclude in places}
        lines = read_ko_lines(log)
        checks = [check_exit(code, run.exit)] + check_files(before, after, run.expect, inputs) \
            + check_log(lines, run.log, run.forbid, fmt) + [diff_outside(outside_before, outside_after)]
        result["runs"].append({"label": run.label, "variant": run.variant, "restore": run.restore,
                               "before": run.before.note if run.before else None, "command": scrub(cmd), "exit": code,
                               "seconds": seconds, "log": str(log), "ko_lines": lines or [],
                               "ok": all(item["ok"] for item in checks), "checks": checks})
    result["ok"] = skeleton["ok"] and all(item["ok"] for item in result["runs"])
    return result


def summary_text(results: list[dict], static: list[dict], header: list[str]) -> str:
    lines = list(header)
    for item in static:
        lines.append(f"{'PASS' if item['ok'] else 'FAIL'}  {item['name']}: {item['detail']}")
    for scenario in results:
        lines.append(f"{'PASS' if scenario['ok'] else 'FAIL'}  {scenario['id']:<5} {scenario['title']}")
        if not scenario["skeleton"]["ok"]:
            lines.append(f"        skeleton: {scenario['skeleton']['detail']}")
        for index, run in enumerate(scenario["runs"], 1):
            lines.append(f"        run {index} {'ok  ' if run['ok'] else 'FAIL'} {run['label']} (exit {run['exit']})")
            for item in run["checks"]:
                if not item["ok"]:
                    lines.append(f"            x {item['name']}: {item['detail']}")
    return "\n".join(lines) + "\n"


# ── modes ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def plan(args, selected: list[Scenario]) -> int:
    build = Path(args.build).resolve()
    record_path = build / "build_record.json"
    record = None
    if record_path.is_file():
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except ValueError:
            record = None
    print(f"build    {rel(build)}  (record {'present, ok=' + str(record.get('ok')) if record else 'missing'})")
    for variant, name in INSTALLERS.items():
        entry = next((item for item in (record or {}).get("variants", []) if item.get("variant") == variant), {})
        print(f"  {variant:<16} {name}  sha256 {entry.get('sha256', '(not built)')}")
    print(f"root     {args.root}  (scenario folders, logs\\, results.json, summary.txt)")
    print(f"inputs   {rel(Path(args.official))}, {rel(Path(args.official231))} (official 2.3.1), "
          f"{rel(Path(args.global237))} (Global 2.3.7), build payload")
    print(f"static   T4c: OldVerList of the record and of preprocessed/release.iss, TEST.iss, TEST_OLDVERHASH.iss "
          f"= the documented {len(DOCUMENTED_OLD)} hashes (+ the test hash)")
    for scenario in selected:
        folder = Path(args.root) / scenario.sid / scenario.target if scenario.target else Path(args.root) / scenario.sid
        spec = expand(scenario.skeleton)
        print(f"\n{scenario.sid}  {scenario.title}")
        print(f"    skeleton {folder}: {len(spec)} files: "
              + ", ".join(f"{key}={value if isinstance(value, str) else f'<{len(value)} bytes>'}"
                          for key, value in list(spec.items())[:6]) + (" ..." if len(spec) > 6 else ""))
        for index, run in enumerate(scenario.runs, 1):
            log = Path(args.root) / "logs" / f"{scenario.sid}-{index}.log"
            installer = build / INSTALLERS[run.variant]
            if run.before:
                print(f"    before run {index}: {run.before.note}")
            print(f"    run {index}: {run.label}")
            shown = "WORK" + chr(92) + rel(build).replace("/", chr(92))
            argument = target_argument(scenario, folder)
            print(f"      {command_line(installer, log, argument, run.restore).replace(str(build), shown)}")
            changes = ", ".join(f"{key}={value if isinstance(value, str) else '<bytes>'}"
                                for key, value in run.expect.items())
            print(f"      expect exit {'0' if run.exit == 'zero' else 'not 0'}; files: {changes or 'nothing changes'}; "
                  f"every other file unchanged; {len(run.log)} log lines in order, last: "
                  f"{run.log[-1] if run.log else '-'}")
    print(f"\n{len(selected)} scenarios, {sum(len(s.runs) for s in selected)} installer runs (plan only: nothing was run)")
    return 0


def run_all(args, selected: list[Scenario]) -> int:
    build = Path(args.build).resolve()
    root = Path(args.root)
    try:
        record = load_record(build)
        inputs = load_inputs(record, build, Path(args.official).resolve(), Path(args.official231).resolve(),
                             Path(args.global237).resolve())
        installers = check_installers(record, build)
        prepare_root(root)
    except (Stop, OSError, ValueError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    fixed = [("build folder", build), ("official 2.4.0 app", Path(args.official).resolve()),
             ("official 2.3.1 exe", Path(args.official231).resolve()),
             ("Global 2.3.7 exe", Path(args.global237).resolve())] + system_locations()
    runner = RealRunner(installers, root, args.timeout)
    started = utc_now()
    results = []
    for scenario in selected:
        print(f"{scenario.sid:<5} {scenario.title} ...", flush=True)
        try:
            outcome = run_scenario(scenario, root, inputs, runner, fixed)
        except (Stop, OSError) as exc:
            outcome = {"id": scenario.sid, "title": scenario.title, "ok": False, "runs": [],
                       "skeleton": check("skeleton matches its spec", False, f"error: {exc}")}
        results.append(outcome)
        print(f"      {'PASS' if outcome['ok'] else 'FAIL'}", flush=True)
    static = static_checks(record, build)
    ok = all(item["ok"] for item in results) and all(item["ok"] for item in static)
    data = {"format": 1, "tool": "ko-240-release/tests/installer/run_matrix.py", "started_utc": started,
            "finished_utc": utc_now(), "ok": ok, "build": {"folder": rel(build), "installers": {
                variant: {"name": path.name, "sha256": sha256_file(path)} for variant, path in installers.items()}},
            "static": static, "scenarios": results}
    (root / "results.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    header = [f"KO 2.4.0 patch installer scenario matrix, {data['finished_utc']}",
              f"build {rel(build)}; {sum(1 for r in results if r['ok'])} of {len(results)} scenarios passed", ""]
    text = summary_text(results, static, header)
    (root / "summary.txt").write_text(text, encoding="utf-8")
    print(text)
    print("MATRIX_OK" if ok else "MATRIX_FAILED")
    return 0 if ok else 1


# ── self-test ─────────────────────────────────────────────────────────────────────────────────────────────────────

def _fake_environment(base: Path) -> tuple[Path, Path, Path, Path, dict]:
    """Small stand-in files in the layout of the real inputs, and a build record in the real format."""
    official = base / "inputs" / "official" / "app"
    build = base / "inputs" / "build"
    payload = build / "payload"
    files = {official / "NTE_Drive_Calc.exe": b"MZ self-test official 2.4.0 exe",
             official / CATALOG: b'{"self-test": "catalog"}\n', official / "config" / "stats.json": b"{}\n",
             payload / "NTE_Drive_Calc.exe": b"MZ self-test patched exe", payload / "ko-KR.json": b'{"self-test": 1}',
             payload / "select_locale": b"ko-KR\r\n"}
    for n in NUMS:
        files[official / INTERNAL / "guide" / f"{n}.png"] = b"\x89PNG self-test official image %d" % n
        files[payload / f"g{n}.png"] = b"\x89PNG self-test Korean image %d" % n
    for name in DOCS:
        files[payload / name] = f"self-test {name}\r\n".encode()
    o231, g237 = base / "inputs" / "o231.exe", base / "inputs" / "g237.exe"
    files[o231], files[g237] = b"MZ self-test official 2.3.1", b"MZ self-test Global 2.3.7"
    for path, data in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    text = "self-test stand-in for an old exe\r\n"
    test_hash = sha256_bytes(text.encode("ascii"))
    old = ",".join(DOCUMENTED_OLD)
    record = {
        "ok": True,
        "defines": {"OrigList": sha256_file(official / "NTE_Drive_Calc.exe"),
                    "PatchHash": sha256_file(payload / "NTE_Drive_Calc.exe"), "PrevPatchList": "",
                    "OldVerList": old, "CatalogHash": sha256_file(official / CATALOG),
                    "PackHash": sha256_file(payload / "ko-KR.json"),
                    "GuideKoList": ",".join(sha256_file(payload / f"g{n}.png") for n in NUMS),
                    "GuideZhList": ",".join(sha256_file(official / INTERNAL / "guide" / f"{n}.png") for n in NUMS)},
        "payload": {"files": [{"name": path.name, "sha256": sha256_file(path)} for path in sorted(payload.iterdir())]},
        "test_oldver": {"text": text, "encoding": "ascii", "sha256": test_hash},
        "variants": [],
    }
    (build / "build_record.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    (build / "preprocessed").mkdir()
    for variant, extra in (("release", ""), ("TEST", ""), ("TEST_OLDVERHASH", "," + test_hash)):
        (build / "preprocessed" / f"{variant}.iss").write_text(f"[Code]\nconst\n  HashOldVer    = '{old}{extra}';\n",
                                                               encoding="utf-8")
    return official, build, o231, g237, record


def self_test(selected: list[Scenario]) -> int:
    base = Path(tempfile.mkdtemp(prefix="nte_ko240_matrix_selftest_"))
    try:
        real = os.path.normcase(os.path.realpath(base))
        if real.startswith(os.path.normcase(os.path.realpath(ROOT.parent)) + os.sep):
            raise Stop("the system temp folder lies under C:\\Temp; the self-test does not run there")
        official, build, o231, g237, record = _fake_environment(base)
        loaded = load_record(build)
        inputs = load_inputs(loaded, build, official, o231, g237, expect231=sha256_file(o231),
                             expect237=sha256_file(g237))
        root = base / "root"
        prepare_root(root)
        probe = base / "outside"
        probe.mkdir()
        (probe / "data.txt").write_bytes(b"outside the scenario folders\n")
        fixed = [("self-test inputs", base / "inputs"), ("self-test outside folder", probe)]
        cases: list[tuple[str, bool, str]] = []

        # 1. a correct installer: every scenario passes, and every skeleton matches its spec
        runner = FakeRunner(inputs)
        passed = [run_scenario(scenario, root, inputs, runner, fixed, probe) for scenario in selected]
        for outcome in passed:
            failing = [f"run {i}: {c['name']}: {c['detail']}" for i, r in enumerate(outcome["runs"], 1)
                       for c in r["checks"] if not c["ok"]]
            if not outcome["skeleton"]["ok"]:
                failing.insert(0, outcome["skeleton"]["detail"])
            cases.append((f"{outcome['id']} passes with a correct installer", outcome["ok"],
                          failing[0] if failing else f"{len(outcome['runs'])} run(s)"))
        t11b = next((outcome for outcome in passed if outcome["id"] == "T11b"), None)
        if t11b is not None:                     # ER-08: the run really passes the folder as a forward-slash string
            value = re.search(r'/TARGET="([^"]*)"', t11b["runs"][0]["command"])
            shown = value.group(1) if value else t11b["runs"][0]["command"]
            cases.append(("T11b passes /TARGET as a plain string with forward slashes and a trailing slash",
                          bool(value) and "\\" not in shown and shown.endswith("/T11b/"), shown))

        # 2. broken installers: each sabotage must make the named check fail
        def unlink(rel_path):
            def apply(target, log, probe_dir, code):
                (target / rel_path).unlink()
                return code
            return apply

        def write(rel_path, data):
            def apply(target, log, probe_dir, code):
                (target / rel_path).parent.mkdir(parents=True, exist_ok=True)
                (target / rel_path).write_bytes(data)
                return code
            return apply

        def drop_line(fragment):
            def apply(target, log, probe_dir, code):
                lines = log.read_text(encoding="utf-8-sig").splitlines()
                log.write_text("\r\n".join(line for line in lines if fragment not in line) + "\r\n",
                               encoding="utf-8-sig")
                return code
            return apply

        def add_line(text):
            def apply(target, log, probe_dir, code):
                with open(log, "a", encoding="utf-8") as handle:
                    handle.write("2026-12-08 00:00:00.001   KO patch: " + text + "\r\n")
                return code
            return apply

        def exit_code(value):
            return lambda target, log, probe_dir, code: value

        def touch_outside(target, log, probe_dir, code):
            (probe_dir / "data.txt").write_bytes(b"changed by a broken installer\n")
            return code

        def replace_state(target, log, probe_dir, code):
            text = log.read_text(encoding="utf-8-sig").replace("state=oldver", "state=")
            log.write_text(text, encoding="utf-8-sig")
            return code

        def put(rel_path, name):
            def apply(target, log, probe_dir, code):
                inputs.write(name, target / rel_path)
                return code
            return apply

        def unnormalised_folder(target, log, probe_dir, code):
            """An installer that logs (and so uses) the /TARGET value as passed instead of the normalised folder."""
            text = log.read_text(encoding="utf-8-sig").replace(f"folder={target} ", f"folder={target.as_posix()}/ ")
            log.write_text(text, encoding="utf-8-sig")
            return code

        sabotages = [
            ("T1", 1, unlink("ko_patch/select_locale"), "ko_patch/select_locale", "marker not installed"),
            ("T1", 1, write("config/stats.json", b"changed"), "every other file", "user data changed"),
            ("T1", 1, drop_line("installed: marker"), "log lines in order", "a log line missing"),
            ("T1", 1, add_line("refused reason=x (nothing was changed)"), "no forbidden", "a refusal line in an install"),
            ("T1", 1, exit_code(7), "exit code", "install exit code 7"),
            ("T1", 1, touch_outside, "nothing outside", "a file outside the scenario folder changed"),
            ("T2", 2, unlink("ko_patch/select_locale"), "ko_patch/select_locale", "reinstall without the marker"),
            ("T3", 2, write(PREFS, PREFS_KO), PREFS, "restore left locale ko-KR"),
            ("T3", 2, write("config/accounts/x.json", b"{}"), "every other file", "restore created a file"),
            ("T3c", 1, write("NTE_Drive_Calc.exe", b"MZ other"), "every other file", "refused restore changed the exe"),
            ("T4b", 2, replace_state, "log lines in order", "TEST_OLDVERHASH did not report oldver"),
            ("T6", 1, add_line("installed: exe sha256=0 patch=no"), "no forbidden", "refused run logged an install"),
            ("T6", 1, exit_code(0), "exit code", "refusal with exit code 0"),
            ("T8b", 2, write(f"{DATA}/guide/1.png", b"\x89PNG self-test Korean image 1"), f"{DATA}/guide/1.png",
             "data-root image left Korean"),
            ("T8b", 2, unlink(f"{DATA}/guide/extra_user.png"), "every other file", "the user's own image deleted"),
            ("T10a", 1, write("config/locales/ko-KR.json", b"{}"), "every other file", "refused run installed the pack"),
            # R-Q0: the restored_locale marker, and the locale when patching again after a restore
            ("T3", 2, unlink(RESTORED), RESTORED, "restore changed the locale but left no restored_locale marker"),
            ("T3", 3, write(PREFS, PREFS_ZH), PREFS, "patching again left zh-CN although the marker was there"),
            ("T3", 3, write(RESTORED, RESTORED_MARKER), RESTORED, "patching again kept the restored_locale marker"),
            ("T3", 3, drop_line("repatch: preferences locale zh-CN -> ko-KR"), "log lines in order",
             "patching again did not log the locale change"),
            ("T3e", 3, write(PREFS, PREFS_KO), PREFS, "patching again replaced the en-US the user chose"),
            ("T3e", 3, write(RESTORED, RESTORED_MARKER), RESTORED, "marker kept although the user chose en-US"),
            ("T3f", 2, write(RESTORED, RESTORED_MARKER), RESTORED, "a restore that left zh-CN wrote the marker"),
            ("T3f", 3, write(PREFS, PREFS_KO), PREFS, "patching again without a marker changed the user's zh-CN"),
            ("T3f", 3, add_line("repatch: preferences locale zh-CN -> ko-KR"), "no forbidden",
             "patching again without a marker logged a locale change"),
            ("T9d", 1, unlink(RESTORED), RESTORED, "CRLF restore changed the locale but left no marker"),
            ("T9h", 1, write(RESTORED, RESTORED_MARKER), RESTORED, "a restore that left zh-CN wrote the marker"),
            ("T1", 1, write(PREFS, PREFS_KO), "every other file", "a first install wrote the preferences"),
            # R-Q1: restore deletes ko-KR.json only when it is the shipped pack; the locale step runs either way
            ("T9k", 1, unlink(PACK), PACK, "restore deleted the ko-KR.json the user edited"),
            ("T9k", 1, write(PACK, b"{}"), PACK, "restore changed the ko-KR.json the user edited"),
            ("T9k", 1, write(PREFS, PREFS_KO), PREFS, "the locale step was skipped because the pack was kept"),
            ("T9k", 1, unlink(RESTORED), RESTORED, "no marker although the locale was changed with the pack kept"),
            ("T9k", 1, drop_line("kept (modified"), "log lines in order", "the kept pack was not logged"),
            ("T9k", 1, add_line("restore: pack config\\locales\\ko-KR.json deleted (sha256=0 shipped=yes)"),
             "no forbidden", "restore logged deleting the edited pack"),
            ("T9k", 2, put(PACK, "pack_user"), PACK, "patching again did not install the shipped pack"),
            ("T8a", 2, put(PACK, "pack"), PACK, "restore kept the shipped pack"),
            # ER-08: a /TARGET with forward slashes and a trailing slash must install normally
            ("T11b", 1, exit_code(7), "exit code", "the slash /TARGET stopped the install (exit 7)"),
            ("T11b", 1, unnormalised_folder, "log lines in order", "the slash /TARGET was not normalised"),
        ]
        by_id = {scenario.sid: scenario for scenario in selected}
        unknown = sorted({entry[0] for entry in sabotages} - {scenario.sid for scenario in scenarios()})
        cases.append(("every sabotage names a known scenario", not unknown, ", ".join(unknown) or "yes"))
        for sid, index, sabotage, must_fail, what in sabotages:
            if sid not in by_id:
                continue
            runner = FakeRunner(inputs, sabotage, (sid, index))
            outcome = run_scenario(by_id[sid], root, inputs, runner, fixed, probe)
            failed = [c["name"] for r in outcome["runs"] for c in r["checks"] if not c["ok"]]
            caught = not outcome["ok"] and any(must_fail in name for name in failed)
            cases.append((f"{sid} run {index}: {what} -> caught by '{must_fail}'", caught,
                          f"failed checks: {', '.join(failed[:3]) or 'none'}"))
            (probe / "data.txt").write_bytes(b"outside the scenario folders\n")

        # 3. the static check: passes on the documented list, fails on a shortened or extended one
        good = static_checks(loaded, build)
        cases.append(("T4c passes on the documented list", all(item["ok"] for item in good),
                      "; ".join(f"{item['name']}: {item['detail']}" for item in good if not item["ok"]) or "ok"))
        broken = json.loads(json.dumps(loaded))
        broken["defines"]["OldVerList"] = ",".join(list(DOCUMENTED_OLD)[:15])
        cases.append(("T4c fails when the record lists 15 hashes",
                      not static_checks(broken, build)[0]["ok"], "record check"))
        script = build / "preprocessed" / "TEST.iss"
        script.write_text(script.read_text(encoding="utf-8").replace("';", "," + "0" * 64 + "';"), encoding="utf-8")
        cases.append(("T4c fails when the TEST script has an extra hash",
                      not next(item for item in static_checks(loaded, build) if " TEST script" in item["name"])["ok"],
                      "script check"))

        # 4. inputs: a payload file that differs from the record is refused before anything runs
        (build / "payload" / "ko-KR.json").write_bytes(b"tampered")
        try:
            load_inputs(loaded, build, official, o231, g237, expect231=sha256_file(o231), expect237=sha256_file(g237))
            cases.append(("a tampered payload file is refused", False, "accepted"))
        except Stop as exc:
            cases.append(("a tampered payload file is refused", True, str(exc).split(":")[0]))

        # 5. the command line has the documented form and quotes paths with spaces and Korean
        cmd = command_line(Path("C:/x/setup.exe"), Path("C:/x/l.log"), Path("C:/x/a b/설치 폴더"), True)
        cases.append(("command line form", cmd == '"C:\\x\\setup.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART '
                                                  '/LOG="C:\\x\\l.log" /TARGET="C:\\x\\a b\\설치 폴더" /RESTORE', cmd))
        cmd = command_line(Path("C:/x/setup.exe"), Path("C:/x/l.log"), "C:/x/a b/설치 폴더/", False)
        cases.append(("command line form with a forward-slash string /TARGET (T11b)",
                      cmd == '"C:\\x\\setup.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART '
                             '/LOG="C:\\x\\l.log" /TARGET="C:/x/a b/설치 폴더/"', cmd))

        # 6. the guard of the real runner: T11b's string form lies inside the test root; neighbours and '..' do not
        slash = target_argument(next(s for s in scenarios() if s.sid == "T11b"), ROOT / "T11b")
        outside = [ROOT.parent / (ROOT.name + "_other") / "T11b", str(ROOT / ".." / "T11b"), ROOT]
        cases.append(("the real runner accepts T11b's /TARGET string inside the test root",
                      isinstance(slash, str) and inside_root(slash, ROOT) and inside_root(ROOT / "T11b", ROOT),
                      "accepted" if inside_root(slash, ROOT) else "refused"))
        cases.append(("the real runner refuses a neighbour folder, '..' and the root itself",
                      not any(inside_root(item, ROOT) for item in outside),
                      ", ".join(f"{index}: {'accepted' if inside_root(item, ROOT) else 'refused'}"
                                for index, item in enumerate(outside, 1))))
    except Stop as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    finally:
        remove_tree(base)
    for name, ok, detail in cases:
        print(f"[self-test] {'ok  ' if ok else 'FAIL'} {name}: {detail}")
    ok = all(item[1] for item in cases)
    print(f"{sum(1 for item in cases if item[1])} of {len(cases)} self-test cases passed; no installer was run; "
          f"the self-test folder was deleted: {not base.exists()}")
    print("SELF_TEST_OK" if ok and not base.exists() else "SELF_TEST_FAILED")
    return 0 if ok and not base.exists() else 1


def main(argv: list[str] | None = None) -> int:
    require_interpreter()
    for stream in (sys.stdout, sys.stderr):     # a redirected console uses the ANSI code page: never fail on a name
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description="Scenario matrix for the KO 2.4.0 patch installer (TEST variant).")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true", help="print the scenarios and commands; run nothing")
    mode.add_argument("--self-test", action="store_true", help="check the harness on fake after-states; no installer")
    parser.add_argument("--build", default=str(DEFAULT_BUILD), help="build_installer_ko240.py --test-variant output")
    parser.add_argument("--official", default=str(DEFAULT_OFFICIAL), help="the official 2.4.0 app folder")
    parser.add_argument("--official231", default=str(DEFAULT_OFFICIAL231), help="the official 2.3.1 exe (T4a, T5)")
    parser.add_argument("--global237", default=str(DEFAULT_GLOBAL237), help="the Global 2.3.7 exe (T6)")
    parser.add_argument("--only", help="comma-separated scenario ids (default: all)")
    parser.add_argument("--timeout", type=int, default=300, help="seconds per installer run (default 300)")
    args = parser.parse_args(argv)
    args.root = str(ROOT)
    every = scenarios()
    selected = every
    if args.only:
        wanted = [item.strip() for item in args.only.split(",") if item.strip()]
        unknown = [item for item in wanted if item not in {s.sid for s in every}]
        if unknown:
            print(f"ERROR: unknown scenario id(s): {', '.join(unknown)}", file=sys.stderr)
            return 2
        selected = [s for s in every if s.sid in wanted]
    if args.plan:
        return plan(args, selected)
    if args.self_test:
        return self_test(selected)
    return run_all(args, selected)


if __name__ == "__main__":
    sys.exit(main())
