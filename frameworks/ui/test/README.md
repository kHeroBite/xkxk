# PD UI 시험 도구 (frameworks/ui/test)

다음 사이클에도 그대로 쓰는 시험 도구 모음이다. 판정 규칙·결과·증거는 각 회차의 `logs/<에이전트>/<회차>/` 에 남고, 여기에는 도구만 둔다. 2026-10-31 D-TESTDIR 로 tools/·logs/ 에서 옮겨 모았다.

판정 값·측정 규칙·판정 지표·추가 시험 기준의 현행 정본은 `plan/04_기술스택/03_PoC_UI_합격기준_Mars실측.md` §6(측정 규칙은 §6.2, 판정 지표는 §6.3)이다. 이 문서의 도구 설명이 그와 다르면 §6 을 따른다.

## 계층 (D-LAYER)
| 폴더 | 계층 | 하는 일 |
|---|---|---|
| `common/measure/` | 측정 | 원격 호출 기록(retest_remote), 사용자 파일 md5(retest_user_files), CDP 다리, 창 사각형·전경·전경 감시, 화면 캡처 |
| `common/testdata/` | 고정 자료 | 레이아웃 Version 1 표본(README 참고) |
| `desktop/measure/` | 측정 | 창 메뉴·SDI·Z순서·재기동 복원 구동기, ui20 라이브러리·기기 Chrome 실행기, q10 측정 |
| `desktop/judge/` | 판정 | ui20_rules.py(규칙)·ui20_check.py(판정 진입점) |
| `web/measure/` | 측정 | 브라우저 공용 라이브러리(retest_browser·2·11), CDP 탐침, web_q15*, 웹 스모크 |
| `mobile/measure/` | 측정 | Android 공용 라이브러리, 기기 Chrome 시나리오 실행기, retest_android_c2fix(설정 줄·패널 본문 터치·SDI 합류 원자료), c3_layout_android(UI 형 규칙 L2·L3·L4 에뮬레이터 측정 — ui.style·nav.menu·menu.list·ui.find 원격 값, 회전·wm size·애니메이터 배율 0, 판정 목록을 같은 JSON 에 기록. 폰·태블릿 AVD 판본마다 `--role phone\|tablet` 로 재사용) |
| `mobile/judge/` | 판정 | c2fix_rules.py(retest_android_c2fix 결과를 수치 기준으로 판정, rc 0·1·3) |
| `perf/measure/` · `perf/record/` | 측정 · 기록 | PNG 비교, CPU 표본, 헤드리스 성능, 웹 캡처 · 차트 판정 집계표. 웹 측정 브라우저는 Chrome 계열이다(사용자 지시 2026-10-31 21:06). Edge 시절 `edge_headless_perf.py`·`edge_perf_runs.py` 는 `archive/retired/perf/measure/` 로 옮겼다(새 측정에 쓰지 않는다). GPU 웹 측정이 다시 필요하면 Chrome판을 새로 만든다(성능 측정은 사용자가 PC 를 쓰지 않을 때만) |
| `framework/contract/` | 계약 시험(앱 없음) | 별별UI 공개 계약(셸 `Framework/`, UADR-0009) 시험 C01~C80(C74~C80 은 B10 아래 행, C63~C73 은 B09 — C63~C67 저장 형식 6 `LayoutMigrationChecks.cs`, C68~C73 창 레지스트리 `WindowRegistryChecks.cs`). 빌더·옵션 기본값, 모듈 구성 순서·진단(XKUI0001~0003·0101), 오류 정책, 서비스 등록부, 정의 밖 열거값, C16 공개 멤버 선택 파라미터 0건(원칙 2 의 강제 수단), C17 `IUiModule` 동결(멤버 수 고정·`AddModule` 인자 `UiModule`), C18 `XkxkUiBuilder`·`XkxkUiApplication` 생성자 비공개, C19~C23 호스트 옵션(`UiHostOptions` 기본값·Build 보존·`Host` 대입 불가·`ApplicationId` 보존·UseXkxkUi 의 App 연결은 비 null 만, 옵션 우선), C24~C27 앱 컨텍스트(B04, UADR-0011), C28~C32 컨텍스트 서비스(B05, UADR-0012, `ContextServiceChecks.cs`, 실행 순서는 아래), C33~C45 아이콘·명령 레지스트리(B06, UADR-0013, `IconRegistryChecks.cs` C33~C38·`CommandRegistryChecks.cs` C39~C45). C33 `Icons`·`Commands`·`Diagnostics` 비 null·같은 인스턴스, C34 생성 공급자 `xkxk.generated` 맨 끝·키 개수는 생성 상수로 계산(하드코딩 금지), C35 `AddGeometry`·`Remove`·소유(XKUI0207)·새 키 Replace(P1), C36 아이콘 규칙 진단 XKUI0201~0203, C37 생성 키 재정의·복귀, C38 공급자 우선순위·XKUI0205·0206(예약 `xkxk.`)·XKUI0207, C39 기본 명령 61개(`ShellCommandIds.All`, B07 갱신: 중복 0·Owner `xkxk.shell`·아이콘 해석·문구 키 존재·`Commands` 앞 61개 순서 = All), C40 앱 없음에서 기본 명령 실행, C41 사용자 명령 실행·문맥, C42 명령 규칙 진단 XKUI0301~0309(단축키 문법·예약·소유는 표 구동), C43 빌더 지연 검사와 Build 뒤 등록(P4), C44 명령 Remove·Changed·사본·재등록 순서(P1), C45 셸 기본 명령 대체와 자리 유지(P3, 대체 상태를 남기는 마지막 레지스트리 시험). 이 시험들은 진단 코드 XKUI02xx·XKUI03xx 를 쓴다. C28 `Settings` 비 null·항상 같은 인스턴스, C29 `Themes` 비 null·같은 인스턴스·내장 테마 1개 이상·공개 생성자 0, C30 `Tour` 비 null·같은 인스턴스·내장 단계 1개 이상·`TourCatalog.All` 수 일치이고 `ReadJson()`=null 대역 소스를 `UseSource` 로 넣으면 단계 0·`UseSource(null)` 원복하면 다시 1개 이상, C31 `Monitors` 비 null·같은 인스턴스·공개 생성자 0·기본 `CurrentProvider` null·`HasMonitors` false 이고 손으로 쓴 대역 공급자(모니터 2개)를 `UiHostOptions.MonitorProvider` + `UseXkxkUi` 로 붙이면 `CurrentProvider` 같은 참조·`Items` 2개·`MonitorsChanged` 뒤 1개(B21 에 `Provider` setter 가 지워져 공개 해제 경로가 없으므로 대역이 프로세스에 남는다), C32 `UiHostOptions.MonitorProvider` 기본 null·`UseXkxkUi` 연결 뒤 `XkxkUi.Current.Monitors.CurrentProvider` 가 넘긴 대역·공급자 교체 때 이전 대역 구독 해제·null 옵션은 기존 값을 바꾸지 않음(대역은 남는다). 대역·원복 규칙은 C26 과 같다(프로세스 전역 상태). C24 `XkxkUi.Current` 비 null·항상 같은 인스턴스·구현 형식 비공개·`Localization` 비 null, C25 `Loc.Tr(k)`=`Get(k)`=인덱서·`{0}` 키의 `Loc.Tr(k,7)`=`Format(k,7)`·`Languages` 가 `UiLanguage` 목록이고 기본 언어가 첫 항목·`Language` 변경이 `Get`·`Loc.Tr` 에 반영되고 원복(콘솔의 `Dispatcher.UIThread.Post` 가 막히면 Language 부분을 빼고 사유를 결과 JSON 에 남김), C26 미등록 `Views` 예외·`RegisterViews(null)` 예외·손으로 쓴 `FakeViewRegistry`(`IViewRegistry` 13멤버, 멤버가 늘면 컴파일이 깨지는 동결 검출기)를 `RegisterViews` 로 넣으면 `XkxkUi.Current.Views` 가 같은 인스턴스이고 대역2 를 다시 넣으면 대역2 로 바뀐다(프로세스 전역 상태를 남기므로 C28~C72 뒤에 돈다), C27 공개 리플렉션만 써서 `IUiAppContext`·`IUiLocalizer` 공개 멤버 목록이 설계와 같고 `IUiAppContext` 공개 구현 형식이 0 임을 본다. C131 B21 제거 확인(UADR-0027, `AppContextChecks.cs`, 표식 `B21`) — 공개 리플렉션만 써서 위임 접근자 9종(`App.MainViewModel`·`App.Shell`·`ViewRegistry.Current`·`Loc.Instance`·`UiSettings.Current`·`ThemeCatalog.Current`·`TourCatalog.Current`·`MonitorMenuViewModel.Instance`·`MonitorMenuViewModel.Provider`)이 공개 정적으로 0개(형식째 없어도 통과), App 호스트 주입 setter 8종(`StartupArgs`·`LayoutStore`·`SettingsStore`·`ConfigureMainWindow`·`VisibleFrameOf`·`CreateHostWindow`·`WindowHost`·`LayoutLibraryStore`)은 getter 만 공개(`GetSetMethod()==null`), `Loc.Tr`(오버로드 2개 이상)·`DesignThemeResolver.Current`·`App.DocumentViews` get·set 은 남음을 본다. 정의 쪽 제거는 `judge/app_context_check.py`·`judge/context_services_check.py`·`judge/host_injection_check.py` 가 정적으로 본다. C22·C23 의 원복(`AppStaticSnapshot`)도 B21 부터 setter 대신 `UseXkxkUi` 재연결이라 null·빈 Args 원값은 되돌리지 못한다(뒤 시험은 이 값을 읽지 않는다). C46~C62 메뉴 레지스트리(B07, UADR-0014, `MenuRegistryChecks.cs` C46~C53·C60·C61 / `MenuRuleChecks.cs` C54~C59·C62, 진단 XKUI04xx·XKUI0310). C46 `Menus` 비 null·같은 인스턴스·모듈 `ui.Menus` 비 null, C47 기본 셸 메뉴(최상위 앞 4개 file·window·view·system, `ShellMenuIds.All` 등록·Owner `xkxk.shell`·`AutomationId` 접두 `shell.mnu`·중복 0), C48 `InsertAfter` 자리·Changed(Added)·`GetState` 제목·아이콘이 명령 기본값·`AutomationId` 기본 `menu.<id>`, C49 `InsertBefore` 와 없는 앵커(맨 뒤 + XKUI0404), C50 부모 없음·부모가 Command(XKUI0403), C51 종류 위반(XKUI0406), C52 중복(XKUI0402, 첫 등록 유지)·`Replace` 자리 유지(P3)·없는 ID `Replace`→Added(P1), C53 새 `xkxk.*` 거부(XKUI0407)·기존 `xkxk.*` `Replace` 허용·Owner 이동(상태를 남기는 마지막 메뉴 시험), C54 `Remove` 소유(P2, XKUI0408, 하위 메뉴는 같은 주체 자식만일 때 자식째), C55 `Move`·`ToRoot`·순환·없는 대상(XKUI0410), C56 `SetHidden` 과 VisibilityChanged(다른 주체 허용·Owner 불변), C57 조건 대리자의 `UiMenuContext` 와 예외(XKUI0411 Warning, 키당 1회), C58 없는 명령(XKUI0405, 항목 유지·비활성), C59 모듈 빌드의 Build 끝 검사(Collect 진단·Throw 예외), C60 모바일 힌트 공개 대조(`NavMenuCatalog.Entries` 63개 ↔ `Menus.Items` 의 Mobile 정의, 소비자 Mobile 사본 — 내부 `MobileMenuProjection`·`MobileNavViewModel` 은 부르지 않는다), C61 `ShellCommandIds.All` 61개·B06 23개 순서·신규 38개·셸 메뉴 `CommandId` 전부 등록·확대/축소 ID 없음, C62 단축키 충돌 XKUI0310(Warning, 정규화 비교)과 `UiRegistryChangeKind` Moved=5·VisibilityChanged=6. 시험은 시험마다 고유 ID 를 쓴다. 실행 순서는 C01~C23 → C28~C72(C53 제외) → C24~C27·C131 → C53 → C73 이다(C26 은 화면 등록 상태를, C53 은 셸 메뉴 Owner 를 바꾼다). 셸 하나만 참조하고 공개 API 만 쓴다(InternalsVisibleTo·`BindingFlags.NonPublic` 금지). 인자 `--out <json>`(기본 `logs/contract_check.json`)·`--canary`(항상 실패하는 C99 를 더해 rc=1 이어야 정상 — 시험 장치 거짓 PASS 방지). 출력 `PASS\|FAIL Cnn`, rc 0=전부 PASS·1=실패. 직접 실행은 빌드 잠금 때문에 아래 `verify_framework.sh --stage contract` 를 쓴다. 재사용 이유: 공개 계약을 고치는 batch(B03~B21)마다 호환 회귀를 앱 없이 확인 |
| 회귀 묶음 R-F1 (`framework/` 기존 판정기 모음 · B05 F1 끝 전수) | 회귀 | F1 끝 batch 의 전수 회귀 묶음이다. 새 파일 없이 기존 판정기 17개를 전 회차(직전 커밋 빌드 복사본 `bin/run/b05_before`)와 후 회차(B05 Work 복사본 `b05_after`)로 두 번 돌려 판정별 before/after 를 `logs/b05_regress.json` 에 남긴다. 정적 5(`tools/check_i18n.py`·`check_icons.py`·`check_tour_catalog.py`·`check_layers.py`·`classify_layers.py --check`), 앱 없는 2(`main_titlebar_contrast.py --self-test`·`chrome_button_states.py --static <BuiltinThemes.cs>`), 비전경 원격 9(`desktop/d13_theme_text_color.py`·`desktop/judge/main_titlebar_contrast.py`·`menu_icons_judge.py`·`title_tab_icons_judge.py`·`effect_level_judge.py`·`motion_fallback_judge.py`·`main_font_wheel_judge.py`·`desktop/measure/retest_tour_catalog.py`·`retest_maximize_pick.py`), 웹 1(`web/measure/retest_tour_catalog_web.py`, 전 회차 번들이 없으면 before=N/A·after PASS 필수). 판정기별 인자는 이 색인의 각 행을 그대로 따르고 임시 data-dir·자기 PID 만 종료한다. rc 0=PASS, PC 비움이 필요해 못 돈 것은 DEFERRED(사유)로 적고, 끝나면 실행 사본 두 폴더를 지워 `copies_removed:true` 를 남긴다. B19 부터는 한 명령으로 돈다. 정적·앱 없음 판정기는 `framework/judge/judges_bundle.py`(목록 `judges_list.json`, B18 기준선 이름)가 돌고, 비전경 원격 9·웹 1 은 `verify_framework.sh --profile full` 의 live 단계(`verify_stages_live.sh`)가 판정기마다 격리 인스턴스를 띄워 돈다. 판정기별 rc 는 요약 stages.live.judges 에 남는다. 재사용 이유: 구조를 바꾸는 batch 의 끝마다 같은 목록으로 회귀 0 을 판정 |
| 회귀 묶음 R-F2 (`framework/` 기존 판정기 모음 · B08 F2 끝 전수) | 회귀 | F2(레지스트리화) 끝 batch 의 회귀 묶음이다. 새 파일 없이 `verify_framework.sh` 전 단계, R-F1 목록 중 앱 없는·비전경 항목, 메뉴 묶음(`menu_registry_check.py`·`menu_registry_smoke.py --host web`·`nav_reach_judge.py --menu-table`·`menu_modal_font_web` B1), 데스크톱 앱 필요(`menu_registry_smoke.py --host desktop`·`menu_icons_judge.py`·`title_tab_icons_judge.py`, 사용자 파일 가드 rc=9 → WAIT UTODO-0031), F 끝 포그라운드(UTODO-0029, PC 비움 때)·Fold5 실기기 스모크(접지 않음, 미연결 → WAIT)를 돌린다. 판정기별 인자는 각 행을 따른다. 재사용 이유: F2 를 건드리는 batch 끝마다 같은 목록으로 회귀 0 을 판정 |
| `unit/snapshot_geometry/` | 단위 시험(앱 없음) | 닫기 덮개·전환 짝 그림의 배율 1:1(21 §4.1·§10 `motion_close_scale`). 제품 `src/xkxk.frameworks.ui.views/Depth/SnapshotGeometry.cs`·`SnapshotRenderer.cs`·`SnapshotPicture.cs`·`SnapshotBackdrop.cs` 를 그대로 링크하고 Avalonia.Headless + Skia 로 배율 8종 × 크기 6종 × 트리 2종(DOCK=그림자 없는 Panel, MDI=그림자·둥근 클립 Border)을 실제로 찍기·합성·표시해 표식 무게중심(px)을 비교한다. 찍기는 제품 기본 경로(배율 변환 + 회색조 글자, 21 §4.1)다. 글자 사례(TextCheck — Fluent 테마·임베드 Noto Sans KR 한글·굵게·입력칸 안내 문구를 합성기 화면 그림과 비교)는 헤드리스가 CPU 래스터라 기기 글자 깨짐을 재현하지 못한다(참고용). 덮개 바탕 사례(BackdropCheck — glass 반투명 표면 아래 탭 본문 5사례와 MDI 안 탭 묶음 창 1사례(group_window) × 배율 3종 = 18건)는 조상 바탕을 겹쳐 깐 그림이 같은 트리 전체 그림의 그 자리와 같고 불투명한지 보며, 옛 한 겹 규칙은 glass 사례에서 어긋나야 한다. 옛 식(dpi 찍기·Image 표시)은 음성 대조로 함께 돌아 배율 ≠ 1 에서 어긋나야 한다(MDI 트리는 찍기에서도). 실행 `cd poc/ui/test/unit/snapshot_geometry && dotnet run -c Release -- --out bin/result/snapshot_geometry.json`, 결과는 그 고정 파일에 덮어쓴다. rc 0=새 식 전부 PASS·음성 대조 기대대로, 1=그 밖. 재사용 이유: Avalonia 판 올림·찍기 코드 변경 때 배율 회귀를 기기 없이 먼저 잡는다 |
| `unit/localization_build_defer/` | 단위 시험(앱 없음) | 문구 레지스트리 Build 구간 보류(D-102)의 동작 불변 확인. 셸 공개 형식만 쓰고, 사례 3개(no-platform·platform-first·use-xkxkui)를 사례마다 자식 프로세스로 돌린다. 시험 사전 `unit/localization_build_defer/Loc/ldc.ko.json`·`unit/localization_build_defer/Loc/ldc.en.json`. 상세는 `README_색인부록.md`. 실행 `cd test/unit/localization_build_defer && dotnet run -c Release -- --out bin/result/localization_build_defer.json`, rc 0=3사례 PASS·1=그 밖 |
| `archive/retired/` | 보관 | 중복·결과물이라 test/ 에서 내린 파일(옛 위치 하위 구조 유지). 대응표는 아래 \"옛 경로 대응\" 마지막 표. 되돌리려면 같은 상대 경로로 옮긴다 |
| `archive/rounds/{web,mobile,desktop}/` · `archive/frozen/` | 보관 | 회차 구동기, 1회성·값 박힘 스크립트와 동결 사본. 이름·내용 불변 |

