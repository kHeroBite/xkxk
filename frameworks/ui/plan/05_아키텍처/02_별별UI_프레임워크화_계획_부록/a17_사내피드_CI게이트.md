<!-- 프레임워크화 계획 부록 a17 — 사내 피드 설정·게시·서버 소비·GitLab CI 게이트(pwsh→wsl.exe)·ohoops 알림 판정·사용자 조치 설계 정본(B18) -->
# 부록 a17 — 사내 피드·CI 게이트

> 상태: 계획 확정·구현 진행(B18) · 최종 갱신일: 2026-12-04 · 본문: `../02_별별UI_프레임워크화_계획.md` §6(호환 검사·외부 소비)
> 2026-12-04 변경(UADR-0029): §8·§10 의 사용자 조치는 B24 에서 **에이전트 수행** 으로 바뀌었다. 실행 설계(GitLab 그룹·프로젝트·원격·미러·토큰·러너)는 부록 `a21_소비자지원_MCP_GitLab정본.md` 가 정본이고, 이 문서의 키·도구·CI 정의는 그대로 쓴다.
> 근거: 결정 UADR-0024, 원칙 UADR-0007(층별 NuGet·서버 GitLab 피드)·UADR-0009(공개 API 100% 호환)·UADR-0023(로컬 피드·소비 시험), 부록 `a3_시험대_검증계획.md` §7 도구 표·§8 머신 독립·§9 CI 연결, `a4_단계별_배치계획.md` B18 행·§3 이월 규칙·§4 Q1·Q2·§5 ohoops 알림, `a16_패키지_로컬피드_소비시험.md` §4 복원 격리·§8 도구·§11 한계.
> 표기: 확정 수치는 판정 증거(`logs/b18/`)와 `HISTORY.md` 가 정본이다. 코드 담당은 이 문서의 키 이름·경로·명령을 그대로 따른다. 경로는 영역 루트(`frameworks/ui/`) 기준이고, 저장소 루트 파일은 `/` 로 시작해 적는다. 외부 사실은 출처 URL 을 붙이고, 확인하지 못한 것은 "미확인" 으로 적는다(추정으로 채우지 않는다).

## 1. 목적과 범위

- 로컬 피드(B17)로 검증한 0.1.0-alpha.1 제품판 9개(라이브러리 8 + `Avalonia.Browser` 12.1.4-pd.1)를 서버 GitLab 패키지 레지스트리(사내 피드)에 게시하고, 그 피드에서 소비자·시험대가 restore·빌드·실행되는지 판정하는 도구를 만든다.
- 같은 검증을 로컬 Windows GitLab Runner 의 CI 파이프라인으로 돌리는 정의(`/.gitlab-ci.yml` → `ci/gitlab-ci.yml`)를 만든다. CI 는 로컬과 같은 스크립트를 부르기만 한다(a3 §9).
- ohoops(XKXK 밖 솔루션)에 UI 개발 가능을 알릴지 판정하는 도구와 통지 경로를 정한다(UTODO-0025).
- 공개 API·`src/` 는 바꾸지 않는다(PublicAPI Shipped·Unshipped 변경 0, `PackageVersion` 무변경). 게시 후보는 B17 판 0.1.0-alpha.1 제품판이다.
- 범위 밖: 진단판(`artifacts/feed-diag`) 게시(내부 시험용), 성능·화면 실입력·Fold5 시험의 CI 실행(a3 §9 CI 밖 항목), 사용자 조치 3건의 대행.

## 2. 이번 사이클 상태(D1)

2026-12-01 실측으로 사용자 선행 조치가 끝나지 않았다.

| 사실 | 실측 | 걸린 과제 |
|---|---|---|
| 정본 원격 | `git remote -v` 가 GitHub(origin) 하나 | UTODO-0026 |
| 러너 | 로컬 Windows 에 `gitlab-runner` 없음(`where gitlab-runner` 실패) | UTODO-0027 |
| 피드·토큰·러너 기재 | INFRA.md 에 피드 주소·토큰·러너 항목 0건 | UTODO-0028 |

