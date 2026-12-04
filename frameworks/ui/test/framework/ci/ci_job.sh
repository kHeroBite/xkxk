#!/bin/bash
# 별별UI CI 작업 실행기 — GitLab 작업(pwsh → wsl.exe -e bash)과 로컬 리허설이 같은 스크립트로 verify·pack·publish·consume 을 돌리고 요약 JSON 을 남긴다(B18 D6·I4)
# 사용: ci_job.sh [--from-windows <윈도우 경로>] verify|pack|publish|consume   ·   ci_job.sh --help   ·   ci_job.sh --self-test
#   --from-windows : 러너가 넘긴 $env:CI_PROJECT_DIR(윈도우 경로, 공백·한글 허용 — 인자 하나로 받아 wslpath -a 에 그대로 넘긴다).
#                    저장소 루트 = wslpath -a 결과, 영역 루트 = 그 아래 이 스크립트의 영역 상대경로(git rev-parse --show-toplevel 로 계산).
#                    없으면 이 스크립트가 있는 체크아웃의 git toplevel 을 쓴다(로컬 리허설).
#   verify  : tools/build_desktop.sh Release(새 clone 에는 api 단계가 읽을 데스크톱 빌드 로그가 없다 — B24) 가 성공하면
#             test/framework/verify_framework.sh --ci --stage contract,layers,api,docs,ci
#   pack    : tools/pack_local.sh(--both) 후 verify_framework.sh --ci --stage pack (pack 이 실패하면 검사 단계는 돌리지 않는다)
#   publish : tools/publish_feed.sh (사내 피드 게시 — 설정이 없으면 rc 3 WAIT_USER_ACTION)
#   consume : test/framework/measure/pack_consume.sh --feed server (사내 피드 소비 — 설정이 없으면 rc 3)
#   pack 시작에 git 얕은 clone 여부·HEAD 커밋 수를 한 줄씩 찍는다(CI GIT_DEPTH 0 적용 확인). --self-test 는 그 출력과 기준판 받기 rc 전달만 시험한다
# 빌드 직렬화: 빌드·pack 이 들어가는 하위 도구(verify contract·pack_local·pack_consume)가 tools/build_lock.sh 의 Release 잠금(build_lock)을
#   스스로 잡는다 — 에이전트 빌드와 같은 잠금이다. 이 실행기는 잠금을 따로 잡지 않는다(같은 잠금을 두 번 잡으면 서로 기다린다).
# 결과: logs/ci/<작업>_<YYYYmmdd_HHMMSS>.json {job,rc,stages:[{name,rc}],started,ended,root} (작업별 최근 10개만 유지)
# 종료코드: 하위 명령 rc 그대로(0 PASS · 1 실패 · 2 SKIP·판정불가·인자 오류 · 3 WAIT_USER_ACTION). 0 이 아니면 CI 작업 실패다.
# 자격증명 값은 출력하지 않는다(환경변수 XKXK_FEED_* 는 하위 도구가 직접 읽는다).
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
SELF_AREA="$(cd "$HERE/../../.." && pwd)"
KEEP_RUNS=10

usage() { sed -n '3,17p' "$0" | sed 's/^# \{0,1\}//'; }

# git_depth_report <영역 루트> — 얕은 clone 여부와 HEAD 까지의 커밋 수를 한 줄씩 찍는다(CI 의 GIT_DEPTH 0 적용 확인, B24-3)
git_depth_report() {
  echo "  pack: git is-shallow-repository=$(git -C "$1" rev-parse --is-shallow-repository 2>/dev/null || echo 판정불가)"
  echo "  pack: git rev-list --count HEAD=$(git -C "$1" rev-list --count HEAD 2>/dev/null || echo 판정불가)"
}

# fetch_baseline <도구> <영역 루트> <기준판 판> <매니페스트> — 서버 피드에 게시된 기준판 8개를 <영역 루트>/artifacts/baseline 에 받는다(B25 D-B25-1).
#   도구(tools/baseline_fetch.py) rc 를 그대로 돌려준다(0 성공 · 2 색인·다운로드 실패 · 3 자격증명 없음 WAIT_USER_ACTION). 0 이 아니면 pack 하지 않는다
fetch_baseline() {
  local rc
  python3 -B "$1" fetch --version "$3" --out "$2/artifacts/baseline" --manifest "$4"
  rc=$?
  [ "$rc" -eq 0 ] || echo "  pack: 기준판 $3 받기 실패 rc=$rc — 기준판 없이 pack 하지 않는다"
  return "$rc"
}

