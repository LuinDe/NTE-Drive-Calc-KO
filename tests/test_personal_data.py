"""KO overlay: no personal data in any file a commit of the overlay tree would take (review round 2, N02), and a
scanner for any folder that is to be published (fix round 2: the WORK\\l10n-240 tools).

Every tracked file and every untracked file that .gitignore does not exclude (``git ls-files --cached --others
--exclude-standard``: reports/review_round1.json and other coordinator files before their first commit included) is
read and searched for
  * a home folder path (a drive, then Users, then a name; a placeholder such as Users\\<user> is fine),
  * a Windows 8.3 short name right under a drive root (the short form of a user-name folder: the round 1 record
    quoted the build machine's one; it now reads C:\\<short-name>),
  * an e-mail address,
  * the Windows user name and home-folder name of the machine running the test (read from the environment at run
    time, never written down).
Git-ignored scratch (reports/tmp, reports/review_tmp, reports/share_samples) is not part of a commit and is skipped.

Folder scan (the same four checks over every file of a folder, git or not; ``.git`` and ``__pycache__`` skipped,
binary files counted but not read):

    <WORK>\\python\\cpython-3.11.15-windows-x86_64-none\\python.exe -I -B tests\\test_personal_data.py --scan PATH...

prints one line per folder and one ``path:line: kind`` line per finding (never the matched text) and exits 0 when
every folder is clean, 1 on a finding, 2 when a folder is missing.  A PATH may also be a single file (fix round 4:
the integration scans exactly the files a round changed, e.g. ``git diff --name-only``); the files are reported
together in one line.  ``ReleaseFolderTests`` runs it on the folders of RELEASE_FOLDERS that exist (the l10n-240
tools: their publication is recommended in reports/source_release_todo.md, and they must pass this scan first).

History scan (review round 3, V3-M01: a local repository's history must never be pushed or published; only a fresh
export is):

    <WORK>\\python\\cpython-3.11.15-windows-x86_64-none\\python.exe -I -B tests\\test_personal_data.py --history REPO...

``git grep`` runs over every commit of the repository (``git rev-list --all``) with patterns that cover the four
checks (case-insensitive home path, 8.3 short name, an e-mail domain, this machine's names); each file it lists is
read from its commit (``git cat-file --batch``) and the same four checks run on it, so the result means the same as
the folder scan.  The commit metadata is checked too: author and committer (name and e-mail) and the message, where a
service address with the local part ``noreply`` (the co-author trailer) is not personal data.  Output: one line per
repository, then ``commit:path:line: kind`` and ``commit (metadata): field: kind`` lines (``--limit`` of them, never
the matched text or the repository's full path); exit 0 clean, 1 on a finding, 2 when a folder is no git repository.
A clean history scan never makes a history publishable; publish a fresh export (a source zip or a new root commit)
after ``--scan`` of exactly the exported files (reports/source_release_todo.md).
Stdlib only; the git-based checks are skipped when git is not available.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

OVERLAY = Path(__file__).resolve().parents[1]
WORK = OVERLAY.parent
HOME_PATH = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+(?!<)", re.IGNORECASE)
SHORT_NAME = re.compile(r"(?<![\w\\])[A-Za-z]:[\\/]+[A-Z0-9]{1,6}~\d")
MAIL = re.compile(r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}")
PATTERNS = (("home path", HOME_PATH), ("8.3 short name", SHORT_NAME), ("e-mail", MAIL))
SKIPPED_DIRS = {".git", "__pycache__"}
# Folders outside the overlay that a release publishes or may publish (reports/source_release_todo.md).
RELEASE_FOLDERS = (WORK / "l10n-240" / "tools",)


def committable_files() -> list[Path]:
    try:
        result = subprocess.run(["git", "-C", str(OVERLAY), "ls-files", "-z", "--cached", "--others",
                                 "--exclude-standard"], capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as exc:
        raise unittest.SkipTest(f"git not available: {exc}")
    if result.returncode != 0:
        raise unittest.SkipTest(f"git ls-files failed: {result.stderr.decode('utf-8', 'replace')[:200]}")
    names = sorted({name.decode("utf-8") for name in result.stdout.split(b"\0") if name})
    return [OVERLAY / name for name in names if (OVERLAY / name).is_file()]


def machine_names() -> list[str]:
    """The user name and home-folder name of this machine, when they are specific enough to search for."""
    names = {os.environ.get("USERNAME") or "", os.environ.get("USER") or "", Path.home().name}
    return sorted(name for name in names if len(name) >= 4 and name.lower() not in {"user", "admin", "public"})


def read_text(path: Path) -> str | None:
    """The file as text (UTF-8, undecodable bytes replaced), or None for a binary file (it holds a NUL byte)."""
    data = path.read_bytes()
    if b"\0" in data:
        return None  # binary (images, fonts, databases): no text to leak through
    return data.decode("utf-8", errors="replace")


def findings_in(relative: str, text: str, names: list[str]) -> list[str]:
    """``relative:line: kind`` for every hit of the four checks; the matched text itself is never returned."""
    found = []
    checks = list(PATTERNS)
    if names:
        checks.append(("user or home-folder name", re.compile("|".join(map(re.escape, names)), re.IGNORECASE)))
    for label, pattern in checks:
        for match in pattern.finditer(text):
            found.append(f"{relative}:{text.count(chr(10), 0, match.start()) + 1}: {label}")
    return found


def folder_files(folder: Path) -> list[Path]:
    """Every file under ``folder`` (``.git`` and ``__pycache__`` skipped), in name order."""
    files = []
    for root, dirs, names in os.walk(folder):
        dirs[:] = sorted(name for name in dirs if name not in SKIPPED_DIRS)
        files += [Path(root) / name for name in sorted(names)]
    return files


def scan_folder(folder: Path, names: list[str] | None = None) -> dict:
    """The four checks over every file of ``folder``: {"text_files", "binary_files", "findings"}."""
    names = machine_names() if names is None else names
    text_files = binary_files = 0
    findings: list[str] = []
    for path in folder_files(folder):
        text = read_text(path)
        if text is None:
            binary_files += 1
            continue
        text_files += 1
        findings += findings_in(path.relative_to(folder).as_posix(), text, names)
    return {"text_files": text_files, "binary_files": binary_files, "findings": findings}


# git grep patterns (POSIX ERE, run with -i) covering HOME_PATH, SHORT_NAME and MAIL: every file they list is then
# checked with the exact patterns above.
GREP_PATTERNS = (r"[a-z]:[\\/]+users[\\/]", r"[a-z]:[\\/]+[a-z0-9]{1,6}~[0-9]", r"@[^[:space:]@.]+\.[a-z][a-z]")
SERVICE_MAILBOXES = ("noreply", "no-reply")  # a service address (the co-author trailer): no person in it


class HistoryError(Exception):
    """The folder is no git repository, or git failed."""


def _git(repo: Path, *args: str, data: bytes | None = None) -> bytes:
    try:
        result = subprocess.run(["git", "-C", str(repo), *args], input=data, capture_output=True, timeout=600)
    except (OSError, subprocess.SubprocessError) as exc:
        raise HistoryError(f"git not available: {type(exc).__name__}") from exc
    if result.returncode not in (0, 1):  # git grep exits 1 when nothing matches
        raise HistoryError(f"git {args[0]} failed (exit {result.returncode})")
    return result.stdout


def _ere(text: str) -> str:
    return re.sub(r"([.\[\]()*+?{}|^$\\])", r"\\\1", text)


def _read_blobs(repo: Path, specs: list[str]) -> dict[str, bytes]:
    """``commit:path`` -> the file's bytes, read in one ``git cat-file --batch`` call."""
    output = _git(repo, "cat-file", "--batch", data="".join(spec + "\n" for spec in specs).encode("utf-8"))
    blobs, position = {}, 0
    for spec in specs:
        end = output.index(b"\n", position)
        header = output[position:end].split()
        position = end + 1
        if len(header) < 3 or header[1] != b"blob":
            continue  # missing or not a file
        size = int(header[2])
        blobs[spec] = output[position:position + size]
        position += size + 1
    return blobs


