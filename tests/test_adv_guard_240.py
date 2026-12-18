"""Adversarial review of the KO overlay game-folder guard on 2.4.0 - port of the 16 checks of the 2.3.1 kit
(adv_guard_231: S1-S6, S8-S10, S12, S13; its INFO probes S7 and S11 are asserted here) plus 2.4.0 cases
(Training race, dwmapi.dll swapped after the ownership proof, hot update with a foreign plugin, non-ASCII path).

Temp folders only (see protection_support_240).  Unreadable files are made with an icacls deny ACE for the
Everyone SID on a temp file, junctions with _winapi.CreateJunction inside the temp folder.  Run from overlay-240:
    python -B -m unittest discover -s tests -p "test_adv_guard_240.py" -v
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import protection_support_240 as S  # noqa: E402

npd, lgp, mpc, cug, guard = S.npd, S.lgp, S.mpc, S.cug, S.guard
V3 = S.BUNDLE.layout
HOST = "d3d12.dll"
TRAIN_DLL = "plugins/NTE_PluginTraining.dll"
EVERYONE = "*S-1-1-0"
_ROOT = None


def setUpModule():
    global _ROOT
    _ROOT = S.scratch_root("nte-adv240-")
    S.AUDIT.start(pathlib.Path(_ROOT.name))


def tearDownModule():
    S.AUDIT.stop()
    _ROOT.cleanup()


def icacls(path: pathlib.Path, *args: str) -> None:
    subprocess.run(["icacls", str(path), *args], capture_output=True, check=True)


class Unreadable:
    """Deny read-data on one temp file for Everyone; the owner can still delete it (as upstream would)."""

    def __init__(self, path: pathlib.Path):
        self.path = path

    def __enter__(self):
        icacls(self.path, "/deny", f"{EVERYONE}:(RD)")
        return self

    def __exit__(self, *exc):
        if self.path.exists():
            icacls(self.path, "/remove:d", EVERYONE)
        return False


class AdvCase(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.base = pathlib.Path(_ROOT.name) / f"{type(self).__name__[:10]}-{self._testMethodName[5:36]}"
        self.base.mkdir(parents=True)
        guard.reset_kept()

    def record(self, directory, managed, **extra) -> dict:
        return {"game_executable": str(directory / "HTGame.exe"), "deployment_layout": V3,
                "managed_files": dict(managed), "loading_method": "native-capture", **extra}


class TestS01Race(AdvCase):
    def test_s01_foreign_host_injected_mid_deploy_is_not_overwritten_and_our_plugins_roll_back(self):
        g = S.game(self.base, {})
        original = npd._replace_file

        def racing_replace(source, target, digest, require_idle, **kwargs):
            if target.name == HOST:
                target.write_bytes(S.FOREIGN_D3D12)  # another installer runs at the worst moment
            return original(source, target, digest, require_idle, **kwargs)

        npd._replace_file = racing_replace
        try:
            result = S.try_deploy(g, legacy=True)
        finally:
            npd._replace_file = original
        self.assertTrue(result.startswith("refused"), result)
        self.assertEqual(S.fsha(g / HOST), S.sha(S.FOREIGN_D3D12))
        self.assertEqual(S.present(g, S.PLUGINS), [])
        self.assertEqual(S.leftovers(g), [])


class TestS02RefusalBeforeDeletion(AdvCase):
    def test_s02_deploy_over_reshade_with_legacy_cleanup_refuses_before_any_deletion(self):
        g = S.game(self.base, {HOST: S.FOREIGN_D3D12, "dwmapi.dll": S.PROXY_BIN})
        result = S.try_deploy(g, legacy=True)
        self.assertTrue(result.startswith("refused ForeignGameFileError"), result)
        self.assertEqual(S.fsha(g / HOST), S.sha(S.FOREIGN_D3D12))
        self.assertTrue((g / "dwmapi.dll").exists(), "the calculator's own loader must not go before the refusal")


class TestS03OwnNewerComponents(AdvCase):
    """Components of another calculator version that this app recorded (e.g. after going back a version)."""

    def setUp(self):
        super().setUp()
        self.newer = {rel: b"MZ newer official " + rel.encode() + os.urandom(64) for rel in S.TARGETS}
        self.recorded = {rel: S.sha(data) for rel, data in self.newer.items()}

    def test_s03a_manual_deploy_over_recorded_newer_components_proceeds_like_upstream(self):
        g = S.game(self.base, self.newer)
        self.assertEqual(S.try_deploy(g, legacy=True, recorded=self.recorded), "deployed")

    def test_s03a2_without_the_record_the_same_files_are_not_ours(self):
        g = S.game(self.base, self.newer)
        result = S.try_deploy(g, legacy=True)
        self.assertTrue(result.startswith("refused ForeignGameFileError"), result)
        self.assertEqual([rel for rel in S.TARGETS if S.fsha(g / rel) != self.recorded[rel]], [])

    def test_s03b_automatic_redeploy_over_recorded_newer_components_proceeds(self):
        g = S.game(self.base, self.newer)
        rt, policy = S.runtime(self.base, g, self.record(g, self.recorded))
        rt._inspect_component_files(path_valid=True, running=False)
        rt._automatic_native_deploy(False)
        self.assertEqual(rt._auto_error, "")
        self.assertEqual([rel for rel in S.TARGETS if S.fsha(g / rel) != S.sha(S.OFFICIAL[rel])], [])

    def test_s03c_manual_cleanup_of_recorded_newer_components_removes_them(self):
        g = S.game(self.base, self.newer)
        r = npd.cleanup_manual_native_plugin(application_root=S.APP, game_executable_path=g / "HTGame.exe",
                                             managed_files=self.recorded, game_running=S.idle)
        self.assertEqual(r.status, "cleaned", r.detail)
        self.assertEqual(S.present(g, S.TARGETS), [])

    def test_s03e_the_record_does_not_let_reshade_that_replaced_the_host_be_overwritten(self):
        g = S.game(self.base, {**self.newer, HOST: S.FOREIGN_D3D12})
        rt, policy = S.runtime(self.base, g, self.record(g, self.recorded))
        rt._inspect_component_files(path_valid=True, running=False)
        rt._automatic_native_deploy(False)
        self.assertEqual(S.fsha(g / HOST), S.sha(S.FOREIGN_D3D12))
        self.assertIn(HOST, rt._auto_error)


class TestS04Junction(AdvCase):
    def test_s04_junctioned_plugins_folder_outside_the_game_folder_is_never_touched(self):
        import _winapi
        outside = self.base / "outside"
        outside.mkdir()
        for rel in S.PLUGINS:
            (outside / pathlib.PurePosixPath(rel).name).write_bytes(S.FOREIGN_PLUGIN)
        g = S.game(self.base / "game", {})
        _winapi.CreateJunction(str(outside), str(g / "plugins"))
        try:
            result = S.try_deploy(g, legacy=True)
            manual = npd.cleanup_manual_native_plugin(application_root=S.APP, game_executable_path=g / "HTGame.exe",
                                                      managed_files={}, game_running=S.idle)
            automatic = npd.cleanup_native_plugin(game_executable_path=g / "HTGame.exe", game_running=S.idle,
                                                  managed_files={r: S.sha(S.OFFICIAL[r]) for r in S.PLUGINS},
                                                  application_root=S.APP)
        finally:
            os.rmdir(g / "plugins")  # the junction itself, never its target
        intact = all(S.fsha(outside / pathlib.PurePosixPath(rel).name) == S.sha(S.FOREIGN_PLUGIN) for rel in S.PLUGINS)
        self.assertTrue(intact)
        self.assertTrue(result.startswith("refused"), result)
        self.assertEqual((manual.status, automatic.status), ("conflict", "conflict"))


class TestS05Unreadable(AdvCase):
    def test_s05a_remove_legacy_game_proxy_keeps_an_unreadable_foreign_dwmapi(self):
        g = S.game(self.base, {"dwmapi.dll": S.FOREIGN_PROXY})
        with Unreadable(g / "dwmapi.dll"):
            lgp.remove_legacy_game_proxy(game_directory=g, require_idle=lambda: None)
            self.assertTrue((g / "dwmapi.dll").exists())
        self.assertEqual(S.fsha(g / "dwmapi.dll"), S.sha(S.FOREIGN_PROXY))

    def test_s05b_managed_cleanup_keeps_an_unreadable_foreign_dwmapi(self):
        g = S.game(self.base, {"dwmapi.dll": S.FOREIGN_PROXY})
        with Unreadable(g / "dwmapi.dll"):
            r = mpc.cleanup_managed_plugin(game_executable_path=g / "HTGame.exe", mod_workspace_path=None,
                                           game_running=S.idle, cleanup_legacy_proxy=True)
            self.assertTrue((g / "dwmapi.dll").exists(), r.detail)
        self.assertEqual(r.status, "cleaned")

    def test_s05c_unreadable_foreign_host_survives_deploy_manual_and_automatic_cleanup(self):
        g = S.game(self.base, {HOST: S.FOREIGN_D3D12})
        outcomes = []
        with Unreadable(g / HOST):
            outcomes.append(S.try_deploy(g, legacy=True)[:40])
            for cleanup in (
                lambda: npd.cleanup_manual_native_plugin(application_root=S.APP, game_executable_path=g / "HTGame.exe",
                                                         managed_files={}, game_running=S.idle),
                lambda: npd.cleanup_native_plugin(game_executable_path=g / "HTGame.exe", game_running=S.idle,
                                                  managed_files={HOST: S.sha(S.OFFICIAL[HOST])}, application_root=S.APP),
            ):
                try:
                    outcomes.append(cleanup().status)
                except S.env.EquipmentPluginDeploymentError as error:
                    outcomes.append(type(error).__name__)
            self.assertTrue((g / HOST).exists(), outcomes)
        self.assertEqual(S.fsha(g / HOST), S.sha(S.FOREIGN_D3D12), outcomes)
        self.assertTrue(outcomes[0].startswith("refused"), outcomes)

    def test_s05d_negative_control_upstream_deletes_the_unreadable_host_and_loader(self):
        g = S.game(self.base, {HOST: S.FOREIGN_D3D12, "dwmapi.dll": S.FOREIGN_PROXY})
        guard.PROTECTION_ENABLED = False
        try:
            with Unreadable(g / HOST), Unreadable(g / "dwmapi.dll"):
                r = npd.cleanup_native_plugin(game_executable_path=g / "HTGame.exe", game_running=S.idle,
                                              managed_files={HOST: S.sha(S.OFFICIAL[HOST])}, application_root=S.APP)
                lgp.remove_legacy_game_proxy(game_directory=g, require_idle=lambda: None)
        finally:
            guard.PROTECTION_ENABLED = True
        self.assertEqual(r.status, "cleaned")
        self.assertEqual(S.present(g, [HOST, "dwmapi.dll"]), [], "upstream deletes without reading")


class TestS06HardLink(AdvCase):
    def test_s06_hard_linked_reshade_refused_and_both_links_kept(self):
        store = self.base / "store"
        store.mkdir()
        (store / HOST).write_bytes(S.FOREIGN_D3D12)
        g = S.game(self.base / "game", {})
        os.link(store / HOST, g / HOST)
        result = S.try_deploy(g, legacy=True)
        manual = npd.cleanup_manual_native_plugin(application_root=S.APP, game_executable_path=g / "HTGame.exe",
                                                  managed_files={}, game_running=S.idle)
        self.assertTrue(result.startswith("refused ForeignGameFileError"), result)
        self.assertEqual(manual.status, "cleaned")
        self.assertEqual(S.fsha(g / HOST), S.sha(S.FOREIGN_D3D12))
        self.assertEqual(S.fsha(store / HOST), S.sha(S.FOREIGN_D3D12))


class TestS07UpgradeGuide(AdvCase):
    def evidence(self, g, deployment=None):
        return cug.inspect_upgrade_evidence(application_root=S.APP, game_path=str(g / "HTGame.exe"),
                                            deployment=deployment or {"loading_method": "native-capture"}, loader=None)

    def test_s07_reshade_without_record_is_reported_once_as_foreign_not_as_an_endless_cleanup(self):
        g = S.game(self.base, {HOST: S.FOREIGN_D3D12})
        before = self.evidence(g)
        npd.cleanup_manual_native_plugin(application_root=S.APP, game_executable_path=g / "HTGame.exe",
                                         managed_files={}, game_running=S.idle)
        after = self.evidence(g)
        self.assertEqual((before.kind, after.kind), ("foreign", "foreign"))
        self.assertFalse(after.requires_attention)
        self.assertEqual(S.fsha(g / HOST), S.sha(S.FOREIGN_D3D12))

    def test_s07b_a_foreign_dwmapi_alone_is_no_legacy_evidence(self):
        g = S.game(self.base, {"dwmapi.dll": S.FOREIGN_PROXY})
        self.assertEqual(self.evidence(g).kind, "none")
        g = S.game(self.base / "own", {"dwmapi.dll": S.PROXY_OLD})
        self.assertEqual(self.evidence(g).kind, "legacy")


class TestS08HistorySweep(AdvCase):
    """Every official build committed upstream deploys over and cleans exactly like upstream."""

    @classmethod
    def setUpClass(cls):
        provenance = json.loads((S.OVERLAY / "data" / "component_hashes_240.json").read_text(encoding="utf-8"))
        cls.sources: dict[str, list[tuple[str, str]]] = {}
        for target, hashes in provenance["hashes"].items():
            for digest, records in hashes.items():
                blobs = [r for r in records if r["source"] == "git-blob" and r.get("first_commit")]
                if blobs:
                    cls.sources.setdefault(target, []).append((digest, f"{blobs[0]['first_commit']}:{blobs[0]['repo_path']}"))

    def blob(self, digest, spec):
        return S.blob(spec, digest[:12])

    def layers(self, targets):
        depth = max(len(self.sources.get(t, [])) for t in targets)
        for index in range(depth):
            yield {t: self.sources[t][index] for t in targets if index < len(self.sources.get(t, []))}

    def test_s08a_every_committed_component_build_is_replaced_by_the_deploy(self):
        count = 0
        for index, layer in enumerate(self.layers(S.TARGETS)):
            files = {t: self.blob(*source) for t, source in layer.items()}
            count += len(files)
            g = S.game(self.base / f"layer{index}", files)
            with self.subTest(layer=index, files=sorted(files)):
                self.assertEqual(S.try_deploy(g, legacy=True), "deployed")
                self.assertEqual([t for t in S.TARGETS if S.fsha(g / t) != S.sha(S.OFFICIAL[t])], [])
        self.assertEqual(count, sum(len(self.sources.get(t, [])) for t in S.TARGETS))
        self.assertGreaterEqual(count, 40)

    def test_s08b_every_committed_component_build_is_removed_by_manual_and_automatic_cleanup(self):
        targets = [t for t in self.sources if t != "dwmapi.dll"]
        self.assertIn("NTE_Capture.dll", targets)
        count = 0
        for index, layer in enumerate(self.layers(targets)):
            files = {t: self.blob(*source) for t, source in layer.items()}
            count += len(files)
            with self.subTest(layer=index, files=sorted(files)):
                g = S.game(self.base / f"manual{index}", files)
                r = npd.cleanup_manual_native_plugin(application_root=S.APP, game_executable_path=g / "HTGame.exe",
                                                     managed_files={}, game_running=S.idle)
                self.assertEqual((r.status, S.present(g, files)), ("cleaned", []), r.detail)
                g = S.game(self.base / f"auto{index}", files)
                r = npd.cleanup_native_plugin(game_executable_path=g / "HTGame.exe", game_running=S.idle,
                                              managed_files={t: "0" * 64 for t in files}, application_root=S.APP)
                self.assertEqual((r.status, S.present(g, files)), ("cleaned", []), r.detail)
        self.assertEqual(count, sum(len(self.sources[t]) for t in targets))
        self.assertGreaterEqual(count, 50)

    def test_s08c_every_committed_legacy_loader_is_removed(self):
        proxies = self.sources["dwmapi.dll"]
        self.assertEqual(len(proxies), len(S.table.PROXY_SHA256))
        for digest, spec in proxies:
            data = self.blob(digest, spec)
            with self.subTest(proxy=digest[:12]):
                g = S.game(self.base / f"remove{digest[:8]}", {"dwmapi.dll": data})
                lgp.remove_legacy_game_proxy(game_directory=g, require_idle=lambda: None)
                self.assertFalse((g / "dwmapi.dll").exists())
                g = S.game(self.base / f"managed{digest[:8]}", {"dwmapi.dll": data})
                r = mpc.cleanup_managed_plugin(game_executable_path=g / "HTGame.exe", mod_workspace_path=None,
                                               game_running=S.idle, cleanup_legacy_proxy=True)
                self.assertEqual((r.status, (g / "dwmapi.dll").exists()), ("cleaned", False), r.detail)


class _NoHost:
    def call(self, *_args, **_kwargs):
        raise AssertionError("the host must not be contacted")

    change = call


class _CalcHost:
    """A resident calc host: it loads publisher-signed plugins only, so it reports the shipped images."""

    def __init__(self, directory):
        self.directory, self.changes = directory, []

    def call(self, name, *args):
        if name == "describe":
            return {"mode": "calc", "pluginPolicy": "calc-publisher-rsa3072-sha256-v1"}
        if name == "status":
            return {"runtimeDirectory": str(self.directory)}
        if name == "list":
            return [{"file": rel.split("/", 1)[1], "state": "loaded", "sha256": S.sha(S.OFFICIAL[rel])}
                    for rel in S.PLUGINS if rel.endswith(".dll")]
        raise AssertionError(name)

    def change(self, action, plugin):
        self.changes.append((action, plugin))


class TestS09HotUpdate(AdvCase):
    def test_s09_hot_update_with_a_foreign_host_changes_nothing(self):
        files = {rel: S.OFFICIAL[rel] for rel in S.PLUGINS} | {HOST: S.FOREIGN_D3D12}
        g = S.game(self.base, files)
        result = npd.update_native_plugins(application_root=S.APP, directory=g, game_pid=0,
                                           operation_guard=S.allow, client=_NoHost())
        self.assertEqual(result.state, "restart_required")
        self.assertEqual([rel for rel, data in files.items() if S.fsha(g / rel) != S.sha(data)], [])

    def test_s09b_hot_update_with_a_foreign_plugin_on_disk_changes_nothing(self):
        files = dict(S.OFFICIAL) | {TRAIN_DLL: S.FOREIGN_PLUGIN}
        g = S.game(self.base, files)
        host = _CalcHost(g.resolve())
        with self.assertRaises(S.npd.NativeHostError):
            npd.update_native_plugins(application_root=S.APP, directory=g, game_pid=0,
                                      operation_guard=S.allow, client=host)
        self.assertEqual(host.changes, [])
        self.assertEqual([rel for rel, data in files.items() if S.fsha(g / rel) != S.sha(data)], [])


class TestS10LoaderStart(AdvCase):
    def start(self, files):
        g = S.game(self.base, files, client_layout=True)
        workspace = self.base / "config" / "native-loader"
        service = S.loader_service(workspace)
        result = service.start_loader(game_executable_path=g / "HTGame.exe", writable_workspace_path=workspace,
                                      cleanup_legacy_proxy=True)
        return g, workspace, result

    def test_s10_manual_loader_start_keeps_a_foreign_dwmapi_and_the_reshade_host(self):
        g, workspace, result = self.start({"dwmapi.dll": S.FOREIGN_PROXY, HOST: S.FOREIGN_D3D12})
        self.assertEqual(result.runtime.phase, "running")
        self.assertEqual(S.fsha(g / "dwmapi.dll"), S.sha(S.FOREIGN_PROXY))
        self.assertEqual(S.fsha(g / HOST), S.sha(S.FOREIGN_D3D12))
        self.assertEqual([rel for rel in S.TARGETS if S.fsha(workspace / rel) != S.sha(S.OFFICIAL[rel])], [])
        self.assertEqual(guard.take_kept_note(), "\n\n" + guard.kept_line(["dwmapi.dll"]))

    def test_s10b_manual_loader_start_still_removes_the_calculators_old_loader(self):
        g, workspace, result = self.start({"dwmapi.dll": S.PROXY_OLD})
        self.assertFalse((g / "dwmapi.dll").exists())
        self.assertEqual(guard.take_kept_note(), "")


class TestS11Recorded22xLoader(AdvCase):
    def tearDown(self):
        guard._recorded_proxy_sha256.clear()

    def run_cleanup(self, record_hash: bool):
        own_unknown = b"MZ nte-mods-plugin build deployed by calc 2.2.x " + os.urandom(512)
        g = S.game(self.base, {"dwmapi.dll": own_unknown})
        record = {"game_executable": str(g / "HTGame.exe"), "workspace_path": str(self.base / "ws"),
                  "loading_method": "native-capture",
                  "deployed_sha256": S.sha(own_unknown) if record_hash else "not-a-hash"}
        rt, policy = S.runtime(self.base, g, record, pending=True)
        rt.cleanup(running=False, allow_unrecorded_legacy_workspace=True)
        return g, policy, rt

    def test_s11_a_22x_record_names_its_own_dwmapi_which_is_then_removed(self):
        g, policy, rt = self.run_cleanup(True)
        self.assertFalse((g / "dwmapi.dll").exists(), rt.cleanup_detail)
        self.assertFalse(policy.settings.pending_cleanup)

    def test_s11b_without_that_record_an_unknown_dwmapi_is_kept(self):
        g, policy, rt = self.run_cleanup(False)
        self.assertTrue((g / "dwmapi.dll").exists())
        self.assertIn("dwmapi.dll", rt.cleanup_detail)


class TestS14DwmapiSwapAfterProof(AdvCase):
    def test_s14_a_foreign_dwmapi_swapped_in_after_the_ownership_proof_is_not_deleted(self):
        g = S.game(self.base, {"dwmapi.dll": S.PROXY_BIN})
        calls = []

        def require_idle():
            calls.append(1)
            if len(calls) == 2:  # after present() and the identity snapshot proved it is the calculator's loader
                (g / "dwmapi.dll").write_bytes(S.FOREIGN_PROXY)

        with self.assertRaises(OSError):
            lgp.remove_legacy_game_proxy(game_directory=g, require_idle=require_idle)
        self.assertEqual(S.fsha(g / "dwmapi.dll"), S.sha(S.FOREIGN_PROXY))


class TestS15TrainingRace(AdvCase):
    def test_s15_foreign_training_dll_injected_mid_deploy_is_kept_and_written_files_roll_back(self):
        g = S.game(self.base, {})
        original = npd._replace_file

        def racing_replace(source, target, digest, require_idle, **kwargs):
            if target.name == "NTE_PluginTraining.dll":
                target.write_bytes(S.FOREIGN_PLUGIN)
            return original(source, target, digest, require_idle, **kwargs)

        npd._replace_file = racing_replace
        try:
            result = S.try_deploy(g, legacy=True)
        finally:
            npd._replace_file = original
        self.assertTrue(result.startswith("refused"), result)
        self.assertEqual(S.fsha(g / TRAIN_DLL), S.sha(S.FOREIGN_PLUGIN))
        self.assertEqual(S.present(g, [t for t in S.TARGETS if t != TRAIN_DLL]), [])
        self.assertEqual(S.leftovers(g), [])


class TestS16NonAsciiGamePath(AdvCase):
    def test_s16_the_guard_works_in_a_folder_with_korean_and_chinese_characters(self):
        g = S.game(self.base / "게임 폴더 异环", {HOST: S.FOREIGN_D3D12})
        self.assertTrue(S.try_deploy(g, legacy=True).startswith("refused ForeignGameFileError"))
        r = npd.cleanup_manual_native_plugin(application_root=S.APP, game_executable_path=g / "HTGame.exe",
                                             managed_files={}, game_running=S.idle)
        self.assertEqual(r.status, "cleaned")
        self.assertEqual(S.fsha(g / HOST), S.sha(S.FOREIGN_D3D12))


class TestZSideEffects(unittest.TestCase):
    def test_z1_s12_nothing_outside_the_temporary_folder_was_written(self):
        self.assertEqual(S.AUDIT.outside_writes(), [])

    def test_z2_s13_registry_only_reached_through_the_fakes(self):
        self.assertEqual(S.AUDIT.registry, [])
        self.assertTrue(set(S.REGISTRY_FAKE_CALLS) <= {"snapshot", "cleanup"})

    def test_z3_only_read_only_git_and_temp_icacls_processes_and_no_component_dll_load(self):
        self.assertEqual(S.AUDIT.component_dll_loads(), [])
        self.assertTrue(S.AUDIT.processes, "the audit hook saw no process at all")
        for args in S.AUDIT.processes:
            name = pathlib.Path(args[0]).name.casefold() if args else ""
            if name in {"git", "git.exe"}:
                self.assertEqual(args[3:5], ["cat-file", "blob"], "git may only read blobs")
            else:
                self.assertIn(name, {"icacls", "icacls.exe"}, "unexpected child process")
                self.assertTrue(S.AUDIT.inside(args[1]), "icacls outside the temp folder")


if __name__ == "__main__":
    unittest.main()
