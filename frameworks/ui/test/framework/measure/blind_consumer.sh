#!/bin/bash
# 별별UI 블라인드 소비 시험(B24-4) — 저장소 밖 빈 폴더에서 사내 피드 패키지만으로 템플릿 설치→새 앱 생성→restore→build 가 되는지 재현하고 결과 JSON 을 남긴다
# 사용: blind_consumer.sh [--out <json>] [--work-root <폴더>] [--keep] [--bg] [--help] [--self-test]
#   목적   : 별별UI 를 처음 쓰는 다른 제품 개발자의 눈으로 docs/07·README 절차의 기계적 단계를 재현한다(문서·MCP 보강 뒤 재시험용).
#   단계   : ws(빈 폴더 만들기) → outside(저장소 밖 판정: git rev-parse 실패여야 PASS) → upward(위쪽 설정 파일 0 확인)
#            → config(feed_config.py nugetconfig --mode read 로 소비자 nuget.config) → install(dotnet new install <템플릿>@<판> --force)
#            → create(dotnet new xkxkui) → restore(격리 NUGET_PACKAGES) → build(Release) → uninstall(이 시험이 설치한 템플릿만 제거) → clean
#   결과   : 기본 logs/b24/blind_consumer.json {version,feed,outside_repo,upward_configs,steps:[{name,rc,sec}],packages,elapsed_sec,rc}
#   인자   : --out 결과 JSON 경로 / --work-root 빈 폴더를 만들 상위 폴더(기본 Windows %TEMP%, 저장소 밖이어야 한다) / --keep 끝에 폴더를 지우지 않는다
#            --bg 분리 실행(setsid nohup, 진행 로그·결과 경로를 출력하고 반환) / --self-test 인자·경로 판정만(빌드·설치 없음)
#   안전   : Windows dotnet.exe 만 쓴다. 전역 NuGet 캐시에 별별UI 패키지를 남기지 않는다(NUGET_PACKAGES 격리). 템플릿이 이미 설치돼 있으면 rc 3 으로 멈춘다(사용자 설치를 건드리지 않는다).
#            토큰 값은 출력·기록하지 않는다(임시 nuget.config 는 작업 폴더 안에만 있고 끝에 지운다). 빌드는 build_lock(Release) 로 직렬화한다.
# 종료코드: 0 전부 PASS, 1 단계 실패, 2 인자·환경 오류, 3 WAIT_USER_ACTION(피드 설정 없음) 또는 사용자 템플릿 선설치
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
TOOLS="$ROOT/tools"
DOTNET="${DOTNET_EXE:-/mnt/c/Program Files/dotnet/dotnet.exe}"
OUT="$ROOT/logs/b24/blind_consumer.json"
WORK_ROOT="" KEEP=0 BG=0 SELF=0

usage() { sed -n '3,13p' "$0" | sed 's/^# \{0,1\}//'; }

