#!/bin/bash
# verify_framework.sh 가 source 하는 보조 — judges(판정기 묶음)·smoke(3호스트 스모크)·live(시나리오 3호스트 + 원격·웹 판정기 10) 단계와 요약 JSON 작성(B19 D5·D-59)
# 단독 실행하지 않는다. 호출 쪽이 ROOT·LOGS·TMP 를 정해 둔다.
#   judges : test/framework/judge/judges_bundle.py --skip-group verify(이 실행기 단계와 겹치는 행 제외) --before <기준선>
#            기준선은 VF_JUDGES_BEFORE, 없으면 logs/b<N>_regress.json 중 N 이 가장 큰 것(없으면 기준 없이 실패=새 실패)
#            → logs/verify_framework_judges.json. 묶음 rc 그대로(0 새 실패 0·1 새 실패·2 입력 오류·3 WAIT/UNDET)
#   smoke  : 데스크톱·웹 test/framework/measure/testbed_smoke.py(Bench 산출물 — VF_SMOKE_DESKTOP_CONF·VF_SMOKE_WEB_BUNDLE, 없으면 rc=2),
#            Fold5 smoke_fold5.py(추가 인자 VF_SMOKE_FOLD5_ARGS)
#            → logs/verify_framework_smoke_<desktop|web|fold5>.json
#   live   : ① test/framework/judge/scenario_judge.py all --host desktop|web|android(추가 인자 VF_LIVE_ANDROID_ARGS)
#            ② R-F1 원격 판정기 9(judges_bundle 목록 excluded) — 진단 Release 를 bin/run/vf_live 사본으로 복사하고 판정기마다 새 격리 인스턴스를
#               run_desktop_bg.sh --no-kill -- --remote-control=5992~5998 --multi-instance on --profile-dir <임시>(화면 밖 --bg-pos auto·임시 --data-dir 은
#               run_desktop_bg 가 붙인다)로 띄워 --info(PD_REMOTE_INFO)로 붙인다. 끝나면 pdctl app.shutdown, 남으면 자기 PID 만 taskkill /PID.
#               d13_theme_text_color·main_titlebar_contrast(--min-idle 0)는 같은 사본을 --run-dir 로 받아 스스로 격리 기동한다.
#            ③ 웹 1 retest_tour_catalog_web.py — 진단 publish 와 제품 publish_product 번들을 headless Chromium 으로(포트 5841·5842)
#            → logs/verify_framework_live_<host>.json, 판정기별 결과 logs/verify_framework_live/<이름>.json·.log
#   smoke·live 의 rc: 하나라도 FAIL 이면 1, 아니면 WAIT(3, Fold5 미연결·사용자 파일 가드)가 있으면 3, 모두 통과면 0.
#   통과 rc 는 0, judge_session 계열 5종(menu_icons·title_tab_icons·effect_level·motion_fallback·main_font_wheel)만 4(RECORDED — 판정 항목 전부 통과,
#   기록 전용 항목 있음)도 통과로 센다. WAIT 는 PASS 가 아니다(--profile full 의 전체 rc 도 1).
#   요약 JSON 의 stages.<smoke|live>.judges 에 행마다 {name,rc,ok,log} 를 남긴다.
#   모의 확인: VF_LIVE_DRYRUN=1 이면 기동·판정기를 실행하지 않고 명령 줄만 출력하며 각 행 rc=0 으로 적는다(배관 확인용, 판정 근거 아님).

# logs/<접두>_*.log 중 첫 줄 구성 표기가 conf=Release 인 가장 최근 것(파일 시각만으로 고르지 않는다 — D-65, aot 단계)
vf_latest_release_log() {
  local f
  for f in $(ls -t "$LOGS"/"$1"_*.log 2>/dev/null); do
    head -1 "$f" | tr -d '\r' | grep -Eq '(^| )conf=Release( |$)' && { echo "$f"; return 0; }
  done
  return 1
}

