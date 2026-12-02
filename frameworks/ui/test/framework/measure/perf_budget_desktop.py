#!/usr/bin/env python3
# B20 데스크톱 성능 예산 측정기 — PERF-11(분리창 첫 프레임)·PERF-12-rel(등록 창 열기 대 기준판 직접 열기)·PERF-12-effect(효과 켬/끔)를 화면 밖에서 재고 판정한다(D-58·D-69·D-80)
"""
사용
  python3 -B perf_budget_desktop.py [--mode all|perf11|rel|effect] [--n 20] [--warmup 2] [--rounds 2] [--conf Work]
                                    [--base-commit 25c31b6] [--base-exe <캐시 exe>] [--port 5871] [--by <슬롯 소유자>] [--out <json>]
  python3 -B perf_budget_desktop.py --self-test        (앱 없이 계산·경계·흐름 — perf_budget_desktop_selftest.py)
측정(D-58: pc_away_required=false — PC 비움을 요구하지 않는다. 앱은 화면 밖 --bg-pos auto·임시 --data-dir 이라 사용자 화면·입력과 겹치지 않는다)
  회차(rounds)마다 ① 현재판(tools/run_desktop_bg.sh --conf <conf>) 1개를 띄워
     PERF-11  (정본 03_PoC_UI_합격기준_Mars실측.md:252) 열린 form 문서를 docs.sdi on=true 로 분리 → sdi.host.firstframe(OnOpened → 첫 프레임)
              1건/시행, 콜드 포함 전체(예열 버리지 않음) p95 ≤200ms, n≥20. sdi.host.open(생성 → OnOpened)·회차별 합은 reference 에 참고 기록
     PERF-12-rel(현재판 쪽)  docs.open kind=grid(창 레지스트리 경유 = 등록 창 열기) → doc.open.grid 1건/시행
     PERF-12-effect  motion 을 --motion(기본 subtle)으로 덮어쓰고 motion.open=<--effect>/none 을 번갈아 doc.open.grid, finally 원복
  ② 기준판(25c31b6, perf_baseline.py --prepare-only 캐시의 Work 판 exe)을 같은 인자로 띄워 docs.open kind=grid(직접 열기) → doc.open.grid
  판정: PERF-12-rel  현재판 p95 ≤ 기준판 p95 ×1.05 · PERF-12-effect  켬 p95 ≤ 끔 p95 ×1.15 (각 n≥20, 세션마다 처음 warmup 회는 버림)
  부하(load1·cpu_pct)는 시행마다 conditions 에 기록만 한다(시행 무효·골라 쓰기 없음, D-74). 동결 도구 test/perf/measure/* 는 고치지 않는다.
결과 JSON(키는 b20_gate AC-1013·AC-1014 와 perf_budget_judge 가 읽는 이름)
  {schema, tool, status, pc_away_required:false, measure_mode:offscreen, offscreen:true,
   perf11:{id:PERF-11, metric, status, p95_ms, n, limit_ms, offscreen, samples, conditions},
   open_rel:{id:PERF-12-rel-desktop, metric:doc.open.grid, status, base_commit, target_p95_ms, base_p95_ms, n_target, n_base, ratio, limit_ratio, samples_target, samples_base, conditions},
   effect:{id:PERF-12-effect-desktop, status, on_p95_ms, off_p95_ms, n_on, n_off, ratio, limit_ratio, motion, samples_on, samples_off, conditions},
   sessions:[기동 meta], errors:[]}
  conditions = {build_conf, warmup, n, measure_mode, pc_away_required:false, load1:[시행별], cpu_pct:[시행별], load_summary}
rc: 0=모두 PASS 1=FAIL 있음 2=MISSING(표본 부족·기동 실패·기준판 캐시 없음 — 부재는 통과가 아니다)
"""
import argparse
import datetime
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import perf_budget_desktop_lib as L  # noqa: E402

SCHEMA = "perf-budget-desktop/1"
MODES = {"all": ("perf11", "rel", "effect"), "perf11": ("perf11",), "rel": ("rel",), "effect": ("effect",)}


class Abort(Exception):
    pass


def ok_result(r):
    return r.get("result") if isinstance(r, dict) and r.get("ok") else None


def trial(call, sleep):
    """문서 1개 열기 시행 1회의 doc.open.grid(ms). 기록이 정확히 1건이 아니면 None(표본에서 빠지고 n 이 줄어 MISSING 으로 드러난다)."""
    call("docs.close", all=True)
    sleep(0.5)
    call("perf.reset")
    r = call("docs.open", kind="grid", count=1)
    if not (isinstance(r, dict) and r.get("ok")):
        return None
    call("wait.for", docCount=1, timeout=20000)
    sleep(0.8)
    return L.single(ok_result(call("perf.ops", op="doc.open.grid")), "doc.open.grid")


