"""Shared fixtures of the KO overlay game-folder guard suites (test_protect_foreign_240, test_adv_guard_240).

Temp folders only: every fake game folder holds a dummy HTGame.exe and plain bytes; the official 2.4.0 install
(official240/app/_internal) and the upstream clone are only read (git cat-file without lazy fetch); no DLL is
loaded; registry, process and launcher probes are replaced by fakes.  A sys.addaudithook() hook records every
file-system write, registry call, DLL load and child process of this test process, so each suite can prove that
nothing outside its temporary folder was touched.

Locations default to the work-folder layout (overlay-240 next to official240 and upstream); override with
NTE_OFFICIAL240_INTERNAL, NTE_UPSTREAM_REPO and NTE_KO231_SOURCE.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import pathlib
import shlex
import subprocess
import sys
import tempfile
import types

sys.dont_write_bytecode = True
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("NTE_TESTING", "1")
OVERLAY = pathlib.Path(__file__).resolve().parents[1]
WORK = OVERLAY.parent
if str(OVERLAY) not in sys.path:
    sys.path.insert(0, str(OVERLAY))

APP = pathlib.Path(os.environ.get("NTE_OFFICIAL240_INTERNAL", WORK / "official240" / "app" / "_internal")).resolve()
UPSTREAM = pathlib.Path(os.environ.get("NTE_UPSTREAM_REPO", WORK / "upstream")).resolve()
KO231_SOURCE = pathlib.Path(os.environ.get(
    "NTE_KO231_SOURCE", WORK / "ko-source-2.3.1" / "extracted" / "NTE_Drive_Calc_2.3.1_KO_source" / "src"))


# ---------------------------------------------------------------- audit of side effects
class Audit:
    """Records writes, registry calls, DLL loads and processes while active (hooks cannot be removed)."""

    _PATH_EVENTS = {
        "os.remove": (0,), "os.rename": (0, 1), "os.mkdir": (0,), "os.rmdir": (0,), "os.link": (0, 1),
        "os.symlink": (0, 1), "os.truncate": (0,), "os.chmod": (0,), "os.utime": (0,), "os.chown": (0,),
        "os.chflags": (0,), "shutil.copyfile": (1,), "shutil.copymode": (1,), "shutil.copystat": (1,),
        "shutil.rmtree": (0,), "shutil.move": (0, 1), "tempfile.mkstemp": (0,), "tempfile.mkdtemp": (0,),
        "_winapi.CreateJunction": (0, 1),
    }
    _WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC

    def __init__(self):
        self.active = False
        self.root = ""
        self.writes: list[tuple[str, str]] = []
        self.registry: list[str] = []
        self.dlls: list[str] = []
        self.processes: list[list[str]] = []

    def start(self, root: pathlib.Path) -> None:
        self.root = os.path.normcase(os.path.realpath(root))
        self.writes, self.registry, self.dlls, self.processes = [], [], [], []
        self.active = True

    def stop(self) -> None:
        self.active = False

    def hook(self, event: str, args: tuple) -> None:
        if not self.active:
            return
        try:
            if event == "open":
                path, mode, flags = (tuple(args) + (None, None, None))[:3]
                if isinstance(path, int):
                    return
                if (isinstance(mode, str) and any(char in mode for char in "wax+")) or (
                        isinstance(flags, int) and flags & self._WRITE_FLAGS):
                    self.writes.append((event, os.fsdecode(path)))
            elif event in self._PATH_EVENTS:
                for index in self._PATH_EVENTS[event]:
                    if index < len(args) and isinstance(args[index], (str, bytes, os.PathLike)):
                        self.writes.append((event, os.fsdecode(args[index])))
            elif event.startswith("winreg."):
                self.registry.append(event)
            elif event == "ctypes.dlopen":
                self.dlls.append(str(args[0]) if args else "")
            elif event == "subprocess.Popen":
                raw = args[1]  # a command-line string on Windows (list2cmdline), a list elsewhere
                if isinstance(raw, (str, bytes)):
                    parts = [part.strip('"') for part in shlex.split(os.fsdecode(raw), posix=False)]
                else:
                    parts = [os.fsdecode(part) for part in (raw or ())]
                self.processes.append(parts)
        except Exception:  # an audit hook must never break the code under test
            pass

    def inside(self, path: str) -> bool:
        full = os.path.normcase(os.path.realpath(path))
        return full == self.root or full.startswith(self.root + os.sep)

    def outside_writes(self) -> list[str]:
        return [f"{event} {os.path.basename(path)}" for event, path in self.writes if not self.inside(path)]

    def component_dll_loads(self) -> list[str]:
        names = ("d3d12", "nte_plugin", "dwmapi", "nte_capture")
        return [name for name in self.dlls
                if any(part in name.casefold() for part in names) or (name and self.inside(name))
                or str(APP).casefold() in name.casefold()]


AUDIT = Audit()
sys.addaudithook(AUDIT.hook)


# ---------------------------------------------------------------- modules under test and fakes
import src.integrations.components.environment as env  # noqa: E402
import src.integrations.components.game_folder_guard as guard  # noqa: E402
import src.integrations.components.inspection as dpi  # noqa: E402
import src.integrations.components.known_component_hashes as table  # noqa: E402
import src.integrations.components.legacy_cleanup as mpc  # noqa: E402
import src.integrations.components.legacy_game_proxy as lgp  # noqa: E402
import src.integrations.components.mod_loader as mod_loader  # noqa: E402
import src.integrations.components.native_files as npd  # noqa: E402
import src.services.components.loader_service as lsvc  # noqa: E402
import src.services.components.upgrade_guide as cug  # noqa: E402
import src.services.work_modes.runtime as wmr  # noqa: E402
import src.ui.controllers.native_plugin_deployment_ui as ui  # noqa: E402  (PySide6 import, no QApplication)

REGISTRY_FAKE_CALLS: list[str] = []


def _fake_snapshot():
    REGISTRY_FAKE_CALLS.append("snapshot")
    return False, None


def _fake_cleanup_mod_workspace(*, workspace_path):
    REGISTRY_FAKE_CALLS.append("cleanup")
    return True


for _module in (env, mpc, wmr, cug):
    if hasattr(_module, "mod_workspace_registry_snapshot"):
        _module.mod_workspace_registry_snapshot = _fake_snapshot
    if hasattr(_module, "cleanup_mod_workspace"):
        _module.cleanup_mod_workspace = _fake_cleanup_mod_workspace
for _module in (env, npd, mpc, wmr, lsvc, mod_loader):
    if hasattr(_module, "game_process_running"):
        _module.game_process_running = lambda: False
wmr.running_game_executables = lambda: ()
wmr.find_game_executables = lambda *args, **kwargs: []
wmr.selected_launcher_running = lambda path: False
lsvc.selected_launcher_running = lambda path: False

idle = lambda: False  # noqa: E731
allow = lambda capability: None  # noqa: E731


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fsha(path: pathlib.Path) -> str | None:
    try:
        return sha(path.read_bytes()) if path.is_file() else None
    except OSError as error:
        return f"<unreadable {type(error).__name__}>"


def blob(spec: str, prefix: str) -> bytes:
    """Bytes of an old official build from the local upstream clone (no network)."""
    result = subprocess.run(["git", "-C", str(UPSTREAM), "cat-file", "blob", spec], capture_output=True,
                            env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})
    data = result.stdout
    if result.returncode != 0 or not data or not sha(data).startswith(prefix):
        raise RuntimeError(f"fixture {spec} not available in the upstream clone")
    return data


# ---------------------------------------------------------------- fixtures (read-only)
BUNDLE = npd.inspect_native_plugin_bundle(APP)
assert BUNDLE.ready, BUNDLE.issues
assert BUNDLE.layout == "native-plugins-v3", BUNDLE.layout
OFFICIAL = {relative: (APP / BUNDLE.roles[role]).read_bytes() for role, relative in BUNDLE.deployment_paths.items()}
TARGETS = tuple(BUNDLE.deployment_paths.values())
PLUGINS = tuple(relative for relative in TARGETS if relative != "d3d12.dll")
TRAINING = ("plugins/NTE_PluginTraining.dll", "plugins/NTE_PluginTraining.dll.sig")
assert len(TARGETS) == 11 and set(TRAINING) <= set(TARGETS), TARGETS

CAPTURE = "third_party/native-capture/capture/"
# the official 2.3.1 payload (build 0e7a6b4 = bundle revision 8bba810): host + 4 plugins + signatures, no Training
STALE_231 = {
    "d3d12.dll": blob(f"8bba810:{CAPTURE}d3d12.dll", "15fb3dfe"),
    "plugins/NTE_PluginUser.dll": blob(f"8bba810:{CAPTURE}plugins/NTE_PluginUser.dll", "c5d323b7"),
    "plugins/NTE_PluginUser.dll.sig": blob(f"8bba810:{CAPTURE}plugins/NTE_PluginUser.dll.sig", "eb3b5faf"),
    "plugins/NTE_PluginCombat.dll": blob(f"8bba810:{CAPTURE}plugins/NTE_PluginCombat.dll", "5105f4fa"),
    "plugins/NTE_PluginCombat.dll.sig": blob(f"8bba810:{CAPTURE}plugins/NTE_PluginCombat.dll.sig", "cc67a966"),
    "plugins/NTE_PluginHUD.dll": blob(f"8bba810:{CAPTURE}plugins/NTE_PluginHUD.dll", "3b44220d"),
    "plugins/NTE_PluginHUD.dll.sig": blob(f"8bba810:{CAPTURE}plugins/NTE_PluginHUD.dll.sig", "ad57533f"),
    "plugins/NTE_PluginPerformance.dll": blob(f"8bba810:{CAPTURE}plugins/NTE_PluginPerformance.dll", "ecde84ee"),
    "plugins/NTE_PluginPerformance.dll.sig": blob(f"8bba810:{CAPTURE}plugins/NTE_PluginPerformance.dll.sig", "f4b1ace3"),
}
D3D12_230 = blob(f"e17dc7f:{CAPTURE}d3d12.dll", "6a714f2e")            # 2.3.0 host (native-capture-v1)
CAPTURE_230 = blob(f"5c427a4:{CAPTURE}NTE_Capture.dll", "e3711292")    # 2.3.0 capture plugin
TRAINING_OLD = {                                                       # pre-release Training build (25e796d)
    "plugins/NTE_PluginTraining.dll": blob(f"25e796d:{CAPTURE}plugins/NTE_PluginTraining.dll", "a9c8b3d0"),
    "plugins/NTE_PluginTraining.dll.sig": blob(f"25e796d:{CAPTURE}plugins/NTE_PluginTraining.dll.sig", "b65f1768"),
}
PROXY_OLD = blob("e37325f:dwmapi.dll", "ffd549ef")                      # the calculator's own legacy loaders
PROXY_BIN = blob("a9944b6:third_party/mods-plugin/bin/dwmapi.dll", "9b59c1dd")
FOREIGN_D3D12 = b"MZ ReShade-like d3d12 proxy " + os.urandom(8190)
FOREIGN_PLUGIN = b"MZ some other mod " + os.urandom(2048)
FOREIGN_PROXY = b"MZ UE4SS-like dwmapi proxy " + os.urandom(4096)


def game(base: pathlib.Path, files: dict[str, bytes], *, client_layout: bool = False) -> pathlib.Path:
    """A fake game folder (Win64 with HTGame.exe); client_layout adds the official Client tree and a launcher."""
    if client_layout:
        install = base / "Neverness To Everness"
        directory = install / "Client" / "WindowsNoEditor" / "HT" / "Binaries" / "Win64"
        install.mkdir(parents=True, exist_ok=True)
        (install / "NTELauncher.exe").write_bytes(b"MZ fake launcher")
    else:
        directory = base / "Win64"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "HTGame.exe").write_bytes(b"MZ fake game")
    for relative, data in files.items():
        (directory / relative).parent.mkdir(parents=True, exist_ok=True)
        (directory / relative).write_bytes(data)
    return directory


def catalog_messages(locale: str = "zh-CN") -> dict[str, str]:
    """Messages of the shipped base catalog (zh-CN) or of the finished Korean UI pack (ko-KR)."""
    path = (APP / "assets" / "locales" / "zh-CN.json" if locale == "zh-CN"
            else WORK / "l10n-240" / "packs" / f"{locale}.json")
    return json.loads(path.read_text(encoding="utf-8"))["messages"]


def deploy(directory: pathlib.Path, *, legacy: bool = False, expected=None, recorded=None):
    return npd.deploy_native_plugin(application_root=APP, game_executable_path=directory / "HTGame.exe",
                                    operation_guard=allow, game_running=idle, expected_existing_files=expected,
                                    cleanup_legacy_proxy=legacy, recorded_files=recorded)


def try_deploy(directory: pathlib.Path, **kwargs) -> str:
    try:
        deploy(directory, **kwargs)
        return "deployed"
    except Exception as error:  # noqa: BLE001
        return f"refused {type(error).__name__}: {error}"


def observed(directory: pathlib.Path) -> dict[str, str | None]:
    inspection = dpi.inspect_deployed_native_plugin(application_root=APP, game_executable_path=directory / "HTGame.exe",
                                                    recorded_files={}, bundle_inspection=BUNDLE)
    return {name: item.sha256 if item.present else None for name, item in inspection.files.items()}


def leftovers(directory: pathlib.Path) -> list[str]:
    return sorted(path.name for path in directory.rglob(".nte-*"))


def present(directory: pathlib.Path, relatives) -> list[str]:
    return [relative for relative in relatives if (directory / relative).exists()]


# ---------------------------------------------------------------- WorkModeRuntime fakes
@dataclasses.dataclass(frozen=True)
class FakeSettings:
    game_executable: str
    pending_cleanup: bool = False
    deployment_json: str = "{}"
    revision: int = 0
    auto_sync_enabled: bool = False
    paused: bool = False


class FakePolicy:
    machine_revalidation_required = False

    def __init__(self, executable: pathlib.Path, record: dict, pending: bool = False):
        self._record = dict(record)
        self.settings = FakeSettings(str(executable), pending, json.dumps(record))
        self.operation_revision = 1

    @property
    def deployment_record(self):
        return json.loads(json.dumps(self._record))

    def update_deployment(self, record):
        self._record = dict(record)
        self.settings = dataclasses.replace(self.settings, deployment_json=json.dumps(record))

    def set_game_executable(self, path):
        self.settings = dataclasses.replace(self.settings, game_executable=str(path))

    def set_cleanup_pending(self, value):
        self.settings = dataclasses.replace(self.settings, pending_cleanup=bool(value))

    def allowed(self, capability, automatic=False):
        return True

    def require(self, capability, automatic=False):
        return None


class FakeLoader:
    """The Loader seen by WorkModeRuntime when no Loader is involved."""
    active_payload_sha256 = None
    native_workspace_record = None
    pending_native_workspace_path = None

    def snapshot(self):
        return types.SimpleNamespace(phase="stopped", detail="")

    def stop_loader(self):
        return None

    def restore_native_workspace_record(self, **_):
        return None


class FakeLoaderProcess:
    """Process layer of the real ModPluginLoadingService: nothing is started or loaded."""

    def __init__(self):
        self.started = False

    def snapshot(self, *, payload_path):
        return mod_loader.ModLoaderRuntimeSnapshot("running" if self.started else "stopped",
                                                   pathlib.Path("loader.exe"), pathlib.Path(payload_path))

    def start(self, *, payload_path, launcher_path, payload_load_mode="loadlibrary", launch_guard=None):
        if launch_guard is not None:
            launch_guard()
        self.started = True
        return self.snapshot(payload_path=payload_path)

    def stop(self, *, timeout_ms=0):
        self.started = False
        return True

    def close(self):
        return None

    def require_payload_load_mode(self, mode):
        return None

    def require_payload_kind(self, kind):
        return None


def loader_service(workspace: pathlib.Path) -> lsvc.ModPluginLoadingService:
    service = lsvc.ModPluginLoadingService(application_root=APP, runtime=FakeLoaderProcess(), operation_guard=allow,
                                           game_running=idle, native_workspace_path=workspace)
    service._require_msvc_runtime = lambda: None
    return service


def runtime(base: pathlib.Path, directory: pathlib.Path, record: dict, *, pending: bool = False, loader=None):
    policy = FakePolicy(directory / "HTGame.exe", record, pending)
    session = types.SimpleNamespace(battle_active=False, close=lambda: None, request_close=lambda **_: None)
    instance = wmr.WorkModeRuntime(policy=policy, native_session=session, loader=loader or FakeLoader(),
                                   application_root=APP, config_dir=base / "config", game_running=idle)
    return instance, policy


def scratch_root(prefix: str) -> tempfile.TemporaryDirectory:
    return tempfile.TemporaryDirectory(prefix=prefix)