def _metadata_findings(text: str, names: list[str]) -> list[str]:
    """The kinds the four checks find in commit metadata; a service address (noreply@…) is not personal data."""
    kinds = {finding.rsplit(": ", 1)[1] for finding in findings_in("x", text, names)}
    if "e-mail" in kinds and all(match.group().split("@", 1)[0].lower() in SERVICE_MAILBOXES
                                 for match in MAIL.finditer(text)):
        kinds.discard("e-mail")
    return sorted(kinds)


def scan_history(repo: Path, names: list[str] | None = None) -> dict:
    """The four checks over every commit of ``repo``: {"commits", "files_read", "blobs", "findings", "metadata"}.

    ``findings`` are ``commit:path:line: kind`` (short commit ids), ``metadata`` are ``commit (metadata): field:
    kind``; the matched text is never returned."""
    names = machine_names() if names is None else names
    _git(repo, "rev-parse", "--git-dir")  # raises HistoryError outside a repository
    commits = _git(repo, "rev-list", "--all").decode("ascii").split()
    patterns = [*GREP_PATTERNS, *(_ere(name) for name in names)]
    arguments = [argument for pattern in patterns for argument in ("-e", pattern)]
    candidates: list[str] = []
    for start in range(0, len(commits), 64):
        listed = _git(repo, "grep", "-I", "-i", "-E", "-l", "-z", *arguments, *commits[start:start + 64], "--")
        candidates += [entry.decode("utf-8", "replace") for entry in listed.split(b"\0") if entry]
    blobs = _read_blobs(repo, candidates)
    seen_blobs: dict[bytes, list[tuple[int, str]]] = {}
    findings: list[str] = []
    for spec in candidates:  # 'commit:path'
        data = blobs.get(spec)
        if data is None or b"\0" in data:
            continue
        commit, _, path = spec.partition(":")
        digest = hashlib.sha1(data).digest()
        if digest not in seen_blobs:
            seen_blobs[digest] = [(int(found.rsplit(":", 2)[1]), found.rsplit(": ", 1)[1])
                                  for found in findings_in("x", data.decode("utf-8", errors="replace"), names)]
        findings += [f"{commit[:7]}:{path}:{line}: {kind}" for line, kind in seen_blobs[digest]]
    metadata: list[str] = []
    log = _git(repo, "log", "--all", "-z", "--format=%H%x1f%an%x1f%ae%x1f%cn%x1f%ce%x1f%B").decode("utf-8", "replace")
    for entry in filter(None, (part.strip("\n") for part in log.split("\0"))):
        commit, author, author_mail, committer, committer_mail, message = (entry.split("\x1f") + [""] * 6)[:6]
        for field, value in (("author", f"{author} <{author_mail}>"), ("committer", f"{committer} <{committer_mail}>"),
                             ("message", message)):
            metadata += [f"{commit[:7]} (metadata): {field}: {kind}" for kind in _metadata_findings(value, names)]
    return {"commits": len(commits), "files_read": len(blobs), "blobs": len(seen_blobs), "findings": findings,
            "metadata": metadata}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan folders or git histories for personal data (home paths, 8.3 "
                                                 "short names, e-mail addresses, this machine's user name).")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--scan", nargs="+", metavar="PATH", help="every file of each folder, and each file given")
    group.add_argument("--history", nargs="+", metavar="REPO", help="every commit of each git repository")
    parser.add_argument("--limit", type=int, default=40, help="finding lines printed per repository (--history)")
    args = parser.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    except (AttributeError, ValueError):
        pass
    if args.history:
        return _main_history(args.history, args.limit)
    return _main_scan(args.scan)


