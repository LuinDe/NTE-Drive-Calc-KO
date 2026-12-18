"""Tests of export/export_source.py (task E2).

Unit tests: globs, the deterministic zip, the personal-data search (texts, PNG text chunks, binaries, tree paths, the
documented path exceptions), git blob and tree ids against git itself, the PyInstaller archive reader and the exe gate
with its build record, the installer-record gate, the types, docs (with the notice-only marker), tool, zip and
manifest gates, and the allowlist's release_required marks and marker files.  Complete runs on synthetic repositories
(made with git fast-import in the system temp folder): a clean export, determinism across runs, a conditional file,
every classification failure, a leak, a missing required file, a wrong pin, the kit check, the usage errors, a
complete release export (release folder commit, exe and installer records, kit), what a release refuses (missing
inputs, rehearsal builds, unfinished documents, an installer built from other files, a release_required file left
out, a tool or allowlist that is not the exported commit's) and an error after the zip was written.  With the
maintainer's work folder present (WORK = three levels above this file), also a rehearsal export of the real
repositories and the exe gate on the official 2.4.0 exe and on the rebuilt one; these tests are skipped elsewhere,
e.g. in the published source tree.

usage (base CPython 3.11.15, isolated; the tool is loaded by path):
  <WORK>\\python\\cpython-3.11.15-windows-x86_64-none\\python.exe -I -B <WORK>\\ko-240-release\\export\\tests\\test_export_source.py [-v]
Every test writes only below a fresh folder of the system temp folder and deletes it.  The personal-data samples
(addresses, home paths, drive paths, names) are assembled at run time, so that this file itself stays clean, and
nothing of this machine (account or profile names, home folder) is written anywhere.  Stdlib only; needs git.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import marshal
import os
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import types
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
TOOL_PATH = HERE.parent / "export_source.py"
ALLOWLIST_PATH = HERE.parent / "allowlist.json"
WORK = HERE.parents[2]                      # export/tests -> export -> ko-240-release -> WORK


def load_tool():
    spec = importlib.util.spec_from_file_location("export_source", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


E = load_tool()
STAMP = (2026, 1, 2, 3, 4, 6)

# personal-data samples, assembled at run time
AT, COLON, BACKSLASH, SLASH = "@", ":", "\\", "/"


def address(local: str = "someone", domain: str = "example") -> str:
    return local + AT + domain + ".org"


def drive_path(letter: str, *parts: str) -> str:
    return letter + COLON + BACKSLASH + BACKSLASH.join(parts)


def posix_home(name: str) -> str:
    return SLASH + "home" + SLASH + name + SLASH + "notes.txt"


SYNTHETIC_NAME = "Zq7" + "Testname"          # stands in for an account name in the tests


def placeholder(name: str) -> str:            # unfinished-document markers, assembled so that this file has none
    return "{" * 2 + name + "}" * 2


TODO = "TODO" + "("
NOTE = "<" + "!-- "
UNCONFIRMED = "확인" + " " + "필요"           # 'to be checked': a value of a notice file that is not final


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------------------------------------------
# helpers: temp folders, git, synthetic repositories and exes

def remove_tree(path: Path) -> None:
    def retry(function, target, _info):
        os.chmod(target, stat.S_IWRITE)           # git writes its pack files read-only
        function(target)

    if not path.exists():
        return
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=retry)
    else:
        shutil.rmtree(path, onerror=retry)


class TempCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="e2-export-test-"))
        self.addCleanup(remove_tree, self.tmp)


def git(repo: Path, *args: str, data: bytes | None = None) -> bytes:
    result = subprocess.run(["git", "-C", str(repo), "-c", "core.autocrlf=false", *args], input=data,
                            capture_output=True, timeout=600)
    if result.returncode:
        raise AssertionError(f"git {args[0]} failed (exit {result.returncode})")
    return result.stdout


def make_repo(path: Path, commits: list) -> list[str]:
    """A git repository made with git fast-import.  commits: [(message, {path: bytes | None (delete) | ("link",
    target)})], each on top of the one before, on branch main (HEAD).  Returns the commit ids, oldest first."""
    path.mkdir(parents=True)
    git(path, "-c", "init.defaultBranch=main", "init", "-q")
    stream = bytearray()
    for index, (message, files) in enumerate(commits, 1):
        when = 1767225600 + 60 * index
        text = message.encode("utf-8")
        stream += b"commit refs/heads/main\nmark :%d\n" % index
        stream += b"author Test <> %d +0000\ncommitter Test <> %d +0000\n" % (when, when)
        stream += b"data %d\n%s\n" % (len(text), text)
        if index > 1:
            stream += b"from :%d\n" % (index - 1)
        for name, content in files.items():
            raw = name.encode("utf-8")
            if content is None:
                stream += b"D %s\n" % raw
            elif isinstance(content, tuple):
                target = content[1].encode("utf-8")
                stream += b"M 120000 inline %s\ndata %d\n%s\n" % (raw, len(target), target)
            else:
                stream += b"M 100644 inline %s\ndata %d\n%s\n" % (raw, len(content), content)
        stream += b"\n"
    git(path, "fast-import", "--quiet", data=bytes(stream))
    return git(path, "rev-list", "--reverse", "main").decode("ascii").split()


def make_exe(names: dict[str, int], compress: bool = True) -> bytes:
    """A minimal PyInstaller-style exe: a stub, a CArchive with one 'm' entry and a PYZ entry, and the cookie."""
    pyz = b"PYZ\0" + b"\x00\x00\x00\x00" + struct.pack("!I", 12)
    pyz += marshal.dumps([(name, (code, 0, 0)) for name, code in names.items()])
    payload = zlib.compress(pyz) if compress else pyz
    module = b"bootstrap code"

    def entry(offset, data, raw_length, compressed, kind, name):
        name += b"\0" * (16 - (18 + len(name)) % 16)
        return struct.pack("!IIIIBc", 18 + len(name), offset, len(data), raw_length, compressed, kind) + name

    toc = entry(0, module, len(module), 0, b"m", b"pyiboot01") + entry(len(module), payload, len(pyz),
                                                                       int(compress), b"z", b"PYZ-00.pyz")
    body = module + payload
    package_length = len(body) + len(toc) + 88
    cookie = struct.pack("!8sIIii64s", E.COOKIE_MAGIC, package_length, len(body), len(toc), 311, b"python311.dll")
    return b"MZ" + b"\0" * 126 + body + toc + cookie


def png(kind: bytes = b"", key: bytes = b"Comment", text: bytes = b"") -> bytes:
    """A 1x1 PNG, with one text chunk of the given kind (tEXt, zTXt or iTXt) when ``kind`` is set."""
    def chunk(name: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body) & 0xFFFFFFFF)

    chunks = [chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))]
    if kind == b"tEXt":
        chunks.append(chunk(kind, key + b"\0" + text))
    elif kind == b"zTXt":
        chunks.append(chunk(kind, key + b"\0\0" + zlib.compress(text)))
    elif kind == b"iTXt":
        chunks.append(chunk(kind, key + b"\0" + b"\0\0" + b"\0" + b"\0" + text))
    chunks += [chunk(b"IDAT", zlib.compress(b"\0\0")), chunk(b"IEND", b"")]
    return E.PNG_MAGIC + b"".join(chunks)


@contextlib.contextmanager
def quiet(keep_kit: bool = False):
    """Silences the tool's console output; hides NTE_KO_KIT unless ``keep_kit``."""
    saved = None if keep_kit else os.environ.pop("NTE_KO_KIT", None)
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            yield
    finally:
        if saved is not None:
            os.environ["NTE_KO_KIT"] = saved


def run_tool(*argv, keep_kit: bool = False) -> int:
    with quiet(keep_kit):
        return E.main([str(item) for item in argv])


def real_exceptions() -> list:
    return json.loads(ALLOWLIST_PATH.read_text(encoding="utf-8"))["absolute_path_exceptions"]


def kinds(findings: list[str]) -> set[str]:
    return {finding.rsplit(": ", 1)[1] for finding in findings}


# ---------------------------------------------------------------------------------------------------------------
# unit tests

class GlobTests(unittest.TestCase):
    def test_double_star_spans_folders_and_the_top_level(self):
        glob = E.Glob(["**/*.py"])
        self.assertTrue(glob("a.py"))
        self.assertTrue(glob("x/y/a.py"))
        self.assertFalse(glob("a.pyc"))
        self.assertFalse(glob("x/a.py/b.txt"))

    def test_single_star_and_question_mark_stay_in_one_name(self):
        self.assertTrue(E.Glob(["*.py"])("a.py"))
        self.assertFalse(E.Glob(["*.py"])("x/a.py"))
        self.assertTrue(E.Glob(["?.png"])("1.png"))
        self.assertFalse(E.Glob(["?.png"])("10.png"))

    def test_braces_and_trailing_double_star(self):
        glob = E.Glob(["NOTICE{,.md,.txt}"])
        self.assertEqual([glob(name) for name in ("NOTICE", "NOTICE.md", "NOTICE.txt", "NOTICE.rst")],
                         [True, True, True, False])
        raw = E.Glob(["data/nanoka-cache/1.5.4/**"])
        self.assertTrue(raw("data/nanoka-cache/1.5.4/a.json"))
        self.assertTrue(raw("data/nanoka-cache/1.5.4/x/y.json"))
        self.assertFalse(raw("data/nanoka-cache/MANIFEST.json"))
        self.assertEqual(E.expand_braces("a{1,2}b{x,y}"), ["a1bx", "a1by", "a2bx", "a2by"])

    def test_literal_patterns(self):
        self.assertTrue(E.is_literal("game_ko/decisions.json"))
        self.assertFalse(E.is_literal("images/*.png"))
        self.assertFalse(E.is_literal("NOTICE{,.md}"))

    def test_include_rule_maps_paths(self):
        rule = E.IncludeRule("r", "o", "docs", "", ("README.md", "NOTICE{,.md}"), False, True, None, None, "", "")
        rule.glob = E.Glob(rule.patterns)
        self.assertEqual(rule.tree_path("docs/README.md"), "README.md")
        self.assertEqual(rule.tree_path("docs/NOTICE.md"), "NOTICE.md")
        self.assertIsNone(rule.tree_path("docs/other.md"))
        self.assertIsNone(rule.tree_path("docsREADME.md"))
        single = E.IncludeRule("s", "o", "build_tools/x.py", "tools/x.py", (), True, True, None, "ab", "", "")
        self.assertEqual(single.tree_path("build_tools/x.py"), "tools/x.py")
        self.assertIsNone(single.tree_path("build_tools/y.py"))
        self.assertEqual(single.pin("build_tools/x.py"), "ab")

    def test_unsafe_tree_paths(self):
        for path in ("a/../b", "/a", "a" + BACKSLASH + "b", "c" + COLON + "x", "con.txt", "x/aux", "a/b ", "a/b.",
                     "a//b", "a|b"):
            self.assertIsNotNone(E.unsafe_reason(path), path)
        for path in ("src/a.py", "l10n/data/tm.json", "docs/images/1.png", "a.b/c"):
            self.assertIsNone(E.unsafe_reason(path), path)


