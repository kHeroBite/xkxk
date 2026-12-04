<!-- 별별UI MCP 서버(xkxkui-mcp) 소비자 안내 — 설치·실행·nuget.config·도구 6종·AI 도구 연결·한계 -->
# 09 MCP 서버 — AI 도구에 별별UI 문서·API·진단을 연결하기

- 상태: 1.0 판(1.0.1). MCP 서버 패키지 `xkxk.frameworks.ui.mcp` 1.0.1 이 사내 피드에 있다(1.0.0 도 남아 있다). 1.0.1 은 B24-4 블라인드 소비 시험에서 찾은 결손 4건을 고쳤고, 이 문서(09)와 [10_판_호환_변경기록.md](10_판_호환_변경기록.md) 를 임베디드 문서에 넣었다.
- 최종 갱신일: 2026-12-04
- 대상: 별별UI 를 쓰는 솔루션에서 Claude Code 같은 AI 도구를 쓰는 개발자와 그 AI 에이전트.
- 함께 읽을 문서: [문서 진입점](README.md) · [AI 활용 안내](03_AI_활용안내.md) · [템플릿으로 시작하기](07_템플릿으로_시작하기.md) · [판·호환·변경 기록](10_판_호환_변경기록.md)

## 1. 무엇인가

- 별별UI MCP 서버는 AI 도구가 별별UI 를 정확히 쓰도록 문서·공개 API 명세·진단 설명·매니페스트 검증·새 프로젝트 안내·판 정보를 내주는 도구다. MCP(Model Context Protocol)의 stdio 서버로 돈다.
- 명령 이름은 `xkxkui-mcp`, 패키지는 `xkxk.frameworks.ui.mcp`, 대상은 .NET 11(`net11.0`)이다. dotnet tool 패키지라 따로 설치하지 않고 `dnx` 로 바로 돌릴 수 있다.
- 데이터는 패키지 안에 들어 있다. 이 `docs/` 폴더 전체(공개 API 명세 `api/` 포함), 라이브러리 공개 API 목록, 매니페스트 생성기의 진단 목록이다. 그래서 MCP 서버 판과 문서 판이 항상 같고, 서버는 네트워크에 접속하지 않는다.
- 도구 6종은 모두 읽기 전용이다. 파일을 쓰거나 고치지 않는다.

## 2. 준비 — nuget.config

MCP 서버는 사내 피드에서 받는다. 사내 피드는 사내망 HTTP 서버라 아래 두 가지를 지킨다.

- `allowInsecureConnections="true"` 는 사내 소스(`xkxk-feed`) 한 줄에만 넣는다. nuget.org 등 다른 소스에는 넣지 않는다. 이 속성이 없으면 restore·`dnx`·`dotnet tool install` 이 HTTP 소스를 거부한다.
- 읽기 토큰은 파일에 쓰지 않고 환경변수 `XKXK_FEED_READ_TOKEN` 으로 넘긴다. 피드 주소와 읽기용 사용자 이름은 배포 담당에게 받는다.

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

- 이 견본은 [README.md](README.md) "사내 피드로 쓰기"·[07_템플릿으로_시작하기.md](07_템플릿으로_시작하기.md) 1절·MCP `new_project_guide` 와 같은 하나의 견본이다. `packageSourceMapping` 은 별별UI 패키지를 사내 피드에서만 받게 한다.

## 3. 설치·실행

### 3.1 dnx 로 바로 실행(권장)

```bash
export XKXK_FEED_READ_TOKEN=<읽기 토큰>
dotnet dnx xkxk.frameworks.ui.mcp@1.0.1 --yes --configfile nuget.config
```

- `dnx` 는 .NET 10 SDK 이상에 있다. 처음 실행 때 패키지를 받아 두고 다음부터는 캐시를 쓴다.
- `--configfile` 로 위 nuget.config 를 준다. 실측(2026-12-04, .NET SDK 11.0.100, 1.0.0 판)에서 저장소 밖 빈 폴더·격리 캐시로 이 명령이 rc 0 이었고 받는 데 18.8초가 걸렸다.
- 서버가 뜨면 표준 입력으로 MCP 메시지를 기다린다. 사람이 직접 칠 일은 없고 AI 도구가 띄운다(4절).

### 3.2 dotnet tool 로 설치