def trial_sdi(call, sleep):
    """PERF-11 시행 1회 — 정본 정의(03_PoC_UI_합격기준_Mars실측.md:252) 그대로 열린 문서를 원격 docs.sdi on=true 로 분리하고
    sdi.host.firstframe(OnOpened → 첫 프레임)을 판정값으로, sdi.host.open(생성 → OnOpened)을 참고값으로 받는다(perf_dock_float 절차)."""
    call("docs.redock", all=True)
    call("docs.close", all=True)
    sleep(0.3)
    call("docs.open", kind="form", count=1)
    call("wait.for", docCount=1, timeout=20000)
    sleep(0.3)
    call("perf.reset")
    r = call("docs.sdi", on=True)
    sleep(1.5)
    ops = ok_result(call("perf.ops", op="sdi.host.")) if isinstance(r, dict) and r.get("ok") else None
    call("docs.redock", all=True)
    return L.single(ops, "sdi.host.firstframe"), L.single(ops, "sdi.host.open", "sync_p50_ms")


def collect(fn, k, warmup):
    """(값, 부하, 참고값) — fn 이 (값, 참고값) 을 돌려주면 참고값을 따로 모은다. 처음 warmup 회는 버린다."""
    vals, loads, refs = [], [], []
    for i in range(warmup + k):
        v, ld = L.S.with_load(fn)
        if i >= warmup:
            if isinstance(v, tuple):
                v, ref = v
                refs.append(ref)
            vals.append(v)
            loads.append(ld)
    return vals, loads, refs


def effect_set(call, key, value):
    r = ok_result(call("style.effect.set", key=key, value=value)) or {}
    if not r.get("applied"):
        raise Abort("%s=%s 적용 안 됨: %s" % (key, value, r))


def motion_ms(call):
    ms = ((ok_result(call("style.state")) or {}).get("resources") or {}).get("PdStyleMotionMs")
    try:
        return float(ms)
    except (TypeError, ValueError):
        return 0.0


def measure_effect(call, sleep, k, warmup, a, motion):
    """motion 덮어쓰기 → 켬/끔 교대 측정 → finally 원복(perf_motion_open 과 같은 절차, PC 비움 전제 없음)."""
    st = ok_result(call("style.state")) or {}
    before = (st.get("overrides") or {}).get("motion") or ""
    motion.update(override=a.motion, before_override=before or None)
    on, off, loads = [], [], []
    try:
        effect_set(call, "motion", a.motion)
        motion["applied_ms"] = motion_ms(call)
        if motion["applied_ms"] <= 0:
            raise Abort("motion=%s 의 적용 재생 시간이 0ms — 효과가 재생되지 않는다" % a.motion)
        for i in range(warmup + k):
            for arm in (("on", "off") if i % 2 else ("off", "on")):
                effect_set(call, "motion.open", a.effect if arm == "on" else "none")
                effect_set(call, "motion.close", "none")  # 앞 시행의 닫기 효과가 다음 열기에 겹치지 않게
                v, ld = L.S.with_load(lambda: trial(call, sleep))
                if i >= warmup:
                    (on if arm == "on" else off).append(v)
                    loads.append(ld)
    finally:
        for key in ("motion.open", "motion.close"):
            call("style.effect.set", key=key, value="")
        call("style.effect.set", key="motion", value=before)
        motion["restored"] = True
        motion["restored_ms"] = motion_ms(call)
    return on, off, loads


