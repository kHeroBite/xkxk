#!/usr/bin/env python3
# B20 데스크톱 성능 예산 측정기 자기시험 — 앱 없이 p95·비율·경계·MISSING·결과 키·흐름(가짜 원격 앱)·motion 원복을 확인한다(rc=0 통과)
"""
사용: python3 -B perf_budget_desktop_selftest.py   또는   python3 -B perf_budget_desktop.py --self-test
앱·run_desktop_bg·tasklist 를 쓰지 않는다. 가짜 원격 앱(FakeApp)이 docs.open·perf.ops·style.* 에 응답하고, 기동부(launch)는 주입한다.
결과 파일은 임시 폴더에만 쓰고 지운다.
"""
import contextlib
import json
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import perf_budget_desktop as M  # noqa: E402
import perf_budget_desktop_lib as L  # noqa: E402


class FakeApp:
    """원격 명령에 응답하는 가짜 앱. ms[이름] = 시행마다 돌려줄 값(목록을 순환). applied=False 면 효과 덮어쓰기 실패."""

    def __init__(self, ms, motion_ms=150, applied=True, record=1):
        self.ms, self.motion_ms, self.applied, self.record = ms, motion_ms, applied, record
        self.i, self.over, self.last, self.log = {}, {"motion": "slow"}, None, []

    def __call__(self, cmd, **a):
        self.log.append((cmd, a))
        if cmd == "docs.sdi":
            self.last = "sdi.host.firstframe"
            return {"ok": True, "result": {}}
        if cmd == "docs.open":
            self.last = "doc.open.grid"
            if self.over.get("motion.open") not in (None, "", "none"):
                self.last = "doc.open.grid#on"
            return {"ok": True, "result": []}
        if cmd == "perf.ops":
            key = self.last or ""
            vals = self.ms.get(key, [])
            n = self.i.get(key, 0)
            self.i[key] = n + 1
            v = vals[n % len(vals)] if vals else None
            if v is None:
                return {"ok": True, "result": []}
            if key.startswith("sdi."):  # 원격 op 는 접두 "sdi.host." — firstframe·open 두 건
                return {"ok": True, "result": [{"name": "sdi.host.firstframe", "count": self.record, "frame_p50_ms": v},
                                               {"name": "sdi.host.open", "count": self.record, "sync_p50_ms": 40.0}]}
            return {"ok": True, "result": [{"name": a["op"], "count": self.record, "frame_p50_ms": v}]}
        if cmd == "style.state":
            return {"ok": True, "result": {"overrides": dict(self.over), "resources": {"PdStyleMotionMs": self.motion_ms}}}
        if cmd == "style.effect.set":
            if a["value"]:
                self.over[a["key"]] = a["value"]
            else:
                self.over.pop(a["key"], None)
            return {"ok": True, "result": {"applied": self.applied or a["value"] in ("", "slow")}}
        return {"ok": True, "result": {}}


def fake_launch(apps, fail=()):
    @contextlib.contextmanager
    def launch(which, exe, conf, port, by, log, tag):
        if which in fail:
            yield None, {"which": which, "reason": "가짜 기동 실패"}
            return
        meta = {"which": which, "pid": 4242, "port": port, "temp_data_dir": True}
        try:
            yield apps[which], meta
        finally:
            meta["data_dir_removed"] = True  # 실제 기동부처럼 종료 뒤에 채운다
    return launch


def args(td, **kw):
    a = M.parse(["--out", os.path.join(td, "r.json")])
    for k, v in kw.items():
        setattr(a, k, v)
    return a


def run(td, apps, fail=(), resolve=lambda c: ("/x/base.exe", "cache hit"), **kw):
    return M.execute(args(td, **kw), launch=fake_launch(apps, fail), resolve_base=resolve, sleep=lambda s: None, log=lambda *x: None)


