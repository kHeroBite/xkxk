#!/bin/bash
# 별별UI 프레임워크 검증 일괄 실행기 — contract(계약 시험+카나리아)·layers(레이어 검사)·api(공개 API 표면 검사)·inject·context·services·registry·menus·docs(소비자 문서·API 명세 불일치)·windows(창 레지스트리)·testbed(시험대 이동)·scenario(시나리오 판정기 자체 시험·형식 검사)·aot(AOT·트리밍 경고 판정)·pack(로컬 피드 nupkg 검사)·ci(CI 정의 정합)·mcp(MCP 도구 스모크)·judges(판정기 묶음)·smoke(3호스트 스모크)·live(시나리오 3호스트) 단계를 돌려 요약 JSON 을 남긴다
# 사용: verify_framework.sh [--stage contract,layers,api,inject,context,services,registry,menus,docs,windows,testbed,scenario,aot,pack,ci,mcp,judges,smoke,live | --profile full|default] [--ci] [--help]
#   contract : 빌드 잠금(Release) 안에서 dotnet.exe run 으로 ContractCheck 를 돌린다 → logs/contract_check.json(rc 0 이어야 함)
#              이어서 --canary 로 한 번 더 돌린다 → logs/contract_check_canary.json(rc 1·failed>=1 이어야 함, 시험 장치 거짓 PASS 방지)
#   layers   : tools/check_layers.py, 같은 파일 --self-test, tools/classify_layers.py --check
#   api      : api_surface_check.py --self-test, 이어서 최신 logs/build_desktop_*.log 를 --log 로 넘긴 본 검사(로그가 없으면 rc=2)
#   inject   : host_injection_check.py --self-test, 이어서 본 검사(호스트 진입부 App 정적 대입 0건이어야 함, 파일 8개 미만이면 FAIL)
#   context  : app_context_check.py --self-test, 이어서 본 검사(옛 정적 접근자 직접 참조 0건·정의 파일 위임 형태, 훑은 파일 100개 미만이면 rc=2)
#   services : context_services_check.py --self-test, 이어서 본 검사(옛 셸 싱글톤·호스트 Instance 직접 참조 0건·위임 정의, 훑은 파일 100개 미만이면 rc=2)
#              → 정적 상태 인벤토리 logs/context_services_report.json (고정 경로 덮어쓰기)
#   registry : icon_command_registry_check.py --self-test, 이어서 본 검사(아이콘 키 집합·리터럴·기본 명령(ShellCommandIds 상수 수, B07 61개)·직접 조회 잔존, 끝 줄 icons=… commands=61 result=PASS)
#   menus    : menu_registry_check.py --self-test, 이어서 본 검사 --base $MENU_BASE(기본 e8950ea — 셸 4메뉴 이관·AutomationId 108개 보존·명령·아이콘·문구 키·모바일 목록 63행 대조, 끝 줄 menus=… result=PASS)
#   docs     : consumer_docs_check.py --self-test, 이어서 본 검사(docs/api 생성물 최신·수기 문서 식별자·진단 코드·링크·AI 블록, 끝 줄 consumer_docs … result=PASS) → logs/consumer_docs_check.json
#   windows  : window_registry_selftest.py, 이어서 window_registry_check.py --root(B09 — src 의 DocumentKind 식별자·enum 선언 0, 창 공개 형식 파일의 Avalonia 토큰 0, 검사한 .cs 0개면 rc=2)
#   testbed  : testbed_move_selftest.py, 이어서 testbed_move_check.py --root(B10 — views 차트·엑셀·벤치 참조 0, 셸 기본 창·이관 3명령 등록 0, 시험대 모듈 연결·별칭 0, 끝 줄 testbed_move … result=PASS)
#   scenario : scenario_judge.py --self-test, 이어서 --check(B15 — 시나리오 형식·name=파일명·섹션 안 ID 중복 0(invalid 시나리오는 면제)·op/cmd/select 유효·D9 규칙·8섹션 합집합, 앱 없음)
#   aot      : aot_warnings_check.py --self-test, 이어서 --audit(B16 D7 — 소스·csproj 억제가 aot_suppressions.json 에 전부 등록됐는지), 이어서 최신 logs/build_browser_*.log·logs/build_android_*.log 를 로그 인자로 넘긴 본 검사(Release 로그의 IL2xxx·IL3xxx 경고 0건, 로그가 하나도 없으면 rc=2)
#   pack     : pack_check.py --self-test·tools/pack_docs_stage.py --self-test, 이어서 artifacts/feed·feed-diag 를 pack_check.py 로 검사(B17 D12) → logs/pack_check.json, 채널 판정 pack_channel_check.py(feed=prod·feed-diag=dev, B25) → logs/pack_channel_*.json
#              피드가 하나도 없으면 SKIP 표기·rc=2(부재는 통과가 아님, tools/pack_local.sh 먼저). 피드는 git 밖 산출물이라 기본 단계 목록에는 넣지 않는다(--stage 로 지정)
#   ci       : ci_config_check.py --self-test·ci/ci_job.sh --self-test(B25), 이어서 --root <저장소 루트>(B18 D6 — 루트 .gitlab-ci.yml include local·영역 ci/gitlab-ci.yml 의
#              tags·resource_group·wsl.exe·ci_job.sh·rules changes·publish·consume manual+main·비밀 리터럴 0, 끝 줄 ci_config_check … result=PASS)
#   mcp      : mcp_smoke.py --self-test(판정 음성 사례) 뒤 --all(B24-3 — 소스보다 오래된 실행 파일은 Release 잠금 안에서 빌드, initialize·tools/list·도구 6종·매니페스트 3사례·mcp 층 규칙·--self-test)
#              → logs/b24/mcp_smoke.json (고정 경로 덮어쓰기). 빌드 실패·실행 불가는 rc=2
#   judges·smoke·live : B19 D5 — 판정기 묶음(judges_bundle.py)·3호스트 스모크·시나리오 3호스트. 본문·rc 는 verify_stages_live.sh 머리말.
#              앱·기기가 필요해 기본 단계 목록에는 넣지 않는다(--stage 또는 --profile full). Fold5 미연결은 rc=3(WAIT, PASS 아님)
#   --profile full : contract…ci + mcp + pack + judges + smoke + live(성능 제외). --profile default 는 인자 없음과 같다. 뒤에 온 --stage 가 이긴다(profile=custom)
#   --ci     : CI 모드(B18 D6, test/framework/ci/ci_job.sh 가 붙인다). rc 2(SKIP·판정불가) 단계를 'CI 실패' 로 따로 출력하고,
#              요약 사본을 logs/ci/verify_framework_<YYYYmmdd_HHMMSS>.json 에 남긴다(최근 10개). 단계 판정·종료코드는 같다
# 결과: logs/verify_framework_summary.json {profile,started,finished,stages:{<단계>:{rc,log,summary}},contract:{passed,failed},rc}
#       (고정 경로 덮어쓰기, 경로는 VF_SUMMARY 로 바꿀 수 있다 — judges_bundle 이 안에서 부를 때 쓴다). 단계 출력은 logs/verify_framework/<단계>.log
#       contract 단계의 빌드·실행 출력은 logs/verify_framework_contract.log (고정 경로 덮어쓰기)
# 종료코드: 0 전부 PASS, 1 단계 실패(WAIT 포함), 2 인자 오류·알 수 없는 단계
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
DOTNET="${DOTNET_EXE:-/mnt/c/Program Files/dotnet/dotnet.exe}"
LOGS="$ROOT/logs"
SUMMARY="${VF_SUMMARY:-$LOGS/verify_framework_summary.json}"
STAGES="contract,layers,api,inject,context,services,registry,menus,docs,windows,testbed,scenario,aot,ci,mcp"
FULL="contract,layers,api,inject,context,services,registry,menus,docs,windows,testbed,scenario,aot,pack,ci,mcp,judges,smoke,live"
PROFILE="default"
CI_MODE=0
MENU_BASE="${MENU_BASE:-e8950ea}"  # B07 메뉴 이관 기준 커밋(옛 4메뉴 axaml·NavMenuCatalog 자체 행이 있는 마지막 커밋)