def execute(a, launch=L.launch, resolve_base=L.base_exe_from_cache, sleep=time.sleep, log=print):
    modes = MODES[a.mode]
    k = int(math.ceil(a.n / float(a.rounds)))
    res = {"schema": SCHEMA, "tool": "perf_budget_desktop", "status": None, "started": now(), "mode": a.mode, "n": a.n,
           "warmup": a.warmup, "rounds": a.rounds, "conf": a.conf, "pc_away_required": L.S.PC_AWAY_REQUIRED,
           "measure_mode": L.S.MEASURE_MODE["desktop"], "offscreen": True, "base_commit": a.base_commit, "sessions": [], "errors": []}
    acc = {x: [] for x in ("p11", "p11_ld", "p11_ref", "rt", "rt_ld", "rb", "rb_ld", "on", "off", "eff_ld")}
    motion = {}
    base_exe = None
    if "rel" in modes:
        base_exe, why = (a.base_exe, "지정") if a.base_exe else resolve_base(a.base_commit)
        res.update(base_exe=base_exe, base_exe_source=why)
        if not base_exe:
            res["errors"].append(why)
    tag = time.strftime("%H%M%S")
    for r in range(a.rounds):
        with launch("target", None, a.conf, a.port, a.by, log, tag) as (call, meta):
            meta["round"] = r + 1
            res["sessions"].append(meta)  # 같은 객체 — 종료 뒤 killed·data_dir_removed 가 채워진다
            if call is None:
                res["errors"].append("현재판 기동 실패: %s" % meta.get("reason"))
                break
            if "perf11" in modes:
                v, ld, ref = collect(lambda: trial_sdi(call, sleep), k, 0)  # 정본: 콜드 포함 전체(all) — 예열을 버리지 않는다
                acc["p11"] += v
                acc["p11_ld"] += ld
                acc["p11_ref"] += ref
            if "rel" in modes:
                v, ld, _ = collect(lambda: trial(call, sleep), k, a.warmup)
                acc["rt"] += v
                acc["rt_ld"] += ld
            if "effect" in modes:
                try:
                    on, off, ld = measure_effect(call, sleep, k, a.warmup, a, motion)
                    acc["on"] += on
                    acc["off"] += off
                    acc["eff_ld"] += ld
                except Abort as e:
                    res["errors"].append("효과 측정 중단: %s" % e)
        if "rel" in modes and base_exe:
            with launch("base", base_exe, "Work", a.port + 1, a.by, log, tag) as (call, meta):
                meta["round"] = r + 1
                res["sessions"].append(meta)
                if call is None:
                    res["errors"].append("기준판 기동 실패: %s" % meta.get("reason"))
                    break
                v, ld, _ = collect(lambda: trial(call, sleep), k, a.warmup)
                acc["rb"] += v
                acc["rb_ld"] += ld
    blocks = []
    if "perf11" in modes:
        res["perf11"] = L.perf11_block(acc["p11"], acc["p11_ld"], a.conf, 0, a.n, min_n=a.n, ref_open=acc["p11_ref"])
        blocks.append(res["perf11"])
    if "rel" in modes:
        res["open_rel"] = L.open_rel_block(acc["rt"], acc["rb"], acc["rt_ld"], acc["rb_ld"], "target=%s base=Work(캐시)" % a.conf,
                                           a.warmup, a.n, a.base_commit, min_n=a.n)
        blocks.append(res["open_rel"])
    if "effect" in modes:
        res["effect"] = L.effect_block(acc["on"], acc["off"], acc["eff_ld"], a.conf, a.warmup, a.n, motion, min_n=a.n)
        blocks.append(res["effect"])
    res["host"] = "desktop"
    res["budget"] = L.budget(res)  # 종합 판정기(perf_budget_judge) 입력 — 판정 id 별 유효 표본·p95
    res["status"], rc = L.overall(blocks)
    if res["errors"] and rc == 0:
        res["status"], rc = "MISSING", 2
    res["finished"] = now()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    log(json.dumps({"tool": res["tool"], "status": res["status"], "out": a.out,
                    "blocks": {b["id"]: b["status"] for b in blocks}, "errors": res["errors"][:3]}, ensure_ascii=False))
    return res, rc


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def parse(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=sorted(MODES), default="all")
    ap.add_argument("--n", type=int, default=20, help="판정 표본 하한이자 목표 시행 수(20 미만은 거부)")
    ap.add_argument("--warmup", type=int, default=2, help="세션마다 버리는 처음 시행 수")
    ap.add_argument("--rounds", type=int, default=2, help="현재판·기준판 세션을 번갈아 띄우는 회차 수")
    ap.add_argument("--conf", default="Work", help="현재판 구성(기준판 캐시가 Work 라 기본 Work)")
    ap.add_argument("--base-commit", default="25c31b6")
    ap.add_argument("--base-exe", default=None, help="기준판 exe(WSL 경로) — 없으면 perf_baseline 캐시에서 찾는다")
    ap.add_argument("--effect", default="fadeZoom")
    ap.add_argument("--motion", default="subtle", help="측정 동안 덮어쓸 재생 시간 키(motion) 값 — 0ms 가 아닌 값")
    ap.add_argument("--port", type=int, default=5871, help="현재판 원격 포트(기준판은 +1). 5180·5220·5242·5791 거부")
    ap.add_argument("--by", default=os.environ.get("PD_SLOT_OWNER", "perf_budget_desktop"), help="run_desktop_bg 슬롯 소유자")
    ap.add_argument("--out", default=os.path.join(L.UI, "logs", "b20", "raw", "perf_budget_desktop.json"))
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    a.out = os.path.abspath(a.out)
    return a


def main(argv=None):
    a = parse(argv)
    if a.self_test:
        from perf_budget_desktop_selftest import self_test
        return self_test()
    if a.n < 20 or a.rounds < 1 or a.warmup < 0:
        print("--n 은 20 이상, --rounds 1 이상, --warmup 0 이상")
        return 2
    if a.port in L.REJECT_PORTS or a.port + 1 in L.REJECT_PORTS:
        print("포트 %d·%d 중 거부 포트가 있다 %s" % (a.port, a.port + 1, L.REJECT_PORTS))
        return 2
    return execute(a)[1]


if __name__ == "__main__":
    sys.exit(main())