def self_test():
    cases = []

    def case(name, ok):
        cases.append((name, bool(ok)))

    nr = L.nearest_rank
    case("nearest-rank p95(1..20)=19", nr(list(range(1, 21))) == 19)
    case("nearest-rank p95(1..100)=95", nr(list(range(1, 101))) == 95)
    case("D-87 nearest-rank ceil(0.95n) — n=21 은 20번째·n=1 은 그 값", nr(list(range(1, 22))) == 20 and nr([7.0]) == 7.0)
    case("None·NaN·inf·bool 는 표본 아님", L.clean([1, None, float("nan"), float("inf"), True, "3", 2.5]) == [1.0, 2.5])
    case("빈 표본 p95 None", nr([]) is None)
    case("PERF-11 경계 200 PASS", L.judge_abs([200.0] * 20, 200.0, 20)["status"] == "PASS")
    case("PERF-11 200.1 FAIL", L.judge_abs([200.1] * 20, 200.0, 20)["status"] == "FAIL")
    case("PERF-11 n=19 MISSING", L.judge_abs([1.0] * 19, 200.0, 20)["status"] == "MISSING")
    case("PERF-11 inf 만 MISSING", L.judge_abs([float("inf")] * 20, 200.0, 20)["status"] == "MISSING")
    case("상대 ×1.05 경계 PASS", L.judge_ratio([105.0] * 20, [100.0] * 20, 1.05, 20)["status"] == "PASS")
    case("상대 ×1.05 초과 FAIL", L.judge_ratio([105.2] * 20, [100.0] * 20, 1.05, 20)["status"] == "FAIL")
    case("효과 ×1.15 경계 PASS", L.judge_ratio([115.0] * 20, [100.0] * 20, 1.15, 20)["status"] == "PASS")
    case("효과 ×1.15 초과 FAIL", L.judge_ratio([115.2] * 20, [100.0] * 20, 1.15, 20)["status"] == "FAIL")
    case("기준 0 MISSING", L.judge_ratio([1.0] * 20, [0.0] * 20, 1.05, 20)["status"] == "MISSING")
    case("기준 표본 19 MISSING", L.judge_ratio([1.0] * 20, [1.0] * 19, 1.05, 20)["status"] == "MISSING")
    case("target 만 있음 MISSING", L.judge_ratio([1.0] * 20, [], 1.05, 20)["status"] == "MISSING")
    case("비율 값", L.judge_ratio([110.0] * 20, [100.0] * 20, 1.15, 20)["ratio"] == 1.1)
    case("overall PASS·FAIL·MISSING", L.overall([{"status": "PASS"}]) == ("PASS", 0) and L.overall([{"status": "PASS"}, {"status": "FAIL"}])
         == ("FAIL", 1) and L.overall([{"status": "FAIL"}, {"status": "MISSING"}]) == ("MISSING", 2) and L.overall([]) == ("MISSING", 2))
    case("single 1건만", L.single([{"name": "a", "count": 1, "frame_p50_ms": 3}], "a") == 3.0
         and L.single([{"name": "a", "count": 2, "frame_p50_ms": 3}], "a") is None and L.single(None, "a") is None)
    try:
        L.kill_cmd(0)
        bad_pid = False
    except ValueError:
        bad_pid = True
    case("kill_cmd 자기 PID 만(/PID, /IM 없음)", bad_pid and L.kill_cmd(12) == ["taskkill.exe", "/PID", "12", "/F"])
    cond = L.conditions("Work", 2, 20, [{"load1": 3.0, "cpu_pct": 40.0}, {"load1": 9.0, "cpu_pct": None}])
    case("conditions 키(D-74)", set(("build_conf", "warmup", "n", "measure_mode", "pc_away_required", "load1", "cpu_pct")) <= set(cond)
         and cond["pc_away_required"] is False and cond["measure_mode"] == "offscreen" and cond["load1"] == [3.0, 9.0])

    with tempfile.TemporaryDirectory() as td:
        target = FakeApp({"sdi.host.firstframe": [150.0, 180.0], "doc.open.grid": [100.0], "doc.open.grid#on": [110.0]})
        base = FakeApp({"doc.open.grid": [100.0]})
        res, rc = run(td, {"target": target, "base": base})
        saved = json.load(open(os.path.join(td, "r.json"), encoding="utf-8"))
        p, o, e = saved["perf11"], saved["open_rel"], saved["effect"]
        case("흐름 PASS rc=0", rc == 0 and saved["status"] == "PASS")
        case("perf11 키(AC-1013)", p["offscreen"] is True and p["n"] == 20 and p["p95_ms"] == 180.0 and p["metric"] == "sdi.host.firstframe"
             and len(p["samples"]) == 20 and p["conditions"]["pc_away_required"] is False)
        case("open_rel 키(AC-1014)", o["base_commit"] == "25c31b6" and o["n_base"] == 20 and o["n_target"] == 20
             and o["target_p95_ms"] == 100.0 and o["base_p95_ms"] == 100.0 and len(o["samples_base"]) == 20)
        case("effect 키(AC-1014)", e["n_on"] == 20 and e["n_off"] == 20 and e["on_p95_ms"] == 110.0 and e["off_p95_ms"] == 100.0
             and e["status"] == "PASS" and len(e["conditions"]["load1"]) == 40)
        case("상위 pc_away_required false·offscreen", saved["pc_away_required"] is False and saved["offscreen"] is True)
        case("세션 4개(회차 2 × 현재·기준)·종료 뒤 정리 기록", [s["which"] for s in saved["sessions"]] == ["target", "base", "target", "base"]
             and all(s.get("data_dir_removed") is True and s.get("round") for s in saved["sessions"]))
        ref = p["reference"]
        case("참고 sdi.host.open·합 기록(판정 아님)", ref["sdi.host.open"]["samples"] == [40.0] * 20 and ref["sdi.host.open"]["p95_ms"] == 40.0
             and ref["open_plus_firstframe"]["p95_ms"] == 220.0 and p["judged_metric"] == "sdi.host.firstframe")
        case("PERF-11 정의 근거·docs.sdi·콜드 포함(예열 0)", p["definition_source"].endswith("03_PoC_UI_합격기준_Mars실측.md:252")
             and p["trigger"] == "docs.sdi on=true" and p["conditions"]["warmup"] == 0
             and sum(1 for c, _ in target.log if c == "docs.sdi") == 20)
        bg = saved["budget"]
        case("budget 키(odev-5 규약)", saved["host"] == "desktop" and bg["PERF-11"]["values_ms"] == p["samples"]
             and bg["PERF-11"]["p95_ms"] == 180.0 and bg["PERF-12-rel-desktop"]["base_commit"] == "25c31b6"
             and len(bg["PERF-12-rel-desktop"]["base_values_ms"]) == 20 and bg["PERF-12-effect-desktop"]["on_p95_ms"] == 110.0
             and bg["PERF-12-effect-desktop"]["n_invalid"] == 0)
        case("motion 원복(덮어쓰기 해제·이전 값 복귀)", target.over == {"motion": "slow"} and e["motion"]["restored"] is True
             and e["motion"]["before_override"] == "slow" and e["motion"]["applied_ms"] == 150.0)
        warm = sum(1 for c, a in base.log if c == "docs.open")
        case("예열 버림(세션당 2회)", warm == 2 * (10 + 2))

        slow = FakeApp({"sdi.host.firstframe": [250.0], "doc.open.grid": [120.0], "doc.open.grid#on": [200.0]})
        res, rc = run(td, {"target": slow, "base": FakeApp({"doc.open.grid": [100.0]})})
        case("한도 초과 FAIL rc=1", rc == 1 and res["perf11"]["status"] == "FAIL" and res["open_rel"]["status"] == "FAIL"
             and res["effect"]["status"] == "FAIL")

        res, rc = run(td, {"target": FakeApp({"doc.open.grid": [100.0]})}, resolve=lambda c: (None, "기준판 캐시 없음"), mode="rel")
        case("기준판 캐시 없음 MISSING rc=2", rc == 2 and res["open_rel"]["status"] == "MISSING" and res["errors"])

        res, rc = run(td, {"target": target}, fail=("target",), mode="perf11")
        case("기동 실패 MISSING rc=2", rc == 2 and res["perf11"]["n"] == 0 and res["perf11"]["status"] == "MISSING")

        two = FakeApp({"sdi.host.firstframe": [100.0]}, record=2)
        res, rc = run(td, {"target": two}, mode="perf11")
        case("기록 2건 시행은 표본 아님 → MISSING·n_invalid", rc == 2 and res["perf11"]["n"] == 0
             and res["budget"]["PERF-11"]["n_invalid"] == 20 and res["budget"]["PERF-11"]["values_ms"] == [])

        nomo = FakeApp({"doc.open.grid": [100.0]}, motion_ms=0)
        res, rc = run(td, {"target": nomo}, mode="effect")
        case("재생 시간 0ms → 효과 MISSING·원복", rc == 2 and res["effect"]["status"] == "MISSING" and nomo.over == {"motion": "slow"})

        bad = FakeApp({"doc.open.grid": [100.0]}, applied=False)
        res, rc = run(td, {"target": bad}, mode="effect")
        case("효과 적용 실패 → MISSING·원복", rc == 2 and res["errors"] and bad.over == {"motion": "slow"})

        case("기본 인자 n=20·Work·25c31b6·포트 거부 밖", args(td).n == 20 and args(td).conf == "Work"
             and args(td).base_commit == "25c31b6" and args(td).port not in L.REJECT_PORTS and math.isfinite(args(td).port))
    case("n<20 거부 rc=2", M.main(["--n", "19", "--out", os.path.join(tempfile.gettempdir(), "x_never.json")]) == 2)
    case("거부 포트 rc=2", M.main(["--port", "5241", "--out", os.path.join(tempfile.gettempdir(), "x_never.json")]) == 2)

    bad = [n for n, ok in cases if not ok]
    for n, ok in cases:
        print(("OK  " if ok else "BAD ") + n)
    print("self-test %s %d/%d" % ("PASS" if not bad else "FAIL", len(cases) - len(bad), len(cases)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(self_test())