usage() {
  sed -n '2,33p' "$0" | sed 's/^# \{0,1\}//'
}

set_profile() {
  case "$1" in
    full) PROFILE=full; STAGES="$FULL" ;;
    default) PROFILE=default; STAGES="contract,layers,api,inject,context,services,registry,menus,docs,windows,testbed,scenario,aot,ci,mcp" ;;
    *) echo "알 수 없는 프로필: $1 (full|default)" >&2; exit 2 ;;
  esac
}

while [ $# -gt 0 ]; do
  case "$1" in
    --stage) [ $# -ge 2 ] || { echo "--stage 값이 없습니다" >&2; exit 2; }; STAGES="$2"; PROFILE=custom; shift 2 ;;
    --stage=*) STAGES="${1#--stage=}"; PROFILE=custom; shift ;;
    --profile) [ $# -ge 2 ] || { echo "--profile 값이 없습니다" >&2; exit 2; }; set_profile "$2"; shift 2 ;;
    --profile=*) set_profile "${1#--profile=}"; shift ;;
    --ci) CI_MODE=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "알 수 없는 인자: $1" >&2; usage >&2; exit 2 ;;
  esac
done

IFS=',' read -r -a LIST <<<"$STAGES"
[ "${#LIST[@]}" -gt 0 ] || { echo "단계가 비었습니다" >&2; exit 2; }
for s in "${LIST[@]}"; do
  case "$s" in contract|layers|api|inject|context|services|registry|menus|docs|windows|testbed|scenario|aot|pack|ci|mcp|judges|smoke|live) ;; *) echo "알 수 없는 단계: $s (contract|layers|api|inject|context|services|registry|menus|docs|windows|testbed|scenario|aot|pack|ci|mcp|judges|smoke|live)" >&2; exit 2 ;; esac