- 도구별 상세 행(하는 일·인자·rc·판정 규칙)은 [`README_색인부록.md`](README_색인부록.md) 로 옮겼다(UTODO-0090, 본문 300줄 상한). 위 표에는 폴더 행과 회귀 묶음 행만 남긴다.

- 측정은 대상을 호출하고 값을 모은다. 판정은 결과와 기준을 대조해 rc·PASS/FAIL 을 낸다. 기록은 결과를 요약하고 표를 만든다. 결과 데이터는 test/ 가 아니라 `logs/<회차>/` 에 쓴다.
- '측정' 폴더 도구 가운데 판정을 함께 하는 것이 있다(retest_window_menu*·retest_remote_z·retest_web_* 등). 이번 이동은 내용을 바꾸지 않았고, 분리는 별도 L4 과제다.

## 도구 이름 색인
test/ 아래 재사용 도구 파일 이름 전부(archive 제외)를 폴더별로 적는다. 설명은 [`README_색인부록.md`](README_색인부록.md) 와 위 계층 표에 있다. 새 도구를 더하면 여기 이름과 부록 행을 함께 적는다.

- `common/`: `_paths.py`
- `common/judge/`: `nav_reach_judge.py`
- `common/measure/`: `capture_sdi.ps1` · `cdp_bridge.mjs` · `cdp_bridge.py` · `cdp_console.mjs` · `design_theme_cases.py` · `design_theme_cases_view.py` · `design_theme_check.py` · `fg_info.ps1` · `fgwatch2.ps1` · `frame_bounds.ps1` · `pdchrome.mjs` · `proc_dump.ps1` · `retest_remote.py` · `retest_user_files.py` · `screen_grab.ps1` · `screen_grab_client.ps1` · `theme_custom_cases.py` · `theme_custom_check.py` · `theme_custom_web.py` · `w4_app.ps1`
- `desktop/`: `d13_theme_text_color.py` · `snap_assist_remote.py`
- `desktop/judge/`: `b2_commit_frames.py` · `background_pattern_judge.py` · `background_pattern_judge_selftest.py` · `c27_b10.py` · `c27_judge_common.py` · `chrome_button_states.py` · `chrome_state_rules.py` · `dense_wheel_check.py` · `dense_wheel_check_k5rows.py` · `device_class_table.py` · `effect_level_judge.py` · `favorite_bar_judge.py` · `inspect_text.py` · `judge_session.py` · `layout_cycle_per_op.py` · `main_font_wheel_judge.py` · `main_titlebar_contrast.py` · `menu_icons_judge.py` · `motion_close_judge.py` · `motion_close_rig.py` · `motion_close_rules.py` · `motion_effects_judge.py` · `motion_fallback_judge.py` · `pcaway_gate.py` · `scan_hardcoded_colors.py` · `selftest_judge.py` · `settings_modal_judge.py` · `shadow_q16_judge.py` · `title_tab_icons_judge.py` · `title_tab_width_check.py` · `ui20_check.py` · `ui20_rules.py` · `ui28_remap.py` · `ui_req2_8_rules.py` · `ui_req3_8_rules.py` · `view_mode_rules.py` · `window_load_judge.py` · `window_load_rules.py`
- `desktop/measure/`: `alttab_list.ps1` · `app_icon_taskbar_capture.py` · `dc_common.py` · `display_topology.ps1` · `display_watchdog.ps1` · `drag_shadow_option_input.py` · `drag_shadow_os_capture.py` · `frame_meter.py` · `h15_binding_check.py` · `mdi_drag_app.py` · `notepad_new_window.ps1` · `offscreen_guard.ps1` · `offscreen_guard.py` · `panel_position_checks.py` · `panel_title_drag_resize.py` · `pc_away_monitor.py` · `pcaway_report.py` · `pcaway_report_map.py` · `pcaway_report_selftest.py` · `perf_ui.py` · `post_click.ps1` · `post_mouse.ps1` · `q10_measure.py` · `q10_uia.ps1` · `real_drag_perf.py` · `retest_a08_capture.py` · `retest_a10_fds_off.py` · `retest_autosave_flush.py` · `retest_busy.py` · `retest_busy_long.py` · `retest_corner_proximity.py` · `retest_corner_split.py` · `retest_first_cascade_c1.py` · `retest_k3_hover.py` · `retest_k5_drag_capture.py` · `retest_lang_desktop.py` · `retest_layout_v3_read.py` · `retest_long_request_180s.py` · `retest_m5_restore.py` · `retest_maximize_monitor.py` · `retest_maximize_monitor_fg.py` · `retest_maximize_monitor_main.py` · `retest_maximize_pick.py` · `retest_maximize_spawn.py` · `retest_mdi_drag.py` · `retest_mdi_drag_extra.py` · `retest_monitor_change.py` · `retest_noactivate_observe.py` · `retest_panel_corner.py` · `retest_panel_feature.py` · `retest_panel_glyphs.py` · `retest_panel_in_sdi.py` · `retest_panel_position_menu.py` · `retest_panel_title_drag.py` · `retest_pcaway_extra.py` · `retest_pcaway_extra2.py` · `retest_pcaway_extra2_f08v2.py` · `retest_pcaway_extra_f15.py` · `retest_product_launch.py` · `retest_r2_bg.py` · `retest_r2_titlebar.py` · `retest_r2_titlebar_crop.py` · `retest_real_input.py` · `retest_redock_policy.py` · `retest_remote_z.py` · `retest_remote_z_docs.py` · `retest_sdi_join.py` · `retest_settings_window.py` · `retest_tab_join.py` · `retest_theme_sync.py` · `retest_title_strip.py` · `retest_title_window_menu.py` · `retest_title_window_menu_win.py` · `retest_tour.py` · `retest_tour_cases.py` · `retest_tour_catalog.py` · `retest_tour_motion.py` · `retest_view_mode.py` · `retest_wide_window_cycle.py` · `retest_window_menu.py` · `retest_window_menu_body.py` · `retest_window_menu_fg.py` · `retest_window_menu_focus.py` · `retest_window_menu_items.py` · `retest_window_menu_magnet.py` · `retest_window_menu_resize.py` · `retest_window_menu_sdi.py` · `safe_key.ps1` · `safe_move.ps1` · `safe_touch.ps1` · `safe_wheel.ps1` · `shadow_q16.py` · `snap_assist_fg.py` · `snap_assist_fg_k11.py` · `snap_assist_fg_offscreen.py` · `snap_assist_fg_offscreen_selftest.py` · `text_sharpness.py` · `tray_uia.ps1` · `ui20_device.py` · `ui20_lib.py` · `uia_invoke.ps1` · `user_away_guard.py` · `win_enabled.ps1` · `win_owner_z.ps1` · `win_place.ps1`
- `framework/`: `verify_framework.sh` · `verify_stages_live.sh`
- `framework/ci/`: `ci_job.sh`
- `framework/judge/`: `aot_warnings_check.py` · `api_surface_check.py` · `app_context_check.py` · `ci_config_check.py` · `consumer_docs_check.py` · `consumer_docs_ext.py` · `consumer_docs_selftest.py` · `context_services_check.py` · `default_invariance_check.py` · `host_injection_check.py` · `host_paths_check.py` · `icon_command_registry_check.py` · `icon_command_registry_selftest.py` · `judges_bundle.py` · `menu_registry_check.py` · `menu_registry_eval.py` · `menu_registry_lex.py` · `menu_registry_parse.py` · `menu_registry_rules.py` · `menu_registry_selftest.py` · `pack_check.py` · `perf_budget_judge.py` · `perf_budget_judge_modules.py` · `perf_budget_judge_selftest.py` · `perf_regress_judge.py` · `scenario_expect.py` · `scenario_judge.py` · `testbed_move_check.py` · `testbed_move_selftest.py` · `window_registry_check.py` · `window_registry_selftest.py`
- `framework/measure/`: `android_tools.py` · `customization_smoke.py` · `d90_compare.py` · `extension_smoke.py` · `fg_web_headless.py` · `fg_web_headless_selftest.py` · `menu_registry_smoke.py` · `menu_registry_smoke_hosts.py` · `menu_registry_smoke_selftest.py` · `pack_consume.sh` · `pack_consume_runs.py` · `perf_alt_hosts.py` · `perf_alt_hosts_cache.py` · `perf_alt_hosts_cache_lib.py` · `perf_alt_hosts_lib.py` · `perf_alt_hosts_retry.py` · `perf_baseline.py` · `perf_baseline_runs.py` · `perf_baseline_selftest.py` · `perf_budget_desktop.py` · `perf_budget_desktop_lib.py` · `perf_budget_desktop_selftest.py` · `perf_budget_web.py` · `perf_budget_web_perf05.py` · `perf_budget_web_selftest.py` · `perf_fold5_budget.py` · `perf_fold5_budget_selftest.py` · `perf_menu_open.py` · `perf_menu_open_hosts.py` · `perf_menu_open_selftest.py` · `perf_web_serve.py` · `smoke_fold5.py` · `smoke_fold5_lib.py` · `template_smoke.py` · `template_smoke_selftest.py` · `testbed_panel_smoke.py` · `testbed_smoke.py` · `web_bundle_size.py` · `window_registry_smoke.py`
- `mobile/judge/`: `back_judge.py` · `c2fix_rules.py` · `c5_splash_judge.py` · `replay_target_judge.py` · `tablet_first_layout_judge.py` · `ui28_android_rules.py`
- `mobile/measure/`: `a16_trace.py` · `c3_layout_android.py` · `cdp_tcp_relay.py` · `cdp_win.mjs` · `dash_android.py` · `m1_device_class_android.py` · `motion_nav_fold5.py` · `motion_nav_fold5_close.py` · `motion_nav_fold5_frames.py` · `motion_nav_fold5_rotation.py` · `motion_nav_fold5_rules.py` · `motion_nav_fold5_touch.py` · `retest_android.py` · `retest_android_c2fix.py` · `retest_android_cond2.py` · `retest_android_emptycells.py` · `retest_android_lang.py` · `retest_android_notify.py` · `retest_android_panel.py` · `retest_android_pcaway_back.py` · `retest_android_pcaway_etc.py` · `retest_android_pcaway_fold.py` · `retest_android_pcaway_lib.py` · `retest_android_pcaway_panel.py` · `retest_android_pcaway_replay.py` · `retest_android_pcaway_sdi.py` · `retest_android_pcaway_splash.py` · `retest_android_pcaway_tablet.py` · `retest_android_q16_17.py` · `retest_panel_feature_on.py` · `retest_r2_android.py` · `retest_sdi_join_android.py` · `ui28_android.py` · `webperf_fold5.py` · `webperf_inject.py` · `webperf_insets.py` · `webperf_p2_tabbody.py` · `webperf_startup.py`
- `perf/measure/`: `cpu_sample.py` · `perf_background_image.py` · `perf_busy_drag.py` · `perf_dock_float.py` · `perf_drag_shadow_keep.py` · `perf_effect_common.py` · `perf_effect_levels.py` · `perf_motion_open.py` · `perf_narrow_tool.py` · `perf_repeat.py` · `pngdiff.py` · `pngdiff_lib.py` · `pngtiles.py` · `web_cap.py`
- `perf/record/`: `chart_score.py` · `chart_table.py` · `chart_table_lib.py`
- `web/`: `w24_snap_assist.py`
- `web/judge/`: `ui28_web706_rules.py` · `ui28_web_emit.py` · `ui28_web_rules.py`
- `web/measure/`: `a7_docopen_web.py` · `d1_web.py` · `drag_start_gap.py` · `drag_static_gaps.py` · `e6_web.py` · `menu_ab.py` · `menu_modal_font_web.py` · `menu_theme_reopen.py` · `motion_web_check.py` · `motion_web_favorite_ops.py` · `motion_web_origin_click.py` · `motion_web_origin_ops.py` · `motion_web_origin_rules.py` · `motion_web_regress.py` · `motion_web_rules.py` · `p5_fonts_determinism.py` · `perf05_web.py` · `retest_browser.py` · `retest_browser11.py` · `retest_browser2.py` · `retest_corner_proximity_web.py` · `retest_mdi_drag_web.py` · `retest_panel_extra_web.py` · `retest_panel_in_sdi_web.py` · `retest_panel_position_menu_web.py` · `retest_r2_web.py` · `retest_sdi_join_web.py` · `retest_tour_catalog_web.py` · `retest_web_dpf1.py` · `retest_web_dpf1c.py` · `retest_web_key_focus.py` · `retest_web_key_focus_product.py` · `retest_web_last3.py` · `retest_web_modes_resize.py` · `retest_web_probe.py` · `retest_web_scroll_ratio.py` · `ui28_web.py` · `ui28_web706.py` · `ui28_web_inactive.py` · `ui28_web_tournav.py` · `ui28_web_vis.py` · `w10_web.py` · `w23_tab_join_web.py` · `web_input_scale_probe.py` · `web_q15.py` · `web_smoke.py`

