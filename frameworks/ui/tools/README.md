# tools — 별별UI 개발·검증 도구 색인

> tools_root 색인이다. 이 폴더의 도구는 2026-11-24 Pd 저장소 `poc/ui/tools/`(커밋 `157403c`)에서 그대로 옮겨 왔다. 원본 Pd 에는 이 색인이 없었다.
> 실행 기준 폴더는 영역 루트 `frameworks/ui` 이다. 예: `cd frameworks/ui && python3 -B tools/check_layers.py --self-test`.
> 경로 표기 `poc/ui` 는 옛 저장소의 위치다. 새 홈에서는 `frameworks/ui` 로 읽는다. 2026-11-24 UTODO-0001 처리(커밋 11e47c3)로 도구의 동작 경로는 새 홈 기준으로 고쳤다. 처리 결과와 남은 흔적은 `plan/90_결정관리/이전기록_2026-11-24_경로고정목록.md` §5 에 있다.

## 빌드·실행

| 경로 | 용도 | 재사용 이유 | 실행 명령 | 상태 |
|---|---|---|---|---|
| `tools/build_desktop.sh` | 데스크톱 시험대 실행 프로젝트(`host_identity.json` 의 `desktop.project_dir`, 호스팅 라이브러리 `src/xkxk.frameworks.ui.hosting.desktop` 를 함께 빌드)를 Windows dotnet.exe 로 비증분 빌드(WSL 에서 실행) | 데스크톱 빌드의 단일 경로 | `bash tools/build_desktop.sh --bg [Debug\|Release\|R2R\|Work\|Product]` → `logs/build_desktop_<시각>.log` 와 `.rc` | 새 홈에서 동작(스크립트 위치 기준 상대 해석). 주석에 `poc/ui` 문구 1곳 잔존 |
| `tools/build_browser.sh` | 브라우저 시험대 실행 프로젝트(`browser.project_dir`, WASM, 호스팅 라이브러리 `hosting.browser` 포함) 정적 번들 publish | 웹 번들 빌드 | `bash tools/build_browser.sh --bg [Release\|Debug]` | 경로 문구 없음 |
| `tools/build_android.sh` | Android 시험대 실행 프로젝트(`android.project_dir`, 호스팅 라이브러리 `hosting.android` 포함) 비증분 빌드 | Android 빌드 | `bash tools/build_android.sh --bg [Debug\|Release] [PdDiagnostics=true\|false]` | 경로 문구 없음 |
| `tools/pack_local.sh` | 별별UI 라이브러리 8개를 로컬 피드로 pack(B17 D2·D4). 기본 `--both` 는 `pack_docs_stage.py` 로 docs 단계 폴더를 만든 뒤 PdDiagnostics=false → `artifacts/feed`, true → `artifacts/feed-diag` 로 pack 하고 `vendor/feed` 의 Avalonia.Browser 패치판을 두 피드에 복사. `--baseline <커밋>` 은 `git archive` 임시 트리(`bin_pkg/baseline_tree_*`, 끝나면 삭제)에서 제품판을 `artifacts/baseline` 에 pack(패키지 검증 기준판). Release 빌드 잠금 안에서 실행. 템플릿 패키지(xkxk.frameworks.ui.templates) 포함 — `pack_template` 단계가 만든 피드마다 함께 pack 한다(B21 A11, 기준판에는 없음). 소스 생성기 패키지(`xkxk.frameworks.ui.generators`)도 `pack_generator` 단계가 만든 피드마다 둔다(B22, 판은 `src/Directory.Build.props`, 진단 구분 없이 한 번 만들어 복사, 기준판에는 없음) | 패키지 소비 시험(`test/framework/measure/pack_consume.sh`)·패키지 검증 기준판의 단일 pack 경로. `artifacts/` 는 git 제외(루트 `.gitignore`) | `bash tools/pack_local.sh [--bg] [--product\|--diag\|--both] [--baseline 8a6d269] [--out artifacts]` → `logs/pack_local_<시각>.log`·`.rc`(0 성공·1 pack 실패·2 인자 오류) | 2026-11-30 신설(B17) |
| `tools/pack_docs_stage.py` | nupkg 에 실을 영역 `docs/` 를 `bin_pkg/docs_stage/docs/` 로 복사하고, docs 밖을 가리키는 상대 링크는 대상 파일을 `docs/_repo/<저장소 상대경로>` 로 함께 복사해 링크를 고친다(원본 무변경, B17 D8·UTODO-0035). 코드 펜스·인라인 코드·URL·앵커는 건드리지 않는다 | 패키지 안 문서 링크가 저장소 밖에서도 풀리게 한다. pack_local.sh 가 pack 전에 부른다 | `python3 -B tools/pack_docs_stage.py [--src docs] [--out bin_pkg/docs_stage] [--check-only]` → 마지막 줄 JSON `{files,rewritten,unresolved,…}`, unresolved>0 이면 rc 1 · `--self-test`(13사례) | 2026-11-30 신설(B17) |
| `tools/one_zero_check.py` | 1.0 체크리스트(a19 §6 ①~⑭) 판정기. 증거 파일만 읽어 pre(①~⑩ → `logs/b21/raw/one_zero_pre.json`)·post(①~⑭ → `logs/b21/AC-1130.json`, ⑭ 라이브러리 8개 PublicAPI 줄 집합 전환 전후 대조 `line_set_equal`)를 판정한다. 증거 부재는 MISSING, `--since` 이전 증거는 STALE 로 FAIL | 1.0 이후 판 전환 때마다 같은 체크리스트로 재판정한다 | `python3 -B tools/one_zero_check.py --ac-dir logs/b21 --q4 B --phase pre\|post [--base <전환 전 커밋>] [--pack-log <로그>] [--pack-consume <json>] [--template-smoke <json>] [--since <ISO>]` → rc 0 PASS·1 FAIL·2 인자 오류 · `--self-test`(6사례) | 2026-12-03 신설(B21) |
| `tools/build_lock.sh` | 같은 Configuration 빌드 직렬화 잠금(source 해서 씀) | 빌드 스크립트 3종이 공유 | `source tools/build_lock.sh; pd_build_lock <ROOT> <Configuration> <LOG>` | 경로 문구 없음 |
| `tools/build_avalonia_browser_pd.sh` | Avalonia.Browser 유휴 rAF 패치판을 로컬 피드로 pack(기본 dry-run) | 패치판 재생성 | `bash tools/build_avalonia_browser_pd.sh` | 경로 문구 없음 |
| `tools/build_font_subset.py` | 웹·Android 임베드 한글 글꼴 부분집합 재생성 | 글꼴 글자 추가 때 | `python3 -B tools/build_font_subset.py` | 경로 문구 없음 |
| `tools/check_build_rc.sh` | 최신 빌드 로그의 `<로그>.log.rc` 와 `오류 0개`·`0 Error(s)` 표기로 축별 빌드 성공 판정(UTODO-0016) | 검수 조건이 빌드 rc 를 읽을 때 `.log.rc` 이름을 한곳에서 맞춘다 | `bash tools/check_build_rc.sh [desktop\|browser\|android\|all] [--logs <폴더>]` → 0=모두 PASS·1=FAIL·2=인자 오류 | 2026-11-24 신설 |
| `tools/safe_click.ps1` | 물리 클릭 전 좌표계·창 소유권(ExpectedProcessId)·DPI 3축을 검증한 뒤에만 클릭·끌기하는 가드 | 실입력 시험(`test/desktop/measure/retest_real_input.py` 의 `SAFE_CLICK`)이 공유하는 클릭 경로 | `retest_real_input.Rig.click` 이 호출(직접 실행 시 `powershell.exe -File tools/safe_click.ps1 -ScreenX <x> -ScreenY <y> -ExpectedProcessId <pid>`) | 2026-11-24 Pd `.claude/scripts/safe_click.ps1`(기준 커밋 867b432)에서 본문 무변경 복사. 그전에는 xkxk 에 없어 실입력 시험이 깨졌다. 2026-11-25(D-7) 클릭 주입을 injections.jsonl 에 기록(PC 비움 감시기 제외 대상) — safe_wheel.ps1 과 같은 형식(t_ms·kind·x·y·source)으로 `logs/pcaway/injections.jsonl` 에 `<kind>_pre`→`<kind>`/`<kind>_failed`(kind=click·dblclick·drag·wheel·cursor_move)를 남기고, `-InjectionLog` 로 경로를 바꿀 수 있으며 기록에 실패하면 입력하지 않는다 |
| `tools/run_desktop_bg.sh` | Desktop 을 비전경·stdio 분리로 기동하고 실존 2회 확인(자기 PID 가 0 으로 세지면 0.5초×6 재시도, UTODO-0088) | 시험 기동 표준 | `bash tools/run_desktop_bg.sh [--conf Debug] -- <앱 인자>`, 재시도 함수 자체 시험 `bash tools/run_desktop_bg.sh --self-test` | 경로 문구 없음 |
| `tools/run_desktop_bg_selftest.sh` | run_desktop_bg.sh 의 --data-dir fail-closed·옛 상위 폴더 거부·대조 기준 `# user_pd` 불일치 재기준(.stale 보관)을 dry-run 으로 확인(음성 3·양성 1·사례③ 1·정적 2, 앱 미기동, 사례③은 임시 폴더를 `PD_DRYRUN_UFDIR` 로 주입) | 기동 가드를 고친 뒤 회귀 확인 | `bash tools/run_desktop_bg_selftest.sh` | 경로 문구 없음 |
| `tools/slot_handoff.sh` | 데스크톱 실행 슬롯 소유자 이관 | 실행 슬롯 교착 방지 | `bash tools/slot_handoff.sh <새 소유자\|없음> [메모]` | 경로 문구 없음 |
| `tools/serve_browser.sh`·`tools/serve_browser.py` | WASM 번들을 127.0.0.1 에 서빙 | 웹 시험 서버 | `bash tools/serve_browser.sh start [포트=5791] [번들경로]` | 경로 문구 없음 |
| `tools/pdctl.py` | 실행 중 PoC 앱 원격 제어 서버에 명령 전달 | 시험 자동화 클라이언트 | `python3 -B tools/pdctl.py <명령>` | 2026-11-24 경로 고정 해소(동작 줄에 옛 경로 없음) |
| `tools/host_identity.json`·`tools/host_identity.py` | 실행 호스트 정체성·경로 값의 단일 출처(실행 파일·프로세스 이름, 프로젝트 폴더, APK·패키지, 데이터 폴더 세그먼트, 인스턴스 접두 — 영역 루트 기준 상대 경로)와 그 접근자 | 호스트 이름·위치(호스팅 라이브러리·시험대 실행 프로젝트 포함)가 바뀌어도 스크립트·시험은 이 값만 읽게 해 하드코딩을 막는다(`test/framework/judge/host_paths_check.py` 가 감시) | 파이썬 `import host_identity`(`load()`·`get(키)`·`path(키, …)`), 셸 `python3 -B tools/host_identity.py get <키>`(없는 키 rc=2) | 2026-11-28 신설(B11-1). `test/common/_paths.py`·`tools/pdctl.py` 가 재노출 |

