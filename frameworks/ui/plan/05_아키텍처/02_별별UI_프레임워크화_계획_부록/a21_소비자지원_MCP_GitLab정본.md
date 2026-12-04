<!-- 프레임워크화 계획 부록 a21 — B24 소비자 지원(문서·MCP 도구·사내 피드)과 GitLab 정본·러너·피드 직접 제어 설계 정본 -->
# 부록 a21 — 소비자 지원(MCP)·GitLab 정본

> 상태: 계획 확정·구현 진행(B24, B24-1 완료 41b0521 · B25 1.0.1 prod 채널 판 전환 §8.1) · 최종 갱신일: 2026-12-04 · 본문: `../02_별별UI_프레임워크화_계획.md` §6(외부 소비)
> 근거: 결정 UADR-0029(부록 `../../90_결정관리/02_결정기록_부록/u29_UADR-0029.md`), a4 Q1·Q2(2026-11-26 확정), a17(사내 피드·CI 게이트 설계 — 이 문서는 그 실행판), UADR-0015(소비자 문서)·UADR-0027(템플릿·1.0)·UADR-0028(매니페스트 생성기).
> 표기: 경로는 영역 루트(`frameworks/ui/`) 기준이다. 서버 계정·토큰·암호 값은 이 문서에 적지 않는다(주소·포트·이름만). 확인하지 못한 외부 사실은 "미확인" 으로 적는다.

## 1. 목적과 범위

- 사용자 원문(2026-12-04): "아직 별별UI를 사용하는곳은 없다. 다른 솔루션(예를들어 옆세션의 oops 등)에서 이제 사용할 예정이다. 그러므로 api명세나 매뉴얼 혹은 mcp등의 지원이 필요하다. gitlab도 너가 직접 컨트롤하라."
- 목적 ① 별별UI 를 처음 쓰는 제품의 개발자·AI 가 **문서·MCP 도구·사내 피드** 만으로 앱을 만든다. ② a17 이 사용자 조치로 남긴 GitLab 정본·러너·사내 피드(UTODO-0026~0028·0103, A23·A24)를 에이전트가 직접 끝낸다.
- 범위 밖: ohoops 저장소 수정, GitLab HTTPS 전환(UTODO-0111), 러너 Windows 서비스화(UTODO-0112), 공개 API 변경, 성능 측정, Pd 저장소 수정, MCP 리소스·프롬프트 기능.

## 2. 기술 타당성(2026-12-04 실측)

| 일 | 판정 | 수단 |
|---|---|---|
| 정본 원격 만들기·push | 가능 | 서버 관리(`ssh pd-server` → `docker exec gitlab gitlab-rails runner`)로 그룹 `xkxk` 생성·pd-front Maintainer 추가 → API 로 프로젝트 `xkxk/xkxk` 생성 → 원격 `gitlab` 추가 → `wt_lib.py push` 단독 |
| 운영 토큰 | 가능 | pd-front PAT(scope api, 1년) 발급. 값은 INFRA.md §10 에만(실측 수단은 gitlab-shell, §3.1) |
| GitHub 미러 | 가능 | GitLab push 미러(SSH, `auth_method=ssh_public_key`) → 미러 공개키를 `gh api repos/kHeroBite/xkxk/keys`(쓰기 배포 키)로 등록. Pd 와 같은 구성 |
| 러너 설치 | 가능(관리자 불필요) | 공식 `gitlab-runner-windows-amd64.exe` 를 사용자 폴더에 받아 사용자 프로세스로 실행 |
| 러너 등록 | 가능 | GitLab 16+ 방식 `POST /api/v4/user/runners`(runner_type=project_type, tag_list=xkxk-win-shell) → 러너 인증 토큰 → `gitlab-runner register --non-interactive` |
| pwsh | 가능(관리자 불필요) | PowerShell 7 공식 zip 을 사용자 폴더에 풀어 러너 프로세스 PATH 앞에 둔다 |
| CI verify | 가능 | push 로 파이프라인 생성 → `xkxk_ui_verify` success 를 API 로 확인 |
| 사내 피드 | 가능 | GitLab 프로젝트 NuGet 레지스트리(a17 §3.2). HTTP 소스라 사내 소스에 `allowInsecureConnections` 가 필요함을 B24-2 실측으로 확인(§5.1) |
| CI 변수 | 가능 | API `POST /projects/:id/variables`(masked) 로 `XKXK_FEED_*` 4키 |

- 실측 사실: GitLab CE 19.5.3(서버 172.10.74.2, rootless Docker 컨테이너), 웹 `http://172.10.74.2:8931`, SSH 2424. pd-front 키로 SSH 인증 성공. `gh` 로그인 계정이 xkxk 저장소 admin. Windows 사용자는 관리자가 아니고 `pwsh` 가 없다(powershell.exe 5.1 만).
- **사용자만 아는 값: 없음.** 자격증명은 에이전트가 기존 키(pd-front SSH·pd-server SSH·gh 로그인)로 새로 발급한다.
- 사용자에게는 보고만 한다: ① 서버 GitLab 에 그룹 `xkxk` 와 토큰이 생긴다 ② 정본이 GitLab 으로 바뀌어 이후 GitHub 는 미러다 ③ 러너는 Windows 로그온 동안만 돈다 ④ 피드는 HTTP 라 내부망 전용이다.

## 3. GitLab 구성(D-B24-1·3)

