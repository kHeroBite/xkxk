#!/bin/bash
# 브라우저 실행 프로젝트(WASM)를 Windows dotnet.exe 로 publish 하여 정적 번들(wwwroot)을 만드는 스크립트
# 사용: build_browser.sh [--bg] [Release|Debug]
#   --bg : 분리 실행(setsid nohup). 로그 경로와 rc 파일 경로를 출력하고 즉시 반환한다.
#   PD_PKG=1: 패키지 모드(B17 D10) — 로컬 피드(진단 artifacts/feed-diag·PD_DIAG=false 면 feed) 패키지 참조(-p:XkxkUiUsePackages=true),
#             복원 bin_pkg/nuget-<product|diag> 격리, 출력 bin_pkg/bin. 로그 머리 '# pkg=1 feed=…'. 미설정이면 기존 동작 그대로
#   PD_FEED=local|server(PD_PKG=1 일 때만, 기본 local, UTODO-0084): server 는 사내 피드(feed_config.py 읽기 설정)에서 복원, nuget-server 격리, 설정 없음 rc 3·값 오류 rc 2
# 직렬화: 같은 Configuration 빌드는 build_lock.sh 의 flock 으로 순서를 기다린다(다른 헤드·PdDiagnostics 여도 겹치지 않음).
# 끝에서 check_assembly_closure.py 로 번들 안 프레임워크 어셈블리 참조 폐포를 검사한다(누락이면 rc=4).
# 결과: logs/build_browser_<시각>.log, 같은 이름 .rc, 번들 경로는 로그 마지막 줄 BUNDLE=...
set -u
TOOLS="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$TOOLS/.." && pwd)"
# 정체성·경로 값은 단일 출처(host_identity.json)에서 조회한다. 실패하면 오류 종료한다.
hid() { local v; v="$(python3 -B "$TOOLS/host_identity.py" get "$1" 2>/dev/null)" && [ -n "$v" ] || { echo "host_identity 조회 실패: $1" >&2; return 70; }; printf '%s' "$v"; }
BROWSER_CSPROJ="$(hid browser.csproj)" || exit 70
BROWSER_DIR="$(hid browser.project_dir)" || exit 70
DOTNET="${DOTNET_EXE:-/mnt/c/Program Files/dotnet/dotnet.exe}"
# shellcheck source=build_lock.sh
. "$TOOLS/build_lock.sh"

if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "사용: build_browser.sh [--bg] [Release|Debug]  (환경변수 PD_DIAG=false 제품 확인 빌드)"
  echo "  실험 빌드: PD_EXTRA_PROPS=\"-p:이름=값 ...\" 를 build·publish 에 함께 넘기고, PD_OUT_DIR=<폴더> 면 그 폴더에 게시한다(둘 다 비우면 기존 동작, 예: PD_EXTRA_PROPS=\"-p:WasmEmitSymbolMap=true -p:WasmNativeStrip=false\" 이름 섹션 진단 번들)"
  echo "  패키지 모드: PD_PKG=1 이면 로컬 피드 패키지로 빌드하고 bin_pkg/bin/<구성>/net11.0-browser/publish(_product) 에 게시한다(복원 bin_pkg/nuget-* 격리)"
  exit 0
fi

if [ "${1:-}" = "--bg" ]; then
  shift
  mkdir -p "$ROOT/logs"
  LOG="$ROOT/logs/build_browser_$(date +%Y%m%d_%H%M%S).log"
  BUILD_LOG="$LOG" setsid nohup "$TOOLS/build_browser.sh" "$@" </dev/null >/dev/null 2>&1 &
  echo "LOG=$LOG"
  echo "RC=$LOG.rc"
  exit 0
fi

CONF="${1:-Release}"
mkdir -p "$ROOT/logs"
LOG="${BUILD_LOG:-$ROOT/logs/build_browser_$(date +%Y%m%d_%H%M%S).log}"
rm -f "$LOG.rc"
PROJ_DIR="$ROOT/$BROWSER_DIR"
PROJ_WIN="$(wslpath -w "$ROOT/$BROWSER_CSPROJ")"
# 진단 기능은 시험 빌드라 기본 true. PD_DIAG=false 면 제품 확인 빌드로 publish_product 에 낸다(서빙 중인 publish 를 덮지 않음).
DIAG="${PD_DIAG:-true}"
# 패키지 모드(PD_PKG=1, 계약 I3): 피드·복원 격리 속성과 출력 폴더 이름. 미설정이면 PKG_PROPS 비어 있고 BIN=bin(기존 그대로)
BIN=bin
PKG_PROPS=()
PKG_ERR=""
if [ "${PD_PKG:-}" = "1" ]; then
  FEED=feed-diag; NUGET=diag
  [ "$DIAG" = "false" ] && { FEED=feed; NUGET=product; }
  ROOT_WIN="$(wslpath -w "$ROOT")"
  case "${PD_FEED:-local}" in
    local)
      PKG_PROPS=(-p:XkxkUiUsePackages=true "-p:RestorePackagesPath=$ROOT_WIN\\bin_pkg\\nuget-$NUGET" "-p:RestoreSources=https://api.nuget.org/v3/index.json%3B$ROOT_WIN\\artifacts\\$FEED")
      # 순서 주의: 로컬 피드를 앞에 두면 dotnet.exe 가 뒤의 URL 을 상대 로컬 경로로 해석해 NU1301 로 실패한다(B17 W3 obuild-1 실측) — URL 을 앞에 둔다
      FEED_DESC="$ROOT_WIN\\artifacts\\$FEED" ;;
    server)
      # PD_FEED=server(UTODO-0084): 사내 피드에서 복원(build_desktop.sh 와 같은 방식 — 임시 read 설정을 RestoreConfigFile 로, 끝나면 삭제, nuget-server 격리)
      FEED_CFG="$ROOT/bin_pkg/tmp_feedcfg/build_browser_$$.config"
      trap 'rm -f "${FEED_CFG:-}"' EXIT
      python3 -B "$TOOLS/feed_config.py" nugetconfig --mode read --out "$FEED_CFG" >/dev/null || PKG_ERR=3
      PKG_PROPS=(-p:XkxkUiUsePackages=true "-p:RestorePackagesPath=$ROOT_WIN\\bin_pkg\\nuget-server" "-p:RestoreConfigFile=$(wslpath -w "$FEED_CFG")")
      FEED_DESC="server(사내 피드 ***)"
      # 사내 피드에는 제품판만 게시한다 — 진단판은 진단 전용 형식이 없어 깨지므로 미리 막는다(B24 실측)
      [ "$DIAG" = "true" ] && { PKG_ERR=2; FEED_DESC="server 피드는 제품판만 — PD_DIAG=false 로 빌드한다(진단판 불가)"; } ;;
    *) PKG_ERR=2; FEED_DESC="알 수 없는 PD_FEED=${PD_FEED}(local|server)" ;;
  esac
  BIN=bin_pkg/bin