## 공용 도구는 tools/ 에 있다
| 도구 | 용도 |
|---|---|
| `../tools/run_desktop_bg.sh` | 데스크톱 앱 기동(화면 밖 기본, 슬롯 확인, 임시 데이터 폴더). 자기 PID 실존 확인은 0 이 나오면 0.5초×6 다시 센다(UTODO-0088). `--self-test` 는 앱 없이 그 재시도 함수만 확인(rc=0 통과) |
| `../tools/pdctl.py` | 원격 제어 명령 1회 호출 |
| `../tools/check_layers.py` | 클라이언트 계층 규칙 정적 검사(참조 방향, Shell axaml 금지, 신규 파일 줄 수·헤더). `--self-test` 있음 |
| `../tools/classify_layers.py` | 파일별 층 분류표 `../LAYERS.md` 재생성. `--check` 는 표가 소스와 다르면 rc=1 |
| `../tools/check_tour_catalog.py` | 도움말 카탈로그(`tour_catalog.json`) 정적 검사: 형식, 사전 키, 대상 ID, 코드의 실제 키와 처리 위치, 새 메뉴·버튼·창 메뉴 커버리지(제외 목록은 사유 필수. B07 부터 셸 메뉴 정본은 `ShellMenuTable`·섹션 코드의 `AutomationId` 이고 메뉴 단축키는 `ShellDefaultCommands*.cs` 등록 줄에서 읽는다). `--self-test` 있음, 실행 3초 상한. 규칙은 `check_tour_catalog_rules.py`·`check_tour_catalog_format.py`, 시험 표본은 `check_tour_catalog_selftest.py` |
| `../tools/serve_browser.sh` | 웹 번들 정적 서버(start·stop·status, 포트, 번들 인자, 127.0.0.1 바인딩). 서버 본체는 `serve_browser.py` 다 |
| `../tools/serve_browser.py` | 웹 번들 서버 본체. Accept-Encoding 에 br(q>0)이 있으면 `.br` 사전 압축 파일을 `Content-Encoding: br` 로, 없으면 원본을 보낸다. `.br` 이 있는 자원은 `Vary: Accept-Encoding`. `_framework/` 지문 파일은 `public, max-age=31536000, immutable`, 그 밖(index.html·dotnet.js)은 `no-cache` 와 Last-Modified 304 재검증. 재사용 이유: 사용자 웹 서버와 속도 시험이 같은 전송 조건을 쓰게 한다. W3 측정: 5210 이상의 빈 포트(`ss -ltnp` 확인)에 `python3 -I serve_browser.py <포트> <wwwroot>` 로 띄우고 띄운 PID 만 종료한다. `dotnet.native.*.wasm`·`.js` 를 `Accept-Encoding: br` 로 GET 해 Content-Encoding·Vary·Cache-Control·본문이 `.br` 파일과 같은지 보고, Accept-Encoding 없이 GET 해 원본, `/index.html` 의 Cache-Control 과 If-Modified-Since 304 를 본다 |
| `../tools/slot_handoff.sh` | 데스크톱 실행 슬롯 넘기기(유일 경로) |
| `../tools/check_i18n.py`·`check_i18n_rules.py`·`check_icons.py`·`partial_gate.py`·`check_product_web.py`(+`q9_product_allowlist.json`) | 정적 검사(static) |