class ZipTests(TempCase):
    FILES = {"b/z.txt": b"z\n", "a.txt": b"a\n", "b/a.py": b"print(1)\n", "c/empty.txt": b""}

    def test_same_input_same_bytes_whatever_the_order(self):
        first = E.build_zip("TOP", self.FILES, STAMP)
        second = E.build_zip("TOP", dict(reversed(list(self.FILES.items()))), STAMP)
        self.assertEqual(first, second)
        self.assertNotEqual(first, E.build_zip("TOP", self.FILES, (2026, 1, 2, 3, 4, 8)))
        self.assertNotEqual(first, E.build_zip("TOP", {**self.FILES, "a.txt": b"A\n"}, STAMP))

    def test_entry_attributes(self):
        data = E.build_zip("TOP", self.FILES, STAMP)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            self.assertEqual([info.filename for info in infos], sorted("TOP/" + name for name in self.FILES))
            for info in infos:
                self.assertEqual(info.date_time, STAMP)
                self.assertEqual(info.external_attr, 0o644 << 16)
                self.assertEqual(info.create_system, 0)
                self.assertEqual(info.compress_type, zipfile.ZIP_DEFLATED)
                self.assertFalse(info.is_dir())
                self.assertEqual(archive.read(info), self.FILES[info.filename[4:]])
            self.assertEqual(archive.comment, b"")

    def test_dates(self):
        self.assertEqual(E.parse_date("2026-11-19T00:00:00"), (2026, 11, 19, 0, 0, 0))
        for text in ("2026-11-19T00:00:01", "2026-11-19T00:00:00+09:00", "1979-12-31T00:00:00", "19.11.2026"):
            with self.assertRaises(E.UsageError, msg=text):
                E.parse_date(text)

    def test_zip_gate(self):
        files = {"a.txt": b"a"}
        zip_a = E.build_zip("T", files, STAMP)
        path = self.tmp / "t.zip"
        path.write_bytes(zip_a)
        good = E.gate_zip(path, zip_a, zip_a, files, E.Collected(files=dict(files)), "T", STAMP)
        self.assertTrue(good["ok"], good["problems"])
        self.assertTrue(good["deterministic"])
        zip_b = E.build_zip("T", {"a.txt": b"b"}, STAMP)
        bad = E.gate_zip(path, zip_a, zip_b, files, E.Collected(files={"a.txt": b"b"}), "T", STAMP)
        self.assertFalse(bad["ok"])
        self.assertFalse(bad["deterministic"])
        self.assertEqual(bad["entries_differing_between_passes"], ["a.txt"])
        other_stamp = E.gate_zip(path, zip_a, zip_a, files, E.Collected(files=dict(files)), "T", (2026, 1, 2, 3, 4, 8))
        self.assertFalse(other_stamp["ok"])


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.exceptions = [E.PathException(item["id"], E.Glob(item["files"]), E.re.compile(item["regex"]), item["why"])
                           for item in real_exceptions()]

    def scan(self, text, names=(), tree_path="docs/x.md"):
        return E.scan_text(tree_path, text, list(names), self.exceptions, tree_path)

    def test_every_kind_is_found_and_reported_without_the_text(self):
        secret = "zqleakuser"
        samples = {
            "e-mail": "write to " + address(secret) + " please",
            "home path": "see " + drive_path("C", "Users", secret, "x.txt"),
            "8.3 short name": "see " + drive_path("C", "ZQLEAK" + "~1", "x"),
            "home path (posix)": "see " + posix_home(secret),
            "absolute drive path": "data in " + drive_path("D", "games", secret),
            "user or profile name": "made by " + SYNTHETIC_NAME.upper(),
        }
        for kind, text in samples.items():
            scan = self.scan(text, names=[SYNTHETIC_NAME])
            self.assertIn(kind, kinds(scan.findings), kind)
            for finding in scan.findings:
                self.assertNotIn(secret, finding.lower())
                self.assertNotIn(SYNTHETIC_NAME.lower(), finding.lower())
        self.assertEqual(self.scan("a plain sentence; https" + COLON + "//example.invalid/x and ratio 3" + COLON + "4")
                         .findings, [])

    def test_line_numbers(self):
        scan = self.scan("one\ntwo\n" + address() + "\n")
        self.assertEqual(scan.findings, ["docs/x.md:3: e-mail"])

    def test_documented_exceptions_let_generic_paths_through(self):
        allowed = {
            "windows-system-folders": drive_path("C", "Program Files", "App"),
            "drive-root-or-placeholder": drive_path("C", "<folder>"),
        }
        for exception, text in allowed.items():
            scan = self.scan("path " + text + "\n")
            self.assertEqual(scan.findings, [], exception)
            self.assertEqual(list(scan.allowed), [exception])
        example = drive_path("D", "내폴더", "NTE")
        self.assertEqual(self.scan(example, tree_path="README.md").findings, [])
        self.assertEqual(kinds(self.scan(example, tree_path="src/a.py").findings), {"absolute drive path"},
                         "an exception holds only for its own files")
        fixture = drive_path("C", "Games", "{self.name}", "shot.png")
        self.assertEqual(self.scan(fixture, tree_path="tests/test_display_widgets.py").findings, [])
        self.assertTrue(self.scan(fixture, tree_path="tests/test_other.py").findings)

    def test_the_installer_matrix_sandbox_and_self_test_paths(self):
        matrix = "tests/installer/run_matrix.py"
        sandbox = drive_path("C", "Temp", "nte_ko240_setup_test")
        allowed = {
            "installer-matrix-sandbox": [sandbox + BACKSLASH + "<scenario>" + BACKSLASH + ".  A skeleton",
                                         sandbox.replace(BACKSLASH, BACKSLASH * 2) + BACKSLASH * 2 + "results.json",
                                         'ROOT = Path("' + sandbox.replace(BACKSLASH, SLASH) + '")',
                                         "(never " + drive_path("C", "Temp") + "),",
                                         "lies under " + drive_path("C", "Temp") + "; the self-test"],
            "installer-matrix-self-test": ['Path("' + drive_path("C", "x", "a b", "폴더").replace(BACKSLASH, SLASH),
                                           '"' + drive_path("C", "x", "setup.exe") + '" /VERYSILENT'],
        }
        for exception, texts in allowed.items():
            for text in texts:
                scan = self.scan(text, tree_path=matrix)
                self.assertEqual((scan.findings, list(scan.allowed)), ([], [exception]), text)
                self.assertTrue(self.scan(text, tree_path="tests/installer/other.py").findings,
                                "only in run_matrix.py: " + text)
        for text in (drive_path("C", "Temp", "other"), drive_path("C", "Temporary"), sandbox + "_x",
                     drive_path("C", "xyz"), drive_path("D", "Temp"), drive_path("C", "Users", "x")):
            self.assertTrue(self.scan(text, tree_path=matrix).findings, "still reported: " + text)

    def test_png_text_chunks(self):
        for kind in (b"tEXt", b"zTXt", b"iTXt"):
            data = png(kind, b"Author", address().encode("latin-1"))
            scan = E.scan_bytes("docs/images/a.png", data, [], self.exceptions)
            self.assertEqual(scan.png_chunks, 1, kind)
            self.assertEqual(scan.findings, [f"docs/images/a.png[{kind.decode()}#1]:1: e-mail"], kind)
        clean = E.scan_bytes("docs/images/a.png", png(b"tEXt", b"Software", b"an editor"), [], self.exceptions)
        self.assertEqual((clean.findings, clean.png_chunks, clean.binary_files), ([], 1, 1))
        self.assertEqual(E.scan_bytes("docs/images/b.png", png(), [], self.exceptions).findings, [])

    def test_binary_files_are_searched_for_names_and_home_paths(self):
        for encoding in ("latin-1", "utf-16-le"):
            data = b"\0\x01" + ("by " + SYNTHETIC_NAME).encode(encoding) + b"\0"
            scan = E.scan_bytes("installer/a.bmp", data, [SYNTHETIC_NAME], self.exceptions)
            self.assertIn("user or profile name (binary)", kinds(scan.findings), encoding)
        home = b"\0" + drive_path("C", "Users", "x").encode("utf-16-le") + b"\0"
        self.assertIn("home path (binary)", kinds(E.scan_bytes("installer/a.ico", home, [], self.exceptions).findings))
        self.assertEqual(E.scan_bytes("out/a.zip", home, [], self.exceptions).findings, [],
                         "a zip is searched for the names only")

    def test_tree_paths(self):
        found = E.scan_paths(["src/a.py", "docs/" + SYNTHETIC_NAME.lower() + ".md", "x/" + address() + ".txt",
                              "y/" + drive_path("C", "x")], [SYNTHETIC_NAME])
        self.assertEqual(len(found), 3)

    def test_redactor(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            redact = E.Redactor(work, [SYNTHETIC_NAME])
            text = redact(f"{work / 'overlay-240'} and {str(work).replace(os.sep, SLASH)}/x by {SYNTHETIC_NAME.lower()}")
            self.assertNotIn(str(work), text)
            self.assertNotIn(SYNTHETIC_NAME.lower(), text.lower())
            self.assertEqual(text.count("<WORK>"), 2)
            self.assertIn("<name>", text)
        self.assertEqual(E.rel(Path(tempfile.gettempdir()) / "zz", WORK / "nowhere"), "<outside WORK>/zz")

    def test_machine_names_are_specific(self):
        names = E.personal_names()
        self.assertTrue(all(len(name) >= 4 and name.lower() not in E.GENERIC_NAMES for name in names))
        account = os.environ.get("USERNAME") or ""
        if len(account) >= 4 and account.lower() not in E.GENERIC_NAMES:
            self.assertTrue(account in names, "the account name is among the names searched")

    def test_the_tool_its_allowlist_and_these_tests_are_clean(self):
        names = E.personal_names()
        for path, tree_path in ((TOOL_PATH, "export/export_source.py"), (ALLOWLIST_PATH, "export/allowlist.json"),
                                (Path(__file__), "export/tests/test_export_source.py")):
            scan = E.scan_bytes(tree_path, path.read_bytes(), names, self.exceptions, tree_path)
            self.assertEqual(scan.findings, [], tree_path)


class GitIdTests(TempCase):
    FILES = {"a.txt": b"1\n", "a/b.txt": b"2\n", "a-b/c.txt": b"3\n", "a0.txt": b"4\n", "ab": b"5\r\n",
             "a.b.txt": b"6", "a.b/x.txt": b"7", "z/y/x/w.txt": b"", "한글.txt": "8\n".encode("utf-8")}

    def test_tree_and_blob_ids_equal_gits(self):
        repo = self.tmp / "repo"
        make_repo(repo, [("files", self.FILES)])
        tree = git(repo, "rev-parse", "main^{tree}").decode("ascii").strip()
        self.assertEqual(E.git_tree_id({path: E.git_blob_id(data) for path, data in self.FILES.items()}), tree)
        for data in (b"", b"hello\r\n", "가".encode("utf-8")):
            expected = git(repo, "hash-object", "--no-filters", "--stdin", data=data).decode("ascii").strip()
            self.assertEqual(E.git_blob_id(data), expected)

    def test_git_origin_reads_the_commit_not_the_working_tree(self):
        repo = self.tmp / "repo"
        first, second = make_repo(repo, [("one", {"src/a.py": b"one\n", "link": ("link", "src/a.py")}),
                                         ("two", {"src/a.py": b"two\n", "src/b.py": b"b\n"})])
        git(repo, "reset", "-q", "--hard")
        (repo / "src" / "a.py").write_bytes(b"working tree\n")
        origin = E.GitOrigin("t", "repo", repo, "HEAD", "primary", "test")
        self.assertEqual(origin.commit, second)
        self.assertEqual({path: item.kind for path, item in origin.files().items()},
                         {"src/a.py": "file", "src/b.py": "file", "link": "link"})
        self.assertEqual(origin.read(["src/a.py"]), {"src/a.py": b"two\n"})
        self.assertEqual(origin.record("src/a.py"), {"repo": "repo", "commit": second, "path": "src/a.py"})
        self.assertTrue(origin.dirty())
        older = E.GitOrigin("t", "repo", repo, first, "primary", "test")
        self.assertEqual(older.read(["src/a.py"]), {"src/a.py": b"one\n"})
        with self.assertRaises(E.UsageError):
            E.GitOrigin("t", "repo", repo, "no-such-ref", "primary", "test")

    def test_src_gate(self):
        repo = self.tmp / "repo"
        make_repo(repo, [("one", {"src/a.py": b"a\n", "src/p/__init__.py": b"", "other.txt": b"x"})])
        origin = E.GitOrigin("overlay-240", "repo", repo, "HEAD", "primary", "test")
        disk = {"src/a.py": b"a\n", "src/p/__init__.py": b"", "README.md": b"r"}
        good = E.gate_src(disk, origin)
        self.assertTrue(good["ok"])
        self.assertEqual(good["computed_tree"], good["git_tree"])
        changed = E.gate_src({**disk, "src/a.py": b"a\r\n"}, origin)
        self.assertFalse(changed["ok"])
        self.assertEqual(changed["different"], ["src/a.py"])
        extra = E.gate_src({**disk, "src/new.py": b""}, origin)
        self.assertEqual((extra["ok"], extra["extra"]), (False, ["src/new.py"]))
        missing = E.gate_src({"src/a.py": b"a\n"}, origin)
        self.assertEqual((missing["ok"], missing["missing"]), (False, ["src/p/__init__.py"]))


class ExeTests(TempCase):
    NAMES = {"src": 1, "src.app": 0, "src.pkg": 1, "src.pkg.mod": 0, "src.ns": 3, "src.ns.leaf": 0,
             "json": 1, "srcx": 0}
    DISK = {"src/__init__.py": b"", "src/app.py": b"", "src/pkg/__init__.py": b"", "src/pkg/mod.py": b"",
            "src/ns/leaf.py": b"", "src/schema.sql": b"", "README.md": b""}

    def gate(self, exe: bytes, disk: dict) -> dict:
        path = self.tmp / "app.exe"
        path.write_bytes(exe)
        return E.gate_exe(path, disk, WORK)

    def test_reader(self):
        for compress in (True, False):
            names = E.pyz_src_names(make_exe(self.NAMES, compress))
            self.assertEqual(names, {name: code for name, code in self.NAMES.items()
                                     if name == "src" or name.startswith("src.")})

    def test_matching_exe(self):
        result = self.gate(make_exe(self.NAMES), self.DISK)
        self.assertTrue(result["ok"], result)
        self.assertEqual((result["modules"], result["packages"], result["namespace"]), (3, 2, 1))
        self.assertEqual(result["src_module_files"], 5)

    def test_an_exe_without_the_added_modules(self):
        result = self.gate(make_exe(self.NAMES), {**self.DISK, "src/ko_new.py": b"", "src/kopkg/__init__.py": b""})
        self.assertFalse(result["ok"])
        self.assertEqual(result["not_in_pyz"], ["src/ko_new.py", "src/kopkg/__init__.py"])
        self.assertEqual(result["missing_in_src"], [])

    def test_a_module_missing_from_src(self):
        result = self.gate(make_exe({**self.NAMES, "src.gone": 0, "src.ghost": 3}), self.DISK)
        self.assertFalse(result["ok"])
        self.assertEqual(sorted(result["missing_in_src"]), ["src.ghost", "src.gone"])

    def test_unreadable_exe(self):
        result = self.gate(b"MZ" + b"\0" * 300, self.DISK)
        self.assertFalse(result["ok"])
        self.assertIn("unreadable archive", result["error"])

    def test_the_build_record_beside_the_exe_must_name_this_commit(self):
        exe = make_exe(self.NAMES)
        path = self.tmp / "app.exe"
        path.write_bytes(exe)
        self.assertFalse(E.gate_exe(path, self.DISK, WORK, "c" * 40, "t" * 40)["build_record"]["present"])

        def check(**changes):
            record = {"ok": True, "commit": {"sha": "c" * 40, "src_export": {"src_tree": "t" * 40}},
                      "output": {"sha256": sha256(exe)}}
            for key, value in changes.items():
                record[key] = value
            (self.tmp / "build_record.json").write_text(json.dumps(record), encoding="utf-8")
            return E.gate_exe(path, self.DISK, WORK, "c" * 40, "t" * 40)

        self.assertTrue(check()["ok"])
        self.assertFalse(check(commit={"sha": "d" * 40, "src_export": {"src_tree": "t" * 40}})["ok"])
        self.assertFalse(check(commit={"sha": "c" * 40, "src_export": {"src_tree": "u" * 40}})["ok"])
        self.assertFalse(check(output={"sha256": "0" * 64})["ok"])
        self.assertFalse(check(ok=False)["ok"])
        self.assertTrue(check(commit={"sha": "c" * 40})["ok"], "a record without the src tree still names the commit")
        (self.tmp / "build_record.json").write_text("{", encoding="utf-8")
        broken = E.gate_exe(path, self.DISK, WORK, "c" * 40, "t" * 40)
        self.assertEqual((broken["ok"], broken["build_record"]["present"]), (False, True))

    def test_a_release_needs_the_record_of_a_release_build_that_ran_the_trees_scripts(self):
        exe = make_exe(self.NAMES)
        path = self.tmp / "app.exe"
        path.write_bytes(exe)
        script = b"print('build v1')\n"
        disk, tools = {**self.DISK, "tools/build.py": script}, {"build": "tools/build.py"}

        def gate(purpose="release", disk=disk):
            return E.gate_exe(path, disk, WORK, "c" * 40, "t" * 40, purpose, tools)

        absent = gate()
        self.assertEqual((absent["ok"], absent["build_record"]["present"]), (False, False), "a release needs a record")
        self.assertTrue(gate("rehearsal")["ok"], "a rehearsal checks the names when there is no record")

        def write(**changes):
            record = {"ok": True, "purpose": "release", "output": {"sha256": sha256(exe)},
                      "commit": {"sha": "c" * 40, "src_export": {"src_tree": "t" * 40}},
                      "tools": {"build": {"sha256": sha256(script)}}}
            record.update(changes)
            (self.tmp / "build_record.json").write_text(json.dumps(record), encoding="utf-8")

        write()
        good = gate()
        self.assertTrue(good["ok"], good["build_record"])
        self.assertEqual(good["build_record"]["tools_checked"], ["build = tools/build.py"])
        write(purpose="rehearsal")
        self.assertIn("not of a release build", " ".join(gate()["build_record"]["problems"]))
        self.assertTrue(gate("rehearsal")["ok"])
        write(tools={"build": {"sha256": "0" * 64}})
        self.assertIn("another version of the script ran", " ".join(gate()["build_record"]["problems"]))
        write(tools={})
        self.assertIn("names no SHA-256 for build", " ".join(gate()["build_record"]["problems"]))
        write()
        self.assertIn("is not in the tree", " ".join(gate(disk=self.DISK)["build_record"]["problems"]))


class InstallerGateTests(TempCase):
    MARKER = b"ko-KR\r\n"
    DISK = {"l10n/packs/ko-KR.json": b'{"locale": "ko-KR"}\n', "assets/guide_ko/1.png": png(),
            "docs/payload/README.txt": b"README\r\n", "installer/setup_240.iss": b"[Setup]\r\n"}
    SPEC = {"payload": {"ko-KR.json": "l10n/packs/ko-KR.json", "g1.png": "assets/guide_ko/1.png",
                        "README.txt": "docs/payload/README.txt"},
            "payload_exe": "NTE_Drive_Calc.exe",
            "payload_pinned": {"select_locale": {"sha256": sha256(MARKER), "why": "the marker"}},
            "tools": {"setup_240_iss": "installer/setup_240.iss"}}
    EXE = "e" * 64

    def record(self) -> dict:
        files = [{"name": "NTE_Drive_Calc.exe", "sha256": self.EXE},
                 {"name": "select_locale", "sha256": sha256(self.MARKER)}]
        files += [{"name": name, "sha256": sha256(self.DISK[path])} for name, path in self.SPEC["payload"].items()]
        return {"ok": True, "purpose": "release", "release": "v2.4.0-ko", "built_utc": "2026-12-01T00:00:00Z",
                "inputs": {"exe": {"build_record": {"commit": "c" * 40}}},
                "tools": {"setup_240_iss": {"sha256": sha256(self.DISK["installer/setup_240.iss"])}},
                "payload": {"files": files},
                "variants": [{"label": "release", "output": "setup.exe", "size": 3, "sha256": "5" * 64}]}

    def gate(self, record: dict, purpose: str = "release", exe: str | None = EXE) -> dict:
        path = self.tmp / "build_record.json"
        path.write_text(json.dumps(record), encoding="utf-8")
        allow = types.SimpleNamespace(installer=self.SPEC, release="v2.4.0-ko")
        return E.gate_installer(path, self.DISK, allow, purpose, exe, "c" * 40, WORK)

    def problems(self, change, purpose: str = "release", exe: str | None = EXE) -> str:
        record = self.record()
        change(record)
        return " | ".join(self.gate(record, purpose, exe)["problems"])

    def test_a_record_of_this_tree(self):
        result = self.gate(self.record())
        self.assertTrue(result["ok"], result["problems"])
        self.assertEqual(result["payload_checked"], ["NTE_Drive_Calc.exe = --exe",
                                                     "README.txt = docs/payload/README.txt",
                                                     "g1.png = assets/guide_ko/1.png",
                                                     "ko-KR.json = l10n/packs/ko-KR.json"])
        self.assertEqual(result["payload_other"], ["select_locale = pinned " + sha256(self.MARKER)[:12]])
        self.assertEqual(result["tools_checked"], ["setup_240_iss = installer/setup_240.iss"])
        self.assertEqual(result["setup"], {"output": "setup.exe", "size": 3, "sha256": "5" * 64})
        without_exe = self.gate(self.record(), exe=None)
        self.assertTrue(without_exe["ok"])
        self.assertIn("NTE_Drive_Calc.exe: not compared (no --exe)", without_exe["payload_other"])

    def test_every_difference_from_the_tree_fails(self):
        def payload(name, **changes):
            def change(record):
                item = next(item for item in record["payload"]["files"] if item["name"] == name)
                item.update(changes)
            return change

        self.assertIn("payload ko-KR.json is not the tree's l10n/packs/ko-KR.json",
                      self.problems(payload("ko-KR.json", sha256="0" * 64)))
        self.assertIn("payload README.txt is not the tree's", self.problems(payload("README.txt", sha256="0" * 64)))
        self.assertIn("payload NTE_Drive_Calc.exe is not the --exe", self.problems(payload("NTE_Drive_Calc.exe",
                                                                                           sha256="0" * 64)))
        self.assertIn("payload select_locale is not the pinned file", self.problems(payload("select_locale",
                                                                                            sha256="0" * 64)))
        self.assertIn("payload extra.dll: export/allowlist.json does not account for it",
                      self.problems(lambda record: record["payload"]["files"].append({"name": "extra.dll",
                                                                                      "sha256": "1" * 64})))
        self.assertIn("the record's payload has no g1.png", self.problems(
            lambda record: record["payload"]["files"].remove(next(item for item in record["payload"]["files"]
                                                                   if item["name"] == "g1.png"))))
        self.assertIn("payload ko-KR.json is listed twice", self.problems(
            lambda record: record["payload"]["files"].append(dict(record["payload"]["files"][2]))))
        self.assertIn("the record's setup_240_iss is not the tree's installer/setup_240.iss", self.problems(
            lambda record: record["tools"]["setup_240_iss"].update(sha256="0" * 64)))
        self.assertIn("the record names no SHA-256 for setup_240_iss",
                      self.problems(lambda record: record.update(tools={})))
        self.assertIn("built from dddddddddddd, not from the exported overlay commit", self.problems(
            lambda record: record["inputs"]["exe"]["build_record"].update(commit="d" * 40)))
        self.assertIn("does not report a successful build", self.problems(lambda record: record.update(ok=False)))
        self.assertIn("not v2.4.0-ko", self.problems(lambda record: record.update(release="v2.3.1-ko")))

    def test_a_rehearsal_build_serves_a_rehearsal_only(self):
        def rehearsal(record):
            record["purpose"] = "rehearsal"

        self.assertIn("not of a release build", self.problems(rehearsal))
        self.assertEqual(self.problems(rehearsal, purpose="rehearsal"), "")

        def no_commit(record):
            record["inputs"] = {}

        self.assertIn("does not name the overlay commit", self.problems(no_commit))
        self.assertEqual(self.problems(no_commit, purpose="rehearsal"), "", "a rehearsal only notes it")
        path = self.tmp / "build_record.json"
        path.write_text("{", encoding="utf-8")
        allow = types.SimpleNamespace(installer=self.SPEC, release="v2.4.0-ko")
        broken = E.gate_installer(path, self.DISK, allow, "rehearsal", None, "c" * 40, WORK)
        self.assertEqual((broken["ok"], broken["error"]), (False, "build_record.json unreadable: JSONDecodeError"))


class TypesAndManifestTests(TempCase):
    def test_types_gate(self):
        allow = E.Allowlist(ALLOWLIST_PATH)
        files = {"src/a.py": b"ok\n", "src/b.py": b"a\0b", "assets/guide_ko/1.png": png(), "docs/images/x.png": b"no",
                 "src/c.png": png(), "tools/x.exe": b"MZ", "reports/r.md": b"r", "LICENSE": b"text",
                 "src/latin.sql": b"caf\xe9\n"}
        result = E.gate_types(files, allow)
        self.assertFalse(result["ok"])
        self.assertEqual(result["text_with_nul"], ["src/b.py"])
        self.assertEqual(sorted(result["not_allowed"]), ["docs/images/x.png (not a PNG file)", "src/c.png",
                                                         "tools/x.exe"])
        self.assertEqual([item.split(" ")[0] for item in result["forbidden"]], ["reports/r.md", "tools/x.exe"])
        self.assertEqual(result["warning_not_utf8"], ["src/latin.sql"])
        self.assertTrue(E.gate_types({"src/a.py": b"ok\n", "assets/guide_ko/1.png": png()}, allow)["ok"])

    def test_docs_gate(self):
        allow = E.Allowlist(ALLOWLIST_PATH)
        texts = {
            "README.md": ("README.md", "release-docs", "# x\r\nReleased " + placeholder("RELEASE_DATE") + ".\r\n> **"
                          + TODO + "check):** a box\r\nok" + NOTE + "SYNC(E1 setup): match it -->\r\n"
                          + NOTE + "REFRESH(round 5): counts -->\r\n"
                          + "a status label of the app: " + UNCONFIRMED + "\r\n"),    # not a notice file
            "docs/payload/NOTICE.txt": ("docs/payload/NOTICE.txt", "release-payload",
                                        "SHA-256 " + placeholder("PATCH_SHA256") + "\r\n  - librt 0.13.0: "
                                        + UNCONFIRMED.replace(" ", "") + "\r\n"),
            "SOURCE_OFFER.md": ("docs/SOURCE_OFFER.md", "release-docs",
                                "{{lower}} {app} " + NOTE + "a plain comment --> TODO list, SYNCHRONIZE\r\n"
                                + UNCONFIRMED + "\r\n"),
            "NOTICE.md": ("docs/NOTICE.md", "release-docs",            # a note whose keyword is on the next line
                          "ok\r\n" + NOTE.rstrip() + "\r\n  REFRESH(E3 counts): on its own lines\r\n-->\r\n"
                          + "| librt | 0.13.0 | " + UNCONFIRMED + " |\r\n"),
            "src/a.py": ("src/a.py", "src", "# " + placeholder("NAME") + " " + TODO + "x) " + UNCONFIRMED + "\n"),
        }
        col = E.Collected()
        for dest, (path, rule, text) in texts.items():
            col.files[dest], col.rule[dest] = text.encode("utf-8"), rule
            col.source[dest] = ("overlay-240" if rule == "src" else "ko-240-release", path)
        release = E.gate_docs(col, allow, "release")
        self.assertFalse(release["ok"])
        self.assertEqual(release["files_checked"], 4, "src/a.py is no release document")
        self.assertEqual(release["unfinished"], [
            {"rule": "release-docs", "origin": "ko-240-release", "file": "docs/NOTICE.md", "tree_path": "NOTICE.md",
             "unfinished": {"sync-note": 1, "unconfirmed": 1}},
            {"rule": "release-docs", "origin": "ko-240-release", "file": "README.md", "tree_path": "README.md",
             "unfinished": {"placeholder": 1, "sync-note": 2, "todo": 1}},
            {"rule": "release-payload", "origin": "ko-240-release", "file": "docs/payload/NOTICE.txt",
             "tree_path": "docs/payload/NOTICE.txt", "unfinished": {"placeholder": 1, "unconfirmed": 1}}])
        self.assertEqual(release["places"], [
            "NOTICE.md:2: sync-note " + NOTE + "REFRESH(E3 counts)", "NOTICE.md:5: unconfirmed " + UNCONFIRMED,
            "README.md:2: placeholder " + placeholder("RELEASE_DATE"), "README.md:3: todo " + TODO + "check)",
            "README.md:4: sync-note " + NOTE + "SYNC(E1 setup)", "README.md:5: sync-note " + NOTE + "REFRESH(round 5)",
            "docs/payload/NOTICE.txt:1: placeholder " + placeholder("PATCH_SHA256"),
            "docs/payload/NOTICE.txt:2: unconfirmed " + UNCONFIRMED.replace(" ", "")])
        self.assertEqual(release["pending"], [])
        self.assertTrue(release["markers"]["unconfirmed"].endswith(
            "(in NOTICE{,.md,.txt}, docs/payload/NOTICE{,.md,.txt} only)"), "only the notice files")
        rehearsal = E.gate_docs(col, allow, "rehearsal")
        self.assertTrue(rehearsal["ok"])
        self.assertEqual((rehearsal["pending"], rehearsal["unfinished"]), (release["unfinished"], []))
        notice_txt = E.Collected(files={"NOTICE.txt": ("x " + UNCONFIRMED).encode("utf-8")},
                                 rule={"NOTICE.txt": "release-docs"},
                                 source={"NOTICE.txt": ("ko-240-release", "docs/NOTICE.txt")})
        self.assertEqual(E.gate_docs(notice_txt, allow, "release")["unfinished"][0]["unfinished"], {"unconfirmed": 1})

    def test_tool_gate(self):
        """ER2-03: the tool and the allowlist that ran must be the tree's export/export_source.py and
        export/allowlist.json; enforced with --release-ref, reported otherwise."""
        allow = E.Allowlist(ALLOWLIST_PATH)
        tool = TOOL_PATH.read_bytes()
        self.assertEqual(sha256(tool), E.TOOL_SHA256, "the tool's hash is that of the file the tests loaded")
        disk = {"export/export_source.py": tool, "export/allowlist.json": allow.raw}
        same = E.gate_tool(disk, allow, True)
        self.assertEqual((same["ok"], same["problems"], len(same["checked"])), (True, [], 2))
        for tree_path, what in (("export/allowlist.json", "allowlist.json"), ("export/export_source.py",
                                                                              "export_source.py")):
            other = {**disk, tree_path: disk[tree_path] + b"# another version\n"}
            enforced = E.gate_tool(other, allow, True)
            self.assertFalse(enforced["ok"], tree_path)
            self.assertEqual(len(enforced["problems"]), 1)
            self.assertTrue(enforced["problems"][0].startswith(f"the {what} that ran (sha256 "), enforced["problems"])
            self.assertIn(f"is not the tree's {tree_path}", enforced["problems"][0])
            loose = E.gate_tool(other, allow, False)
            self.assertEqual((loose["ok"], loose["problems"], loose["not_enforced"]),
                             (True, [], enforced["problems"]), "without --release-ref it is only reported")
            absent = E.gate_tool({key: value for key, value in disk.items() if key != tree_path}, allow, True)
            self.assertEqual(absent["problems"], [f"{tree_path} is not in the tree, so the {what} that ran is not "
                                                  "the published one"])

    def test_allowlist_marks_and_marker_files(self):
        allow = E.Allowlist(ALLOWLIST_PATH)
        self.assertEqual([rule.id for rule in allow.includes if rule.release_required], ["l10n-tm"])
        marker = next(item for item in allow.doc_markers if item.id == "unconfirmed")
        self.assertEqual([marker.applies(path) for path in ("NOTICE.md", "NOTICE", "docs/payload/NOTICE.txt",
                                                            "README.md", "docs/payload/README.txt", "src/NOTICE.md")],
                         [True, True, True, False, False, False])
        self.assertTrue(all(item.applies("README.md") for item in allow.doc_markers if item.id != "unconfirmed"))
        data = json.loads(ALLOWLIST_PATH.read_text(encoding="utf-8"))
        for change in (lambda d: d["include"][0].update(release_required="yes"),
                       lambda d: d["unfinished_docs"]["markers"][-1].update(files=[]),
                       lambda d: d["unfinished_docs"]["markers"][-1].update(files="NOTICE.md"),
                       lambda d: d["unfinished_docs"]["markers"].append(dict(d["unfinished_docs"]["markers"][0]))):
            broken = json.loads(json.dumps(data))
            change(broken)
            path = self.tmp / "allowlist.json"
            path.write_text(json.dumps(broken), encoding="utf-8")
            with self.assertRaises(E.UsageError):
                E.Allowlist(path)

    def test_manifest_gate(self):
        class Origin:
            kind = "folder"

            def __init__(self, folder, files):
                self.folder, self.data, self.commit = folder, files, None

            def read(self, paths):
                return {path: self.data[path] for path in paths}

        allow = E.Allowlist(ALLOWLIST_PATH)
        origin = Origin("rel", {"docs/a.md": b"a"})
        ctx = E.Ctx(self.tmp, allow, {"rel": origin}, [], "release", "", E.Redactor(self.tmp, []))
        disk = {"a.md": b"a", "SOURCE_TREE.md": b"t"}
        manifest = {"files": [
            {"path": "a.md", "size": 1, "sha256": sha256(b"a"), "origin": {"repo": "rel", "commit": None,
                                                                           "path": "docs/a.md"}},
            {"path": "SOURCE_TREE.md", "size": 1, "sha256": sha256(b"t"), "origin": {"repo": "generated"}}]}
        self.assertTrue(E.gate_manifest(manifest, disk, ctx)["ok"])
        self.assertEqual(E.gate_manifest(manifest, {**disk, "a.md": b"b"}, ctx)["size_or_sha256_wrong"], ["a.md"])
        self.assertEqual(E.gate_manifest(manifest, {**disk, "x.md": b"x"}, ctx)["not_listed"], ["x.md"])
        origin.data["docs/a.md"] = b"changed"
        self.assertEqual(E.gate_manifest(manifest, disk, ctx)["origin_changed"], ["a.md"])
        manifest["files"][0]["origin"]["repo"] = "elsewhere"
        self.assertEqual(E.gate_manifest(manifest, disk, ctx)["origin_unknown"], ["a.md"])


# ---------------------------------------------------------------------------------------------------------------
# complete runs on synthetic repositories

SCANNER_STUB = b'import sys\nprint("personal-data scan: stub, 0 findings")\nsys.exit(0)\n'
REPORT_FAILING_SCANNER = (b'import os, sys\n'                   # fails once export_report.json is in the folder
                          b'found = os.path.exists(os.path.join(sys.argv[-1], "export_report.json"))\n'
                          b'print("personal-data scan: stub, %d findings" % found)\n'
                          b'if found:\n    print("  export_report.json:1: e-mail")\n'
                          b'sys.exit(1 if found else 0)\n')
LICENSE = b"GNU AFFERO GENERAL PUBLIC LICENSE, a synthetic stand-in for the tests\n"
PACK = '{"hello": "안녕"}\n'.encode("utf-8")
PACK_TOOL = b"print('build')\n"
MARKER = b"ko-KR\r\n"
EXE_NAMES = {"src.app": 0, "src.ko_new": 0, "src.pkg": 1, "src.pkg.mod": 0}     # the synthetic head's src modules


def synthetic_allowlist(base: str) -> dict:
    return {
        "format": 2,
        "name": "SYN_source",
        "release": "v0-test",
        "default_date": "2026-01-02T03:04:06",
        "upstream": {"repository": "https://example.invalid/upstream", "tag": "0.0", "commit": "0" * 40,
                     "official_installer": {"name": "setup.exe", "sha256": "1" * 64},
                     "official_exe": {"name": "app.exe", "sha256": "2" * 64}},
        "origins": {
            "overlay-240": {"kind": "git", "folder": "overlay-240", "ref": "HEAD", "option": "overlay_commit",
                            "base": base, "role": "primary", "what": "overlay"},
            "l10n-240": {"kind": "git", "folder": "l10n-240", "ref": "HEAD", "option": "l10n_commit",
                         "role": "primary", "what": "language pack"},
            "ko-240-release": {"kind": "release", "folder": "ko-240-release", "not_read": ["export/out"],
                               "not_read_why": "earlier outputs", "role": "primary", "what": "release"},
            "upstream": {"kind": "git", "folder": "upstream", "ref": "HEAD", "role": "secondary", "what": "upstream"},
        },
        "include": [
            {"id": "src", "origin": "overlay-240", "from": "src", "to": "src", "match": ["**"], "required": True,
             "title": "the src tree", "why": "build input"},
            {"id": "tests", "origin": "overlay-240", "from": "tests", "to": "tests", "match": ["*.py"],
             "required": True, "title": "tests", "why": "tests and the scanner"},
            {"id": "data", "origin": "overlay-240", "from": "data", "to": "data", "match": ["*.json"],
             "required": False, "title": "records", "why": "records"},
            {"id": "pack", "origin": "l10n-240", "from": "packs", "to": "l10n/packs", "match": ["ko-KR.json"],
             "required": True, "title": "the pack", "why": "the pack"},
            {"id": "tm", "origin": "l10n-240", "from": "data", "to": "l10n/data", "match": ["tm.json"],
             "required": False, "release_required": True, "condition": "clean", "title": "translation memory",
             "why": "published when clean", "if_not_clean": "Left out until a commit has it clean."},
            {"id": "l10n-tools", "origin": "l10n-240", "from": "tools", "to": "l10n/tools", "match": ["*.py"],
             "required": True, "title": "pack tools", "why": "build the pack"},
            {"id": "license", "origin": "upstream", "from": "LICENSE", "to": "LICENSE", "required": True,
             "sha256": sha256(LICENSE), "title": "licence text", "why": "the licence"},
            {"id": "docs", "origin": "ko-240-release", "from": "docs", "to": "", "match": ["README.md", "NOTICE{,.md}"],
             "required": True, "title": "release documents", "why": "documents"},
            {"id": "export-tool", "origin": "ko-240-release", "from": "export", "to": "export",
             "match": ["export_source.py", "allowlist.json"], "required": True, "title": "the export tool",
             "why": "the tool and the allowlist that made the tree"},
        ],
        "exclude": [
            {"id": "big", "origin": "overlay-240", "match": ["data/big.json"], "title": "big data", "why": "too big"},
            {"id": "reports", "origin": "overlay-240", "match": ["reports/**"], "title": "reports", "why": "records"},
            {"id": "l10n-work", "origin": "l10n-240", "match": ["work/**"], "title": "work", "why": "scratch"},
            {"id": "repo-config", "origin": "*", "match": [".gitignore", "**/.gitignore"],
             "title": "repository configuration", "why": "not source"},
            {"id": "release-build", "origin": "ko-240-release", "match": ["build/**"], "title": "build outputs",
             "why": "object code"},
            {"id": "upstream-rest", "origin": "upstream", "rest": True, "title": "the rest of upstream",
             "why": "public elsewhere"},
        ],
        "file_types": {"text_suffixes": [".py", ".md", ".json", ".txt", ".sql", ".diff"],
                       "text_names": ["LICENSE", "NOTICE"], "binary": {".png": ["docs/images/"]}},
        "forbidden_paths": [{"match": ["**/*.exe"], "why": "object code"}],
        "absolute_path_exceptions": [item for item in real_exceptions() if item["id"] == "drive-root-or-placeholder"],
        "unfinished_docs": {"rules": ["docs"], "why": "final documents",
                            "markers": json.loads(ALLOWLIST_PATH.read_text(encoding="utf-8"))["unfinished_docs"]
                            ["markers"]},
        "build_records": {
            "exe": {"tools": {"pack_tool": "l10n/tools/build.py"}},
            "installer": {"payload": {"ko-KR.json": "l10n/packs/ko-KR.json", "README.txt": "README.md"},
                          "payload_exe": "app.exe",
                          "payload_pinned": {"select_locale": {"sha256": sha256(MARKER), "why": "the marker"}},
                          "tools": {"notice": "NOTICE.md"}},
        },
        "kit_identical_allowed": [],
    }


class Synthetic:
    """WORK with overlay-240, l10n-240 and upstream (git) and ko-240-release (a folder), and an allowlist for them.
    The release folder holds export/export_source.py (a copy of the tool under test) and export/allowlist.json (the
    allowlist the runs use), as the real release folder does."""

    TREE = {"src/app.py", "src/ko_new.py", "src/pkg/__init__.py", "src/pkg/mod.py", "src/schema.sql",
            "tests/test_personal_data.py", "tests/test_x.py", "data/records.json", "l10n/packs/ko-KR.json",
            "l10n/data/tm.json", "l10n/tools/build.py", "LICENSE", "README.md", "NOTICE.md", "export/export_source.py",
            "export/allowlist.json", "KO_MODIFICATIONS.diff", "SOURCE_TREE.md", "SOURCE_MANIFEST.json"}

    def __init__(self, root: Path, tm: bytes = b'{"entries": []}\n', overlay_more: dict | None = None):
        self.root, self.work = root, root / "work"
        base = {"src/app.py": b"print('app')\n", "src/pkg/__init__.py": b"", "src/pkg/mod.py": b"VALUE = 1\n",
                "src/schema.sql": b"CREATE TABLE t (x);\n"}
        head = {"src/app.py": b"print('app ko')\n", "src/ko_new.py": b"KO = True\n",
                "tests/test_personal_data.py": SCANNER_STUB, "tests/test_x.py": b"import unittest\n",
                "data/records.json": b'{"a": 1}\n', "data/big.json": b'{"big": true}\n',
                "reports/review.md": b"# review\n", ".gitignore": b"reports/tmp/\n", **(overlay_more or {})}
        self.overlay = self.work / "overlay-240"
        self.base, self.head = make_repo(self.overlay, [("base", base), ("ko", head)])
        git(self.overlay, "reset", "-q", "--hard")
        (self.overlay / "src" / "app.py").write_bytes(b"print('not committed')\n")
        self.l10n = self.work / "l10n-240"
        make_repo(self.l10n, [("pack", {"packs/ko-KR.json": PACK, "data/tm.json": tm, "tools/build.py": PACK_TOOL,
                                        "work/chunk.json": b"{}\n", ".gitignore": b"work/tmp/\n"})])
        self.upstream = self.work / "upstream"
        make_repo(self.upstream, [("0.0", {"LICENSE": LICENSE, "README.md": b"# upstream\n",
                                           "src/app.py": b"print('app')\n"})])
        self.release = self.work / "ko-240-release"
        self.write("docs/README.md", "# README\nInstall into " + drive_path("C", "<folder>") + " or anywhere.\n")
        self.write("docs/NOTICE.md", "Notice of the test release.\n")
        self.write("build/app.exe", b"MZ\0\0")
        tool = TOOL_PATH.read_bytes()
        if sha256(tool) != E.TOOL_SHA256:
            raise AssertionError("export_source.py changed after these tests loaded it; run them again")
        self.write("export/export_source.py", tool)
        self.allow = synthetic_allowlist(self.base)
        self.allowlist = self.release / "export" / "allowlist.json"
        self.save()

    def write(self, relative: str, data: str | bytes) -> None:
        path = self.release / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)

    def save(self) -> None:
        self.allowlist.write_text(json.dumps(self.allow, indent=2) + "\n", encoding="utf-8")

    def rule(self, rule_id: str) -> dict:
        return next(item for item in self.allow["include"] if item["id"] == rule_id)

    def run(self, out: Path, *extra, purpose: str = "rehearsal") -> tuple[int, dict | None]:
        code = run_tool("--out", out, "--work", self.work, "--allowlist", self.allowlist, "--purpose", purpose, *extra)
        report = out / "export_report.json"
        return code, (json.loads(report.read_text(encoding="utf-8")) if report.is_file() else None)

    def run_release(self, out: Path, *extra, exe_record: dict | None = None,
                    installer_record: dict | None = None) -> tuple[int, dict | None]:
        return self.run(out, *self.release_inputs(exe_record, installer_record), *extra, purpose="release")

    def commit_release(self) -> str:
        """Commits the release folder's files as they are now (not build/ or export/out/); returns the commit."""
        repo = self.release
        if not (repo / ".git").exists():
            git(repo, "-c", "init.defaultBranch=main", "init", "-q")
        parent = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", "refs/heads/main"],
                                capture_output=True, timeout=60).stdout.decode("ascii").strip()
        when = 1767232800 + 60 * len(git(repo, "rev-list", "--all").split())
        stream = bytearray(b"commit refs/heads/main\n")
        stream += b"author Test <> %d +0000\ncommitter Test <> %d +0000\ndata 7\nrelease\n" % (when, when)
        if parent:
            stream += b"from %s\n" % parent.encode("ascii")
        stream += b"deleteall\n"
        for path in sorted(repo.rglob("*")):
            name = path.relative_to(repo).as_posix()
            if path.is_file() and not name.startswith((".git/", "build/", "export/out/")):
                content = path.read_bytes()
                stream += b"M 100644 inline %s\ndata %d\n%s\n" % (name.encode("utf-8"), len(content), content)
        git(repo, "fast-import", "--quiet", data=bytes(stream) + b"\n")
        return git(repo, "rev-parse", "refs/heads/main").decode("ascii").strip()

    def release_inputs(self, exe_record: dict | None = None, installer_record: dict | None = None) -> list:
        """What --purpose release needs, made from the current state: a commit of the release folder, an exe of the
        overlay head with the record of its release build, the installer build's record and a kit folder.  The two
        ``*_record`` dicts replace fields of the records."""
        commit = self.commit_release()
        folder = self.root / "exe"
        folder.mkdir(exist_ok=True)
        exe = make_exe(EXE_NAMES)
        (folder / "NTE_Drive_Calc.exe").write_bytes(exe)
        tree = git(self.overlay, "rev-parse", f"{self.head}:src").decode("ascii").strip()
        record = {"ok": True, "purpose": "release", "release": "v0-test",
                  "commit": {"sha": self.head, "src_export": {"src_tree": tree}}, "output": {"sha256": sha256(exe)},
                  "tools": {"pack_tool": {"sha256": sha256(PACK_TOOL)}}}
        (folder / "build_record.json").write_text(json.dumps({**record, **(exe_record or {})}), encoding="utf-8")
        docs = self.release / "docs"
        readme, notice = [(docs / name).read_bytes() if (docs / name).is_file() else b"" for name in
                          ("README.md", "NOTICE.md")]
        files = [{"name": "app.exe", "sha256": sha256(exe)}, {"name": "ko-KR.json", "sha256": sha256(PACK)},
                 {"name": "README.txt", "sha256": sha256(readme)}, {"name": "select_locale", "sha256": sha256(MARKER)}]
        installer = {"ok": True, "purpose": "release", "release": "v0-test", "built_utc": "2026-01-02T03:04:06Z",
                     "inputs": {"exe": {"build_record": {"commit": self.head}}},
                     "tools": {"notice": {"sha256": sha256(notice)}}, "payload": {"files": files},
                     "variants": [{"label": "release", "output": "setup.exe", "size": 3, "sha256": "5" * 64}]}
        installer_path = self.root / "installer_build_record.json"
        installer_path.write_text(json.dumps({**installer, **(installer_record or {})}), encoding="utf-8")
        kit = self.root / "kit"
        kit.mkdir(exist_ok=True)
        (kit / "other.json").write_bytes(b'{"kit": 1}\n')
        return ["--exe", folder / "NTE_Drive_Calc.exe", "--kit", kit, "--release-ref", commit,
                "--installer-record", installer_path]