fi
OUT_DIR="$PROJ_DIR/$BIN/$CONF/net11.0-browser/publish"
[ "$DIAG" = "false" ] && OUT_DIR="$PROJ_DIR/$BIN/$CONF/net11.0-browser/publish_product"
# 실험 빌드용(기본 비어 있음 — 기존 동작 그대로): PD_EXTRA_PROPS="-p:이름=값 ..." 를 build·publish 에 함께 넘기고, PD_OUT_DIR 이 있으면 그 폴더에 게시한다(동결·서빙 번들을 덮지 않게)
EXTRA_PROPS="${PD_EXTRA_PROPS:-}"
[ -n "${PD_OUT_DIR:-}" ] && OUT_DIR="$PD_OUT_DIR"

{
  echo "# build_browser start $(date '+%Y-%m-%d %H:%M:%S') conf=$CONF"
  [ "${PD_PKG:-}" = "1" ] && echo "# pkg=1 feed=$FEED_DESC"
  echo "# project=$PROJ_WIN"
  [ -n "$EXTRA_PROPS" ] && echo "# extra_props=$EXTRA_PROPS out=$OUT_DIR"
} >"$LOG"
if [ -n "$PKG_ERR" ]; then # 서버 피드 설정 없음(3) 또는 PD_FEED 값 오류(2) — 빌드하지 않는다
  echo "# PD_FEED 설정 오류 rc=$PKG_ERR (feed_config.py status 로 확인)" >>"$LOG"
  echo "$PKG_ERR" >"$LOG.rc"
  echo "LOG=$LOG rc=$PKG_ERR"
  exit "$PKG_ERR"
fi

pd_build_lock "$ROOT" "$CONF" "$LOG"
cd "$ROOT" || exit 2
# publish 는 --no-incremental 을 받지 않고(MSB1001), WASM publish 는 --no-build 도 거부한다(NETSDK1085).
# 그래서 비증분 build 로 오류·경고를 판정한 뒤 일반 publish(직전 build 재사용)로 번들을 만든다.
"$DOTNET" build "$PROJ_WIN" -c "$CONF" -p:PdDiagnostics=$DIAG ${PKG_PROPS[@]+"${PKG_PROPS[@]}"} $EXTRA_PROPS --no-incremental -nologo -v:minimal -clp:Summary >>"$LOG" 2>&1 9>&-
rc=$?
if [ "$rc" -eq 0 ]; then
  echo "# publish 단계" >>"$LOG"
  rm -rf "${OUT_DIR:?}" # 이전 publish 의 고아 wasm(해시 이름 바뀐 구판)이 남지 않게 비운 뒤 게시
  mkdir -p "$OUT_DIR"
  "$DOTNET" publish "$PROJ_WIN" -c "$CONF" -p:PdDiagnostics=$DIAG ${PKG_PROPS[@]+"${PKG_PROPS[@]}"} $EXTRA_PROPS -nologo -v:minimal \
    -o "$(wslpath -w "$OUT_DIR")" >>"$LOG" 2>&1 9>&-
  rc=$?
fi
if [ "$rc" -eq 0 ] && [ ! -f "$OUT_DIR/wwwroot/index.html" ]; then
  echo "# 번들 누락: $OUT_DIR/wwwroot/index.html 없음" >>"$LOG"
  rc=3
fi
if [ "$rc" -eq 0 ]; then
  pd_closure_check "$TOOLS" "$LOG" "$OUT_DIR/wwwroot" || { echo "# 어셈블리 폐포 누락" >>"$LOG"; rc=4; }
fi
echo "# build_browser end $(date '+%Y-%m-%d %H:%M:%S') rc=$rc" >>"$LOG"
echo "BUNDLE=$OUT_DIR/wwwroot" >>"$LOG"
echo "$rc" >"$LOG.rc"
echo "LOG=$LOG rc=$rc"
exit "$rc"
