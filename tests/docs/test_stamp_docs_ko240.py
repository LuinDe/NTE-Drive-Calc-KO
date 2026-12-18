"""Tests of tools/stamp_docs_ko240.py (ko-240-release, task E3), the stamper of the v2.4.0-ko release documents.

Every test builds a fresh release tree in the system temp folder (WORK/ko-240-release with tools/, docs/ and build/),
copies the tool into it and runs it there the way the maintainer does (base CPython 3.11.15 with -I -B), so the real
documents and build outputs are only read, never written.  The documents are small templates in the style of the real
ones: the payload texts with BOM and CRLF, LICENSE.txt with CRLF only, README.md and SOURCE_OFFER.md with LF,
RELEASE_NOTES.md with CRLF and an older entry below the v2.4.0-ko one, NOTICE.md with BOM and LF.  The build records,
the exe, the installer and the source zip are made-up files that carry the fields the tool reads.  RealDocumentsTest
stamps a copy of the real docs folder (skipped where it is absent or holds no placeholder any more).

Covered: every mode (--payload, --root, --release-body, --check), BOM and line endings kept byte for byte, the
source-zip line (deleted by --root, restored by --release-body), refusals that write nothing (the whole temporary tree
is compared byte for byte before and after, so a left-over temporary file fails too), usage errors, the -I -B
requirement, and reports that never show an absolute path.

usage (base CPython 3.11.15; stdlib only):
  <WORK>\\python\\cpython-3.11.15-windows-x86_64-none\\python.exe -I -B <WORK>\\ko-240-release\\tests\\docs\\test_stamp_docs_ko240.py [-v]
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]                  # ko-240-release
TOOL = REPO / "tools" / "stamp_docs_ko240.py"
REAL_DOCS = REPO / "docs"
EXPECTED_PYTHON = (3, 11, 15)

RELEASE = "v2.4.0-ko"
EXE_NAME = "NTE_Drive_Calc.exe"
SETUP_NAME = "NTE_Drive_Calc_2.4.0_KO_Patch_Setup.exe"
ZIP_NAME = "NTE_Drive_Calc_2.4.0_KO_source.zip"
NOTES = "RELEASE_NOTES.md"
ROOT_NAMES = ("README.md", NOTES, "SOURCE_OFFER.md", "NOTICE.md")
SHIPPED = ("README.txt", "LICENSE.txt", "SOURCE_OFFER.txt", "NOTICE.txt")
PAYLOAD_NAMES = tuple("payload/" + name for name in SHIPPED)
BOM = b"\xef\xbb\xbf"
DATE = "2026-12-20"
SETUP_SIZE = 1_234_567
ZIP_TEMPLATE = "{{SOURCE_ZIP_SHA256}}  " + ZIP_NAME
PLACEHOLDER = re.compile(r"\{\{[^{}\r\n]*\}\}")
UNFINISHED = re.compile(r"TODO\(|<!--\s*(?:SYNC|REFRESH)\b")

# ── templates in the style of the real documents ──────────────────────────────────────────────────────────────────

NOTES_ENTRY = (
    "# v2.4.0-ko — 공식 2.4.0용 한국어 패치 ({{RELEASE_DATE}})\n"
    "\n"
    "> [!IMPORTANT]\n"
    "> **TODO(공개 전 관리자 확인):** 허락 문장을 바꾼 뒤 이 상자를 지워 주세요.\n"
    "\n"
    "## 파일\n"
    "\n"
    "| 파일 | 설명 |\n"
    "|---|---|\n"
    "| `NTE_Drive_Calc_2.4.0_KO_Patch_Setup.exe` | 패치 설치 파일({{SETUP_SIZE}}바이트) |\n"
    "\n"
    "## SHA256\n"
    "\n"
    "```\n"
    "{{SETUP_SHA256}}  NTE_Drive_Calc_2.4.0_KO_Patch_Setup.exe\n"
    "{{PACK_SHA256}}  ko-KR.json\n"
    + ZIP_TEMPLATE + "\n"
    "{{PATCH_SHA256}}  패치된 NTE_Drive_Calc.exe\n"
    + "5" * 64 + "  공식 2.4.0 원본 NTE_Drive_Calc.exe\n"
    "```\n"
    "<!-- SYNC(빌드 순서): 소스 zip 줄은 GitHub 릴리스 본문에서만 채울 것 -->\n"
    "\n"
    "## 라이선스\n"
    "\n"
    "NTE Drive Calc는 AGPL-3.0으로 배포되는 프로그램입니다.\n"
)
NOTES_OLD = (
    "# v2.3.1-ko — 공식 2.3.1용 한국어 패치 (2026-10-07, 10-08 갱신)\n"
    "\n"
    "> [!NOTE]\n"
    "> 이전 릴리스의 노트는 바이트 그대로 남습니다.\n"
    "\n"
    "```\n"
    + "7" * 64 + "  NTE_Drive_Calc_2.3.1_KO_Patch_Setup.exe\n"
    "```\n"
)
RELEASE_NOTES_MD = NOTES_ENTRY + "\n---\n\n" + NOTES_OLD
ZIP_LINE_NO = NOTES_ENTRY.split("\n").index(ZIP_TEMPLATE) + 1         # 17
NOTE_LINE_NO = NOTES_ENTRY.split("\n").index(next(line for line in NOTES_ENTRY.split("\n") if "<!-- SYNC" in line)) + 1

README_MD = (
    "# NTE Drive Calc 한국어 패치\n"
    "\n"
    "> **TODO(공개 전 관리자 확인):** 2.4.x 배포 허락을 다시 확인한 뒤 이 상자를 지워 주세요.\n"
    "\n"
    "> **{{RELEASE_DATE}} 안내: `v2.4.0-ko`를 공개했습니다.**\n"
    "<!-- SYNC(E1 설치 파일): 시나리오 시험 결과에 맞출 것 -->\n"
    "\n"
    "```\n"
    "{{SETUP_SHA256}}  NTE_Drive_Calc_2.4.0_KO_Patch_Setup.exe\n"
    "{{PATCH_SHA256}}  패치된 NTE_Drive_Calc.exe\n"
    "{{PACK_SHA256}}  ko-KR.json (한국어 UI 언어 팩)\n"
    "```\n"
    "\n"
    "中文：韩文补丁（v2.4.0-ko）。English: the Korean patch.\n"
)
SOURCE_OFFER_MD = (
    "# 대응 소스 안내\n"
    "\n"
    "v2.4.0-ko({{RELEASE_DATE}} 공개)의 설치 파일과 `ko-KR.json`에 대응하는 소스입니다.\n"
    "패치된 실행 파일의 SHA256은 `{{PATCH_SHA256}}`입니다.\n"
    "<!-- REFRESH(5차 수정 후): 모듈 수 -->\n"
    "修改日期：{{RELEASE_DATE}}。\n"
)
NOTICE_MD = (
    "# NOTICE — NTE Drive Calc 2.4.0 한국어 패치 (v2.4.0-ko)\n"
    "\n"
    "- 수정 날짜: **{{RELEASE_DATE}}** (릴리스 `v2.4.0-ko`)\n"
    "- 라이선스: GNU AGPL-3.0\n"
)
README_TXT = (
    "NTE Drive Calc 2.4.0 한국어 패치 (v2.4.0-ko)\n"
    "==============================================\n"
    "\n"
    "TODO(공개 전 관리자 확인): 2.4.x 배포 허락을 다시 확인하고 이 줄을 지우세요.\n"
    "\n"
    "- 공개: {{RELEASE_DATE}}\n"
    "\n"
    "[中文]\n"
    "官方 2.4.0 的非官方韩文补丁（v2.4.0-ko，{{RELEASE_DATE}}）。\n"
)
SOURCE_OFFER_TXT = (
    "대응 소스 안내 (v2.4.0-ko)\n"
    "- 공개: {{RELEASE_DATE}}\n"
    "- 패치된 실행 파일 SHA256: {{PATCH_SHA256}}\n"
)
NOTICE_TXT = (
    "NTE Drive Calc 2.4.0 한국어 패치 (v2.4.0-ko) - 고지 (NOTICE)\n"
    "- 수정 날짜: {{RELEASE_DATE}} (릴리스 v2.4.0-ko)\n"
)
LICENSE_TXT = (
    "                    GNU AFFERO GENERAL PUBLIC LICENSE\n"
    "                       Version 3, 19 November 2007\n"
)
# name below docs/ -> (text with \n, BOM, line ending on disk)
TEMPLATES = {
    "README.md": (README_MD, False, "\n"),
    NOTES: (RELEASE_NOTES_MD, False, "\r\n"),
    "SOURCE_OFFER.md": (SOURCE_OFFER_MD, False, "\n"),
    "NOTICE.md": (NOTICE_MD, True, "\n"),
    "payload/README.txt": (README_TXT, True, "\r\n"),
    "payload/LICENSE.txt": (LICENSE_TXT, False, "\r\n"),
    "payload/SOURCE_OFFER.txt": (SOURCE_OFFER_TXT, True, "\r\n"),
    "payload/NOTICE.txt": (NOTICE_TXT, True, "\r\n"),
}


def encode(text: str, bom: bool, newline: str) -> bytes:
    return (BOM if bom else b"") + text.replace("\n", newline).encode("utf-8")


def decode(data: bytes) -> str:
    return data[len(BOM) if data.startswith(BOM) else 0:].decode("utf-8")


def filled(text: str, values: dict[str, str]) -> str:
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def without_unfinished(text: str) -> str:
    """What the final docs pass does by hand: the TODO( boxes and the SYNC/REFRESH notes go."""
    return "".join(line for line in text.splitlines(keepends=True) if not UNFINISHED.search(line))


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def snapshot(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


def purpose_args(purpose: str) -> tuple[str, ...]:
    return () if purpose == "release" else ("--purpose", purpose)


@dataclass
class Run:
    code: int
    out: str
    err: str

    @property
    def text(self) -> str:
        return f"exit {self.code}\n--- stdout\n{self.out}--- stderr\n{self.err}"


class Tree:
    """A release tree in a temporary folder: WORK/ko-240-release/{tools,docs,build} with a copy of the tool."""

    def __init__(self, base: Path):
        self.base = base
        self.work = base / "work"
        self.repo = self.work / "ko-240-release"
        self.docs = self.repo / "docs"
        self.build = self.repo / "build"
        self.tool = self.repo / "tools" / TOOL.name
        self.tool.parent.mkdir(parents=True)
        shutil.copyfile(TOOL, self.tool)
        self.templates = dict(TEMPLATES)

    def write_docs(self, changes: dict | None = None) -> None:
        self.templates.update(changes or {})
        for name, (text, bom, newline) in self.templates.items():
            path = self.docs / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(encode(text, bom, newline))

    def expected(self, name: str, values: dict[str, str], drop_zip: bool = False) -> bytes:
        text, bom, newline = self.templates[name]
        if drop_zip:
            text = text.replace(ZIP_TEMPLATE + "\n", "", 1)
        return encode(filled(text, values), bom, newline)

    def read(self, name: str) -> bytes:
        return (self.docs / name).read_bytes()

    def edit(self, name: str, change) -> None:
        """Change a document's text in place, keeping its BOM (the line endings are the caller's)."""
        path = self.docs / name
        data = path.read_bytes()
        bom = data.startswith(BOM)
        path.write_bytes((BOM if bom else b"") + change(decode(data)).encode("utf-8"))

    def run(self, *args: object, flags: tuple[str, ...] = ("-I", "-B")) -> Run:
        result = subprocess.run([sys.executable, *flags, str(self.tool), *map(str, args)], cwd=str(self.repo),
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
        return Run(result.returncode, result.stdout.decode("utf-8", "replace"),
                   result.stderr.decode("utf-8", "replace"))

    # made-up build outputs with the fields the tool reads

    def make_exe(self, purpose: str = "release", ok: bool = True, release: str = RELEASE,
                 record_text: str = "KO v2.4.0-ko exe build (ko-240-release/tools/build_exe_ko240.py)",
                 data: bytes = b"MZ patched exe of the test\x00" * 50) -> tuple[Path, str]:
        folder = self.build / "exe-test"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / EXE_NAME).write_bytes(data)
        digest = sha256(data)
        write_json(folder / "build_record.json", {
            "format": 1, "record": record_text, "release": release, "purpose": purpose, "ok": ok, "problems": [],
            "output": {"exe": f"ko-240-release/build/exe-test/{EXE_NAME}", "size": len(data), "sha256": digest,
                       "PatchHash": digest}})
        return folder / "build_record.json", digest

    def make_pack(self, data: bytes = b'{"meta": {"locale": "ko-KR"}, "messages": {}}\r\n',
                  name: str = "ko-KR.json") -> tuple[Path, str]:
        path = self.work / "l10n-test" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path, sha256(data)

    def make_installer(self, patch: str, pack: str, purpose: str = "release", ok: bool = True,
                       source: str = "docs") -> tuple[Path, str, int]:
        folder = self.build / "installer-test"
        folder.mkdir(parents=True, exist_ok=True)
        data = (b"Inno Setup installer of the test " * (SETUP_SIZE // 33 + 1))[:SETUP_SIZE]
        (folder / SETUP_NAME).write_bytes(data)
        staged = [{"name": name, "size": len(text), "sha256": sha256(text), "source": f"docs/payload/{name}"}
                  for name, text in ((name, (self.docs / "payload" / name).read_bytes()) for name in SHIPPED)]
        staged.append({"name": "ko-KR.json", "size": 1, "sha256": pack, "source": "file"})
        write_json(folder / "build_record.json", {
            "format": 1, "record": "KO 2.4.0 patch installer build (ko-240-release/tools/build_installer_ko240.py)",
            "release": RELEASE, "purpose": purpose, "ok": ok, "problems": [],
            "inputs": {"exe": {"sha256": patch}, "pack": {"source": "file"}, "docs": {"source": source}},
            "payload": {"files": staged},
            "defines": {"PatchHash": patch, "PackHash": pack},
            "variants": [
                {"label": "release", "variant": "release", "returncode": 0, "output": SETUP_NAME, "size": len(data),
                 "sha256": sha256(data)},
                {"label": "TEST", "variant": "TEST", "returncode": 0, "output": SETUP_NAME[:-4] + "_TEST.exe",
                 "size": 1, "sha256": "0" * 64}]})
        return folder / "build_record.json", sha256(data), len(data)

    def make_export(self, purpose: str = "release", keep_zip: bool = True,
                    notes: bytes | None = None) -> tuple[Path, str]:
        folder = self.build / "export-test"
        folder.mkdir(parents=True, exist_ok=True)
        data = b"PK\x03\x04 source zip of the test " * 200
        if keep_zip:
            (folder / ZIP_NAME).write_bytes(data)
        notes = self.read(NOTES) if notes is None else notes
        readme = self.read("README.md")
        write_json(folder / "manifest.json", {
            "format": 1, "name": ZIP_NAME[:-4], "release": RELEASE, "purpose": purpose,
            "zip": {"name": ZIP_NAME, "size": len(data), "sha256": sha256(data)},
            "files": [{"path": "README.md", "size": len(readme), "sha256": sha256(readme),
                       "origin": {"repo": "ko-240-release", "commit": None, "path": "docs/README.md"}},
                      {"path": NOTES, "size": len(notes), "sha256": sha256(notes),
                       "origin": {"repo": "ko-240-release", "commit": None, "path": "docs/RELEASE_NOTES.md"}}]})
        return folder / "manifest.json", sha256(data)


def setUpModule() -> None:
    if platform.python_implementation() != "CPython" or tuple(sys.version_info[:3]) != EXPECTED_PYTHON \
            or sys.prefix != sys.base_prefix:
        raise unittest.SkipTest(f"needs the base CPython {'.'.join(map(str, EXPECTED_PYTHON))}, which the tool "
                                f"requires; this is {platform.python_implementation()} {platform.python_version()}")
    if not TOOL.is_file():
        raise unittest.SkipTest("tools/stamp_docs_ko240.py is not beside this test folder")


class StampCase(unittest.TestCase):
    maxDiff = None

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="stamp_docs_test_")
        self.addCleanup(temp.cleanup)
        self.tree = Tree(Path(temp.name))
        base = Path(temp.name)
        self.forbidden = {str(base), base.as_posix(), os.path.realpath(base), Path(os.path.realpath(base)).as_posix(),
                          str(Path.home()), Path.home().as_posix()}

    def run_tool(self, *args: object, flags: tuple[str, ...] = ("-I", "-B")) -> Run:
        run = self.tree.run(*args, flags=flags)
        for text in self.forbidden:                     # reports name files relative to WORK, never absolutely
            self.assertNotIn(text.lower(), (run.out + run.err).lower(), run.text)
        return run

    def refused(self, args: list, *needles: str, code: int = 3) -> Run:
        """Run the tool and check that it refused with these messages and wrote nothing at all."""
        before = snapshot(self.tree.work)
        run = self.run_tool(*args)
        self.assertEqual(run.code, code, run.text)
        if code == 3:
            self.assertIn("REFUSED (nothing written):", run.err, run.text)
        for needle in needles:
            self.assertIn(needle, run.err, run.text)
        self.assertNotIn("STAMP_OK", run.out)
        self.assertEqual(snapshot(self.tree.work), before, "a refused run changed the tree")
        return run

    # the release order, step by step

    def payload_step(self, purpose: str = "release", date: str = DATE) -> tuple[Path, str]:
        record, patch = self.tree.make_exe(purpose=purpose)
        run = self.run_tool("--payload", "--date", date, "--exe-record", record, *purpose_args(purpose))
        self.assertEqual(run.code, 0, run.text)
        return record, patch

    def installer_step(self, patch: str, purpose: str = "release") -> tuple[Path, str, Path, str, int]:
        pack_path, pack = self.tree.make_pack()
        record, setup, size = self.tree.make_installer(patch, pack, purpose=purpose)
        return pack_path, pack, record, setup, size

    def root_args(self, exe_record: Path, pack_path: Path, installer_record: Path, date: str = DATE,
                  purpose: str = "release") -> list:
        return ["--root", "--date", date, "--exe-record", exe_record, "--pack", pack_path,
                "--installer-record", installer_record, *purpose_args(purpose)]

    def stamped(self, purpose: str = "release") -> dict[str, str]:
        """--payload, the installer build and --root on the templates; the values the documents now carry."""
        self.tree.write_docs()
        exe_record, patch = self.payload_step(purpose)
        pack_path, pack, installer_record, setup, size = self.installer_step(patch, purpose)
        run = self.run_tool(*self.root_args(exe_record, pack_path, installer_record, purpose=purpose))
        self.assertEqual(run.code, 0, run.text)
        return {"RELEASE_DATE": DATE, "PATCH_SHA256": patch, "PACK_SHA256": pack, "SETUP_SHA256": setup,
                "SETUP_SIZE": f"{size:,}"}


class PayloadModeTest(StampCase):
    def test_fills_date_and_exe_hash_in_the_payload_texts_only(self):
        tree = self.tree
        tree.write_docs()
        before = snapshot(tree.docs)
        record, patch = tree.make_exe()
        run = self.run_tool("--payload", "--date", DATE, "--exe-record", record)
        self.assertEqual(run.code, 0, run.text)
        values = {"RELEASE_DATE": DATE, "PATCH_SHA256": patch}
        for name in PAYLOAD_NAMES:
            self.assertEqual(tree.read(name), tree.expected(name, values), name)
        for name in ROOT_NAMES:
            self.assertEqual(tree.read(name), before[name], name)
        self.assertEqual(tree.read("payload/LICENSE.txt"), before["payload/LICENSE.txt"])
        self.assertIn(f"RELEASE_DATE {DATE}; PATCH_SHA256 {patch}", run.out)
        self.assertRegex(run.out, r"ko-240-release/docs/payload/README\.txt +RELEASE_DATE x2\r?\n")
        self.assertRegex(run.out, r"ko-240-release/docs/payload/SOURCE_OFFER\.txt +PATCH_SHA256 x1, RELEASE_DATE x1")
        self.assertRegex(run.out, r"ko-240-release/docs/payload/LICENSE\.txt +no placeholders, unchanged")
        self.assertIn("left for the final docs pass (by hand): 1 TODO( lines, 0 SYNC/REFRESH notes", run.out)
        self.assertIn("STAMP_OK payload: 3 file(s) changed", run.out)
        self.assertEqual(sorted(path.name for path in (tree.docs / "payload").iterdir()), sorted(SHIPPED))

    def test_keeps_bom_and_line_endings_and_todo_lines(self):
        self.tree.write_docs()
        self.payload_step()
        for name in PAYLOAD_NAMES:
            text, bom, newline = TEMPLATES[name]
            data = self.tree.read(name)
            self.assertEqual(data.startswith(BOM), bom, name)
            body = data[len(BOM) if bom else 0:]
            self.assertEqual(body.count(b"\r\n"), body.count(b"\n"), f"{name}: a lone LF")
            self.assertEqual(body.count(b"\n"), text.count("\n"), name)
        self.assertIn("TODO(공개 전 관리자 확인)", decode(self.tree.read("payload/README.txt")))

    def test_rehearsal_records_need_purpose_rehearsal(self):
        self.tree.write_docs()
        record, _ = self.tree.make_exe(purpose="rehearsal")
        self.refused(["--payload", "--date", DATE, "--exe-record", record],
                     "--exe-record is from a rehearsal build, not release (--purpose)")
        run = self.run_tool("--payload", "--date", DATE, "--exe-record", record, "--purpose", "rehearsal")
        self.assertEqual(run.code, 0, run.text)

    def test_refuses_records_that_are_not_a_passed_exe_build_of_this_release(self):
        self.tree.write_docs()
        cases = [({"ok": False}, "says the build did not pass"),
                 ({"release": "v2.3.1-ko"}, "is for release v2.3.1-ko, not v2.4.0-ko"),
                 ({"record_text": "KO 2.4.0 patch installer build (ko-240-release/tools/build_installer_ko240.py)"},
                  "is not a build record of build_exe_ko240.py")]
        for change, needle in cases:
            with self.subTest(change=change):
                record, _ = self.tree.make_exe(**change)
                self.refused(["--payload", "--date", DATE, "--exe-record", record], needle)

    def test_refuses_an_exe_that_is_not_the_recorded_one(self):
        self.tree.write_docs()
        record, _ = self.tree.make_exe()
        exe = record.parent / EXE_NAME
        exe.write_bytes(exe.read_bytes() + b"signature added after the build")
        self.refused(["--payload", "--date", DATE, "--exe-record", record],
                     "the exe beside --exe-record ko-240-release/build/exe-test/NTE_Drive_Calc.exe is not the "
                     "recorded file", "signed after the build?")
        exe.unlink()
        self.refused(["--payload", "--date", DATE, "--exe-record", record], "is not there")

    def test_refuses_a_record_whose_patch_hash_differs(self):
        self.tree.write_docs()
        record, _ = self.tree.make_exe()
        data = json.loads(record.read_text(encoding="utf-8"))
        data["output"]["PatchHash"] = "e" * 64
        write_json(record, data)
        self.refused(["--payload", "--date", DATE, "--exe-record", record], "output.PatchHash differs")

    def test_refuses_missing_or_unreadable_records(self):
        self.tree.write_docs()
        missing = self.tree.build / "nowhere" / "build_record.json"
        self.refused(["--payload", "--date", DATE, "--exe-record", missing], "does not exist")
        broken = self.tree.build / "broken" / "build_record.json"
        broken.parent.mkdir(parents=True)
        broken.write_text("{not json", encoding="utf-8")
        self.refused(["--payload", "--date", DATE, "--exe-record", broken], "is unreadable (JSONDecodeError)")
        outside = self.tree.base / "build_record.json"
        self.refused(["--payload", "--date", DATE, "--exe-record", outside],
                     "--exe-record <outside WORK>/build_record.json does not exist")

    def test_refuses_bad_dates(self):
        self.tree.write_docs()
        record, _ = self.tree.make_exe()
        for date, needle in [("20261220", "is not YYYY-MM-DD"), ("2026-12-32", "is not a calendar date"),
                             ("2026-11-18", "is before 2026-11-19"), ("２０２６-１２-２０", "is not YYYY-MM-DD")]:
            with self.subTest(date=date):
                self.refused(["--payload", "--date", date, "--exe-record", record], needle)

    def test_refuses_unknown_malformed_and_value_less_placeholders(self):
        cases = [("{{RELEASE_TIME}}", "unknown placeholder {{RELEASE_TIME}}"),
                 ("{{release_date}}", "unknown placeholder {{release_date}}"),
                 ("{{ RELEASE_DATE }}", "unknown placeholder {{ RELEASE_DATE }}"),
                 ("{{RELEASE_DATE}", "malformed placeholder"),
                 ("RELEASE_DATE}}", "malformed placeholder"),
                 ("{{SETUP_SHA256}}", "{{SETUP_SHA256}} has no value in this mode"),
                 ("{{SOURCE_ZIP_SHA256}}", "{{SOURCE_ZIP_SHA256}} has no value in this mode")]
        for token, needle in cases:
            with self.subTest(token=token):
                self.tree.write_docs({"payload/NOTICE.txt": (NOTICE_TXT + f"- 값: {token}\n", True, "\r\n")})
                record, _ = self.tree.make_exe()
                run = self.refused(["--payload", "--date", DATE, "--exe-record", record], needle)
                self.assertIn("ko-240-release/docs/payload/NOTICE.txt:3:", run.err)

    def test_refuses_text_that_is_not_utf8_and_a_missing_payload_text(self):
        self.tree.write_docs()
        record, _ = self.tree.make_exe()
        notice = self.tree.docs / "payload" / "NOTICE.txt"
        notice.write_bytes(BOM + "고지 {{RELEASE_DATE}}\r\n".encode("cp949", "replace")[:-2] + b"\xff\r\n")
        self.refused(["--payload", "--date", DATE, "--exe-record", record], "NOTICE.txt is not UTF-8")
        notice.unlink()
        self.refused(["--payload", "--date", DATE, "--exe-record", record],
                     "ko-240-release/docs/payload/NOTICE.txt is missing")

    def test_a_refusal_lists_every_problem(self):
        self.tree.write_docs({"payload/README.txt": (README_TXT + "{{RELEASE_TIME}}\n", True, "\r\n")})
        record, _ = self.tree.make_exe(purpose="rehearsal")
        self.refused(["--payload", "--date", "2026-11-01", "--exe-record", record],
                     "is before 2026-11-19", "is from a rehearsal build", "unknown placeholder {{RELEASE_TIME}}")

    def test_a_second_run_is_refused(self):
        self.tree.write_docs()
        record, _ = self.payload_step()
        self.refused(["--payload", "--date", DATE, "--exe-record", record],
                     "no placeholders left in", "already stamped? Restore the templates from git to stamp again")


class RootModeTest(StampCase):
    def test_fills_the_four_documents_and_deletes_the_source_zip_line(self):
        tree = self.tree
        tree.write_docs()
        exe_record, patch = self.payload_step()
        payload_after = {name: tree.read(name) for name in PAYLOAD_NAMES}
        pack_path, pack, installer_record, setup, size = self.installer_step(patch)
        run = self.run_tool(*self.root_args(exe_record, pack_path, installer_record))
        self.assertEqual(run.code, 0, run.text)
        values = {"RELEASE_DATE": DATE, "PATCH_SHA256": patch, "PACK_SHA256": pack, "SETUP_SHA256": setup,
                  "SETUP_SIZE": "1,234,567"}
        for name in ROOT_NAMES:
            self.assertEqual(tree.read(name), tree.expected(name, values, drop_zip=(name == NOTES)), name)
        for name in PAYLOAD_NAMES:
            self.assertEqual(tree.read(name), payload_after[name], name)
        notes = tree.read(NOTES)
        self.assertNotIn(ZIP_NAME.encode(), notes)
        self.assertIn("패치 설치 파일(1,234,567바이트)".encode(), notes)
        self.assertTrue(notes.endswith(encode("\n---\n\n" + NOTES_OLD, False, "\r\n")), "the older entry changed")
        self.assertEqual(notes.count(b"\r\n"), notes.count(b"\n"))
        self.assertTrue(tree.read("NOTICE.md").startswith(BOM))
        self.assertNotIn(b"\r\n", tree.read("README.md"))
        self.assertIn(f"source-zip line {ZIP_LINE_NO} deleted", run.out)
        self.assertIn(f"SETUP_SIZE 1,234,567", run.out)
        self.assertIn("left for the final docs pass (by hand): 2 TODO( lines, 3 SYNC/REFRESH notes", run.out)
        self.assertIn("STAMP_OK root: 4 file(s) changed", run.out)

    def test_rehearsal(self):
        values = self.stamped("rehearsal")
        self.assertEqual(self.tree.read("README.md"), self.tree.expected("README.md", values))

    def test_refuses_before_the_payload_was_stamped(self):
        self.tree.write_docs()
        exe_record, patch = self.tree.make_exe()
        pack_path, pack, installer_record, _, _ = self.installer_step(patch)
        self.refused(self.root_args(exe_record, pack_path, installer_record),
                     "still has placeholders (ko-240-release/docs/payload/NOTICE.txt, ko-240-release/docs/payload/"
                     "README.txt, ko-240-release/docs/payload/SOURCE_OFFER.txt): run --payload, then build the "
                     "installer, before --root")

    def test_refuses_a_payload_changed_after_the_installer_build(self):
        self.tree.write_docs()
        exe_record, patch = self.payload_step()
        pack_path, pack, installer_record, _, _ = self.installer_step(patch)
        self.tree.edit("payload/README.txt", lambda text: text + "- 고친 줄\r\n")
        self.refused(self.root_args(exe_record, pack_path, installer_record),
                     "ko-240-release/docs/payload/README.txt is not the text the installer ships")

    def test_refuses_a_payload_stamped_with_another_date(self):
        self.tree.write_docs()
        exe_record, patch = self.payload_step(date="2026-12-21")
        pack_path, pack, installer_record, _, _ = self.installer_step(patch)
        self.refused(self.root_args(exe_record, pack_path, installer_record),
                     f"was stamped with another date than {DATE}")

    def test_refuses_an_installer_with_another_exe_or_pack_or_without_the_docs(self):
        self.tree.write_docs()
        exe_record, patch = self.payload_step()
        pack_path, pack = self.tree.make_pack()
        other_pack, _ = self.tree.make_pack(b'{"other": true}\r\n', name="other-ko-KR.json")
        record, _, _ = self.tree.make_installer("d" * 64, pack)
        self.refused(self.root_args(exe_record, pack_path, record), "the installer ships the exe " + "d" * 60)
        record, _, _ = self.tree.make_installer(patch, pack)
        self.refused(self.root_args(exe_record, other_pack, record), "the installer ships the ko-KR.json")
        record, _, _ = self.tree.make_installer(patch, pack, source="placeholders")
        self.refused(self.root_args(exe_record, pack_path, record), "built without the docs\\payload texts")
        record, _, _ = self.tree.make_installer(patch, pack, ok=False)
        self.refused(self.root_args(exe_record, pack_path, record), "--installer-record says the build did not pass")
        record, _, _ = self.tree.make_installer(patch, pack, purpose="rehearsal")
        self.refused(self.root_args(exe_record, pack_path, record), "--installer-record is from a rehearsal build")
        self.refused(self.root_args(exe_record, self.tree.work / "missing.json", record), "does not exist")

    def test_refuses_an_installer_changed_after_its_build(self):
        self.tree.write_docs()
        exe_record, patch = self.payload_step()
        pack_path, pack, installer_record, _, _ = self.installer_step(patch)
        setup = installer_record.parent / SETUP_NAME
        setup.write_bytes(setup.read_bytes() + b"Authenticode signature")
        self.refused(self.root_args(exe_record, pack_path, installer_record),
                     "the installer beside --installer-record", "signed after the build?")

    def test_refuses_a_source_zip_line_that_is_not_the_plain_template(self):
        cases = [(lambda text: text.replace(ZIP_TEMPLATE, "9" * 64 + "  " + ZIP_NAME),
                  "a filled source-zip hash line"),
                 (lambda text: text.replace(ZIP_TEMPLATE, ZIP_TEMPLATE + "\r\n" + ZIP_TEMPLATE),
                  "appears on 2 lines"),
                 (lambda text: text.replace(ZIP_TEMPLATE, "- " + ZIP_TEMPLATE),
                  "is not the plain hash line")]
        for change, needle in cases:
            with self.subTest(needle=needle):
                self.tree.write_docs()
                exe_record, patch = self.payload_step()
                pack_path, pack, installer_record, _, _ = self.installer_step(patch)
                self.tree.edit(NOTES, change)
                self.refused(self.root_args(exe_record, pack_path, installer_record), needle)

    def test_the_source_zip_placeholder_belongs_to_the_release_notes_only(self):
        self.tree.write_docs({"README.md": (README_MD + ZIP_TEMPLATE + "\n", False, "\n")})
        exe_record, patch = self.payload_step()
        pack_path, pack, installer_record, _, _ = self.installer_step(patch)
        self.refused(self.root_args(exe_record, pack_path, installer_record),
                     "ko-240-release/docs/README.md:15: {{SOURCE_ZIP_SHA256}} has no value in this mode")


class ReleaseBodyTest(StampCase):
    def body_path(self) -> Path:
        return self.tree.build / "release" / "release_body_v2.4.0-ko.md"

    def test_restores_the_source_zip_line_and_leaves_docs_unchanged(self):
        values = self.stamped("rehearsal")
        manifest, zip_sha = self.tree.make_export(purpose="rehearsal")
        docs = snapshot(self.tree.docs)
        run = self.run_tool("--release-body", "--source-manifest", manifest, "--out",
                            "build/release/release_body_v2.4.0-ko.md", "--purpose", "rehearsal")
        self.assertEqual(run.code, 0, run.text)
        expected = encode(filled(NOTES_ENTRY, {**values, "SOURCE_ZIP_SHA256": zip_sha}), False, "\r\n")
        self.assertEqual(self.body_path().read_bytes(), expected)
        self.assertEqual(snapshot(self.tree.docs), docs)
        self.assertIn(f"SOURCE_ZIP_SHA256 {zip_sha} (line {ZIP_LINE_NO} of the text)", run.out)
        self.assertIn("note (rehearsal): the text still shows line 4: TODO(", run.out)
        self.assertIn("RELEASE_BODY_OK ko-240-release/build/release/release_body_v2.4.0-ko.md", run.out)
        self.assertIn("docs unchanged", run.out)
        self.assertEqual([path.name for path in self.body_path().parent.iterdir()], [self.body_path().name])

    def test_release_after_the_final_docs_pass(self):
        values = self.stamped("release")
        self.tree.edit(NOTES, without_unfinished)
        manifest, zip_sha = self.tree.make_export()
        run = self.run_tool("--release-body", "--source-manifest", manifest, "--out", self.body_path())
        self.assertEqual(run.code, 0, run.text)
        expected = without_unfinished(filled(NOTES_ENTRY, {**values, "SOURCE_ZIP_SHA256": zip_sha}))
        self.assertEqual(self.body_path().read_bytes(), encode(expected, False, "\r\n"))
        self.assertNotIn("note (", run.out)

    def test_release_refuses_todo_boxes_and_notes(self):
        self.stamped("release")
        manifest, _ = self.tree.make_export()
        self.refused(["--release-body", "--source-manifest", manifest, "--out", self.body_path()],
                     "still has a TODO( box or an internal note", "line 4: TODO(", f"line {NOTE_LINE_NO}: SYNC note")

    def test_fills_a_template_line_in_place(self):
        values = {"RELEASE_DATE": DATE, "PATCH_SHA256": "a" * 64, "PACK_SHA256": "b" * 64, "SETUP_SHA256": "c" * 64,
                  "SETUP_SIZE": "1,234,567"}
        self.tree.write_docs({NOTES: (filled(RELEASE_NOTES_MD, values), False, "\r\n")})
        manifest, zip_sha = self.tree.make_export(purpose="rehearsal")
        run = self.run_tool("--release-body", "--source-manifest", manifest, "--out", self.body_path(),
                            "--purpose", "rehearsal")
        self.assertEqual(run.code, 0, run.text)
        expected = encode(filled(NOTES_ENTRY, {**values, "SOURCE_ZIP_SHA256": zip_sha}), False, "\r\n")
        self.assertEqual(self.body_path().read_bytes(), expected)
        self.assertIn(f"(line {ZIP_LINE_NO} of the text)", run.out)

    def test_refuses_documents_that_were_not_stamped(self):
        self.tree.write_docs()
        manifest, _ = self.tree.make_export(purpose="rehearsal")
        self.refused(["--release-body", "--source-manifest", manifest, "--out", self.body_path(), "--purpose",
                      "rehearsal"], "still has placeholders (run --root first)", "line 1: {{RELEASE_DATE}}")

    def test_refuses_a_failed_or_other_export(self):
        self.stamped("rehearsal")
        manifest, _ = self.tree.make_export(purpose="rehearsal", keep_zip=False)
        self.refused(["--release-body", "--source-manifest", manifest, "--out", self.body_path(), "--purpose",
                      "rehearsal"], "the source zip beside --source-manifest (a failed export deletes it)",
                     "is not there")
        manifest, _ = self.tree.make_export(purpose="rehearsal")
        self.refused(["--release-body", "--source-manifest", manifest, "--out", self.body_path()],
                     "--source-manifest is from a rehearsal export, not release (--purpose)")
        manifest, _ = self.tree.make_export(purpose="rehearsal", notes=b"other notes\r\n")
        self.refused(["--release-body", "--source-manifest", manifest, "--out", self.body_path(), "--purpose",
                      "rehearsal"], "is not the RELEASE_NOTES.md the source zip holds")

    def test_refuses_a_filled_source_zip_line_in_the_docs(self):
        self.stamped("rehearsal")
        self.tree.edit(NOTES, lambda text: text.replace("  ko-KR.json\r\n", "  ko-KR.json\r\n" + "9" * 64 + "  "
                                                        + ZIP_NAME + "\r\n", 1))
        manifest, _ = self.tree.make_export(purpose="rehearsal")
        self.refused(["--release-body", "--source-manifest", manifest, "--out", self.body_path(), "--purpose",
                      "rehearsal"], "already carries a filled source-zip line")

    def test_out_must_be_a_file_under_build(self):
        self.stamped("rehearsal")
        manifest, _ = self.tree.make_export(purpose="rehearsal")
        args = ["--release-body", "--source-manifest", manifest, "--purpose", "rehearsal", "--out"]
        self.refused(args + [self.tree.base / "release_body.md"],
                     "--out <outside WORK>/release_body.md is not a file under ko-240-release/build")
        self.refused(args + [self.tree.docs / "body.md"], "is not a file under ko-240-release/build")
        self.refused(args + [self.tree.build], "is not a file under ko-240-release/build")
        (self.tree.build / "a-folder").mkdir()
        self.refused(args + [self.tree.build / "a-folder"], "--out ko-240-release/build/a-folder is a folder")
        (self.tree.build / "a-file").write_bytes(b"")
        self.refused(args + [self.tree.build / "a-file" / "body.md"], "ko-240-release/build/a-file is a file")


class CheckModeTest(StampCase):
    def test_lists_placeholders_todo_boxes_and_notes(self):
        self.tree.write_docs({"payload/NOTICE.txt": (NOTICE_TXT + "- 값: {{RELEASE_TIME}}\n", True, "\r\n")})
        before = snapshot(self.tree.work)
        run = self.run_tool("--check")
        self.assertEqual(run.code, 1, run.text)
        self.assertIn("ko-240-release/docs/README.md: placeholders {{RELEASE_DATE}}:5, {{SETUP_SHA256}}:9, "
                      "{{PATCH_SHA256}}:10, {{PACK_SHA256}}:11; TODO( on lines 3; notes SYNC:6", run.out)
        self.assertIn(f"{{{{SOURCE_ZIP_SHA256}}}}:{ZIP_LINE_NO}", run.out)
        self.assertIn("ko-240-release/docs/SOURCE_OFFER.md: placeholders {{RELEASE_DATE}}:3, {{PATCH_SHA256}}:4, "
                      "{{RELEASE_DATE}}:6; notes REFRESH:5", run.out)
        self.assertIn("{{RELEASE_TIME}}:3 (unknown)", run.out)
        self.assertIn("ko-240-release/docs/payload/LICENSE.txt: clean", run.out)
        self.assertIn("CHECK: 20 placeholder(s), 3 TODO( line(s) and 3 SYNC/REFRESH note(s) left in 7 of 8 files",
                      run.out)
        self.assertEqual(snapshot(self.tree.work), before)

    def test_clean_after_the_final_docs_pass(self):
        self.stamped("release")
        for name in TEMPLATES:
            self.tree.edit(name, without_unfinished)
        run = self.run_tool("--check")
        self.assertEqual(run.code, 0, run.text)
        self.assertIn("CHECK_OK: no placeholders, TODO( boxes or SYNC/REFRESH notes in 8 files", run.out)


class UsageTest(StampCase):
    def test_usage_errors_write_nothing(self):
        self.tree.write_docs()
        record, _ = self.tree.make_exe()
        cases = [([], "one of the arguments"),
                 (["--payload", "--check"], "not allowed with argument"),
                 (["--payload", "--date", DATE], "--payload needs --exe-record"),
                 (["--root", "--date", DATE, "--exe-record", record], "--root needs --pack, --installer-record"),
                 (["--check", "--date", DATE], "--check does not take --date"),
                 (["--payload", "--date", DATE, "--exe-record", record, "--out", "build/x.md"],
                  "--payload does not take --out"),
                 (["--payload", "--date", DATE, "--exe-record", record, "--purpose", "test"], "invalid choice")]
        for args, needle in cases:
            with self.subTest(args=args):
                self.refused(args, needle, code=2)

    def test_needs_isolated_mode(self):
        # Without -I (but with -B: a run without -B could write bytecode into the interpreter's own folder).
        self.tree.write_docs()
        before = snapshot(self.tree.work)
        run = self.run_tool("--check", flags=("-B", "-E", "-s"))
        self.assertEqual(run.code, 2, run.text)
        self.assertIn("run it with -I -B", run.err)
        self.assertEqual(snapshot(self.tree.work), before)


class RealDocumentsTest(StampCase):
    """The real docs folder, copied: the templates must stamp cleanly, keep every TODO( box, note, BOM and line
    ending, and keep the older release notes byte for byte."""

    def test_real_documents(self):
        names = list(ROOT_NAMES) + sorted("payload/" + path.name for path in (REAL_DOCS / "payload").glob("*.txt"))
        if not all((REAL_DOCS / name).is_file() for name in ROOT_NAMES + PAYLOAD_NAMES):
            self.skipTest("no release docs folder beside this test folder (e.g. in the published source tree)")
        originals = {name: (REAL_DOCS / name).read_bytes() for name in names}
        if not any(PLACEHOLDER.search(decode(data)) for data in originals.values()):
            self.skipTest("the real documents hold no placeholder any more (already stamped)")
        for name, data in originals.items():
            (self.tree.docs / name).parent.mkdir(parents=True, exist_ok=True)
            (self.tree.docs / name).write_bytes(data)
        exe_record, patch = self.payload_step()
        pack_path, pack, installer_record, setup, size = self.installer_step(patch)
        run = self.run_tool(*self.root_args(exe_record, pack_path, installer_record))
        self.assertEqual(run.code, 0, run.text)
        for name, before in originals.items():
            after = self.tree.read(name)
            with self.subTest(name=name):
                old, new = decode(before), decode(after)
                self.assertEqual(PLACEHOLDER.findall(new), [])
                self.assertEqual(after.startswith(BOM), before.startswith(BOM))
                for data in (before, after):
                    self.assertIn(data.count(b"\r\n"), (0, data.count(b"\n")), "mixed line endings")
                self.assertEqual(after.count(b"\r\n") == 0, before.count(b"\r\n") == 0)
                self.assertEqual(new.count("TODO("), old.count("TODO("))
                self.assertEqual(len(re.findall(r"<!--\s*(?:SYNC|REFRESH)\b", new)),
                                 len(re.findall(r"<!--\s*(?:SYNC|REFRESH)\b", old)))
                self.assertEqual(new.count("\n"), old.count("\n") - (1 if name == NOTES else 0))
        notes = self.tree.read(NOTES)
        self.assertEqual(notes.split(b"\r\n---\r\n", 1)[1], originals[NOTES].split(b"\r\n---\r\n", 1)[1],
                         "the older release notes changed")
        zip_line = rb"(?m)^(?:[0-9a-f]{64}|\{\{SOURCE_ZIP_SHA256\}\})  " + re.escape(ZIP_NAME.encode())
        self.assertIsNone(re.search(zip_line, notes), "a source-zip hash line is left")
        for value in (DATE, patch, pack, setup, f"{size:,}"):
            self.assertIn(value.encode(), notes)
        check = self.run_tool("--check")
        self.assertEqual(check.code, 1, check.text)
        self.assertIn("CHECK: 0 placeholder(s)", check.out)
        manifest, zip_sha = self.tree.make_export(purpose="rehearsal")
        body = self.run_tool("--release-body", "--source-manifest", manifest, "--out", "build/body.md", "--purpose",
                             "rehearsal")
        self.assertEqual(body.code, 0, body.text)
        text = (self.tree.build / "body.md").read_bytes().decode("utf-8")
        self.assertTrue(text.startswith("# v2.4.0-ko "), text[:80])
        self.assertIn(f"{pack}  ko-KR.json\r\n{zip_sha}  {ZIP_NAME}\r\n", text)
        self.assertEqual(PLACEHOLDER.findall(text), [])
        self.assertNotIn("# v2.3.1-ko", text)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):                 # failure texts hold Korean and Chinese; any console
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    unittest.main()
