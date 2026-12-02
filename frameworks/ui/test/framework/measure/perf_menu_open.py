#!/usr/bin/env python3
# B08 메뉴 열기 측정기 — 진단판 원격 menu.open 으로 메뉴 열기(명령 진입 → 팝업 첫 프레임) p50·p95·max 와 메뉴·모듈 구성 시간을 기록하고 판정한다(D-58: PC 비움 비요구·부하 기록만)
"""
사용:
  python3 -B perf_menu_open.py --host web [--bundle <진단판 wwwroot>] [--port 5833]            (헤드리스, PC 사용 중에도 성능 기록)
  python3 -B perf_menu_open.py --host web --functional                                        (기능 확인, 메뉴당 3회)
  python3 -B perf_menu_open.py --host desktop --conf Release|R2R|Debug                        (run_desktop_bg 화면 밖·임시 데이터 폴더, --conf 필수 — 없으면 rc 2 거부, D-103)
  python3 -B perf_menu_open.py --host desktop|web --budget [--out logs/b20/raw/menu_<host>.json] (B20 예산 판정 — PASS/FAIL)
  python3 -B perf_menu_open.py --self-test                                                    (앱 없음 — 판정 경로 전부)
예산(B20, D-74): 결과의 budget 칸이 메뉴 통합 p95 ≤ --target-ms(50)·모듈 전체 Configure ≤ --modules-target-ms(20)를 판정한다.
값 부재·표본 부족(메뉴당 20 미만)·모듈 기록 없음(count=0, UTODO-0038 → modules_within_target=null)은 FAIL 이다(부재는 통과가 아니다).
측정 조건(UTODO-0039)은 conditions 칸에 남긴다 — 빌드 구성·준비 횟수·시행 수·측정 방식·PC 비움 비요구·메뉴별 load1·cpu_pct(기록만).
흐름: (D-58) PC 비움은 요구하지 않는다 — 웹은 헤드리스 Chromium, 데스크톱은 run_desktop_bg 화면 밖이라 사용자 화면·입력과 겹치지 않는다.
--away-state 를 주면 시작 때 상태를 evidence 에 기록만 한다(record_only). → 기동 → perf.ops op=ui.menu.build(기동 구성값, perf.reset 이
지우므로 먼저 읽음) → perf.reset → 메뉴마다 warmup 회(버림) + n 회 menu.open close=true(사용자가 PC 를 써도 멈추지 않음)
→ perf.ops op=ui.menu. → perf.modules → 판정. p95 는 nearest-rank. 성능은 실측 ms 로만 판정하고 load1·cpu_pct(메뉴별·요약 load)는 기록만 남긴다.
상태: RECORDED(within_target 참·거짓 모두)·WAIT·INVALID(n<20·timed_out>0·값 없음·메뉴 오류)·FUNCTIONAL_PASS·FAIL, --budget 이면 RECORDED 대신 PASS·FAIL
rc: 0=RECORDED/FUNCTIONAL_PASS/PASS 1=FAIL 2=INVALID·기동 실패 3=WAIT(사용자 파일 가드 rc=9, carryover UTODO-0031) 4=포트 거부
결과는 logs/b08_menu_open_<host>.json(기능 실행은 _functional.json) 고정 경로에 덮어쓰고, 원자료는 같은 이름 _raw/ 에 둔다.
"""
import argparse
import datetime
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(UI, "tools"))
import host_identity  # noqa: E402 — 정체성 값 단일 출처(tools/host_identity.json, 없으면 오류 종료)
import perf_baseline_runs as S  # noqa: E402 — 부하·PC 비움 기록만(D-58)
SCHEMA = "perf-menu-open/1"
REJECT_PORTS = (5180, 5220, 5242, 5791)  # 사용자 인스턴스·다른 세션 포트
MIN_N = 20  # RECORDED 에 필요한 메뉴당 최소 시행 수
FUNCTIONAL_N = 3
DEFAULT_MENUS = "shell.mnuFile,shell.mnuWindow,shell.mnuView,shell.mnuSys"
RC = {"RECORDED": 0, "FUNCTIONAL_PASS": 0, "PASS": 0, "FAIL": 1, "INVALID": 2, "WAIT": 3, "REJECT": 4}
MODULES_NOTE = "모듈 기록 없음(count=0 또는 perf.modules recorded=false) — modules_within_target=null, 예산 판정 FAIL(UTODO-0038)"
CONF_REQUIRED = "데스크톱은 --conf(Release|R2R|Debug) 필수 — 판 지정 없이 옛 판을 재지 않도록 기동하지 않고 거부(D-103)"


