#!/bin/bash
# 별별UI 로컬 피드 소비 시험 오케스트레이터 — pack(제품·진단) → pack_check → 최소 소비자 restore·빌드 → 소비자 기동 스모크 → 시험대 패키지 모드 빌드 4개를 차례로 돌려 결과 JSON 을 남긴다(B17 D11)
# 사용: pack_consume.sh [--feed local|server] [--steps pack,check,consumer,smoke,testbed] [--log-dir <dir>] [--keep] [--bg] [--help]
#   --feed    : local(기본, artifacts/feed·feed-diag). server 는 사내 피드(B18 D4) — 단계 consumer·smoke·testbed 만(기본),
#               설정은 tools/feed_config.py(status·nugetconfig --mode read)로 읽고 없으면 'WAIT_USER_ACTION <키>' 와 rc 3, 격리 bin_pkg/nuget-server
#   --steps   : 돌릴 단계(쉼표, 기본 전부). 순서는 늘 pack → check → consumer → smoke → testbed
#     pack     : tools/pack_local.sh --both (8개 × 제품·진단). 끝나면 같은 판 재 pack 대비 격리 복원 폴더 bin_pkg/nuget-*·패키지 모드 obj 를 지운다(D5)
#     check    : test/framework/judge/pack_check.py artifacts/feed artifacts/feed-diag --expect-version <판> → <log-dir>/pack_check.json
#     consumer : 최소 소비자(host_identity consumer.*)를 제품 피드에서 격리 restore(--packages bin_pkg/nuget-product) 후 Release 빌드(PdDiagnostics=false) → bin_pkg/consumer
#     smoke    : 소비자 --consumer-check(무창) rc 0, 이어서 화면 밖(--bg-pos auto)·임시 --data-dir(bin_pkg/consumer_data_<시각>, 끝나면 삭제)로 기동해
#                15초 생존·주 창 핸들을 확인하고 자기 PID 만 종료한다. 앱 로그 구간에 'channel=prod debug=False' 가 있어야 PASS(제품 피드, B25)
#     testbed  : PD_PKG=1 로 시험대 빌드 4개(데스크톱 Release 진단·웹 Release 진단·웹 Release 제품·Android Release 진단). 로그 머리에 '# pkg=1' 이 없으면 rc 3
#                --feed server 는 PD_FEED=server 로 제품판 3개(데스크톱 Product·웹 Release 제품·Android Release 제품) — 사내 피드에는 제품판만 있다(B24)
#   --log-dir : 결과 폴더(기본 logs/pack_consume)
#   --keep    : 끝에 격리 복원 폴더(bin_pkg/nuget-*)와 소비자 출력(bin_pkg/consumer)을 지우지 않는다(smoke 만 다시 돌릴 때 필요)
#   --bg      : 분리 실행(setsid nohup). 진행 로그·결과 경로를 출력하고 즉시 반환한다
# 결과(UTODO-0083): 회차 사본 <log-dir>/pack_consume_runs/<시각>_<단계>.json(최근 10개) + <log-dir>/pack_consume.json 단계 병합
#   {version,feed,rc,residual,last_run,steps:[{name,feed,rc,log,run}],consumer} — 일부 단계만 다시 돌려도 다른 단계 결과는 남는다. 진행 로그 <log-dir>/pack_consume.log
# 정리(UTODO-0081): MSBuild 노드 재사용·공유 컴파일러를 환경변수로 끄고, 끝 정리 전 dotnet.exe build-server shutdown → 2초 간격 3회 삭제 →
#   남으면 이 도구가 띄운 PID 와 그 자식만 끄고(남의 프로세스는 건드리지 않는다) 10초 뒤 다시 3회. 남은 파일 수를 residual 로 남긴다(합격 0)
# 종료코드: 0 전부 PASS, 1 단계 실패, 2 인자 오류, 3 WAIT_USER_ACTION(서버 피드 설정 없음 — PASS 아님). 빌드·pack 이 들어가므로 빌드 담당(obuild) 1명만 돌린다(build_lock Release).
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
TOOLS="$ROOT/tools"
DOTNET="${DOTNET_EXE:-/mnt/c/Program Files/dotnet/dotnet.exe}"
LOGS="$ROOT/logs"
OUT="$LOGS/pack_consume"
ALL_STEPS="pack,check,consumer,smoke,testbed"
SERVER_STEPS="consumer,smoke,testbed"
FEED=local STEPS="" KEEP=0 BG=0