| 항목 | 값 |
|---|---|
| 그룹 | `xkxk`(비공개). pd-front 를 Maintainer 로 둔다. Pd 그룹 `pd` 와 분리한다 |
| 프로젝트 | `xkxk/xkxk`(비공개, 기본 브랜치 main, 보호 브랜치 기본값 = force push 금지) |
| 원격 이름·주소 | `gitlab` = `ssh://git@172.10.74.2:2424/xkxk/xkxk.git` |
| 정본 판정 | 영역 INFRA.md INFRA-FIELDS `git_canonical: gitlab`(루트 INFRA.md 는 symlink). 하네스 정본 원격 판정 순서(git_canonical → 이름 gitlab → origin)와 일치 |
| GitHub | `origin` = kHeroBite/xkxk(비공개). GitLab push 미러 대상으로만 남기고 fetch 용 원격은 유지. 직접 push 금지 |
| push 경로 | `wt_lib.py push` 단독(잠금·fetch·rebase·fast-forward). 강제 push·직접 `git push` 금지 |

- 저장소 경계(사용자 결정 2026-12-04, UADR-0029 ⑩):
  - "모노레포 유지하고 진행하라" — xkxk 는 GitLab 에서도 프로젝트 하나(`xkxk/xkxk`)인 모노레포다. 영역별 저장소로 나누지 않는다. 확장은 필요할 때 같은 그룹 `xkxk` 아래에 프로젝트를 더하고, 별별UI 를 독립 상품으로 낼 때 분리를 다시 검토한다.
  - "ohoops 는 별개 프로젝트니 분리되어야 한다" — ohoops 는 그룹 `xkxk`·저장소 `xkxk/xkxk` 에 넣지 않는다. 별별UI 는 사내 피드 패키지와 MCP 도구로만 쓴다.
  - "pd는 이제 사라지고 xkxk로 전환될 예정이다" — Pd 제품(업무 기능·서버·DB)은 앞으로 이 모노레포 영역(`modules/`·`apps/` 등)으로 옮겨 온다. 이전 작업은 B24 범위가 아니다.
  - 비교: 모노레포는 영역을 넘는 변경을 한 커밋으로 원자적으로 하고 이전 비용이 거의 없다. 분리는 권한·공개 범위를 저장소마다 줄 수 있고 저장소가 가볍다. 외부 공개·협업자가 없고 Pd 가 들어올 예정이라 원자적 변경 이점을 택했다. 대가는 GitLab 권한·공개 범위를 영역별로 나눌 수 없다는 점이다.

### 3.1 토큰

| 토큰 | 주체 | scope | 만료 | 둘 곳 |
|---|---|---|---|---|
| 운영 PAT | pd-front 본인(gitlab-shell `personal_access_token` 으로 발급) | api | 2027-12-04 | INFRA.md §10 |
| 피드 게시 | `xkxk/xkxk` 배포 토큰(사용자 이름 `xkxk-feed`) | read_package_registry·write_package_registry | 2027-12-03 | INFRA.md §10.1 `XKXK_FEED_PUSH_TOKEN`·CI masked 변수 |
| 피드 읽기 | `xkxk/xkxk` 배포 토큰(사용자 이름 `xkxk-feed`) | read_package_registry | 2027-12-03 | INFRA.md §10.1 `XKXK_FEED_READ_TOKEN`·CI masked 변수 |
| 러너 인증 | 러너 | — | 러너 등록 동안 | 러너 config.toml(사용자 폴더, 저장소 밖) |

- 실측 변경(2026-12-04 B24-1): 계획은 피드용 프로젝트 액세스 토큰 2개였다. 그러나 프로젝트 액세스 토큰은 토큰마다 봇 사용자 이름이 달라 `XKXK_FEED_USER` 키 1개로 두 토큰을 함께 쓸 수 없었다(401). 그래서 그 토큰은 폐기하고, 사용자 이름을 하나로 정할 수 있는 배포 토큰 2개로 바꿨다. 권한도 api 보다 좁은 패키지 레지스트리 권한뿐이다.
- 서버 관리(rails runner)는 미러 `ssh_known_hosts` 1건에만 썼다. 그룹·프로젝트·토큰은 GitLab API 와 gitlab-shell 로 만들었다.
- 만료일은 INFRA.md §10.3 에 적는다. 갱신 일정은 UTODO-0113 이다.
- 운영 도구 `tools/gitlab_ctl.py` 는 값 대신 `***` 또는 sha256 앞 8자만 출력한다. GitLab 토큰 문자열(PAT·배포 토큰·러너 토큰 접두어로 시작하는 값)은 커밋·문서·로그에 0 이어야 한다(AC-1417).

### 3.2 전환 순서

1. 첫 push 전 로컬 main 과 `origin/main` 일치 확인.
2. 그룹·프로젝트·PAT → 원격 `gitlab` 추가 → INFRA-FIELDS `git_canonical: gitlab`.
3. `wt_lib.py push`(다른 명령과 묶지 않음) → `git ls-remote gitlab main` == HEAD(AC-1401).
4. push 미러 생성·배포 키 등록 → 미러 갱신 → GitHub main sha == GitLab main sha(AC-1403).
- 다른 worktree 의 미push 커밋은 이후 GitLab 기준으로 rebase 된다. 리드가 같은 프로젝트 세션 통지에 "xkxk 정본 원격이 gitlab 으로 바뀜" 을 넣는다.
- 미러가 실패해도 GitHub 직접 push 는 하지 않는다(원인을 고친다).

