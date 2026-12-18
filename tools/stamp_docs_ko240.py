"""Fill the {{...}} placeholders of the KO v2.4.0-ko release documents (ko-240-release, plan section E, task E3).

The documents in docs\\ (README.md, RELEASE_NOTES.md, SOURCE_OFFER.md, NOTICE.md) and the installer's texts in
docs\\payload\\ (*.txt) carry {{NAME}} placeholders for values that exist only once the release is built:

  RELEASE_DATE       --date YYYY-MM-DD (not before 2026-11-19, the date of the official 2.4.0 installer)
  PATCH_SHA256       the patched exe: output.sha256 of the build_record.json of build_exe_ko240.py (--exe-record)
  PACK_SHA256        sha256 of --pack (ko-KR.json: the installer ships it and the release attaches it)
  SETUP_SHA256       the release installer: its sha256 in the build_record.json of build_installer_ko240.py
  SETUP_SIZE         its size in bytes with thousands separators (25,336,047)
  SOURCE_ZIP_SHA256  the source zip; only the GitHub release text carries it (--release-body)

Modes (exactly one).  Release order: --payload, the installer build, --root, the source export, --release-body.
  --payload       fill RELEASE_DATE and PATCH_SHA256 in docs\\payload\\*.txt only.  Run it after the release exe
                  build and before the installer build, which ships these texts in {app}\\ko_patch.
  --root          fill RELEASE_DATE, PATCH_SHA256, PACK_SHA256, SETUP_SHA256 and SETUP_SIZE in the four documents
                  of docs\\ and delete the RELEASE_NOTES.md line that holds {{SOURCE_ZIP_SHA256}}: the tag and the
                  source zip carry these files, and a file inside the zip cannot hold the zip's own hash.  The
                  installer record must have shipped this exe, this ko-KR.json and today's docs\\payload texts,
                  stamped for the same date and exe.
  --release-body  write the GitHub release text to --out, a file under build\\: the v2.4.0-ko entry of
                  RELEASE_NOTES.md (filled) with the source-zip SHA-256 line restored from the export's manifest.json.
                  The zip must lie beside the manifest with that hash, and docs\\RELEASE_NOTES.md must be the copy
                  the zip holds.  docs\\ is only read.  A release body refuses TODO( boxes and SYNC/REFRESH notes.
  --check         list the placeholders, TODO( boxes and <!-- SYNC/REFRESH notes left in each document.

Each build record and the manifest must name release v2.4.0-ko and the purpose given by --purpose (default
release), and each build record must say ok; a passed export is the one that kept its zip.  The exe and the
installer beside their records must still have the recorded size and sha256.  Unknown or malformed placeholders
and placeholders without a value in the mode are refused.  A refusal lists every problem found and writes nothing:
the documents change only after every check passed, and each is replaced whole.  The tool never removes a TODO(
box or a SYNC/REFRESH note (the final docs pass does that by hand), keeps each file's BOM and line endings, and
starts nothing: the exe, the installer and the zip are only hashed.

usage (base CPython 3.11.15 with -I -B; the documents are found from this file's location, ..\\docs):
  python -I -B tools\\stamp_docs_ko240.py --payload --date YYYY-MM-DD --exe-record <exe build>\\build_record.json
  python -I -B tools\\stamp_docs_ko240.py --root --date YYYY-MM-DD --exe-record <exe build>\\build_record.json
      --pack <ko-KR.json> --installer-record <installer build>\\build_record.json
  python -I -B tools\\stamp_docs_ko240.py --release-body --source-manifest <export folder>\\manifest.json
      --out build\\release_body_v2.4.0-ko.md
  python -I -B tools\\stamp_docs_ko240.py --check
  add --purpose rehearsal to stamp a copy of the release folder with rehearsal records.
Reports name files relative to WORK (the folder that holds ko-240-release), never by an absolute path.
exit status: 0 done (--check: nothing left), 1 --check found something, 2 usage or environment error, 3 refused.
Stdlib only.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import hashlib
import json
import os
import platform
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

EXPECTED_PYTHON = (3, 11, 15)
REPO = Path(__file__).resolve().parents[1]                  # ko-240-release
WORK = REPO.parent
DOCS = REPO / "docs"
PAYLOAD = DOCS / "payload"
BUILD = REPO / "build"

RELEASE = "v2.4.0-ko"
ROOT_DOCS = ("README.md", "RELEASE_NOTES.md", "SOURCE_OFFER.md", "NOTICE.md")
PAYLOAD_SHIPPED = ("README.txt", "LICENSE.txt", "SOURCE_OFFER.txt", "NOTICE.txt")     # what the installer ships
NOTES = "RELEASE_NOTES.md"
EXE_NAME = "NTE_Drive_Calc.exe"
SETUP_NAME = "NTE_Drive_Calc_2.4.0_KO_Patch_Setup.exe"
ZIP_NAME = "NTE_Drive_Calc_2.4.0_KO_source.zip"
EXE_TOOL = "build_exe_ko240.py"
INSTALLER_TOOL = "build_installer_ko240.py"
EARLIEST_DATE = datetime.date(2026, 11, 19)                 # the official NTE_Drive_Calc_Setup_2.4.0.exe

KNOWN = ("RELEASE_DATE", "PATCH_SHA256", "PACK_SHA256", "SETUP_SHA256", "SETUP_SIZE", "SOURCE_ZIP_SHA256")
ZIP_KEY = "SOURCE_ZIP_SHA256"
PLACEHOLDER = re.compile(r"\{\{([^{}\r\n]*)\}\}")
BRACES = re.compile(r"\{\{|\}\}")
UPPER_NAME = re.compile(r"[A-Z0-9_]+")
TODO_MARK = "TODO("
NOTE_MARK = re.compile(r"<!--\s*(SYNC|REFRESH)\b")
SHA256_HEX = re.compile(r"[0-9a-f]{64}")
DATE_TEXT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
ZIP_TEMPLATE_LINE = re.compile(r"\{\{SOURCE_ZIP_SHA256\}\}  " + re.escape(ZIP_NAME))
ZIP_FILLED_LINE = re.compile(r"[0-9a-f]{64}  " + re.escape(ZIP_NAME))
PACK_HASH_LINE = re.compile(r"[0-9a-f]{64}  ko-KR\.json")
ENTRY_HEADING = re.compile(r"# v[0-9]")
LINE = re.compile(r"[^\n]*\n|[^\n]+\Z")
BOM = b"\xef\xbb\xbf"
EXIT_OK, EXIT_FOUND, EXIT_USAGE, EXIT_REFUSED = 0, 1, 2, 3


class Refused(Exception):
    """Inputs the documents must not be stamped with; nothing has been written."""

    def __init__(self, problems: str | list[str]):
        self.problems = [problems] if isinstance(problems, str) else list(problems)
        super().__init__("; ".join(self.problems))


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
        raise SystemExit(EXIT_USAGE)


def rel(path: Path) -> str:
    """A path for reports: relative to WORK with forward slashes, never an absolute path."""
    real = Path(os.path.realpath(path))
    try:
        return real.relative_to(Path(os.path.realpath(WORK))).as_posix()
    except ValueError:
        return "<outside WORK>/" + real.name


def shown(value: object, limit: int = 60) -> str:
    """A value from an input file, made printable on any console and kept short."""
    text = str(value).encode("ascii", "backslashreplace").decode("ascii")
    return text if len(text) <= limit else text[:limit] + "..."


def sha256_file(path: Path) -> tuple[str, int]:
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def line_no(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def split_lines(text: str) -> list[str]:
    """The lines of a text with their endings; "".join() gives the text back and indexes match line_no() - 1."""
    return LINE.findall(text)


def endings(text: str) -> tuple[int, int, int]:
    """(CRLF, lone LF, lone CR) counts of a text."""
    crlf = text.count("\r\n")
    return crlf, text.count("\n") - crlf, text.count("\r") - crlf


# ── documents ────────────────────────────────────────────────────────────────────────────────────────────────────

@dataclass
class Doc:
    path: Path
    raw: bytes
    bom: bool
    text: str

    @property
    def name(self) -> str:
        return rel(self.path)


@dataclass
class Found:
    placeholders: list = field(default_factory=list)       # (line, name) of every {{...}} token
    malformed: list = field(default_factory=list)          # lines with an unpaired {{ or }}
    todo: list = field(default_factory=list)               # lines holding TODO(
    notes: list = field(default_factory=list)              # (line, SYNC|REFRESH)

    def count(self) -> int:
        return len(self.placeholders) + len(self.malformed) + len(self.todo) + len(self.notes)


def read_doc(path: Path, problems: list[str]) -> Doc | None:
    if not path.is_file():
        problems.append(f"{rel(path)} is missing")
        return None
    raw = path.read_bytes()
    bom = raw.startswith(BOM)
    try:
        text = raw[len(BOM) if bom else 0:].decode("utf-8")
    except UnicodeDecodeError as exc:
        problems.append(f"{rel(path)} is not UTF-8 (byte {exc.start})")
        return None
    return Doc(path, raw, bom, text)


def scan(text: str) -> Found:
    found = Found()
    spans = []
    for match in PLACEHOLDER.finditer(text):
        spans.append((match.start(), match.end()))
        found.placeholders.append((line_no(text, match.start()), match.group(1)))
    found.malformed = sorted({line_no(text, match.start()) for match in BRACES.finditer(text)
                              if not any(start <= match.start() < end for start, end in spans)})
    found.todo = [number for number, line in enumerate(text.split("\n"), 1) if TODO_MARK in line]
    found.notes = [(line_no(text, match.start()), match.group(1)) for match in NOTE_MARK.finditer(text)]
    return found


def placeholder_problems(doc: Doc, available: set[str], zip_line_allowed: bool) -> list[str]:
    """Unknown or malformed placeholders, and known ones this mode has no value for."""
    found, problems = scan(doc.text), []
    for line in found.malformed:
        problems.append(f"{doc.name}:{line}: malformed placeholder (an unpaired '{{{{' or '}}}}')")
    for line, name in found.placeholders:
        token = "{{" + shown(name, 40) + "}}"
        if not UPPER_NAME.fullmatch(name) or name not in KNOWN:
            problems.append(f"{doc.name}:{line}: unknown placeholder {token}")
        elif name not in available and not (zip_line_allowed and name == ZIP_KEY):
            problems.append(f"{doc.name}:{line}: {token} has no value in this mode")
    return problems


@dataclass
class Plan:
    doc: Doc
    new: bytes
    filled: dict
    deleted_line: int | None = None


def zip_line_problems(doc: Doc) -> tuple[list[str], int | None]:
    """--root on RELEASE_NOTES.md: the {{SOURCE_ZIP_SHA256}} line to delete (index), or the problems with it."""
    lines = split_lines(doc.text)
    problems = []
    filled = [index for index, line in enumerate(lines) if ZIP_FILLED_LINE.fullmatch(line.rstrip("\r\n"))]
    for index in filled:
        problems.append(f"{doc.name}:{index + 1}: a filled source-zip hash line; the tag and the zip copy must "
                        f"not carry it")
    hits = [index for index, line in enumerate(lines) if "{{" + ZIP_KEY + "}}" in line]
    if len(hits) > 1:
        problems.append(f"{doc.name}: {{{{{ZIP_KEY}}}}} appears on {len(hits)} lines (lines "
                        + ", ".join(str(index + 1) for index in hits) + "); expected one hash line")
        return problems, None
    if hits and not ZIP_TEMPLATE_LINE.fullmatch(lines[hits[0]].rstrip("\r\n")):
        problems.append(f"{doc.name}:{hits[0] + 1}: the {{{{{ZIP_KEY}}}}} line is not the plain hash line "
                        f"'{{{{{ZIP_KEY}}}}}  {ZIP_NAME}'; it is not deleted blindly")
        return problems, None
    return problems, (hits[0] if hits else None)


def plan_doc(doc: Doc, values: dict[str, str], delete_index: int | None = None) -> Plan:
    """The stamped bytes of one document whose placeholder problems were already ruled out."""
    text, deleted = doc.text, None
    expected = endings(text)
    if delete_index is not None:
        lines = split_lines(text)
        removed = lines.pop(delete_index)
        expected = tuple(a - b for a, b in zip(expected, endings(removed)))
        text, deleted = "".join(lines), delete_index + 1
    filled = collections.Counter()

    def put(match: re.Match) -> str:
        filled[match.group(1)] += 1
        return values[match.group(1)]

    new_text = PLACEHOLDER.sub(put, text)
    left = scan(new_text)
    if left.placeholders or left.malformed:                   # values are validated; this is a self-check
        raise RuntimeError(f"{doc.name}: placeholders left after stamping")
    if endings(new_text) != expected:
        raise RuntimeError(f"{doc.name}: the line endings would change")
    new = (BOM if doc.bom else b"") + new_text.encode("utf-8")
    return Plan(doc, new, dict(filled), deleted)


def write_plans(plans: list[Plan]) -> list[Plan]:
    """Replace the changed documents.  Every new file is written beside its target and read back first; a document
    that changed on disk since it was read stops the run before any target is replaced."""
    changed = [plan for plan in plans if plan.new != plan.doc.raw]
    temps: list[Path] = []
    try:
        for plan in changed:
            temp = plan.doc.path.with_name(plan.doc.path.name + ".stamp-tmp")
            temps.append(temp)
            temp.write_bytes(plan.new)
            if temp.read_bytes() != plan.new:
                raise OSError(f"{rel(temp)} reads back differently")
        moved = [plan.doc.name for plan in plans if plan.doc.path.read_bytes() != plan.doc.raw]
        if moved:
            raise Refused(f"{', '.join(moved)} changed on disk while being stamped; run again")
    except BaseException:
        for temp in temps:
            temp.unlink(missing_ok=True)
        raise
    for plan, temp in zip(changed, temps):
        os.replace(temp, plan.doc.path)
    return changed


# ── inputs ───────────────────────────────────────────────────────────────────────────────────────────────────────

def check_date(value: str, problems: list[str]) -> str | None:
    if not DATE_TEXT.fullmatch(value or ""):
        problems.append(f"--date {shown(value)} is not YYYY-MM-DD")
        return None
    try:
        day = datetime.date.fromisoformat(value)
    except ValueError:
        problems.append(f"--date {value} is not a calendar date")
        return None
    if day < EARLIEST_DATE:
        problems.append(f"--date {value} is before {EARLIEST_DATE.isoformat()}, the date of the official 2.4.0 "
                        f"installer")
        return None
    return value


def load_json(path: Path, label: str, problems: list[str]) -> dict | None:
    if not path.is_file():
        problems.append(f"{label} {rel(path)} does not exist")
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        problems.append(f"{label} {rel(path)} is unreadable ({type(exc).__name__})")
        return None
    if not isinstance(data, dict):
        problems.append(f"{label} {rel(path)} is not a JSON object")
        return None
    return data


def record_problems(record: dict, label: str, tool: str, purpose: str) -> list[str]:
    problems = []
    if tool not in str(record.get("record", "")):
        problems.append(f"{label} is not a build record of {tool}")
    if record.get("release") != RELEASE:
        problems.append(f"{label} is for release {shown(record.get('release'))}, not {RELEASE}")
    if record.get("ok") is not True:
        problems.append(f"{label} says the build did not pass (ok {shown(record.get('ok'))})")
    if record.get("purpose") != purpose:
        problems.append(f"{label} is from a {shown(record.get('purpose'))} build, not {purpose} (--purpose)")
    return problems


def file_matches(path: Path, sha: str, size: object, what: str, problems: list[str]) -> None:
    if not path.is_file():
        problems.append(f"{what} {rel(path)} is not there")
        return
    actual, actual_size = sha256_file(path)
    if actual != sha or (isinstance(size, int) and size != actual_size):
        problems.append(f"{what} {rel(path)} is not the recorded file (sha256 {actual[:12]}..., {actual_size:,} bytes;"
                        f" the record says {sha[:12]}..., {shown(size)} bytes): rebuilt, replaced or signed after "
                        f"the build?")


def exe_hash(path: Path, purpose: str, problems: list[str]) -> str | None:
    """PATCH_SHA256: output.sha256 of the exe build record; the exe beside the record must be that file."""
    label = "--exe-record"
    record = load_json(path, label, problems)
    if record is None:
        return None
    mine = record_problems(record, label, EXE_TOOL, purpose)
    output = record.get("output") if isinstance(record.get("output"), dict) else {}
    sha = output.get("sha256")
    if not (isinstance(sha, str) and SHA256_HEX.fullmatch(sha)):
        mine.append(f"{label} has no output.sha256")
    elif output.get("PatchHash", sha) != sha:
        mine.append(f"{label}: output.PatchHash differs from output.sha256")
    if not mine:
        exe = path.parent / Path(str(output.get("exe") or EXE_NAME)).name
        file_matches(exe, sha, output.get("size"), "the exe beside --exe-record", mine)
    problems += mine
    return None if mine else sha


def pack_hash(path: Path, problems: list[str]) -> str | None:
    if not path.is_file():
        problems.append(f"--pack {rel(path)} does not exist")
        return None
    return sha256_file(path)[0]


def installer_values(path: Path, purpose: str, patch: str | None, pack: str | None, payload: dict[str, Doc],
                     problems: list[str]) -> tuple[str, int] | None:
    """SETUP_SHA256 and SETUP_SIZE from the installer build record, after checking that this installer ships the
    exe of --exe-record, the ko-KR.json of --pack and the docs\\payload texts as they are now."""
    label = "--installer-record"
    record = load_json(path, label, problems)
    if record is None:
        return None
    mine = record_problems(record, label, INSTALLER_TOOL, purpose)
    defines = record.get("defines") if isinstance(record.get("defines"), dict) else {}
    inputs = record.get("inputs") if isinstance(record.get("inputs"), dict) else {}

    def recorded(*values: object) -> set:
        return {value for value in values if value is not None}

    exe_info = inputs.get("exe") if isinstance(inputs.get("exe"), dict) else {}
    shipped = recorded(defines.get("PatchHash"), exe_info.get("sha256"))
    if patch is not None and shipped != {patch}:
        mine.append(f"{label}: the installer ships the exe {', '.join(sorted(map(shown, shipped))) or '(none)'}, "
                    f"not the one of --exe-record ({patch})")
    pack_info = inputs.get("pack") if isinstance(inputs.get("pack"), dict) else {}
    shipped = recorded(defines.get("PackHash"), pack_info.get("sha256"))
    if pack is not None and shipped != {pack}:
        mine.append(f"{label}: the installer ships the ko-KR.json {', '.join(sorted(map(shown, shipped))) or '(none)'},"
                    f" not --pack ({pack})")
    docs_info = inputs.get("docs") if isinstance(inputs.get("docs"), dict) else {}
    if docs_info.get("source") != "docs":
        mine.append(f"{label}: the installer was built without the docs\\payload texts "
                    f"(source {shown(docs_info.get('source'))})")
    staged_files = (record.get("payload") or {}).get("files") if isinstance(record.get("payload"), dict) else None
    staged = {entry.get("name"): entry for entry in staged_files or [] if isinstance(entry, dict)}
    for name in PAYLOAD_SHIPPED:
        doc = payload.get(name)
        if doc is None:
            continue                                          # reported with the payload documents
        entry = staged.get(name)
        if entry is None:
            mine.append(f"{label} lists no payload file {name}")
        elif entry.get("sha256") != hashlib.sha256(doc.raw).hexdigest():
            mine.append(f"{doc.name} is not the text the installer ships (changed after the installer build; "
                        f"rebuild the installer)")
    variants = [entry for entry in record.get("variants") or [] if isinstance(entry, dict)
                and (entry.get("variant") or entry.get("label")) == "release"]
    sha = size = None
    if len(variants) != 1:
        mine.append(f"{label} lists {len(variants)} release installers, expected 1")
    else:
        variant = variants[0]
        sha, size = variant.get("sha256"), variant.get("size")
        if variant.get("output") != SETUP_NAME:
            mine.append(f"{label}: the release installer is {shown(variant.get('output'))}, not {SETUP_NAME}")
        if not (isinstance(sha, str) and SHA256_HEX.fullmatch(sha)):
            mine.append(f"{label}: the release installer has no sha256")
        if not (isinstance(size, int) and not isinstance(size, bool) and size > 0):
            mine.append(f"{label}: the release installer has no size")
        if not mine:
            file_matches(path.parent / SETUP_NAME, sha, size, "the installer beside --installer-record", mine)
    problems += mine
    return None if mine else (sha, size)


def zip_hash(path: Path, purpose: str, notes: Doc, problems: list[str]) -> str | None:
    """SOURCE_ZIP_SHA256 from the export's manifest.json.  The zip beside it must have that hash (an export that
    failed a gate deletes its zip), and the RELEASE_NOTES.md the zip holds must be docs\\RELEASE_NOTES.md."""
    label = "--source-manifest"
    manifest = load_json(path, label, problems)
    if manifest is None:
        return None
    mine = []
    if manifest.get("release") != RELEASE:
        mine.append(f"{label} is for release {shown(manifest.get('release'))}, not {RELEASE}")
    if manifest.get("purpose") != purpose:
        mine.append(f"{label} is from a {shown(manifest.get('purpose'))} export, not {purpose} (--purpose)")
    info = manifest.get("zip") if isinstance(manifest.get("zip"), dict) else None
    sha = None
    if info is None:
        mine.append(f"{label} records no zip")
    else:
        sha, size = info.get("sha256"), info.get("size")
        if info.get("name") != ZIP_NAME:
            mine.append(f"{label}: the zip is {shown(info.get('name'))}, not {ZIP_NAME}")
        if not (isinstance(sha, str) and SHA256_HEX.fullmatch(sha)):
            mine.append(f"{label}: the zip has no sha256")
        if not mine:
            file_matches(path.parent / ZIP_NAME, sha, size, "the source zip beside --source-manifest (a failed "
                         "export deletes it)", mine)
    files = {entry.get("path"): entry for entry in manifest.get("files") or [] if isinstance(entry, dict)}
    entry = files.get(NOTES)
    if entry is None:
        mine.append(f"{label} lists no {NOTES}")
    elif entry.get("sha256") != hashlib.sha256(notes.raw).hexdigest():
        mine.append(f"{notes.name} is not the {NOTES} the source zip holds (changed after the export?)")
    problems += mine
    return None if mine else sha


def out_path(value: str, problems: list[str]) -> Path | None:
    out = Path(value).resolve()
    build = BUILD.resolve()
    if out == build or build not in out.parents:
        problems.append(f"--out {rel(out)} is not a file under {rel(build)}")
        return None
    if out.is_dir():
        problems.append(f"--out {rel(out)} is a folder")
        return None
    probe = out.parent
    while probe != build:
        if probe.exists() and not probe.is_dir():
            problems.append(f"--out: {rel(probe)} is a file, not a folder")
            return None
        probe = probe.parent
    return out


# ── modes ────────────────────────────────────────────────────────────────────────────────────────────────────────

def read_payload(problems: list[str]) -> dict[str, Doc]:
    docs = {}
    if not PAYLOAD.is_dir():
        problems.append(f"{rel(PAYLOAD)} is missing")
        return docs
    names = sorted({path.name for path in PAYLOAD.glob("*.txt") if path.is_file()} | set(PAYLOAD_SHIPPED))
    for name in names:
        doc = read_doc(PAYLOAD / name, problems)
        if doc is not None:
            docs[name] = doc
    return docs


def read_root(problems: list[str]) -> dict[str, Doc]:
    docs = {}
    for name in ROOT_DOCS:
        doc = read_doc(DOCS / name, problems)
        if doc is not None:
            docs[name] = doc
    return docs


def leftovers(docs) -> str:
    todo = sum(len(scan(doc.text).todo) for doc in docs)
    notes = sum(len(scan(doc.text).notes) for doc in docs)
    return f"left for the final docs pass (by hand): {todo} TODO( lines, {notes} SYNC/REFRESH notes"


def report_plans(plans: list[Plan], changed: list[Plan], mode: str) -> None:
    width = max(len(plan.doc.name) for plan in plans)
    for plan in plans:
        parts = [f"{name} x{count}" for name, count in sorted(plan.filled.items())]
        if plan.deleted_line is not None:
            parts.append(f"source-zip line {plan.deleted_line} deleted")
        print(f"{plan.doc.name:<{width}}  {', '.join(parts) if parts else 'no placeholders, unchanged'}")
    print(leftovers([plan.doc for plan in plans]))
    print(f"STAMP_OK {mode}: {len(changed)} file(s) changed")


def stamp(docs: dict[str, Doc], values: dict[str, str | None], mode: str, problems: list[str],
          zip_doc: str | None = None) -> int:
    """Check every document (unknown, malformed or value-less placeholders; the source-zip line); fill and replace
    them only if neither the documents nor the inputs (problems so far) showed a problem."""
    delete_index = None
    for name, doc in docs.items():
        problems += placeholder_problems(doc, set(values), zip_line_allowed=(name == zip_doc))
        if name == zip_doc:
            zip_problems, delete_index = zip_line_problems(doc)
            problems += zip_problems
    if not problems and not any(scan(doc.text).placeholders for doc in docs.values()):
        problems.append("no placeholders left in " + ", ".join(doc.name for doc in docs.values())
                        + ": already stamped? Restore the templates from git to stamp again")
    if problems:
        raise Refused(problems)
    print("; ".join(f"{key} {value}" for key, value in values.items()))
    plans = [plan_doc(doc, values, delete_index if name == zip_doc else None) for name, doc in docs.items()]
    changed = write_plans(plans)
    report_plans(plans, changed, mode)
    return EXIT_OK


def mode_payload(args) -> int:
    problems: list[str] = []
    date = check_date(args.date, problems)
    patch = exe_hash(Path(args.exe_record), args.purpose, problems)
    docs = read_payload(problems)
    return stamp(docs, {"RELEASE_DATE": date, "PATCH_SHA256": patch}, "payload", problems)


def mode_root(args) -> int:
    problems: list[str] = []
    date = check_date(args.date, problems)
    patch = exe_hash(Path(args.exe_record), args.purpose, problems)
    pack = pack_hash(Path(args.pack), problems)
    payload = read_payload(problems)
    unstamped = [doc for doc in payload.values() if scan(doc.text).placeholders or scan(doc.text).malformed]
    if unstamped:
        problems.append("docs\\payload still has placeholders (" + ", ".join(doc.name for doc in unstamped)
                        + "): run --payload, then build the installer, before --root")
    else:
        if date is not None and payload and not any(date in doc.text for doc in payload.values()):
            problems.append(f"docs\\payload was stamped with another date than {date}; the installer would ship it")
        if patch is not None and payload and not any(patch in doc.text for doc in payload.values()):
            problems.append("docs\\payload was stamped for another exe than --exe-record; the installer would "
                            "ship it")
    setup = installer_values(Path(args.installer_record), args.purpose, patch, pack, payload, problems)
    docs = read_root(problems)
    values = {"RELEASE_DATE": date, "PATCH_SHA256": patch, "PACK_SHA256": pack,
              "SETUP_SHA256": setup[0] if setup else None, "SETUP_SIZE": f"{setup[1]:,}" if setup else None}
    return stamp(docs, values, "root", problems, zip_doc=NOTES)


def release_entry(notes: Doc, zip_sha: str) -> tuple[str, int]:
    """The v2.4.0-ko entry of RELEASE_NOTES.md with the source-zip line restored (filled in place if the template
    line is still there, else inserted after the ko-KR.json hash line, where the template had it)."""
    lines = split_lines(notes.text)
    if not lines or not lines[0].startswith(f"# {RELEASE} "):
        raise Refused(f"{notes.name} does not start with the '# {RELEASE} ...' entry")
    end = next((index for index in range(1, len(lines)) if ENTRY_HEADING.match(lines[index])), len(lines))
    entry = lines[:end]
    while entry and entry[-1].strip() in ("", "---"):
        entry.pop()
    if any(ZIP_FILLED_LINE.fullmatch(line.rstrip("\r\n")) for line in entry):
        raise Refused(f"{notes.name} already carries a filled source-zip line; the tag copy must not")
    hits = [index for index, line in enumerate(entry) if "{{" + ZIP_KEY + "}}" in line]
    if hits:
        if len(hits) != 1 or not ZIP_TEMPLATE_LINE.fullmatch(entry[hits[0]].rstrip("\r\n")):
            raise Refused(f"{notes.name}: the {{{{{ZIP_KEY}}}}} line is not one plain hash line")
        index = hits[0]
        entry[index] = entry[index].replace("{{" + ZIP_KEY + "}}", zip_sha)
    else:
        anchors = [index for index, line in enumerate(entry) if PACK_HASH_LINE.fullmatch(line.rstrip("\r\n"))]
        if len(anchors) != 1:
            raise Refused(f"{notes.name}: {len(anchors)} 'sha256  ko-KR.json' lines in the {RELEASE} entry; the "
                          f"source-zip line goes after exactly one")
        anchor = entry[anchors[0]]
        ending = anchor[len(anchor.rstrip("\r\n")):]
        index = anchors[0] + 1
        entry.insert(index, f"{zip_sha}  {ZIP_NAME}{ending}")
    if not entry[-1].endswith(("\n", "\r")):
        entry[-1] += "\r\n" if "\r\n" in notes.text else "\n"
    return "".join(entry), index + 1


def mode_release_body(args) -> int:
    problems: list[str] = []
    out = out_path(args.out, problems)
    notes = read_doc(DOCS / NOTES, problems)
    zip_sha = zip_hash(Path(args.source_manifest), args.purpose, notes, problems) if notes else None
    if problems:
        raise Refused(problems)
    body, zip_line = release_entry(notes, zip_sha)
    found = scan(body)
    left = [f"line {line}: {{{{{shown(name, 40)}}}}}" for line, name in found.placeholders]
    left += [f"line {line}: malformed placeholder" for line in found.malformed]
    if left:
        raise Refused([f"{notes.name}: the {RELEASE} entry still has placeholders (run --root first): "
                       + "; ".join(left)])
    unfinished = [f"line {line}: TODO(" for line in found.todo] + [f"line {line}: {kind} note"
                                                                   for line, kind in found.notes]
    if unfinished and args.purpose == "release":
        raise Refused([f"the {RELEASE} entry still has a TODO( box or an internal note, which a release text must "
                       "not show (the final docs pass removes them): " + "; ".join(unfinished)])
    data = body.encode("utf-8")
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_name(out.name + ".stamp-tmp")
    try:
        temp.write_bytes(data)
        if temp.read_bytes() != data:
            raise OSError(f"{rel(temp)} reads back differently")
        os.replace(temp, out)
    finally:
        temp.unlink(missing_ok=True)
    print(f"SOURCE_ZIP_SHA256 {zip_sha} (line {zip_line} of the text)")
    if unfinished:
        print(f"note ({args.purpose}): the text still shows " + "; ".join(unfinished))
    print(f"RELEASE_BODY_OK {rel(out)}: {body.count(chr(10))} lines, {len(data):,} bytes, sha256 "
          f"{hashlib.sha256(data).hexdigest()}; docs unchanged")
    return EXIT_OK


def mode_check(args) -> int:
    problems: list[str] = []
    docs = list(read_root(problems).values()) + list(read_payload(problems).values())
    if problems:
        raise Refused(problems)
    totals = collections.Counter()
    for doc in docs:
        found = scan(doc.text)
        items = []
        if found.placeholders:
            items.append("placeholders " + ", ".join(
                f"{{{{{shown(name, 40)}}}}}:{line}" + ("" if UPPER_NAME.fullmatch(name) and name in KNOWN
                                                        else " (unknown)") for line, name in found.placeholders))
        if found.malformed:
            items.append("malformed placeholders on lines " + ", ".join(map(str, found.malformed)))
        if found.todo:
            items.append("TODO( on lines " + ", ".join(map(str, found.todo)))
        if found.notes:
            items.append("notes " + ", ".join(f"{kind}:{line}" for line, kind in found.notes))
        totals.update(placeholders=len(found.placeholders) + len(found.malformed), todo=len(found.todo),
                      notes=len(found.notes), files=1 if items else 0)
        print(f"{doc.name}: " + ("; ".join(items) if items else "clean"))
    if totals["files"]:
        print(f"CHECK: {totals['placeholders']} placeholder(s), {totals['todo']} TODO( line(s) and {totals['notes']} "
              f"SYNC/REFRESH note(s) left in {totals['files']} of {len(docs)} files")
        return EXIT_FOUND
    print(f"CHECK_OK: no placeholders, TODO( boxes or SYNC/REFRESH notes in {len(docs)} files")
    return EXIT_OK


MODES = {"payload": (mode_payload, ("date", "exe_record")),
         "root": (mode_root, ("date", "exe_record", "pack", "installer_record")),
         "release_body": (mode_release_body, ("source_manifest", "out")),
         "check": (mode_check, ())}
VALUE_OPTIONS = ("date", "exe_record", "pack", "installer_record", "source_manifest", "out")


def parse_args(argv: list[str] | None):
    parser = argparse.ArgumentParser(prog="stamp_docs_ko240.py", description=__doc__.split("\n\n")[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--payload", action="store_true", help="fill docs\\payload\\*.txt (before the installer build)")
    group.add_argument("--root", action="store_true", help="fill the four documents of docs\\ (after the installer "
                                                           "build) and delete the source-zip line")
    group.add_argument("--release-body", action="store_true", help="write the GitHub release text to --out")
    group.add_argument("--check", action="store_true", help="list what is left in the documents")
    parser.add_argument("--date", help="RELEASE_DATE, YYYY-MM-DD")
    parser.add_argument("--exe-record", help="build_record.json of the exe build (build_exe_ko240.py)")
    parser.add_argument("--pack", help="the ko-KR.json the installer ships and the release attaches")
    parser.add_argument("--installer-record", help="build_record.json of the installer build "
                                                   "(build_installer_ko240.py)")
    parser.add_argument("--source-manifest", help="manifest.json of the source export (export_source.py)")
    parser.add_argument("--out", help="the release text to write, a file under build\\")
    parser.add_argument("--purpose", choices=("release", "rehearsal"), default="release",
                        help="the purpose the records and the manifest must name (default release)")
    args = parser.parse_args(argv)
    mode = next(name for name in MODES if getattr(args, name))
    needed = MODES[mode][1]
    missing = ["--" + name.replace("_", "-") for name in needed if not getattr(args, name)]
    extra = ["--" + name.replace("_", "-") for name in VALUE_OPTIONS
             if name not in needed and getattr(args, name) is not None]
    if missing:
        parser.error(f"--{mode.replace('_', '-')} needs {', '.join(missing)}")
    if extra:
        parser.error(f"--{mode.replace('_', '-')} does not take {', '.join(extra)}")
    return mode, args


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    require_interpreter()
    mode, args = parse_args(argv)
    try:
        return MODES[mode][0](args)
    except Refused as exc:
        print("REFUSED (nothing written):", file=sys.stderr)
        for problem in exc.problems:
            print(f"  - {problem}", file=sys.stderr)
        return EXIT_REFUSED
    except OSError as exc:
        print(f"ERROR: {type(exc).__name__}: {shown(exc, 200)}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
