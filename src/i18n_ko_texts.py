# KO overlay: the few Korean-patch texts that have no key in upstream's UI catalog (stdlib only, no Qt).
"""Texts the KO overlay shows itself, as ``{key: (Chinese, Korean)}``.

``ko_text(key, catalog)`` returns the Korean text when the frozen UI catalog's locale is ``ko-KR`` and the Chinese
text otherwise, so a Chinese UI keeps showing Chinese.  Every other string the overlay shows comes from upstream's
catalog (``assets/locales/zh-CN.json`` plus the ``ko-KR.json`` pack); only texts with no fitting catalog key live
here.

Where each entry is documented: every key is in the texts table of ``reports/ko_runtime.md`` (section 3;
``tests/test_ko_runtime.py`` checks each row against the texts below).  The three ``ko_overlay.protection.*`` lines
come from the game-folder guard and are also listed, with where they are shown, in
``reports/protection_new_texts.json`` and ``reports/integration.md`` (section 7, fix 2); their Chinese must stay
equal to ``src/integrations/components/game_folder_guard.py`` (``tests/test_integration_e2e.py`` checks).
"""
from __future__ import annotations

KO_LOCALE = "ko-KR"

TEXTS: dict[str, tuple[str, str]] = {
    # Main line of the confirmation shown before an official update (Mirror download or netdisk download).
    "ko.updates.official_installer.text": (
        "安装官方更新后，韩语补丁程序会被官方程序替换。",
        "공식 업데이트를 설치하면 한국어 패치가 적용된 실행 파일이 공식 실행 파일로 교체됩니다.",
    ),
    # Details and question of the same confirmation.
    "ko.updates.official_installer.detail": (
        "界面语言包（ko-KR）会保留，但在安装对应版本的韩语补丁之前，韩语游戏名称、韩文搜索和游戏目录保护将不可用。\n"
        "是否继续官方更新？",
        "UI 언어 팩(ko-KR)은 그대로 남지만, 해당 버전의 한국어 패치를 설치하기 전까지 한국어 게임 명칭, 한글 검색, "
        "게임 폴더 보호 기능을 사용할 수 없습니다.\n"
        "공식 업데이트를 계속할까요?",
    ),
    # Accept button of the same confirmation (cancel uses the catalog key common.cancel).
    "ko.updates.official_installer.proceed": (
        "继续更新",
        "업데이트 계속",
    ),
    # Tooltip of the update dialog's two reminder options, disabled in the KO exe (no automatic reminder).
    "ko.updates.reminder_options.unavailable": (
        "韩语补丁程序不会自动检查更新，此选项不起作用。",
        "한국어 패치가 적용된 실행 파일은 업데이트를 자동으로 확인하지 않으므로 이 옵션은 적용되지 않습니다.",
    ),
    # KO overlay (integration): game-folder protection lines (src/integrations/components/game_folder_guard.py,
    # reports/protection_new_texts.json).  The guard builds them in Chinese in the service layer, where no catalog is
    # at hand; src.i18n_display shows a line that matches one of these Chinese templates in Korean ({files}, the
    # game-folder paths, kept as given).  A zh-CN UI shows the Chinese line unchanged.
    "ko_overlay.protection.deploy_refused": (
        "游戏目录中的 {files} 无法确认是本程序安装的组件（可能是 ReShade 等其他程序或其他版本计算器的文件）；为避免覆盖，已停止部署。",
        "게임 폴더의 {files}은(는) 이 프로그램이 설치한 컴포넌트로 확인되지 않습니다(ReShade 등 다른 프로그램이나 다른 버전 "
        "계산기의 파일일 수 있음). 덮어쓰지 않도록 배포를 중단했습니다.",
    ),
    "ko_overlay.protection.kept": (
        "游戏目录中的 {files} 无法确认是本程序安装的文件（可能是 ReShade、UE4SS 等其他程序的文件），已原样保留。",
        "게임 폴더의 {files}은(는) 이 프로그램이 설치한 파일로 확인되지 않아(ReShade, UE4SS 등 다른 프로그램의 파일일 수 "
        "있음) 그대로 두었습니다.",
    ),
    "ko_overlay.protection.upgrade_foreign": (
        "游戏目录中的 {files} 无法确认是本程序安装的文件（可能是 ReShade 等其他程序的文件）；本程序不会删除或覆盖这些文件。",
        "게임 폴더의 {files}은(는) 이 프로그램이 설치한 파일로 확인되지 않습니다(ReShade 등 다른 프로그램의 파일일 수 있음). "
        "이 프로그램은 이 파일을 지우거나 덮어쓰지 않습니다.",
    ),
}


def ko_text(key: str, catalog: object = None) -> str:
    """Korean when the frozen catalog is ko-KR, Chinese otherwise; an unknown key raises KeyError."""
    chinese, korean = TEXTS[key]
    return korean if getattr(catalog, "locale", None) == KO_LOCALE else chinese
