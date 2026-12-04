#!/bin/bash
# 제품 로컬 피드(artifacts/feed)의 nupkg(게시 대상 — feed_config.py targets, 현재 12개)를 사내 NuGet 피드에 게시하는 스크립트(B18 D3·B24 UTODO-0109, pack_check 선행·--dry-run·임시 nuget.config trap 삭제)
# 사용: publish_feed.sh [--feed-dir <폴더, 기본 artifacts/feed>] [--infra <INFRA.md>] [--dry-run] [--self-test] [--help]
#   ① pack_check.py <피드> --expect-version <src/Directory.Build.props 판> 통과(실패 rc1)
#      이어서 채널 관문 pack_channel_check.py --feed <피드> --expect prod 통과(제품 피드만 게시, 실패 rc1 — B25 D-B25-4)
#   ② 게시 대상 12개(라이브러리 8 + 템플릿·생성기·MCP 도구 + 피드용 Avalonia.Browser — 이름은 feed_config.py targets 가 pack_check 상수에서 읽는다) 확인
#   ③ --dry-run 이면 'DRY-RUN <nupkg 이름>' 을 대상 수만큼(현재 12줄) 내고 rc0 (설정·자격증명을 읽지 않는다)
#   ④ feed_config.py nugetconfig --mode push 로 임시 설정을 bin_pkg/tmp_feedcfg/<임시> 에 만들고(trap EXIT 로 삭제)
#      dotnet.exe nuget push <pkg> --source xkxk-feed --configfile <임시> --skip-duplicate (출력은 feed_config.py mask 로 *** 가림)
# 설정(XKXK_FEED_URL·XKXK_FEED_USER·XKXK_FEED_PUSH_TOKEN)이 없거나 자리표시 문구면 rc3 'WAIT_USER_ACTION <키>'.
# 결과: logs/publish_feed/<YYYYmmdd_HHMMSS>.json {feed_dir,version,files[],dry_run,pushed,rc}(최근 10개), 끝 줄 '# publish_feed end … rc=<n>'.
# rc: 0 성공 · 1 pack_check·대상 누락·push 실패 · 2 인자 오류 · 3 WAIT_USER_ACTION
# 시험용 환경변수(--self-test 안에서만 쓴다): PF_PACK_CHECK(pack_check 대체 명령), PF_CHANNEL_CHECK(채널 관문 대체 명령), PF_DOTNET(dotnet.exe 대체), PF_CFG_DIR, PF_LOG_DIR, PF_VERSION
set -u
TOOLS="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$TOOLS/.." && pwd)"
FC="$TOOLS/feed_config.py"
SOURCE_NAME="xkxk-feed"

usage() { awk 'NR < 3 { next } /^#/ { sub(/^# ?/, ""); print; next } { exit }' "$0"; }