vf_latest_regress() {
  # logs/b<N>_regress.json 중 N 이 가장 큰 것(접미어 붙은 사본 제외)
  ls "$LOGS" 2>/dev/null | grep -E '^b[0-9]+_regress\.json$' | sed -E 's/^b([0-9]+)_.*/\1 &/' | sort -n | tail -1 | cut -d' ' -f2
}

stage_judges() {
  local before="${VF_JUDGES_BEFORE:-}" args=() latest
  if [ -z "$before" ]; then
    latest="$(vf_latest_regress)"
    [ -n "$latest" ] && before="$LOGS/$latest"
  fi
  if [ -n "$before" ]; then
    [ -f "$before" ] || { echo "  judges: 기준선 $before 이 없습니다 — 입력 오류"; return 2; }
    args=(--before "$before")
    echo "  judges: 기준선 $before"
  else
    echo "  judges: 기준선 없음 — 실패는 모두 새 실패로 센다"
  fi
  (cd "$ROOT" && python3 -B test/framework/judge/judges_bundle.py "${args[@]}" --skip-group verify \
    --out "$LOGS/verify_framework_judges.json")
}

# 행 실행 — vf_run <단계> <이름> <통과 rc 목록(쉼표)> <명령…>. 출력은 logs/verify_framework_<단계>/<이름>.log, 행은 $TMP/rows_<단계>.tsv
vf_run() {
  local st="$1" name="$2" okrcs="$3" dir="$LOGS/verify_framework_$1" rc ok=0
  shift 3
  mkdir -p "$dir"
  if [ "${VF_LIVE_DRYRUN:-0}" = "1" ]; then
    echo "  [모의] $st $name :: $*"; rc=0
  else
    (cd "$ROOT" && "$@") >"$dir/$name.log" 2>&1; rc=$?
  fi
  case ",$okrcs," in *",$rc,"*) ok=1 ;; esac
  printf '%s\t%s\t%s\t%s\n' "$name" "$rc" "$ok" "$dir/$name.log" >>"$TMP/rows_$st.tsv"
  echo "  $st $name rc=$rc$([ "$ok" -eq 1 ] && echo ' 통과')$([ "$rc" -eq 3 ] && echo ' (WAIT, PASS 아님)')"
}

# 단계 rc — 행 중 FAIL 이 있으면 1, 아니면 WAIT 가 있으면 3, 행이 없으면 2, 아니면 0
vf_rows_rc() {
  local f="$TMP/rows_$1.tsv"
  [ -s "$f" ] || return 2
  awk -F'\t' '$3 != 1 && $2 != 3 { bad = 1 } $2 == 3 { wait = 1 } END { exit bad ? 1 : (wait ? 3 : 0) }' "$f"
}

vf_hid_get() {
  (cd "$ROOT" && python3 -B tools/host_identity.py get "$1")
}

vf_hid() {
  (cd "$ROOT" && python3 -B -c 'import sys; sys.path.insert(0, "tools"); import host_identity as h; print(h.path(*sys.argv[1:]) if sys.argv[1] != "bin" else h.bin_dir("desktop", "Release", "net11.0"))' "$@")
}

# 사전 조건 미충족 행 — rc=2(FAIL), 판정기를 돌리지 않는다
vf_missing() {
  printf '%s\t2\t0\t%s\n' "$2" "사전 조건 미충족: $3" >>"$TMP/rows_$1.tsv"
  echo "  $1 $2 rc=2 사전 조건 미충족 — $3"
}

