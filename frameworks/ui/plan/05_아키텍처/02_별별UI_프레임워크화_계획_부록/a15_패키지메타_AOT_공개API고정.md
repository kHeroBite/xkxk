<!-- 프레임워크화 계획 부록 a15 — 라이브러리 8개 패키지 메타·IsAotCompatible·트리밍/AOT 경고 0·PublicAPI 분석기 확대·DI 재검토 설계 정본(B16) -->
# 부록 a15 — 패키지 메타·AOT 경고 0·공개 API 고정

> 상태: 계획 확정·batch 2 실측 반영(B16, §5.1 억제 표·§5.2 실측 수치·§8.5 DI 결론 확정) · B17 갱신(DataGrid 억제 XML 셸 `buildTransitive/` 이동 — §5·§5.1·§10, 판 0.1.0-alpha.1 은 `a16_패키지_로컬피드_소비시험.md` §2) · 최종 갱신일: 2026-11-30 · 본문: `../02_별별UI_프레임워크화_계획.md` §6(호환 검사·트리밍·AOT)·§11 결정 7
> 근거: 결정 UADR-0022, 원칙 UADR-0007(층별 NuGet)·UADR-0009(공개 API 100% 호환)·UADR-0015(문서 끝 조건)·UADR-0018(호스팅 공개 진입점), 부록 `a3_시험대_검증계획.md` §6 검증 표("AOT 경고 0"·"공개 API 고정")·§7 도구 표, `a4_단계별_배치계획.md` B16 행, `a1_방법론_전수조사.md` M7(DI 확장점).
> 표기: 경고 수·선언 수는 계획 시점 실측값이며 확정값은 판정기 출력(`logs/b16/`)과 `HISTORY.md` 가 정본이다. 코드 담당은 이 문서의 속성 이름·파일 경로·명령을 그대로 따른다.

## 1. 목적과 범위

- 별별UI 라이브러리 8개(`src/` 의 `xkxk.frameworks.ui`·`.data`·`.fonts`·`.shell`·`.views`·`.hosting.desktop`·`.hosting.browser`·`.hosting.android`)를 패키지로 낼 수 있는 상태로 만든다. 실제 pack·소비 시험은 B17 이다.
- 웹·Android Release 빌드(제품판 `PdDiagnostics=false`·진단판 `PdDiagnostics=true`)의 트리밍·AOT 경고(`warning IL2xxx`·`IL3xxx`)를 실제 빌드 로그 기준 0 으로 만든다.
- PublicAPI 분석기(PublicApiAnalyzers)를 ui·views·fonts 와 셸 전체(`Framework/` 밖 포함)로 넓혀 공개 API 를 고정한다.
- DI 재검토(본문 결정 7, UTODO-0024)의 판단 기준을 정하고 결과를 §8 에 기록한다.
- 시험대(`testbed/`) 실행 프로젝트는 라이브러리 패키지 대상이 아니다. 단 시험대 Android 앱은 정직 측정(§3 D5)을 위해 한 속성을 더한다.

## 2. 패키지 메타(D2·D3)

| 위치 | 속성 | 값 |
|---|---|---|
| `src/Directory.Build.props`(신규) | 첫 줄 import | `$([MSBuild]::GetPathOfFileAbove('Directory.Build.props', '$(MSBuildThisFileDirectory)../'))` — 영역 루트 props 를 그대로 잇는다 |
| 같은 파일 | `Authors`·`Company` | xkxk |
| 같은 파일 | `Product` | 별별UI |
| 같은 파일 | `Copyright`·`RepositoryType`(git)·`PackageTags`·`PackageRequireLicenseAcceptance`(false) | 공통 |
| 같은 파일 | `PackageVersion` | `0.1.0-alpha.0` |
| 라이브러리 csproj 8개 | `PackageId` | AssemblyName 과 같은 폴더 이름(예 `xkxk.frameworks.ui.shell`) |
| 같은 csproj | `Description` | 한국어 1문장 + 층 설명 |
| `xkxk.frameworks.ui.hosting.android.csproj` | `IsPackable=false` | 지운다(8개 모두 packable) |

