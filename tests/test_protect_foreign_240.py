"""KO overlay game-folder guard on 2.4.0 - port of the 33 scenarios of the 2.3.1 kit (test_protect_foreign_231)
plus Training, the _internal/native-capture payload layout and a stale 2.3.x payload left in the game folder.

Temp folders only (see protection_support_240).  Run from overlay-240 with the test interpreter:
    python -B -m unittest discover -s tests -p "test_protect_foreign_240.py" -v
"""
from __future__ import annotations

import ast
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import protection_support_240 as S  # noqa: E402

npd, lgp, mpc, cug, guard = S.npd, S.lgp, S.mpc, S.cug, S.guard
V3 = S.BUNDLE.layout
HOST = "d3d12.dll"
HUD = "plugins/NTE_PluginHUD.dll"
COMBAT = "plugins/NTE_PluginCombat.dll"
USER_SIG = "plugins/NTE_PluginUser.dll.sig"
TRAIN_DLL, TRAIN_SIG = S.TRAINING
AUTO_PREFIX = "自动原生组件部署失败："
AUTO_SUFFIX = "；已停止自动重试，请核查原因后点击“检测并处理”重试。"
CLEANED_RECORDED = "已按固定文件名清理本程序记录的原生组件。"
CLEANED_MANUAL = "已按固定文件名清理游戏目录原生组件。"
_ROOT = None


def setUpModule():
    global _ROOT
    _ROOT = S.scratch_root("nte-protect240-")
    S.AUDIT.start(pathlib.Path(_ROOT.name))


def tearDownModule():
    S.AUDIT.stop()
    _ROOT.cleanup()


