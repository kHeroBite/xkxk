<!-- 별별UI 소비자 문서 진입점 — 별별UI 를 쓰는 다른 솔루션의 개발자·AI 가 처음 여는 문서 -->
# 별별UI 소비자 문서

- 상태: 1.0 판(1.0.1). 공개 API 는 출시(Shipped) 표면이다.
- 최종 갱신일: 2026-12-04
- 대상: 별별UI(XKXK 제품군 공용 UI 프레임워크, Avalonia 기반)를 자기 솔루션에 넣어 쓰는 개발자와 그 솔루션에서 일하는 AI 에이전트.

이 폴더는 별별UI 를 **쓰는 쪽**을 위한 문서다. 별별UI 자체를 고치는 사람의 설계 문서는 영역의 `plan/` 에 있으며, 쓰는 쪽은 그 문서를 읽지 않아도 된다.

## 문서 표

| 문서 | 내용 | 언제 읽나 |
|---|---|---|
| [01_시작하기.md](01_시작하기.md) | 층 구성·참조 방법, 빌더·모듈·서비스·진단, Avalonia 앱 연결, 쓰면 안 되는 것(제거된 옛 접근자 포함) | 처음 붙일 때 |
| (01 의 6.1절) | 호스팅 라이브러리 공개 진입점 7형식(`DesktopHost`·`BrowserHost`·`XkxkAndroidApplication<TApp>` 등)으로 앱 띄우기 | 데스크톱·브라우저·Android 실행 프로젝트를 만들 때 |
| [02_확장_메뉴명령아이콘.md](02_확장_메뉴명령아이콘.md) | 아이콘·명령·메뉴 레지스트리, 예약 접두어, 등록 정책, 진단 대역, 한계, 예정 기능 | 메뉴·명령·아이콘을 더하거나 셸 기본 메뉴를 바꿀 때 |
| [03_AI_활용안내.md](03_AI_활용안내.md) | AI 에이전트가 자기 지침에 복사해 둘 규칙 블록, 작업 절차, 예제, 진단 대응표 | AI 가 별별UI 코드를 쓰기 전에 |
| [04_확장_창.md](04_확장_창.md) | 이번 판 변경 알림, 창 레지스트리 등록, 강타입 등록(뷰모델·뷰·인자 형식 6 오버로드)과 창 문맥, 열기·별칭, 저장한 배치 호환, 모르는 창 동작, 진단, 한계 | 자기 창 종류를 더하거나 창을 열 때 |
| [05_확장_테마글꼴기능.md](05_확장_테마글꼴기능.md) | `ConfigureTheme`·`ConfigureFonts`·`ConfigureShell` 사용 예, 기본값 불변, 셸 기능 6종과 꺼짐 의미, 글꼴 크기 저장값 우선, 진단 XKUI0601~0605, 한계 | 토큰·글꼴을 바꾸거나 셸 기능을 끌 때 |
| [06_확장_문구설정독저장소.md](06_확장_문구설정독저장소.md) | 문구 레지스트리(`AddJson`·`Override`·`AddLanguage`)·설정 페이지 레지스트리(`AddPage`·`Hide`)·독 패널 레지스트리(`AddPanel`·`UiDockSide`)·`ConfigureStorage`, 기본값 불변, 진단 XKUI0701~1002, 한계 | 문구·언어를 더하거나 설정 창·독에 자기 화면을 넣거나 저장소·로그 싱크를 바꿀 때 |
| [07_템플릿으로_시작하기.md](07_템플릿으로_시작하기.md) | 로컬 피드 만들기, `dotnet new xkxkui` 로 새 데스크톱 앱 만들기, 접근자 대신 `XkxkUi.Current` | 새 앱을 처음 만들 때 |
| [08_매니페스트로_등록하기.md](08_매니페스트로_등록하기.md) | `*.xkxkui.json` 매니페스트와 소스 생성기로 명령·메뉴·창·아이콘·문구 등록, 스키마, `@` 참조, 등록 순서, 진단 XKUIGEN, 한계 | 등록 코드를 JSON 선언으로 옮길 때 |
| [09_MCP_서버.md](09_MCP_서버.md) | MCP 서버 `xkxkui-mcp` 설치·실행(`dnx`·dotnet tool), nuget.config 견본, AI 도구 연결(`.mcp.json`), 도구 6종 입출력, 한계 | AI 도구(Claude Code 등)에 별별UI 문서·API·진단을 연결할 때 |
| [10_판_호환_변경기록.md](10_판_호환_변경기록.md) | 판 번호 규칙, 1.0.1 패키지 12개 목록, 공개 API 호환 원칙, 판 올리는 순서, 변경 기록, 문제 해결 | 판을 정하거나 올릴 때, 사내 피드 restore 가 실패할 때 |
| [api/README.md](api/README.md) | 공개 API 명세(생성물). 공개 형식·멤버·설명, 호환 규칙 요약, 진단 코드 표 | 정확한 이름·서명·반환값을 확인할 때 |

