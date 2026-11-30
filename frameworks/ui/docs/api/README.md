<!-- 생성물 — tools/gen_api_docs.py 가 만든다. 손으로 고치지 않는다 -->

# 별별UI 공개 API 명세

이 폴더는 `tools/gen_api_docs.py` 가 PublicAPI txt(공개 표면 정본)와 소스의 `///` 주석으로 만든다.
손으로 고치지 않는다. 공개 API 가 바뀌면 `python3 -B tools/gen_api_docs.py` 로 다시 만들고 `--check` 로 확인한다.

## 범위

- 공개 계약은 PublicAPI txt 에 실린 형식뿐이다. 현재 네임스페이스: `xkxk.frameworks.ui.Controls`·`xkxk.frameworks.ui.Input`·`xkxk.frameworks.ui.Motion`·`xkxk.frameworks.ui.Text`·`xkxk.frameworks.ui.data`·`xkxk.frameworks.ui.data.Layout`·`xkxk.frameworks.ui.data.Logging`·`xkxk.frameworks.ui.data.Navigation`·`xkxk.frameworks.ui.data.Rendering`·`xkxk.frameworks.ui.data.Theming`·`xkxk.frameworks.ui.hosting.android`·`xkxk.frameworks.ui.hosting.browser`·`xkxk.frameworks.ui.hosting.desktop`·`xkxk.frameworks.ui.shell`·`xkxk.frameworks.ui.shell.Busy`·`xkxk.frameworks.ui.shell.Diagnostics`·`xkxk.frameworks.ui.shell.Diagnostics.Remote`·`xkxk.frameworks.ui.shell.Docking`·`xkxk.frameworks.ui.shell.Framework`·`xkxk.frameworks.ui.shell.Input`·`xkxk.frameworks.ui.shell.Lifecycle`·`xkxk.frameworks.ui.shell.Localization`·`xkxk.frameworks.ui.shell.Platform`·`xkxk.frameworks.ui.shell.Rendering`·`xkxk.frameworks.ui.shell.Theming`·`xkxk.frameworks.ui.shell.Tour`·`xkxk.frameworks.ui.shell.ViewModels`·`xkxk.frameworks.ui.shell.ViewModels.Settings`·`xkxk.frameworks.ui.shell.ViewModels.SystemMenu`·`xkxk.frameworks.ui.views`·`xkxk.frameworks.ui.views.Depth`·`xkxk.frameworks.ui.views.Documents`·`xkxk.frameworks.ui.views.Input`·`xkxk.frameworks.ui.views.Menus`·`xkxk.frameworks.ui.views.Settings`·`xkxk.frameworks.ui.views.Snap`·`xkxk.frameworks.ui.views.SystemMenu`·`xkxk.frameworks.ui.views.Themes`·`xkxk.frameworks.ui.views.Windows`.
- 그 밖의 public 형식(셸 내부 public 등)은 공개 계약이 아니며 예고 없이 바뀔 수 있다. 공개 범위는 B16 에서 다른 라이브러리로 넓힌다.
- 시그니처는 PublicAPI 분석기 표기다. `!` 는 null 아님, `?` 는 null 허용, `-> T` 는 반환·속성 형식이다. 위 네임스페이스 접두는 줄였다.
- 입력: `src/xkxk.frameworks.ui/PublicAPI.Shipped.txt`·`src/xkxk.frameworks.ui/PublicAPI.Unshipped.txt`·`src/xkxk.frameworks.ui.data/PublicAPI.Shipped.txt`·`src/xkxk.frameworks.ui.data/PublicAPI.Unshipped.txt`·`src/xkxk.frameworks.ui.fonts/PublicAPI.Shipped.txt`·`src/xkxk.frameworks.ui.fonts/PublicAPI.Unshipped.txt`·`src/xkxk.frameworks.ui.hosting.android/PublicAPI.Shipped.txt`·`src/xkxk.frameworks.ui.hosting.android/PublicAPI.Unshipped.txt`·`src/xkxk.frameworks.ui.hosting.browser/PublicAPI.Shipped.txt`·`src/xkxk.frameworks.ui.hosting.browser/PublicAPI.Unshipped.txt`·`src/xkxk.frameworks.ui.hosting.desktop/PublicAPI.Shipped.txt`·`src/xkxk.frameworks.ui.hosting.desktop/PublicAPI.Unshipped.txt`·`src/xkxk.frameworks.ui.shell/PublicAPI.Shipped.txt`·`src/xkxk.frameworks.ui.shell/PublicAPI.Unshipped.txt`·`src/xkxk.frameworks.ui.views/PublicAPI.Shipped.txt`·`src/xkxk.frameworks.ui.views/PublicAPI.Unshipped.txt`. 셸 메뉴 ID 표의 부모·종류·순서·명령 ID 열은 `src/xkxk.frameworks.ui.data/Navigation/ShellMenuTable.cs` 에서 읽는다.