- a4 §3 규칙("끝나지 않았으면 로컬 피드 단계까지만 하고 게시 항목을 이월")에 따라 아래 4항목은 blocked 로 두고, 나머지(도구·CI 정의·로컬 리허설·F5 끝 시험·알림 판정 기록)는 이번 사이클에 끝낸다.

| 이월 항목 | 판정 | 막는 것 |
|---|---|---|
| 사내 피드 실게시(AC-812) | blocked(사용자만 아는 값 필요) | UTODO-0026·0028 |
| 서버 피드 소비(AC-813) | blocked_by 실게시 | 위와 같음 |
| 러너 실제 실행(AC-814) | blocked(사용자만 아는 값 필요) | UTODO-0027 |
| ohoops '가능' 알림(AC-815) | blocked_by 실게시·서버 소비 | UTODO-0025 |

- 에이전트는 이 조치를 대행하지 않고, 피드 주소·토큰을 추측해 넣지 않으며, 로컬 피드로 '게시 완료' 를 대신 만들지 않는다.

## 3. 피드 설정 키와 빈 값 정의(D2·D8)

| 키 | 뜻 | 쓰는 곳 |
|---|---|---|
| `XKXK_FEED_URL` | 사내 피드 NuGet v3 index 주소 | 게시·소비 |
| `XKXK_FEED_USER` | 피드 인증 사용자 이름 | 게시·소비 |
| `XKXK_FEED_PUSH_TOKEN` | 게시(쓰기) 토큰 | 게시만 |
| `XKXK_FEED_READ_TOKEN` | 읽기 토큰 | 소비만(소비 제품도 이 이름으로 받는다) |

- 읽는 순서: ① 환경변수(CI 에서는 러너의 masked 변수) → ② INFRA.md `## 10. 패키지 피드·CI 러너` 절의 `- <키>: <값>` 줄. 앞에서 찾으면 뒤는 보지 않는다.
- 빈 값 정의: 값이 비었거나, 공백뿐이거나, 자리표시 문구(`사용자 기재`·`<` 로 시작·`TODO`·`미정`)면 그 키는 **missing** 이다. missing 은 통과가 아니다 — 도구는 rc=3 과 `WAIT_USER_ACTION <빠진 키,…>` 를 낸다.
- INFRA.md §10 의 자리 값은 `- <키>: 사용자 기재` 로 둔다(INFRA.md 는 커밋하지 않는다, 소유 odev-2). INFRA-FIELDS 블록은 건드리지 않는다.
- 값은 저장소 파일·로그·증거·stdout·통지에 쓰지 않는다. 도구 출력은 `***` 로 가린다.

### 3.1 `tools/feed_config.py`

| 부명령 | 동작 | rc |
|---|---|---|
| `status [--infra <INFRA.md>]` | 키별 `set`·`missing` 출력(값은 `***`) | 0 전부 있음 · 3 하나라도 missing(`WAIT_USER_ACTION <키,…>`) |
| `nugetconfig --mode push\|read --out <파일> [--source-name xkxk-feed]` | 자격증명이 든 임시 nuget.config 작성. packageSources 는 `<clear />` → nuget.org → `xkxk-feed` 순서이고, packageSourceCredentials 는 Username=`XKXK_FEED_USER`, ClearTextPassword=PUSH 또는 READ 토큰이다. push 는 URL·USER·PUSH_TOKEN, read 는 URL·USER·READ_TOKEN 만 요구한다. 토큰을 셸 변수·로그에 내지 않는다 | 0 작성 · 3 missing |
| `targets` | 게시 대상 9개 이름을 `pack_check.py` 상수에서 읽어 출력 | 0 |
| `mask` | 입력 출력에서 설정 값·URL 을 `***` 로 가림 | 0 |
| `--self-test` | 임시 INFRA 사본·환경변수 조합 8사례 이상(자리표시 문구 사례 포함, 그 rc 3 을 출력) | 0 통과 · 1 실패 |

- 기본 INFRA 경로는 영역 루트 `INFRA.md`(저장소 루트 symlink 허용)다.

### 3.2 GitLab NuGet 레지스트리 형식(외부 확인)

출처는 모두 https://docs.gitlab.com/user/packages/nuget_repository/ (2026-12-01 원문 확인, odev-2)다.