class GuardCase(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.base = pathlib.Path(_ROOT.name) / f"{type(self).__name__[:12]}-{self._testMethodName[5:40]}"
        self.base.mkdir(parents=True)
        guard.reset_kept()

    def assertForeignHost(self, directory, data=S.FOREIGN_D3D12):
        self.assertEqual(S.fsha(directory / HOST), S.sha(data), "the foreign d3d12.dll was changed")

    def assertOfficial(self, directory, relatives=S.TARGETS):
        wrong = [rel for rel in relatives if S.fsha(directory / rel) != S.sha(S.OFFICIAL[rel])]
        self.assertEqual(wrong, [], "not the shipped 2.4.0 bytes")

    def refused(self, directory, **kwargs) -> npd.ForeignGameFileError:
        with self.assertRaises(npd.ForeignGameFileError) as caught:
            S.deploy(directory, **kwargs)
        return caught.exception

    def record(self, directory, managed, **extra) -> dict:
        return {"game_executable": str(directory / "HTGame.exe"), "deployment_layout": V3,
                "managed_files": dict(managed), "loading_method": "native-capture", **extra}


# ------------------------------------------------------------------ 1 ReShade present before the first deploy
class Test1ForeignHostBeforeFirstDeploy(GuardCase):
    def test_1a_manual_deploy_refuses_to_overwrite_reshade(self):
        g = S.game(self.base, {HOST: S.FOREIGN_D3D12})
        error = self.refused(g, legacy=True)
        self.assertForeignHost(g)
        self.assertFalse((g / "plugins").exists(), "nothing may be written before the refusal")
        self.assertIn(HOST, str(error))
        self.assertEqual(error.files, (HOST,))
        self.assertEqual(S.leftovers(g), [])

    def test_1b_ui_shows_the_foreign_file_message_not_the_generic_hint(self):
        ui = S.ui
        g = S.game(self.base, {HOST: S.FOREIGN_D3D12})
        error = self.refused(g, legacy=True)
        self.assertEqual(ui._deployment_error_hint(error), str(error))
        generic = S.env.EquipmentPluginDeploymentError("组件目标位置不是普通文件。")
        self.assertNotEqual(ui._deployment_error_hint(generic), str(generic))
        # line 1 is the new refusal text, line 2 an existing catalog line (translated by the ko-KR pack)
        first, second = str(error).split("\n")
        self.assertEqual(first, guard.TEXT_DEPLOY_REFUSED[1].format(files=HOST))
        self.assertEqual(second, S.catalog_messages()[guard.TEXT_LOADER_HINT[0]])

    def test_1c_automatic_deploy_with_expected_files_refuses(self):
        g = S.game(self.base, {HOST: S.FOREIGN_D3D12})
        self.refused(g, expected=S.observed(g))
        self.assertForeignHost(g)

    def test_1d_runtime_auto_deploy_stops_with_the_message_and_keeps_reshade(self):
        g = S.game(self.base, {HOST: S.FOREIGN_D3D12})
        rt, policy = S.runtime(self.base, g, {"loading_method": "native-capture"})
        rt._inspect_component_files(path_valid=True, running=False)
        rt._automatic_native_deploy(False)
        self.assertForeignHost(g)
        self.assertIn(HOST, rt._auto_error)
        self.assertTrue((self.base / "config" / "component_deployment_failure.json").is_file())
        # every line is a whole display line: prefix, refusal, Loader hint, suffix (all but the refusal in the catalog)
        lines = rt._auto_error.split("\n")
        self.assertEqual(lines, [AUTO_PREFIX, guard.TEXT_DEPLOY_REFUSED[1].format(files=HOST),
                                 guard.TEXT_LOADER_HINT[1], AUTO_SUFFIX])
        catalog = set(S.catalog_messages().values())
        self.assertTrue({lines[0], lines[2], lines[3]} <= catalog)


# ------------------------------------------------------------------ 2 ReShade appears after a deploy
class Test2ForeignHostAfterDeploy(GuardCase):
    def test_2a_deploy_into_an_empty_game_folder_writes_the_11_official_files(self):
        g = S.game(self.base, {})
        deployed = S.deploy(g, legacy=True)
        self.assertOfficial(g)
        self.assertEqual(set(deployed.managed_files), set(S.TARGETS))
        self.assertEqual(deployed.deployment_layout, V3)

    def test_2b_automatic_redeploy_refuses_to_overwrite_the_new_reshade(self):
        g = S.game(self.base, {})
        S.deploy(g, legacy=True)
        (g / HOST).write_bytes(S.FOREIGN_D3D12)
        self.refused(g, expected=S.observed(g))
        self.assertForeignHost(g)
        self.assertOfficial(g, S.PLUGINS)

    def test_2c_automatic_cleanup_keeps_reshade_removes_the_plugins_and_completes(self):
        g = S.game(self.base, {})
        managed = S.deploy(g, legacy=True).managed_files
        (g / HOST).write_bytes(S.FOREIGN_D3D12)
        rt, policy = S.runtime(self.base, g, self.record(g, managed), pending=True)
        rt.cleanup(running=False)
        self.assertForeignHost(g)
        self.assertEqual(S.present(g, S.PLUGINS), [])
        self.assertFalse(policy.settings.pending_cleanup)
        self.assertEqual(rt.cleanup_detail.split("\n"), [CLEANED_RECORDED, guard.kept_line([HOST])])


# ------------------------------------------------------------------ 3 automatic redeploy / upgrade from 2.3.0
class Test3UpgradeFrom230(GuardCase):
    def test_3a_automatic_deploy_upgrades_the_230_host_declared_predecessor(self):
        g = S.game(self.base, {HOST: S.D3D12_230, "NTE_Capture.dll": S.CAPTURE_230})
        S.deploy(g, expected=S.observed(g))
        self.assertOfficial(g)

    def test_3b_nte_capture_is_left_as_upstream_leaves_it(self):
        g = S.game(self.base, {HOST: S.D3D12_230, "NTE_Capture.dll": S.CAPTURE_230})
        S.deploy(g, expected=S.observed(g))
        self.assertEqual(S.fsha(g / "NTE_Capture.dll"), S.sha(S.CAPTURE_230))

    def test_3c_redeploy_over_the_current_files(self):
        g = S.game(self.base, dict(S.OFFICIAL))
        S.deploy(g, expected=S.observed(g))
        self.assertOfficial(g)

    def test_3d_runtime_auto_deploy_over_the_230_host_records_ownership(self):
        g = S.game(self.base, {HOST: S.D3D12_230})
        rt, policy = S.runtime(self.base, g, {"loading_method": "native-capture"})
        rt._inspect_component_files(path_valid=True, running=False)
        rt._automatic_native_deploy(False)
        self.assertEqual(rt._auto_error, "")
        self.assertEqual(set(policy.deployment_record.get("managed_files", {})), set(S.TARGETS))
        self.assertOfficial(g)


# ------------------------------------------------------------------ 4 manual deploy with a legacy loader
class Test4LegacyProxyOnDeploy(GuardCase):
    def test_4a_manual_deploy_keeps_a_foreign_dwmapi_and_still_deploys(self):
        g = S.game(self.base, {HOST: S.D3D12_230, "dwmapi.dll": S.FOREIGN_PROXY})
        S.deploy(g, legacy=True)
        note = guard.take_kept_note()
        self.assertEqual(S.fsha(g / "dwmapi.dll"), S.sha(S.FOREIGN_PROXY))
        self.assertOfficial(g)
        self.assertEqual(note, "\n\n" + guard.kept_line(["dwmapi.dll"]))
        self.assertEqual(guard.take_kept_note(), "", "the note is shown once")

    def test_4b_manual_deploy_still_removes_the_calculators_old_dwmapi(self):
        g = S.game(self.base, {"dwmapi.dll": S.PROXY_BIN})
        S.deploy(g, legacy=True)
        self.assertFalse((g / "dwmapi.dll").exists())
        self.assertEqual(guard.take_kept_note(), "")


# ------------------------------------------------------------------ 5 manual cleanup
class Test5ManualCleanup(GuardCase):
    def files(self):
        files = dict(S.OFFICIAL)
        files.update({HOST: S.FOREIGN_D3D12, "NTE_Capture.dll": S.CAPTURE_230, HUD: S.FOREIGN_PLUGIN})
        return files

    def test_5a_manual_cleanup_keeps_reshade_and_a_foreign_plugin_removes_every_official_file(self):
        g = S.game(self.base, self.files())
        r = npd.cleanup_manual_native_plugin(application_root=S.APP, game_executable_path=g / "HTGame.exe",
                                             managed_files={}, game_running=S.idle)
        self.assertEqual(r.status, "cleaned")
        self.assertForeignHost(g)
        self.assertEqual(S.fsha(g / HUD), S.sha(S.FOREIGN_PLUGIN))
        self.assertEqual(S.present(g, [*S.PLUGINS, "NTE_Capture.dll"]), [HUD])
        self.assertEqual(r.detail.split("\n")[0], CLEANED_MANUAL)
        self.assertIn(HOST, r.detail.split("\n")[1])
        self.assertIn(HUD, r.detail.split("\n")[1])

    def test_5b_runtime_manual_cleanup_completes_and_reports_the_kept_files(self):
        g = S.game(self.base, self.files())
        rt, policy = S.runtime(self.base, g, self.record(g, {}), pending=True)
        rt.cleanup(running=False, allow_unrecorded_legacy_workspace=True)
        self.assertFalse(policy.settings.pending_cleanup)
        self.assertForeignHost(g)
        self.assertFalse((g / "NTE_Capture.dll").exists())
        self.assertIn(HOST, rt.cleanup_detail)
        self.assertIn(HUD, rt.cleanup_detail)


# ------------------------------------------------------------------ 6 automatic cleanup
class Test6AutomaticCleanup(GuardCase):
    def run_case(self, application_root):
        files = dict(S.OFFICIAL)
        files.update({HOST: S.FOREIGN_D3D12, "NTE_Capture.dll": S.CAPTURE_230})
        record = {rel: S.sha(S.OFFICIAL[rel]) for rel in S.TARGETS} | {"NTE_Capture.dll": S.sha(S.CAPTURE_230)}
        g = S.game(self.base, files)
        r = npd.cleanup_native_plugin(game_executable_path=g / "HTGame.exe", managed_files=record,
                                      game_running=S.idle, application_root=application_root)
        self.assertEqual(r.status, "cleaned", r.detail)
        self.assertForeignHost(g)
        self.assertEqual(S.present(g, [*S.PLUGINS, "NTE_Capture.dll"]), [])
        self.assertEqual(r.detail.split("\n"), [CLEANED_RECORDED, guard.kept_line([HOST])])

    def test_6a_automatic_cleanup_with_bundle_keeps_reshade_removes_recorded_official_files(self):
        self.run_case(S.APP)

    def test_6a2_automatic_cleanup_with_record_and_embedded_table_only(self):
        self.run_case(None)

    def test_6b_automatic_cleanup_removes_an_older_official_host_that_differs_from_the_record(self):
        g = S.game(self.base, {HOST: S.D3D12_230})
        r = npd.cleanup_native_plugin(game_executable_path=g / "HTGame.exe",
                                      managed_files={HOST: S.sha(S.OFFICIAL[HOST])}, game_running=S.idle)
        self.assertEqual((r.status, r.detail), ("cleaned", CLEANED_RECORDED))
        self.assertFalse((g / HOST).exists())


# ------------------------------------------------------------------ 7 legacy loader dwmapi.dll
class Test7LegacyProxy(GuardCase):
    def test_7a_a_foreign_dwmapi_is_not_a_leftover_proxy(self):
        g = S.game(self.base, {"dwmapi.dll": S.FOREIGN_PROXY})
        self.assertIs(lgp.legacy_game_proxy_present(g), False)

    def test_7b_remove_legacy_game_proxy_keeps_it_and_leaves_a_note(self):
        g = S.game(self.base, {"dwmapi.dll": S.FOREIGN_PROXY})
        lgp.remove_legacy_game_proxy(game_directory=g, require_idle=lambda: None)
        self.assertEqual(S.fsha(g / "dwmapi.dll"), S.sha(S.FOREIGN_PROXY))
        self.assertIn("dwmapi.dll", guard.take_kept_note())

    def test_7c_managed_cleanup_keeps_the_foreign_dwmapi_and_completes(self):
        g = S.game(self.base, {"dwmapi.dll": S.FOREIGN_PROXY})
        r = mpc.cleanup_managed_plugin(game_executable_path=g / "HTGame.exe", mod_workspace_path=None,
                                       game_running=S.idle, cleanup_legacy_proxy=True)
        self.assertEqual(r.status, "cleaned", r.detail)
        self.assertEqual(S.fsha(g / "dwmapi.dll"), S.sha(S.FOREIGN_PROXY))
        first, second = r.detail.split("\n")
        self.assertEqual(first, S.catalog_messages()[
            "auto.integrations.components.legacy_cleanup.cleanup_managed_plugin.t75ff87b6"])
        self.assertEqual(second, guard.kept_line(["dwmapi.dll"]))

    def test_7d_the_calculators_old_proxies_are_detected_and_removed(self):
        for name, data in (("proxy_old", S.PROXY_OLD), ("proxy_bin", S.PROXY_BIN)):
            with self.subTest(name):
                g = S.game(self.base / name, {"dwmapi.dll": data})
                self.assertIs(lgp.legacy_game_proxy_present(g), True)
                r = mpc.cleanup_managed_plugin(game_executable_path=g / "HTGame.exe", mod_workspace_path=None,
                                               game_running=S.idle, cleanup_legacy_proxy=True)
                self.assertEqual(r.status, "cleaned", r.detail)
                self.assertFalse((g / "dwmapi.dll").exists())

    def test_7e_a_dwmapi_directory_stays_an_upstream_conflict(self):
        g = S.game(self.base, {})
        (g / "dwmapi.dll").mkdir()
        self.assertIs(lgp.legacy_game_proxy_present(g), True)
        r = mpc.cleanup_managed_plugin(game_executable_path=g / "HTGame.exe", mod_workspace_path=None,
                                       game_running=S.idle, cleanup_legacy_proxy=True)
        self.assertEqual(r.status, "conflict")
        self.assertTrue((g / "dwmapi.dll").is_dir())

    def test_7f_runtime_22x_record_cleanup_keeps_the_foreign_dwmapi_and_says_so(self):
        g = S.game(self.base, {"dwmapi.dll": S.FOREIGN_PROXY})
        rt, policy = S.runtime(self.base, g, {"game_executable": str(g / "HTGame.exe"), "deployed_sha256": "old",
                                              "loading_method": "native-capture"}, pending=True)
        rt.cleanup(running=False, allow_unrecorded_legacy_workspace=True)
        self.assertFalse(policy.settings.pending_cleanup)
        self.assertEqual(S.fsha(g / "dwmapi.dll"), S.sha(S.FOREIGN_PROXY))
        self.assertEqual(rt.cleanup_detail.split("\n"), [
            S.catalog_messages()["auto.services.work_modes.runtime.cleanup_components.t50479ded"],
            guard.kept_line(["dwmapi.dll"])])


# ------------------------------------------------------------------ 8 plugin file collisions
class Test8PluginCollisions(GuardCase):
    def test_8a_deploy_refuses_a_foreign_file_at_a_plugin_path(self):
        g = S.game(self.base, {USER_SIG: S.FOREIGN_PLUGIN})
        error = self.refused(g, legacy=True)
        self.assertIn(USER_SIG, str(error))
        self.assertFalse((g / HOST).exists())
        self.assertEqual(S.fsha(g / USER_SIG), S.sha(S.FOREIGN_PLUGIN))

    def test_8b_automatic_cleanup_keeps_a_foreign_plugin_removes_the_rest(self):
        g = S.game(self.base, {})
        managed = S.deploy(g).managed_files
        (g / COMBAT).write_bytes(S.FOREIGN_PLUGIN)
        r = npd.cleanup_native_plugin(game_executable_path=g / "HTGame.exe", managed_files=managed,
                                      game_running=S.idle, application_root=S.APP)
        self.assertEqual(r.status, "cleaned")
        self.assertEqual(S.fsha(g / COMBAT), S.sha(S.FOREIGN_PLUGIN))
        self.assertEqual(S.present(g, S.TARGETS), [COMBAT])
        self.assertIn(COMBAT, r.detail)


# ------------------------------------------------------------------ 9 known files are cleaned exactly as upstream
class Test9KnownFilesLikeUpstream(GuardCase):
    def test_9a_manual_cleanup_of_only_official_files_removes_all_with_the_upstream_message(self):
        g = S.game(self.base, dict(S.OFFICIAL) | {"NTE_Capture.dll": S.CAPTURE_230})
        r = npd.cleanup_manual_native_plugin(application_root=S.APP, game_executable_path=g / "HTGame.exe",
                                             managed_files={}, game_running=S.idle)
        self.assertEqual((r.status, r.detail), ("cleaned", CLEANED_MANUAL))
        self.assertEqual(S.present(g, [*S.TARGETS, "NTE_Capture.dll"]), [])

    def test_9b_automatic_cleanup_of_recorded_official_files_removes_all_with_the_upstream_message(self):
        g = S.game(self.base, {})
        managed = S.deploy(g).managed_files
        r = npd.cleanup_native_plugin(game_executable_path=g / "HTGame.exe", managed_files=managed,
                                      game_running=S.idle)
        self.assertEqual((r.status, r.detail), ("cleaned", CLEANED_RECORDED))
        self.assertEqual(S.present(g, S.TARGETS), [])


# ------------------------------------------------------------------ 10 the Loader's own workspace keeps upstream semantics
class Test10LoaderWorkspace(GuardCase):
    def test_10a_loader_workspace_deploy_is_not_guarded(self):
        workspace = self.base / "native-loader"
        workspace.mkdir()
        (workspace / HOST).write_bytes(S.FOREIGN_PLUGIN)
        npd.deploy_native_component_files(application_root=S.APP, directory_path=workspace,
                                          operation_guard=S.allow, game_running=S.idle)
        self.assertOfficial(workspace)

    def test_10b_loader_workspace_cleanup_is_not_guarded(self):
        workspace = self.base / "native-loader"
        workspace.mkdir()
        (workspace / HOST).write_bytes(S.FOREIGN_PLUGIN)
        r = npd.cleanup_native_component_files(directory_path=workspace, managed_files={HOST: "x" * 64},
                                               game_running=S.idle)
        self.assertEqual(r.status, "cleaned")
        self.assertFalse((workspace / HOST).exists())


# ------------------------------------------------------------------ T NTE_PluginTraining (new in 2.4.0)
class TestTTrainingPlugin(GuardCase):
    def test_t1_deploy_writes_the_training_pair_from_the_bundle(self):
        g = S.game(self.base, {})
        deployed = S.deploy(g, legacy=True)
        self.assertOfficial(g, S.TRAINING)
        self.assertTrue({TRAIN_DLL, TRAIN_SIG} <= set(deployed.managed_files))
        self.assertTrue(S.BUNDLE.roles["training_plugin"].startswith("native-capture/plugins/"))

    def test_t2_a_foreign_training_dll_stops_the_deploy_before_any_write(self):
        g = S.game(self.base, {TRAIN_DLL: S.FOREIGN_PLUGIN})
        error = self.refused(g, legacy=True)
        self.assertEqual(error.files, (TRAIN_DLL,))
        self.assertEqual(S.present(g, [t for t in S.TARGETS if t != TRAIN_DLL]), [])
        self.assertEqual(S.fsha(g / TRAIN_DLL), S.sha(S.FOREIGN_PLUGIN))

    def test_t3_a_foreign_training_signature_stops_the_deploy(self):
        g = S.game(self.base, {**S.OFFICIAL, TRAIN_SIG: S.FOREIGN_PLUGIN})
        error = self.refused(g, expected=S.observed(g))
        self.assertEqual(error.files, (TRAIN_SIG,))
        self.assertEqual(S.fsha(g / TRAIN_SIG), S.sha(S.FOREIGN_PLUGIN))

    def test_t4_manual_cleanup_keeps_a_foreign_training_dll(self):
        g = S.game(self.base, {**S.OFFICIAL, TRAIN_DLL: S.FOREIGN_PLUGIN})
        r = npd.cleanup_manual_native_plugin(application_root=S.APP, game_executable_path=g / "HTGame.exe",
                                             managed_files={}, game_running=S.idle)
        self.assertEqual(r.status, "cleaned")
        self.assertEqual(S.present(g, S.TARGETS), [TRAIN_DLL])
        self.assertIn(TRAIN_DLL, r.detail)

    def test_t5_automatic_cleanup_keeps_a_foreign_dll_that_replaced_the_recorded_training(self):
        g = S.game(self.base, {})
        managed = S.deploy(g).managed_files
        (g / TRAIN_DLL).write_bytes(S.FOREIGN_PLUGIN)
        rt, policy = S.runtime(self.base, g, self.record(g, managed), pending=True)
        rt.cleanup(running=False)
        self.assertFalse(policy.settings.pending_cleanup)
        self.assertEqual(S.present(g, S.TARGETS), [TRAIN_DLL])
        self.assertEqual(rt.cleanup_detail.split("\n")[-1], guard.kept_line([TRAIN_DLL]))

    def test_t6_an_older_official_training_build_is_replaced_and_cleaned_like_upstream(self):
        g = S.game(self.base / "deploy", dict(S.TRAINING_OLD))
        S.deploy(g, legacy=True)
        self.assertOfficial(g)
        g = S.game(self.base / "cleanup", dict(S.TRAINING_OLD))
        r = npd.cleanup_manual_native_plugin(application_root=S.APP, game_executable_path=g / "HTGame.exe",
                                             managed_files={}, game_running=S.idle)
        self.assertEqual((r.status, r.detail), ("cleaned", CLEANED_MANUAL))
        self.assertEqual(S.present(g, S.TRAINING), [])

    def test_t7_upgrade_guide_names_a_foreign_training_dll_instead_of_offering_cleanup_again(self):
        g = S.game(self.base, {**S.OFFICIAL, TRAIN_DLL: S.FOREIGN_PLUGIN})
        evidence = cug.inspect_upgrade_evidence(application_root=S.APP, game_path=str(g / "HTGame.exe"),
                                                deployment={"loading_method": "native-capture"}, loader=None)
        self.assertEqual(evidence.kind, "foreign")
        self.assertFalse(evidence.requires_attention)
        self.assertEqual(evidence.reason, guard.TEXT_UPGRADE_FOREIGN[1].format(files=TRAIN_DLL))
        self.assertEqual(evidence.detail, guard.TEXT_LOADER_HINT[1])


# ------------------------------------------------------------------ N payload under _internal/native-capture, the table
class TestNNativeCaptureLayout(GuardCase):
    def test_n1_bundle_roles_under_native_capture_map_to_game_folder_paths(self):
        known = guard.known_component_hashes(S.APP)
        for role, relative in S.BUNDLE.deployment_paths.items():
            source = S.BUNDLE.roles[role]
            self.assertTrue(source.startswith("native-capture/"), source)
            self.assertIn(S.BUNDLE.files[source], known[relative])
        self.assertFalse([key for key in known if key.startswith("native-capture/")])

    def test_n2_the_generated_table_lists_the_shipped_files_and_every_declared_predecessor(self):
        for relative in S.TARGETS:
            self.assertIn(S.sha(S.OFFICIAL[relative]), S.table.COMPONENT_SHA256[relative], relative)
        for relative, hashes in S.BUNDLE.upgrade_from.items():
            self.assertTrue(set(hashes) <= S.table.COMPONENT_SHA256[relative], relative)
        everything = set().union(*S.table.COMPONENT_SHA256.values(), S.table.PROXY_SHA256)
        self.assertEqual(everything, set(S.table.PROVENANCE))
        self.assertTrue(S.table.VERSION.startswith("2.4.0"))
        stale = {rel: S.sha(data) for rel, data in S.STALE_231.items()}
        self.assertFalse([rel for rel, digest in stale.items() if digest not in S.table.COMPONENT_SHA256[rel]])

    def test_n3_the_ko_231_table_is_a_subset_of_the_240_table(self):
        source = S.KO231_SOURCE / "services" / "native_plugin_deployment.py"
        if not source.is_file():
            self.skipTest("KO 2.3.1 source not available")
        sys.path.insert(0, str(S.OVERLAY / "tools"))
        try:
            import collect_component_hashes_240 as collector
        finally:
            sys.path.remove(str(S.OVERLAY / "tools"))
        old = collector.ko231_tables(S.KO231_SOURCE)
        for relative, hashes in old.items():
            mine = S.table.PROXY_SHA256 if relative == "dwmapi.dll" else S.table.COMPONENT_SHA256[relative]
            self.assertTrue(hashes <= mine, relative)

    def test_n4_deploy_writes_only_the_game_folder_layout(self):
        g = S.game(self.base, {})
        S.deploy(g, legacy=True)
        written = sorted(p.relative_to(g).as_posix() for p in g.rglob("*") if p.is_file())
        self.assertEqual(written, sorted([*S.TARGETS, "HTGame.exe"]))

    def test_n5_new_overlay_modules_import_only_the_standard_library_at_import_time(self):
        for name in ("game_folder_guard.py", "known_component_hashes.py"):
            tree = ast.parse((S.OVERLAY / "src" / "integrations" / "components" / name).read_text(encoding="utf-8"))
            top = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))]
            modules = {alias.name.split(".")[0] for node in top for alias in getattr(node, "names", [])
                       if isinstance(node, ast.Import)} | {node.module.split(".")[0] for node in top
                                                           if isinstance(node, ast.ImportFrom) and node.module}
            self.assertTrue(modules <= {"__future__", "hashlib", "pathlib", "re", "stat", "threading", "typing"},
                            (name, modules))

    def test_n6_reused_catalog_lines_have_korean_translations(self):
        try:
            korean = S.catalog_messages("ko-KR")
        except OSError:
            self.skipTest("ko-KR pack not available")
        for key in (guard.TEXT_LOADER_HINT[0],
                    "auto.integrations.components.legacy_cleanup.cleanup_managed_plugin.t75ff87b6",
                    "auto.integrations.components.native_files.cleanup_native_component_files.tc48175da",
                    "auto.services.work_modes.runtime.automatic_native_deploy.td258b946",
                    "auto.services.work_modes.runtime.block_automatic_deployment.tc06c521d"):
            self.assertTrue(korean.get(key, "").strip(), key)

    def test_n7_once_the_new_texts_are_registered_every_guard_message_projects_to_korean(self):
        import json
        import re
        from src.domain.localization.catalog import make_catalog
        import src.ui.common.display_projection as projection
        report = json.loads((S.OVERLAY / "reports" / "protection_new_texts.json").read_text(encoding="utf-8"))
        new = {item["key"]: item for item in report["new_texts"]}
        for key, zh in (guard.TEXT_DEPLOY_REFUSED, guard.TEXT_KEPT, guard.TEXT_UPGRADE_FOREIGN):
            self.assertEqual(new[key]["zh"], zh, "code and reports/protection_new_texts.json disagree")
        try:
            ko_pack = json.loads((S.WORK / "l10n-240" / "packs" / "ko-KR.json").read_text(encoding="utf-8"))
        except OSError:
            self.skipTest("ko-KR pack not available")
        zh_pack = json.loads((S.APP / "assets" / "locales" / "zh-CN.json").read_text(encoding="utf-8"))
        zh_pack["messages"].update({key: item["zh"] for key, item in new.items()})
        ko_pack["messages"].update({key: item["ko"] for key, item in new.items()})
        base = make_catalog(zh_pack)
        korean = make_catalog(ko_pack, base=base)  # same keys and the same {files} parameter

        def literal_keys():
            keys = {}
            for key, text in sorted(base.messages.items(),
                                    key=lambda row: (not row[0].startswith("common."), len(row[0]), row[0])):
                if text.strip() and not base.parameters[key]:
                    keys.setdefault(base.render(key), key)
            return keys

        saved = projection.bundled_text_catalog, projection.literal_keys
        projection.bundled_text_catalog, projection.literal_keys = (lambda: base), literal_keys
        try:
            projection.set_display_catalog(korean)
            success = korean.render("ui.controllers.deploy_native_plugin_from_settings.qmessagebox_3")
            messages = [
                guard.deploy_refusal([HOST, TRAIN_DLL]),
                AUTO_PREFIX + guard.failure_detail(npd.ForeignGameFileError(guard.deploy_refusal([HOST]))) + AUTO_SUFFIX,
                guard.with_kept(CLEANED_RECORDED, [HOST, TRAIN_DLL]),
                guard.with_kept(CLEANED_MANUAL, [HUD]),
                guard.with_kept("本程序拥有的旧加载登记已清理；非当前组件文件保持原样。", ["dwmapi.dll"]),
                guard.with_kept(S.catalog_messages()["auto.services.work_modes.runtime.cleanup_components.t50479ded"],
                                ["dwmapi.dll"]),
                guard.upgrade_reason([HOST]) + "\n" + guard.loader_hint(),
                success + "\n\n" + guard.kept_line(["dwmapi.dll"]),
            ]
            for message in messages:
                projected = projection.project(message)
                self.assertEqual(len(projected.split("\n")), len(message.split("\n")))
                self.assertIsNone(re.search(r"[一-鿿]", projected), projected)
                self.assertIn(HOST if HOST in message else ("dwmapi.dll" if "dwmapi.dll" in message else HUD), projected)
        finally:
            projection.set_display_catalog(None)
            projection.bundled_text_catalog, projection.literal_keys = saved