## 읽는 순서

- **MCP 서버**: AI 도구에 별별UI MCP 서버(`xkxkui-mcp`)를 연결하면 AI 가 이 문서 검색·공개 API 조회·진단 설명·매니페스트 검증을 도구로 직접 한다. 서버 안에 같은 판의 이 문서가 들어 있어 판이 어긋나지 않는다. 연결 방법은 [09_MCP_서버.md](09_MCP_서버.md) 에 있다.
- **AI 에이전트**: [03_AI_활용안내.md](03_AI_활용안내.md) → [api/README.md](api/README.md) → 작업에 맞는 [01_시작하기.md](01_시작하기.md)·[02_확장_메뉴명령아이콘.md](02_확장_메뉴명령아이콘.md)·[04_확장_창.md](04_확장_창.md)·[06_확장_문구설정독저장소.md](06_확장_문구설정독저장소.md) 절.
- **사람 개발자**: 새 앱이면 [07_템플릿으로_시작하기.md](07_템플릿으로_시작하기.md) 부터 → [01_시작하기.md](01_시작하기.md) → [02_확장_메뉴명령아이콘.md](02_확장_메뉴명령아이콘.md) → [04_확장_창.md](04_확장_창.md) → 필요할 때 [api/README.md](api/README.md).
- 이름이 문서와 명세에서 다르게 보이면 **명세(api/)가 맞다.** 명세는 실제 공개 표면 목록에서 기계로 만든다.

## 공개 범위

- 권장 진입점은 네임스페이스 `xkxk.frameworks.ui.shell.Framework` 의 확장점이다. 빌더의 `ConfigureTheme`·`ConfigureFonts`·`ConfigureShell`·`ConfigureStorage`, 모듈과 아이콘·명령·메뉴·창·문구·설정·독 레지스트리가 여기에 든다. 새 기능도 이 확장점으로 연다.
- 라이브러리의 public 형식은 전부 공개 API 목록 파일(`PublicAPI.Unshipped.txt`·`PublicAPI.Shipped.txt`)로 고정돼 있고, 명세 [api/README.md](api/README.md) 에 실린다. 목록 밖 공개 표면 변경은 빌드 오류가 되므로(RS0016·RS0017) 호환이 보장된다.
- 셸 뷰모델·도킹·테마 등 확장점 밖 public 형식은 고급·내부 구현용이다. 호환은 보장되지만 직접 의존은 권하지 않는다. 확장점 형식이 이런 형식을 돌려주는 경우(예 `IUiAppContext.Settings`·`IUiAppContext.Themes`)도 같다.
- 진단판 전용 형식(`PublicAPI/diagnostics/` 목록, `PD_DIAGNOSTICS` 빌드에만 있음)은 제품판에 없으므로 의존하지 않는다. 명세(api/)에도 싣지 않는다.

## 현재 상태