## 그림자 측정(Q2 #16)
측정과 판정은 두 단계로 나뉜다. 대상 창은 시험이 직접 띄운 프로세스여야 하고(사용자 Pd·사용자 메모장 금지), 그 PID 를 모두 `--own-pid` 로 준다.
```bash
cd <영역 루트>
python3 -B test/desktop/measure/shadow_q16.py --target-hwnd <SDI hwnd> --target-pid <pid> --bg-hwnd <같은 Pd 메인 hwnd> --bg-pid <pid> --own-pid <pid> --out-dir logs/<에이전트>/<회차>/q16 --label pd
python3 -B test/desktop/judge/shadow_q16_judge.py --dir logs/<에이전트>/<회차>/q16 --label pd     # rc 0=A0~A4 PASS, 1=FAIL, 2=A0 판정 불가
```
- 새 메모장을 대상으로 같은 회차 비교표를 만들 때(M7)는 `--label np` 로 같은 명령을 한 번 더 쓰고, 비교는 두 `*_judge.json` 의 수치로 한다. 메모장은 시험이 새로 띄운 인스턴스만 쓰고 끝나면 그 PID 만 종료한다.
- 이미 찍힌 PNG 를 다시 계산할 때(재현 대조)는 `--frame L,T,R,B --origin X,Y` 와 `--measure-only` 를 준다. 예) 메모장 기준: `--dir logs/otest/c2/w_fg/q2_16 --label np --origin 360,120 --frame 405,160,895,455 --measure-only` → 활성 440.1/481.4, 비활성 239.3/324.2.
- 기준 원본의 1회성 스크립트(`logs/otest/c2/w_fg/q2_16/q16*.sh`·`profile16.py`·`analyze16c.py`)는 그대로 두었다.
- 성능 측정 도구가 아니다(성능은 D-58·UADR-0025 대로 PC 사용 중에도 화면 밖·헤드리스로 재고, 판정은 실측 ms, 부하는 기록만).