done

mkdir -p "$LOGS" "$LOGS/verify_framework"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
STARTED="$(date '+%Y-%m-%dT%H:%M:%S%z')"
# shellcheck source=verify_stages_live.sh
. "$HERE/verify_stages_live.sh"

stage_contract() {
  local clog="$LOGS/verify_framework_contract.log" proj out canary rc crc
  proj="$(wslpath -w "$ROOT/test/framework/contract/ContractCheck.csproj")"
  out="$(wslpath -w "$LOGS/contract_check.json")"
  canary="$(wslpath -w "$LOGS/contract_check_canary.json")"
  rm -f "$LOGS/contract_check.json" "$LOGS/contract_check_canary.json"
  echo "# verify_framework contract start $(date '+%Y-%m-%d %H:%M:%S')" >"$clog"
  (
    # shellcheck source=../../tools/build_lock.sh
    . "$ROOT/tools/build_lock.sh"
    pd_build_lock "$ROOT" Release "$clog"
    cd "$ROOT" || exit 2
    "$DOTNET" run --project "$proj" -c Release -- --out "$out" >>"$clog" 2>&1 9>&-
    echo "$?" >"$TMP/contract.rc"
    "$DOTNET" run --project "$proj" -c Release --no-build -- --canary --out "$canary" >>"$clog" 2>&1 9>&-
    echo "$?" >"$TMP/canary.rc"
  )
  rc="$(cat "$TMP/contract.rc" 2>/dev/null || echo 2)"
  crc="$(cat "$TMP/canary.rc" 2>/dev/null || echo 2)"
  grep -E '^(PASS|FAIL) C[0-9]{2} |^요약:' "$clog" | sed 's/^/  /'
  echo "# verify_framework contract end rc=$rc canary_rc=$crc" >>"$clog"
  if [ "$rc" != "0" ] || [ ! -s "$LOGS/contract_check.json" ]; then
    echo "  contract: 계약 시험 실패 rc=$rc (출력 $clog)"
    return 1
  fi
  if [ "$crc" != "1" ] || ! grep -Eq '"failed": *[1-9]' "$LOGS/contract_check_canary.json" 2>/dev/null; then
    echo "  contract: 카나리아가 실패를 보고하지 않음 rc=$crc (시험 장치 거짓 PASS 의심)"
    return 1
  fi
  echo "  contract: 계약 시험 rc=0, 카나리아 rc=1(정상)"
  return 0
}

stage_layers() {
  local rc=0
  (cd "$ROOT" && python3 -B tools/check_layers.py) || rc=1
  (cd "$ROOT" && python3 -B tools/check_layers.py --self-test) || rc=1
  (cd "$ROOT" && python3 -B tools/classify_layers.py --check) || rc=1
  return "$rc"
}