- 판: 1.0 판(1.0.1). 공개 API 는 출시(Shipped) 표면이다. 1.0.1 은 1.0.0 과 공개 API 가 같고, 사내 피드 패키지가 제품용 채널(`prod`)로 만들어져 디버그 표시가 기본으로 꺼진다(변경 내용은 [10_판_호환_변경기록.md](10_판_호환_변경기록.md) 5절). 별별UI 는 공개 API 를 바꿀 때 **추가만** 하는 원칙(아래 호환 규칙)을 지킨다.
- 공개 표면은 공개 API 목록 파일(`PublicAPI.Shipped.txt`)이 있는 프로젝트 전부다. 순수 UI(`xkxk.frameworks.ui`)·데이터(`xkxk.frameworks.ui.data`)·글꼴(`xkxk.frameworks.ui.fonts`)·셸(`xkxk.frameworks.ui.shell`)·화면 조립(`xkxk.frameworks.ui.views`)·호스팅(`xkxk.frameworks.ui.hosting.desktop`·`.browser`·`.android`)이 여기에 든다(B16 확대). 명세(api/)는 이 목록에서 만든다.
- 화면 층의 강타입 창 등록 클래스 `UiWindowViewRegistration` 은 명세 [api/README.md](api/README.md) 의 창 장에 실려 있다. 사용 예는 [04_확장_창.md](04_확장_창.md) 3절에 있다.
- 호스팅 라이브러리의 공개 진입점 7형식(`DesktopHost`·`DesktopHostOptions`·`BrowserHost`·`BrowserHostOptions`·`XkxkAndroidApplication<TApp>`·`XkxkMainActivity`·`AndroidHostOptions`)도 명세의 호스팅 장에 실려 있다. 사용법은 [01_시작하기.md](01_시작하기.md) 6.1절에 있다.
- 데모 창·데모 열기 명령은 셸이 아니라 저장소의 시험대 모듈이 등록한다. 소비 앱에는 없다([04_확장_창.md](04_확장_창.md) 변경 알림).
- AOT 호환: 프레임워크·호스팅 프로젝트는 `IsAotCompatible` 을 켜며, 트리밍·AOT 경고는 0 이다(B16 실측 — 웹·Android 진단판·제품판 Release 4판 warning IL 0). 공개 API 고정: PublicAPI 분석기 경고(RS0016·RS0017 등)를 오류로 올려 목록 파일에 없는 공개 표면 변경은 빌드가 실패한다(B16).
- 대상 런타임은 .NET 11(`net11.0`), UI 는 Avalonia 12.1.4·Dock.Avalonia 12.1 이다. 호스트는 데스크톱·브라우저(WebAssembly)·Android 세 가지가 있다.

## 얻는 방법

- **저장소 참조**: XKXK 모노레포를 받아 `frameworks/ui/src/xkxk.frameworks.ui.shell/xkxk.frameworks.ui.shell.csproj` 를 자기 프로젝트에서 ProjectReference 로 참조한다. 자세한 절차는 [01_시작하기.md](01_시작하기.md) 에 있다.
- **로컬 피드 패키지**: 저장소에서 만든 로컬 피드의 nupkg 를 PackageReference 로 쓴다. 아래 "패키지로 쓰기" 절을 따른다.
- **사내 피드 패키지**: 사내 NuGet 피드(서버 GitLab)에 게시된 패키지를 쓴다. 아래 "사내 피드로 쓰기" 절을 따른다. 1.0.1 패키지 12개가 게시돼 있어 별별UI 저장소가 없는 다른 제품은 이 길을 쓴다(새 앱은 [07_템플릿으로_시작하기.md](07_템플릿으로_시작하기.md)). 참조 방법은 로컬 피드와 같다.

## 패키지로 쓰기

- 피드: 별별UI 저장소에서 `bash tools/pack_local.sh` 를 실행하면 라이브러리 8개가 두 로컬 피드에 같은 판(현재 `1.0.1`)으로 만들어진다. 제품판은 `frameworks/ui/artifacts/feed`, 진단판(원격 진단 명령 포함, 시험 전용)은 `frameworks/ui/artifacts/feed-diag` 다. 소비 제품은 제품판 피드를 쓴다. 웹 호스트가 쓰는 패치판 `Avalonia.Browser` 12.1.4-pd.1 도 두 피드에 함께 들어 있다.
- nuget 소스: 자기 솔루션의 `nuget.config` 에 피드 폴더와 nuget.org 를 소스로 넣는다.