## 4. 러너(D-B24-2, a17 §8 의 실행판)

| 항목 | 값 |
|---|---|
| 실행 방식 | Windows 서비스가 아니라 사용자 프로세스 `gitlab-runner run --config <사용자 폴더>\config.toml` |
| 설치 위치 | `%LOCALAPPDATA%\xkxk\gitlab-runner\`(러너 exe·config.toml·pwsh portable) |
| 실행 계정 | WSL 배포판을 등록한 Windows 사용자 그대로 → a17 §6.3 ② 가시성 문제가 생기지 않는다 |
| executor·셸 | shell, `shell = "pwsh"`(PowerShell 7 portable 을 러너 PATH 앞에) |
| 태그·동시 | `xkxk-win-shell`, `concurrent = 1`, 프로젝트 전용 러너 |
| builds_dir | `C:\xkxk-ci\builds`(관리자 없이 만들 수 있음을 실측) |
| 자동 시작 | 사용자 시작프로그램 폴더 `.cmd`(관리자 불필요). 로그온 동안만 돈다 |
| 도구 | `tools/runner_ctl.sh` install·register·start·stop·status·autostart. 자기 PID 장부 `logs/runner/pid.txt` 의 PID 만 종료한다 |

- 실측(2026-12-04 B24-1): gitlab-runner 19.6.2, PowerShell 7.7.0 portable(`%LOCALAPPDATA%\xkxk\` 아래), 러너 id 1, 태그 `xkxk-win-shell`, locked(프로젝트 전용), `concurrent = 1`, `shell = "pwsh"`, builds_dir `C:\xkxk-ci\builds`. 사용자 프로세스로 돌고 시작프로그램 `.cmd` 로 자동 시작하며 관리자 권한은 쓰지 않았다. API online(AC-1404), 파이프라인 3(41b0521) verify job 9·pack job 10 success(AC-1405).
- 내려받은 러너 exe·pwsh zip 은 sha256 을 기록한다.
- 관리자 명령(`gitlab-runner install`·서비스 등록)은 쓰지 않는다. 서비스화는 UTODO-0112 다.
- pwsh portable 이 동작하지 않으면 대안은 `shell = "powershell"`(5.1)이다. 그때는 a17 §6.2 를 먼저 고친다(문서 먼저). 실측으로 pwsh 가 동작해 대안은 쓰지 않았다.
- 러너 clone 은 별도 폴더라 영역 obj 와 겹치지 않는다. 다만 CI 빌드와 에이전트의 로컬 빌드는 서로 다른 작업 트리라 잠금으로 서로 기다리지 않는다(§10 한계).
- CI 실측 조정: 러너는 매번 새 clone 이라 빌드 산출물이 없으므로 verify 앞에 `build_desktop` Release 단계를 둔다. pack 은 패키지 검증 기준판 패키지가 없으면 기준 커밋 a461bf0 에서 먼저 만든다. B25(1.0.1)부터는 git archive 대신 서버 피드에서 기준판 1.0.0 라이브러리 8개를 받는다(`tools/baseline_fetch.py fetch`, 읽기 토큰 `XKXK_FEED_READ_TOKEN`, §8.1).

## 5. 사내 피드(D-B24-4)

- 피드 = GitLab 프로젝트 `xkxk/xkxk` 의 NuGet 레지스트리, `XKXK_FEED_URL` = `http://172.10.74.2:8931/api/v4/projects/<project_id>/packages/nuget/index.json`(형식은 a17 §3.2, 실제 id 는 INFRA.md §10.1).
- 서버가 **HTTP** 라 내부망 전용이다. 전송 구간이 암호화되지 않으므로 내부망 밖에서 쓰지 않는다.
- .NET NuGet(SDK 11.0.100)은 HTTP 소스를 막는다(§5.1 실측). 그래서 사내 소스(`xkxk-feed`) 한 곳에만 `allowInsecureConnections="true"` 를 둔다. nuget.org 등 다른 소스에는 두지 않는다. `tools/feed_config.py` 가 만드는 임시 nuget.config 는 URL 이 `http://` 인 소스에만 이 속성을 넣는다(D-B24-4).
- 게시 대상은 라이브러리 8개·templates·generators·`Avalonia.Browser` 12.1.4-pd.1 = 11개(B24-2, UTODO-0109)이고, B24-3 에서 MCP 도구 패키지를 더해 12개다.
- 같은 판 재게시: B24-2 에서 그룹 `xkxk` 의 NuGet 중복 게시 허용을 껐다(true → false). 그래서 같은 판을 다시 올리면 409 Conflict(rc 1)가 나고, `--skip-duplicate` 를 쓰면 "이미 있음" 으로 rc 0 이며 서버 내용은 바뀌지 않는다. `tools/publish_feed.sh` 는 a17 §4 대로 `--skip-duplicate` 를 쓰므로 재실행해도 이미 게시된 판을 덮어쓰지 않는다. 내용이 바뀐 패키지는 판을 올려 게시한다.
- 사내 피드에는 제품판만 게시한다(a17 §4 진단판 게시 안 함). 그래서 `PD_FEED=server` 로는 진단판(PdDiagnostics) 빌드를 할 수 없다. 진단 전용 형식이 없어 CS0246 이 나므로 빌드 도구는 rc 2 로 안내하고 멈춘다. 서버 피드 빌드는 제품판(데스크톱 Product·웹 진단 끔·Android 진단 끔)으로 한다.
- 피드 index.json 은 인증 없이도 200 을 돌려준다. 패키지 복원에는 자격증명이 필요하다.

