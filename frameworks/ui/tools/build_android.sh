#!/bin/bash
# 안드로이드 실행 프로젝트를 Windows dotnet.exe 로 비증분 빌드하는 스크립트 (WSL 에서 실행)
# 사용: build_android.sh [--bg] [Debug|Release] [PdDiagnostics=true|false]
#   두 번째 인자 PdDiagnostics 기본 true(시험 빌드). false 면 제품 확인용 진단 제거 빌드.
#   환경변수: PD_EXTRA_PROPS="-p:이름=값 …"(예: -p:PdChannel=prod), PD_BUILD_LOCK_WAIT=<초>
#   --bg : 분리 실행(setsid nohup). 로그 경로와 rc 파일 경로를 출력하고 즉시 반환한다.
#   PD_PKG=1: 패키지 모드(B17 D10) — 로컬 피드(진단 artifacts/feed-diag·PdDiagnostics=false 면 feed) 패키지 참조(-p:XkxkUiUsePackages=true),
#             복원 bin_pkg/nuget-<product|diag> 격리, APK 는 bin_pkg/bin. 로그 머리 '# pkg=1 feed=…'. 미설정이면 기존 동작 그대로
#   PD_FEED=local|server(PD_PKG=1 일 때만, 기본 local, UTODO-0084): server 는 사내 피드(feed_config.py 읽기 설정)에서 복원, nuget-server 격리, 설정 없음 rc 3·값 오류 rc 2
# 직렬화: 같은 Configuration 빌드는 build_lock.sh 의 flock 으로 순서를 기다린다(데스크톱·브라우저와 obj 공유).
# 끝에서 check_assembly_closure.py 로 APK 안 프레임워크 어셈블리 참조 폐포를 검사한다(누락이면 rc=4).
# 결과: logs/build_android_<시각>.log, 같은 이름 .rc. 마지막 줄 APK=...
set -u
TOOLS="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$TOOLS/.." && pwd)"
# 정체성·경로 값은 단일 출처(host_identity.json)에서 조회한다. 실패하면 오류 종료한다.
hid() { local v; v="$(python3 -B "$TOOLS/host_identity.py" get "$1" 2>/dev/null)" && [ -n "$v" ] || { echo "host_identity 조회 실패: $1" >&2; return 70; }; printf '%s' "$v"; }
ANDROID_CSPROJ="$(hid android.csproj)" || exit 70
ANDROID_DIR="$(hid android.project_dir)" || exit 70
ANDROID_APK_NAME="$(hid android.apk_name)" || exit 70
DOTNET="${DOTNET_EXE:-/mnt/c/Program Files/dotnet/dotnet.exe}"
# shellcheck source=build_lock.sh
. "$TOOLS/build_lock.sh"

if [ "${1:-}" = "--bg" ]; then
  shift
  mkdir -p "$ROOT/logs"
  LOG="$ROOT/logs/build_android_$(date +%Y%m%d_%H%M%S).log"
  BUILD_LOG="$LOG" setsid nohup "$TOOLS/build_android.sh" "$@" </dev/null >/dev/null 2>&1 &
  echo "LOG=$LOG"
  echo "RC=$LOG.rc"
  exit 0
fi

CONF="${1:-Debug}"
DIAG="${2:-true}"
DIAG="${DIAG#PdDiagnostics=}"
case "$CONF" in Debug|Release) ;; *) echo "구성은 Debug|Release 만 받는다: $CONF" >&2; exit 64 ;; esac
case "$DIAG" in true|false) ;; *) echo "PdDiagnostics 는 true|false: $DIAG" >&2; exit 64 ;; esac
mkdir -p "$ROOT/logs"
# Android SDK·JDK 경로: 환경변수 PD_ANDROID_SDK·PD_JAVA_SDK(Windows 경로)가 비어 있을 때만 사용자 프로필의 pd-android\{sdk,jdk} 후보를 존재 확인 뒤 쓴다.
# csproj 가 이 환경변수를 읽는다(WSLENV 로 Windows dotnet.exe 에 전달). 후보가 없으면 csproj 기본값·워크로드 기본 탐색에 맡긴다.
if [ -z "${PD_ANDROID_SDK:-}" ] || [ -z "${PD_JAVA_SDK:-}" ]; then
  UPROF="$(cmd.exe /c "echo %USERPROFILE%" 2>/dev/null </dev/null | tr -d '\r')"
  UPROF_WSL="$(wslpath -u "$UPROF" 2>/dev/null)"
  if [ -z "${PD_ANDROID_SDK:-}" ] && [ -n "$UPROF_WSL" ] && [ -d "$UPROF_WSL/pd-android/sdk" ]; then PD_ANDROID_SDK="$UPROF\\pd-android\\sdk"; fi
  if [ -z "${PD_JAVA_SDK:-}" ] && [ -n "$UPROF_WSL" ] && [ -d "$UPROF_WSL/pd-android/jdk" ]; then PD_JAVA_SDK="$UPROF\\pd-android\\jdk"; fi
