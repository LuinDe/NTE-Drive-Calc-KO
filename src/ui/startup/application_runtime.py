# 显式组合启动路径、账号和全局偏好，供正式入口与隔离开发宿主共用。
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

from src.app.constants import ACCOUNT_USER_FILES, CORE_CONFIG_FILES
from src.app.context import AppContext, ApplicationPaths
from src.app.shared_data_seed import seed_shared_database
from src.features.accounts.manager import AccountManager
from src.features.inventory.warehouse.display.cards import configure_warehouse_view_template_roots
from src.features.scanning.files.file_lifecycle import iter_image_files
from src.integrations.runtime.application_runtime_paths import resolve_application_roots, select_runtime_data_root
from src.integrations.distribution.metadata import Distribution, DistributionError, load_distribution
from src.integrations.distribution.lock import DataRootLease
from src.integrations.distribution.data_roots import establish_portable_identity
from src.integrations.distribution.data_lifecycle import prepare_data_upgrade
from src.integrations.distribution.release_files import verify_release
from src.integrations.distribution.retired_files import reconcile_release
from src.integrations.distribution.startup_commit import commit_runtime_acceptance, recover_interrupted_acceptance
from src.services.runtime.runtime_data_upgrade import apply_runtime_data_upgrades, repair_legacy_account_identities
from src.services.characters.character_shape_bonus_service import SHARED_DATABASE_ENV
from src.services.preferences.global_theme_settings_service import GlobalThemeSettingsService
from src.services.preferences.language_settings_service import LanguageSettingsService
from src.integrations.preferences.json_store import LocalPreferencesStore
from src.integrations.preferences.locale_files import LocaleFiles
from src.services.characters.workshop_weight_template_service import WORKSHOP_WEIGHT_TEMPLATE_ENV
# KO overlay: errors, pack reader and log of the KO locale preparation (_ko_prepare_locale below).
from src.domain.localization.catalog import CatalogError
from src.integrations.preferences.json_store import PreferencesError
from src.integrations.preferences.locale_files import read_catalog_file
from src.utils.logger import logger


@dataclass(frozen=True, slots=True)
class ApplicationRuntime:
    """组合根持有的运行期依赖；账号切换由同一个 context 推进代次。"""

    context: AppContext
    accounts: AccountManager
    theme_settings: GlobalThemeSettingsService
    language_settings: LanguageSettingsService
    distribution: Distribution = Distribution()
    lease: DataRootLease | None = None
    recovery_point: Path | None = None
    verified_release: object = None

    def accept_release(self) -> None:
        """窗口完成初始化并显示后才接受发行及数据迁移，不把准备完成冒充可运行。"""
        if self.lease is not None:
            root = self.context.paths.data_root
            commit_runtime_acceptance(root, self.verified_release, self.recovery_point, self.lease)

    def close(self) -> None:
        if self.lease is not None:
            self.lease.close()

    def __enter__(self) -> ApplicationRuntime:
        return self

    def __exit__(self, *_args) -> None:
        self.close()


def prepare_application_runtime(
    *,
    package_root: Path | None = None,
    app_dir: Path | None = None,
    data_root: Path | None = None,
    distribution: Distribution | None = None,
) -> ApplicationRuntime:
    """获准启动后准备一次；测试可注入隔离位置，不设置全局账号对象。"""
    resolved_package, resolved_app = resolve_application_roots()
    package_root = resolved_package if package_root is None else Path(package_root)
    app_dir = resolved_app if app_dir is None else Path(app_dir)
    distribution = load_distribution(app_dir) if distribution is None else distribution
    verified = verify_release(app_dir, distribution)
    data_root = (select_runtime_data_root(app_dir, distribution=distribution)
                 if data_root is None else Path(data_root)).absolute()
    lease = DataRootLease(data_root)
    try:
        recover_interrupted_acceptance(data_root, lease)
        if (data_root / "maintenance" / "pending-import.json").exists():
            raise DistributionError("上次迁入尚未完成；请先使用 --resume-data-import 恢复迁入。")
        from src.ui.startup.startup_data_selection import confirm_legacy_account_identity_repair
        repair_legacy_account_identities(data_root, lease, confirm=confirm_legacy_account_identity_repair)
        reconcile_release(app_dir, data_root / "maintenance", verified)
        establish_portable_identity(data_root, distribution, lease)
        recovery = prepare_data_upgrade(data_root, package_root, distribution, lease)
        apply_runtime_data_upgrades(data_root, package_root, recovery, lease)
        seed_shared_database(package_root / "data" / "app_shared.sqlite3", data_root)
        return _prepare_runtime(package_root, app_dir, data_root, distribution, lease, recovery, verified)
    except BaseException:
        lease.close()
        raise


