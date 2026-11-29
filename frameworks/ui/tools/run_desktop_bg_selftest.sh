#!/bin/bash
# run_desktop_bg.sh 의 --data-dir 판별 fail-closed·옛 상위 폴더 거부·대조 기준 재기준을 앱 기동 없이(PD_RUN_DRYRUN) 확인하는 자기시험
# 사용: bash tools/run_desktop_bg_selftest.sh   (음성 3 + 양성 1 + 사례③ 재기준 1 + 정적 2, 전부 통과하면 rc=0, 아니면 rc=1, 준비 실패 rc=2)
set -u
TOOLS="$(cd "$(dirname "$0")" && pwd)"
RUN="$TOOLS/run_desktop_bg.sh"
SEGS="$(python3 -B "$TOOLS/host_identity.py" get data.segments 2>/dev/null)" || { echo "host_identity 조회 실패"; exit 2; }
PARENT="$(printf '%s\n' "$SEGS" | head -n -1 | paste -sd'\\' -)"
LAW="$(cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r')"
[ -n "$PARENT" ] && [ -n "$LAW" ] || { echo "옛 상위 폴더·LOCALAPPDATA 조회 실패"; exit 2; }
FAIL=0
# run_case <이름> <기대 rc> <기대 RESULT> <HAS_DD 주입 또는 '-'(주입 없음)> [앱 인자...]
run_case() {
  local name="$1" erc="$2" eres="$3" inj="$4" out rc; shift 4
  if [ "$inj" = "-" ]; then out="$(PD_RUN_DRYRUN=1 bash "$RUN" -- "$@" 2>&1)"; rc=$?
  else out="$(PD_RUN_DRYRUN=1 PD_DRYRUN_HASDD="$inj" bash "$RUN" -- "$@" 2>&1)"; rc=$?; fi
  if [ "$rc" = "$erc" ] && printf '%s' "$out" | grep -q "RESULT=$eres"; then echo "PASS $name (rc=$rc RESULT=$eres)"
  else echo "FAIL $name (기대 rc=$erc RESULT=$eres, 실제 rc=$rc)"; printf '%s\n' "$out" | tail -3; FAIL=1; fi
}
run_case "음성1 판별 실패(빈 값)" 8 NO_DATADIR ""
run_case "음성2 --data-dir 미지원(0)" 8 NO_DATADIR "0"
run_case "음성3 옛 상위 폴더 지정" 8 PRODUCT_USER_DATADIR "1" --data-dir "$LAW\\$PARENT"
run_case "양성1 지원판+임시 폴더 자동" 0 DRYRUN_OK "1"
# 사례③ 대조 기준 첫 줄 '# user_pd' 가 현재 폴더와 다르면 rc=9 대신 .stale 보관 후 재기준 — 임시 폴더에 가짜 기준을 만들어 PD_DRYRUN_UFDIR 로 주입(사용자 폴더 미접근)
UFT="$(mktemp -d "${TMPDIR:-/tmp}/rdbg_selftest.XXXXXX")" || { echo "임시 폴더 생성 실패"; exit 2; }
trap 'rm -rf "$UFT"' EXIT
echo "20000101_000000_000" > "$UFT/pending"; printf '# user_pd /nonexistent/old_user_pd\nentry settings.json\n' > "$UFT/20000101_000000_000.md5"
out="$(PD_RUN_DRYRUN=1 PD_DRYRUN_HASDD=1 PD_DRYRUN_UFDIR="$UFT" bash "$RUN" -- 2>&1)"; rc=$?
if [ "$rc" = 0 ] && printf '%s' "$out" | grep -q 'RESULT=DRYRUN_OK' && printf '%s' "$out" | grep -q '.stale 보관 후 재기준' \
  && [ -f "$UFT/20000101_000000_000.md5.stale" ] && [ ! -e "$UFT/20000101_000000_000.md5" ] && [ ! -e "$UFT/pending" ]; then
  echo "PASS 사례③ 기준 # user_pd 불일치 → .stale 보관·pending 해제(재기준), rc=9 아님 (rc=$rc RESULT=DRYRUN_OK)"
else echo "FAIL 사례③ 기준 불일치 재기준 (기대 rc=0·.stale 생성·pending 삭제, 실제 rc=$rc)"; printf '%s\n' "$out" | tail -3; ls -1 "$UFT"; FAIL=1; fi
# 실기동 경로 우회 방지(정적 확인) — 실제 기동은 앱을 띄우므로 시험하지 않고, 주입 줄이 PD_RUN_DRYRUN 판정(DRY) 뒤에서만 HAS_DD 를 덮는지 본다
if grep -n 'PD_DRYRUN_HASDD' "$RUN" | grep -v '^[0-9]*:#' | grep -vq '\[ -n "\$DRY" \] && \[ -n "\${PD_DRYRUN_HASDD+x}" \] && HAS_DD='; then
  echo "FAIL 정적 PD_DRYRUN_HASDD 가 dry-run 조건 밖에서도 읽힘"; FAIL=1
else echo "PASS 정적 PD_DRYRUN_HASDD 는 dry-run 에서만 읽힘"; fi
if grep -n 'PD_DRYRUN_UFDIR' "$RUN" | grep -v '^[0-9]*:#' | grep -vq '\[ -n "\$DRY" \] && \[ -n "\${PD_DRYRUN_UFDIR+x}" \] && {'; then
  echo "FAIL 정적 PD_DRYRUN_UFDIR 가 dry-run 조건 밖에서도 읽힘"; FAIL=1
else echo "PASS 정적 PD_DRYRUN_UFDIR 는 dry-run 에서만 읽힘"; fi
[ "$FAIL" -eq 0 ] && echo "SELFTEST_OK" || echo "SELFTEST_FAIL"
exit "$FAIL"