## import 경로
- 재사용 도구는 맨 위에서 `common/_paths.py` 의 `add()` 를 불러 test 계층 폴더와 tools/ 를 sys.path 에 넣는다. 새 도구도 같은 세 줄을 쓴다.
```python
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "common"))
import _paths
_paths.add()
```
- archive 회차본은 내용을 바꾸지 않았으므로 PYTHONPATH 로 공용 라이브러리 위치를 알려 준다.
```bash
cd <영역 루트>
PYTHONPATH=test/web/measure:test/common/measure:test/desktop/measure:tools python3 -B test/archive/rounds/web/retest_browser18.py
PYTHONPATH=test/mobile/measure:test/common/measure:test/web/measure:tools python3 -B test/archive/rounds/mobile/retest_android_i2400rc.py
```
- 옮겨 온 스크립트 가운데 `import _paths` 를 부르는 것은 PYTHONPATH 맨 앞에 `test/common` 도 준다. 스크립트 기준 상대 경로(`../../common`)가 옮긴 뒤에는 없는 폴더를 가리키기 때문이다. 대상은 `retest_web_i1505_base.py`·`retest_lang_ext.py` 이고, 두 파일은 이 경로로 import 를 확인했다.
```bash
PYTHONPATH=test/common:test/web/measure:test/common/measure:test/desktop/measure:tools python3 -B test/archive/rounds/web/retest_web_i1505_base.py --url-part <주소> --tag F --out <폴더>
```
- `test/archive/` 의 옮겨 온 스크립트 14개는 2026-11-24 UTODO-0001 처리(커밋 11e47c3)로 새 홈 절대경로(영역 루트)를 가리킨다(목록은 `plan/90_결정관리/이전기록_2026-11-24_경로고정목록.md` §5). 영역 위치가 바뀌면 다시 고쳐야 한다(UTODO-0001 후속 행). `fg_input.sh` 의 `c()` 는 옛 자리 `test/desktop/measure/fg_drive.py` 를 부르므로 옮긴 뒤에는 그대로 실행되지 않는다. 내용은 고치지 않았다.