### 5.1 HTTP 피드 실측(B24-2, 2026-12-04, .NET SDK 11.0.100, GitLab CE 19.5.3)

근거는 `logs/b24/http_feed_paths.md`(재현 스크립트 `logs/b24/http_feed_probe.sh`)이다. 피드는 `xkxk/xkxk` 프로젝트 엔드포인트, 자격증명은 배포 토큰(사용자 이름 `xkxk-feed`)이다.

| 경로 | 명령 | 속성 없음 | `allowInsecureConnections="true"` 있음 | 소비자가 넣을 설정 |
|---|---|---|---|---|
| ① 게시 | `dotnet nuget push <pkg> --source xkxk-feed --configfile <cfg>`(`tools/publish_feed.sh`) | rc 1(HTTP 원본 push 거부) | 성공(11개 게시) | 게시 쪽 nuget.config 사내 소스에 속성 |
| ② 복원 | `dotnet restore`(서버 소비 `pack_consume.sh --feed server`, 시험대 빌드 `PD_PKG=1 PD_FEED=server` 포함) | rc 1, NU1302 | rc 0 | 소비자 nuget.config 사내 소스에 속성 |
| ③ 템플릿 설치 | `dotnet new install xkxk.frameworks.ui.templates::1.0.0` | rc 103(안전하지 않은 소스라 검색 안 함) | rc 103(속성만으로는 안 됨) | **`--force` 를 붙인다.** `--force` 면 속성과 무관하게 rc 0 |
| ④ 도구 실행 | `dotnet dnx <pkg>@<판> --yes --configfile <cfg>`(`dotnet tool install` 도 같음) | rc 1(HTTP 원본 거부) | 성공 — B24-3 실측 `dotnet dnx xkxk.frameworks.ui.mcp@1.0.0 --yes --configfile nuget.config` rc 0(18.8초) | 사내 소스에 속성 + `--configfile`. 실측은 저장소 밖 빈 폴더·격리 `NUGET_PACKAGES` 에서 `new_project_guide` 견본 nuget.config(주소·사용자 이름만 실제 값, 토큰은 `%XKXK_FEED_READ_TOKEN%` 환경변수)로 했다. initialize `xkxkui-mcp` 1.0.0, tools/list 6종, `get_version_info` 1.0.0, `validate_manifest`(깨진 JSON) → XKUIGEN001, stdout 오염 0(증거 `logs/b24/mcp_external.json`) |
| (별도) CI 러너 | CI publish·consume 수동 작업 | 이번 실측에 없음 | 이번 실측에 없음 | CI 쪽 설정은 위 ①② 와 같은 임시 nuget.config 를 쓴다(실측은 미확인) |

- 게시 결과(2026-12-04): 11개 — 1.0.0 10개(`xkxk.frameworks.ui`·`.data`·`.fonts`·`.shell`·`.views`·`.hosting.desktop`·`.hosting.browser`·`.hosting.android`·`.templates`·`.generators`)와 `Avalonia.Browser` 12.1.4-pd.1. 판정 도구 `tools/gitlab_ctl_check_feed.py`(`gitlab_ctl.py check AC-1407`·`AC-1408`·`AC-1413` 이 부름)가 packages API 를 `feed_config.py targets` 와 대조해 1.0.0 판 11개 중 11개·누락 0 으로 AC-1407 PASS. B24-3 에서 targets 가 MCP 도구를 더해 12개가 됐고, `publish_feed.sh` rc 0 으로 새로 생긴 것은 `xkxk.frameworks.ui.mcp` 1.0.0 하나다. 재판정 AC-1407 12/12·누락 0 PASS(증거 `logs/b24/check_AC-1407.json`).
- MCP 외부 실행: 같은 판정 도구의 AC-1413 이 피드의 `xkxk.frameworks.ui.mcp` 1.0.0 존재와 `logs/b24/mcp_external.json`(rc 0·initialize·도구 6종·오염 0, 실측 시각 ≥ 게시 시각)을 확인해 PASS(증거 `logs/b24/check_AC-1413.json`).
- 서버 소비: `logs/b24/pack_consume_server/pack_consume.json` rc 0·residual 0(최소 소비자·스모크·시험대 데스크톱·웹 제품판 서버 피드 빌드). 같은 판정 도구로 AC-1408 PASS(증거 `logs/b24/check_AC-1408.json`).
- ohoops 판정: `tools/ohoops_notice.py check` READY(AC-1409 PASS, 알림문 `logs/b24/ohoops_notice.md`).
- 같은 판 재게시: `--skip-duplicate` 가 없으면 409 Conflict·rc 1, 있으면 "이미 있음"·rc 0(서버 내용 불변)이다(그룹 중복 게시 허용 끔, §5).
- 빌드 도구: `tools/build_desktop.sh`·`build_browser.sh`·`build_android.sh` 에 `PD_FEED=local|server`(기본 local, `PD_PKG=1` 일 때만 의미)를 넣었다(UTODO-0084).
- CI: 기준판 생성이 clone 깊이에 묶이지 않도록 pack 작업에만 `GIT_DEPTH: 0` 을 넣었다(§10 의 깊이 20 한계 해소).
- 소비자 설정 요약: ① nuget.config 사내 소스에만 `allowInsecureConnections="true"`, ② `dotnet new install` 에 `--force`, ③ 도구 실행·설치에 `--configfile`. 자격증명은 nuget.config `packageSourceCredentials` 의 사용자 이름 `xkxk-feed`·읽기 토큰이고 값은 배포 담당이 따로 준다. 소비자 문서 반영은 B24-4(`docs/07`·`docs/10`)다.