# D-63: 스모크는 Bench 산출물로 돈다(벤치 열기 단계가 있어야 PASS, 진단 Release 는 bench_open SKIP → PARTIAL rc=6 = FAIL).
#   데스크톱 --conf ${VF_SMOKE_DESKTOP_CONF:-Bench}, 웹 --bundle ${VF_SMOKE_WEB_BUNDLE:-<browser bin>/Release/net11.0-browser/publish_bench/wwwroot}
stage_smoke() {
  local m="test/framework/measure" conf="${VF_SMOKE_DESKTOP_CONF:-Bench}" exe web
  : >"$TMP/rows_smoke.tsv"
  exe="$(vf_hid desktop.project_dir)/bin/$conf/net11.0/$(vf_hid_get desktop.exe_name)"
  web="$(vf_hid browser.bundle_release)"; web="${web%/wwwroot}"; web="${VF_SMOKE_WEB_BUNDLE:-${web%/publish}/publish_bench/wwwroot}"
  if [ -f "$exe" ]; then
    vf_run smoke desktop 0 python3 -B "$m/testbed_smoke.py" --host desktop --conf "$conf" --out "$LOGS/verify_framework_smoke_desktop.json"
  else
    vf_missing smoke desktop "$conf 산출물 $exe 없음(Bench 빌드 먼저)"
  fi
  if [ -f "$web/index.html" ]; then
    vf_run smoke web 0 python3 -B "$m/testbed_smoke.py" --host web --bundle "$web" --out "$LOGS/verify_framework_smoke_web.json"
  else
    vf_missing smoke web "웹 번들 $web/index.html 없음(Bench 웹 게시 먼저)"
  fi
  # shellcheck disable=SC2086 # VF_SMOKE_FOLD5_ARGS 는 낱말 나눔이 의도다
  vf_run smoke fold5 0 python3 -B "$m/smoke_fold5.py" --out "$LOGS/verify_framework_smoke_fold5.json" ${VF_SMOKE_FOLD5_ARGS:-}
  vf_rows_rc smoke
}

# 진단 Release 사본 — <desktop.project_dir>/bin/run/vf_live/net11.0 (고정 경로, live 끝에 지운다)
vf_copy_run() {
  local src
  src="$(vf_hid bin)" || return 2
  VF_COPY="$(vf_hid desktop.project_dir)/bin/run/vf_live/net11.0"
  [ "${VF_LIVE_DRYRUN:-0}" = "1" ] && { echo "  [모의] 사본 $src → $VF_COPY"; return 0; }
  [ -d "$src" ] || { echo "  live: 진단 Release 산출물 $src 가 없습니다 — 부재는 통과가 아님(obuild 먼저)"; return 2; }
  rm -rf "${VF_COPY:?}"; mkdir -p "$VF_COPY" && cp -a "$src/." "$VF_COPY/"
}

# 격리 인스턴스 기동 — 성공 시 VF_PID·VF_INFO·VF_DD 설정. rc 0 기동, 3 사용자 파일 가드(WAIT), 2 실패
# D-66: 임시 --data-dir 를 직접 만들고 --profile-dir 는 그 안(<data>/profile)에 둔다. 앱은 --profile-dir 가 있으면 설정을
#   <profile>/settings.json 에 저장하고(App.cs ProfileSettings → ProfileStores.Settings = Directory/settings.json),
#   판정기(c27_judge_common.saved_shell_font)는 info 옆 data-dir 아래 settings.json 을 재귀로 찾는다 → 같은 트리여야 b4.saved 가 맞는다
VF_SEQ=0
vf_launch() {
  local out rc ddw
  VF_SEQ=$((VF_SEQ + 1))
  VF_DD="$LOGS/proddata/vf_live_$$_$VF_SEQ"; VF_PROF="$VF_DD/profile"; mkdir -p "$VF_PROF"
  out="$(cd "$ROOT" && PD_SLOT_OWNER="${PD_SLOT_OWNER:-verify_framework}" bash tools/run_desktop_bg.sh --conf run/vf_live --no-kill -- \
    --remote-control=5992~5998 --multi-instance on --data-dir "$(wslpath -w "$VF_DD")" --profile-dir "$(wslpath -w "$VF_PROF")" "$@" 2>&1)"; rc=$?
  echo "$out" | tail -3 | sed 's/^/    /'
  [ "$rc" -eq 9 ] && return 3
  VF_PID="$(echo "$out" | sed -n 's/^PID=\([0-9]*\).*/\1/p' | head -1)"
  ddw="$(echo "$out" | sed -n 's/^임시 데이터 폴더: //p' | head -1)"
  [ "$rc" -eq 0 ] && [ -n "$VF_PID" ] && [ -n "$ddw" ] || return 2
  VF_DD="$(wslpath -u "$ddw")"; VF_INFO="$VF_DD/remote-control.json"
  for _ in $(seq 60); do [ -s "$VF_INFO" ] && return 0; sleep 1; done
  return 2
}