| 항목 | 내용 | 상태 |
|---|---|---|
| 소스 URL(v3 index) | 프로젝트 `https://<호스트>/api/v4/projects/<project_id>/packages/nuget/index.json`, 그룹 `https://<호스트>/api/v4/groups/<group_id>/-/packages/nuget/index.json`. 원문 "Some actions, like publishing a package, are only available on the project endpoint." | 확인 |
| `XKXK_FEED_URL` 에 넣을 값 | 프로젝트 엔드포인트 index.json(그룹 엔드포인트로는 게시 불가). 값은 사용자가 INFRA.md 에 적는다 | 위 원문에서 도출 |
| 인증 | personal access token(2FA 조직은 scope `api`), CI 에서는 `CI_JOB_TOKEN`(사용자 이름 `gitlab-ci-token`), deploy token(이름만 언급). 익명 요청은 거부. PAT 의 사용자 이름은 GitLab 사용자명 | 확인 |
| 읽기·쓰기 전용 scope(`read_package_registry`·`write_package_registry`) 요건, deploy token 사용자 이름 | 이 페이지에 없음 | 확인 필요 |
| nuget.config 자격증명 | `packageSourceCredentials` 아래 `Username`·`ClearTextPassword` 키 — feed_config.py 가 이 형식으로 쓴다 | 확인 |
| push 명령 | 문서 형식은 `dotnet nuget push <package_file> --source <source_url> --api-key <personal_access_token>` 과, 소스를 사용자 이름·암호로 등록한 뒤 `--api-key` 없이 `--source <소스 이름>` 으로 올리는 CI 예시 두 가지다. publish_feed.sh 는 토큰이 명령줄에 나오지 않게 뒤 형식을 쓴다 — `--source xkxk-feed --configfile <임시> --skip-duplicate`, 자격증명은 임시 nuget.config 의 `packageSourceCredentials` 로만 넘긴다 | 형식 확인 · PAT 로 이 방식이 실제 게시되는지는 확인 필요(실게시 AC-812 때) |
| 같은 이름·판 재게시 | 기본은 허용(최신 파일이 설치됨). 그룹 Settings > Packages and registries > Duplicate packages 에서 끌 수 있다. 차단 때 오류 문구는 문서에 없어 `--skip-duplicate` 를 쓴다 | 확인(오류 문구는 미확인) |

### 3.3 B24-2 실측(2026-12-04)

실측 정본은 부록 `a21_소비자지원_MCP_GitLab정본.md` §5·§5.1 이고, 이 문서의 "확인 필요" 항목 결과만 적는다.

| 항목 | 결과 |
|---|---|
| 피드 주소·자격증명 | 프로젝트 `xkxk/xkxk` 엔드포인트, 배포 토큰 2개(사용자 이름 `xkxk-feed`, 게시 read·write_package_registry, 읽기 read_package_registry). PAT·`--api-key` 없이 nuget.config `packageSourceCredentials` 로 게시가 된다 |
| HTTP 소스 | .NET SDK 11.0.100 은 HTTP 소스의 push·restore·도구 실행을 막는다(rc 1, 복원은 NU1302). 사내 소스에 `allowInsecureConnections="true"` 를 두면 된다. `feed_config.py nugetconfig` 는 http URL 소스에만 이 속성을 넣는다. `dotnet new install` 은 속성과 무관하게 rc 103 이고 `--force` 가 필요하다 |
| 같은 판 재게시 | 그룹 `xkxk` NuGet 중복 게시 허용을 껐다(true → false). `--skip-duplicate` 없으면 409 Conflict, 있으면 rc 0(서버 내용 불변) |
| 게시 대상 | 11개(라이브러리 8·templates·generators 1.0.0, `Avalonia.Browser` 12.1.4-pd.1), UTODO-0109 |
| 서버 소비 | `pack_consume.sh --feed server` rc 0·residual 0. 시험대는 `PD_PKG=1 PD_FEED=server` 로 제품판 빌드. 사내 피드에 진단판이 없어 진단판 빌드는 rc 2 로 안내하고 멈춘다(UTODO-0114) |