## 사내 피드·알림(B18)

> 피드 주소·토큰 값은 이 색인과 저장소 파일·로그에 적지 않는다. 환경변수 `XKXK_FEED_URL`·`XKXK_FEED_USER`·`XKXK_FEED_PUSH_TOKEN`·`XKXK_FEED_READ_TOKEN`(CI 는 러너 변수) 또는 `INFRA.md` §10 에서만 읽는다. 값이 없거나 자리표시 문구(`사용자 기재` 등)면 rc 3 과 `WAIT_USER_ACTION <키>` 이며 통과가 아니다. 설계는 `plan/05_아키텍처/02_별별UI_프레임워크화_계획_부록/a17_사내피드_CI게이트.md`.

| 경로 | 용도 | 재사용 이유 | 실행 명령 | 상태 |
|---|---|---|---|---|
| `tools/feed_config.py` | 사내 피드 설정 4키를 환경변수 → `INFRA.md` §10 순서로 읽어 유무를 보이고(값은 `***`), 자격증명이 든 임시 nuget.config 를 만든다(토큰을 셸 변수·로그에 내지 않는다) | 게시(`publish_feed.sh`)·서버 소비(`pack_consume.sh --feed server`)·CI 작업이 같은 설정 읽기 경로를 쓴다 | `python3 -B tools/feed_config.py status` · `nugetconfig --mode push\|read --out <파일> [--source-name xkxk-feed]` · `mask`(표준입력의 값·URL 을 `***` 로 가림) — 셋 다 `[--infra <INFRA.md>]` · `targets --feed-dir <폴더> --version <판>`(게시 대상 9개를 `pack_check.py` 상수로 확인) · `--self-test`(16사례, 자리표시 문구 사례의 `placeholder_rc=3` 출력). rc 0=정상·1=targets 누락·자기시험 실패·2=인자 오류·3=`WAIT_USER_ACTION <빠진 키>` | 2026-12-01 신설(B18 D2) |
| `tools/publish_feed.sh` | 로컬 제품 피드(`artifacts/feed`)의 nupkg 를 `pack_check.py` 로 검사한 뒤 사내 피드에 게시. `--dry-run` 은 게시하지 않고 자격증명도 읽지 않으며 `DRY-RUN <nupkg 이름>` 9줄만 낸다. 임시 nuget.config 는 끝나면 지운다 | 사전판 게시를 매 판 같은 검사·같은 순서로 반복한다. CI publish 작업(`ci_job.sh publish`)이 부르고, 소비 쪽(`pack_consume.sh --feed server`)과 설정 읽기를 같이 쓴다 | `bash tools/publish_feed.sh [--feed-dir artifacts/feed] [--infra <INFRA.md>] [--dry-run] [--self-test(9사례)] [--help]` → 결과 `logs/publish_feed/<시각>.json`(최근 10개), 끝 줄 `# publish_feed end … rc=<n>`. rc 0=성공·1=pack_check 실패·대상 누락·push 실패·2=인자 오류·3=`WAIT_USER_ACTION` | 2026-12-01 신설(B18 D3). 실게시는 사용자 조치(UTODO-0026~0028) 뒤 |
| `tools/ohoops_notice.py` | ohoops(저장소 밖 소비 제품) UI 개발 가능 알림 판정. 증거 폴더의 게시(AC-812)·서버 소비(AC-813) 증거가 둘 다 PASS 면 READY, 아니면 NOT_READY 로 알림문(`status:` 줄·판·조건 표·빠진 사용자 조치·문서 진입점 `frameworks/ui/docs/README.md`·통지 문안)을 쓴다. 알림문에 UUID 형식·`team_name`·`state` 낱말이 들어가면 쓰지 않는다. 통지 자체는 하지 않는다(odone 에서 리드가 한다) | 피드 게시·소비 결과가 바뀔 때마다 같은 조건으로 알림 여부를 다시 판정한다(UTODO-0025) | `python3 -B tools/ohoops_notice.py check [--evidence-dir logs/b18] [--out <md, 기본 <증거 폴더>/ohoops_notice.md>] [--version V]` · `--self-test`(15사례: READY 1·NOT_READY 8·금지 문자열 거부 4·입력 오류 2). rc 0=READY·3=NOT_READY·2=입력 오류·쓰기 거부 | 2026-12-01 신설(B18 D7) |