vf_shutdown() {
  [ -n "${VF_INFO:-}" ] && (cd "$ROOT" && PD_REMOTE_INFO="$VF_INFO" timeout 30 python3 -B tools/pdctl.py app.shutdown >/dev/null 2>&1)
  sleep 3
  if [ -n "${VF_PID:-}" ] && tasklist.exe /FI "PID eq $VF_PID" /NH 2>/dev/null | grep -q " $VF_PID "; then
    taskkill.exe /PID "$VF_PID" /F >/dev/null 2>&1; echo "    자기 PID $VF_PID 강제 종료"  # 자기 PID 만
  fi
  rm -rf "${VF_DD:-/nonexistent}" "${VF_PROF:-/nonexistent}"
  VF_PID=""; VF_INFO=""; VF_DD=""
}

# 원격 부착 판정기 1개 — vf_attach <이름> <통과 rc> <추가 기동 인자(따옴표 한 덩어리)> <명령…>. 명령 안의 @INFO@ 는 연결 정보 경로로 바꾼다
vf_attach() {
  local name="$1" okrcs="$2" extra="$3" a args=() lrc
  shift 3
  if [ "${VF_LIVE_DRYRUN:-0}" = "1" ]; then vf_run live "$name" "$okrcs" "$@"; return; fi
  # shellcheck disable=SC2086 # extra 는 기동 인자 낱말 나눔이 의도다
  vf_launch $extra; lrc=$?
  if [ "$lrc" -ne 0 ]; then
    printf '%s\t%s\t0\t%s\n' "$name" "$lrc" "격리 기동 실패" >>"$TMP/rows_live.tsv"
    echo "  live $name 기동 rc=$lrc"; vf_shutdown; return
  fi
  for a in "$@"; do args+=("${a//@INFO@/$VF_INFO}"); done
  vf_run live "$name" "$okrcs" env PD_REMOTE_INFO="$VF_INFO" "${args[@]}"
  vf_shutdown
}

