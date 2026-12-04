#!/bin/bash
# 별별UI 라이브러리 8개를 로컬 피드(제품 artifacts/feed·진단 artifacts/feed-diag)와 기준판(artifacts/baseline)으로 pack 하는 스크립트(B17 D2·D4, WSL 에서 실행)
# 사용: pack_local.sh [--bg] [--product|--diag|--both] [--baseline <커밋>] [--out <폴더, 기본 artifacts>] [--help]
#   --both(기본): pack_docs_stage.py 로 docs 단계 폴더를 만든 뒤 8개를 PdDiagnostics=false → <out>/feed, true → <out>/feed-diag 로 pack.
#                 vendor/feed/Avalonia.Browser.12.1.4-pd.1.nupkg 를 두 피드에 복사한다(피드 하나 + nuget.org 만으로 웹 복원).
#                 dotnet new 템플릿 패키지 xkxk.frameworks.ui.templates 도 pack 해 만든 피드마다 둔다(B21 A11, 기준판에는 없다).
#                 소스 생성기 패키지 xkxk.frameworks.ui.generators(B22, analyzers/dotnet/cs + build·buildTransitive props)도 만든 피드마다 둔다(기준판에는 없다).
#                 MCP 도구 패키지 xkxk.frameworks.ui.mcp(B24-3, dotnet tool xkxkui-mcp)도 만든 피드마다 둔다(기준판에는 없다).
#                 채널(B25 D-B25-2): 제품 피드(feed) pack 은 -p:PdChannel=prod, 진단 피드(feed-diag) pack 은 -p:PdChannel=dev 로 고정한다.
#                 생성기·MCP·템플릿은 첫 피드 채널로 한 번 만들고 나머지 피드에는 복사한다(--both 면 prod 산출물을 진단 피드에 복사).
#   --product / --diag: 한 피드만.
#   --baseline <커밋>: git archive <커밋> 영역 트리를 bin_pkg/baseline_tree_<시각>(git 제외, 끝나면 trap 으로 삭제)에 풀어 제품판 8개를 <out>/baseline 에 pack.
#                 변형 인자를 함께 주지 않으면 기준판만 만든다. 함께 주면 기준판 다음에 피드를 만든다.
#   --bg : 분리 실행(setsid nohup). 로그 경로와 rc 파일 경로를 출력하고 즉시 반환한다.
#   환경변수: PD_PACK_VERBOSITY(기본 minimal, 패키지 검증 확인은 normal), PD_EXTRA_PROPS="-p:이름=값 …"(pack 에 함께 넘김), PD_BUILD_LOCK_WAIT
# 직렬화: build_lock.sh 의 Release 잠금 안에서 pack 한다(src 의 obj/Release 를 시험대 빌드와 함께 쓰기 때문).
#   피드마다 src 8개의 bin/Release·obj/Release 를 비운 뒤 의존 순서대로 pack 한다(PdDiagnostics 가 다른 이전 빌드 산출물이 섞이지 않게).
# 결과: logs/pack_local_<시각>.log, 같은 이름 .rc. 머리 '# pack_local start … variant=… version=…', 끝 '# pack_local end rc=N'.
#   rc 0 성공 · 1 pack 실패 · 2 인자 오류 · 75 잠금 대기 초과
# 전역 NuGet 캐시에 0.1.0-alpha.* 를 넣지 않는다 — pack 은 출력 폴더에만 쓰고 소비 시험 restore 는 bin_pkg/nuget-* 격리 경로를 쓴다(I3).
set -u
TOOLS="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$TOOLS/.." && pwd)"
DOTNET="${DOTNET_EXE:-/mnt/c/Program Files/dotnet/dotnet.exe}"
# 의존 순서(data·fonts·ui → shell → views → 호스팅). 이름 = 폴더 = csproj = PackageId
LIBS="xkxk.frameworks.ui.data xkxk.frameworks.ui.fonts xkxk.frameworks.ui xkxk.frameworks.ui.shell xkxk.frameworks.ui.views xkxk.frameworks.ui.hosting.desktop xkxk.frameworks.ui.hosting.browser xkxk.frameworks.ui.hosting.android"
BROWSER_PKG="vendor/feed/Avalonia.Browser.12.1.4-pd.1.nupkg"
# dotnet new 템플릿 패키지(B21 A11) — 이름 = 폴더 = csproj = PackageId
TEMPLATE_ID="xkxk.frameworks.ui.templates"
TEMPLATE_DIR="templates/$TEMPLATE_ID"