## 6. MCP 도구(D-B24-5~7)

### 6.1 위치·형태

| 항목 | 값 |
|---|---|
| 폴더 | `mcp/xkxk.frameworks.ui.mcp/`(영역 안, `templates/` 와 같은 급의 배포 도구 폴더) |
| 형태 | 공식 C# SDK `ModelContextProtocol` 2.4.0 + `Microsoft.Extensions.Hosting` 11.0.0 으로 만든 stdio 서버, dotnet tool(`PackAsTool`). 매니페스트 검증용 `Microsoft.CodeAnalysis.CSharp` 5.0.0(생성기가 컴파일된 Roslyn 판과 같음) |
| 패키지 | PackageId `xkxk.frameworks.ui.mcp`, ToolCommandName `xkxkui-mcp`, 판은 `src/Directory.Build.props` 의 PackageVersion 을 그대로 읽어 라이브러리와 같다(B24 1.0.0, B25 1.0.1) |
| 대상 프레임워크 | net11.0(영역 SDK 11.0.100), `RollForward=LatestMajor` |
| 배포 | 같은 사내 피드. 소비자는 `dnx`(또는 tool manifest `dotnet tool run`)로 실행 |
| 등록 | 소비 제품 `.mcp.json` `{"mcpServers":{"xkxkui":{"type":"stdio","command":…,"args":[…]}}}` |
| 출력 규칙 | stdout 에는 MCP 메시지만, 로그는 stderr 로 |
| 네트워크 | 0(데이터는 패키지 안에 임베디드) |

### 6.2 층 규칙

- 참조 가능: `xkxk.frameworks.ui.generators`(매니페스트 검증 때 분석기 어셈블리로 로드), `Microsoft.CodeAnalysis.CSharp`(생성기가 요구하는 판 이상), `ModelContextProtocol`, `Microsoft.Extensions.Hosting`.
- 참조 금지: Avalonia 패키지, 프레임워크 나머지 층(`xkxk.frameworks.ui`·`.data`·`.shell`·`.views`·`.fonts`), 호스팅 라이브러리, 시험대·시험대 실행 프로젝트, 템플릿.
- 거꾸로 어떤 층도 MCP 프로젝트를 참조하지 못한다.
- 파일마다 300줄 이하·첫 줄 한국어 헤더 주석이다.
- 층 정본은 `../../04_기술스택/02_소스구조_분할규칙.md` §11.1, 검사는 `tools/check_layers.py`(규칙 `tools/check_layers_rules.json`)다. B24-3 규칙(2026-12-04 실물 대조): `xkxk.frameworks.ui.mcp` 항목이 path `mcp/xkxk.frameworks.ui.mcp`, 금지 프로젝트 13개(프레임워크 5층·호스팅 3·시험대 4·템플릿), 금지 패키지 `^Avalonia`·`^Dock\.`·`^xkxk\.`, 허용 패키지 판 고정(`ModelContextProtocol` 2.4.0·`Microsoft.Extensions.Hosting` 11.0.0·`Microsoft.CodeAnalysis.CSharp` 5.0.0), 코드에서 generators·mcp 밖 `xkxk.frameworks.ui`·Avalonia·Dock `using` 금지를 둔다. 반대 방향은 프레임워크 층·호스팅·생성기·시험대 항목의 금지 프로젝트에 MCP 가 들어 있다. 검사 범위(scan_paths)에 `mcp` 를 넣었다. 영역 `AGENTS.md` 5절 층 표에도 같은 행이 있다.

### 6.3 공개 API 대상 아님

- MCP 프로젝트는 실행 도구라 PublicAPI 파일을 두지 않고 UADR-0009 호환 약속 대상이 아니다. 소비자와의 계약은 §6.4 의 도구 이름·인자·결과 JSON 이고, 바꿀 때는 이 문서를 먼저 고친다.
- 8개 라이브러리 공개 API 추가는 0 이다(UADR-0027 ⑦, AC-1416 base 027b721).

### 6.4 도구 6종 계약(D-B24-7)

| 도구 | 인자 | 결과 |
|---|---|---|
| `search_docs` | `query`(문자열), `limit`(기본 10) | `[{doc, heading, line, snippet}]` — 임베디드 `docs/` 검색 |
| `get_api` | `name`(형식·멤버 이름) | 해당 API 명세 절(`docs/api/` 생성물)과 Shipped 여부 |
| `explain_diagnostic` | `code`(예 `XKUIGEN…`·`RS0016`) | `{code, severity, title, fix, doc}` — 생성기 `AnalyzerReleases.Shipped.md`·문서 기준 |
| `validate_manifest` | `json`(본문) 또는 `path` | `{ok, diagnostics[]}` — 실제 생성기를 `CSharpGeneratorDriver` 로 돌려 빌드와 같은 규칙으로 판정 |
| `new_project_guide` | `host`(desktop·browser·android), `name` | 명령(`dotnet new xkxkui` 등)·nuget.config·PackageReference 판 |
| `get_version_info` | 없음 | `{version, packages[], compat_rules}` |