## 안전 규칙 (모든 도구 공통)
1. 사용자 파일(layout.json·settings.json)은 건드리지 않는다. 임시 프로필(`--profile-dir` 빈 새 폴더)이나 `--fresh` 로 띄우고, 시험 전후 md5 를 결과에 남긴다(common/measure/retest_user_files.py).
2. 스크린샷은 경로를 명시한다(retest_remote 의 shot_dir_ok, `--data-dir` 필수).
3. 실입력(커서·클릭·끌기)은 `.claude/scripts/safe_click.ps1` 로만 보낸다(`-ExpectedProcessId` 필수). 입력 직전마다 common/measure/fg_info.ps1 로 전경 pid 를 확인한다. 화면 경계 100px 이내 좌표와 가장자리 끌기는 금지다. 이 규칙은 좌표 입력 규칙이므로 좌표를 쓰지 않는 UIA 경로(tray_uia.ps1 등)는 적용 대상이 아니다. 2026-11-25(D-7)부터 `tools/safe_click.ps1` 은 safe_wheel.ps1 과 같은 형식으로 자기 주입(`click`·`dblclick`·`drag`·`wheel`·`cursor_move`, 각각 `_pre`→완료 또는 `_failed`)을 `logs/pcaway/injections.jsonl` 에 스스로 남긴다(`-InjectionLog` 로 바꿀 수 있음, 기록 실패면 입력하지 않음). 그래서 감싸지 않고 불러도 PC 비움 감시기가 시험 클릭을 사용자 입력으로 오인하지 않는다. 포그라운드 시험은 화면 밖(`--offscreen`, 실입력 0)을 기본으로 한다(D-54, 사용자 결정 2026-12-01). 실입력 모드는 화면 밖으로 검증할 수 없는 OS 입력 경로 확인에만 쓴다.
4. 프로세스 종료는 자기가 띄운 PID 만 한다(`taskkill /PID`). 이름으로 일괄 종료하지 않는다.
5. 판정 규칙은 결과를 보기 전에 파일로 고정한다. 사후 완화는 하지 않는다.
6. 파이썬은 `python3 -B` 로 실행한다.
7. 기본값을 바꾼 옵션의 공식 측정(예: A15 `w10_web.py` drag_os)은 설정 키가 없는 새 프로필로 재고, 같은 해시 진단판 원격 조회(`chrome.moveLight`)로 적용값을 먼저 확인한다. 설정 저장은 값을 항상 기록하므로 한 번 저장한 프로필에는 옛 값이 남아 새 기본값이 적용되지 않는다(리드 결정 D-47, 2026-11-15).
8. WSL 이 강제 종료된 뒤에는 실행기 상태 파일의 done 기록을 믿지 않는다. 결과 파일이 0바이트가 아니고 끝이 NUL 이 아니며 JSON 으로 파싱되는지 확인하고, 아니면 그 회차를 무효로 다시 잰다(2026-11-15 r12d 공식 측정에서 mdi.json 0바이트·로그 끝 NUL 실례).

