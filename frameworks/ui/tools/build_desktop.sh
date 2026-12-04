#!/bin/bash
# 데스크톱 호스트 프로젝트를 Windows dotnet.exe 로 비증분 빌드하는 스크립트 (WSL 에서 실행)
# 사용: build_desktop.sh [--bg] [Release|Debug|R2R|Work|Product]
#   진단 기능(PdDiagnostics, Directory.Build.props)은 시험 빌드라 기본 true 다. Product 는 false(제품 확인용, bin/Product).
#   환경변수: PD_OUT_NAME=<bin 하위 폴더>(Work/Product 출력 폴더 이름 바꾸기), PD_EXTRA_PROPS="-p:이름=값 …"(대조 빌드 속성)
#   Work: Release 최적화로 bin/Work/net11.0 에만 출력(실행 중이거나 판본 고정된 bin/Release·bin/R2R 를 건드리지 않는 작업 빌드). 실행은 run_desktop_bg.sh --conf Work
#   R2R : Release 를 win-x64 ReadyToRun 으로 게시(bin/R2R/net11.0). 기동 JIT 비용 절감. 실행은 run_desktop_bg.sh --conf R2R
#   PD_PKG=1: 패키지 모드(B17 D10) — 시험대가 src 대신 로컬 피드(artifacts/feed·진단은 feed-diag) 패키지를 참조(-p:XkxkUiUsePackages=true),
#             복원은 bin_pkg/nuget-<product|diag> 격리, 출력은 bin 대신 bin_pkg/bin. 로그 머리에 '# pkg=1 feed=…'. 미설정이면 기존 동작 그대로
#   PD_FEED=local|server(PD_PKG=1 일 때만, 기본 local, UTODO-0084): server 는 사내 피드(tools/feed_config.py 읽기 설정)에서 복원,
#             복원 bin_pkg/nuget-server 격리. 설정이 없으면 rc 3, 값 오류는 rc 2(빌드하지 않는다)
#   --bg : 분리 실행(setsid nohup). 로그 경로와 rc 파일 경로를 출력하고 즉시 반환한다.
# 직렬화: 같은 Configuration 빌드는 build_lock.sh 의 flock 으로 순서를 기다린다(Work·Product·R2R 은 Release 잠금).
# 끝에서 check_assembly_closure.py 로 출력 폴더 프로젝트 어셈블리 참조 폐포를 검사한다(누락이면 rc=4).
# 결과: logs/build_desktop_<시각>.log, 같은 이름 .rc (종료코드). 성공 시 rc=0.
set -u
TOOLS="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$TOOLS/.." && pwd)"
hi_req() { # 호스트 정체성 값을 조회해 변수에 담는다(조회 실패·빈 값이면 오류 종료)
  local _v
  _v="$(python3 -B "$TOOLS/host_identity.py" get "$2" 2>/dev/null)" && [ -n "$_v" ] || { echo "host_identity 조회 실패: $2" >&2; exit 2; }
  printf -v "$1" '%s' "$_v"
}
hi_req PROJ_DIR desktop.project_dir
hi_req CSPROJ desktop.csproj
DOTNET="${DOTNET_EXE:-/mnt/c/Program Files/dotnet/dotnet.exe}"
# shellcheck source=build_lock.sh
. "$TOOLS/build_lock.sh"

if [ "${1:-}" = "--bg" ]; then
  shift
  mkdir -p "$ROOT/logs"
  LOG="$ROOT/logs/build_desktop_$(date +%Y%m%d_%H%M%S).log"
  BUILD_LOG="$LOG" setsid nohup "$TOOLS/build_desktop.sh" "$@" </dev/null >/dev/null 2>&1 &
  echo "LOG=$LOG"
  echo "RC=$LOG.rc"
  exit 0
fi

CONF="${1:-Release}"
mkdir -p "$ROOT/logs"
LOG="${BUILD_LOG:-$ROOT/logs/build_desktop_$(date +%Y%m%d_%H%M%S).log}"
rm -f "$LOG.rc"
PROJ_WIN="$(wslpath -w "$ROOT/$CSPROJ")"
DIAG=true
[ "$CONF" = "Product" ] && DIAG=false
# 패키지 모드(PD_PKG=1, 계약 I3): 피드·복원 격리 속성과 출력 폴더 이름. 미설정이면 PKG_PROPS 비어 있고 BIN=bin(기존 그대로)
BIN=bin
PKG_PROPS=()
PKG_ERR=""
if [ "${PD_PKG:-}" = "1" ]; then
  FEED=feed; NUGET=product
  [ "$DIAG" = "true" ] && { FEED=feed-diag; NUGET=diag; }
  ROOT_WIN="$(wslpath -w "$ROOT")"
  case "${PD_FEED:-local}" in
    local)
      PKG_PROPS=(-p:XkxkUiUsePackages=true "-p:RestorePackagesPath=$ROOT_WIN\\bin_pkg\\nuget-$NUGET" "-p:RestoreSources=https://api.nuget.org/v3/index.json%3B$ROOT_WIN\\artifacts\\$FEED")
      # 순서 주의: 로컬 피드를 앞에 두면 dotnet.exe 가 뒤의 URL 을 상대 로컬 경로로 해석해 NU1301 로 실패한다(B17 W3 obuild-1 실측) — URL 을 앞에 둔다
      FEED_DESC="$ROOT_WIN\\artifacts\\$FEED" ;;
    server)
      # PD_FEED=server(UTODO-0084): 사내 피드(XKXK_FEED_*, 제품판만 게시)에서 복원. 자격증명이 든 임시 read 설정(http 면 그 소스만 allowInsecureConnections)을
      # RestoreConfigFile 로 넘기고 끝나면 지운다. 복원은 bin_pkg/nuget-server 격리(같은 판의 로컬 피드 사본과 섞이지 않게)
      FEED_CFG="$ROOT/bin_pkg/tmp_feedcfg/build_desktop_$$.config"
      trap 'rm -f "${FEED_CFG:-}"' EXIT
      python3 -B "$TOOLS/feed_config.py" nugetconfig --mode read --out "$FEED_CFG" >/dev/null || PKG_ERR=3
      PKG_PROPS=(-p:XkxkUiUsePackages=true "-p:RestorePackagesPath=$ROOT_WIN\\bin_pkg\\nuget-server" "-p:RestoreConfigFile=$(wslpath -w "$FEED_CFG")")
      FEED_DESC="server(사내 피드 ***)"
      # 사내 피드에는 제품판(PdDiagnostics=false)만 게시한다 — 진단판 빌드는 진단 전용 형식이 없어 CS0246 으로 깨지므로 미리 막는다(B24 실측)
      [ "$DIAG" = "true" ] && { PKG_ERR=2; FEED_DESC="server 피드는 제품판만 — 구성 Product 로 빌드한다(진단판 불가)"; } ;;
    *) PKG_ERR=2; FEED_DESC="알 수 없는 PD_FEED=${PD_FEED}(local|server)" ;;
  esac
  BIN=bin_pkg/bin