def _main_history(repos: list[str], limit: int) -> int:
    status = 0
    for raw in repos:
        repo = Path(raw)
        label = repo.name or raw
        try:
            if not repo.is_dir():
                raise HistoryError("not a folder")
            result = scan_history(repo)
        except HistoryError as exc:
            print(f"personal-data history scan: {label}: {exc}")
            status = max(status, 2)
            continue
        lines = result["findings"] + result["metadata"]
        paths = {line.split(":", 2)[1] for line in result["findings"]}
        print(f"personal-data history scan: {label}: {result['commits']} commits, {result['files_read']} files read "
              f"({result['blobs']} distinct), {len(result['findings'])} findings in {len(paths)} paths, "
              f"{len(result['metadata'])} in commit metadata")
        for line in lines[:limit]:
            print(f"  {line}")
        if len(lines) > limit:
            print(f"  ... {len(lines) - limit} more (--limit)")
        if lines:
            status = max(status, 1)
    return status


def scan_files(paths: list[Path], names: list[str] | None = None) -> dict:
    """The four checks over each of ``paths`` (files): {"text_files", "binary_files", "findings"}; a finding names
    the file by its name only (``name:line: kind``), never its folder."""
    names = machine_names() if names is None else names
    text_files = binary_files = 0
    findings: list[str] = []
    for path in paths:
        text = read_text(path)
        if text is None:
            binary_files += 1
            continue
        text_files += 1
        findings += findings_in(path.name, text, names)
    return {"text_files": text_files, "binary_files": binary_files, "findings": findings}