## 4. 게시(D3) — `tools/publish_feed.sh`

```text
bash tools/publish_feed.sh [--feed-dir artifacts/feed] [--dry-run] [--self-test]
```

1. `test/framework/judge/pack_check.py <feed> --expect-version <src props 판>` 통과(실패 rc=1).
2. 대상 9개 나열. 패키지 id 는 `pack_check.py` 상수에서 읽고 스크립트에 문자열로 박지 않는다(host_paths_check D-47). `--dry-run` 이면 `DRY-RUN <nupkg 이름>` 9줄을 내고 rc=0.
3. `feed_config.py nugetconfig --mode push` 로 임시 설정을 `bin_pkg/tmp_feedcfg/` 에 만든다. Windows `dotnet.exe` 가 읽어야 해서 NTFS 쪽이고, `bin_*` 규칙으로 git 제외다. `trap … EXIT` 로 실패 경로에서도 지운다.
4. `dotnet.exe nuget push <pkg> --source xkxk-feed --configfile <임시> --skip-duplicate`.
5. 끝 줄 `# publish_feed end … rc=<n>`, 결과 `logs/publish_feed/<YYYYmmdd_HHMMSS>.json` `{feed_dir,version,files[],dry_run,pushed,rc}`(최근 10개 상한).

- 진단판은 게시하지 않는다(진단 원격 명령이 든 내부 시험판).
- 설정 missing 은 rc=3 `WAIT_USER_ACTION` 이다(②에서 dry-run 이 아니면 ③ 전에 판정).

## 5. 서버 소비(D4) — `pack_consume.sh --feed server`

```text
bash test/framework/measure/pack_consume.sh --feed server [--steps consumer,smoke,testbed] [--log-dir logs/pack_consume]
```

- 단계는 consumer·smoke·testbed 만 쓴다(pack·check 는 게시 쪽 책임).
- `RestoreSources=https://api.nuget.org/v3/index.json;xkxk-feed`(B17 교훈 2 순서), 임시 read 설정(`feed_config.py nugetconfig --mode read`), 복원 격리 `bin_pkg/nuget-server`.
- 선행 검사는 `status` 가 아니라 `nugetconfig --mode read` 의 rc 로 한다. read 에 필요 없는 PUSH_TOKEN 이 비어도 소비를 막지 않기 위해서다. rc=3 이면 `WAIT_USER_ACTION` 으로 멈춘다.
- UTODO-0081(격리 폴더 정리 실패) 정리 순서: ① `dotnet.exe build-server shutdown` → ② 삭제를 2초 간격 3회 시도 → ③ 남으면 이 스크립트가 띄운 PID 와 그 자식만 종료(남의 프로세스는 끄지 않는다) → ④ 10초 뒤 삭제 3회 재시도 → ⑤ 남은 파일 수를 결과 `residual` 로 기록. 합격 기준은 0 이다. 0 이 안 되면 기준을 낮추지 않고 수단을 바꾼다(다음 수단 후보는 격리 폴더를 회차별 하위 폴더로 분리). 원인과 바꾼 수단은 §5.1 에 적는다.
- UTODO-0083(결과 덮어쓰기): 회차 사본 `<log-dir>/pack_consume_runs/<시각>_<steps>.json`(최근 10개)을 남기고, 고정 경로 `<log-dir>/pack_consume.json` 은 단계 이름 기준 병합(`{steps:[{name,rc,log,run}],feed,version,residual}`, 각 단계에 `run` 시각)으로 바꾼다. 일부 단계 재실행이 앞 결과를 지우지 않고, 낡은 단계는 `run` 시각으로 구분한다.

### 5.1 정리 잔여 원인과 수단(UTODO-0081 결과)