def _prepare_runtime(package_root, app_dir, data_root, distribution, lease, recovery, verified):
    paths = ApplicationPaths.from_roots(
        root=package_root,
        app_dir=app_dir,
        data_root=data_root,
        bundled_config_dir=package_root / "config",
        asset_dir=package_root / "assets",
        app_icon_path=package_root / "assets" / "app_icon.ico",
    )
    # 尚存的环境路径消费者在显式启动时接线，后续按实际业务迁为直接注入。
    previous_environment = {name: os.environ.get(name) for name in (SHARED_DATABASE_ENV, WORKSHOP_WEIGHT_TEMPLATE_ENV)}
    os.environ[SHARED_DATABASE_ENV] = str(paths.shared_database_path)
    os.environ[WORKSHOP_WEIGHT_TEMPLATE_ENV] = str(paths.workshop_weight_template_file)
    try:
        accounts = AccountManager(paths.data_root, paths.bundled_config_dir, iter_image_files, CORE_CONFIG_FILES, ACCOUNT_USER_FILES)
        context = AppContext(paths, accounts.initialize())
        configure_warehouse_view_template_roots(
            paths.template_dir, paths.bundled_config_dir / "templates", asset_root=paths.game_ui_asset_root,
        )
        # 主题与语言共享单一字段合并 owner；目录在 Qt 窗口创建前完整校验并冻结。
        preferences = LocalPreferencesStore(paths.global_ui_preferences_file)
        language = LanguageSettingsService(preferences, LocaleFiles(paths.bundled_locale_dir, paths.locale_patch_dir))
        _ko_prepare_locale(paths, language)  # KO overlay: ko-KR pack + one-time Korean auto-select, before the freeze
        language.startup()
        return ApplicationRuntime(context, accounts,
                                  GlobalThemeSettingsService(paths.global_ui_preferences_file, store=preferences), language,
                                  distribution, lease, recovery, verified)
    except BaseException:
        # 启动失败不发布半套环境依赖；数据迁移自身的事务/备份仍由 DAO 负责。
        for name, value in previous_environment.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        raise


# KO overlay: locale preparation of the KO patch, run right before LanguageSettingsService.startup() freezes the
# catalog.  The KO installer writes the pack to {app}\config\locales\ko-KR.json and leaves the marker
# {app}\ko_patch\select_locale.  For a normal install the data root is {app} itself, so {app}\config\locales is the
# data root's locale folder.  Two steps (_ko_prepare_locale); nothing here ever blocks startup:
# 1. _ko_provide_pack, on every start: when the data root fell back away from {app} (%LOCALAPPDATA%\NTE Drive Calc,
#    because {app}\config was not writable), the data root gets the shipped pack through upstream's validating
#    LocaleFiles.install() whenever its own ko-KR.json is missing, damaged or different (e.g. the pack of an older KO
#    patch), so a KO patch update reaches it as it reaches {app}\config\locales.  Only a shipped pack that declares
#    ko-KR and passes upstream's full check is installed; no other pack and no preference is touched.
# 2. _ko_select_locale_once, only with the marker: selects ko-KR through upstream's own select() (which validates the
#    pack first, then writes only the "locale" field) - but only when the user never chose a UI language.  A locale
#    already in global_ui_preferences.json (zh-CN included) is never overridden and consumes the marker.  A missing
#    or rejected pack, or unreadable preferences, selects nothing and keeps the marker, so a later valid pack still
#    gets selected once.
# Both steps are exe-level and run in every UI language (decision D-zh); neither changes the selected language.
KO_LOCALE = "ko-KR"
KO_LOCALE_MARKER = ("ko_patch", "select_locale")