## Shipped 와 Unshipped

- Shipped 는 출시된 판에 실린 API 다. 지우거나 서명을 바꾸면 호환이 깨진다.
- Unshipped 는 다음 판에 실릴 API 다. 사전판(0.x 전) 동안은 전부 Unshipped 이며 바뀔 수 있으니 고정 계약으로 가정하지 않는다.
- 현재 줄 수: Shipped 0 · Unshipped 6395.

## 호환 규칙 (UADR-0009 8원칙)

1. 확장 입력은 옵션 객체로 받는다
2. 기본값 선택 파라미터를 공개 API 에 두지 않는다
3. 확장점을 미리 연다
4. 소비자가 구현하는 계약은 추상 기반 클래스로 받는다
5. 식별자는 문자열 ID 상수로 둔다
6. 저장 형식에는 버전을 둔다
7. 깨짐은 자동으로 검출한다
8. 폐기는 한 부 버전 이상 예고한다

상세와 자동 검출 방법은 [공개 API 호환 원칙](../../../../docs/standards/02_공개API_호환원칙.md) 에 있다.

## 진단 코드

대역: XKUI00xx 모듈 · XKUI01xx 서비스 · XKUI02xx 아이콘 · XKUI03xx 명령 · XKUI04xx 메뉴. 한 번 쓴 번호는 재사용하지 않는다.

진단 모음은 둘이며 서로 합치지 않는다. 빌드 중 진단은 `XkxkUiApplication.Diagnostics`(빌더 `Build` 결과), 빌드 뒤 실행 중 진단은 `IUiAppContext.Diagnostics`(`XkxkUi.Current.Diagnostics`)에 쌓인다.