| 회차 | 수단 | residual | 비고 |
|---|---|---|---|
| 2026-12-01 12:43 `--feed local`(HEAD dcb0df4, 빌드 7축 rc=0) | §5 ①~⑤ 순서(build-server shutdown → 재삭제, 남의 프로세스는 끄지 않음) | 0 | rc=0, 8단계 모두 rc=0, 정리 뒤 남은 잠긴 dll 0개. 회차 사본 `logs/pack_consume/pack_consume_runs/20261201_124356_local_pack+check+consumer+smoke+testbed.json` |
| 같은 날 `--feed server` | — | — | 설정 없음 rc=3 `WAIT_USER_ACTION` — PASS 아님, 사용자 조치(UTODO-0026~0028) 대기 |
| 2026-12-04 10:07 `--feed server`(B24-2) | §5 ①~⑤ 순서, 사내 소스 `allowInsecureConnections` | 0 | rc=0, 최소 소비자·스모크·시험대 데스크톱·웹 제품판 rc 0. 결과 `logs/b24/pack_consume_server/pack_consume.json` |

## 6. CI 정의(D5)

### 6.1 파일 구조

| 파일 | 내용 | 소유 |
|---|---|---|
| `/.gitlab-ci.yml`(저장소 루트) | `include: - local: frameworks/ui/ci/gitlab-ci.yml` 한 묶음만. 다른 영역이 자기 파일을 더할 자리다 | odev-4 |
| `ci/gitlab-ci.yml`(영역) | stages verify·pack·publish·consume | odev-4 |

- 모든 작업: `tags: [xkxk-win-shell]`, `resource_group: xkxk-ui-build`(같은 그룹 작업 동시 1개), `rules: changes: frameworks/ui/**`.
- publish·consume 은 기본 브랜치(main)에서 `rules` 항목 안 `when: manual` + `allow_failure: true` 다(§6.3 ③).
- 루트 `.gitlab-ci.yml` 은 현 원격(GitHub)에서 무시되는 파일이라 지금 원격에 영향이 없다.

### 6.2 셸과 WSL 진입(pwsh → wsl.exe)

- Windows 러너 shell 실행기의 기본 셸은 pwsh 다. 출처 https://docs.gitlab.com/runner/shells/ — "Default shell for new runner registration on Windows, and for jobs with the shell executor". bash 의 Windows 지원은 그 문서에 없다.
- 그래서 작업 script 는 한 줄로 WSL bash 에 넘긴다.

```text
$env:WSLENV = "XKXK_FEED_URL/u:XKXK_FEED_USER/u:XKXK_FEED_PUSH_TOKEN/u:XKXK_FEED_READ_TOKEN/u"
wsl.exe -e bash frameworks/ui/test/framework/ci/ci_job.sh --from-windows "$env:CI_PROJECT_DIR" <작업>
```

- 러너 변수 4키는 WSLENV 로 WSL 에 전달한다. 키는 콜론으로 잇고, `/u` 는 Win32 에서 WSL 을 실행할 때만 넘기는 플래그다(경로 변환 `/p`·`/l` 은 값이 경로가 아니라 쓰지 않는다). 근거는 §6.3 이다.
- `CI_PROJECT_DIR` 은 러너 builds 폴더라 저장소 원본과 다를 수 있다. ci_job.sh 는 그 경로를 인자 하나로 받아 `wslpath -a` 에 그대로 넘기고, 영역 루트를 그 경로 기준으로 계산한다(공백·한글 허용).
- WSL 안에서 `wsl.exe` 재진입(interop)이 막히는 로컬 리허설은 `cmd.exe /c wsl.exe -e bash …` 로 같은 진입을 만들고 증거에 방법을 적는다. 둘 다 안 되면 리허설(AC-803)은 FAIL 로 둔다.

### 6.3 외부 확인(odev-4)

2026-12-01 원문 확인(odev-4).