fi

{
  echo "# build_desktop start $(date '+%Y-%m-%d %H:%M:%S') conf=$CONF"
  [ "${PD_PKG:-}" = "1" ] && echo "# pkg=1 feed=$FEED_DESC"
  echo "# project=$PROJ_WIN"
} >"$LOG"
if [ -n "$PKG_ERR" ]; then # 서버 피드 설정 없음(3, WAIT_USER_ACTION) 또는 PD_FEED 값 오류(2) — 빌드하지 않는다
  echo "# PD_FEED 설정 오류 rc=$PKG_ERR (feed_config.py status 로 확인)" >>"$LOG"
  echo "$PKG_ERR" >"$LOG.rc"
  echo "LOG=$LOG rc=$PKG_ERR"
  exit "$PKG_ERR"
fi

LOCK_CONF="$CONF"
case "$CONF" in Work|Product|R2R) LOCK_CONF=Release ;; esac
pd_build_lock "$ROOT" "$LOCK_CONF" "$LOG"
cd "$ROOT" || exit 2
# shellcheck disable=SC2206
EXTRA=(-p:PdDiagnostics=$DIAG ${PKG_PROPS[@]+"${PKG_PROPS[@]}"} ${PD_EXTRA_PROPS:-})
echo "# props: ${EXTRA[*]}" >>"$LOG"
if [ "$CONF" = "Work" ] || [ "$CONF" = "Product" ]; then
  # 출력 폴더를 비운 뒤 빌드한다(이전 빌드가 남긴 위성 폴더·고아 파일이 판정에 섞이지 않게). win-x64 고정 = 다른 RID 네이티브 런타임(약 550MB) 복사 방지
  OUT_DIR="$ROOT/$PROJ_DIR/$BIN/${PD_OUT_NAME:-$CONF}"
  rm -rf "${OUT_DIR:?}"
  OUT_WIN="$(wslpath -w "$OUT_DIR/net11.0")"
  "$DOTNET" build "$PROJ_WIN" -c Release -r win-x64 --self-contained false -p:OutDir="$OUT_WIN\\" "${EXTRA[@]}" --no-incremental -nologo -v:minimal -clp:Summary >>"$LOG" 2>&1 9>&-
elif [ "$CONF" = "R2R" ]; then
  R2R_DIR="$ROOT/$PROJ_DIR/$BIN/${PD_OUT_NAME:-R2R}"
  rm -rf "${R2R_DIR:?}"
  OUT_WIN="$(wslpath -w "$R2R_DIR/net11.0")"
  "$DOTNET" publish "$PROJ_WIN" -c Release -r win-x64 --self-contained false -p:PublishReadyToRun=true "${EXTRA[@]}" -o "$OUT_WIN" -nologo -v:minimal -clp:Summary >>"$LOG" 2>&1 9>&-
else
  "$DOTNET" build "$PROJ_WIN" -c "$CONF" "${EXTRA[@]}" --no-incremental -nologo -v:minimal -clp:Summary >>"$LOG" 2>&1 9>&-
fi
rc=$?
if [ "$rc" -eq 0 ]; then
  case "$CONF" in
    Work|Product) CHK="$OUT_DIR/net11.0" ;;
    R2R) CHK="$R2R_DIR/net11.0" ;;
    *) CHK="$ROOT/$PROJ_DIR/$BIN/$CONF/net11.0" ;;
  esac
  pd_closure_check "$TOOLS" "$LOG" "$CHK" || { echo "# 어셈블리 폐포 누락" >>"$LOG"; rc=4; }
fi
echo "# build_desktop end $(date '+%Y-%m-%d %H:%M:%S') rc=$rc" >>"$LOG"
echo "$rc" >"$LOG.rc"
echo "LOG=$LOG rc=$rc"
exit "$rc"