usage() { sed -n '3,20p' "$0" | sed 's/^# \{0,1\}//'; }

ORIG_ARGS=("$@")
while [ $# -gt 0 ]; do
  case "$1" in
    --feed) [ $# -ge 2 ] || { echo "--feed 값이 없습니다" >&2; exit 2; }; FEED="$2"; shift 2 ;;
    --steps) [ $# -ge 2 ] || { echo "--steps 값이 없습니다" >&2; exit 2; }; STEPS="$2"; [ -n "$STEPS" ] || { echo "단계가 비었습니다" >&2; exit 2; }; shift 2 ;;
    --log-dir) [ $# -ge 2 ] && [ -n "$2" ] || { echo "--log-dir 값이 없습니다" >&2; exit 2; }; OUT="$2"; shift 2 ;;
    --keep) KEEP=1; shift ;;
    --bg) BG=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "알 수 없는 인자: $1" >&2; usage >&2; exit 2 ;;
  esac
done
case "$FEED" in
  local) [ -n "$STEPS" ] || STEPS="$ALL_STEPS" ;;
  server) [ -n "$STEPS" ] || STEPS="$SERVER_STEPS" ;;  # pack·check 는 게시 쪽(publish_feed.sh) 책임이다
  *) echo "알 수 없는 피드: $FEED (local|server)" >&2; exit 2 ;;
esac
for s in ${STEPS//,/ }; do
  case ",$ALL_STEPS," in *",$s,"*) ;; *) echo "알 수 없는 단계: $s ($ALL_STEPS)" >&2; exit 2 ;; esac
  if [ "$FEED" = server ]; then
    case ",$SERVER_STEPS," in *",$s,"*) ;; *) echo "--feed server 에서 쓸 수 없는 단계: $s ($SERVER_STEPS)" >&2; exit 2 ;; esac
  fi
done
want() { case ",$STEPS," in *",$1,"*) return 0 ;; *) return 1 ;; esac; }