# 소스 생성기 패키지(B22, a20 §5) — 이름 = 폴더 = csproj = PackageId. netstandard2.0 분석기라 8개 라이브러리 목록(LIBS)·기준판에는 넣지 않는다
GEN_ID="xkxk.frameworks.ui.generators"
# MCP 도구 패키지(B24-3, a21 §6) — dotnet tool(PackAsTool), 이름 = 폴더 = csproj = PackageId. 기준판에는 넣지 않는다
MCP_ID="xkxk.frameworks.ui.mcp"
MCP_DIR="mcp/$MCP_ID"

usage() { sed -n '3,19p' "$0" | sed 's/^# \{0,1\}//'; }
# 피드 폴더 이름 → 채널(제품 feed=prod, 진단 feed-diag=dev)
feed_channel() { if [ "$1" = "feed-diag" ]; then echo dev; else echo prod; fi; }

if [ "${1:-}" = "--bg" ]; then
  shift
  mkdir -p "$ROOT/logs"
  LOG="$ROOT/logs/pack_local_$(date +%Y%m%d_%H%M%S).log"
  BUILD_LOG="$LOG" setsid nohup "$TOOLS/pack_local.sh" "$@" </dev/null >/dev/null 2>&1 &
  echo "LOG=$LOG"
  echo "RC=$LOG.rc"
  exit 0
fi