## 자주 쓰는 경로(후임 시험자용)
- 클라이언트 영역 캡처(전경이 대상이 아니면 REFUSE_FG): `test/common/measure/screen_grab_client.ps1`
- 창 사각형 캡처(가장자리 7px 테두리 포함): `test/common/measure/screen_grab.ps1`
- 전경 감시: `test/common/measure/fgwatch2.ps1`(옛 `fgwatch.ps1` 은 `archive/retired/` 로 옮겼다). odev-tab 판 `logs/odev_tab/fgwatch_ev.ps1` 은 회차 자료라 옮기지 않았다.
- ui20 기기 웹 실행: `python3 -B test/desktop/measure/ui20_device.py --out <결과.json> [--url-part 127.0.0.1:5185]`
- 창 메뉴 시험: `python3 -B test/desktop/measure/retest_window_menu.py ...`, 재기동 Z순서: `python3 -B test/desktop/measure/retest_remote_z.py --mode user ...`
  - `retest_window_menu.py --target desktop --isolated`: 사용자 데이터 폴더(`tools/host_identity.json` 의 `data.segments`) layout·settings 백업·복원을 생략한다. 연결된 앱 PID 명령줄에 사용자 폴더(하위 폴더·정션 포함)가 아닌 `--data-dir` 가 있을 때만 실행하고(`--profile-dir` 만으로는 격리로 보지 않는다), 확인하지 못하면 rc=3 으로 거부한다. 재기동은 `--no-kill` 로 하고 첫 기동의 `--data-dir`·`--profile-dir`·`--multi-instance` 를 넘긴다. 재기동한 앱이 격리 확인에 실패하면 이 도구가 띄운 앱(run_desktop_bg 출력의 로그 이름이 명령줄에 있는 PID)만 내린다. 종료는 시험 앱 PID 하나만 한다(사용자 Pd 는 종료하지 않음).
  - `retest_remote_z.py --isolated`: 동작은 위와 같다(사용자 폴더 백업·복원 생략, 앱 격리 확인 실패 시 rc=3, 재기동 앱도 다시 확인). user 모드에서는 첫 기동의 `--profile-dir` 를 넘기지 않고, 도구 인자 `--profile-dir`(비어 있는 새 임시 폴더)를 앱에 준다.
  - 두 도구 모두 비격리 기본 모드는 사용자 Pd(run_desktop_bg 로 띄우지 않은 Pd)가 떠 있으면 실행 전에 rc=3 으로 거부한다. 사용자 Pd 를 그대로 둔 채 시험하려면 `--isolated` 를 쓴다.