def _ko_prepare_locale(paths: ApplicationPaths, language: LanguageSettingsService) -> tuple[str, str]:
    """KO overlay: step 1, then step 2; returns (pack outcome, selection outcome) and never raises."""
    try:
        pack = _ko_provide_pack(paths, language)
    except Exception as exc:  # KO overlay: providing the pack never blocks startup
        logger.warning(f"韩语补丁：同步界面语言包失败，已跳过（{type(exc).__name__}）")
        pack = "error"
    return pack, _ko_select_locale_once(paths, language)


def _ko_select_locale_once(paths: ApplicationPaths, language: LanguageSettingsService) -> str:
    """KO overlay: step 2.  Returns what happened ("no_marker", "selected", "user_locale", "pack_unavailable",
    "preferences_unreadable" or "error"); never raises."""
    marker = Path(paths.app_dir).joinpath(*KO_LOCALE_MARKER)
    try:
        if not marker.is_file():
            return "no_marker"
        try:
            chosen = "locale" in (language.preferences.read() or {})
        except PreferencesError as exc:
            logger.warning(f"韩语补丁：本机界面偏好无法读取（{exc.code}），本次不自动选择界面语言，保留选择标记")
            return "preferences_unreadable"
        if chosen:
            outcome = "user_locale"  # the user's own choice always wins
        else:
            try:
                language.select(KO_LOCALE)
            except CatalogError as exc:
                logger.warning(f"韩语补丁：界面语言包 {KO_LOCALE} 缺失或未通过校验（{exc.code}），未更改界面语言，保留选择标记")
                return "pack_unavailable"
            outcome = "selected"
            logger.info(f"韩语补丁：已按安装标记选择界面语言 {KO_LOCALE}")
        try:
            marker.unlink()
        except OSError as exc:
            logger.warning(f"韩语补丁：选择标记无法删除（{type(exc).__name__}），不影响启动")
        return outcome
    except Exception as exc:  # KO overlay: a failed auto-select never blocks startup
        logger.warning(f"韩语补丁：自动选择界面语言失败，已跳过（{type(exc).__name__}）")
        return "error"


def _ko_provide_pack(paths: ApplicationPaths, language: LanguageSettingsService) -> str:
    """KO overlay: step 1.  Returns "same_root", "no_shipped_pack", "up_to_date", "installed", "updated" or
    "rejected"; I/O errors propagate to _ko_prepare_locale.  Installing never changes the selected language."""
    if Path(paths.data_root) == Path(paths.app_dir):
        return "same_root"  # the installer already wrote the data root's own locale folder
    source = Path(paths.app_dir) / "config" / "locales" / f"{KO_LOCALE}.json"
    if not source.is_file():
        return "no_shipped_pack"
    try:
        shipped = read_catalog_file(source)
    except CatalogError as exc:
        logger.warning(f"韩语补丁：程序目录中的界面语言包无法读取（{exc.code}），未安装")
        return "rejected"
    if not isinstance(shipped, dict) or shipped.get("locale") != KO_LOCALE:
        # LocaleFiles.install() writes a pack under the locale it declares: only ko-KR.json may change here.
        logger.warning(f"韩语补丁：程序目录中的界面语言包未声明 {KO_LOCALE}，未安装")
        return "rejected"
    target = Path(paths.locale_patch_dir) / f"{KO_LOCALE}.json"
    present = target.exists()
    if present:
        try:
            if read_catalog_file(target) == shipped:  # same content (install() re-serialises, so compare payloads)
                return "up_to_date"
        except CatalogError:
            pass  # damaged or unreadable: replaced below
    try:
        language.files.install(source)  # validates the whole pack first; atomic, the old file survives a failure
    except CatalogError as exc:
        logger.warning(f"韩语补丁：程序目录中的界面语言包未通过校验（{exc.code}），未安装")
        return "rejected"
    if present:
        logger.info(f"韩语补丁：数据目录中的界面语言包 {KO_LOCALE} 与程序目录中的不同，已从程序目录重新安装")
        return "updated"
    logger.info(f"韩语补丁：数据目录不在程序目录，已从程序目录安装界面语言包 {KO_LOCALE}")
    return "installed"