FEED_DIR="artifacts/feed"
INFRA="$ROOT/INFRA.md"
DRY=0
SELF=0
while [ $# -gt 0 ]; do
  case "$1" in
    --feed-dir) [ $# -ge 2 ] && [ -n "$2" ] || { echo "--feed-dir 에 폴더가 필요하다" >&2; exit 2; }; FEED_DIR="$2"; shift 2 ;;
    --infra) [ $# -ge 2 ] && [ -n "$2" ] || { echo "--infra 에 파일이 필요하다" >&2; exit 2; }; INFRA="$2"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    --self-test) SELF=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "알 수 없는 인자: $1" >&2; usage >&2; exit 2 ;;
  esac
done

# ---------- 자기시험: 가짜 피드·가짜 pack_check·가짜 dotnet 으로 분기 6가지 ----------
self_test() {
  local fails=0 n=0 out rc names v="0.0.0-st"
  base="$(mktemp -d)"
  trap 'rm -rf "${base:-}"' EXIT
  mkdir -p "$base/feed" "$base/cfg" "$base/log"
  names="$(python3 -B "$FC" targets --feed-dir "$base/none" --version "$v" | sed -n 's/^MISSING //p')"
  for f in $names; do : >"$base/feed/$f"; done
  local want_n; want_n="$(printf '%s\n' $names | grep -c .)"  # 게시 대상 수는 feed_config.py targets 가 정본(숫자 고정 금지)
  printf '#!/bin/bash\necho "$@" >>"%s/dotnet_args"\nexit "${ST_DOTNET_RC:-0}"\n' "$base" >"$base/dotnet"
  chmod +x "$base/dotnet"
  printf '## 10. 패키지 피드·CI 러너\n- XKXK_FEED_URL: 사용자 기재\n- XKXK_FEED_USER: 사용자 기재\n- XKXK_FEED_PUSH_TOKEN: 사용자 기재\n- XKXK_FEED_READ_TOKEN: 사용자 기재\n' >"$base/infra.md"
  run() { # $1 이름 $2 기대 rc $3 출력에 있어야 할 낱말, 나머지는 env 지정 뒤 인자
    local name="$1" want="$2" word="$3"; shift 3
    n=$((n + 1))
    out="$(env -u XKXK_FEED_URL -u XKXK_FEED_USER -u XKXK_FEED_PUSH_TOKEN -u XKXK_FEED_READ_TOKEN \
      PF_CHANNEL_CHECK=true PF_VERSION="$v" PF_CFG_DIR="$base/cfg" PF_LOG_DIR="$base/log" PF_DOTNET="$base/dotnet" "$@" 2>&1)"
    rc=$?
    local ok=1 leftover
    [ "$rc" = "$want" ] || ok=0
    [ -z "$word" ] || printf '%s' "$out" | grep -q -- "$word" || ok=0
    printf '%s' "$out" | grep -q -e 'st-push-secret' -e 'feed.invalid' && ok=0
    leftover="$(find "$base/cfg" -mindepth 1 | wc -l)"
    [ "$leftover" = 0 ] || ok=0
    [ $ok = 1 ] || fails=$((fails + 1))
    printf '  %s %02d %s: rc=%s 기대=%s 임시설정잔여=%s\n' "$([ $ok = 1 ] && echo PASS || echo FAIL)" "$n" "$name" "$rc" "$want" "$leftover"
  }
  local SECRET="XKXK_FEED_URL=https://feed.invalid/api/v4/projects/1/packages/nuget/index.json XKXK_FEED_USER=st-user XKXK_FEED_PUSH_TOKEN=st-push-secret-1"
  run "dry-run 대상 전부" 0 "DRY-RUN" PF_PACK_CHECK=true bash "$0" --feed-dir "$base/feed" --infra "$base/infra.md" --dry-run
  local cnt; cnt="$(printf '%s' "$out" | grep -c '^DRY-RUN ')"
  n=$((n + 1)); if [ "$cnt" = "$want_n" ]; then echo "  PASS $(printf %02d $n) DRY-RUN 줄 수=$cnt"; else fails=$((fails + 1)); echo "  FAIL $(printf %02d $n) DRY-RUN 줄 수=$cnt 기대=$want_n"; fi
  run "pack_check 실패" 1 "pack_check" PF_PACK_CHECK=false bash "$0" --feed-dir "$base/feed" --infra "$base/infra.md" --dry-run
  run "채널 관문 실패" 1 "채널 관문" PF_PACK_CHECK=true PF_CHANNEL_CHECK=false bash "$0" --feed-dir "$base/feed" --infra "$base/infra.md" --dry-run
  run "설정 자리표시 → WAIT" 3 "WAIT_USER_ACTION" PF_PACK_CHECK=true bash "$0" --feed-dir "$base/feed" --infra "$base/infra.md"
  rm -f "$base/dotnet_args"
  run "게시(가짜 dotnet)" 0 "pushed=$want_n" PF_PACK_CHECK=true $SECRET bash "$0" --feed-dir "$base/feed" --infra "$base/infra.md"
  n=$((n + 1)); cnt="$(grep -c -- '--skip-duplicate' "$base/dotnet_args" 2>/dev/null)"
  if [ "$cnt" = "$want_n" ] && ! grep -q 'st-push-secret' "$base/dotnet_args"; then echo "  PASS $(printf %02d $n) push 인자 ${want_n}회·토큰 명령줄 미노출"; else fails=$((fails + 1)); echo "  FAIL $(printf %02d $n) push 인자 횟수=$cnt 기대=$want_n"; fi
  run "push 실패 → 임시설정 삭제" 1 "push 실패" PF_PACK_CHECK=true ST_DOTNET_RC=1 $SECRET bash "$0" --feed-dir "$base/feed" --infra "$base/infra.md"
  rm -f "$base/feed/$(printf '%s\n' $names | tail -1)"
  run "대상 누락" 1 "MISSING" PF_PACK_CHECK=true bash "$0" --feed-dir "$base/feed" --infra "$base/infra.md" --dry-run
  n=$((n + 1)); cnt="$(find "$base/log" -name '*.json' | wc -l)"
  if [ "$cnt" -ge 1 ] && grep -q '"dry_run"' "$base/log"/*.json; then echo "  PASS $(printf %02d $n) 결과 JSON $cnt개"; else fails=$((fails + 1)); echo "  FAIL $(printf %02d $n) 결과 JSON 없음"; fi
  echo "publish_feed self-test cases=$n failed=$fails result=$([ $fails = 0 ] && echo PASS || echo FAIL)"
  [ $fails = 0 ]
}
if [ $SELF = 1 ]; then self_test; exit $?; fi

case "$FEED_DIR" in /*) FEED_ABS="$FEED_DIR" ;; *) FEED_ABS="$ROOT/$FEED_DIR" ;; esac
VERSION="${PF_VERSION:-$(sed -n 's:.*<PackageVersion>\([^<]*\)</PackageVersion>.*:\1:p' "$ROOT/src/Directory.Build.props" | head -1)}"
DOTNET="${PF_DOTNET:-${DOTNET_EXE:-/mnt/c/Program Files/dotnet/dotnet.exe}}"
LOG_DIR="${PF_LOG_DIR:-$ROOT/logs/publish_feed}"
CFG_BASE="${PF_CFG_DIR:-$ROOT/bin_pkg/tmp_feedcfg}"
STAMP="$(date +%Y%m%d_%H%M%S)"
FILES=""
PUSHED=0

finish() { # 결과 JSON(최근 10개 유지)·끝 줄
  local rc="$1" list="" f
  for f in $FILES; do list="${list:+$list,}\"$f\""; done
  mkdir -p "$LOG_DIR"
  printf '{"feed_dir":"%s","version":"%s","files":[%s],"dry_run":%s,"pushed":%s,"rc":%s}\n' \
    "$FEED_DIR" "$VERSION" "$list" "$([ $DRY = 1 ] && echo true || echo false)" "$PUSHED" "$rc" >"$LOG_DIR/$STAMP.json"
  ls -1t "$LOG_DIR"/*.json 2>/dev/null | tail -n +11 | while read -r old; do rm -f "$old"; done
  echo "# publish_feed end $(date '+%Y-%m-%d %H:%M:%S') version=$VERSION dry_run=$DRY pushed=$PUSHED rc=$rc"
  exit "$rc"
}

echo "# publish_feed start $(date '+%Y-%m-%d %H:%M:%S') feed=$FEED_DIR version=$VERSION dry_run=$DRY"
[ -n "$VERSION" ] || { echo "판 번호를 src/Directory.Build.props 에서 읽지 못했다"; finish 2; }
[ -d "$FEED_ABS" ] || { echo "피드 폴더 없음: $FEED_DIR"; finish 1; }

# ① pack_check 선행
if [ -n "${PF_PACK_CHECK:-}" ]; then (cd "$ROOT" && $PF_PACK_CHECK); else (cd "$ROOT" && python3 -B test/framework/judge/pack_check.py "$FEED_ABS" --expect-version "$VERSION"); fi
PC=$?
[ $PC = 0 ] || { echo "pack_check 실패 rc=$PC — 게시하지 않는다"; finish 1; }
# ①-2 채널 관문(제품 피드 = prod, B25 D-B25-4)
if [ -n "${PF_CHANNEL_CHECK:-}" ]; then (cd "$ROOT" && $PF_CHANNEL_CHECK); else (cd "$ROOT" && python3 -B test/framework/judge/pack_channel_check.py --feed "$FEED_ABS" --expect prod); fi
CC=$?
[ $CC = 0 ] || { echo "채널 관문 실패 rc=$CC — prod 채널이 아닌 피드는 게시하지 않는다"; finish 1; }

# ② 게시 대상(feed_config.py targets, 현재 12개)
TLIST="$(python3 -B "$FC" targets --feed-dir "$FEED_ABS" --version "$VERSION")"
TRC=$?
printf '%s\n' "$TLIST" | grep '^MISSING ' && { echo "게시 대상 누락 — 게시하지 않는다"; finish 1; }
[ $TRC = 0 ] || { echo "대상 확인 실패 rc=$TRC"; finish 1; }
FILES="$(printf '%s\n' "$TLIST" | sed -n 's/^TARGET //p')"

# ③ dry-run
if [ $DRY = 1 ]; then
  for f in $FILES; do echo "DRY-RUN $f"; done
  finish 0
fi

# ④ 임시 nuget.config(자격증명) — 어떤 경로로 끝나도 trap 으로 지운다
mkdir -p "$CFG_BASE"
TMPD="$(mktemp -d "$CFG_BASE/cfg_XXXXXX")"
trap 'rm -rf "$TMPD"' EXIT
trap 'rm -rf "$TMPD"; exit 130' INT TERM
CFG="$TMPD/nuget.config"
python3 -B "$FC" nugetconfig --mode push --out "$CFG" --source-name "$SOURCE_NAME" --infra "$INFRA"
CRC=$?
[ $CRC = 0 ] || finish "$CRC"
to_dotnet_path() { if [ -n "${PF_DOTNET:-}" ]; then echo "$1"; else wslpath -w "$1"; fi; }
CFG_ARG="$(to_dotnet_path "$CFG")"
for f in $FILES; do
  "$DOTNET" nuget push "$(to_dotnet_path "$FEED_ABS/$f")" --source "$SOURCE_NAME" --configfile "$CFG_ARG" --skip-duplicate 2>&1 \
    | python3 -B "$FC" mask --infra "$INFRA"
  PRC=${PIPESTATUS[0]}
  [ "$PRC" = 0 ] || { echo "push 실패 $f rc=$PRC"; finish 1; }
  PUSHED=$((PUSHED + 1))
  echo "PUSHED $f"
done
finish 0