case "$OUT" in /*) ;; *) OUT="$ROOT/$OUT" ;; esac
RESULT="$OUT/pack_consume.json"
RUNS="$OUT/pack_consume_runs"
mkdir -p "$OUT" "$RUNS"
if [ "$BG" = 1 ]; then
  ARGS=()
  for a in "${ORIG_ARGS[@]}"; do [ "$a" = "--bg" ] || ARGS+=("$a"); done
  setsid nohup bash "$0" "${ARGS[@]}" </dev/null >"$OUT/pack_consume.log" 2>&1 &
  echo "LOG=$OUT/pack_consume.log"
  echo "RESULT=$RESULT"
  exit 0
fi

hi() { python3 -B "$TOOLS/host_identity.py" get "$1" 2>/dev/null; }
VER="$(sed -n 's:.*<PackageVersion>\([^<]*\)</PackageVersion>.*:\1:p' "$ROOT/src/Directory.Build.props" | head -1)"
[ -n "$VER" ] || { echo "src/Directory.Build.props 에서 PackageVersion 을 읽지 못했다" >&2; exit 2; }
TS="$(date +%Y%m%d_%H%M%S)"
RW="$(wslpath -w "$ROOT")"
FEED_DIR="$ROOT/artifacts/feed"
NUGET_PRODUCT="$ROOT/bin_pkg/nuget-product"
[ "$FEED" = server ] && NUGET_PRODUCT="$ROOT/bin_pkg/nuget-server"
CONSUMER_OUT="$ROOT/bin_pkg/consumer"
CFG_DIR="$ROOT/bin_pkg/tmp_feedcfg"
CFG=""
DATA_DIR=""
TMP="$(mktemp -d)"
STEPS_TSV="$TMP/steps.tsv"
: >"$STEPS_TSV"
C_EXE="" C_PID="" C_ALIVE=0 C_WIN=false RESIDUAL=0 WAIT=""
# UTODO-0081: 빌드가 끝난 뒤 Windows MSBuild 노드·공유 컴파일러가 남아 격리 폴더 dll 을 잡지 않게 환경변수로 끈다(WSLENV 로 dotnet.exe 에 넘긴다)
export MSBUILDDISABLENODEREUSE=1 DOTNET_CLI_USE_MSBUILD_SERVER=0 UseSharedCompilation=false
export WSLENV="${WSLENV:+$WSLENV:}MSBUILDDISABLENODEREUSE:DOTNET_CLI_USE_MSBUILD_SERVER:UseSharedCompilation"

rm_retry() { # 폴더를 지우고, Windows 쪽이 dll 을 잡고 있으면 2초 간격 3회 다시 시도한다. 끝내 남으면 경로만 남기고 rc 는 바꾸지 않는다
  local p i
  for p in "$@"; do
    for i in 1 2 3; do
      rm -rf "$p" 2>/dev/null
      [ -e "$p" ] || break
      sleep 2
    done
    [ -e "$p" ] && echo "# 정리 실패(잠긴 파일 남음): $p — $(find "$p" -type f 2>/dev/null | head -3 | tr '\n' ' ')"
  done
  return 0
}

own_kill() { # 이 도구가 기록한 Windows PID(소비자 앱)와 그 자식만 끈다 — 파일을 잡았다는 이유로 남의 프로세스를 끄지 않는다(고정 제약: 자기 PID 만)
  local pid
  [ -n "$C_PID" ] || return 0
  powershell.exe -NoProfile -Command "Get-CimInstance Win32_Process | ForEach-Object { '{0} {1}' -f \$_.ProcessId, \$_.ParentProcessId }" 2>/dev/null | tr -d '\r' |
    python3 -B "$HERE/pack_consume_runs.py" own-tree --roots "$C_PID" | while read -r pid; do
      echo "# 자기 프로세스 종료 pid=$pid"; taskkill.exe /PID "$pid" /F >/dev/null 2>&1
    done
}

final_clean() { # UTODO-0081: build-server shutdown → 2초 간격 3회 삭제 → 자기 PID·자식만 종료 → 10초 뒤 다시 3회. 남은 파일 수를 RESIDUAL 로(남의 프로세스는 건드리지 않는다)
  local p n=0
  "$DOTNET" build-server shutdown >/dev/null 2>&1 9>&-
  echo "# build-server shutdown rc=$?"
  rm_retry "$@"
  for p in "$@"; do [ -e "$p" ] && n=1; done
  if [ "$n" = 1 ]; then own_kill; sleep 10; rm_retry "$@"; n=0; fi
  for p in "$@"; do [ -e "$p" ] && n=$(( n + $(find "$p" -type f 2>/dev/null | wc -l) )); done
  RESIDUAL=$n
  echo "# 정리 끝 residual=$RESIDUAL"
}

cleanup() {
  [ -n "$DATA_DIR" ] && rm_retry "$DATA_DIR"
  [ -n "$CFG" ] && rm -f "$CFG"  # 자격증명이 든 임시 nuget.config
  rm -rf "$TMP"
}
trap cleanup EXIT

if [ "$FEED" = server ]; then # 설정 확인(값은 출력하지 않는다 — feed_config 가 *** 로 가린다)
  FC="$TOOLS/feed_config.py"
  [ -f "$FC" ] || { echo "tools/feed_config.py 없음 — 서버 피드 설정을 읽을 수 없다" >&2; exit 2; }
  # 소비는 읽기 설정(URL·USER·READ_TOKEN)만 본다 — status 는 게시 토큰까지 요구하므로 쓰지 않고 nugetconfig --mode read 의 rc 를 그대로 쓴다
  CFG="$CFG_DIR/consume_$TS.config"
  st="$(python3 -B "$FC" nugetconfig --mode read --out "$CFG" 2>&1)"; n=$?
  if [ "$n" = 3 ]; then
    WAIT="$(printf '%s\n' "$st" | grep -m1 -o 'WAIT_USER_ACTION.*')"; WAIT="${WAIT:-WAIT_USER_ACTION}"
  elif [ "$n" != 0 ]; then echo "feed_config.py nugetconfig rc=$n" >&2; exit 2; fi
fi

record() { # 단계 결과 한 줄: 이름 rc 로그
  printf '%s\t%s\t%s\n' "$1" "$2" "$3" >>"$STEPS_TSV"
  echo "== $1 rc=$2 log=$3"
}

step_pack() {
  local log="$LOGS/pack_local_${TS}.log" rc
  BUILD_LOG="$log" bash "$TOOLS/pack_local.sh" --both >/dev/null 2>&1
  rc=$?
  # 같은 판 번호를 다시 pack 했으므로 격리 복원 사본·패키지 모드 복원 결과를 버린다(낡은 nupkg 사본 사용 방지, D5)
  rm_retry "$ROOT/bin_pkg/nuget-product" "$ROOT/bin_pkg/nuget-diag" "$ROOT"/testbed/*/bin_pkg/obj
  record pack "$rc" "$log"
}