stage_live() {
  local j="test/framework/judge/scenario_judge.py" dj="test/desktop/judge" dm="test/desktop/measure" o="$LOGS/verify_framework_live" bundle product why
  : >"$TMP/rows_live.tsv"; mkdir -p "$o"
  bundle="$(vf_hid browser.bundle_release)" || { echo "  live: 웹 번들 경로(browser.bundle_release)를 읽지 못했습니다"; return 2; }
  vf_run live scenario_desktop 0 python3 -B "$j" all --host desktop --out "$LOGS/verify_framework_live_desktop.json"
  vf_run live scenario_web 0 python3 -B "$j" all --host web --bundle "$bundle" --out "$LOGS/verify_framework_live_web.json"
  # shellcheck disable=SC2086 # VF_LIVE_ANDROID_ARGS 는 낱말 나눔이 의도다
  vf_run live scenario_android 0 python3 -B "$j" all --host android --out "$LOGS/verify_framework_live_android.json" ${VF_LIVE_ANDROID_ARGS:-}
  why="verify_framework live $(date '+%Y-%m-%dT%H:%M') 격리 인스턴스(임시 data·profile, 화면 밖)"
  if vf_copy_run; then
    vf_attach menu_icons_judge 0,4 "" python3 -B "$dj/menu_icons_judge.py" --info @INFO@ --remote-only --approved "$why" --out "$o/menu_icons_judge.json"
    vf_attach title_tab_icons_judge 0,4 "" python3 -B "$dj/title_tab_icons_judge.py" --info @INFO@ --remote-only --approved "$why" --out "$o/title_tab_icons_judge.json"
    vf_attach effect_level_judge 0,4 "" python3 -B "$dj/effect_level_judge.py" --info @INFO@ --remote-only --approved "$why" --out "$o/effect_level_judge.json"
    vf_attach motion_fallback_judge 0,4 "" python3 -B "$dj/motion_fallback_judge.py" --info @INFO@ --remote-only --approved "$why" --out "$o/motion_fallback_judge.json"
    vf_attach main_font_wheel_judge 0,4 "" python3 -B "$dj/main_font_wheel_judge.py" --info @INFO@ --remote-only --approved "$why" --out "$o/main_font_wheel_judge.json"
    vf_attach retest_tour_catalog 0 "--offscreen-guard on" python3 -B "$dm/retest_tour_catalog.py" \
      --catalog src/xkxk.frameworks.ui.shell/Tour/tour_catalog.json --work "$o/tour_catalog_work" --out "$o/retest_tour_catalog.json"
    vf_attach retest_maximize_pick 0 "" python3 -B "$dm/retest_maximize_pick.py" --out "$o/retest_maximize_pick.json"
    vf_run live d13_theme_text_color 0 python3 -B test/desktop/d13_theme_text_color.py --run-dir "$VF_COPY" --work "$o/d13_work" --out "$o/d13_theme_text_color.json"
    vf_run live main_titlebar_contrast 0 python3 -B "$dj/main_titlebar_contrast.py" --run-dir "$VF_COPY" --out "$o/main_titlebar_contrast.json" \
      --shots "$o/main_titlebar_contrast_shots" --min-idle 0
    [ "${VF_LIVE_DRYRUN:-0}" = "1" ] || rm -rf "$(dirname "${VF_COPY:?}")"
  else
    printf '%s\t2\t0\t%s\n' "remote_judges_9" "진단 Release 사본 없음" >>"$TMP/rows_live.tsv"
  fi
  product="${bundle%/wwwroot}"; product="${VF_WEB_PRODUCT_BUNDLE:-${product%/publish}/publish_product/wwwroot}"  # PD_DIAG=false 게시 위치
  vf_run live retest_tour_catalog_web 0 python3 -B test/web/measure/retest_tour_catalog_web.py --diag "$bundle" \
    --product "$product" --out "$o/retest_tour_catalog_web.json" \
    --shots "$o/retest_tour_catalog_web_shots" --port 5841
  vf_rows_rc live
}

# 요약 JSON — {profile, started, finished, stages:{이름:{rc,log,summary[,judges]}}, contract:{passed,failed}, rc, generated_at}
# 인자: <출력 파일> <profile> <started> <전체 rc> <단계:rc:로그> …   (contract 수치는 이번 실행에 contract 단계가 있을 때만 읽는다)
vf_write_summary() {
  python3 -B - "$LOGS/contract_check.json" "$TMP" "$@" <<'PY'
import json, os, sys, time
cc, tmp, out, profile, started, total = sys.argv[1:7]
stages, ran_contract = {}, False
for item in sys.argv[7:]:
    name, rc, log = item.split(":", 2)
    ran_contract |= name == "contract"
    last = ""
    try:
        with open(log, encoding="utf-8", errors="replace") as f:
            lines = [x.strip() for x in f.read().splitlines() if x.strip() and not x.startswith("== ")]
        last = lines[-1][:300] if lines else ""
    except OSError:
        pass
    stages[name] = {"rc": int(rc), "log": log, "summary": last}
    rows = os.path.join(tmp, "rows_%s.tsv" % name)
    if os.path.isfile(rows):
        with open(rows, encoding="utf-8") as f:
            stages[name]["judges"] = [{"name": c[0], "rc": int(c[1]), "ok": c[2] == "1", "log": c[3]}
                                      for c in (x.rstrip("\n").split("\t") for x in f) if len(c) >= 4]
contract = {}
if ran_contract and os.path.isfile(cc):
    with open(cc, encoding="utf-8-sig") as f:
        d = json.load(f)
    contract = {"passed": d.get("passed"), "failed": d.get("failed")}
now = time.strftime("%Y-%m-%dT%H:%M:%S%z")
s = {"profile": profile, "started": started, "finished": now, "stages": stages, "contract": contract,
     "rc": int(total), "generated_at": now}
with open(out, "w", encoding="utf-8") as f:
    json.dump(s, f, ensure_ascii=False)
    f.write("\n")
PY
}