stage_api() {
  local tool="$ROOT/test/framework/judge/api_surface_check.py" log
  python3 -B "$tool" --self-test || return 1
  log="$(ls -t "$LOGS"/build_desktop_*.log 2>/dev/null | head -1)"
  if [ -z "$log" ]; then
    echo "  api: 데스크톱 빌드 로그(logs/build_desktop_*.log)가 없습니다 — 부재는 통과가 아님"
    return 2
  fi
  echo "  api: 빌드 로그 $log"
  python3 -B "$tool" --root "$ROOT" --log "$log"
}

stage_inject() {
  python3 -B "$ROOT/test/framework/judge/host_injection_check.py" --self-test || return 1
  python3 -B "$ROOT/test/framework/judge/host_injection_check.py" --root "$ROOT"
}

stage_context() {
  python3 -B "$ROOT/test/framework/judge/app_context_check.py" --self-test || return 1
  python3 -B "$ROOT/test/framework/judge/app_context_check.py" --root "$ROOT"
}

stage_services() {
  python3 -B "$ROOT/test/framework/judge/context_services_check.py" --self-test || return 1
  python3 -B "$ROOT/test/framework/judge/context_services_check.py" --root "$ROOT" --report "$LOGS/context_services_report.json"
}

stage_registry() {
  python3 -B "$ROOT/test/framework/judge/icon_command_registry_check.py" --self-test || return 1
  python3 -B "$ROOT/test/framework/judge/icon_command_registry_check.py" --root "$ROOT"
}

stage_menus() {
  python3 -B "$ROOT/test/framework/judge/menu_registry_check.py" --self-test || return 1
  python3 -B "$ROOT/test/framework/judge/menu_registry_check.py" --root "$ROOT" --base "$MENU_BASE"
}

stage_docs() {
  python3 -B "$ROOT/test/framework/judge/consumer_docs_check.py" --self-test || return 1
  python3 -B "$ROOT/test/framework/judge/consumer_docs_check.py" --root "$ROOT" --report "$LOGS/consumer_docs_check.json"
}

stage_windows() {
  python3 -B "$ROOT/test/framework/judge/window_registry_selftest.py" || return 1
  python3 -B "$ROOT/test/framework/judge/window_registry_check.py" --root "$ROOT"
}

stage_testbed() {
  python3 -B "$ROOT/test/framework/judge/testbed_move_selftest.py" || return 1
  python3 -B "$ROOT/test/framework/judge/testbed_move_check.py" --root "$ROOT"
}

stage_scenario() {
  python3 -B "$ROOT/test/framework/judge/scenario_judge.py" --self-test || return 1
  python3 -B "$ROOT/test/framework/judge/scenario_judge.py" --check
}

stage_aot() {
  # D-65: 축마다 로그 첫 줄 구성 표기가 conf=Release 인 것 중 가장 최근 로그(vf_latest_release_log). VF_AOT_LOG_BROWSER·VF_AOT_LOG_ANDROID 로 직접 지정
  local tool="$ROOT/test/framework/judge/aot_warnings_check.py" logs=() f h v
  python3 -B "$tool" --self-test || return 1
  python3 -B "$tool" --audit || return 1
  for h in browser android; do
    v="VF_AOT_LOG_${h^^}"; f="${!v:-}"
    [ -n "$f" ] || f="$(vf_latest_release_log "build_$h")"
    if [ -z "$f" ] || [ ! -f "$f" ]; then
      echo "  aot: $h Release 빌드 로그(logs/build_${h}_*.log 첫 줄 conf=Release 또는 $v)가 없습니다 — 사전 조건 미충족, 부재는 통과가 아님"
      return 2
    fi
    echo "  aot: $h 로그 $f"; logs+=("$f")
  done
  [ "${VF_LIVE_DRYRUN:-0}" = "1" ] && { echo "  [모의] aot :: python3 -B $tool ${logs[*]}"; return 0; }
  python3 -B "$tool" "${logs[@]}"
}