- 구현(2026-12-04 실물 대조): `Tools/DocsTools.cs`(`search_docs`)·`ApiTools.cs`(`get_api`)·`DiagnosticTools.cs`(`explain_diagnostic`)·`ManifestTools.cs`(`validate_manifest`)·`ProjectTools.cs`(`new_project_guide`·`get_version_info`). 6종 모두 `[McpServerTool(ReadOnly = true, Idempotent = true, OpenWorld = false)]` 다. 데이터는 `Data/EmbeddedDocs.cs`, 매니페스트 검증은 `Data/ManifestValidator.cs` 가 생성기 프로젝트 참조로 실제 생성기를 돌린다.
- `new_project_guide` 의 사내 피드 안내 견본 규칙(§5.1 실측 반영): nuget.config 의 사내 소스(`xkxk-feed`) 한 줄에만 `allowInsecureConnections="true"` 를 두고 nuget.org 등 다른 소스에는 두지 않는다. 템플릿 설치 명령은 1.0.0 에서 `dotnet new install xkxk.frameworks.ui.templates::<판> --force` 였고, B24-4 결손 수정으로 1.0.1 부터 `templates@<판> --force` 꼴이다(§8.1).
- 자체 확인 `xkxkui-mcp --self-test` 는 6종을 내부 호출해 rc 0(통과)·1(실패)을 낸다.
- 스모크 시험 `test/framework/judge/mcp_smoke.py`(B24-3)는 stdio JSON-RPC 로 initialize·tools/list·6도구 호출·매니페스트 3사례(시험대 정상, 오류 2종 — XKUIGEN 진단)를 판정한다.

### 6.5 임베디드 데이터(D-B24-6)와 출처

- 빌드 때 EmbeddedResource 로 넣는다: 영역 `docs/**/*.md`(README·01~10·api/), 라이브러리 `src/**/PublicAPI.Shipped.txt`, 생성기 `AnalyzerReleases.Shipped.md`. 패키지 판과 문서 판이 항상 같다.
- SDK 사용 형태 출처: https://github.com/modelcontextprotocol/csharp-sdk/blob/main/docs/concepts/getting-started.md (`AddMcpServer().WithStdioServerTransport().WithToolsFromAssembly()`, `[McpServerToolType]`·`[McpServerTool]`).
- stdio 규칙 출처: https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio (규격 판 번호 2026-07-28 은 추정이며 확인하지 않았다). B24-3 시험의 initialize 는 시험 클라이언트가 보낸 프로토콜 판 2025-06-18 로 협상됐다(odev-3 보고, 클라이언트 요청 판은 `test/framework/judge/mcp_smoke.py` 의 initialize 인자. `logs/b24/mcp_external.json` 에는 판 필드가 없다).
- Claude Code 프로젝트 등록 형식 출처: https://code.claude.com/docs/en/mcp
- `dnx`(.NET 10.0.100+ 에서 도구를 설치 없이 실행) 출처: https://learn.microsoft.com/en-us/dotnet/core/diagnostics/dotnet-counters
- SDK 판(B24-3 확정): nuget.org 조회 2026-12-04 기준 `ModelContextProtocol` 2.4.0(2026-11-07 게시, 최신 안정판)·`Microsoft.Extensions.Hosting` 11.0.0(최신 안정판)·`Microsoft.CodeAnalysis.CSharp` 5.0.0(생성기와 같은 판). 근거는 csproj 주석에 남겼다. net11.0 으로 빌드되고 PackageId `xkxk.frameworks.ui.mcp` 1.0.0 으로 사내 피드에 게시됐다.
- 저장소 밖 실행: `dotnet dnx xkxk.frameworks.ui.mcp@1.0.0 --yes --configfile nuget.config` 가 rc 0 이다(§5.1 ④, AC-1413 PASS).
- **미확인**: `PackageType McpServer`·`.mcp/server.json` 공식 절차는 쓰지 않았고 확인하지 않았다.

## 7. 블라인드 소비 시험(D-B24-8)

- 세션 임시 폴더의 저장소 밖 빈 폴더에서 사내 피드 nuget.config·`dotnet new install xkxk.frameworks.ui.templates`·`dotnet new xkxkui` → 메뉴·명령·창 1개씩 추가 → 빌드 rc 0. 참고는 패키지 안 docs 와 MCP 도구만 쓴다.
- 도구 `test/framework/measure/blind_consumer.sh`(재사용 자산, B24-4). 막힌 지점은 `logs/b24/blind_consumer.md`·`.json`(미추적)에 적는다.
- B24-4 결과(2026-12-04): 1차 시험은 막힘 2건(B-1 사내 피드 restore NU1302 — 07 견본에 `allowInsecureConnections` 없음, B-2 07 템플릿 설치가 저장소 소유자 전제)과 헷갈림 6·사소 3·MCP 결손 5를 냈다. 문서 보강(07 재작성·01 §1·README·09·10 견본 통일·호스트 인자 표·정체성 표) 뒤 2차 재시험은 막힘 0 이고 `blind_consumer.sh` rc 0(저장소 밖·사내 피드 1.0.0·설치→생성→restore 35초→build 10초, 61초)이다(`logs/b24/blind_consumer.md`·`.json`). MCP 결손 수정은 저장소 소스에 반영했고 게시된 1.0.0 에는 없어 다음 판에 나간다(`docs/10` 5절 "다음 판 예정", 같은 판 재게시 금지). AUMID·채널 옵션은 UTODO-0115, 견본 처리기는 UTODO-0116 이다.
- 막힌 지점 목록이 소비자 문서 보강 대상이다(`docs/09_MCP_서버.md`·`docs/10_판_호환_변경기록.md` 신설, README·03·07 보강). 보강 뒤 다시 시험해 rc 0 이어야 한다(AC-1415).