step_check() {
  local log="$OUT/pack_check.log" rc
  python3 -B "$ROOT/test/framework/judge/pack_check.py" "$ROOT/artifacts/feed" "$ROOT/artifacts/feed-diag" \
    --expect-version "$VER" --json "$OUT/pack_check.json" >"$log" 2>&1
  rc=$?
  tail -1 "$log" | sed 's/^/  /'
  record check "$rc" "$log"
}

step_consumer() {
  local log="$LOGS/pack_consume_consumer_${TS}.log" proj rc=0 props
  proj="$(hi consumer.csproj)"
  if [ -z "$proj" ] || [ ! -f "$ROOT/$proj" ]; then echo "# 소비자 csproj 없음: '$proj'" >"$log"; record consumer 1 "$log"; return; fi
  # MSBuild 노드 재사용·공유 컴파일러를 끈다(끝난 뒤 Windows 프로세스가 bin_pkg/nuget-* 의 Avalonia 빌드 작업 dll 을 잡아 정리가 막히지 않게, pack_local.sh 와 같은 방식)
  props=(-r win-x64 -p:XkxkUiUsePackages=true -p:PdDiagnostics=false -nodeReuse:false -p:UseSharedCompilation=false)
  local src=(--source https://api.nuget.org/v3/index.json --source "$(wslpath -w "$FEED_DIR")")  # nuget.org 를 먼저 준다(피드 먼저면 URL 을 상대 로컬 경로로 해석해 NU1301, W3 실측)
  [ "$FEED" = server ] && src=(--configfile "$(wslpath -w "$CFG")")  # 임시 read 설정(nuget.org → xkxk-feed, 자격증명 포함 — 로그에 경로만)
  echo "# pack_consume consumer start $(date '+%Y-%m-%d %H:%M:%S') version=$VER feed=$FEED" >"$log"
  rm_retry "$NUGET_PRODUCT" "$CONSUMER_OUT" "$ROOT/$(dirname "$proj")/bin_pkg" >>"$log"
  (
    # shellcheck source=../../../tools/build_lock.sh
    . "$TOOLS/build_lock.sh"
    pd_build_lock "$ROOT" Release "$log"
    cd "$ROOT" || exit 2
    echo "# restore --packages $(wslpath -w "$NUGET_PRODUCT") feed=$FEED" >>"$log"
    "$DOTNET" restore "$(wslpath -w "$ROOT/$proj")" "${props[@]}" --packages "$(wslpath -w "$NUGET_PRODUCT")" \
      "${src[@]}" -nologo -v:minimal >>"$log" 2>&1 9>&- || exit 11
    echo "# build Release PdDiagnostics=false OutDir=$RW\\bin_pkg\\consumer" >>"$log"
    "$DOTNET" build "$(wslpath -w "$ROOT/$proj")" -c Release "${props[@]}" --self-contained false --no-restore \
      -p:OutDir="$RW\\bin_pkg\\consumer\\" -nologo -v:minimal -clp:Summary >>"$log" 2>&1 9>&- || exit 12
  )
  rc=$?
  echo "# pack_consume consumer end $(date '+%Y-%m-%d %H:%M:%S') rc=$rc" >>"$log"
  record consumer "$rc" "$log"
}

step_smoke() {
  local log="$LOGS/pack_consume_smoke_${TS}.log" img dw t0 n rc=1
  img="$(hi consumer.exe_name)"
  C_EXE="$CONSUMER_OUT/$img"
  echo "# pack_consume smoke start $(date '+%Y-%m-%d %H:%M:%S') exe=$C_EXE" >"$log"
  if [ -z "$img" ] || [ ! -f "$C_EXE" ]; then echo "# 소비자 실행 파일 없음(consumer 단계 먼저, 또는 --keep)" >>"$log"; record smoke 1 "$log"; return; fi
  timeout 90 "$C_EXE" --consumer-check </dev/null >>"$log" 2>&1
  n=$?
  echo "# consumer-check rc=$n" >>"$log"
  if [ "$n" -ne 0 ]; then record smoke 1 "$log"; return; fi
  DATA_DIR="$ROOT/bin_pkg/consumer_data_$TS"  # 사용자 데이터 폴더를 쓰지 않는 임시 데이터 폴더(끝나면 삭제)
  mkdir -p "$DATA_DIR"
  dw="$RW\\bin_pkg\\consumer_data_$TS"
  ( cd "$CONSUMER_OUT" && setsid nohup "$C_EXE" --bg-pos auto --data-dir "$dw" --log "$dw\\app.log" </dev/null >>"$log" 2>&1 & )
  for _ in $(seq 1 120); do
    C_PID="$(grep -m1 -oE 'host start pid=[0-9]+' "$DATA_DIR/app.log" 2>/dev/null | grep -oE '[0-9]+$')"
    [ -n "$C_PID" ] && break
    sleep 0.5
  done
  if [ -z "$C_PID" ]; then echo "# 앱 로그에서 자기 PID 를 찾지 못함" >>"$log"; record smoke 1 "$log"; return; fi
  alive() { tasklist.exe /FI "PID eq $C_PID" /FO CSV /NH 2>/dev/null | grep -ci "^\"$img\""; }
  t0="$(date +%s)"
  for _ in 1 2 3; do
    sleep 5
    [ "$(alive)" -gt 0 ] || break
    C_ALIVE=$(( $(date +%s) - t0 ))
  done
  if grep -q "single-instance already running" "$DATA_DIR/app.log" 2>/dev/null; then echo "# 단일 인스턴스 신호로 끝남" >>"$log"; C_ALIVE=0; fi
  n="$(powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$ROOT/test/common/measure/frame_bounds.ps1")" -ProcId "$C_PID" 2>/dev/null | tr -d '\r' | tee -a "$log" | grep -c 'hwnd=')"
  [ "$n" -gt 0 ] && C_WIN=true
  echo "# pid=$C_PID alive_sec=$C_ALIVE main_window=$C_WIN windows=$n" >>"$log"
  # 자기 PID 만 종료한다(이미지 이름 필터를 함께 걸어 다른 프로세스를 잘못 끄지 않는다)
  taskkill.exe /PID "$C_PID" /FI "IMAGENAME eq $img" /F >>"$log" 2>&1
  for _ in $(seq 1 20); do [ "$(alive)" -eq 0 ] && break; sleep 0.5; done
  [ "$(alive)" -eq 0 ] || echo "# 자기 프로세스 종료 실패 pid=$C_PID" >>"$log"
  { echo "# --- 앱 로그"; cat "$DATA_DIR/app.log" 2>/dev/null; } >>"$log"
  # 채널 판정(B25 AC-1505): 소비자는 제품 피드(local=artifacts/feed, server=사내 피드)를 소비하므로 앱 로그에 prod·디버그 끔이 있어야 한다
  n="$(sed -n '/^# --- 앱 로그$/,$p' "$log" | grep -c 'channel=prod debug=False')"
  echo "# channel_check expect='channel=prod debug=False' hits=$n" >>"$log"
  [ "$C_ALIVE" -ge 15 ] && [ "$C_WIN" = true ] && [ "$(alive)" -eq 0 ] && [ "$n" -gt 0 ] && rc=0
  echo "# pack_consume smoke end $(date '+%Y-%m-%d %H:%M:%S') rc=$rc" >>"$log"
  rm_retry "$DATA_DIR" >>"$log"; DATA_DIR=""
  record smoke "$rc" "$log"
}