```bash
dotnet new tool-manifest
dotnet tool install xkxk.frameworks.ui.mcp --version 1.0.1 --configfile nuget.config
dotnet tool run xkxkui-mcp
```

- 솔루션 폴더에 도구 목록(`.config/dotnet-tools.json`)을 두면 팀이 같은 판을 쓴다. 판은 별별UI 라이브러리 판과 같게 맞춘다.

### 3.3 자체 확인

- `xkxkui-mcp --self-test` 는 자기 자신을 서버로 띄워 initialize·tools/list·도구 6종을 불러 보고 rc 0(통과)·1(실패)을 낸다.
- `xkxkui-mcp --version` 은 판을 찍는다.

## 4. AI 도구에 연결

### 4.1 Claude Code

솔루션 루트에 `.mcp.json` 을 두면 그 폴더에서 연 Claude Code 가 서버를 띄운다.

```json
{
  "mcpServers": {
    "xkxkui": {
      "type": "stdio",
      "command": "dotnet",
      "args": ["dnx", "xkxk.frameworks.ui.mcp@1.0.1", "--yes", "--configfile", "nuget.config"]
    }
  }
}
```

- 명령으로 등록하려면 아래를 쓴다. 등록 형식 출처는 https://code.claude.com/docs/en/mcp 다.

```bash
claude mcp add --scope project xkxkui -- dotnet dnx xkxk.frameworks.ui.mcp@1.0.1 --yes --configfile nuget.config
```

- `.mcp.json` 에는 토큰 값을 적지 않는다. Claude Code 를 띄우기 전에 셸에서 `XKXK_FEED_READ_TOKEN` 을 설정해 두면, 서버를 띄우는 `dotnet` 이 그 환경을 받아 nuget.config 의 `%XKXK_FEED_READ_TOKEN%` 을 읽는다.
- dotnet tool 로 설치했으면 `"command": "dotnet", "args": ["tool", "run", "xkxkui-mcp"]` 로 바꾼다.

### 4.2 다른 MCP 클라이언트

- stdio 서버를 띄울 수 있는 MCP 클라이언트면 같은 명령(`dotnet dnx xkxk.frameworks.ui.mcp@1.0.1 --yes --configfile nuget.config`)을 서버 명령으로 넣는다.
- 서버는 표준 출력에 MCP 메시지만 쓰고 로그는 표준 오류로 보낸다.

## 5. 도구 6종

결과는 모두 JSON 문자열이다. 키 이름은 소문자 밑줄 꼴이다.

| 도구 | 인자 | 결과 | 쓰는 때 |
|---|---|---|---|
| `search_docs` | `query`(낱말, 공백으로 여러 개), `limit`(기본 10, 1~50) | `[{doc, heading, line, snippet}]` — 많이 맞는 줄이 앞 | 어느 문서 어느 절에 답이 있는지 찾을 때 |
| `get_api` | `name` — 형식(예 `IUiCommandRegistry`), 전체 이름, 형식.멤버(예 `UiCommandOptions.Title`) | `{name, found, doc, heading, section, member_rows, shipped, shipped_lines, packages, candidates}` | 정확한 서명·반환값·출시 여부를 확인할 때 |
| `explain_diagnostic` | `code` — 예 `XKUIGEN006`·`RS0016` | `{code, found, severity, title, fix, doc, source, mentions[]}` | 빌드·실행 진단 코드의 뜻과 고치는 법을 볼 때 |
| `validate_manifest` | `json`(본문) 또는 `path`(파일·폴더), `rootNamespace`(기본 XkxkUiApp), `culture`(기본 ko) | `{ok, generated, files[], diagnostics[{id, severity, message, file, line, column}], error}` | `*.xkxkui.json` 을 빌드 전에 검사할 때 |
| `new_project_guide` | `host`(desktop·browser·android, 기본 desktop), `name`(기본 MyXkxkUiApp) | `{host, name, target_framework, template_available, commands[], package_references[], …}` 와 nuget.config 견본·피드 안내 | 새 앱을 만들 명령과 참조 패키지를 받을 때 |
| `get_version_info` | 없음 | `{version, packages[{id, version, role}], compat_rules[], mcp_sdk, embedded_docs}` | 함께 맞출 패키지 판과 호환 규칙을 볼 때 |

