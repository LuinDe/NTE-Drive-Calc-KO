# KO overlay: game-folder guard - the calculator never overwrites, moves or deletes a game-folder file it did not install.
"""Game-folder protection of the Korean patch (port of the KO 2.3.1 guard to the 2.4.0 component layout).

A file in the game folder (the folder of HTGame.exe) counts as the calculator's own only when its SHA-256 is
  * listed in known_component_hashes (every official build in upstream history plus the 2.4.0 install), or
  * shipped by the running install (component-bundle.json files of the deployment roles, and upgrade_from), or
  * recorded by this app when it deployed it (deployment record managed_files; deployed_sha256 for the
    2.0 - 2.2.x dwmapi.dll loader).
Any other file with a component's name (ReShade installed as d3d12.dll, a UE4SS or other dwmapi.dll, another
mod's plugin) stays where it is: deployment stops before anything is written, cleanups keep it and say so.
The Loader's private workspace (config/native-loader) is this app's own folder and is not guarded.

UI language (decision D-zh, maintainer-approved for the KO exe; the KO 2.3.1 guard was unconditional too): the guard
is exe-level behaviour and is active in every UI language, zh-CN included.  No decision here depends on the UI
language: the guard reads neither the frozen catalog's locale nor src.i18n_display.is_active().  With a zh-CN catalog
the KO display and search layer is a strict no-op, but a deploy over a foreign file is still refused, cleanups still
keep foreign files and the upgrade guide still reports them as "foreign".  The UI language only decides how the lines
read: zh-CN shows the Chinese texts below unchanged, ko-KR shows them in Korean (src/i18n_ko_texts.py, applied by
src/i18n_display.py).  tests/test_ko_runtime.py (ZhCnGameFolderProtectionTests) asserts the zh-CN case.

Business logic and logs keep the Chinese originals; the texts below are Chinese base texts that the display
layer projects (new ones are listed in reports/protection_new_texts.json).  Import-light: stdlib only at import
time, src modules are imported inside functions.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
import stat
import threading
from typing import Iterable, Mapping

# One build switch for the whole guard, not a language switch (D-zh: on under zh-CN too); False restores the exact
# upstream 2.4.0 behaviour everywhere, in every UI language.
PROTECTION_ENABLED = True

# (catalog key proposed to the coordinator, Chinese base text) - see reports/protection_new_texts.json
TEXT_DEPLOY_REFUSED = (
    "ko_overlay.protection.deploy_refused",
    "游戏目录中的 {files} 无法确认是本程序安装的组件（可能是 ReShade 等其他程序或其他版本计算器的文件）；为避免覆盖，已停止部署。",
)
TEXT_KEPT = (
    "ko_overlay.protection.kept",
    "游戏目录中的 {files} 无法确认是本程序安装的文件（可能是 ReShade、UE4SS 等其他程序的文件），已原样保留。",
)
TEXT_UPGRADE_FOREIGN = (
    "ko_overlay.protection.upgrade_foreign",
    "游戏目录中的 {files} 无法确认是本程序安装的文件（可能是 ReShade 等其他程序的文件）；本程序不会删除或覆盖这些文件。",
)
# existing upstream catalog entry reused verbatim (legacy_cleanup and the native cleanups reuse their own
# upstream result line as the first line and add TEXT_KEPT below it)
TEXT_LOADER_HINT = ("settings.page.build_environment_card.loading_hint", "若不可用，请选择备用加载方式")

_HASH = re.compile(r"[0-9a-f]{64}\Z")
_prefix, _suffix = TEXT_KEPT[1].split("{files}")
_KEPT_LINE = re.compile(re.escape(_prefix) + r".+?" + re.escape(_suffix) + r"\Z")
_lock = threading.Lock()
_journal: list[str] = []                 # files kept during the current user-visible operation
_recorded_proxy_sha256: set[str] = set()  # dwmapi.dll hashes a 2.0 - 2.2.x record says this app deployed


def _files(names: Iterable[str]) -> str:
    return ", ".join(dict.fromkeys(names))


def _localized(catalog, entry: tuple[str, str], **values) -> str:
    from src.domain.localization.catalog import localized_text
    return localized_text(catalog, entry[0], entry[1], **values)


# --------------------------------------------------------------------------- components (d3d12.dll, plugins/*)

def known_component_hashes(application_root=None, recorded=None, *, bundle=None) -> dict[str, set[str]]:
    """Game-folder path -> SHA-256 values that are the calculator's own files.

    bundle: an inspection of application_root the caller already holds (saves a second hashing pass).
    """
    from src.integrations.components.known_component_hashes import COMPONENT_SHA256
    known = {relative: set(hashes) for relative, hashes in COMPONENT_SHA256.items()}
    if bundle is not None or application_root is not None:
        try:
            if bundle is None:
                from src.integrations.components.native_plugin_bundle import inspect_native_plugin_bundle
                bundle = inspect_native_plugin_bundle(Path(application_root).expanduser().resolve())
            for relative, hashes in bundle.upgrade_from.items():
                known.setdefault(relative, set()).update(hashes)
            # 2.4.0 ships the payload under _internal/native-capture; the role maps it to its game-folder path
            for role, relative in bundle.deployment_paths.items():
                source = bundle.roles.get(role)
                if source in bundle.files:
                    known.setdefault(relative, set()).add(bundle.files[source])
        except Exception:  # an unreadable bundle only means fewer files count as the calculator's
            pass
    if isinstance(recorded, Mapping):
        for relative, digest in recorded.items():
            if isinstance(relative, str) and isinstance(digest, str) and _HASH.fullmatch(digest.strip().casefold()):
                known.setdefault(relative, set()).add(digest.strip().casefold())
    return known


def is_known(relative: str, digest: str | None, known: Mapping[str, Iterable[str]]) -> bool:
    """For a digest the caller already computed (manual cleanup)."""
    return not PROTECTION_ENABLED or digest in known.get(relative, ())


def is_foreign_file(relative: str, path, known: Mapping[str, Iterable[str]] | None) -> bool:
    """True when an existing file is not the calculator's; None (the Loader's own workspace) is never guarded.

    Read errors propagate so that the caller fails closed (nothing is deleted).
    """
    if not PROTECTION_ENABLED or known is None:
        return False
    with Path(path).open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return digest not in known.get(relative, ())


def foreign_targets(originals: Mapping[str, str | None], application_root=None, recorded=None, *,
                    bundle=None) -> list[str]:
    """Existing deployment targets (relative path -> current SHA-256) that are not the calculator's files."""
    if not PROTECTION_ENABLED:
        return []
    known = known_component_hashes(application_root, recorded, bundle=bundle)
    return [relative for relative, digest in originals.items()
            if digest is not None and digest not in known.get(relative, ())]