class SyntheticRunTests(TempCase):
    def test_clean_export(self):
        syn = Synthetic(self.tmp)
        out = self.tmp / "out"
        code, report = syn.run(out)
        self.assertEqual(code, 0, [name for name, gate in report["gates"].items() if not gate["ok"]])
        self.assertTrue(report["ok"])
        tree = E.read_tree(out / "SYN_source")
        self.assertEqual(set(tree), Synthetic.TREE)
        self.assertEqual(tree["src/app.py"], b"print('app ko')\n", "the commit's bytes, not the working tree's")
        self.assertEqual(tree["README.md"], (syn.release / "docs" / "README.md").read_bytes())
        self.assertEqual(sorted(os.listdir(out)), ["SYN_source", "SYN_source.zip", "export_report.json",
                                                   "manifest.json"])
        gates = report["gates"]
        self.assertEqual(gates["src"]["computed_tree"],
                         git(syn.overlay, "rev-parse", f"{syn.head}:src").decode("ascii").strip())
        self.assertEqual(gates["classify"]["excluded_although_an_include_rule_matched"],
                         ["overlay-240:data/big.json (include data, exclude big)"])
        self.assertEqual({key: value["count"] for key, value in report["excluded"].items()},
                         {"big": 1, "reports": 1, "l10n-work": 1, "repo-config": 2, "release-build": 1,
                          "upstream-rest": 2})
        self.assertEqual(report["conditional"], [{"rule": "tm", "file": "l10n-240:data/tm.json",
                                                  "decision": "included", "findings": {}}])
        self.assertEqual(gates["personal"]["direct"]["allowed_absolute_paths"]["drive-root-or-placeholder"]["count"], 1)
        self.assertEqual(gates["pinned"]["checked"], ["LICENSE"])
        self.assertTrue(tree["KO_MODIFICATIONS.diff"].decode("utf-8").splitlines()[1].endswith(
            "1 modified, 1 added, 0 deleted."))
        # the in-tree manifest and the output manifest
        inner = json.loads(tree["SOURCE_MANIFEST.json"])
        self.assertEqual({entry["path"] for entry in inner["files"]}, Synthetic.TREE - {"SOURCE_MANIFEST.json"})
        by_path = {entry["path"]: entry for entry in inner["files"]}
        for path, entry in by_path.items():
            self.assertEqual((entry["size"], entry["sha256"]), (len(tree[path]), sha256(tree[path])), path)
        self.assertEqual(by_path["src/app.py"]["origin"], {"repo": "overlay-240", "commit": syn.head,
                                                           "path": "src/app.py"})
        self.assertEqual(by_path["NOTICE.md"]["origin"], {"repo": "ko-240-release", "commit": None,
                                                          "path": "docs/NOTICE.md"})
        self.assertEqual(by_path["SOURCE_TREE.md"]["origin"]["repo"], "generated")
        manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        zip_bytes = (out / "SYN_source.zip").read_bytes()
        self.assertEqual((manifest["zip"]["sha256"], manifest["zip"]["size"]), (sha256(zip_bytes), len(zip_bytes)))
        self.assertEqual({entry["path"] for entry in manifest["files"]}, Synthetic.TREE)
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
            self.assertEqual(archive.namelist(), sorted("SYN_source/" + path for path in Synthetic.TREE))
            self.assertEqual({info.date_time for info in archive.infolist()}, {STAMP})
        # the generated description
        doc = tree["SOURCE_TREE.md"].decode("utf-8")
        self.assertTrue(doc.startswith("# NTE Drive Calc 0.0 Korean patch v0-test: source tree\n"))
        self.assertIn("| `./` `README.md`, `NOTICE{,.md}` | 2 | ko-240-release | release documents |", doc)
        self.assertIn("- **the rest of upstream** (every other file of upstream): public elsewhere\n", doc)
        self.assertIn("- **reports** (`reports/**` of overlay-240): records\n", doc)
        self.assertIn("(`.gitignore`, `**/.gitignore` in every origin)", doc)
        self.assertIn("- **output folders** (`export/out/` of ko-240-release, not read): earlier outputs\n", doc)
        self.assertIn("and from the files of ko-240-release as they were at the export (no commit)", doc)
        self.assertIn("(`LICENSE`; notices in `NOTICE.md`)", doc)
        self.assertNotIn("the translation memory itself is not in this tree", doc, "the translation memory is here")
        self.assertIn("The signed-off candidate and the translator outputs are not in this tree (see Not included), "
                      "so the published tools check and edit the pack but do not rebuild it from scratch", doc)
        self.assertNotIn("5. **The release documents.**", doc, "no stamping tool in this tree")
        # the tool and the allowlist that ran are the tree's (not enforced without --release-ref)
        self.assertEqual((gates["tool"]["ok"], gates["tool"]["enforced"], gates["tool"]["not_enforced"]),
                         (True, False, []))
        self.assertEqual(gates["tool"]["checked"], ["the export_source.py that ran = export/export_source.py",
                                                    "the allowlist.json that ran = export/allowlist.json"])
        self.assertEqual((gates["required"]["left_out"], report["pending"]), ([], []))

    def test_earlier_outputs_in_the_release_folder_change_nothing(self):
        syn = Synthetic(self.tmp)
        inside, outside = syn.release / "export" / "out" / "r1", self.tmp / "out2"
        self.assertEqual(syn.run(inside)[0], 0)
        code, report = syn.run(outside)
        self.assertEqual(code, 0)
        self.assertEqual(report["counts"]["not_read"]["ko-240-release"], ["export/out/ (output folder, not read)"])
        zip_name = "SYN_source.zip"
        self.assertEqual((inside / zip_name).read_bytes(), (outside / zip_name).read_bytes())
        syn.write("export/out/stray.txt", "left over\n")
        self.assertEqual(syn.run(self.tmp / "out3")[0], 0, "never read, so never unclassified")

    def test_runs_are_deterministic(self):
        syn = Synthetic(self.tmp)
        first, second, later = self.tmp / "out1", self.tmp / "out2", self.tmp / "out3"
        self.assertEqual(syn.run(first)[0], 0)
        self.assertEqual(syn.run(second)[0], 0)
        zip_name = "SYN_source.zip"
        self.assertEqual((first / zip_name).read_bytes(), (second / zip_name).read_bytes())
        self.assertEqual(syn.run(first, "--replace")[0], 0)
        self.assertEqual((first / zip_name).read_bytes(), (second / zip_name).read_bytes())
        self.assertEqual(syn.run(later, "--date", "2026-01-02T03:04:08")[0], 0)
        self.assertNotEqual((first / zip_name).read_bytes(), (later / zip_name).read_bytes())

    def test_a_file_with_personal_data_is_left_out_by_its_condition(self):
        syn = Synthetic(self.tmp, tm=('{"note": "' + address("zqcontact") + '"}\n').encode("utf-8"))
        out = self.tmp / "out"
        code, report = syn.run(out)
        self.assertEqual(code, 0)
        self.assertEqual(report["conditional"], [{"rule": "tm", "file": "l10n-240:data/tm.json",
                                                  "decision": "excluded", "findings": {"e-mail": 1}}])
        tree = E.read_tree(out / "SYN_source")
        self.assertNotIn("l10n/data/tm.json", tree)
        doc = tree["SOURCE_TREE.md"].decode("utf-8")
        self.assertIn("Left out until a commit has it clean. Found: e-mail 1.", doc)
        self.assertIn("beside `l10n/`; the translation memory itself is not in this tree, see Not included).", doc)
        for path in out.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"zqcontact", path.read_bytes(), path.name)
        # the rule is release_required: a rehearsal lists the left-out file as pending (ER2-01)
        left_out = {"rule": "tm", "origin": "l10n-240", "file": "data/tm.json",
                    "reason": "left out by its condition 'clean' (found: e-mail 1)"}
        self.assertEqual((report["gates"]["required"]["ok"], report["gates"]["required"]["pending"], report["pending"]),
                         (True, [left_out], [left_out]))

    def test_a_release_fails_when_a_release_required_file_is_left_out(self):
        """ER2-01: in a release, a file that a release_required rule loses (by its condition, by an exclude rule or for
        want of a file) fails the required gate; a rehearsal of the same inputs lists it as pending."""
        syn = Synthetic(self.tmp, tm=('{"note": "' + address("zqcontact") + '"}\n').encode("utf-8"))
        code, report = syn.run_release(self.tmp / "out1")
        self.assertEqual(code, 1)
        required = report["gates"]["required"]
        self.assertEqual((required["ok"], required["missing"], required["pending"]), (False, [], []))
        self.assertEqual(required["left_out"], [{"rule": "tm", "origin": "l10n-240", "file": "data/tm.json",
                                                 "reason": "left out by its condition 'clean' (found: e-mail 1)"}])
        self.assertEqual([name for name, gate in report["gates"].items() if not gate["ok"]], ["required"])
        self.assertFalse((self.tmp / "out1" / "SYN_source.zip").exists())
        self.assertIn("left out by its condition", " ".join(E.failure_lines(required)))
        # a clean file passes the same release; an exclude rule that takes it, or its absence, fails it again
        syn = Synthetic(self.tmp / "clean")
        self.assertEqual(syn.run_release(self.tmp / "out2")[0], 0)
        syn.allow["exclude"].insert(0, {"id": "no-tm", "origin": "l10n-240", "match": ["data/tm.json"],
                                        "title": "no memory", "why": "a test"})
        syn.save()
        code, report = syn.run_release(self.tmp / "out3")
        self.assertEqual(code, 1)
        self.assertEqual(report["gates"]["required"]["left_out"],
                         [{"rule": "tm", "origin": "l10n-240", "file": "data/tm.json",
                           "reason": "left out by the exclude rule no-tm"}])
        code, report = syn.run(self.tmp / "out4")
        self.assertEqual((code, [item["reason"] for item in report["pending"]]),
                         (0, ["left out by the exclude rule no-tm"]))
        syn.allow["exclude"].pop(0)
        syn.rule("tm")["match"] = ["tm.json", "tm_extra.json"]      # a second file the commit does not have
        syn.save()
        code, report = syn.run_release(self.tmp / "out5")
        self.assertEqual(code, 1)
        self.assertEqual(report["gates"]["required"]["left_out"],
                         [{"rule": "tm", "origin": "l10n-240", "file": "data/tm_extra.json",
                           "reason": "no such file in the origin"}])
        syn.rule("tm")["release_required"] = False                  # without the mark it is optional again
        syn.save()
        self.assertEqual(syn.run_release(self.tmp / "out6")[0], 0)

    def test_an_unclassified_file_stops_the_export(self):
        syn = Synthetic(self.tmp)
        syn.write("docs/notes.txt", "a file no rule names\n")
        out = self.tmp / "out"
        code, report = syn.run(out)
        self.assertEqual(code, 1)
        self.assertEqual(report["gates"]["classify"]["unclassified"], ["ko-240-release:docs/notes.txt"])
        self.assertFalse((out / "SYN_source").exists())
        self.assertFalse((out / "SYN_source.zip").exists())

    def test_links_and_clashes_stop_the_export(self):
        syn = Synthetic(self.tmp, overlay_more={"data/link.json": ("link", "records.json")})
        code, report = syn.run(self.tmp / "out1")
        self.assertEqual(code, 1)
        self.assertEqual(report["gates"]["classify"]["links_or_submodules"], ["overlay-240:data/link.json (link)"])
        syn = Synthetic(self.tmp / "second")
        syn.allow["include"].append({"id": "dup", "origin": "ko-240-release", "from": "extra", "to": "",
                                     "match": ["readme.md"], "why": "clashes with README.md"})
        syn.save()
        syn.write("extra/readme.md", "another readme\n")
        code, report = syn.run(self.tmp / "out2")
        self.assertEqual(code, 1)
        self.assertEqual(report["gates"]["classify"]["destination_clashes"], ["readme.md: docs and dup"])

    def test_a_leak_fails_the_personal_gate_without_being_reported(self):
        syn = Synthetic(self.tmp)
        syn.write("docs/NOTICE.md", "Built in " + drive_path("C", "Users", "zqleakuser", "src") + " by "
                  + SYNTHETIC_NAME.lower() + "\n")
        out = self.tmp / "out"
        with mock.patch.object(E, "personal_names", return_value=[SYNTHETIC_NAME]):
            code, report = syn.run(out)
        self.assertEqual(code, 1)
        direct = report["gates"]["personal"]["direct"]
        self.assertFalse(direct["ok"])
        self.assertLessEqual({"home path", "user or profile name"}, set(direct["findings_by_kind"]))
        self.assertTrue(any(finding.endswith("NOTICE.md:1: home path") for finding in direct["findings"]))
        self.assertFalse((out / "SYN_source.zip").exists())
        text = (out / "export_report.json").read_text(encoding="utf-8").lower()
        self.assertNotIn("zqleakuser", text)
        self.assertNotIn(SYNTHETIC_NAME.lower(), text)

    def test_the_final_scan_covers_the_report(self):
        syn = Synthetic(self.tmp, overlay_more={"tests/test_personal_data.py": REPORT_FAILING_SCANNER})
        out = self.tmp / "out"
        code, report = syn.run(out)
        self.assertEqual(code, 1)
        self.assertFalse(report["ok"])
        self.assertIn("final personal-data scan", report["error"])
        self.assertEqual(report["scanner"]["findings"], ["export_report.json:1: e-mail"])
        self.assertFalse((out / "SYN_source.zip").exists())

    def test_required_files_and_pins(self):
        syn = Synthetic(self.tmp)
        (syn.release / "docs" / "NOTICE.md").unlink()
        code, report = syn.run_release(self.tmp / "out1")
        self.assertEqual(code, 1)
        self.assertEqual(report["gates"]["required"]["missing"],
                         [{"rule": "docs", "origin": "ko-240-release", "file": "docs/NOTICE{,.md}"}])
        self.assertFalse((self.tmp / "out1" / "SYN_source.zip").exists())
        code, report = syn.run(self.tmp / "out2", "--purpose", "rehearsal")
        self.assertEqual(code, 0)
        self.assertEqual(report["pending"], [{"rule": "docs", "origin": "ko-240-release", "file": "docs/NOTICE{,.md}"}])
        syn = Synthetic(self.tmp / "second")
        syn.rule("license")["sha256"] = "0" * 64
        syn.save()
        code, report = syn.run(self.tmp / "out3")
        self.assertEqual(code, 1)
        self.assertEqual(len(report["gates"]["pinned"]["mismatches"]), 1)

    def test_kit_identity(self):
        syn = Synthetic(self.tmp)
        kit = self.tmp / "kit"
        kit.mkdir()
        (kit / "copy.json").write_bytes(b'{"a": 1}\n')
        (kit / "empty.txt").write_bytes(b"")
        code, report = syn.run(self.tmp / "out1", "--kit", kit)
        self.assertEqual(code, 1)
        self.assertEqual(report["gates"]["kit"]["identical_not_allowed"], ["data/records.json"])
        self.assertEqual(report["kit"], "given (path not recorded)")
        syn.allow["kit_identical_allowed"] = [{"match": ["data/records.json"], "why": "test"}]
        syn.save()
        code, report = syn.run(self.tmp / "out2", "--kit", kit)
        self.assertEqual(code, 0)
        self.assertEqual(report["gates"]["kit"]["identical_allowed"], ["data/records.json"])

    def test_output_folder_rules_and_usage_errors(self):
        syn = Synthetic(self.tmp)
        busy = self.tmp / "busy"
        busy.mkdir()
        (busy / "keep.txt").write_bytes(b"not the tool's\n")
        self.assertEqual(syn.run(busy)[0], 2)
        self.assertEqual(syn.run(busy, "--replace")[0], 2)
        self.assertTrue((busy / "keep.txt").is_file())
        self.assertEqual(syn.run(syn.overlay / "out")[0], 2)
        self.assertEqual(syn.run(self.tmp / "o1", "--date", "2026-01-02T03:04:05")[0], 2)
        self.assertEqual(syn.run(self.tmp / "o2", "--overlay-commit", "no-such-commit")[0], 2)
        inside = syn.release / "export" / "out" / "r1"
        code, report = syn.run(inside)
        self.assertEqual(code, 0)
        self.assertEqual(report["counts"]["not_read"]["ko-240-release"],
                         ["export/out/ (output folder, not read)"])
        self.assertEqual(syn.run(syn.release / "docs" / "out")[0], 2)

    def test_the_overlay_commit_option_selects_the_commit(self):
        syn = Synthetic(self.tmp)
        out = self.tmp / "out"
        code, report = syn.run(out, "--overlay-commit", syn.base, "--purpose", "rehearsal")
        self.assertEqual(code, 1, "the base commit has no tests/ (required) and no scanner")
        self.assertEqual(report["inputs"]["overlay-240"]["commit"], syn.base)
        self.assertFalse(report["inputs"]["overlay-240"]["commit_is_head"])

    def test_a_complete_release_export(self):
        syn = Synthetic(self.tmp)
        out = self.tmp / "out"
        code, report = syn.run_release(out)
        self.assertEqual(code, 0, {name: E.failure_lines(gate) for name, gate in report["gates"].items()
                                   if not gate["ok"]})
        self.assertEqual((report["purpose"], report["warnings"], report["pending"]), ("release", [], []))
        gates = report["gates"]
        commit = git(syn.release, "rev-parse", "refs/heads/main").decode("ascii").strip()
        self.assertEqual(report["inputs"]["ko-240-release"]["commit"], commit)
        self.assertEqual(gates["exe"]["build_record"]["purpose"], "release")
        self.assertEqual(gates["exe"]["build_record"]["tools_checked"], ["pack_tool = l10n/tools/build.py"])
        self.assertEqual(gates["installer"]["payload_checked"], ["README.txt = README.md", "app.exe = --exe",
                                                                 "ko-KR.json = l10n/packs/ko-KR.json"])
        self.assertEqual(gates["installer"]["tools_checked"], ["notice = NOTICE.md"])
        self.assertTrue(gates["kit"]["run"])
        self.assertEqual(gates["docs"]["files_checked"], 2)
        tree = E.read_tree(out / "SYN_source")
        self.assertEqual(set(tree), Synthetic.TREE)
        inner = {entry["path"]: entry for entry in json.loads(tree["SOURCE_MANIFEST.json"])["files"]}
        self.assertEqual(inner["NOTICE.md"]["origin"], {"repo": "ko-240-release", "commit": commit,
                                                        "path": "docs/NOTICE.md"})
        self.assertNotIn("(no commit)", tree["SOURCE_TREE.md"].decode("utf-8"))
        self.assertTrue((out / "SYN_source.zip").is_file())
        # the export reads the release folder's commit: an installer built after a later edit does not match it
        (syn.release / "docs" / "NOTICE.md").write_bytes(b"changed after the commit\n")
        later = syn.release_inputs()                        # a new commit and records of the edited folder ...
        later[later.index("--release-ref") + 1] = commit    # ... but the export is given the earlier commit
        code, report = syn.run(self.tmp / "out2", *later, purpose="release")
        self.assertEqual(code, 1)
        self.assertEqual(report["gates"]["installer"]["problems"],
                         ["the record's notice is not the tree's NOTICE.md (another version of the script ran)"])

    def test_the_tool_and_allowlist_that_ran_must_be_the_exported_commits(self):
        """ER2-03: with --release-ref, the export_source.py and allowlist.json that ran must be the exported commit's
        export/export_source.py and export/allowlist.json (in a release and in a rehearsal alike); an export of the
        working tree only reports a difference."""
        syn = Synthetic(self.tmp)
        inputs = syn.release_inputs()                       # commits the release folder as it is now
        code, report = syn.run(self.tmp / "out1", *inputs, purpose="release")
        self.assertEqual(code, 0, {name: E.failure_lines(gate) for name, gate in report["gates"].items()
                                   if not gate["ok"]})
        tool = report["gates"]["tool"]
        self.assertEqual((tool["enforced"], tool["problems"], tool["tool_sha256"]), (True, [], E.TOOL_SHA256))
        self.assertEqual(tool["allowlist_sha256"], sha256(syn.allowlist.read_bytes()))
        # the allowlist that runs was edited after the commit: the commit's allowlist did not make this tree
        syn.allow["exclude"][0]["why"] = "too big, and edited after the commit"
        syn.save()
        for purpose, out in (("release", "out2"), ("rehearsal", "out3")):
            code, report = syn.run(self.tmp / out, *inputs, purpose=purpose)
            self.assertEqual(code, 1, purpose)
            self.assertEqual([name for name, gate in report["gates"].items() if not gate["ok"]], ["tool"], purpose)
            self.assertEqual(len(report["gates"]["tool"]["problems"]), 1)
            self.assertIn("the allowlist.json that ran (sha256 ", report["gates"]["tool"]["problems"][0])
            self.assertIn("is not the tree's export/allowlist.json", report["gates"]["tool"]["problems"][0])
            self.assertFalse((self.tmp / out / "SYN_source.zip").exists())
        # another export_source.py in the commit (its own copy edited, then committed)
        syn.write("export/export_source.py", TOOL_PATH.read_bytes() + b"# edited after the run started\n")
        code, report = syn.run(self.tmp / "out4")           # the working tree: reported, not enforced
        self.assertEqual(code, 0)
        self.assertEqual((report["gates"]["tool"]["enforced"], len(report["gates"]["tool"]["not_enforced"])),
                         (False, 1))
        self.assertIn("the export_source.py that ran", report["gates"]["tool"]["not_enforced"][0])
        code, report = syn.run_release(self.tmp / "out5")   # a new commit of the edited folder
        self.assertEqual(code, 1)
        self.assertEqual([name for name, gate in report["gates"].items() if not gate["ok"]], ["tool"])
        self.assertIn("is not the tree's export/export_source.py", report["gates"]["tool"]["problems"][0])
        # no copy of the tool in the commit at all
        (syn.release / "export" / "export_source.py").unlink()
        syn.rule("export-tool")["match"] = ["allowlist.json"]
        syn.save()
        code, report = syn.run_release(self.tmp / "out6")
        self.assertEqual(code, 1)
        self.assertEqual(report["gates"]["tool"]["problems"],
                         ["export/export_source.py is not in the tree, so the export_source.py that ran is not the "
                          "published one"])

    def test_a_release_needs_every_release_input(self):
        syn = Synthetic(self.tmp)
        inputs = syn.release_inputs()
        out = self.tmp / "out"
        for index in range(0, len(inputs), 2):                  # leave out one option at a time
            reduced = inputs[:index] + inputs[index + 2:]
            self.assertEqual(syn.run(out, *reduced, purpose="release")[0], 2, inputs[index])
        for field, value in (("purpose", "rehearsal"), ("ok", False)):
            for records in ({"exe_record": {field: value}}, {"installer_record": {field: value}}):
                self.assertEqual(syn.run_release(out, **records)[0], 2, records)
        self.assertFalse(out.exists(), "nothing is written")
        kit = inputs[inputs.index("--kit") + 1]
        without_kit = [item for item in syn.release_inputs() if item not in ("--kit", kit)]
        with mock.patch.dict(os.environ, {"NTE_KO_KIT": str(kit)}):  # no --purpose: release is the default
            code = run_tool("--out", out, "--work", syn.work, "--allowlist", syn.allowlist, *without_kit,
                            keep_kit=True)
        self.assertEqual(code, 0, "NTE_KO_KIT gives the kit")
        report = json.loads((out / "export_report.json").read_text(encoding="utf-8"))
        self.assertEqual((report["purpose"], report["gates"]["kit"]["run"]), ("release", True))
        other = self.tmp / "out2"
        (self.tmp / "exe" / "build_record.json").unlink()
        self.assertEqual(syn.run(other, *inputs, purpose="release")[0], 2, "no record beside the exe")
        self.assertEqual(syn.run(other, "--kit", inputs[1])[0], 2, "a kit that is no folder")
        self.assertFalse(other.exists(), "nothing is written")

    def test_unfinished_documents_fail_a_release_and_are_pending_in_a_rehearsal(self):
        syn = Synthetic(self.tmp)
        syn.write("docs/README.md", "# README\nReleased " + placeholder("RELEASE_DATE") + "\n> " + TODO
                  + "maintainer): confirm\n" + NOTE + "SYNC(E2 tree): match the tree -->\n")
        code, report = syn.run_release(self.tmp / "out1")
        self.assertEqual(code, 1)
        docs = report["gates"]["docs"]
        self.assertFalse(docs["ok"])
        self.assertEqual(docs["unfinished"], [{"rule": "docs", "origin": "ko-240-release", "file": "docs/README.md",
                                               "tree_path": "README.md",
                                               "unfinished": {"placeholder": 1, "sync-note": 1, "todo": 1}}])
        self.assertEqual([name for name, gate in report["gates"].items() if not gate["ok"]], ["docs"])
        self.assertFalse((self.tmp / "out1" / "SYN_source.zip").exists())
        code, report = syn.run(self.tmp / "out2")
        self.assertEqual(code, 0)
        self.assertEqual(report["pending"], docs["unfinished"])
        self.assertTrue((self.tmp / "out2" / "SYN_source.zip").is_file())

    def test_an_installer_built_from_other_files_fails_the_release(self):
        syn = Synthetic(self.tmp)
        other = {"payload": {"files": [{"name": "app.exe", "sha256": "0" * 64},
                                       {"name": "ko-KR.json", "sha256": sha256(PACK + b" ")},
                                       {"name": "README.txt", "sha256": "1" * 64},
                                       {"name": "select_locale", "sha256": sha256(MARKER)},
                                       {"name": "extra.txt", "sha256": "2" * 64}]},
                 "tools": {"notice": {"sha256": "3" * 64}}}
        code, report = syn.run_release(self.tmp / "out", installer_record=other)
        self.assertEqual(code, 1)
        installer = report["gates"]["installer"]
        self.assertEqual(installer["problems"], [
            "payload README.txt is not the tree's README.md", "payload app.exe is not the --exe",
            "payload extra.txt: export/allowlist.json does not account for it",
            "payload ko-KR.json is not the tree's l10n/packs/ko-KR.json",
            "the record's notice is not the tree's NOTICE.md (another version of the script ran)"])
        self.assertEqual([name for name, gate in report["gates"].items() if not gate["ok"]], ["installer"])
        code, report = syn.run_release(self.tmp / "out2", exe_record={"commit": {"sha": syn.base}})
        self.assertEqual(code, 1)
        self.assertIn("not from the exported overlay commit", " ".join(report["gates"]["exe"]["build_record"]
                                                                        ["problems"]))

    def test_an_error_after_the_zip_was_written_removes_the_zip(self):
        syn = Synthetic(self.tmp)
        real, calls = E.collect, []

        def second_pass_fails(ctx):
            calls.append(ctx)
            if len(calls) == 2:
                raise E.UsageError("git failed during the second pass")
            return real(ctx)

        out = self.tmp / "out"
        with mock.patch.object(E, "collect", side_effect=second_pass_fails):
            code, report = syn.run(out)
        self.assertEqual((code, len(calls)), (2, 2))
        self.assertTrue((out / "SYN_source").is_dir())
        self.assertFalse((out / "SYN_source.zip").exists(), "no zip without every gate passed")