## 계층·정적 검사

| 경로 | 용도 | 재사용 이유 | 실행 명령 | 상태 |
|---|---|---|---|---|
| `tools/check_layers.py` | 클라이언트 계층 정적 검사(참조 방향·줄 수·헤더) | 레이어 분리 원칙 게이트. 소스 생성기 층(`src/xkxk.frameworks.ui.generators`, B22)은 다른 층 프로젝트·Avalonia·Dock 참조와 그 `using` 지시문을 금지한다(생성 코드 문자열 안의 이름은 허용) | `python3 -B tools/check_layers.py [--self-test]` | 2026-11-24 기본 `--root` 를 영역 루트로 고침. 옛 경로 문구 해소 |
| `tools/check_layers_parts.py` | 템플릿 부품 이름 계약 검사(check_layers.py 가 호출) | 계층 검사 보조 | check_layers.py 가 부름 | 경로 문구 없음 |
| `tools/check_layers_consumer.py` | 프레임워크 소비 경계 검사(InternalsVisibleTo 금지·test/framework 의 Internal·NonPublic 접근 금지, testbed 는 비활성 골격) | 별별UI 프레임워크화 공개 경계 게이트 | check_layers.py 가 부름. 단독 `python3 -B tools/check_layers_consumer.py [--self-test]` | 2026-11-26 신설(B02). 규칙은 check_layers_rules.json 의 consumer_rules |
| `tools/check_layers_rules.json` | 계층 규칙(층별 금지 참조·패키지·패턴) | check_layers.py 입력 | — | 2026-11-24 경로 6곳을 영역 상대(`src`·`tools`)로 고침 |
| `tools/classify_layers.py` | 소스 계층 분류기, `LAYERS.md` 재생성 | 계층 분류표 정본 생성 | `python3 -B tools/classify_layers.py [--check]` | 2026-11-24 `SRC`·기본 `--root`·출력 경로를 영역 기준으로 고침. 생성 문구·사용 주석도 새 홈 기준으로 고쳐 LAYERS.md 를 재생성했다(`--check` rc=0) |
| `tools/classify_layers_overrides.json` | 분류기 고정 예외(사유 필수) | classify_layers.py 입력 | — | 2026-11-24 경로 설명 해소 |
| `tools/partial_gate.py` | partial 선언 여러 파일 분산 위반 게이트 | partial 쪼개기 금지 원칙 | `python3 -B tools/partial_gate.py [src 경로]` | 2026-11-24 `DEFAULT_SRC` 를 스크립트 위치 기준 `../src` 로 고침(경로 인자 없이 실행 가능) |
| `tools/check_i18n.py`·`tools/check_i18n_rules.py`·`tools/check_i18n_scan.py` | 다국어 정적 검사(키 집합·하드코딩 한글·사전 키). 본체 `check_i18n.py` 가 규칙 모듈 `_rules`(사전 대조·제품 이름 허용 목록·목록 컨트롤 표시 경로·기동 전 사전 사본 일치)와 측정 모듈 `_scan`(소스 걷기·주석 제거·하드코딩 한글·사용 키 수집)을 불러 쓴다 | 다국어 회귀 방지 | `python3 -B tools/check_i18n.py [--report-only] [--json 결과.json] [--remote]` | 2026-11-29 B14 에서 3파일로 나눴다(각 300줄 이하). 사전 탐색에 `testbed/*/Localization/*.json` 을 더했고, 접두별 ko↔en 키 대조에서 ko·en 밖 언어 파일(예 `testbed.extend.ja.json`)은 빼되 사용 키 존재 검사에는 넣는다. `poc/ui` 문구 잔존 없음 |
| `tools/check_tour_catalog.py` 외 `_format`·`_rules`·`_selftest` | 도움말 투어 카탈로그 정적 검사 | 투어 커버리지 회귀 방지 | `python3 -I tools/check_tour_catalog.py [--self-test]`(B11-4 부터 셸 메뉴 AutomationId·모바일 목록 desktopIds 를 `ShellMenuTable*.cs` 뿐 아니라 시험대 `testbed/xkxk.frameworks.ui.testbed/TestbedMenus*.cs` 리터럴에서도 읽는다. 데모·벤치 8행이 표에서 시험대 등록으로 옮겨져 자동 설명 대상이 같다. 자기시험 사례는 8행 이전과 무관해 그대로 26건) | 사용 주석에 `poc/ui` 문구 잔존 |
| `tools/check_assembly_closure.py` | 제품 산출물 어셈블리 TypeRef/MemberRef 폐포 검사 | 제품 빌드 누락 탐지 | `python3 -B tools/check_assembly_closure.py <폴더\|apk>` | 경로 문구 없음 |
| `tools/check_product_web.py`·`tools/q9_product_allowlist.json` | 제품 산출물의 진단 기능 부재(Q9) 판정 | 제품 판정 게이트 | `python3 -B tools/check_product_web.py <wwwroot\|폴더\|apk>` | 경로 문구 없음 |
| `tools/check_icons.py` | 산출물에 앱 아이콘이 들어갔는지 파일 검사 | 아이콘 회귀 방지 | `python3 -B tools/check_icons.py --exe … --apk … --web …` | 2026-11-24 경로 문구 해소 |