| 항목 | 결과 | 출처 |
|---|---|---|
| `include:local` | 원문 확인 | https://docs.gitlab.com/ci/yaml/ |
| `resource_group` | 원문 "ensures a job is mutually exclusive across different pipelines for the same project", 기본 process_mode unordered | https://docs.gitlab.com/ci/yaml/ |
| Windows shell 실행기 기본 셸 | 원문 "The shell executor defaults to PowerShell Core." 등록 기본값은 config.toml 에 shell 을 명시했을 때만 적용된다. 설치 페이지에는 Batch 언급이 남아 있어 문서끼리 어긋나므로, 러너 등록 때 `shell = "pwsh"` 를 명시한다(§8) | https://docs.gitlab.com/runner/shells/ · https://docs.gitlab.com/runner/install/windows/ |
| WSLENV 형식·플래그 | "a list of environment variables to share between Windows and WSL", 플래그 `/p`(경로 변환)·`/l`(경로 목록)·`/u`(Win32→WSL 실행 때만)·`/w`(WSL→Win32 때만), 대소문자 구분 | https://learn.microsoft.com/windows/wsl/filesystems |
| WSLENV 콜론 구분 | "WSLENV is a colon-delimited list…"(예 `GOPATH/l:USERPROFILE/w`). 공식 docs 가 아니라 2017 DevBlogs 다 | https://devblogs.microsoft.com/commandline/share-environment-vars-between-wsl-and-windows/ |
| ① 러너 서비스 실행 계정 | 원문 "You can either run the service using the Built-in System Account (recommended) or using a user account." 사용자 계정은 `gitlab-runner install --user ".\<사용자>" --password "<암호>"`(현재 사용자 계정의 유효한 암호 필요). 서비스로 돌면 대화형 데스크톱 세션이 없다 | https://docs.gitlab.com/runner/install/windows/ |
| ② 그 계정(기본 LocalSystem)에서 사용자 WSL 배포판이 보이는지 | 문서에서 확인하지 못함 — 확인 필요. 그래서 WSL 배포판을 등록한 사용자 계정으로 `install --user` 하기를 권고한다(§8, 이 권고는 출처가 아니라 추정이다). 결론(2026-12-04, UADR-0029): 러너를 서비스가 아니라 WSL 배포판 소유 사용자의 프로세스(`gitlab-runner run`)로 띄우므로 실행 계정 = 배포판 소유 사용자라 이 문제가 생기지 않는다(a21 §4). 서비스 계정 가시성은 확인하지 않은 채 남는다(UTODO-0112) | https://learn.microsoft.com/windows/wsl/basic-commands · https://learn.microsoft.com/windows/wsl/faq (언급 없음) |
| ③ `rules` 한 항목에 `if`+`changes`+`when: manual` | 함께 쓸 수 있다(문서 예시). MR 파이프라인은 대상 브랜치와, 브랜치 파이프라인은 그 브랜치의 직전 커밋과 비교한다. 원문 "For new branch pipelines or when there is no Git push event, rules: changes always evaluates to true"(태그·스케줄·수동 실행 포함) | https://docs.gitlab.com/ci/yaml/ |
| `rules` 안 `when: manual` 의 실패 허용 | `allow_failure` 기본값이 false 라 파이프라인이 blocked 로 대기한다. 그래서 publish·consume 에 `allow_failure: true` 를 명시한다 | https://docs.gitlab.com/ci/yaml/ |

## 7. CI 작업 실행기(D6)

```text
bash test/framework/ci/ci_job.sh [--from-windows <윈도우 경로>] verify|pack|publish|consume
```

| 작업 | 부르는 명령 |
|---|---|
| verify | `verify_framework.sh --ci --stage contract,layers,api,docs,ci` |
| pack | `tools/pack_local.sh` 후 `verify_framework.sh --ci --stage pack` |
| publish | `tools/publish_feed.sh` |
| consume | `pack_consume.sh --feed server` |

- 경로는 `wslpath -a` 와 `git rev-parse --show-toplevel` 로 계산한다(a3 §8). 빌드가 들어가는 단계는 기존 도구가 잡는 `tools/build_lock.sh` 잠금을 그대로 쓴다. 다만 러너는 별도 clone(builds_dir)에서 돌아 잠금이 그 작업 트리 안에만 걸리므로, 2026-12-04 B24-1 실측으로 CI 빌드와 에이전트의 로컬 빌드는 서로 기다리지 않는다. obj 를 공유하지 않아 파일 충돌은 없지만 동시에 돌면 CPU 부하가 겹친다(부록 `a21_소비자지원_MCP_GitLab정본.md` §10).
- 요약 `logs/ci/<작업>_<시각>.json` `{job,rc,stages,started,ended}`(최근 10개). rc 는 하위 명령 rc 그대로다(3 은 `WAIT_USER_ACTION`).
- `verify_framework.sh --ci` 는 예약 표기를 실동작으로 바꾼다. 요약 사본을 `logs/ci/` 에 남기고, rc 2(SKIP·판정불가)를 CI 실패로 명시 출력하며, 새 단계 `ci`(= `ci_config_check.py`)를 더한다.
- `test/framework/judge/ci_config_check.py [--root <저장소>] | --self-test`: 루트·영역 YAML 파싱(PyYAML), include 대상 실재, 작업마다 tags·같은 resource_group·`wsl.exe`·`ci_job.sh`, publish·consume manual+main, 토큰·URL 리터럴(`glpat-`·`api/v4`·`https://` 직접 기재) 0, 변수 블록 비밀 값 0 을 판정한다.