def _main_scan(folders: list[str]) -> int:
    status = 0
    files = [Path(raw) for raw in folders if Path(raw).is_file()]
    if files:
        result = scan_files(files)
        print(f"personal-data scan: {len(files)} files: {result['text_files']} text files read, "
              f"{result['binary_files']} binary files skipped, {len(result['findings'])} findings")
        for finding in result["findings"]:
            print(f"  {finding}")
        if result["findings"]:
            status = 1
    for raw in folders:
        folder = Path(raw)
        if folder.is_file():
            continue
        if not folder.is_dir():
            print(f"personal-data scan: {folder.name or raw}: not a folder")
            status = max(status, 2)
            continue
        result = scan_folder(folder)
        print(f"personal-data scan: {folder.name}: {result['text_files']} text files read, {result['binary_files']} "
              f"binary files skipped, {len(result['findings'])} findings")
        for finding in result["findings"]:
            print(f"  {finding}")
        if result["findings"]:
            status = max(status, 1)
    return status


class PersonalDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = committable_files()

    def texts(self):
        for path in self.files:
            text = read_text(path)
            if text is not None:
                yield path.relative_to(OVERLAY).as_posix(), text

    def test_no_home_paths_short_names_or_addresses(self):
        found = []
        checked = 0
        for rel, text in self.texts():
            checked += 1
            found += findings_in(rel, text, [])
        self.assertGreater(checked, 1000)
        self.assertEqual(found, [])

    def test_no_machine_user_name(self):
        names = machine_names()
        if not names:
            self.skipTest("no specific user or home-folder name in the environment")
        pattern = re.compile("|".join(re.escape(name) for name in names), re.IGNORECASE)
        found = [f"{rel}:{text.count(chr(10), 0, m.start()) + 1}" for rel, text in self.texts()
                 for m in pattern.finditer(text)]
        self.assertEqual(found, [])  # the names themselves are never printed

    def test_the_review_record_is_committable(self):
        """reports/review_round1.json (committed in fbe7628, not ignored) is scanned and keeps the placeholder."""
        record = OVERLAY / "reports" / "review_round1.json"
        if not record.is_file():
            self.skipTest("reports/review_round1.json not present")
        self.assertIn(record, self.files)
        text = record.read_text(encoding="utf-8")
        self.assertIn("C:\\\\<short-name>", text)
        self.assertIsNone(SHORT_NAME.search(text))