## 문서 생성

| 경로 | 용도 | 재사용 이유 | 실행 명령 | 상태 |
|---|---|---|---|---|
| `tools/gen_api_docs.py`(보조 `gen_api_docs_parse.py` PublicAPI·`///` 주석 파서, `gen_api_docs_parse_record.py` record 컴파일러 생성 멤버(연산자 `==`/`!=`·`<Clone>$`) 분류, `gen_api_docs_render.py` Markdown 렌더) | `src/*/PublicAPI.Shipped.txt`·`Unshipped.txt` 와 셸 프로젝트 `*.cs`(`bin`·`obj` 제외)의 `///` 주석, 셸 메뉴 표 `src/xkxk.frameworks.ui.data/Navigation/ShellMenuTable.cs`(08 셸 메뉴 ID 의 부모·종류·순서·명령 ID 열)로 소비자용 공개 API 명세 `docs/api/*.md` 생성 | 공개 API 를 바꿀 때마다 명세를 다시 만들고 낡음을 판정한다(손 편집 금지) | `python3 -B tools/gen_api_docs.py [--root <영역 루트>]`(생성) · `--check`(디스크와 비교, 0=같음·1=불일치·2=입력 오류) · `--prune`(생성 대상이 아닌 `docs/api/*.md` 삭제) · `--self-test` | 2026-11-26 신설(B07b) |
| `tools/gen_api_docs_extra.py` | 공개 API 명세 생성기(`gen_api_docs.py`)의 보조 모듈. PublicAPI txt 밖이지만 소비자에게 공개하기로 한 화면 층 형식(명시 허용 목록 `EXTRA_TYPES`, 예 views 의 `UiWindowViewRegistration` 의 `Register` 오버로드)을 소스 `.cs` 에서 읽어 공개 표면에 더한다 | 소비자 공개 예외 형식을 명세에 싣기 위함. 허용 목록 밖 형식은 끌어오지 않는다 | `gen_api_docs.py` 가 import 해 쓴다(단독 실행 없음) | 2026-11-27 신설(B10) |