## 8. batch 와 판정(AC)

| batch | 내용 | AC |
|---|---|---|
| B24-1 | 문서 먼저(이 문서·UADR-0029·a4·a17·저장소 구조·분할 규칙·TODO) + GitLab 그룹·프로젝트·토큰·원격·미러·러너·CI 변수·CI verify | AC-1401~1406, AC-1417, AC-1419(부분), CANARY-1401 |
| B24-2 | 사내 피드 게시 11개·서버 소비(`PD_FEED=server`, UTODO-0084·0109)·HTTP 실측·ohoops 알림 판정 | AC-1407~1409 |
| B24-3 | MCP 프로젝트·도구 6종·자체 확인·스모크·층 규칙·pack·게시·저장소 밖 실행 | AC-1410~1413, AC-1416, AC-1418 |
| B24-4 | 블라인드 소비 시험 → 결손 목록 → 문서 보강 → docs 단계 PASS → 재시험 | AC-1414, AC-1415, AC-1418, AC-1419 |
| B25 | 1.0.1 prod 채널 판 pack·사내 피드 게시·서버 소비·MCP 외부 실측·블라인드 재시험(§8.1) | AC-1501~1515, CANARY-1501 |

- a17 의 A23(AC-1340)은 AC-1407·1408·1409 로, A24(AC-1020)는 AC-1404·1405 로 바뀐다. 사용자 조치 항목은 0 이다.
- 판정 도구는 `tools/gitlab_ctl.py check <AC>`(토큰 비출력)와 기존 검사기다. CANARY-1401 은 없는 브랜치를 GitLab 원격에서 찾으면 실패해야 한다(검증기가 실제 원격을 본다는 증거).

### 8.1 1.0.1 판 전환(prod 채널·기준판은 서버 게시본, B25)

- 사용자 원문(2026-12-04, 사후 질문 답): "다음 판 1.0.1 을 제품용 채널(prod)로 만들어 사내 피드에 게시".
- 목적: 1.0.0 은 `dev` 채널 패키지라 소비 앱이 디버그 표시가 켜진 채 뜬다. 1.0.1 은 `prod` 채널로 만들고, 저장소 소스에만 있던 MCP 결손 4건(M-1~M-4) 수정과 소비자 문서 09·10 동봉을 소비자가 받게 한다(§7 의 "다음 판").
- 판: `src/Directory.Build.props` `PackageVersion`·`testbed/Directory.Build.props` `XkxkUiPackageVersion`·템플릿 견본 csproj 를 1.0.1 로 한 곳씩 맞춘다. 공개 API 추가·삭제 0(D-B25-7, 소비자 문서 판 표기도 1.0.1).
- 채널(D-B25-2): `tools/pack_local.sh` 가 피드 종류로 정한다. 제품 피드(`artifacts/feed`, 라이브러리·생성기·MCP·템플릿)는 `-p:PdChannel=prod`, 진단 피드(`artifacts/feed-diag`)는 `-p:PdChannel=dev` 다. 환경변수로 바꾸는 장치는 두지 않는다. 일반 빌드·시험대는 영역 props 기본값 `dev` 그대로다.
- 정체성 영향: 채널은 data 어셈블리 메타데이터 `PdChannel` 이다. prod 면 디버그 표시 기본값이 꺼지고 데스크톱 단일 인스턴스 이름이 `<InstanceName>.prod.Instance` 다(1.0.0 은 `.dev.Instance`). 그래서 같은 PC 에서 1.0.0 앱과 1.0.1 앱은 다른 인스턴스로 함께 뜬다. AUMID `Projecd.Pd` 고정과 소비 앱이 채널·AUMID 를 고르는 옵션은 UTODO-0115 로 남는다.
- 기동 로그 증거(D-B25-3): 데스크톱 호스트 `allow-duplicate=… channel=…` 줄 끝에 `debug=<값>` 을 붙인다. 서버 피드 소비 스모크는 앱 로그 구간의 `channel=prod debug=False` 로 판정한다(AC-1505).
- 기준판(D-B25-1): 패키지 검증 기준판은 `XkxkUiBaselineVersion=1.0.0` 이고, **서버 피드에 실제로 게시된 1.0.0 라이브러리 8개**를 쓴다. `tools/baseline_fetch.py fetch` 가 서버에서 받아 sha256 을 구하고 로컬 `artifacts/feed` 의 같은 파일과 sha 가 같을 때만 로컬 파일을 쓴다. 셸 `CompatibilitySuppressions.xml`(0.1.0-alpha.1→1.0.0 억제 19건)은 1.0.0→1.0.1 깨짐이 0 이라 지운다. `ApiCompatPermitUnnecessarySuppressions`·NoWarn·억제 추가는 쓰지 않는다. 기각안: git archive 로 4ca82a2 에서 1.0.0 을 다시 만들기 — 그 트리의 억제 파일 때문에 '불필요 억제' 오류가 날 가능성이 높고 재생성물은 게시본과 바이트가 다를 수 있다.
- 기준판 평가 증거(D-B25-10): `baseline_fetch.py eval` 이 라이브러리 8개 csproj 의 `PackageValidationBaselinePath` 를 msbuild 로 계산해 명령·rc·경로를 JSON 으로 남긴다(AC-1502).
- 게시 관문(D-B25-4): `publish_feed.sh` 는 pack_check 다음에 `test/framework/judge/pack_channel_check.py --expect prod` 를 통과해야 push 한다. 판정은 라이브러리 8개 nupkg 안 자기 이름 dll 의 `PdChannel` 메타데이터 값이며 값이 없으면 FAIL 이다. 진단 피드를 prod 로 판정하면 FAIL 이어야 한다(CANARY-1501).
- 게시 순서(D-B25-6·9): 원천 해시 기록(`tools/release_manifest.py sources`) → pack → pack_check·채널 판정 → 게시 매니페스트(`release_manifest.py publish`, 11개 sha256·pack 로그) → `publish_feed.sh`. 새로 올라가는 것은 별별UI 11개이고 `Avalonia.Browser` 12.1.4-pd.1 은 이미 있어 skip-duplicate 다. 매니페스트 기록 뒤 다시 pack 하지 않는다. 서버에 올라간 1.0.1 이 틀렸으면 지우거나 덮지 않고 1.0.2 로 고친다(같은 판 재게시 금지, §5). 1.0.0 은 지우지 않는다.
- CI: pack 작업은 기준판 nupkg 가 8개 미만이면 `baseline_fetch.py fetch` 로 서버에서 받는다. 읽기 토큰 `XKXK_FEED_READ_TOKEN` 이 없으면 rc 3(사용자 조치 대기)이며 PASS 가 아니다.
- 소비자 문서: `docs/10` 5절 "1.0.1" 절(바뀜: prod 채널·디버그 기본 끔·`MyApp.prod.Instance`, 고침: MCP 결손 4건, 09·10 동봉, 깨짐 없음), `docs/07` 5.2절 정체성 표(1.0.1 부터 `MyApp.prod.Instance`, 1.0.0 은 `MyApp.dev.Instance`), `docs/09` 1.0.1 서술, README·01~09 판 표기 1.0.1.
- 검증: 서버 피드 소비(AC-1505)·저장소 밖 MCP `dnx` 1.0.1(AC-1506)·블라인드 소비 재시험(AC-1507 = AC-1414·1415)·ohoops 알림 판 1.0.1(AC-1509)·원격 main 파이프라인(AC-1512)·원천 동일성(AC-1513)·토큰 유출 0(AC-1515). 판정은 `tools/gitlab_ctl.py check AC-15xx`(판정 모듈 `tools/gitlab_ctl_check_rel.py`)다.
- 남는 과제: `tools/one_zero_check.py` i13 의 판 고정(`1.0.0`)은 UTODO-0117 로 등록만 한다.