```xml
<configuration>
  <packageSources>
    <add key="xkxk-ui-local" value="<저장소>/frameworks/ui/artifacts/feed" />
    <add key="nuget.org" value="https://api.nuget.org/v3/index.json" />
  </packageSources>
</configuration>
```

- 참조: 데스크톱 앱이면 `xkxk.frameworks.ui.hosting.desktop` 과 `xkxk.frameworks.ui.views` 를 PackageReference 로 넣으면 나머지 층(`xkxk.frameworks.ui`·`.data`·`.fonts`·`.shell`)은 전이로 따라온다. 브라우저·Android 는 `xkxk.frameworks.ui.hosting.browser`·`xkxk.frameworks.ui.hosting.android` 를 쓴다. 판은 피드의 판과 같게 적는다.
- 로컬 피드 판 번호는 같은 번호로 다시 만들어질 수 있다. 피드를 다시 만들었으면 NuGet 캐시의 같은 판을 지우거나 격리 폴더(`RestorePackagesPath`)를 따로 두고 다시 restore 한다.
- 문서 위치: nupkg 안에 이 `docs/` 폴더가 그대로 들어 있다. `xkxk.frameworks.ui` 패키지만 싣고, restore 뒤 `<패키지 폴더>/xkxk.frameworks.ui/<판>/docs/README.md` 에서 읽는다. 저장소 밖을 가리키던 링크는 패키지 안 `docs/_repo/` 사본으로 바뀌어 있다.
- 트리밍 억제: 서드파티 DataGrid 의 트리밍 경고 억제가 셸 패키지 `buildTransitive/` 에 들어 있어 패키지로 쓰면 자동으로 적용된다. 저장소 참조(ProjectReference)로 쓸 때는 셸의 `buildTransitive/xkxk.frameworks.ui.shell.targets` 를 직접 Import 해야 같은 효과가 난다.
- 별별UI 저장소 안 시험대는 `-p:XkxkUiUsePackages=true`(빌드 스크립트는 환경변수 `PD_PKG=1`)로 같은 피드 패키지를 소비해 빌드된다. 쓰는 쪽은 이 속성을 쓸 필요가 없다.

## 사내 피드로 쓰기