# ------------------------------------------------------------------ P a stale 2.3.x payload left in the game folder
class TestPStalePayload(GuardCase):
    def stale_record(self, g, loading_method="native-capture"):
        managed = {rel: S.sha(data) for rel, data in S.STALE_231.items()}
        return self.record(g, managed, loading_method=loading_method)

    def test_p1_runtime_auto_deploy_replaces_a_stale_231_payload_without_a_record(self):
        g = S.game(self.base, dict(S.STALE_231))
        rt, policy = S.runtime(self.base, g, {"loading_method": "native-capture"})
        rt._inspect_component_files(path_valid=True, running=False)
        self.assertFalse(rt._native_deployed.files_compatible)
        rt._automatic_native_deploy(False)
        self.assertEqual(rt._auto_error, "")
        self.assertOfficial(g)
        self.assertEqual(set(policy.deployment_record["managed_files"]), set(S.TARGETS))

    def test_p2_runtime_cleanup_of_a_stale_231_payload_with_its_record_removes_everything(self):
        g = S.game(self.base, dict(S.STALE_231))
        rt, policy = S.runtime(self.base, g, self.stale_record(g), pending=True)
        rt.cleanup(running=False)
        self.assertFalse(policy.settings.pending_cleanup)
        self.assertEqual(S.present(g, S.TARGETS), [])
        self.assertEqual(rt.cleanup_detail, CLEANED_RECORDED)

    def test_p3_reshade_over_a_stale_payload_is_named_alone_and_nothing_is_touched(self):
        g = S.game(self.base, {**S.STALE_231, HOST: S.FOREIGN_D3D12})
        rt, policy = S.runtime(self.base, g, self.stale_record(g))
        rt._inspect_component_files(path_valid=True, running=False)
        rt._automatic_native_deploy(False)
        self.assertEqual(rt._auto_error.split("\n")[1], guard.TEXT_DEPLOY_REFUSED[1].format(files=HOST))
        self.assertForeignHost(g)
        unchanged = [rel for rel, data in S.STALE_231.items() if rel != HOST and S.fsha(g / rel) == S.sha(data)]
        self.assertEqual(len(unchanged), len(S.STALE_231) - 1)
        self.assertEqual(S.present(g, S.TRAINING), [])

    def test_p4_switching_to_the_loader_cleans_the_stale_payload_and_keeps_foreign_files(self):
        g = S.game(self.base, {**S.STALE_231, HOST: S.FOREIGN_D3D12, "dwmapi.dll": S.FOREIGN_PROXY},
                   client_layout=True)
        service = S.loader_service(self.base / "config" / "native-loader")
        rt, policy = S.runtime(self.base, g, self.stale_record(g, loading_method="loader"), loader=service)
        result = rt.start_native_loader()
        self.assertEqual(result.runtime.phase, "running")
        self.assertForeignHost(g)
        self.assertEqual(S.fsha(g / "dwmapi.dll"), S.sha(S.FOREIGN_PROXY))
        self.assertEqual(S.present(g, S.PLUGINS), [])
        self.assertOfficial(self.base / "config" / "native-loader")
        self.assertEqual(policy.deployment_record.get("native_workspace_root"),
                         str((self.base / "config" / "native-loader").resolve()))
        self.assertEqual(guard.take_kept_note(), "\n\n" + guard.kept_line([HOST, "dwmapi.dll"]))

    def test_p5_upgrade_guide_offers_cleanup_for_a_stale_payload_and_names_reshade(self):
        g = S.game(self.base / "stale", dict(S.STALE_231))
        evidence = cug.inspect_upgrade_evidence(application_root=S.APP, game_path=str(g / "HTGame.exe"),
                                                deployment={"loading_method": "native-capture"}, loader=None)
        self.assertEqual(evidence.kind, "update")
        g = S.game(self.base / "reshade", {**S.STALE_231, HOST: S.FOREIGN_D3D12})
        evidence = cug.inspect_upgrade_evidence(application_root=S.APP, game_path=str(g / "HTGame.exe"),
                                                deployment={"loading_method": "native-capture"}, loader=None)
        self.assertEqual((evidence.kind, evidence.reason),
                         ("foreign", guard.TEXT_UPGRADE_FOREIGN[1].format(files=HOST)))

    def test_p6_runtime_cleanup_of_a_230_v1_payload_with_its_record_removes_both_files(self):
        g = S.game(self.base, {HOST: S.D3D12_230, "NTE_Capture.dll": S.CAPTURE_230})
        record = self.record(g, {HOST: S.sha(S.D3D12_230), "NTE_Capture.dll": S.sha(S.CAPTURE_230)},
                             deployment_layout="native-capture-v1")
        rt, policy = S.runtime(self.base, g, record, pending=True)
        rt.cleanup(running=False)
        self.assertFalse(policy.settings.pending_cleanup)
        self.assertEqual(S.present(g, [HOST, "NTE_Capture.dll"]), [])