## 8. 러너(D8, 에이전트 수행 — B24, a21 §4)

- 위치·형태는 a4 Q2 확정을 따른다: 에이전트 실행 머신의 로컬 Windows, executor shell, `concurrent = 1`, 태그 `xkxk-win-shell`.
- 설치·등록(GitLab 16+ 러너 인증 토큰 방식, shell 실행기·config.toml `shell = "pwsh"` 명시·태그·동시 1)·실행은 에이전트가 `tools/runner_ctl.sh` 로 한다(UADR-0029). 등록 정보는 INFRA.md §10 에 에이전트가 적고, 이 문서에는 값을 적지 않는다.
- 러너는 Windows 서비스가 아니라 WSL 배포판 소유 사용자의 프로세스(`gitlab-runner run`)로 띄운다. 그래서 §6.3 ② 의 계정 가시성 문제가 생기지 않고 관리자 권한도 필요 없다. 대가로 로그온 동안만 돈다(사용자 시작프로그램 `.cmd` 로 자동 시작, 서비스화는 UTODO-0112).
- 머신 이전 때는 저장소와 INFRA.md 를 옮기고 새 머신에서 에이전트가 `runner_ctl.sh` 로 러너만 다시 등록한다. 스크립트는 바꾸지 않는다.

## 9. ohoops 알림 판정(D7) — `tools/ohoops_notice.py`

```text
python3 -B tools/ohoops_notice.py check --evidence-dir logs/b18 [--out logs/b18/ohoops_notice.md] [--version V] | --self-test
```

- READY 조건: `logs/b18/AC-812.json`(게시)·`logs/b18/AC-813.json`(서버 소비) 둘 다 PASS 증거. 로컬 피드 결과는 조건이 아니다(a4 §5).
- rc 0 READY · 3 NOT_READY · 2 입력 오류.
- 알림문 형식: 첫 줄 `# ohoops UI 개발 알림 판정`, `status: READY|NOT_READY`, `판: <V>`, 조건 표(게시·소비 충족 여부), 빠진 사용자 조치(UTODO-0026~0028), 문서 진입점 `frameworks/ui/docs/README.md`, 통지 문안. UUID 형식 문자열·team_name·state 낱말이 들어가면 쓰기를 거부한다(rc 2, 세션 격리 정보 노출 금지).

| 판정 | 통지(odone, team-lead 수행) |
|---|---|
| READY | 사용자 알림(최종 보고 + ntfy). 이름에 ohoops 가 든 세션이 있으면 `[알림][프로젝트:xkxk.frameworks.ui] 별별UI 0.1.0-alpha.N 사내 피드 게시·소비 PASS — UI 개발 가능. 진입점 frameworks/ui/docs/README.md` 를 보낸다(타 세션 정보 미포함). 세션이 없으면 알림문에 "ohoops 세션 없음 — 사용자 알림으로 대체" 를 남기고 UTODO-0025 를 닫는다 |
| NOT_READY(이번 사이클 예상) | ohoops 세션에는 보내지 않는다(조건 미충족 착수 오해 방지). 사용자에게 "ohoops UI 개발 보류 유지 + 남은 사용자 조치" 를 알리고 UTODO-0026~0028 을 사후 질문 user_action 으로 넣는다. UTODO-0025 는 열림 유지, 행에 B18 결과(NOT_READY·알림문 경로) 기록 |

## 10. 에이전트 수행(옛 사용자 조치 — B24, UADR-0029)