tb_build() { # 이름 로그 [환경=값…] 명령…
  local name="$1" log="$2" rc
  shift 2
  env BUILD_LOG="$log" PD_PKG=1 "$@" >/dev/null 2>&1
  rc=$?
  if [ "$rc" -eq 0 ] && ! head -c 1500 "$log" 2>/dev/null | grep -q '# pkg=1'; then
    echo "  $name: 로그 머리에 '# pkg=1' 없음 — 패키지 모드가 켜지지 않았다"; rc=3
  fi
  record "$name" "$rc" "$log"
}

step_testbed() {
  if [ "$FEED" = server ]; then # build_*.sh PD_FEED=server(UTODO-0084) — 사내 피드에는 제품판만 있어 축마다 제품판 구성으로 빌드한다(진단판은 build_*.sh 가 rc 2 로 막는다)
    tb_build testbed.server.desktop "$LOGS/build_desktop_${TS}_pkg_server.log" PD_FEED=server bash "$TOOLS/build_desktop.sh" Product
    tb_build testbed.server.web.product "$LOGS/build_browser_${TS}_pkg_server.log" PD_FEED=server PD_DIAG=false bash "$TOOLS/build_browser.sh" Release
    tb_build testbed.server.android "$LOGS/build_android_${TS}_pkg_server.log" PD_FEED=server bash "$TOOLS/build_android.sh" Release false
    return
  fi
  tb_build testbed.desktop "$LOGS/build_desktop_${TS}_pkg.log" bash "$TOOLS/build_desktop.sh" Release
  tb_build testbed.web.diag "$LOGS/build_browser_${TS}_pkg_diag.log" bash "$TOOLS/build_browser.sh" Release
  tb_build testbed.web.product "$LOGS/build_browser_${TS}_pkg_product.log" PD_DIAG=false bash "$TOOLS/build_browser.sh" Release
  tb_build testbed.android "$LOGS/build_android_${TS}_pkg.log" bash "$TOOLS/build_android.sh" Release true
}