# ------------------------------------------------------------------ Y negative control: the switch restores upstream
class TestYUpstreamWhenDisabled(GuardCase):
    def test_y1_with_the_guard_switched_off_upstream_overwrites_and_deletes_foreign_files(self):
        guard.PROTECTION_ENABLED = False
        try:
            g = S.game(self.base / "deploy", {HOST: S.FOREIGN_D3D12})
            S.deploy(g, legacy=True)
            self.assertOfficial(g, [HOST])
            g = S.game(self.base / "manual", {HUD: S.FOREIGN_PLUGIN})
            npd.cleanup_manual_native_plugin(application_root=S.APP, game_executable_path=g / "HTGame.exe",
                                             managed_files={}, game_running=S.idle)
            self.assertFalse((g / HUD).exists())
            g = S.game(self.base / "proxy", {"dwmapi.dll": S.FOREIGN_PROXY})
            self.assertIs(lgp.legacy_game_proxy_present(g), True)
            lgp.remove_legacy_game_proxy(game_directory=g, require_idle=lambda: None)
            self.assertFalse((g / "dwmapi.dll").exists())
        finally:
            guard.PROTECTION_ENABLED = True


# ------------------------------------------------------------------ Z side effects of the whole suite (runs last)
class TestZSideEffects(unittest.TestCase):
    def test_z1_nothing_outside_the_temporary_folder_was_written(self):
        self.assertEqual(S.AUDIT.outside_writes(), [])
        self.assertTrue(S.AUDIT.writes, "the audit hook saw no write at all")

    def test_z2_registry_only_reached_through_the_fakes(self):
        self.assertEqual(S.AUDIT.registry, [])
        self.assertTrue(set(S.REGISTRY_FAKE_CALLS) <= {"snapshot", "cleanup"})

    def test_z3_no_component_dll_loaded_and_no_process_started(self):
        self.assertEqual(S.AUDIT.component_dll_loads(), [])
        self.assertEqual(S.AUDIT.processes, [])


if __name__ == "__main__":
    unittest.main()