## 9. 대안 기각

1. MCP 를 Python stdio 로 — 소비 PC 에 파이썬·pip 이 필요하고 생성기 규칙을 다시 구현해 불일치 위험이 있어 기각했다.
2. MCP 없이 문서(llms.txt)만 — 사용자가 MCP 를 명시 요구해 기각했다.
3. GitLab `pd/xkxk` — Pd 제품 그룹에 다른 제품군 저장소가 섞여 기각했다.
4. 러너 Windows 서비스(`install --user`) — 관리자 권한·사용자 암호가 필요해 사용자 조치가 생겨 기각했다.
5. MCP 를 루트 `tooling/` 에 — 별별UI 전용 도구라 저장소 공통 자리(`01_XKXK_저장소구조.md` §2)에 맞지 않아 기각했다.

## 10. 한계

- 러너는 Windows 로그온 동안만 돈다(UTODO-0112).
- 피드는 HTTP 내부망 전용이다(UTODO-0111).
- 토큰은 1년 만료다(UTODO-0113).
- WSL 에서 띄운 러너 프로세스가 WSL 종료 때 함께 꺼지는지는 확인하지 않았다.
- CI 빌드와 에이전트 로컬 빌드는 서로 기다리지 않아 동시에 돌면 CPU 부하가 겹친다.
- CI clone 깊이 20 때문에 기준 커밋 a461bf0 이 밀리면 pack 기준판 생성이 rc 2 로 멈추던 한계는 B24-2 에서 pack 작업 `GIT_DEPTH: 0` 으로 풀었다(§5.1).
- 사내 피드에 진단판이 없어 서버 피드로는 진단판 빌드를 할 수 없다(§5, UTODO-0114).
- `dotnet new install` 은 HTTP 소스에 `--force` 가 필요하다(§5.1). 소비자가 빠뜨리기 쉬워 소비자 문서에 반드시 적는다(B24-4).
- HTTP 소스 차단은 B24-2 에서 실측으로 확인했다(§5.1). MCP SDK 판은 B24-3 에서 확정했고(§6.5), 저장소 밖 `dotnet dnx` 실행도 rc 0 으로 확인했다(§5.1 ④, AC-1413). 남은 한계는 `PackageType McpServer`·`.mcp/server.json` 공식 절차를 쓰지 않은 점과 MCP 규격 판 번호(2026-07-28)가 추정인 점이다(§6.5). 피드 토큰 권한은 B24-1 에서 패키지 레지스트리 권한 배포 토큰으로 확정했다(§3.1). 실측 결과가 이 설계와 어긋나면 이 문서를 먼저 고친다.
- 사용자 원문의 "oops" 는 ohoops 다(2026-12-04 사용자 결정으로 확인, §3).
- 모노레포라 GitLab 권한·공개 범위를 영역별로 나눌 수 없다(§3 저장소 경계).