# 인자 해석(--self-test 도 같은 함수를 쓴다). 실패하면 rc 2
parse_args() {
  while [ $# -gt 0 ]; do
    case "$1" in
      --out) [ $# -ge 2 ] && [ -n "$2" ] || { echo "--out 값이 없습니다" >&2; return 2; }; OUT="$2"; shift 2 ;;
      --work-root) [ $# -ge 2 ] && [ -n "$2" ] || { echo "--work-root 값이 없습니다" >&2; return 2; }; WORK_ROOT="$2"; shift 2 ;;
      --keep) KEEP=1; shift ;;
      --bg) BG=1; shift ;;
      --self-test) SELF=1; shift ;;
      -h|--help) usage; exit 0 ;;
      *) echo "알 수 없는 인자: $1" >&2; usage >&2; return 2 ;;
    esac
  done
  case "$OUT" in /*) ;; *) OUT="$ROOT/$OUT" ;; esac   # 상대경로는 영역 루트 기준 절대경로로(--bg 로 cd 가 바뀌어도 같은 곳)
  return 0
}

# 저장소 안인지 판정: git 작업 트리면 0(안), 아니면 1(밖)
inside_repo() { git -C "$1" rev-parse --is-inside-work-tree >/dev/null 2>&1 && return 0; return 1; }

# 위쪽(루트까지) 폴더의 NuGet·MSBuild 설정 파일 개수. 시작 폴더 자신은 세지 않는다
count_upward_configs() {
  local d n=0 f
  d="$(dirname "$1")"
  while :; do
    for f in nuget.config NuGet.Config NuGet.config Directory.Build.props Directory.Build.targets Directory.Packages.props global.json; do
      [ -e "$d/$f" ] && { n=$((n+1)); echo "  위쪽 설정 발견: $d/$f" >&2; }
    done
    [ "$d" = "/" ] && break
    d="$(dirname "$d")"
  done
  echo "$n"
}

# Windows %TEMP% 를 WSL 경로로(실패하면 빈 값)
win_temp() { local t; t="$(cmd.exe /c "echo %TEMP%" 2>/dev/null | tr -d '\r')"; [ -n "$t" ] && wslpath -u "$t" 2>/dev/null; }

# 단계 결과를 TSV 에 쌓고 결과 JSON 을 쓴다(python3 -I 로 인용 문제 없이 만든다)
write_json() {
  python3 -I - "$TSV" "$OUT" "$VER" "$OUTSIDE" "$UPWARD" "$PKGS" "$T0" "$FINAL_RC" "${GITRC:--1}" <<'PY'
import json, sys, time, os
tsv, out, ver, outside, upward, pkgs, t0, rc, gitrc = sys.argv[1:10]
steps = []
for line in open(tsv, encoding="utf-8"):
    n, r, s = line.rstrip("\n").split("\t")
    steps.append({"name": n, "rc": int(r), "sec": int(s)})
res = {"version": ver, "feed": "server", "outside_repo": outside == "1", "outside_evidence": "git rev-parse --is-inside-work-tree rc=" + gitrc + " (0 이면 저장소 안, 그 밖 값이면 밖)", "upward_configs": int(upward),
       "steps": steps, "packages": [p for p in pkgs.split(",") if p],
       "elapsed_sec": int(time.time()) - int(t0), "rc": int(rc),
       "finished": time.strftime("%Y-%m-%d %H:%M:%S")}
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=2) + "\n")
PY
}

self_test() {
  local fail=0 t w
  chk() { if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1 (기대 $3, 실제 $2)"; fail=$((fail+1)); fi; }
  ( parse_args --bogus >/dev/null 2>&1 ); chk "알 수 없는 인자 → rc 2" "$?" 2
  ( parse_args --out >/dev/null 2>&1 ); chk "--out 값 없음 → rc 2" "$?" 2
  parse_args --out /x/y.json --keep --work-root /w; chk "인자 해석 OUT" "$OUT" /x/y.json; chk "인자 해석 KEEP" "$KEEP" 1
  parse_args --out logs/b24/rel.json; chk "상대 --out → 영역 루트 기준 절대경로" "$OUT" "$ROOT/logs/b24/rel.json"
  inside_repo "$ROOT"; chk "저장소 안 판정(ROOT)" "$?" 0
  t="$(mktemp -d /tmp/blind_st_XXXXXX)"; trap 'rm -rf "$t"' RETURN
  inside_repo "$t"; chk "저장소 밖 판정(mktemp)" "$?" 1
  mkdir -p "$t/a/b/c"; : > "$t/a/nuget.config"; : > "$t/Directory.Build.props"
  chk "위쪽 설정 2개 세기" "$(count_upward_configs "$t/a/b/c" 2>/dev/null)" 2
  w="$(win_temp)"; [ -n "$w" ] && [ -d "$w" ] && chk "Windows TEMP 해석" ok ok || chk "Windows TEMP 해석" fail ok
  [ -f "$DOTNET" ] && chk "dotnet.exe 존재" ok ok || chk "dotnet.exe 존재" fail ok
  [ -f "$TOOLS/feed_config.py" ] && chk "feed_config.py 존재" ok ok || chk "feed_config.py 존재" fail ok
  python3 -B "$HERE/blind_consumer_extend.py" --self-test >/dev/null 2>&1; chk "extend 보조(메뉴·명령·창 추가) self-test" "$?" 0
  grep -q '^step extend extend_build' "$0"; chk "extend 단계가 build 뒤에 있음" "$?" 0
  [ -n "$(sed -n 's:.*<PackageVersion>\([^<]*\)</PackageVersion>.*:\1:p' "$ROOT/src/Directory.Build.props" | head -1)" ] && chk "PackageVersion 읽기" ok ok || chk "PackageVersion 읽기" fail ok
  TSV="$t/steps.tsv"; printf 'ws\t0\t1\nbuild\t0\t5\n' > "$TSV"; VER=1.0.0; OUTSIDE=1; UPWARD=0; PKGS="a@1"; T0=$(date +%s); FINAL_RC=0; OUT="$t/r.json"
  write_json; chk "결과 JSON 쓰기" "$(python3 -I -c "import json,sys;d=json.load(open(sys.argv[1]));print(len(d['steps']),d['outside_repo'])" "$OUT")" "2 True"
  echo "SELFTEST failed=$fail"; return $((fail>0))
}

parse_args "$@" || exit 2
if [ "$SELF" = 1 ]; then self_test; exit $?; fi
if [ "$BG" = 1 ]; then
  ARGS=(); for a in "$@"; do [ "$a" = "--bg" ] || ARGS+=("$a"); done
  mkdir -p "$(dirname "$OUT")"; LOGF="${OUT%.json}.log"
  setsid nohup bash "$0" "${ARGS[@]}" </dev/null >"$LOGF" 2>&1 &
  echo "LOG=$LOGF"; echo "RESULT=$OUT"; exit 0
fi

[ -f "$DOTNET" ] || { echo "dotnet.exe 없음: $DOTNET" >&2; exit 2; }
VER="$(sed -n 's:.*<PackageVersion>\([^<]*\)</PackageVersion>.*:\1:p' "$ROOT/src/Directory.Build.props" | head -1)"
[ -n "$VER" ] || { echo "PackageVersion 을 읽지 못했다" >&2; exit 2; }
[ -n "$WORK_ROOT" ] || WORK_ROOT="$(win_temp)"
[ -n "$WORK_ROOT" ] && [ -d "$WORK_ROOT" ] || { echo "작업 상위 폴더를 정하지 못했다(--work-root)" >&2; exit 2; }
if inside_repo "$WORK_ROOT"; then echo "작업 상위 폴더가 저장소 안이다: $WORK_ROOT" >&2; exit 2; fi

T0=$(date +%s); TSV="$(mktemp /tmp/blind_steps_XXXXXX)"; OUTSIDE=0; UPWARD=-1; PKGS=""; FINAL_RC=1; INSTALLED=0
W="$WORK_ROOT/xkxkui_blind_$(date +%Y%m%d_%H%M%S)_$$"
WW=""; LOCKLOG="$ROOT/logs/b24/blind_consumer_lock.log"
export WSLENV=NUGET_PACKAGES/p:AVALONIA_TELEMETRY_OPTOUT; export AVALONIA_TELEMETRY_OPTOUT=1   # Avalonia 빌드 수집 프로세스가 패키지 폴더 dll 을 잠가 삭제를 막는 것을 줄인다
exec 4>&1   # step 의 진행 줄은 단계 명령의 리다이렉트와 무관하게 원래 stdout 으로 낸다
step() { # step <이름> <명령...> — rc·경과 초를 TSV 에 남긴다
  local n="$1" s e rc; shift; s=$(date +%s); "$@"; rc=$?; e=$(date +%s)
  printf '%s\t%s\t%s\n' "$n" "$rc" "$((e-s))" >>"$TSV"; echo "== $n rc=$rc" >&4; return $rc
}
clean() {
  if [ "$INSTALLED" = 1 ]; then step uninstall "$DOTNET" new uninstall xkxk.frameworks.ui.templates >/dev/null 2>&1; fi
  "$DOTNET" build-server shutdown >/dev/null 2>&1 9>&-
  [ -n "$W" ] && [ -f "$W/nuget.config" ] && rm -f "$W/nuget.config"   # 자격증명이 든 임시 설정
  if [ "$KEEP" = 0 ] && [ -d "$W" ]; then
    for i in 1 2 3 4 5 6; do rm -rf "$W" 2>/dev/null; [ -d "$W" ] && sleep 5; [ -d "$W" ] || break; "$DOTNET" build-server shutdown >/dev/null 2>&1 9>&-; done   # 잠금은 몇 초 뒤 풀린다(실측)
    [ -d "$W" ] && echo "# 작업 폴더 삭제 실패: $W" >&2
  fi
  write_json; rm -f "$TSV"
}
trap clean EXIT

fail() { FINAL_RC="${2:-1}"; echo "중단: $1" >&2; exit "$FINAL_RC"; }

step ws mkdir -p "$W" || fail "작업 폴더 생성" 1
WW="$(wslpath -w "$W")"
git -C "$W" rev-parse --is-inside-work-tree >/dev/null 2>&1; GITRC=$?
if [ "$GITRC" = 0 ]; then OUTSIDE=0; step outside false; fail "작업 폴더가 저장소 안" 1; else OUTSIDE=1; step outside true; fi
UPWARD="$(count_upward_configs "$W")"
step upward test "$UPWARD" = 0 || fail "위쪽 설정 파일 $UPWARD 개" 1

step config python3 -B "$TOOLS/feed_config.py" nugetconfig --mode read --out "$W/nuget.config" >/dev/null; n=$?
if [ "$n" != 0 ]; then FINAL_RC=3; [ "$n" = 3 ] && echo "WAIT_USER_ACTION 피드 설정 없음" >&2; exit 3; fi
# 사용자가 이미 템플릿을 설치해 뒀으면 건드리지 않고 멈춘다
if "$DOTNET" new list xkxkui >/dev/null 2>&1; then echo "xkxkui 템플릿이 이미 설치돼 있다 — 사용자 설치를 건드리지 않고 멈춘다" >&2; FINAL_RC=3; exit 3; fi

mkdir -p "$W/np"; export NUGET_PACKAGES="$W/np"; NPW="$(wslpath -w "$W/np")"   # 인자로 넘기는 경로는 Windows 형식이어야 한다(WSL 경로를 주면 C:\mnt\… 가 생긴다)
. "$TOOLS/build_lock.sh"; pd_build_lock "$ROOT" Release "$LOCKLOG"   # 영역 규칙(AGENTS.md 4절): 빌드는 한 번에 하나
cd "$W" || fail "작업 폴더 이동" 1
step install "$DOTNET" new install "xkxk.frameworks.ui.templates@$VER" --force >"$W/install.log" 2>&1 9>&-; rc=$?
[ "$rc" = 0 ] && INSTALLED=1
[ "$rc" = 0 ] || { tail -5 "$W/install.log" | sed 's/^/  /' >&2; fail "템플릿 설치" 1; }
step create "$DOTNET" new xkxkui -n MyApp -o MyApp >"$W/create.log" 2>&1 9>&- || fail "앱 생성" 1
cd MyApp || fail "앱 폴더 이동" 1
# --no-http-cache 는 일부러 유지한다: 이 시험은 "지금 서버에 게시된 판"을 받아 봐야 해서 캐시된 오래된 사본으로 통과하는 것을 막는다(문서 07 §4 의 소비자 권장과 다른 이유다)
step restore "$DOTNET" restore MyApp.csproj --configfile ../nuget.config --packages "$NPW" --no-http-cache -nodeReuse:false >"$W/restore.log" 2>&1 9>&- \
  || { grep -E 'error' "$W/restore.log" | sed -E 's/[^ ]*MyApp.csproj ?: ?//' | head -3 | sed 's/^/  /' >&2; fail "restore" 1; }
step build "$DOTNET" build MyApp.csproj -c Release --no-restore -nodeReuse:false -p:UseSharedCompilation=false >"$W/build.log" 2>&1 9>&- \
  || { grep -E 'error' "$W/build.log" | head -3 | sed 's/^/  /' >&2; fail "build" 1; }
extend_build() { # 문서 방법만으로 메뉴·명령·강타입 창을 1개씩 더하고(blind_consumer_extend.py) 다시 빌드한다. 생성기 경고(XKUIGEN)도 실패로 본다
  python3 -B "$HERE/blind_consumer_extend.py" "$W/MyApp" --json >"$W/extend.json" || return 1
  "$DOTNET" build MyApp.csproj -c Release --no-restore -nodeReuse:false -p:UseSharedCompilation=false >"$W/extend.log" 2>&1 9>&- || return 1
  ! grep -q 'XKUIGEN' "$W/extend.log"
}
step extend extend_build || { grep -E 'error|XKUIGEN' "$W/extend.log" 2>/dev/null | head -3 | sed 's/^/  /' >&2; fail "extend(메뉴·명령·창 추가 빌드)" 1; }
PKGS="$(cd "$W/np" && for d in xkxk.frameworks.ui*; do [ -d "$d" ] && echo "$d@$(ls "$d" | head -1)"; done | paste -sd, -)"
FINAL_RC=0
exit 0