VARIANT=""
BASELINE=""
OUT="artifacts"
while [ $# -gt 0 ]; do
  case "$1" in
    --product) VARIANT=product; shift ;;
    --diag) VARIANT=diag; shift ;;
    --both) VARIANT=both; shift ;;
    --baseline) [ $# -ge 2 ] && [ -n "$2" ] || { echo "--baseline 에 커밋이 필요하다" >&2; exit 2; }; BASELINE="$2"; shift 2 ;;
    --out) [ $# -ge 2 ] && [ -n "$2" ] || { echo "--out 에 폴더가 필요하다" >&2; exit 2; }; OUT="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "알 수 없는 인자: $1" >&2; usage >&2; exit 2 ;;
  esac
done
[ -z "$VARIANT" ] && [ -z "$BASELINE" ] && VARIANT=both
case "$OUT" in /*) OUT_ABS="$OUT" ;; *) OUT_ABS="$ROOT/$OUT" ;; esac

# 판 번호: src/Directory.Build.props 의 PackageVersion
pkg_version() { sed -n 's:.*<PackageVersion>\([^<]*\)</PackageVersion>.*:\1:p' "$1/src/Directory.Build.props" | head -1; }
VERSION="$(pkg_version "$ROOT")"

mkdir -p "$ROOT/logs"
LOG="${BUILD_LOG:-$ROOT/logs/pack_local_$(date +%Y%m%d_%H%M%S).log}"
rm -f "$LOG.rc"
{
  echo "# pack_local start $(date '+%Y-%m-%d %H:%M:%S') variant=${VARIANT:-none} baseline=${BASELINE:-none} version=$VERSION out=$OUT_ABS"
  echo "# root=$ROOT channel_product=prod channel_diag=dev extra=${PD_EXTRA_PROPS:-none}"
} >"$LOG"

finish() { # 끝 줄·rc 파일을 남기고 종료
  echo "# pack_local end $(date '+%Y-%m-%d %H:%M:%S') rc=$1" >>"$LOG"
  echo "$1" >"$LOG.rc"
  echo "LOG=$LOG rc=$1"
  exit "$1"
}

# Android SDK·JDK 경로(hosting.android pack) — build_android.sh 와 같은 규칙: 비어 있을 때만 사용자 프로필 pd-android 후보를 쓴다
if [ -z "${PD_ANDROID_SDK:-}" ] || [ -z "${PD_JAVA_SDK:-}" ]; then
  UPROF="$(cmd.exe /c "echo %USERPROFILE%" 2>/dev/null </dev/null | tr -d '\r')"
  UPROF_WSL="$(wslpath -u "$UPROF" 2>/dev/null)"
  if [ -z "${PD_ANDROID_SDK:-}" ] && [ -n "$UPROF_WSL" ] && [ -d "$UPROF_WSL/pd-android/sdk" ]; then PD_ANDROID_SDK="$UPROF\\pd-android\\sdk"; fi
  if [ -z "${PD_JAVA_SDK:-}" ] && [ -n "$UPROF_WSL" ] && [ -d "$UPROF_WSL/pd-android/jdk" ]; then PD_JAVA_SDK="$UPROF\\pd-android\\jdk"; fi
fi
export PD_ANDROID_SDK="${PD_ANDROID_SDK:-}" PD_JAVA_SDK="${PD_JAVA_SDK:-}"
export WSLENV="${WSLENV:+$WSLENV:}PD_ANDROID_SDK:PD_JAVA_SDK"

# shellcheck source=build_lock.sh
. "$TOOLS/build_lock.sh"
pd_build_lock "$ROOT" Release "$LOG"

TREE=""
# 임시 트리 삭제 — Windows 쪽 핸들이 늦게 풀려 일부만 지워질 수 있어(W3 실측: 빈 폴더 골격 잔존) 최대 6회 재시도, 끝내 남으면 로그에 남긴다
rm_tree() {
  local t="$1" i
  for i in 1 2 3 4 5 6; do
    rm -rf "${t:?}" 2>/dev/null
    [ -e "$t" ] || return 0
    sleep 2
  done
  echo "# 임시 트리 삭제 실패(남음): $t" >>"$LOG"
  return 1
}
cleanup() { [ -n "$TREE" ] && [ -d "$TREE" ] && rm_tree "$TREE"; }
trap cleanup EXIT

# pack_tree <트리 영역 루트> <PdDiagnostics> <출력 폴더> [추가 인자…] → 8개 pack, 실패 시 rc 1
pack_tree() {
  local tree="$1" diag="$2" dest="$3" lib proj out_win rc
  shift 3
  mkdir -p "$dest"
  out_win="$(wslpath -w "$dest")"
  # 같은 판을 다시 pack 할 때 낡은 우리 패키지가 남지 않게 지운다(Avalonia.Browser 등 다른 패키지는 두고 다시 복사)
  rm -f "$dest"/xkxk.frameworks.ui*.nupkg "$dest"/xkxk.frameworks.ui*.snupkg
  for lib in $LIBS; do rm -rf "${tree:?}/src/$lib/bin/Release" "${tree:?}/src/$lib/obj/Release"; done
  echo "# pack PdDiagnostics=$diag → $dest" >>"$LOG"
  for lib in $LIBS; do
    proj="$tree/src/$lib/$lib.csproj"
    [ -f "$proj" ] || { echo "# csproj 없음: $proj" >>"$LOG"; return 1; }
    echo "# pack $lib" >>"$LOG"
    # shellcheck disable=SC2086
    "$DOTNET" pack "$(wslpath -w "$proj")" -c Release -p:PdDiagnostics="$diag" "$@" ${PD_EXTRA_PROPS:-} -o "$out_win" \
      -nologo -v:"${PD_PACK_VERBOSITY:-minimal}" -clp:Summary >>"$LOG" 2>&1 9>&-
    rc=$?
    if [ "$rc" -ne 0 ]; then echo "# pack 실패 $lib rc=$rc" >>"$LOG"; return 1; fi
  done
  ls -1 "$dest" >>"$LOG"
  return 0
}

# pack_template <출력 폴더> → dotnet new 템플릿 패키지(templates/xkxk.frameworks.ui.templates, B21 A11) pack, 실패 시 rc 1
#   판은 템플릿 csproj 가 src/Directory.Build.props 의 PackageVersion 을 직접 읽는다. 진단 구분이 없어 한 번만 만들고 진단 피드에는 복사한다.
#   pack_tree 의 rm 이 xkxk.frameworks.ui*.nupkg 를 지우므로 pack_tree 뒤에 부른다.
pack_template() { # <출력 폴더> <채널>
  local dest="$1" chan="$2" tproj="$ROOT/$TEMPLATE_DIR/$TEMPLATE_ID.csproj" rc
  [ -f "$tproj" ] || { echo "# 템플릿 csproj 없음: $tproj" >>"$LOG"; return 1; }
  rm -rf "${ROOT:?}/$TEMPLATE_DIR/bin/Release" "${ROOT:?}/$TEMPLATE_DIR/obj"
  echo "# pack $TEMPLATE_ID PdChannel=$chan → $dest" >>"$LOG"
  "$DOTNET" pack "$(wslpath -w "$tproj")" -c Release -p:PdChannel="$chan" -o "$(wslpath -w "$dest")" \
    -nologo -v:"${PD_PACK_VERBOSITY:-minimal}" -clp:Summary >>"$LOG" 2>&1 9>&-
  rc=$?
  if [ "$rc" -ne 0 ]; then echo "# pack 실패 $TEMPLATE_ID rc=$rc" >>"$LOG"; return 1; fi
  [ -f "$dest/$TEMPLATE_ID.$VERSION.nupkg" ] || { echo "# 템플릿 판 불일치: $TEMPLATE_ID.$VERSION.nupkg 없음" >>"$LOG"; return 1; }
  return 0
}

# pack_generator <출력 폴더> → 소스 생성기 패키지 pack, 실패 시 rc 1
#   생성기는 진단 구분이 없어 한 번만 만들고 진단 피드에는 복사한다. pack_tree 의 rm 때문에 pack_tree 뒤에 부른다.
pack_generator() { # <출력 폴더> <채널>
  local dest="$1" chan="$2" gdir="$ROOT/src/$GEN_ID" rc
  [ -f "$gdir/$GEN_ID.csproj" ] || { echo "# 생성기 csproj 없음: $gdir/$GEN_ID.csproj" >>"$LOG"; return 1; }
  rm -rf "${gdir:?}/bin/Release" "${gdir:?}/obj/Release"
  echo "# pack $GEN_ID PdChannel=$chan → $dest" >>"$LOG"
  # shellcheck disable=SC2086
  "$DOTNET" pack "$(wslpath -w "$gdir/$GEN_ID.csproj")" -c Release -p:PdChannel="$chan" ${PD_EXTRA_PROPS:-} -o "$(wslpath -w "$dest")" \
    -nologo -v:"${PD_PACK_VERBOSITY:-minimal}" -clp:Summary >>"$LOG" 2>&1 9>&-
  rc=$?
  if [ "$rc" -ne 0 ]; then echo "# pack 실패 $GEN_ID rc=$rc" >>"$LOG"; return 1; fi
  [ -f "$dest/$GEN_ID.$VERSION.nupkg" ] || { echo "# 생성기 판 불일치: $GEN_ID.$VERSION.nupkg 없음" >>"$LOG"; return 1; }
  return 0
}

# pack_mcp <출력 폴더> → MCP 도구 패키지(dotnet tool, B24-3 a21 §6) pack, 실패 시 rc 1
#   판은 MCP csproj 가 src/Directory.Build.props 의 PackageVersion 을 직접 읽는다. 생성기를 프로젝트 참조로 함께 담는다.
#   pack_tree 의 rm 이 xkxk.frameworks.ui*.nupkg 를 지우므로 pack_tree 뒤에 부른다.
pack_mcp() { # <출력 폴더> <채널>
  local dest="$1" chan="$2" mdir="$ROOT/$MCP_DIR" rc
  [ -f "$mdir/$MCP_ID.csproj" ] || { echo "# MCP csproj 없음: $mdir/$MCP_ID.csproj" >>"$LOG"; return 1; }
  rm -rf "${mdir:?}/bin/Release" "${mdir:?}/obj/Release"
  echo "# pack $MCP_ID PdChannel=$chan → $dest" >>"$LOG"
  # shellcheck disable=SC2086
  "$DOTNET" pack "$(wslpath -w "$mdir/$MCP_ID.csproj")" -c Release -p:PdChannel="$chan" ${PD_EXTRA_PROPS:-} -o "$(wslpath -w "$dest")" \
    -nologo -v:"${PD_PACK_VERBOSITY:-minimal}" -clp:Summary >>"$LOG" 2>&1 9>&-
  rc=$?
  if [ "$rc" -ne 0 ]; then echo "# pack 실패 $MCP_ID rc=$rc" >>"$LOG"; return 1; fi
  [ -f "$dest/$MCP_ID.$VERSION.nupkg" ] || { echo "# MCP 판 불일치: $MCP_ID.$VERSION.nupkg 없음" >>"$LOG"; return 1; }
  return 0
}

cd "$ROOT" || finish 2

if [ -n "$BASELINE" ]; then
  REPO="$(git -C "$ROOT" rev-parse --show-toplevel 2>/dev/null)"
  PREFIX="$(git -C "$ROOT" rev-parse --show-prefix 2>/dev/null)"
  PREFIX="${PREFIX%/}"
  if [ -z "$REPO" ] || [ -z "$PREFIX" ] || ! git -C "$REPO" cat-file -e "$BASELINE^{commit}" 2>/dev/null; then
    echo "# 기준판 커밋을 찾지 못함: $BASELINE" >>"$LOG"; finish 2
  fi
  TREE_TOP="$ROOT/bin_pkg/baseline_tree_$(date +%Y%m%d_%H%M%S)"
  mkdir -p "$TREE_TOP"
  TREE="$TREE_TOP"
  # 영역 폴더만 풀어 내고 <TREE>/<영역 상대경로> 를 트리 영역 루트로 쓴다(영역 props 의 상위 폴더 Import 가 같은 구조에서 풀린다)
  if ! git -C "$REPO" archive --format=tar "$BASELINE" "$PREFIX" | tar -x -C "$TREE_TOP"; then
    echo "# git archive 실패: $BASELINE $PREFIX" >>"$LOG"; finish 1
  fi
  BTREE="$TREE_TOP/$PREFIX"
  BVER="$(pkg_version "$BTREE")"
  echo "# baseline commit=$BASELINE version=$BVER tree=$BTREE" >>"$LOG"
  rm -f "$OUT_ABS/baseline"/*.nupkg "$OUT_ABS/baseline"/*.snupkg
  # 임시 트리는 곧 지우므로 빌드 노드·컴파일 서버가 그 안의 폴더 핸들을 물고 남지 않게 한다
  pack_tree "$BTREE" false "$OUT_ABS/baseline" -nodeReuse:false -p:UseSharedCompilation=false || finish 1
  rm_tree "$TREE" && TREE=""
fi

if [ -n "$VARIANT" ]; then
  echo "# docs 단계(pack_docs_stage.py)" >>"$LOG"
  python3 -B "$TOOLS/pack_docs_stage.py" >>"$LOG" 2>&1 || { echo "# docs 단계 실패" >>"$LOG"; finish 1; }
  [ -f "$ROOT/$BROWSER_PKG" ] || { echo "# 웹 패치판 없음: $BROWSER_PKG" >>"$LOG"; finish 1; }
  if [ "$VARIANT" = "product" ] || [ "$VARIANT" = "both" ]; then
    pack_tree "$ROOT" false "$OUT_ABS/feed" -p:PdChannel="$(feed_channel feed)" || finish 1
    cp -f "$ROOT/$BROWSER_PKG" "$OUT_ABS/feed/"
  fi
  if [ "$VARIANT" = "diag" ] || [ "$VARIANT" = "both" ]; then
    pack_tree "$ROOT" true "$OUT_ABS/feed-diag" -p:PdChannel="$(feed_channel feed-diag)" || finish 1
    cp -f "$ROOT/$BROWSER_PKG" "$OUT_ABS/feed-diag/"
  fi
  # 템플릿 패키지: 만든 피드 중 첫 피드에 pack 하고 나머지 피드에는 복사한다
  if [ "$VARIANT" = "diag" ]; then TFEEDS="feed-diag"; elif [ "$VARIANT" = "product" ]; then TFEEDS="feed"; else TFEEDS="feed feed-diag"; fi
  TFIRST=""
  for tf in $TFEEDS; do
    if [ -z "$TFIRST" ]; then pack_template "$OUT_ABS/$tf" "$(feed_channel "$tf")" || finish 1; TFIRST="$tf"
    else cp -f "$OUT_ABS/$TFIRST/$TEMPLATE_ID.$VERSION.nupkg" "$OUT_ABS/$tf/"; fi
  done
  ls -1 "$OUT_ABS/$TFIRST" | grep -F "$TEMPLATE_ID" >>"$LOG"
  # 소스 생성기 패키지: 템플릿과 같은 방식(첫 피드에 pack, 나머지는 복사)
  pack_generator "$OUT_ABS/$TFIRST" "$(feed_channel "$TFIRST")" || finish 1
  for tf in $TFEEDS; do
    [ "$tf" = "$TFIRST" ] || cp -f "$OUT_ABS/$TFIRST/$GEN_ID.$VERSION.nupkg" "$OUT_ABS/$tf/"
  done
  ls -1 "$OUT_ABS/$TFIRST" | grep -F "$GEN_ID" >>"$LOG"
  # MCP 도구 패키지(dotnet tool): 같은 방식(첫 피드에 pack, 나머지는 복사)
  pack_mcp "$OUT_ABS/$TFIRST" "$(feed_channel "$TFIRST")" || finish 1
  for tf in $TFEEDS; do
    [ "$tf" = "$TFIRST" ] || cp -f "$OUT_ABS/$TFIRST/$MCP_ID.$VERSION.nupkg" "$OUT_ABS/$tf/"
  done
  ls -1 "$OUT_ABS/$TFIRST" | grep -F "$MCP_ID" >>"$LOG"
  # 마지막 pack 의 PdDiagnostics 산출물이 src obj/Release 에 남는다 — 시험대 빌드 스크립트는 --no-incremental 이라 영향이 없다
fi
finish 0