- `Version`·`AssemblyVersion` 은 건드리지 않고 `PackageVersion` 만 둔다. 어셈블리 정체성·정보 창 표시·저장 경로가 바뀌지 않는다(D3).
- 라이선스 식·`RepositoryUrl` 은 B18 사내 피드·GitLab 이전(UTODO-0026) 때 정한다. 사내 비공개 패키지라 지금 정하지 않아도 pack 이 막히지 않는다.

## 3. 트리밍·AOT 분석 켜기(D1·D4·D5)

- D1: 라이브러리 csproj 8개 각각에 `<IsAotCompatible>true</IsAotCompatible>` 를 명시한다. 이 속성은 트리밍·AOT·단일 파일 분석기를 함께 켠다(출처 https://learn.microsoft.com/en-us/dotnet/core/deploying/trimming/prepare-libraries-for-trimming). 영역 루트 props 한 줄로 켜는 안은 시험대·벤치까지 분석기가 켜지고 명시성이 떨어져 쓰지 않는다(§9 대안 ③).
- D4 판정 범위: 아래 Release 로그 4개의 `warning IL\d{4}` 가 0 건이어야 한다. 서드파티 묶음 경고 IL2104 도 센다. 데스크톱 로그는 참고 기록만 한다(같은 라이브러리 분석기 경고가 웹 로그에도 나온다).

| 호스트 | 판 | 빌드 명령(영역 루트) |
|---|---|---|
| web | 진단판(`PdDiagnostics=true`) | `bash tools/build_browser.sh --bg Release` |
| web | 제품판(`PdDiagnostics=false`) | `PD_DIAG=false bash tools/build_browser.sh --bg Release` |
| android | 진단판 | `bash tools/build_android.sh --bg Release true` |
| android | 제품판 | `bash tools/build_android.sh --bg Release false` |

- D5 Android 정직 측정: Android 앱은 SDK 가 트리밍 경고를 기본으로 숨길 수 있다(트리밍 옵션 출처 https://learn.microsoft.com/dotnet/core/deploying/trimming/trimming-options — 기본값은 SDK 판마다 다를 수 있어 확인 필요). 그래서 시험대 Android csproj(`testbed/xkxk.frameworks.ui.testbed.android/xkxk.frameworks.ui.testbed.android.csproj`) Release 에 `<SuppressTrimAnalysisWarnings>false</SuppressTrimAnalysisWarnings>` 를 명시한다. `SuppressTrimAnalysisWarnings=true` 는 어디에도 두지 않는다.
- 기준선(수정 전, e9fc01b): 웹 진단판 Release 로그 IL 75건(IL2026 70·IL2075 4·IL2104 1). 대부분 셸 `Diagnostics/Remote` 의 `JsonArray.Add<T>` 제네릭 호출이고, 나머지는 `WindowCommands`·`RenderInfo`·`ThemeCatalog.Configured`·views `MainView`/`DocumentDockMode` 의 ReflectionBinding·`NarrowToolChrome`·`NotificationPanelDiag`·서드파티 DataGrid IL2104 다. Android 진단판 기존 로그는 IL 0 이지만 D5 적용 전이라 숨김 가능성이 있다. 정본 수치는 `logs/b16/aot_before.json`·`logs/b16/aot_inventory.json` 이다.

## 4. 경고 고치는 방법(D6)

동작·출력은 바꾸지 않는다. 우선순위는 아래 순서다.

| 순위 | 원인 | 고치는 방법 |
|---|---|---|
| ① | `JsonArray.Add<T>`·제네릭 JsonNode 생성(IL2026) | `JsonValue.Create(...)` + 비제네릭 `Add(JsonNode?)`. JSON 모양(숫자·bool·null)은 같아야 한다(B07 교훈) |
| ② | `JsonSerializer` 리플렉션 직렬화 | 기존·신규 `JsonSerializerContext` 소스 생성 |
| ③ | axaml `ReflectionBinding`·코드 `new Binding(...)` | 컴파일 바인딩(`x:DataType`·`CompiledBinding`). 경로 오타가 컴파일 오류로 드러나면 경로만 고친다 |
| ④ | 리플렉션 속성 접근(`GetProperty`·`GetType().GetMethod`, IL2075) | `[DynamicallyAccessedMembers]` 주석 또는 형식 직접 참조 |
| ⑤ | `StackFrame.GetMethod()`(진단 흔적) | 메서드 이름 문자열·`CallerMemberName` 으로 대체 |

- 공개 멤버에 `[RequiresUnreferencedCode]`·`[RequiresDynamicCode]` 를 새로 붙이지 않는다. 소비자 빌드에 경고가 생기므로 사실상 호환 깨짐이다(UADR-0009). 필요하면 담당이 team-lead 에 보고하고 이 문서에 사유를 남긴다.
- 공개 형식을 internal 로 내리지 않는다. `InternalsVisibleTo` 는 0 을 유지한다(UADR-0018).

## 5. 억제 규칙과 억제 표(D7·D8)

- 전역 억제(`<NoWarn>IL….`·`SuppressTrimAnalysisWarnings=true`·`TrimmerSingleWarn` 상시 변경)로 0 을 만들지 않는다.
- 코드로 못 고치는 지점만 `[UnconditionalSuppressMessage]`(지점 단위, `Justification` 필수) 또는 서드파티 어셈블리용 ILLink 억제 XML 로 개별 억제한다.
- 모든 억제는 등록부 `test/framework/judge/aot_suppressions.json` 과 아래 억제 표에 함께 올린다. 등록부 형식은 `{"suppressions":[{id,code,file,member,reason,doc,verify}]}` 이고 `reason` 은 20자 이상, `doc` 은 `"a15 §5"` 처럼 이 문서 절을 가리킨다.
- `python3 -B test/framework/judge/aot_warnings_check.py --audit` 가 소스·csproj 의 억제 흔적과 등록부를 대조해 미등록 억제·`<NoWarn>IL….`·`SuppressTrimAnalysisWarnings=true` 를 FAIL 로 낸다. goal 판정기 A11 이 같은 규칙을 다시 본다.
- D8 서드파티 IL2104(`Avalonia.Controls.DataGrid` 12.1.2, 웹 진단판 실측): 먼저 그 어셈블리만 `TrimmerSingleWarn` 을 끈 진단 빌드로 원 경고를 펼쳐 우리 사용 경로가 원인인지 본다. 우리 코드로 피할 수 있으면 고치고, 라이브러리 내부 경로면 개별 ILLink 억제(B16 은 `testbed/xkxk.frameworks.ui.testbed.browser/ILLink.Suppressions.DataGrid.xml`, B17 부터 `src/xkxk.frameworks.ui.shell/buildTransitive/ILLink.Suppressions.DataGrid.xml`)와 그리드 동작 회귀 판정을 억제 표 `verify` 칸에 적는다. 다른 서드파티(Dock·ColorPicker 등)가 인벤토리에 새로 나오면 같은 절차를 따른다.

### 5.1 억제 표

| id | code | 파일 | 멤버 | 사유(20자 이상) | 확인 방법(verify) |
|---|---|---|---|---|---|
| S-HOST-1 | IL2075 | `src/xkxk.frameworks.ui.hosting.desktop/HostRenderOptions.cs` | `FieldsOfInterest` | 진단 로그 전용. Avalonia 내부 형식의 필드를 읽어 타이머·연결 형식 이름만 기록하며, 필드가 트리밍되면 '?' 로 기록될 뿐 동작은 같다 | 데스크톱 Release 로그 이 파일 IL2075 0건, 기동 로그 `render graphics=… timer=…` 줄 형식 불변 |
| aot-shell-remoteui-propsjson | IL2075 | `src/xkxk.frameworks.ui.shell/Diagnostics/Remote/RemoteUiCommands.cs` | `PropsJson` | 진단판 전용 `ui.find props=` 가 임의 컨트롤의 CLR 속성을 이름으로 읽어 정적 분석이 불가하다. 속성이 빠지면 '(속성 없음)' 응답 | 시나리오 판정·전수 회귀(AC-624·625)에서 응답 불변 |
| ui-shell-d12-viaframes | IL2026 | `src/xkxk.frameworks.ui.shell/Docking/WindowCommands.cs` | `ViaFrames` | 진단판 전용 D-12 호출 위치 추적(`StackFrame.GetMethod`). 메서드 정보가 없으면 그 프레임만 건너뛰고, 대체하면 via= 출력 형식이 바뀐다 | 진단판 웹·Android Release 로그 이 파일 IL2026 0건, `[d12] … via=` 로그 출력 |
| ui-shell-theme-token-uri | IL2026 | `src/xkxk.frameworks.ui.shell/Theming/ThemeCatalog.Configured.cs` | `LoadSource` | `ConfigureTheme` 토큰 사전 URI 는 실행 중에만 알 수 있어 `ResourceInclude` 외 수단이 없다. 로더를 보존하면 웹 Release 에서 적용됨을 B13 AC-202 에서 실측했다 | 웹 Release `--testbed-customize` 토큰 3종 색 적용(AC-202 방식)·A25 설정 화면 |
| aot-3p-datagrid-generatecolumn | IL2026 | `src/xkxk.frameworks.ui.shell/buildTransitive/ILLink.Suppressions.DataGrid.xml`(B17 이동, B16 은 `testbed/xkxk.frameworks.ui.testbed.browser/`) | `DataGrid.GenerateColumn(Type,String,String)` | 서드파티 DataGrid 12.1.2 내부 열 자동 생성 경로(우리 코드 지점 0, 아래 공통 사유) | 아래 공통 확인 |
| aot-3p-datagrid-convert | IL2026 | 같은 XML | `DataGridValueConverter.Convert(Object,Type,Object,CultureInfo)` | 서드파티 내부 `DefaultValueConverter` 사용(공통 사유) | 공통 확인 |
| aot-3p-datagrid-convertback | IL2026 | 같은 XML | `DataGridValueConverter.ConvertBack(Object,Type,Object,CultureInfo)` | 서드파티 내부 `DefaultValueConverter` 사용(공통 사유) | 공통 확인 |
| aot-3p-datagrid-findgenerictype | IL2070 | 같은 XML | `TypeHelper.FindGenericType(Type,Type)` | 서드파티 내부 형식 도우미 `GetInterfaces`(공통 사유) | 공통 확인 |
| aot-3p-datagrid-getpropertyorindexer | IL2070 | 같은 XML | `TypeHelper.GetPropertyOrIndexer(Type,String,Object[]&)` | 서드파티 내부 속성 경로 해석(경고 4줄, 공통 사유) | 공통 확인 |
| aot-3p-datagrid-getitemtype | IL2075 | 같은 XML | `DataGridCollectionView.GetItemType(Boolean)` | 서드파티 내부 항목 형식 추론 `GetInterfaces`(공통 사유) | 공통 확인 |
| aot-3p-datagrid-updatedataproperties | IL2075 | 같은 XML | `DataGridDataConnection.UpdateDataProperties()` | 서드파티 내부 데이터 속성 목록 `GetProperties`(공통 사유) | 공통 확인 |

- 행 원문(사유 전문)은 등록부 `test/framework/judge/aot_suppressions.json`(11건)이 정본이고, 이 표는 같은 id·code·파일·멤버를 줄여 옮긴 것이다. `aot_warnings_check.py --audit` rc=0(AC-612 PASS).
- DataGrid 공통 사유: `TrimmerSingleWarn=false` 진단 빌드(`logs/build_browser_20261130_162228.log`·`logs/build_android_20261130_163629.log`)로 펼친 지점이 모두 `Avalonia.Controls.DataGrid` 12.1.2 내부다. 웹 진단 로그 기준 경고 10줄·메서드 7개이고 등록부는 메서드 단위 7건이다. 라이브러리에 트리밍 주석이 없고 경로가 정적으로 묶여 있어 사용 방식(`AutoGenerateColumns=False`·명시 열)을 바꿔도 사라지지 않는다. 억제는 진단만 바꾸고 트리밍 결과물은 바꾸지 않는다. B16 에는 시험대 웹·Android csproj 가 SDK 내부 항목 `_ILLinkSuppressions` 로 이 XML 을 넘겼다(§10 한계).
- B17 이동(UTODO-0072, `a16_패키지_로컬피드_소비시험.md` §7): XML 을 셸 `src/xkxk.frameworks.ui.shell/buildTransitive/` 로 옮기고(내용·건수 동일) 같은 폴더 `xkxk.frameworks.ui.shell.targets` 가 `PocGrid` 가 Pro 가 아닐 때 `_ILLinkSuppressions` 항목을 더한다(속성 `_XkxkUiShellSuppressionsAdded` 로 이중 Import 방지). 셸 패키지가 두 파일을 `buildTransitive/` 로 실어 패키지 소비 앱은 NuGet 이 자동 Import 하고, 일반(ProjectReference) 모드 시험대 웹 csproj 는 그 targets 를 직접 Import 한다. 등록부 `aot_suppressions.json` 의 file 값도 새 경로로 바꾼다.
- DataGrid 공통 확인: 웹·Android Release 진단·제품 4판 로그 `warning IL` 0(IL2104 포함) + 그리드 회귀(`testbed_smoke` docs.open grid·AC-625) 무변화. DataGrid 판을 올릴 때 `TrimmerSingleWarn=false` 진단 빌드로 지점을 다시 센다.
- Android 는 SDK 기본 TrimMode 가 partial 이라 표식 없는 서드파티 4개(Avalonia.DesignerSupport·Dock.Avalonia·Dock.MarkupExtension·Avalonia.Controls.DataGrid)를 통째로 남기고 쓰지 않는 코드까지 IL2104 로 냈다. 시험대 Android csproj Release 에 이 4개만 `TrimmableAssembly` 로 두어 앱에 남는 코드만 분석하게 했다. 경고를 숨기는 억제가 아니라 웹(TrimMode=full)과 같은 트리밍 범위로 맞춘 것이다.

### 5.2 실측 수치(batch 1 → batch 2)

| 구분 | 로그 | `warning IL` 줄 |
|---|---|---|
| batch 1 인벤토리(분석기 켠 직후) | 웹 진단 `logs/build_browser_20261130_141523.log` 204 · 웹 제품 `…_144506.log` 15 · Android 진단 `logs/build_android_20261130_150830.log` 207 · Android 제품 `…_151402.log` 18 | 합 444줄, 고유 지점(파일·줄·코드) 140, 파일·줄 기준 80 (`logs/b16/aot_inventory.json`) |
| batch 2 최종 | 웹 진단 `logs/build_browser_20261130_172014.log` · 웹 제품 `…_172243.log` · Android 진단 `logs/build_android_20261130_173350.log` · Android 제품 `…_173857.log` | 4판 모두 0, RS0016·RS0017·RS0026·RS0036 0, 끝 rc=0·`.rc`=0 (AC-610·611·613 PASS) |
| 참고(판정 밖) | 데스크톱 `logs/build_desktop_20261130_162158.log` | 0 |

- 판정 도구 결함 D-41: batch 2 판정 중 b16 판정기의 끝 rc 줄 읽기(정규식·`.rc` 경로)가 잘못돼 음성 사례를 놓칠 수 있음을 찾아 고쳤다. 고친 판정기로 end rc=1 사본·`.rc` 없는 사본이 FAIL, 원본 복원 대조가 PASS 임을 확인한 뒤 위 4판을 다시 판정했다(`logs/b16/AC-610.json` evidence.gate).

## 6. 공개 API 고정 확대(D9·D10)

- ui·views·fonts csproj 에 PublicApiAnalyzers 5.6.0(`PrivateAssets=all`)·`PublicAPI.Shipped.txt`(`#nullable enable` 한 줄)·`PublicAPI.Unshipped.txt`·`WarningsAsErrors` RS0016;RS0017;RS0026;RS0036;RS0037 을 넣는다.
- 셸 `.editorconfig` 의 `[*.cs]` RS0016·RS0026·RS0036 을 error 로 올린다. `Framework/` 밖 공개 형식(계획 시점 383형식)도 포함하며, 주석의 "B16 에 확대" 를 이행한다.
- 순서: batch 1 은 warning 수준으로만 켜 인벤토리(프로젝트별 RS0016 수)를 잰다. batch 2 에서 `dotnet format analyzers <csproj> --diagnostics RS0016 --severity warn` 으로 선언을 Unshipped 에 생성한 뒤 error 로 올린다(출처 https://github.com/dotnet/roslyn-analyzers/blob/main/src/PublicApiAnalyzers/PublicApiAnalyzers.Help.md). 실행 전후 `git status --porcelain` 으로 바뀐 파일이 PublicAPI txt 뿐인지 확인한다.
- 진단판 전용 공개 형식(`#if PD_DIAGNOSTICS`)은 제품판·진단판으로 두 번 생성한 차집합을 `PublicAPI/diagnostics/PublicAPI.Unshipped.txt` 로 분리한다. 분리하지 않으면 제품판에서 RS0017 이 난다(B12 D-8).
- `PublicAPI.Shipped.txt` 는 바꾸지 않는다. 새 선언은 Unshipped 에만 둔다. Shipped 확정은 B21 이다.
- D10: 기존 공개 API 의 규칙 위반 중 시그니처를 바꿔야만 고칠 수 있는 것(RS0026 선택 인자 오버로드·RS0027·생성기 산출물 RS0041)은 data 층과 같은 방식으로 규칙별 근거 주석을 달아 끈다. RS0016·RS0017·RS0037 은 끄지 않는다.

| 규칙 | 끄는 범위 | 사유 | 건수 |
|---|---|---|---|
| (batch 2 확정) | | | |

- 판정: 빌드 로그 RS0016·RS0017 0 건, `python3 -B test/framework/judge/api_surface_check.py --log <빌드 로그>` rc=0, Shipped 무변경.

## 7. 검증과 증거

| 확인 | 도구·명령(영역 루트) | 증거 |
|---|---|---|
| 경고 판정 | `python3 -B test/framework/judge/aot_warnings_check.py <로그…>` (rc 0=PASS·1=FAIL·2=판정불가) | `logs/b16/AC-610.json`(web)·`AC-611.json`(android), evidence.logs=[{host,diag,path}] |
| 경고 인벤토리 | `aot_warnings_check.py --inventory logs/b16/aot_inventory.json <로그…>` | 로그별 host·diag·conf·IL 코드별 수·지점·RS0016 수 |
| 억제 감사 | `aot_warnings_check.py --audit` | `logs/b16/AC-612.json` |
| 일괄 실행 | `bash test/framework/verify_framework.sh --stage aot` | self-test → audit → 최신 웹·Android Release 로그 판정 |
| 기본값 불변(D14) | `python3 -B test/framework/judge/default_invariance_check.py --before logs/b16/default_before.json --host desktop\|web [--port 5840]` | 메뉴·명령·창·아이콘 id 와 병합 ko 키 수·sha256 이 e9fc01b 와 같음 |
| 성능(D16) | `perf_baseline.py`(Work, 기준 b06954b, 10회, +5% / R2R ≤2000ms)·`perf_alt_hosts.py`(웹, 기준 25c31b6, 5회, +5%) | PC 비움 때만 실측 ms |
| 문서 | `python3 -B tools/gen_api_docs.py` → `bash test/framework/verify_framework.sh --stage docs` | `docs/api/` 재생성 |

- 시험 증거 `logs/b16/<AC>.json` 은 실측한 담당만 쓴다. evidence 에는 실행 명령·rc·수치를 넣는다.

## 8. DI 재검토 결과

> 이 절은 batch 1 에서 판단 기준과 틀만 두고, batch 3 에서 실측 로그 경로·수치와 함께 확정한다(본문 결정 7, UTODO-0024).

### 8.1 비교 대상

| 대상 | 내용 |
|---|---|
| 자체 등록부 | `src/xkxk.frameworks.ui.shell/Framework/IUiServiceProvider.cs`(`Contains`·`TryGet`·`Get`)·`UiServiceRegistry.cs`(`Add`·`Replace`·`Remove`, 인스턴스·`Func<IUiServiceProvider, TService>` 팩토리 등록). 형식 키 사전과 델리게이트로 동작하며 리플렉션 생성(`Activator`)이 없다 |
| Microsoft.Extensions.DependencyInjection(MS.DI) | 소비 제품이 이미 쓰고 있을 수 있는 표준 컨테이너 |

### 8.2 판단 기준

1. AOT 실측: 자체 등록부·팩토리 델리게이트 경로에서 B16 Release 로그(§3 표 4개)의 IL 경고가 0 인가.
2. MS.DI 의 AOT 상태: 공식 출처로 확인되는가.
3. 의존 비용: 기본 경로에 패키지 의존을 더하면 모든 소비자에게 강제된다.
4. 공개 API 영향: 연결 수단을 열 때 기존 공개 계약을 바꾸지 않고 열 수 있는가(UADR-0009).

### 8.3 MS.DI AOT 상태 조사(batch 1, 2026-11-30)

- learn.microsoft.com 에서 MS.DI 패키지 자체의 AOT 호환 표시를 적은 공식 문서는 이번 검색으로 찾지 못했다(미확인).
- dotnet/runtime 저장소의 기록은 다음과 같다. ① .NET 7 에서 열거형·열린 제네릭 서비스에 값 형식이 들어갈 수 있어 `RequiresDynamicCode` 가 붙었고, 이를 걷어 내는 대신 `PublishAot=true` 일 때 기본으로 켜지는 런타임 검사(값 형식 열거·닫힌 제네릭 서비스는 예외)를 두는 방향이 제안됐다(https://github.com/dotnet/runtime/issues/79286). ② 유지 관리자 답변으로 MS.DI 는 소스 생성기 없이 트리머 주석으로 등록 서비스를 보존한다고 설명됐다(https://github.com/dotnet/runtime/discussions/110386).
- 위 두 건은 공식 문서가 아니라 저장소 이슈·토론이고 .NET 8 시기 기록이다. 쓰는 판의 릴리스 노트로 다시 확인해야 한다는 한계를 둔다.
- batch 3 재검색(2026-11-30)에서도 learn.microsoft.com 의 MS.DI 전용 AOT 호환 문서는 찾지 못했다(미확인 유지). 검색 결과 발췌로는 dotnet/runtime 이슈(https://github.com/dotnet/runtime/issues/44432)에 두 수정(#55102·#79425) 뒤 트리밍·NativeAOT 앱에서 안전하게 쓸 수 있다는 기록이 있으나, 원문을 열어 확인하지 않았고 공식 문서도 아니다.

### 8.4 B16 실측(batch 2 최종 로그)

| 확인 | 결과 | 근거 |
|---|---|---|
| 자체 등록부 경로 IL 경고 | 0. `IUiServiceProvider.cs`·`UiServiceRegistry.cs`·팩토리 델리게이트 경로에서 batch 1 인벤토리(분석기 켠 직후 고유 140지점)에도 지점이 없었고 최종 4판도 0 | `logs/b16/aot_inventory.json`(sites 에 두 파일 없음), §5.2 최종 4판 로그 |
| 최종 4판 전체 IL 경고 | 0(웹 진단·제품, Android 진단·제품) | `logs/build_browser_20261130_172014.log`·`_172243.log`, `logs/build_android_20261130_173350.log`·`_173857.log`, AC-610·611 PASS |
| 등록부 관련 억제 | 0건(§5.1 의 11건 중 DI 관련 없음) | `test/framework/judge/aot_suppressions.json` |
| MS.DI 공식 AOT 문서 | 미확인 | §8.3 |

### 8.5 결론(확정)

- 결론: 자체 등록부(`IUiServiceProvider`·`UiServiceRegistry`)를 유지하고 Microsoft.Extensions.DependencyInjection 을 기본 의존으로 넣지 않는다.
- 근거 ①: 자체 등록부는 형식 키 사전과 델리게이트로 동작해 리플렉션 생성이 없고, B16 Release 4판에서 IL 경고·억제 모두 0 이다(§8.4). AOT 를 이유로 바꿀 필요가 없다.
- 근거 ②: MS.DI 의 AOT 상태는 공식 문서로 확인하지 못했다(§8.3). 확인되지 않은 의존을 기본 경로에 넣으면 소비자 전원의 트리밍 결과가 그 상태에 묶인다.
- 근거 ③: 기본 의존 추가는 모든 소비자에게 패키지를 강제하고 기존 등록부와 이중화된다(§9 대안 ④).
- 소비자 연결: 소비자가 MS.DI 와 잇고 싶으면 공개 API 변경 없이 소비자 쪽에서 `IServiceProvider` 를 감싸는 `IUiServiceProvider` 구현(어댑터)을 만들 수 있다. 공개 계약(`Contains`·`TryGet`·`Get`)만 쓰므로 UADR-0009 와 충돌하지 않는다.
- 후속: 공식 어댑터 패키지는 소비 제품의 요청이 있을 때 만든다(UTODO 신설 — odone 이 `03_향후과제_TODO.md` 에 번호를 붙인다). MS.DI 공식 AOT 문서가 확인되면 이 절의 근거 ② 를 갱신한다.

## 9. 대안과 기각

| 대안 | 기각 사유 |
|---|---|
| ① 전역 `<NoWarn>IL2026;…` 또는 `SuppressTrimAnalysisWarnings=true` 로 0 만들기 | 정직 측정이 아니다. 소비자 앱에서 같은 경고가 다시 난다 |
| ② 셸 `Framework/` 밖 공개 형식을 internal 로 내리기 | 공개 형식 삭제라 UADR-0009 위반이고 호스트·뷰 층 참조가 깨진다 |
| ③ `IsAotCompatible` 를 영역 루트 props 한 줄로 켜기 | 시험대·벤치까지 분석기가 켜져 범위가 넓고 명시성이 떨어진다 |
| ④ MS.DI 즉시 도입 | 기본 경로 의존 추가·기존 등록부와 이중화. 결정 7 은 "실측 뒤 재검토" 라 근거 기록으로 충분하다 |

## 10. 한계

- 라이선스 식·`RepositoryUrl` 은 B18(UTODO-0026)에서 정한다.
- pack·패키지 검증 baseline(`EnablePackageValidation`)은 B17 이다(기준판 0.1.0-alpha.0, 설계 `a16_패키지_로컬피드_소비시험.md` §3). 그 전까지 바이너리 호환은 PublicAPI txt 비교 수준에서만 검출한다(a3 §6 검출 한계).
- 데스크톱 로그 IL 경고는 판정 대상이 아니고 참고 기록이다.
- Android 트리밍 경고 기본 숨김 여부는 SDK 판마다 다를 수 있어 D5 로 명시 해제해 측정한다.
- MS.DI AOT 상태의 공식 문서 근거는 미확인이다(§8.3).
- Fold5 실기기·포그라운드 시험은 F5 끝 B18 이다(UTODO-0029). 단 Android `TrimmableAssembly` 4개를 트리밍한 Release 앱의 런타임 확인은 B16 A25(AC-628, Android Release 진단·제품판 기동)에서 한다.
- (B16 한계, B17 에서 해소 — UTODO-0072) DataGrid 억제 파일이 시험대 안(`testbed/xkxk.frameworks.ui.testbed.browser/`)에 있어 다른 앱이 자동으로 받지 못했다. B17 에 셸 패키지 `buildTransitive/`(`xkxk.frameworks.ui.shell.targets` + XML)로 옮겨 패키지 소비 앱이 자동으로 받는다. ProjectReference 로 셸을 참조하는 앱은 그 targets 를 직접 Import 해야 한다(시험대 웹 csproj 와 같은 방식). 확인은 패키지 모드 웹·Android Release IL 0(B17 AC-707)이다.
- Android `TrimmableAssembly` 4항목 적용 전후의 APK 크기 증감은 비교하지 못했다. 적용 전 제품판 APK 는 이후 빌드로 덮였고 크기 기록이 없으며, 대조 빌드는 하지 않기로 했다(적용 후 제품판 Signed APK 57,857,198 B, `logs/build_android_20261130_173857.log` 판).
- `_ILLinkSuppressions` 는 .NET SDK 내부 항목이라 공개 문서가 없다. SDK 를 올릴 때 이름이 바뀌거나 사라지면 DataGrid IL2104 가 다시 나온다. SDK 갱신 때 웹·Android Release 4판을 `aot_warnings_check.py` 로 다시 판정한다.