def nearest_rank(vals, p):
    """nearest-rank 백분위: 정렬 뒤 ceil(p/100·n) 번째 값(1부터). 빈 목록은 None."""
    if not vals:
        return None
    s = sorted(vals)
    return s[max(1, math.ceil(p / 100.0 * len(s))) - 1]


def stats(vals):
    return {"n": len(vals), "p50": nearest_rank(vals, 50), "p95": nearest_rank(vals, 95), "max": max(vals) if vals else None}


def result_of(resp):
    return resp.get("result") if isinstance(resp, dict) and resp.get("ok") else None


def away_check(state, max_age=60):
    """pc_away_monitor.py check 의 rc(0=away 1=present 2=불명)."""
    mon = os.path.join(UI, "test", "desktop", "measure", "pc_away_monitor.py")
    return subprocess.run([sys.executable, "-B", mon, "check", "--state", state, "--max-age", str(max_age)],
                          capture_output=True, text=True).returncode


def run_flow(call, a, log):
    """원격 호출 순서. 반환 raw = {build_ops, reset, menus:{id:[응답]}, menu_load:{id:{load1,cpu_pct}}, ops, modules}."""
    raw = {"build_ops": call("perf.ops", op="ui.menu.build"), "menus": {}, "menu_load": {}}
    raw["reset"] = call("perf.reset")

    def one_menu(m):
        seq = []
        for i in range(a.warmup + a.n):
            r = call("menu.open", id=m, close=True, timeoutMs=a.timeout_ms)
            if i >= a.warmup or not r.get("ok"):
                seq.append(r)
            if not r.get("ok"):
                break  # 메뉴 오류(못 찾음·이미 열림·팝업 없음)는 그 메뉴만 멈춘다
        return seq

    for m in a.menu_list:
        raw["menus"][m], raw["menu_load"][m] = S.with_load(lambda: one_menu(m))  # 부하는 기록만 — 시행을 버리지 않는다(D-58)
        log("menu %s %d건" % (m, len(raw["menus"][m])))
    raw["ops"] = call("perf.ops", op="ui.menu.")
    raw["modules"] = call("perf.modules")
    return raw