stage_pack() {
  local tool="$ROOT/test/framework/judge/pack_check.py"
  python3 -B "$tool" --self-test || return 1
  python3 -B "$ROOT/tools/pack_docs_stage.py" --self-test || return 1
  if [ ! -d "$ROOT/artifacts/feed" ] && [ ! -d "$ROOT/artifacts/feed-diag" ]; then
    echo "  pack: SKIP — 로컬 피드(artifacts/feed·feed-diag)가 없습니다. 부재는 통과가 아님(tools/pack_local.sh 먼저)"
    return 2
  fi
  # 둘 중 하나만 있어도 둘 다 넘긴다(없는 쪽은 pack_check 가 입력 오류 rc=2 로 알린다)
  python3 -B "$tool" "$ROOT/artifacts/feed" "$ROOT/artifacts/feed-diag" --json "$LOGS/pack_check.json" || return $?
  # 채널 판정(B25 D-B25-4): 제품 피드 prod(라이브러리 8·생성기·MCP)·진단 피드 dev(라이브러리 8) — 게시 전 관문과 같은 판정기
  local ch="$ROOT/test/framework/judge/pack_channel_check.py"
  python3 -B "$ch" --self-test >/dev/null || return 1
  python3 -B "$ch" --feed "$ROOT/artifacts/feed" --expect prod --json "$LOGS/pack_channel_feed.json" || return $?
  python3 -B "$ch" --feed "$ROOT/artifacts/feed-diag" --expect dev --json "$LOGS/pack_channel_feed-diag.json"
}

stage_ci() {
  local tool="$ROOT/test/framework/judge/ci_config_check.py" repo
  python3 -B "$tool" --self-test || return 1
  # CI 작업 실행기 자체 시험(B25 AC-1510): 깊이 보고·기준판 받기 rc 전달 — 실패면 단계 실패
  bash "$ROOT/test/framework/ci/ci_job.sh" --self-test || return 1
  repo="$(git -C "$ROOT" rev-parse --show-toplevel 2>/dev/null)"
  if [ -z "$repo" ]; then
    echo "  ci: git 저장소 루트를 찾지 못했습니다 — 판정 불가"
    return 2
  fi
  python3 -B "$tool" --root "$repo"
}

stage_mcp() {
  python3 -B "$ROOT/test/framework/judge/mcp_smoke.py" --self-test || return 1
  python3 -B "$ROOT/test/framework/judge/mcp_smoke.py" --all --json "$LOGS/b24/mcp_smoke.json"
}

TOTAL=0
ITEMS=()
SKIPPED=""
WAITED=""
for s in "${LIST[@]}"; do
  STLOG="$LOGS/verify_framework/$s.log"
  echo "== $s"
  # 단계 출력은 화면과 단계 로그에 함께 남긴다(rc 는 파이프 밖 파일로 받는다)
  { "stage_$s"; echo "$?" >"$TMP/stage.rc"; } 2>&1 | tee "$STLOG"
  rc="$(cat "$TMP/stage.rc" 2>/dev/null || echo 2)"
  echo "== $s rc=$rc"
  [ "$rc" -eq 0 ] || TOTAL=1
  [ "$rc" -ne 2 ] || SKIPPED="${SKIPPED:+$SKIPPED,}$s"
  [ "$rc" -ne 3 ] || WAITED="${WAITED:+$WAITED,}$s"
  ITEMS+=("$s:$rc:$STLOG")
done

vf_write_summary "$TMP/summary.json" "$PROFILE" "$STARTED" "$TOTAL" "${ITEMS[@]}" || { echo "요약 JSON 작성 실패" >&2; TOTAL=1; }
cp "$TMP/summary.json" "$SUMMARY"
echo "요약: $SUMMARY profile=$PROFILE rc=$TOTAL"
[ -z "$WAITED" ] || echo "WAIT: rc=3 단계 $WAITED — 기기 미연결·사용자 파일 가드, PASS 아님"
if [ "$CI_MODE" -eq 1 ]; then
  [ -z "$SKIPPED" ] || echo "CI 실패: rc=2(SKIP·판정불가) 단계 $SKIPPED — 부재는 통과가 아님"
  mkdir -p "$LOGS/ci"
  CI_COPY="$LOGS/ci/verify_framework_$(date +%Y%m%d_%H%M%S).json"
  cp "$TMP/summary.json" "$CI_COPY"
  ls -t "$LOGS/ci"/verify_framework_*.json 2>/dev/null | tail -n +11 | while IFS= read -r f; do rm -f "$f"; done
  echo "CI 요약 사본: $CI_COPY"
fi
exit "$TOTAL"