## 옛 경로 대응
- 2026-10-31 이전 기록(rules_*.md·결과 json·handoff·logs 회차 스크립트)은 옛 경로(tools/…, logs/…)를 그대로 가리킨다. 고치지 않았다.
- 전체 대응표(옛 경로·새 경로·이동 전 md5 164행)는 `logs/odev_tab/testdir_md5_before.tsv` 다. 그 가운데 dk_chrome.py·dk_pw.py 2개는 옮긴 뒤 원래 자리로 되돌렸다(아래).
- 2026-11-05 test/ 에서 archive 로 옮긴 16건의 옛 경로와 새 경로는 다음과 같다. 옛 기록(`logs/odev_tab/testdir_md5_before.tsv`·handoff·결과 문서)은 옛 경로를 가리키며 고치지 않았다. 호출자가 없고 1회성이거나 값이 박힌 것들이고, 내용은 바꾸지 않았다.

| 옛 경로(test/ 아래) | 새 경로(test/archive/rounds/ 아래) | 옮긴 이유 |
|---|---|---|
| `web/measure/followup_w2.py` | `web/followup_w2.py` | i2000rc 후속 확인, 출력 폴더 고정 |
| `web/measure/followup_i2400_pw.py` | `web/followup_i2400_pw.py` | followup_w2 개작, i2400 출력 고정 |
| `web/measure/dpf2_web.py` | `web/dpf2_web.py` | D-PF2 절차서 몫, 출력 폴더 고정 |
| `web/measure/retest_web_i1505_base.py` | `web/retest_web_i1505_base.py` | i1505 기준값 대조 |
| `web/measure/web_q15b.py` | `web/web_q15b.py` | Q15 원인 확인 보조 |
| `perf/measure/probe_post.py` | `web/probe_post.py` | i1835rc 표 제목이 박힌 후처리 |
| `desktop/measure/q10_measure_guard.py` | `desktop/q10_measure_guard.py` | q10 측정 복사본 |
| `desktop/measure/retest_lang_ext.py` | `desktop/retest_lang_ext.py` | Q17 증거용, 시험 사전·스냅숏 빌드 전제 |
| `desktop/measure/retest_theme_dockpin.py` | `desktop/retest_theme_dockpin.py` | 절대경로, 출력 폴더 고정 |
| `desktop/measure/retest2_port.sh` | `desktop/retest2_port.sh` | 절대경로 고정 |
| `desktop/judge/retest2_port_judge.py` | `desktop/retest2_port_judge.py` | 위 실행기의 판정, 기준 폴더 기본값 절대경로 |
| `desktop/measure/wrap_common.sh` | `desktop/wrap_common.sh` | i2400 출력 고정, test/·tools/ 안에 호출자 없음 |
| `common/measure/dsk_common.py` | `desktop/dsk_common.py` | i1853gp 공용, 절대경로 고정, test/·tools/ 안에 호출자 없음 |
| `desktop/measure/fg_drive.py` | `desktop/fg_drive.py` | 절대경로, `conf` 고정 |
| `desktop/measure/fg_input.sh` | `desktop/fg_input.sh` | 절대경로, 모니터 좌표 기본값 고정 |
| `desktop/measure/ui_shots.py` | `desktop/ui_shots.py` | 절대경로, 출력 폴더 고정 |

- 옮기지 않은 것(옆 파일·데이터와 묶여 있음): `logs/otest/desktop/i2400/dk_chrome.py`·`dk_pw.py`·`dk_dash.py`·`pngcrop.py`(i2400 의 dk.py·pngdiff.py 사본을 같은 폴더에서 import), `logs/odevgh/blind_crop.py`(odevgh 데이터), `logs/otest/desktop/rt3/rt3_lite.py`·`t12_sdi.py`(rt3 절대경로·t12_userfiles).

- 2026-11-09 중복·결과물 정리로 test/ 에서 `archive/retired/` 로 옮긴 8건이다. 옛 기록은 옛 경로를 가리키며 고치지 않았다. 코드·pcaway_gate·결과 JSON sha·import 참조는 0건임을 확인했다.

| 옛 경로(test/ 아래) | 새 경로(test/archive/retired/ 아래) | 옮긴 이유 |
|---|---|---|
| `common/measure/fgwatch.ps1` | `common/measure/fgwatch.ps1` | 상위 판 `fgwatch2.ps1` 이 있다. 차이: 전 표본 줄 기록 → 전환 줄 기록, 요약 필드명 차이(`samples/pd_foreground` → `samples/pd_foreground_transitions`) |
| `perf/measure/edge_headless_perf.py` | `perf/measure/edge_headless_perf.py` | Edge 시절 도구, 새 측정 금지 |
| `perf/measure/edge_perf_runs.py` | `perf/measure/edge_perf_runs.py` | 위 도구를 import 하므로 함께 이동 |
| `web/measure/web_smoke_w15_diag.png` 외 4장(`web_smoke_w15_product`·`web_smoke_w15ja_diag`·`web_smoke_w15prod_product`·`web_smoke_w15to_diag`) | `web/measure/` 같은 이름 | 도구가 아니라 결과 캡처(결과물은 test/ 에 두지 않는다) |