- `validate_manifest` 는 실제 매니페스트 소스 생성기를 돌려 빌드와 같은 규칙으로 판정한다. `ok` 는 Error 진단 0건이다. 폴더를 주면 그 아래 `*.xkxkui.json` 을 함께 검증한다(메뉴가 다른 파일의 명령을 가리킬 수 있어서다).
- 실측 예(2026-12-04, 1.0.0 판): 깨진 JSON 을 넣으면 `XKUIGEN001` 이 나오고, `get_version_info` 는 `version` 1.0.0 을 돌려줬다. `version` 은 서버 패키지의 판이다.
- 위 표는 1.0.1 기준이다. 1.0.1 에서 고친 것: `search_docs` 절마다 1건·제목·동의어 가중, `explain_diagnostic` 의 NU1302·NU1301·NU1101·CS0103 인식, `validate_manifest` 의 실제 줄·열과 JSON 경로 필드 `path`, `new_project_guide` 의 `templates@<판> --force` 꼴 명령([07_템플릿으로_시작하기.md](07_템플릿으로_시작하기.md) 2절), 시작 실패 때 표준 오류 안내와 rc 1, 임베디드 문서에 이 문서(09)와 [10_판_호환_변경기록.md](10_판_호환_변경기록.md) 포함. 목록은 [10_판_호환_변경기록.md](10_판_호환_변경기록.md) 5절 "1.0.1" 이다.
- 1.0.0 서버를 쓰고 있으면: `validate_manifest` 위치가 1행 1열로 나오므로 어느 항목인지는 메시지의 JSON 경로(예 `menus[1].commandId`)로 본다. `new_project_guide` 는 `templates::<판>` 꼴을 낸다(둘 다 동작하고 SDK 11 은 `::` 에 경고만 낸다). `search_docs` 로 09·10 을 찾을 수 없다. 서버 판을 1.0.1 로 올리면 모두 풀린다.

### 5.1 입출력 예

```text
요청: get_api(name = "UiCommandOptions.Title")
결과: {"name":"UiCommandOptions.Title","found":true,"doc":"docs/api/…","shipped":true, …}

요청: validate_manifest(json = "{ 깨진 JSON")
결과: {"ok":false,"diagnostics":[{"id":"XKUIGEN001","severity":"Error", …}], …}
```

- 위 결과는 모양을 보이려고 줄였다(`…`). 실제 값은 판과 문서에 따라 다르다.

## 6. AI 에이전트 작업 순서(권장)

1. `get_version_info` 로 판과 맞춰 쓸 패키지를 확인한다.
2. 새 앱이면 `new_project_guide` 로 명령·참조를 받는다.
3. 쓸 형식·멤버를 `search_docs` → `get_api` 로 찾는다. 명세에 없는 멤버는 쓰지 않는다.
4. 매니페스트를 썼으면 빌드 전에 `validate_manifest` 로 검사한다.
5. 빌드·실행 진단이 나오면 `explain_diagnostic` 으로 뜻과 고칠 곳을 본다.

## 7. 한계

- 사내 피드는 사내망 HTTP 서버라 내부망에서만 쓴다. 전송 구간이 암호화되지 않는다.
- MCP 규격 판은 서버 SDK(ModelContextProtocol 2.4.0)가 클라이언트와 협상한다. 별별UI 쪽에서 규격 판을 따로 고정하거나 확인한 것은 없다(시험 클라이언트는 2025-06-18 로 연결했다).
- 서버는 패키지에 든 문서·목록만 본다. 다른 판의 문서를 보려면 그 판의 서버를 띄운다.
- 리소스·프롬프트 같은 MCP 기능은 없다. 도구 6종만 있다.
- `dnx` 에 `NUGET_PACKAGES` 를 상대경로나 WSL 경로(`/mnt/c/…`)로 주면 `dnx`(NuGet) 단계에서 실패한다. 도구가 뜨기 전이라 MCP 메시지가 없고 AI 도구에는 "연결 실패" 로만 보인다. Windows 에서는 절대 Windows 경로(예 `C:\…`)를 쓰거나 이 변수를 비워 둔다.
- `PackageType McpServer`·`.mcp/server.json` 같은 MCP 등록부용 배포 형식은 쓰지 않는다.