def judge(raw, a):
    """raw 와 옵션으로 결과 JSON(스키마 perf-menu-open/1)을 만든다 — 앱 없이 시험 가능한 순수 함수."""
    res = {"schema": SCHEMA, "menus": {}, "pooled": None, "target_ms": a.target_ms, "within_target": None,
           "ops": {}, "modules": None, "modules_within_target": None, "carryover": None, "reason": ""}
    bad, pooled = [], []
    for m in a.menu_list:
        seq = raw["menus"].get(m)
        if seq is None:
            bad.append("%s 미측정" % m)
            continue
        errs = [r.get("error") for r in seq if not r.get("ok")]
        rs = [result_of(r) for r in seq if r.get("ok")]
        vals = [r["first_frame_ms"] for r in rs if isinstance(r.get("first_frame_ms"), (int, float)) and not r.get("timed_out")]
        to = sum(1 for r in rs if r.get("timed_out"))
        st = stats(vals)
        st.update(timed_out=to, samples=vals, errors=errs[:3], opened=sum(1 for r in rs if r.get("opened")),
                  sync_p95=nearest_rank([r["sync_ms"] for r in rs if isinstance(r.get("sync_ms"), (int, float))], 95))
        res["menus"][m] = st
        pooled += vals
        need = FUNCTIONAL_N if a.functional else MIN_N
        if errs:
            bad.append("%s 오류 %s" % (m, str(errs[0])[:120]))
        elif to:
            bad.append("%s timed_out %d" % (m, to))
        elif len(vals) < max(need, a.n if a.functional else need):
            bad.append("%s n=%d<%d" % (m, len(vals), need))
        elif a.functional and st["opened"] != len(rs):
            bad.append("%s opened=false" % m)
    res["pooled"] = stats(pooled)
    res["load"] = S.load_summary(list((raw.get("menu_load") or {}).values()))  # 기록만
    for k, v in (raw.get("menu_load") or {}).items():
        if k in res["menus"]:
            res["menus"][k]["load"] = v
    if res["pooled"]["p95"] is not None:
        res["within_target"] = res["pooled"]["p95"] <= a.target_ms
    for o in (result_of(raw.get("ops")) or []):
        if isinstance(o, dict) and o.get("name"):
            res["ops"][o["name"]] = o
    pre = [o for o in (result_of(raw.get("build_ops")) or []) if isinstance(o, dict) and o.get("name") == "ui.menu.build"]
    if "ui.menu.build" in res["ops"]:
        res["ops"]["ui.menu.build.after_reset"] = res["ops"].pop("ui.menu.build")
    if pre:
        res["ops"]["ui.menu.build"] = dict(pre[0], note="perf.reset 전에 읽은 기동 구성값")
    md = result_of(raw.get("modules"))
    if isinstance(md, dict):
        md.setdefault("build_ms", None)  # D-90 — 프레임워크 선행 초기화(framework_init_ms)·Build 전체(build_ms)를 숨기지 않고 함께 기록(판정은 total_configure_ms)
        md.setdefault("framework_init_ms", None)
        res["modules"] = md
        tc, cnt = md.get("total_configure_ms"), md.get("count")
        if md.get("recorded") and isinstance(cnt, int) and not isinstance(cnt, bool) and cnt >= 1 and num_ok(tc):
            res["modules_within_target"] = tc <= a.modules_target_ms
    if res["modules_within_target"] is None:  # UTODO-0038 — 모듈 기록이 없으면 판정 불가(null)이고 RECORDED 에도 사유를 남긴다
        res["modules_note"] = MODULES_NOTE
    res["conditions"] = conditions(raw, a, res["load"])
    if a.functional:
        miss = [k for k in ("ui.menu.build", "ui.menu.refresh") if k not in res["ops"]]
        if not (md and md.get("recorded") and isinstance(md.get("build_ms"), (int, float))):
            bad.append("perf.modules recorded=false 또는 build_ms 없음")
        if miss:
            bad.append("조작 기록 없음 %s" % ",".join(miss))
        if raw.get("pageerror"):
            bad.append("pageerror %d" % raw["pageerror"])
        res.update(status="FAIL" if bad else "FUNCTIONAL_PASS", reason="; ".join(bad) or "기능 확인 통과")
    else:
        res.update(status="INVALID" if bad else "RECORDED", reason="; ".join(bad) or "기록 완료(목표 후보 대비 within_target 표기)")
    res["budget"] = budget(res, a)
    if getattr(a, "budget", False) and res["status"] == "RECORDED":  # --budget: 예산 판정으로 상태를 정한다(INVALID 는 그대로)
        res["status"] = res["budget"]["result"]
        res["reason"] = "; ".join(res["budget"]["reasons"]) or "예산 통과(메뉴 p95·모듈 Configure)"
    return res