- 피드: 사내 피드에는 제품판만 올라간다(진단판은 시험 전용이라 게시하지 않는다). 라이브러리 8개·생성기·템플릿·MCP 서버와 패치판 `Avalonia.Browser` 12.1.4-pd.1 이 같은 피드에 있다(목록은 [10_판_호환_변경기록.md](10_판_호환_변경기록.md) 2절). 판은 로컬 피드와 같은 번호다.
- 사내 피드는 사내망 HTTP 서버라 내부망에서만 쓴다. NuGet 이 HTTP 소스를 거부하므로 nuget.config 의 사내 소스 한 줄에만 `allowInsecureConnections="true"` 를 넣는다(아래 예). nuget.org 등 다른 소스에는 넣지 않는다. 템플릿 설치(`dotnet new install`)는 이 속성과 무관하게 HTTP 소스를 막으므로 `--force` 를 붙인다.
- 피드 주소와 읽기용 사용자 이름은 배포 담당에게 받는다. 이 문서에는 주소·토큰 값을 적지 않는다.
- 읽기 토큰은 파일에 쓰지 않고 환경변수 `XKXK_FEED_READ_TOKEN` 으로 받는다. nuget.config 값은 `%이름%` 꼴로 환경변수를 읽는다(NuGet 3.4 이상, 출처 https://learn.microsoft.com/nuget/reference/nuget-config-file). 정의되지 않은 변수는 글자 그대로 남아 인증이 실패하므로 restore 전에 변수를 설정한다.
- nuget 소스: 자기 솔루션의 `nuget.config` 에 nuget.org 와 사내 피드를 넣는다. `<clear />` 는 사용자·머신 수준 설정의 다른 소스가 섞이지 않게 하고, `packageSourceMapping` 은 별별UI 패키지를 사내 피드에서만 받게 한다. 이 견본은 [07_템플릿으로_시작하기.md](07_템플릿으로_시작하기.md) 1절·[09_MCP_서버.md](09_MCP_서버.md) 2절·MCP `new_project_guide` 와 같은 하나의 견본이다.

```xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="nuget.org" value="https://api.nuget.org/v3/index.json" />
    <!-- 사내망 HTTP 피드: 이 항목에만 allowInsecureConnections 를 둔다 -->
    <add key="xkxk-feed" value="<배포 담당이 알려 준 피드 주소>" allowInsecureConnections="true" />
  </packageSources>
  <packageSourceCredentials>
    <xkxk-feed>
      <add key="Username" value="<배포 담당이 알려 준 사용자 이름>" />
      <add key="ClearTextPassword" value="%XKXK_FEED_READ_TOKEN%" />
    </xkxk-feed>
  </packageSourceCredentials>
  <packageSourceMapping>
    <packageSource key="xkxk-feed">
      <package pattern="xkxk.frameworks.ui*" />
      <package pattern="Avalonia.Browser" />
    </packageSource>
    <packageSource key="nuget.org">
      <package pattern="*" />
    </packageSource>
  </packageSourceMapping>
</configuration>
```

- 참조: PackageReference 와 판 적기는 위 "패키지로 쓰기" 절과 같다. 로컬 피드에서 사내 피드로 옮길 때는 nuget.config 의 소스만 바꾼다.
- 같은 판 번호가 로컬 피드와 사내 피드에 함께 있으면 어느 쪽에서 받았는지 섞일 수 있다. 사내 피드로 옮긴 뒤에는 NuGet 캐시의 같은 판을 지우거나 격리 폴더(`RestorePackagesPath`)를 새로 두고 restore 한다.
- 토큰이 든 nuget.config 를 저장소에 올리지 않는다. 위 예처럼 환경변수 참조만 적은 파일은 올려도 된다.

## 호환 규칙 요약

- 공개 API 는 지우지 않고, 서명을 바꾸지 않고, 의미를 바꾸지 않는다. 새 기능은 멤버·옵션 속성·열거형 값을 **더하는 것**으로만 연다.
- 새 설정은 메서드 매개변수가 아니라 옵션 객체(예 `XkxkUiBuilderOptions`·`UiCommandOptions`·`UiMenuItemOptions`)의 기본값 있는 속성으로 들어온다. 그래서 소비자는 옵션 람다로 필요한 값만 채우면 다음 판에서도 그대로 컴파일된다.
- 소비자가 구현하라고 연 확장점은 추상 클래스 두 개(`UiModule`·`UiIconProvider`)뿐이다. 인터페이스(`IUiAppContext`·`IUiModuleContext`·레지스트리 인터페이스 등)는 프레임워크만 구현하며, 소비자가 구현하면 멤버가 늘어나는 다음 판에서 깨진다.
- 저장소 공통 원칙 원문은 [저장소 공개 API 호환 원칙](../../../docs/standards/02_공개API_호환원칙.md) 이다(저장소 안에서만 열린다).

## 갱신 규칙

- `api/` 아래 파일은 생성물이다. 손으로 고치지 않는다. 별별UI 저장소에서 `python3 -B tools/gen_api_docs.py` 로 다시 만든다.
- 이 폴더의 수기 문서(README·01~10)는 공개 API 가 바뀌는 작업에서 함께 고친다. 별별UI 저장소의 검사기(`bash test/framework/verify_framework.sh --stage docs`)가 문서에 적힌 공개 형식·멤버·진단 코드·ID 를 실제 공개 표면과 대조해 낡은 이름을 잡는다.
- 쓰는 쪽에서 문서와 실제 동작이 다른 것을 발견하면 별별UI 저장소 관리자에게 알린다. 쓰는 쪽에서 이 폴더를 고치지 않는다.