# self_test — 깊이 보고와 기준판 받기 rc 전달만 시험한다(빌드·pack·네트워크 없음, 가짜 도구는 임시 폴더에 두고 끝나면 지운다)
self_test() {
  local out fails=0 tmp rc want
  out="$(git_depth_report "$SELF_AREA")"
  printf '%s\n' "$out" | grep -Eq 'is-shallow-repository=(true|false)$' && printf '%s\n' "$out" | grep -Eq 'count HEAD=[0-9]+$' \
    && echo "  PASS 01 깊이 보고 2줄" || { fails=$((fails + 1)); echo "  FAIL 01 깊이 보고: $out"; }
  tmp="$(mktemp -d)"
  printf 'import sys\nsys.exit(int(open(sys.argv[0] + ".rc").read()))\n' >"$tmp/fake.py"
  local n=1
  for want in 0 2 3; do
    n=$((n + 1))
    echo "$want" >"$tmp/fake.py.rc"
    out="$(fetch_baseline "$tmp/fake.py" "$tmp" 1.0.0 "$tmp/m.json")"; rc=$?
    if [ "$rc" = "$want" ] && { [ "$want" = 0 ] || printf '%s' "$out" | grep -q '기준판 없이 pack 하지 않는다'; }; then
      echo "  PASS 0$n 기준판 받기 rc $want 전달"
    else fails=$((fails + 1)); echo "  FAIL 0$n 기준판 받기 기대 rc $want 실제 rc $rc"; fi
  done
  rm -rf "${tmp:?}"
  echo "ci_job self-test cases=4 failed=$fails result=$([ $fails = 0 ] && echo PASS || echo FAIL)"
  [ $fails = 0 ]
}

FROM_WIN=""
JOB=""
while [ $# -gt 0 ]; do
  case "$1" in
    --from-windows) [ $# -ge 2 ] && [ -n "$2" ] || { echo "--from-windows 에 경로가 필요하다" >&2; exit 2; }; FROM_WIN="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    --self-test) self_test; exit $? ;;
    verify|pack|publish|consume) [ -z "$JOB" ] || { echo "작업은 하나만: $JOB $1" >&2; exit 2; }; JOB="$1"; shift ;;
    *) echo "알 수 없는 인자: $1" >&2; usage >&2; exit 2 ;;
  esac
done
[ -n "$JOB" ] || { echo "작업이 없다(verify|pack|publish|consume)" >&2; usage >&2; exit 2; }

# 영역 상대경로(예: frameworks/ui) — 이 스크립트가 든 체크아웃의 git toplevel 기준
SELF_TOP="$(git -C "$SELF_AREA" rev-parse --show-toplevel 2>/dev/null)"
[ -n "$SELF_TOP" ] || { echo "git 저장소 밖이다: $SELF_AREA" >&2; exit 2; }
REL="${SELF_AREA#"$SELF_TOP"}"
REL="${REL#/}"

if [ -n "$FROM_WIN" ]; then
  REPO="$(wslpath -a "$FROM_WIN" 2>/dev/null)"
  [ -n "$REPO" ] && [ -d "$REPO" ] || { echo "--from-windows 경로를 WSL 경로로 바꾸지 못했다: $FROM_WIN" >&2; exit 2; }
  TOP="$(git -C "$REPO" rev-parse --show-toplevel 2>/dev/null)"
  [ -n "$TOP" ] || { echo "--from-windows 경로가 git 저장소가 아니다: $REPO" >&2; exit 2; }
  REPO="$TOP"
else
  REPO="$SELF_TOP"
fi
ROOT="$REPO${REL:+/$REL}"
[ -f "$ROOT/test/framework/verify_framework.sh" ] || { echo "영역 루트에 verify_framework.sh 가 없다: $ROOT" >&2; exit 2; }
[ -f "$ROOT/tools/build_lock.sh" ] || { echo "build_lock.sh 가 없다: $ROOT/tools/build_lock.sh" >&2; exit 2; }

LOGDIR="$ROOT/logs/ci"
mkdir -p "$LOGDIR"
TS="$(date +%Y%m%d_%H%M%S)"
STARTED="$(date '+%Y-%m-%dT%H:%M:%S%z')"
OUTJSON="$LOGDIR/${JOB}_${TS}.json"
STAGES_JSON=""
RC=0

echo "# ci_job start job=$JOB root=$ROOT at=$STARTED"