fi
export PD_ANDROID_SDK PD_JAVA_SDK
export WSLENV="${WSLENV:+$WSLENV:}PD_ANDROID_SDK:PD_JAVA_SDK"
LOG="${BUILD_LOG:-$ROOT/logs/build_android_$(date +%Y%m%d_%H%M%S).log}"
rm -f "$LOG.rc"
PROJ_WIN="$(wslpath -w "$ROOT/$ANDROID_CSPROJ")"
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
      FEED_CFG="$ROOT/bin_pkg/tmp_feedcfg/build_android_$$.config"
      trap 'rm -f "${FEED_CFG:-}"' EXIT
      python3 -B "$TOOLS/feed_config.py" nugetconfig --mode read --out "$FEED_CFG" >/dev/null || PKG_ERR=3
      PKG_PROPS=(-p:XkxkUiUsePackages=true "-p:RestorePackagesPath=$ROOT_WIN\\bin_pkg\\nuget-server" "-p:RestoreConfigFile=$(wslpath -w "$FEED_CFG")")
      FEED_DESC="server(사내 피드 ***)"
      # 사내 피드에는 제품판만 게시한다 — 진단판은 진단 전용 형식이 없어 깨지므로 미리 막는다(B24 실측)
      [ "$DIAG" = "true" ] && { PKG_ERR=2; FEED_DESC="server 피드는 제품판만 — 두 번째 인자 false 로 빌드한다(진단판 불가)"; } ;;
    *) PKG_ERR=2; FEED_DESC="알 수 없는 PD_FEED=${PD_FEED}(local|server)" ;;
  esac
  BIN=bin_pkg/bin
fi
APK="$ROOT/$ANDROID_DIR/$BIN/$CONF/net11.0-android/$ANDROID_APK_NAME"

{
  echo "# build_android start $(date '+%Y-%m-%d %H:%M:%S') conf=$CONF PdDiagnostics=$DIAG"
  [ "${PD_PKG:-}" = "1" ] && echo "# pkg=1 feed=$FEED_DESC"
  echo "# project=$PROJ_WIN"
} >"$LOG"
if [ -n "$PKG_ERR" ]; then # 서버 피드 설정 없음(3) 또는 PD_FEED 값 오류(2) — 빌드하지 않는다
  echo "# PD_FEED 설정 오류 rc=$PKG_ERR (feed_config.py status 로 확인)" >>"$LOG"
  echo "$PKG_ERR" >"$LOG.rc"
  echo "LOG=$LOG rc=$PKG_ERR"
  exit "$PKG_ERR"
fi

pd_build_lock "$ROOT" "$CONF" "$LOG"
cd "$ROOT" || exit 2
# shellcheck disable=SC2206
EXTRA=(-p:PdDiagnostics=$DIAG ${PKG_PROPS[@]+"${PKG_PROPS[@]}"} ${PD_EXTRA_PROPS:-})
echo "# props: ${EXTRA[*]}" >>"$LOG"
rm -f "$APK" # 이전 판본 APK 가 실패한 빌드의 산출물로 오인되지 않게 지운다
"$DOTNET" build "$PROJ_WIN" -c "$CONF" -f net11.0-android "${EXTRA[@]}" --no-incremental -nologo -v:minimal -clp:Summary >>"$LOG" 2>&1 9>&-
rc=$?
if [ "$rc" -eq 0 ] && [ ! -f "$APK" ]; then
  echo "# APK 누락: $APK" >>"$LOG"
  rc=3
fi
if [ "$rc" -eq 0 ]; then
  pd_closure_check "$TOOLS" "$LOG" "$APK" || { echo "# 어셈블리 폐포 누락" >>"$LOG"; rc=4; }
fi
echo "# build_android end $(date '+%Y-%m-%d %H:%M:%S') rc=$rc" >>"$LOG"
echo "APK=$APK" >>"$LOG"
echo "$rc" >"$LOG.rc"
echo "LOG=$LOG rc=$rc"
exit "$rc"