| 코드 | 상수 | 대역 | 의미 |
|---|---|---|---|
| `XKUI0001` | `UiDiagnosticIds.ModuleIdEmpty` | 모듈 | 모듈 ID 가 null·공백(Error, 그 모듈은 건너뜀). |
| `XKUI0002` | `UiDiagnosticIds.ModuleDuplicate` | 모듈 | 같은 모듈 ID 가 두 번 등록됨(Error, 뒤 것은 건너뜀). |
| `XKUI0003` | `UiDiagnosticIds.ModuleConfigureFailed` | 모듈 | 모듈 Configure 중 예외(Error, 다음 모듈은 계속). |
| `XKUI0101` | `UiDiagnosticIds.ServiceDuplicate` | 서비스 | 같은 서비스 형식이 두 번 Add 됨(Warning, 첫 등록 유지). |
| `XKUI0201` | `UiDiagnosticIds.IconKeyEmpty` | 아이콘 | 아이콘 키가 null·빈 값·공백(Error, 그 등록은 건너뜀). |
| `XKUI0202` | `UiDiagnosticIds.IconDuplicate` | 아이콘 | 같은 키의 아이콘을 Replace 없이 다시 명시 등록함(Error, 첫 등록 유지). |
| `XKUI0203` | `UiDiagnosticIds.IconSourceInvalid` | 아이콘 | 아이콘 옵션의 PathData·ResourceKey 가 0개 또는 2개(Error, 등록 안 함). |
| `XKUI0204` | `UiDiagnosticIds.IconRenderFailed` | 아이콘 | 해석 시 PathData 그리기 실패(Warning, 키당 1회, 실행 중 진단). |
| `XKUI0205` | `UiDiagnosticIds.IconProviderRejected` | 아이콘 | 아이콘 공급자 Id 가 빈 값이거나 이미 같은 Id 공급자가 있음(Error, 등록 안 함). |
| `XKUI0206` | `UiDiagnosticIds.IconProviderIdReserved` | 아이콘 | 프레임워크가 아닌 주체가 예약 접두어(xkxk.) 공급자 Id 를 등록함(Error, 등록 안 함). |
| `XKUI0207` | `UiDiagnosticIds.IconRemoveDenied` | 아이콘 | 다른 주체가 등록한 명시 아이콘·공급자를 지우려 함(Error, 지우지 않음). |
| `XKUI0301` | `UiDiagnosticIds.CommandIdEmpty` | 명령 | 명령 ID 가 null·빈 값·공백(Error, 그 등록은 건너뜀). |
| `XKUI0302` | `UiDiagnosticIds.CommandDuplicate` | 명령 | 같은 ID 의 명령을 Replace 없이 다시 등록함(Error, 첫 등록 유지). |
| `XKUI0303` | `UiDiagnosticIds.CommandExecuteMissing` | 명령 | 명령 옵션에 Execute 가 없음(Error, 등록 안 함). |
| `XKUI0304` | `UiDiagnosticIds.CommandIconMissing` | 명령 | 명령의 아이콘 키를 해석하지 못함(Error, 명령은 유지하고 아이콘 없이 표시). |
| `XKUI0305` | `UiDiagnosticIds.CommandGestureInvalid` | 명령 | 명령 단축키가 별별UI 단축키 문법에 맞지 않음(Error, 단축키만 버리고 명령 유지). |
| `XKUI0306` | `UiDiagnosticIds.CommandFailed` | 명령 | 명령 실행 중 Execute·CanExecute 대리자 예외(Error, 실행 결과 false). |
| `XKUI0307` | `UiDiagnosticIds.CommandNotFound` | 명령 | 없는 ID 의 명령을 실행하려 함(Warning, 실행 중 진단). |
| `XKUI0308` | `UiDiagnosticIds.CommandIdReserved` | 명령 | 프레임워크가 아닌 주체가 아직 없는 예약 접두어(xkxk.) 명령 ID 를 새로 만들려 함(Error, 등록 안 함). |
| `XKUI0309` | `UiDiagnosticIds.CommandRemoveDenied` | 명령 | 다른 주체가 등록한 명령을 지우려 함(Error, 지우지 않음). |
| `XKUI0310` | `UiDiagnosticIds.CommandGestureConflict` | 명령 | 프레임워크가 아닌 주체 명령의 단축키가 이미 있는 명령의 단축키와 같음(Warning, 명령은 등록하고 먼저 등록한 쪽이 키를 받음). |
| `XKUI0401` | `UiDiagnosticIds.MenuIdEmpty` | 메뉴 | 메뉴 ID 가 null·빈 값·공백(Error, 그 등록은 건너뜀). |
| `XKUI0402` | `UiDiagnosticIds.MenuDuplicate` | 메뉴 | 같은 ID 의 메뉴 항목을 Replace 없이 다시 등록함(Error, 첫 등록 유지). |
| `XKUI0403` | `UiDiagnosticIds.MenuParentMissing` | 메뉴 | 부모 메뉴가 없거나 하위 메뉴 종류가 아님(Error, 등록 안 함). |
| `XKUI0404` | `UiDiagnosticIds.MenuAnchorMissing` | 메뉴 | 앞·뒤 삽입 기준 항목이 같은 부모 아래에 없음(Warning, 맨 뒤에 붙임). |
| `XKUI0405` | `UiDiagnosticIds.MenuCommandMissing` | 메뉴 | 명령 메뉴 항목의 명령 ID 가 명령 레지스트리에 없음(Error, 항목은 유지하고 비활성으로 표시). |
| `XKUI0406` | `UiDiagnosticIds.MenuKindInvalid` | 메뉴 | 항목 종류와 옵션이 맞지 않음 — 명령 항목에 명령 ID 없음·섹션에 섹션 키 없음·구분선에 명령 ID 있음 등(Error, 등록 안 함). |
| `XKUI0407` | `UiDiagnosticIds.MenuIdReserved` | 메뉴 | 프레임워크가 아닌 주체가 아직 없는 예약 접두어(xkxk.) 메뉴 ID 를 새로 만들려 함(Error, 등록 안 함). |
| `XKUI0408` | `UiDiagnosticIds.MenuRemoveDenied` | 메뉴 | 다른 주체의 메뉴 항목(또는 다른 주체의 자식이 있는 하위 메뉴)을 지우려 함(Error, 지우지 않음). |
| `XKUI0409` | `UiDiagnosticIds.MenuSectionUnknown` | 메뉴 | 화면이 모르는 섹션 키(Warning, 화면당 키별 1회, 그 자리는 비움). |
| `XKUI0410` | `UiDiagnosticIds.MenuMoveInvalid` | 메뉴 | 메뉴 이동 대상이 없거나 순환이 생기거나 새 부모가 하위 메뉴가 아님(Error, 옮기지 않음). |
| `XKUI0411` | `UiDiagnosticIds.MenuConditionFailed` | 메뉴 | 메뉴의 표시 조건·툴팁 대리자 예외(Warning, 항목·키당 1회, 조건 예외는 숨김·툴팁 예외는 툴팁 없음). |
| `XKUI0501` | `UiDiagnosticIds.WindowIdInvalid` | 기타 | 창 ID 가 null·빈 값·공백이거나 명령 ID 와 같은 형식 규칙에 맞지 않음(Error, 등록 안 함). |
| `XKUI0502` | `UiDiagnosticIds.WindowDuplicate` | 기타 | 같은 ID 의 창을 Replace 없이 다시 등록함(첫 등록 유지), 새 창 ID 가 다른 창의 ID·별칭과 대소문자 무시로 겹침, 또는 셸 밖의 등록이 예약어 Grid·Gantt·Form·0·1·2(대소문자 무시)를 창 ID 로 씀(Error, 등록 안 함). |
| `XKUI0503` | `UiDiagnosticIds.WindowReservedId` | 기타 | 프레임워크가 아닌 주체가 아직 없는 예약 접두어(xkxk.) 창 ID 를 새로 만들려 함(Error, 등록 안 함). 또는 프레임워크가 아닌 주체의 xkxk. 별칭이나 셸 밖 등록의 옛 이름·숫자(Grid·Gantt·Form·0·1·2) 별칭(Error, 그 별칭만 버리고 창은 등록). |
| `XKUI0504` | `UiDiagnosticIds.WindowAliasConflict` | 기타 | 창 별칭이 다른 창의 ID·별칭과 겹침(Warning, 그 별칭만 버리고 창은 등록). |
| `XKUI0505` | `UiDiagnosticIds.WindowNotRegistered` | 기타 | 등록되지 않은 창을 열거나 복원하려 함(Warning, 자리표시 창으로 대신 표시하고 Open 은 false). 셸의 열기·복원 입구만 보고하며(열기마다 1건, 복원·적용마다 창 ID 당 1건) 화면 층은 보고하지 않음. |
| `XKUI0506` | `UiDiagnosticIds.WindowShellUnavailable` | 기타 | 창을 열 셸(앱 화면)이 아직 없음(Warning, 열지 않고 false). |
| `XKUI0507` | `UiDiagnosticIds.WindowContentFailed` | 기타 | 창 CreateContent 가 예외를 던지거나 null·Control 이 아닌 값을 돌려줌, 또는 창에 CreateContent 가 없음(B10 이후 셸 기본 창은 없음)(Error, 자리표시 내용으로 대신 표시). |
| `XKUI0508` | `UiDiagnosticIds.WindowRemoveDenied` | 기타 | 다른 주체가 등록한 창을 지우려 함(Error, 지우지 않음). |
| `XKUI0509` | `UiDiagnosticIds.WindowArgumentMismatch` | 기타 | 강타입 창의 열 때 넘긴 인자가 뷰모델이 기대하는 형식이 아님(Error, 자리표시 내용으로 대신 표시). |
| `XKUI0510` | `UiDiagnosticIds.WindowViewModelFailed` | 기타 | 강타입 창 뷰모델의 OnOpenedAsync 가 예외를 던짐(Error, 내용은 유지). |
| `XKUI0511` | `UiDiagnosticIds.WindowPrewarmIgnored` | 기타 | 강타입 창 등록에 예열(Prewarm)을 지정함(Warning, Prewarm 을 None 으로 바꿔 등록). |
| `XKUI0601` | `UiDiagnosticIds.ThemeTokenKeyEmpty` | 기타 | 테마 토큰 키가 빈 문자열·공백(Error, 그 토큰은 등록하지 않음). |
| `XKUI0602` | `UiDiagnosticIds.ThemeTokenDuplicate` | 기타 | 같은 테마 토큰 키가 중복됨(Warning, 뒤에 준 값이 이김). |
| `XKUI0603` | `UiDiagnosticIds.FontFamilyInvalid` | 기타 | 글꼴 이름이 빈 값이면 Error(등록 안 함), 같은 이름이 중복이면 Warning(뒤가 이김). |
| `XKUI0604` | `UiDiagnosticIds.FontSizeOutOfRange` | 기타 | 글자 크기가 허용 범위 밖(Warning, 범위 안으로 맞춤). |
| `XKUI0605` | `UiDiagnosticIds.ShellFeatureDisabled` | 기타 | 꺼진 셸 기능으로 들어온 요청(Information, 무시하고 기록만 함). |
| `XKUI0701` | `UiDiagnosticIds.LocalizationSourceInvalid` | 기타 | 문구 원본이 잘못됨 — 빈 키·빈 언어·패턴에 {lang} 없음(Error, 그 원본·항목은 등록하지 않음). |
| `XKUI0702` | `UiDiagnosticIds.LocalizationKeyDuplicate` | 기타 | Add 로 더한 키가 이미 있음(Warning, 먼저 값 유지). 내장 키를 바꾸려면 Override 를 쓴다. |
| `XKUI0703` | `UiDiagnosticIds.LocalizationSourceUnreadable` | 기타 | 문구 원본을 읽지 못함 — 없는 파일·리소스, JSON 형식 오류(Warning, 그 원본만 건너뛰고 기동 계속). |
| `XKUI0704` | `UiDiagnosticIds.LocalizationLanguageMissing` | 기타 | 추가 언어에 사전이 없음(Information, 그 언어의 없는 키는 기본 언어 ko 값으로 대체). |
| `XKUI0801` | `UiDiagnosticIds.SettingsPageIdInvalid` | 기타 | 설정 페이지 ID 가 null·빈 값·공백이거나 예약 접두어(xkxk.)를 씀(Error, 등록 안 함). |
| `XKUI0802` | `UiDiagnosticIds.SettingsPageDuplicate` | 기타 | 같은 ID 의 설정 페이지를 다시 등록함(Error, 첫 등록 유지). |
| `XKUI0803` | `UiDiagnosticIds.SettingsCategoryNotFound` | 기타 | 숨기려는 설정 범주가 없음(Warning, 무시). |
| `XKUI0901` | `UiDiagnosticIds.DockPanelIdInvalid` | 기타 | 독 패널 ID 가 null·빈 값·공백이거나 예약 접두어(xkxk.)를 씀(Error, 등록 안 함). |
| `XKUI0902` | `UiDiagnosticIds.DockPanelDuplicate` | 기타 | 같은 ID 의 독 패널을 다시 등록함(Error, 첫 등록 유지). |
| `XKUI0903` | `UiDiagnosticIds.DockPanelContentFailed` | 기타 | 독 패널 CreateContent 가 예외를 던짐(Error, 빈 패널로 대신 표시하고 기동 계속). |
| `XKUI0904` | `UiDiagnosticIds.DockPanelDeferred` | 기타 | 레이아웃 생성 뒤 독 패널을 등록함(Information, 다음 레이아웃 초기화 때 반영). |
| `XKUI1001` | `UiDiagnosticIds.StorageReplaced` | 기타 | ConfigureStorage 로 준 저장소가 호스트 기본 저장소를 대신함(Information, 기록만 함). |
| `XKUI1002` | `UiDiagnosticIds.LogSinkDuplicate` | 기타 | 같은 로그 싱크를 중복 추가했거나 Build 를 반복함(Warning, 로그 싱크는 1회만 등록). |