# ---------------------------------------------------------------------------------------------------------------
# the maintainer's work folder (skipped elsewhere)

def have_work() -> bool:
    return all((WORK / name / ".git").exists() for name in ("overlay-240", "l10n-240", "upstream",
                                                            "NTE-Drive-Calc-Global", "NTE-Drive-Calc-KO"))


@unittest.skipUnless(have_work(), "the maintainer's work folder is not here")
class RealWorkTests(TempCase):
    def overlay_src(self, commit: str) -> tuple[E.GitOrigin, dict]:
        origin = E.GitOrigin("overlay-240", "overlay-240", WORK / "overlay-240", commit, "primary", "")
        paths = [path for path in origin.files() if path.startswith("src/")]
        return origin, origin.read(paths)

    def test_rehearsal_export_of_the_real_repositories(self):
        release = self.tmp / "ko-240-release"          # a snapshot: other tasks edit the release folder meanwhile
        source = WORK / "ko-240-release"
        for dirpath, dirnames, filenames in os.walk(source):
            relative = Path(dirpath).relative_to(source).as_posix()
            dirnames[:] = sorted(name for name in dirnames if name not in (".git", "build", "__pycache__")
                                 and f"{relative}/{name}".lstrip("./") not in ("export/out", "export/reports"))
            for name in filenames:
                target = release / relative / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(Path(dirpath) / name, target)
        out = self.tmp / "out"
        code = run_tool("--out", out, "--purpose", "rehearsal", "--release-dir", release, keep_kit=True)
        report = json.loads((out / "export_report.json").read_text(encoding="utf-8"))
        self.assertEqual(code, 0, [name for name, gate in report.get("gates", {}).items() if not gate["ok"]])
        gates = report["gates"]
        self.assertEqual(gates["src"]["computed_tree"], gates["src"]["git_tree"])
        self.assertTrue(gates["zip"]["deterministic"])
        self.assertEqual(gates["personal"]["direct"]["findings_count"], 0)
        self.assertEqual(gates["personal"]["scanner"]["exit"], 0)
        tree = E.read_tree(out / "NTE_Drive_Calc_2.4.0_KO_source")
        for name in ("export_source.py", "allowlist.json", "tests/test_export_source.py"):
            self.assertEqual(tree["export/" + name], (release / "export" / name).read_bytes(), name)
        self.assertEqual((gates["tool"]["ok"], gates["tool"]["enforced"], gates["tool"]["not_enforced"]),
                         (True, False, []), "the snapshot's tool and allowlist are the ones that ran")
        decision = next(item for item in report["conditional"] if item["rule"] == "l10n-tm")
        self.assertEqual("l10n/data/tm.json" in tree, decision["decision"] == "included")
        self.assertEqual(decision["decision"] == "excluded",
                         any(item["rule"] == "l10n-tm" for item in gates["required"]["pending"]),
                         "a left-out translation memory is pending in a rehearsal")
        self.assertFalse([path for path in tree if path.startswith(("work/", "reports/", "l10n/work/"))
                          or "/nanoka/1.5.4/" in path or "/nanoka-cache/1.5.4/" in path])
        self.assertEqual(report["excluded"]["l10n-translator-chunks"]["count"], 6, "the six translator outputs")
        self.assertNotIn("analysis-240", report["inputs"], "frozen_tree.py comes from the release folder")
        self.assertEqual(sha256(tree["tools/frozen_tree.py"]), "e09ef4a8b698631d3d9ad621608cfd3b2cfe2801bf5609537bf8069"
                                                               "0324e8d01")
        self.assertIn("tools/frozen_tree.py", gates["pinned"]["checked"])
        for path in ("tools/stamp_docs_ko240.py", "tests/docs/test_stamp_docs_ko240.py"):
            if (release / path).is_file():                  # E3's files: required for a release, pending until then
                self.assertEqual(tree[path], (release / path).read_bytes(), path)
        allow = E.Allowlist(ALLOWLIST_PATH)               # what the build records are compared with is in the tree
        mapped = [*allow.installer["payload"].values(), *allow.installer["tools"].values(),
                  *allow.exe_record_tools.values()]
        self.assertEqual([path for path in mapped if path not in tree], [])
        by_rule = report["counts"]["by_rule"]
        self.assertEqual(gates["docs"]["files_checked"], sum(by_rule.get(rule_id, 0) for rule_id in allow.doc_rules))
        self.assertTrue(gates["docs"]["ok"], "a rehearsal lists unfinished documents as pending")
        self.assertEqual({item["file"] for item in report["pending"] if "unfinished" in item},
                         {item["file"] for item in gates["docs"]["pending"]})

    @unittest.skipUnless((WORK / "official240" / "app" / "NTE_Drive_Calc.exe").is_file(), "no official 2.4.0 exe")
    def test_the_official_exe_lacks_exactly_the_added_modules(self):
        base = json.loads(ALLOWLIST_PATH.read_text(encoding="utf-8"))["origins"]["overlay-240"]["base"]
        origin, src = self.overlay_src("HEAD")
        status = git(WORK / "overlay-240", "diff", "--name-status", "--no-renames", "-z", base, origin.commit, "--",
                     "src").split(b"\0")
        pairs = list(zip(status[0::2], status[1::2]))
        added = sorted(path.decode("utf-8") for code, path in pairs if code == b"A" and path.endswith(b".py"))
        self.assertFalse([code for code, _path in pairs if code not in (b"A", b"M")], "only changes and additions")
        result = E.gate_exe(WORK / "official240" / "app" / "NTE_Drive_Calc.exe", src, WORK)
        self.assertFalse(result["ok"])
        self.assertEqual(result["missing_in_src_count"], 0)
        self.assertEqual(result["not_in_pyz"], added)
        self.assertTrue(added)

    def test_the_rebuilt_exe_matches_its_commit(self):
        folder = WORK / "ko-240-release" / "build" / "exe-rehearsal"
        try:
            raw = (folder / "build_record.json").read_bytes()
            record = json.loads(raw)
            commit, expected = record["commit"]["sha"], record["output"]["sha256"]
            exe = (folder / "NTE_Drive_Calc.exe").read_bytes()
        except (OSError, ValueError, KeyError, TypeError):
            self.skipTest("no finished rehearsal build")
        if not record.get("ok") or sha256(exe) != expected:
            self.skipTest("the rehearsal build is not finished or is being rebuilt")
        origin, src = self.overlay_src(commit)
        path = self.tmp / "NTE_Drive_Calc.exe"            # a copy with the record read above: E0 may rebuild meanwhile
        path.write_bytes(exe)
        (self.tmp / "build_record.json").write_bytes(raw)
        tree = git(WORK / "overlay-240", "rev-parse", f"{origin.commit}:src").decode("ascii").strip()
        result = E.gate_exe(path, src, WORK, origin.commit, tree)
        self.assertTrue(result["ok"], {key: result[key] for key in ("missing_in_src", "not_in_pyz", "build_record")})
        self.assertTrue(result["build_record"]["present"])
        self.assertEqual(result["src_module_files"], result["modules"] + result["packages"])


if __name__ == "__main__":
    unittest.main()