class FolderScanTests(unittest.TestCase):
    """The folder scanner on a planted temp folder (a synthetic user name stands in for this machine's)."""

    NAME = "Synthname" + "Zq42"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ko_personal_scan_")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write(self, relative: str, data: str | bytes) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            path.write_bytes(data)
        else:
            path.write_text(data, encoding="utf-8")

    def test_every_kind_is_found_and_reported_without_the_text(self):
        drive = "C:"
        self.write("tool.py", f"BASE = r'{drive}\\Users\\{self.NAME}\\work'\n")
        self.write("data/report.json", '{"path": "' + drive + '\\\\Users\\\\someone\\\\x"}\n')
        self.write("notes/short.txt", f"\n\nkit in {drive}\\ABCDEF~1\\kit\n")
        self.write("notes/mail.md", "contact: " + "someone" + "@" + "example.org\n")
        self.write("notes/name.txt", f"by {self.NAME.lower()}\n")
        self.write("ok.md", f"placeholders: {drive}\\Users\\<user>\\work, <WORK>\\tools\n")
        self.write("image.png", b"\x89PNG\0" + f"{drive}\\Users\\{self.NAME}".encode())
        self.write("__pycache__/tool.cpython-311.pyc", f"{drive}\\Users\\{self.NAME}")
        self.write(".git/config", "email = " + "someone" + "@" + "example.org")
        result = scan_folder(self.root, [self.NAME])
        self.assertEqual(result["text_files"], 6)
        self.assertEqual(result["binary_files"], 1)
        self.assertEqual(sorted(result["findings"]), sorted([
            "data/report.json:1: home path", "notes/mail.md:1: e-mail", "notes/name.txt:1: user or home-folder name",
            "notes/short.txt:3: 8.3 short name", "tool.py:1: home path", "tool.py:1: user or home-folder name"]))
        self.assertFalse(any(self.NAME.lower() in finding.lower() or "example" in finding
                             for finding in result["findings"]))

    def test_command_line_exit_codes(self):
        import contextlib
        import io

        self.write("clean/tool.py", "WORK = Path(__file__).resolve().parents[1]\n")
        self.write("dirty/notes.md", "mail " + "someone" + "@" + "example.org\n")
        for folder, code in (("clean", 0), ("dirty", 1), ("missing", 2)):
            with self.subTest(folder=folder):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(main(["--scan", str(self.root / folder)]), code)
                self.assertNotIn("example", output.getvalue())
                self.assertNotIn(str(self.root), output.getvalue())
        # Single files (fix round 4: exactly the files a round changed), alone or with a folder.
        found = "notes.md:1: e-mail"
        for paths, code, line in ((["clean/tool.py"], 0, None), (["clean/tool.py", "dirty/notes.md"], 1, found),
                                  (["dirty/notes.md", "clean"], 1, found), (["clean/tool.py", "missing"], 2, None)):
            with self.subTest(paths=paths):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(main(["--scan", *(str(self.root / path) for path in paths)]), code)
                printed = output.getvalue()
                self.assertIn(f"{sum(path.endswith(('.py', '.md')) for path in paths)} files:", printed)
                if line:
                    self.assertIn(f"  {line}\n", printed)
                self.assertNotIn("example", printed)
                self.assertNotIn(str(self.root), printed)


class ReleaseFolderTests(unittest.TestCase):
    """Folders outside the overlay that a release publishes (RELEASE_FOLDERS) pass the folder scan."""

    def test_release_folders_are_clean(self):
        folders = [folder for folder in RELEASE_FOLDERS if folder.is_dir()]
        if not folders:
            self.skipTest("no release folder present")
        for folder in folders:
            with self.subTest(folder=folder.relative_to(WORK).as_posix()):
                result = scan_folder(folder)
                self.assertGreater(result["text_files"], 0)
                self.assertEqual(result["findings"], [])