# run_stage <이름> <명령...> — rc 를 기록하고 첫 실패 rc 를 작업 rc 로 삼는다
run_stage() {
  local name="$1" rc
  shift
  echo "== ci_job $name: $*"
  ( cd "$ROOT" && "$@" )
  rc=$?
  echo "== ci_job $name rc=$rc"
  STAGES_JSON="${STAGES_JSON:+$STAGES_JSON,}{\"name\":\"$name\",\"rc\":$rc}"
  [ "$RC" -ne 0 ] || RC="$rc"
  return "$rc"
}

VERIFY="$ROOT/test/framework/verify_framework.sh"
case "$JOB" in
  verify)
    # api 단계는 최신 logs/build_desktop_*.log(RS0017 등 분석기 경고)를 판정한다 — 빌드 로그를 이 체크아웃에서 먼저 만든다(판정식 불변)
    if run_stage build_desktop bash "$ROOT/tools/build_desktop.sh" Release; then
      run_stage verify_framework bash "$VERIFY" --ci --stage contract,layers,api,docs,ci
    fi ;;
  pack)
    # 새 clone 에는 artifacts/baseline(패키지 검증 기준판, git 제외)이 없다. 기준판 판(src/Directory.Build.props XkxkUiBaselineVersion) nupkg 가
    # 8개 미만이면 서버 피드에 게시된 기준판을 tools/baseline_fetch.py 로 받는다(B25 D-B25-1, 읽기 자격증명 XKXK_FEED_* 는 도구가 직접 읽는다).
    # 받기에 실패하면 그 rc 를 작업 rc 로 두고 pack 하지 않는다(기준판 없는 pack 은 호환 검사를 건너뛰므로 PASS 가 아니다)
    git_depth_report "$ROOT"
    BVER="$(sed -n 's:.*<XkxkUiBaselineVersion>\(.*\)</XkxkUiBaselineVersion>.*:\1:p' "$ROOT/src/Directory.Build.props" | head -1)"
    BCOUNT="$(ls "$ROOT/artifacts/baseline/"*".$BVER.nupkg" 2>/dev/null | wc -l)"
    if [ "$BCOUNT" -lt 8 ]; then
      echo "  pack: 기준판 $BVER nupkg $BCOUNT/8 — 서버 피드에서 받는다"
      run_stage pack_baseline fetch_baseline "$ROOT/tools/baseline_fetch.py" "$ROOT" "$BVER" "$LOGDIR/baseline_manifest.json"
    fi
    if [ "$RC" -eq 0 ] && run_stage pack_local bash "$ROOT/tools/pack_local.sh" --both; then
      run_stage verify_pack bash "$VERIFY" --ci --stage pack
    fi ;;
  publish)
    if [ -f "$ROOT/tools/publish_feed.sh" ]; then
      run_stage publish_feed bash "$ROOT/tools/publish_feed.sh"
    else
      echo "  publish: tools/publish_feed.sh 가 없다 — 부재는 통과가 아님"
      STAGES_JSON="{\"name\":\"publish_feed\",\"rc\":2}"; RC=2
    fi ;;
  consume)
    run_stage pack_consume bash "$ROOT/test/framework/measure/pack_consume.sh" --feed server ;;
esac

case "$RC" in
  0) echo "  ci_job: PASS" ;;
  2) echo "  ci_job: CI 실패 — rc=2(SKIP·판정불가·인자 오류, 부재는 통과가 아님)" ;;
  3) echo "  ci_job: CI 실패 — rc=3 WAIT_USER_ACTION(사내 피드 설정 없음, 사용자 조치 필요 — PASS 아님)" ;;
  *) echo "  ci_job: CI 실패 — rc=$RC" ;;
esac

ENDED="$(date '+%Y-%m-%dT%H:%M:%S%z')"
ROOT_JSON="$(printf '%s' "$ROOT" | sed 's/\\/\\\\/g; s/"/\\"/g')"
printf '{"job":"%s","rc":%d,"stages":[%s],"started":"%s","ended":"%s","root":"%s"}\n' \
  "$JOB" "$RC" "$STAGES_JSON" "$STARTED" "$ENDED" "$ROOT_JSON" >"$OUTJSON"

# 작업별 최근 KEEP_RUNS 개만 남긴다
ls -t "$LOGDIR/${JOB}"_*.json 2>/dev/null | tail -n +$((KEEP_RUNS + 1)) | while IFS= read -r f; do rm -f "$f"; done

echo "# ci_job end job=$JOB rc=$RC summary=$OUTJSON"
exit "$RC"