def deploy_refusal(files: Iterable[str]) -> str:
    """Message of ForeignGameFileError: one display line for the refusal, one existing line for the Loader hint."""
    return TEXT_DEPLOY_REFUSED[1].format(files=_files(files)) + "\n" + TEXT_LOADER_HINT[1]


def failure_detail(error: BaseException) -> str:
    """Put a refusal on its own lines inside the runtime's automatic-deployment failure text."""
    text = str(error)
    return "\n" + text + "\n" if getattr(error, "foreign_game_file", False) else text


def present_foreign(files: Mapping, application_root=None, recorded=None) -> list[str]:
    """Inspected files (NativePluginFileInspection by path) that are present but not the calculator's."""
    if not PROTECTION_ENABLED:
        return []
    known = known_component_hashes(application_root, recorded)
    return [name for name, item in files.items() if item.present and item.sha256 not in known.get(name, ())]


def upgrade_reason(files: Iterable[str], catalog=None) -> str:
    return _localized(catalog, TEXT_UPGRADE_FOREIGN, files=_files(files))


def loader_hint(catalog=None) -> str:
    return _localized(catalog, TEXT_LOADER_HINT)


# --------------------------------------------------------------------------- legacy loader dwmapi.dll

def note_recorded_proxy(record) -> None:
    """A 2.0 - 2.2.x deployment record names the dwmapi.dll this app deployed itself (deployed_sha256)."""
    try:
        digest = str(record.get("deployed_sha256") or "").strip().casefold()
        layout = str(record.get("deployment_layout") or "")
    except AttributeError:
        return
    if _HASH.fullmatch(digest) and not layout.startswith("native-"):
        with _lock:
            _recorded_proxy_sha256.add(digest)


def is_foreign_proxy(path) -> bool:
    """True for a regular file whose SHA-256 is not one of the calculator's own loaders (fail closed)."""
    if not PROTECTION_ENABLED:
        return False
    target = Path(path)
    try:
        info = target.lstat()
        if (not stat.S_ISREG(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
            return False  # links and directories stay an upstream conflict
        with target.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
    except FileNotFoundError:
        return False
    except OSError:
        return True  # unreadable: cannot prove it is the calculator's loader - keep it
    from src.integrations.components.known_component_hashes import PROXY_SHA256
    with _lock:
        recorded = set(_recorded_proxy_sha256)
    return digest not in PROXY_SHA256 and digest not in recorded


def note_kept_proxy(path) -> None:
    """Record a foreign dwmapi.dll that was left in place (no-op when the file is missing)."""
    if is_foreign_proxy(path):
        keep(None, Path(path).name)


# --------------------------------------------------------------------------- what was kept, for the user

def reset_kept() -> None:
    with _lock:
        _journal.clear()


def keep(kept: list | None, relative: str) -> None:
    """Remember a file that was left in place, in the caller's list and in the operation journal."""
    if kept is not None:
        kept.append(relative)
    with _lock:
        if relative not in _journal:
            _journal.append(relative)


def kept_line(names: Iterable[str]) -> str:
    return TEXT_KEPT[1].format(files=_files(names))


def with_kept(detail: str, kept: Iterable[str]) -> str:
    """Upstream result text plus one line naming the files that were kept."""
    kept = list(kept)
    return detail + "\n" + kept_line(kept) if kept else detail


def append_kept_note(detail: str) -> str:
    """Final text of a multi-step cleanup: one line naming every file kept since reset_kept()."""
    with _lock:
        names = list(_journal)
    if not names:
        return detail
    text = str(detail or "")
    lines = [line for line in text.split("\n") if not _KEPT_LINE.fullmatch(line)] if text else []
    return "\n".join([*lines, kept_line(names)])


def take_kept_note() -> str:
    """Suffix for a success dialog ("" when nothing was kept); clears the journal."""
    with _lock:
        names = list(_journal)
        _journal.clear()
    return "\n\n" + kept_line(names) if names else ""