## 그룹 파일

| 파일 | 형식 |
|---|---|
| [01 진입·빌더·모듈](01_진입_빌더_모듈.md) | `XkxkUi`·`XkxkUiBuilder`·`XkxkUiBuilderOptions`·`XkxkUiApplication`·`XkxkUiAppBuilderExtensions`·`UiHostOptions`·`UiHostKinds`·`UiModule`·`IUiModule`·`IUiModuleContext`·`UiServiceRegistry`·`IUiServiceProvider` |
| [02 앱컨텍스트·문구](02_앱컨텍스트_문구.md) | `IUiAppContext`·`IUiLocalizer`·`UiLanguage` |
| [03 아이콘](03_아이콘.md) | `IUiIconRegistry`·`UiIconProvider`·`UiIconDefinition`·`UiIconOptions`·`UiIconKind` |
| [04 명령](04_명령.md) | `IUiCommandRegistry`·`UiCommandOptions`·`UiCommandDefinition`·`UiCommandContext` |
| [05 메뉴](05_메뉴.md) | `IUiMenuRegistry`·`UiMenuItemOptions`·`UiMenuItemDefinition`·`UiMenuItemKind`·`UiMenuItemState`·`UiMenuMobileOptions`·`UiMenuMobileDefinition`·`UiMenuPlacementOptions`·`UiMenuContext`·`UiMenuSurface` |
| [06 진단·공통](06_진단_공통.md) | `UiDiagnostics`·`UiDiagnostic`·`UiDiagnosticSeverity`·`UiDiagnosticIds`·`UiErrorPolicy`·`UiConfigurationException`·`UiRegistryOwners`·`UiRegistryChangeKind`·`UiRegistryChangedEventArgs` |
| [07 셸명령ID](07_셸명령ID.md) | `ShellCommandIds` |
| [08 셸메뉴ID](08_셸메뉴ID.md) | `ShellMenuIds` |
| [09 창](09_창.md) | `IUiWindowRegistry`·`UiWindowOptions`·`UiWindowDefinition`·`UiWindowPlacement`·`UiWindowOpenOptions`·`UiWindowContentContext`·`IUiWindowContext`·`UiWindowViewModel`·`UiWindowViewModel<TArgs>`·`UiWindowViewRegistration`·`UiWindowPrewarm`·`IWindowOpenTracking` |
| [10 호스팅](10_호스팅.md) | `DesktopHost`·`DesktopHostOptions`·`BrowserHost`·`BrowserHostOptions`·`AndroidHostOptions`·`XkxkMainActivity`·`Resource`·`XkxkAndroidApplication<TApp>` |
| [11 데이터](11_데이터.md) · [2](11_데이터_2.md) · [3](11_데이터_3.md) · [4](11_데이터_4.md) | `AppChannel`·`AppDataFolder`·`BackgroundImageLimits`·`BackgroundImageStore`·`BackgroundImportResult`·`BackgroundRejectReason`·`BackupBundle`·`BackupEntry`·`BackupIndex`·`BackupIndexItem`·`BackupJsonContext`·`CmdIconKeys`·`ConsoleLogSink`·`FavoriteAddResult`·`FileKeyValueStore`·`FileLogSink`·`FreshGuardKeyValueStore`·`FreshGuardLayoutStore`·`GpuMode`·`GpuSetting`·`IBlobStore`·`IKeyValueStore`·`ILayoutLibrary`·`ILayoutStore`·`ILogSink`·`IPersonalFavoriteStore`·`ISettingsBackupSource`·`LayoutEntry`·`LayoutEntryKind`·`LayoutSaveResult`·`LayoutSaveStatus`·`LayoutTemplate`·`LocalBlobStore`·`LocalPersonalFavoriteStore`·`LogExport`·`MemoryKeyValueStore`·`MemoryLayoutStore`·`MemoryLogSink`·`MenuIconCatalog`·`NavEntry`·`NavGroup`·`NavMenuCatalog`·`PanelTabsSnapshot`·`PdLog`·`PdLogCategory`·`PdLogEntry`·`PdLogLevel`·`PersonalFavorite`·`ShellMenuMobileRow`·`ShellMenuRow`·`ShellMenuRowKind`·`ShellMenuTable`·`ThemeFileExchange` |
| [12 테마글꼴기능](12_테마글꼴기능.md) | `UiThemeOptions`·`UiFontOptions`·`UiShellOptions`·`UiShellFeatures`·`ShellFeature` |
| [13 문구설정독저장소](13_문구설정독저장소.md) | `IUiLocalizationRegistry`·`IUiSettingsRegistry`·`UiSettingsPageOptions`·`UiSettingsPageDefinition`·`UiSettingsPageContext`·`ShellSettingsIds`·`IUiDockRegistry`·`UiDockPanelOptions`·`UiDockPanelDefinition`·`UiDockPanelContext`·`UiDockSide`·`UiStorageOptions` |
| [14 기본UI·컨트롤](14_기본UI_컨트롤.md) · [2](14_기본UI_컨트롤_2.md) | `BusyOverlay`·`ClipBorder`·`CursorSpinnerFrames`·`FeatureRowItem`·`GanttSpinner`·`IconSpinner`·`PanelCornerButton`·`PanelCornerDirection`·`PanelCornerProximity`·`PointerFollower`·`SettingsRow`·`SettingsShell`·`ShortcutLayer`·`ShortcutRowItem`·`TemplateParts`·`TitleTabPanel`·`TitleTabWidth`·`TourCard`·`TourOverlay`·`DenseList`·`DenseScale`·`DenseWheel`·`DenseWheelAction`·`IDenseViewTarget`·`UiText`·`Motion.MotionPreference` |
| [15 셸·도킹](15_셸_도킹.md) · [2](15_셸_도킹_2.md) · [3](15_셸_도킹_3.md) · [4](15_셸_도킹_4.md) · [5](15_셸_도킹_5.md) · [6](15_셸_도킹_6.md) · [7](15_셸_도킹_7.md) · [8](15_셸_도킹_8.md) · [9](15_셸_도킹_9.md) | `ActivationOrigin`·`ActivationOriginTracker`·`ActivationOrigins`·`CaptionLayout`·`ChromeInactiveDim`·`ChromePlatform`·`ChromeStyleKind`·`DockFactoryDiag`·`DocumentAreaClosed`·`DocumentChromeState`·`DocumentSnapshot`·`ExtensionPanelTool`·`IContentLoadReporter`·`IDocumentViewFactory`·`IDocumentZoomHost`·`ILoadToken`·`IMonitorProvider`·`IPressTimeSource`·`IShellCommands`·`ISnapAssistOverlay`·`ISnapOverlay`·`IWindowHostCommands`·`IWindowTabJoinSurface`·`LayoutAutoSaver`·`LayoutGroupCodec`·`LayoutIndex`·`LayoutIndexItem`·`LayoutLibrary`·`LayoutModeGate`·`LayoutPreset`·`LayoutSerializer`·`LayoutSnapshot`·`LayoutTemplates`·`LegacyKindJsonConverter`·`LegacyKindListJsonConverter`·`LegacyWindowKinds`·`LoadStateInfo`·`MagnetMdiLayoutManager`·`MagnetSnap`·`ManagedLayerFirst`·`ManagedSnapDrag`·`ManagedWindowHostCommands`·`MdiDragLimit`·`MdiGrabZone`·`MdiGroupSnapshot`·`MdiMoveLight`·`MdiSnapDrag`·`MdiTabGroup`·`MdiTabGroupChange`·`MdiTabGroupDock`·`MdiTabJoinDrag`·`MdiTileMinSize`·`MdiVisibilityGuard`·`MonitorInfo`·`MonitorSelection`·`MoveShadowMode`·`PanelArea`·`PanelAreaNames`·`PanelCorner`·`PanelCornerOwnership`·`PanelCornerRules`·`PanelCornerService`·`PanelDocumentDock`·`PanelEdge`·`PanelEdgeNames`·`PanelFeatureGate`·`PanelJoinDrag`·`PanelMoveKind`·`PanelMoveOption`·`PanelMoveScope`·`PanelPlacement`·`PanelPositionOps`·`PanelTabStripDrop`·`PanelTabStripVisibility`·`PanelsSnapshot`·`PlacementRecovery`·`PocDockFactory`·`PocDocument`·`RecoveryDebounce`·`RecoveryPlan`·`RecoveryWindow`·`RestoreViewDeferral`·`SdiRedockOutcome`·`SdiRedockPolicy`·`SdiResetLayout`·`SdiResetWindow`·`ShellArrange`·`SnapAssistCandidate`·`SnapAssistEndReason`·`SnapAssistHost`·`SnapAssistScope`·`SnapAssistSession`·`SnapAssistSource`·`SnapAssistView`·`SnapAssistZone`·`SnapBarCell`·`SnapBarTile`·`SnapCellRatio`·`SnapCorner`·`SnapFlyoutState`·`SnapKeyDirection`·`SnapKeyboardCommands`·`SnapLayout`·`SnapLayoutCatalog`·`SnapOverlayHost`·`SnapZone`·`SnapZoneContext`·`SnapZoneKind`·`SnapZoneResolver`·`SplitMergeService`·`SplitPaneInfo`·`TabJoinDwellGate`·`TabJoinKind`·`TabJoinRules`·`TabJoinTarget`·`TabSlotMarker`·`TaskbarTabDrag`·`TitleDragRestore`·`TruncatedCorner`·`WindowCommands`·`WindowDisplay`·`WindowHostCommand`·`WindowLoadState`·`WindowMenuAction`·`WindowMenuFacts`·`WindowMenuKind`·`WindowMenuOps`·`WindowMenuRules`·`WindowMenuShowState`·`WindowMenuTarget`·`WindowMinSize`·`WindowSnapshot`·`WindowTabJoinService` |
| [16 셸·테마](16_셸_테마.md) · [2](16_셸_테마_2.md) · [3](16_셸_테마_3.md) · [4](16_셸_테마_4.md) · [5](16_셸_테마_5.md) · [6](16_셸_테마_6.md) | `ApplyParts`·`BackgroundImageFit`·`BuiltinThemes`·`BusyTitleOnly`·`CtrlWheelMode`·`DepthDiag`·`DepthProbeHost`·`DesignEffectKind`·`DesignEffectSpec`·`DesignEffectsApplier`·`DesignElementSpec`·`DesignLayer`·`DesignPropKind`·`DesignPropSpec`·`DesignTarget`·`DesignThemeDefinition`·`DesignThemeResolver`·`DesignThemes`·`DeviceClass`·`FavoriteBarClick`·`FavoriteBarPosition`·`IThemeDesignPolicy`·`MotionClip`·`MotionDirection`·`MotionEffect`·`MotionEffects`·`MotionLevel`·`MotionPlacement`·`MotionPlatform`·`MotionState`·`MotionSwitchSources`·`PanelFeatureMode`·`PanelFeatureRules`·`RestoreViewCreation`·`SingleWindowPlatformFix`·`SnapSdiMode`·`SnapSdiOwner`·`TabletUiMode`·`ThemeApplier`·`ThemeBase`·`ThemeCatalog`·`ThemeDefinition`·`ThemeDesignApplier`·`ThemeElements`·`ThemeMode`·`ThemeTokens`·`Theming.MotionPreference`·`TitleTabCloseMode`·`TitleTabDisplay`·`UiKeyNames`·`UiSettings`·`UiSettingsDto`·`UiStyle`·`UiStyleRules`·`WindowOverviewHost` |
| [17 셸·뷰모델](17_셸_뷰모델.md) · [2](17_셸_뷰모델_2.md) · [3](17_셸_뷰모델_3.md) · [4](17_셸_뷰모델_4.md) · [5](17_셸_뷰모델_5.md) · [6](17_셸_뷰모델_6.md) | `AboutViewModel`·`AppMonitorViewModel`·`AppearancePageViewModel`·`CompactModeViewModel`·`DesignChoice`·`DesignEffectRow`·`DesignThemeCard`·`DesignThemeViewModel`·`ExplorerTool`·`ExtensionSettingsPageViewModel`·`FavoriteBarViewModel`·`FavoriteItem`·`ISettingsRootView`·`ISystemViews`·`InquiryListViewModel`·`InquiryRecord`·`InquiryRow`·`InquiryStore`·`InquiryViewModel`·`LanguagePageViewModel`·`LayoutBackupViewModel`·`LayoutManagerViewModel`·`LayoutPageViewModel`·`LayoutTemplatePickerViewModel`·`LocalizedOption`·`LogTool`·`LogViewerViewModel`·`MainViewModel`·`MobileNavItem`·`MobileNavTab`·`MobileNavViewModel`·`MonitorItemViewModel`·`MonitorMenuViewModel`·`NotificationItem`·`NotificationPanelViewModel`·`NotifyBadgeViewModel`·`OpenWindowListViewModel`·`OpenWindowSlot`·`SdiItem`·`SettingsCategoryId`·`SettingsCategoryItem`·`SettingsEntry`·`SettingsInventory`·`SettingsPageViewModel`·`SettingsPanelViewModel`·`SettingsWindowViewModel`·`ShellContext`·`ShellExtrasViewModel`·`SystemHost`·`SystemInfo`·`SystemMenuViewModel`·`SystemPageViewModel`·`SystemThemePairViewModel`·`SystemView`·`ThemeDesignElement`·`ThemeDesignRow`·`ThemeDesignViewModel`·`ThemeEditorViewModel`·`ThemeTokenRow`·`TitleStripViewModel`·`UiStyleViewModel`·`WindowMenuViewModel`·`WindowPageViewModel` |
| [18 셸·공통](18_셸_공통.md) · [2](18_셸_공통_2.md) · [3](18_셸_공통_3.md) · [4](18_셸_공통_4.md) | `App`·`AutomationBridge`·`BackDismissal`·`BusyHooks`·`BusyScope`·`BusyScopeInfo`·`BusyService`·`DeviceIdiom`·`DeviceTraits`·`DispatcherBusyClock`·`DockStrings`·`EmbeddedTourCatalogSource`·`FeatureEntry`·`FittedFlyout`·`IBusyClock`·`ITourCatalogSource`·`IViewRegistry`·`InputFormFactor`·`Loc`·`MenuIconBitmap`·`MenuLabel`·`ModalScope`·`PerfProbe`·`PinchZoom`·`PlatformKind`·`RemoteCommandRouter`·`RemoteCommands`·`RemoteControlServer`·`RenderInfo`·`SettingsInput`·`ShellExitSave`·`ShellPlatform`·`ShellStartup`·`ShortcutCatalog`·`ShortcutEntry`·`SystemDialogHost`·`TouchToolTipGuard`·`TourCatalog`·`TourCatalogData`·`TourConditions`·`TourController`·`TourInputGate`·`TourMenuRowRules`·`TourModes`·`TourPlan`·`TourPlatforms`·`TourScope`·`TourStep`·`TourTargets`·`TrExtension`·`TrayMenuModel`·`UiDeferred`·`UiIconGeometry`·`ViewRegistry` |
| [19 화면조립](19_화면조립.md) · [2](19_화면조립_2.md) · [3](19_화면조립_3.md) · [4](19_화면조립_4.md) | `AboutView`·`AppMonitorView`·`AppearancePage`·`ChangelogView`·`ChromeButtons`·`ChromeInactiveStyles`·`ChromeLogo`·`DefaultDocumentViewFactory`·`DepthPrewarm`·`DepthTransitions`·`DesignThemePanel`·`DocumentPrewarm`·`DocumentTabKeepAlive`·`DocumentViewLocator`·`EscCloseInput`·`FavoriteBarView`·`FavoriteListView`·`GridCellStrokes`·`GridColumnDrafts`·`GridDenseTarget`·`GridDocumentViewModel`·`GridLayoutProbe`·`GridRow`·`GridRowField`·`GridRowTextColumn`·`GridViewPool`·`InquiryListView`·`InquiryView`·`LanguagePage`·`LayoutBackupView`·`LayoutManagerView`·`LayoutPage`·`LogViewerView`·`MainTitleBar`·`MainView`·`MdiMoveLightener`·`MenuIcon`·`MobileNavView`·`MoreWindowsView`·`NarrowToolChrome`·`NotificationPanelView`·`OptionComboWidth`·`PanelPositionMenu`·`PdApp`·`PdDataGrid`·`PdDataGridStyles`·`PdTextColumn`·`PdViewRegistry`·`PinnedDockNoWindowTheme`·`RestartRequiredView`·`RootSafeRecyclingDataTemplate`·`SdiTitleBar`·`SettingsView`·`ShellStatusBar`·`ShortcutBindings`·`SnapAssistCard`·`SnapAssistLayer`·`SnapAssistPicker`·`SnapAssistThumbnail`·`SnapBarCells`·`SnapCellGlyph`·`SnapFlyoutHover`·`SnapLayoutBar`·`SnapLayoutFlyout`·`SnapOverlayLayer`·`SystemPage`·`SystemViews`·`TabFocusScope`·`ThemeDesignPanel`·`ThemeEditorView`·`UiStyleTransition`·`UpdateCheckView`·`WindowIcon`·`WindowKeyGestures`·`WindowOverview3D`·`WindowPage`·`WindowSystemMenu`·`WindowTitleMenu`·`WindowTransitions`·`WindowViewPool`·`ZoomDecorator` |

## 통계

- PublicAPI 줄(`#` 줄 제외) 6395 · 형식 547 · 멤버 5806 · 설명 없는 멤버 3001.