def num_ok(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def conditions(raw, a, load):
    """UTODO-0039·D-74 측정 조건 — 결과와 함께 남긴다. 부하는 기록만 하고 시행 무효·결과 선택에 쓰지 않는다."""
    ml = raw.get("menu_load") or {}
    return {"host": a.host, "build_conf": a.conf if a.host == "desktop" else "Release(진단판 bundle)",
            "bundle": a.bundle if a.host == "web" else None, "build": a.build, "warmup": a.warmup, "n": a.n,
            "n_total": a.n * len(a.menu_list), "menus": list(a.menu_list), "functional": a.functional,
            "measure_mode": S.MEASURE_MODE[a.host], "pc_away_required": S.PC_AWAY_REQUIRED, "p95_method": "nearest-rank",
            "target_ms": a.target_ms, "modules_target_ms": a.modules_target_ms, "timeout_ms": a.timeout_ms,
            "load1": [dict(menu=m, **{k: (ml.get(m) or {}).get(k) for k in ("load1", "cpu_pct")}) for m in a.menu_list],
            "cpu_pct": (load or {}).get("cpu_pct_median"), "load_note": "기록만(D-58)"}


def budget(res, a):
    """B20 예산 판정(D-74) — 메뉴 통합 p95 ≤ target_ms, 모듈 전체 Configure ≤ modules_target_ms. 부재·표본 부족·INVALID 는 FAIL."""
    p95, n, need = res["pooled"]["p95"], res["pooled"]["n"], MIN_N * len(a.menu_list)
    tc = (res.get("modules") or {}).get("total_configure_ms")
    why = []
    if res["status"] not in ("RECORDED", "FUNCTIONAL_PASS"):
        why.append("측정 무효(%s)" % res["status"])
    if not num_ok(p95):
        why.append("메뉴 p95 없음")
    elif p95 > a.target_ms:
        why.append("메뉴 p95 %.1fms > %gms" % (p95, a.target_ms))
    if n < need:
        why.append("메뉴 표본 n=%d<%d" % (n, need))
    menu = "FAIL" if why else "PASS"
    if res["modules_within_target"] is None:
        why.append("모듈 기록 없음(count=0) — 판정 불가")
    elif res["modules_within_target"] is False:
        why.append("모듈 Configure %.1fms > %gms" % (tc, a.modules_target_ms))
    mods = "PASS" if res["modules_within_target"] is True else "FAIL"
    return {"p95_ms": p95, "n": n, "n_required": need, "menu_limit_ms": a.target_ms, "menu_result": menu,
            "modules_total_configure_ms": tc, "modules_count": (res.get("modules") or {}).get("count"),
            "framework_init_ms": (res.get("modules") or {}).get("framework_init_ms"), "build_ms": (res.get("modules") or {}).get("build_ms"),
            "modules_limit_ms": a.modules_target_ms, "modules_within_target": res["modules_within_target"], "modules_result": mods,
            "result": "PASS" if menu == "PASS" and mods == "PASS" else "FAIL", "reasons": why}


def write_json(p, v):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, indent=1)