echo "# pack_consume start $(date '+%Y-%m-%d %H:%M:%S') feed=$FEED version=$VER steps=$STEPS keep=$KEEP log_dir=$OUT"
if [ -n "$WAIT" ]; then
  echo "$WAIT"; RESIDUAL=-1  # 서버 피드 설정 없음 — 단계를 돌리지 않는다(rc 3, PASS 아님, residual 미측정)
else
  for s in ${ALL_STEPS//,/ }; do
    want "$s" || continue
    echo "== $s"
    "step_$s"
  done
  if [ "$KEEP" = 0 ]; then final_clean "$NUGET_PRODUCT" "$ROOT/bin_pkg/nuget-diag" "$CONSUMER_OUT"
  else echo "# --keep: 격리 폴더를 남긴다(residual 판정 없음)"; RESIDUAL=-1; fi
fi

# 결과: 회차 사본(최근 10개) + 고정 경로 단계 병합(UTODO-0083). 이번 회차 rc 로 끝낸다
python3 -B "$HERE/pack_consume_runs.py" write --tsv "$STEPS_TSV" --result "$RESULT" --runs "$RUNS" --ts "$TS" --steps "$STEPS" \
  --version "$VER" --feed "$FEED" --exe "$C_EXE" --pid "$C_PID" --alive "$C_ALIVE" --win "$C_WIN" --residual "$RESIDUAL" --wait "$WAIT"
RC=$?
echo "# pack_consume end $(date '+%Y-%m-%d %H:%M:%S') rc=$RC result=$RESULT"
exit "$RC"