2026-12-04 사용자 원문 "gitlab도 너가 직접 컨트롤하라" 로 아래 과제의 수행 주체가 사용자에서 에이전트로 바뀌었다. 사용자만 아는 값이 없음을 실측했다(a21 §2). 실행 설계는 a21 이 정본이다.

| 과제 | 무엇을(에이전트) | 수단 | 확인 방법(AC) | batch |
|---|---|---|---|---|
| UTODO-0026 | xkxk 정본 원격을 서버 GitLab `xkxk/xkxk`(원격 `gitlab`)로 옮기고 GitHub 를 push 미러로 둔다 | 서버 관리 rails runner·GitLab API·`wt_lib.py push`·`gh` 배포 키 | `git ls-remote gitlab main` == HEAD(AC-1401), GitHub·GitLab main sha 일치(AC-1403) | B24-1 |
| UTODO-0027 | 로컬 Windows 에 GitLab Runner 를 사용자 프로세스로 설치·등록·실행(shell, `shell = "pwsh"`, 태그 `xkxk-win-shell`, `concurrent = 1`) | `tools/runner_ctl.sh`·`tools/gitlab_ctl.py runner-token` | API online(AC-1404), `xkxk_ui_verify` success(AC-1405) | B24-1 |
| UTODO-0028 | INFRA.md §10 에 피드 4키·러너 등록 정보·토큰 만료일 기재, CI masked 변수 4키 등록 | `tools/gitlab_ctl.py ensure-token`·`ensure-variables` | `python3 -B tools/feed_config.py status` rc=0(AC-1406) | B24-1 |
| UTODO-0025 | (조치 아님) 게시·서버 소비 PASS 때 ohoops 알림 | `ohoops_notice.py check` | READY(AC-1409) | B24-2 |

- 에이전트는 토큰 값을 문서·로그·출력에 쓰지 않는다(`***`, AC-1417). 이월 4항목(§2)은 B24-1·B24-2 에서 실행한다. 도구·CI 정의는 바꾸지 않는다.

## 11. 대안 기각(D12)

1. 로컬 피드(`artifacts/feed`)를 ohoops 에 바로 알려 착수시키기 — a4 §5·UTODO-0025 조건(사내 피드 게시) 위반이라 기각했다.
2. GitHub Packages 로 임시 게시 — Q1 확정(서버 GitLab) 위반이고 토큰이 필요해 기각했다.
3. 러너를 WSL 리눅스 러너로 — Q2 확정(로컬 Windows shell)과 Windows `dotnet.exe`·adb 경로 차이로 기각했다.
4. CI 작업 본문을 YAML 에 길게 — a3 §9 "CI 는 같은 스크립트를 부르기만" 위반이라 기각했다.
5. 토큰을 nuget.config 로 저장소에 두기 — 자격증명 커밋 금지라 기각했다.

## 12. 한계

- 2026-12-04 B24-2 에서 실게시·서버 소비를 실측했다(§3.3). 아래 첫 항목의 "사용자 조치 뒤에만" 은 그 전 상태다. §3.2 의 "확인 필요" 중 패키지 전용 scope·deploy token 사용자 이름·`--api-key` 없는 게시는 §3.3 으로 확인됐고, 중복 차단 오류는 409 Conflict 다.

- 실게시·서버 소비·러너 실행은 사용자 조치 뒤에만 실측된다. 이번 사이클 판정은 dry-run·설정 부재 rc=3·로컬 리허설까지다.
- §3.2·§6.3 의 "확인 필요" 항목(`--api-key` 없는 nuget.config 자격증명 push 의 PAT 동작·패키지 전용 scope·deploy token 사용자 이름·기본 계정의 WSL 배포판 가시성·중복 차단 오류 문구)은 실러너·실피드에서 확인한다. 확인 결과가 설계와 어긋나면 이 문서를 먼저 고친다.
- 로컬 리허설은 Windows 러너가 아니라 WSL 에서 `wsl.exe` 재진입으로 같은 진입을 흉내 낸 것이다. 러너 계정·builds 폴더 차이는 실러너 실행(AC-814)에서만 확인된다.