## 아이콘·그림

| 경로 | 용도 | 재사용 이유 | 실행 명령 | 상태 |
|---|---|---|---|---|
| `tools/make_icons.py` | 원본 그림 한 장으로 전 플랫폼 앱 아이콘 재생성 | 아이콘 교체 때 | `python3 -B tools/make_icons.py [--source 그림.png]` | 2026-11-24 경로 문구 해소 |
| `tools/make_logo.py` | 로고 원본으로 전 플랫폼 아이콘 트리 생성 | 로고 교체 때 | `python3 -B tools/make_logo.py --out <폴더> --preview <폴더>` | 2026-11-24 UTODO-0012 처리로 출력 트리를 영역 루트 상대 경로 그대로(`<out>/src/...`·`<out>/assets/...`) 만든다. 옛 `<out>/poc/ui/...` 구조는 없앴다 |
| `tools/capture_win_ref.ps1` | Windows 표준 창을 화면 밖 PrintWindow 로 캡처 | 창 크롬 기준 비교 | `powershell.exe -File tools/capture_win_ref.ps1 -OutDir <폴더>` | 경로 문구 없음 |
| `plan/_build/menu_icons.py`(tools 밖) | 메뉴 ID 별 SVG·axaml·C# 카탈로그 생성 | 메뉴 아이콘 정본 생성 | `python3 -B plan/_build/menu_icons.py --check` | 2026-11-24 출력 경로 2줄을 영역 기준으로 고침. 데이터 `menu_icon_data.py`·`icon_glyphs.py`·`menu_data.py` 동반. `menu_tree.py` 는 옮기지 않았다(02_메뉴구조 재생성은 Pd 에서) |