def execute(a, launch, away, log=print):
    """포트 → 비움 기록(선택) → 기동 → 흐름 → 판정. (결과, rc) 를 돌려주고 결과 파일·원자료를 쓴다. launch·away 는 주입(자기시험용)."""
    base = {"schema": SCHEMA, "host": a.host, "build": a.build, "functional": a.functional, "n": a.n, "warmup": a.warmup,
            "started": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "load1": None,
            "pc_away_required": S.PC_AWAY_REQUIRED, "measure_mode": S.MEASURE_MODE[a.host], "evidence": []}
    try:
        base["load1"] = round(os.getloadavg()[0], 2)  # 참고 기록만(부하로 무효 처리하지 않는다)
    except OSError:
        pass
    if a.host == "web" and a.port in REJECT_PORTS:
        return dict(base, status="REJECT", reason="포트 %d 거부(사용자 인스턴스·다른 세션 포트)" % a.port), RC["REJECT"]
    if a.host == "desktop" and not a.conf:  # D-103 — 기동·결과 파일 쓰기 없이 거부(직전 결과를 덮지 않는다)
        return dict(base, status="INVALID", reason=CONF_REQUIRED), RC["INVALID"]
    out = a.out
    S.away_record(lambda: (away(), "pc_away_monitor check rc"), a.away_state, base["evidence"])  # 기록만 — 비움이 아니어도 띄워 잰다(D-58)
    raw = None
    with launch(a, log) as (call, meta):
        if call is not None:
            raw = run_flow(call, a, log)
    if raw is None:
        res = dict(base, **meta)
        res.setdefault("status", "INVALID")
    else:
        raw["pageerror"] = meta.get("pageerror", 0)  # 브라우저를 닫은 뒤 채워진다
        stem = os.path.splitext(out)[0] + "_raw"
        for k in ("build_ops", "reset", "menus", "ops", "modules"):
            write_json(os.path.join(stem, k + ".json"), raw.get(k))
        res = dict(base, **judge(raw, a))
        res.update(meta=meta, raw=stem)
    if res.get("status") == "REJECT":
        return res, RC["REJECT"]
    write_json(out, res)
    log("결과 %s — %s → %s" % (res["status"], res.get("reason", ""), out))
    return res, RC.get(res["status"], 2)


def parse(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", choices=["web", "desktop"], default="web")
    ap.add_argument("--bundle", default=host_identity.path("browser.bundle_release"))
    ap.add_argument("--port", type=int, default=5833)
    ap.add_argument("--conf", default=None, help="데스크톱 구성(run_desktop_bg.sh --conf). desktop 은 필수 — 없으면 rc 2(D-103)")
    ap.add_argument("--n", type=int, default=None, help="메뉴당 시행 수(기본 20, --functional 은 3)")
    ap.add_argument("--warmup", type=int, default=2)
    ap.add_argument("--menus", default=DEFAULT_MENUS)
    ap.add_argument("--target-ms", type=float, default=50.0, help="메뉴 열기 p95 목표 후보")
    ap.add_argument("--modules-target-ms", type=float, default=20.0, help="모듈 구성 합계 목표 후보")
    ap.add_argument("--timeout-ms", type=int, default=1000)
    ap.add_argument("--away-state", default=None, help="주면 PC 비움 상태를 기록만 한다(D-58, 측정 조건 아님)")
    ap.add_argument("--functional", action="store_true", help="메뉴당 3회 기능 확인")
    ap.add_argument("--budget", action="store_true", help="B20 예산 판정 — RECORDED 대신 budget.result(PASS/FAIL)로 상태·rc 를 정한다")
    ap.add_argument("--out")
    ap.add_argument("--build", default="", help="빌드 식별(커밋 등)")
    ap.add_argument("--by", default=os.environ.get("PD_SLOT_OWNER", "perf_menu_open"))
    ap.add_argument("--shots", default=os.path.join(UI, "logs", "b08_menu_open_shots"))
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    a.n = a.n if a.n is not None else (FUNCTIONAL_N if a.functional else MIN_N)
    a.menu_list = [m.strip() for m in a.menus.split(",") if m.strip()]
    a.out = os.path.abspath(a.out or os.path.join(UI, "logs", "b08_menu_open_%s%s.json" % (a.host, "_functional" if a.functional else "")))
    return a


def main(argv=None):
    a = parse(argv)
    if a.self_test:
        from perf_menu_open_selftest import self_test
        return self_test()
    import perf_menu_open_hosts as hosts
    res, rc = execute(a, hosts.launch, lambda: away_check(a.away_state))
    if rc == RC["REJECT"] or res.get("reason") == CONF_REQUIRED:
        print(res["reason"])
    return rc


if __name__ == "__main__":
    sys.exit(main())