class HistoryScanTests(unittest.TestCase):
    """The history scan on a planted temp repository (built with ``git fast-import``: no hook, no signing, fixed
    dates): personal data in the first commit and its metadata, a clean second commit.  The history is reported dirty
    while an export of the last commit (``git archive``) passes the folder scan: why only a fresh export may be
    published."""

    NAME = FolderScanTests.NAME
    WHEN = "1767225600 +0000"

    def setUp(self):
        try:
            subprocess.run(["git", "--version"], capture_output=True, check=True, timeout=60)
        except (OSError, subprocess.SubprocessError) as exc:
            self.skipTest(f"git not available: {exc}")
        self.temp = tempfile.TemporaryDirectory(prefix="ko_personal_history_")
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name) / "repo"
        self.repo.mkdir()
        drive = "C:"
        personal = self.NAME.lower() + "@" + "example.org"
        service = "noreply" + "@" + "example.org"  # (split so that this file itself stays clean)
        commits = [
            (f"Synth Author <{personal}>", f"first import by {self.NAME}\n",
             {"tool.py": f"BASE = r'{drive}\\Users\\{self.NAME}\\work'\n",
              "notes/mail.md": "\n\ncontact: " + "someone" + "@" + "example.org\n",
              "ok.md": f"placeholders: {drive}\\Users\\<user>\\work\n"}),
            (f"Release Bot <{service}>", f"clean tree\n\nCo-Authored-By: Bot <{service}>\n",
             {"tool.py": "BASE = Path(__file__).resolve().parents[1]\n", "notes/mail.md": None}),
        ]
        stream = bytearray()
        for mark, (person, message, files) in enumerate(commits, 1):
            stream += f"commit refs/heads/main\nmark :{mark}\n".encode()
            stream += f"author {person} {self.WHEN}\ncommitter {person} {self.WHEN}\n".encode()
            encoded = message.encode()
            stream += f"data {len(encoded)}\n".encode() + encoded + b"\n"
            if mark > 1:
                stream += f"from :{mark - 1}\n".encode()
            for path, text in files.items():
                if text is None:
                    stream += f"D {path}\n".encode()
                else:
                    data = text.encode()
                    stream += f"M 100644 inline {path}\ndata {len(data)}\n".encode() + data + b"\n"
            stream += b"\n"
        for args, data in ((["init", "-q"], None), (["fast-import", "--quiet"], bytes(stream)),
                           (["symbolic-ref", "HEAD", "refs/heads/main"], None)):
            subprocess.run(["git", "-C", str(self.repo), *args], input=data, capture_output=True, check=True,
                           timeout=60)
        self.commits = subprocess.run(["git", "-C", str(self.repo), "rev-list", "--reverse", "main"],
                                      capture_output=True, text=True, check=True, timeout=60).stdout.split()

    def test_the_history_is_dirty_and_an_export_of_the_last_commit_is_clean(self):
        first, second = (commit[:7] for commit in self.commits)
        result = scan_history(self.repo, [self.NAME])
        self.assertEqual(result["commits"], 2)
        self.assertEqual(sorted(result["findings"]), sorted([
            f"{first}:notes/mail.md:3: e-mail", f"{first}:tool.py:1: home path",
            f"{first}:tool.py:1: user or home-folder name"]))
        self.assertEqual(sorted(result["metadata"]), sorted([
            f"{first} (metadata): author: e-mail", f"{first} (metadata): author: user or home-folder name",
            f"{first} (metadata): committer: e-mail", f"{first} (metadata): committer: user or home-folder name",
            f"{first} (metadata): message: user or home-folder name"]))
        self.assertFalse([line for line in result["findings"] + result["metadata"] if line.startswith(second)],
                         "the clean commit and its noreply addresses are not reported")
        joined = "\n".join(result["findings"] + result["metadata"])
        self.assertNotIn(self.NAME.lower(), joined.lower())
        self.assertNotIn("example", joined)
        # The export: the last commit's files only, scanned as the release scans an unpacked source zip.
        archive = subprocess.run(["git", "-C", str(self.repo), "archive", "--format=zip", "HEAD"],
                                 capture_output=True, check=True, timeout=60).stdout
        export = Path(self.temp.name) / "export"
        import io
        import zipfile

        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            bundle.extractall(export)
        clean = scan_folder(export, [self.NAME])
        self.assertEqual((clean["text_files"], clean["findings"]), (2, []))

    def test_command_line(self):
        import contextlib
        import io

        not_a_repo = Path(self.temp.name) / "plain"
        not_a_repo.mkdir()
        for folder, code in ((self.repo, 1), (not_a_repo, 2), (Path(self.temp.name) / "missing", 2)):
            with self.subTest(folder=folder.name):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(main(["--history", str(folder), "--limit", "2"]), code)
                self.assertNotIn(str(self.temp.name), output.getvalue())
                self.assertNotIn("example", output.getvalue())
                if code == 1:
                    self.assertIn("2 commits", output.getvalue())
                    self.assertIn("more (--limit)", output.getvalue())


if __name__ == "__main__":
    if "--scan" in sys.argv[1:] or "--history" in sys.argv[1:]:
        sys.exit(main(sys.argv[1:]))
    unittest.main()
