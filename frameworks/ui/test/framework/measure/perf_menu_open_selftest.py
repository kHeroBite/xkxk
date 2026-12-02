# B08 메뉴 열기 측정기 자체 시험(앱 없음) — 가짜 원격 응답으로 rc 0~4·nearest-rank·INVALID 조건·비움 비요구·부하 기록(D-58)을 덮는다. perf_menu_open.py --self-test 가 부른다
import contextlib
import os
import shutil
import tempfile

import perf_baseline_runs as S
import perf_menu_open as pm


class Fake:
    """가짜 앱. ms=시행별 첫 프레임 ms 생성 함수, timeout_at=그 순번부터 timed_out, missing=없는 메뉴, opened=이미 열린 메뉴."""

    def __init__(self, ms=lambda i: 10.0, timeout_at=None, missing=(), already=(), modules=True, refresh=True, build=True, tc=6.0, count=None,
                 fw=None):
        self.ms, self.timeout_at, self.missing, self.already = ms, timeout_at, set(missing), set(already)
        self.modules, self.refresh, self.build, self.i, self.calls = modules, refresh, build, 0, []
        self.tc, self.count, self.fw = tc, (2 if modules else 0) if count is None else count, fw  # fw=framework_init_ms(D-90), None 이면 키 없음(옛 앱)

    def __call__(self, cmd, **a):
        self.calls.append(cmd)
        if cmd == "menu.open":
            if a["id"] in self.missing:
                return {"ok": False, "error": "메뉴를 찾지 못했습니다: %s" % a["id"]}
            if a["id"] in self.already:
                return {"ok": False, "error": "이미 열린 메뉴 — 닫은 뒤 다시 재세요: %s" % a["id"]}
            self.i += 1
            to = self.timeout_at is not None and self.i >= self.timeout_at
            return {"ok": True, "result": {"id": a["id"], "opened": True, "sync_ms": 1.0, "first_frame_ms": None if to else self.ms(self.i),
                                           "timed_out": to, "items": 5, "popup_kind": "overlay"}}
        if cmd == "perf.ops":
            names = ["ui.menu.build"] if a.get("op") == "ui.menu.build" else ["ui.menu.open.firstframe"] + (["ui.menu.refresh"] if self.refresh else [])
            if a.get("op") == "ui.menu.build" and not self.build:
                names = []
            return {"ok": True, "result": [{"name": n, "count": 1, "frame_p95_ms": 3.0} for n in names]}
        if cmd == "perf.modules":
            md = {"recorded": self.modules, "build_ms": 8.0, "total_configure_ms": self.tc, "count": self.count, "modules": []}
            if self.fw is not None:
                md["framework_init_ms"] = self.fw
            return {"ok": True, "result": md}
        return {"ok": True, "result": {}}


def make_launch(fake, state, meta=None):
    @contextlib.contextmanager
    def launch(a, log):
        state["launched"] = True
        if meta and meta.get("status"):
            yield None, dict(meta)
            return
        m = dict(meta or {})
        yield fake, m
    return launch


def run(argv, fake=None, away=lambda: 0, meta=None, tmp=None):
    st = {"launched": False}
    a = pm.parse(argv + ["--out", "%s/r.json" % tmp])
    res, rc = pm.execute(a, make_launch(fake or Fake(), st, meta), away, log=lambda s: None)
    return res, rc, st["launched"]


def self_test():
    tmp = tempfile.mkdtemp(prefix="perf_menu_open_st_")
    cases = []
    try:
        def case(name, ok):
            cases.append((name, bool(ok)))

        case("nearest_rank_p95", pm.nearest_rank(list(range(1, 21)), 95) == 19 and pm.nearest_rank(list(range(1, 101)), 95) == 95
             and pm.nearest_rank([5], 95) == 5 and pm.nearest_rank([], 95) is None and pm.nearest_rank(list(range(1, 21)), 50) == 10)
        r, rc, _ = run(["--menus", "a,b"], Fake(ms=lambda i: float(i)), tmp=tmp)
        case("pooled_stats", rc == 0 and r["status"] == "RECORDED" and r["pooled"]["n"] == 40 and r["pooled"]["max"] == 44.0
             and r["pooled"]["p95"] == pm.nearest_rank(r["menus"]["a"]["samples"] + r["menus"]["b"]["samples"], 95)
             and r["menus"]["a"]["samples"][0] == 3.0)  # warmup 2회는 버림
        case("recorded_ops_modules", r["within_target"] is True and r["ops"]["ui.menu.build"]["note"].startswith("perf.reset")
             and "ui.menu.refresh" in r["ops"] and r["modules_within_target"] is True)
        f = Fake()
        r, rc, launched = run(["--away-state", "/s"], f, away=lambda: 1, tmp=tmp)  # 사용자가 PC 를 쓰는 중이어도 띄워 재고 기록만(D-58)
        case("away_present_still_measures", rc == 0 and r["status"] == "RECORDED" and launched and f.calls and r["pc_away_required"] is False
             and r["measure_mode"] == "headless" and r["evidence"][0]["record_only"] and r["evidence"][0]["pc_away_rc"] == 1 and not r.get("carryover"))
        case("load_recorded_per_menu", r["load"]["n"] == 4 and "기록만" in r["load"]["note"]
             and all("load1" in r["menus"][m]["load"] and "cpu_pct" in r["menus"][m]["load"] for m in r["menus"]))
        called = []
        r, rc, _ = run(["--host", "desktop", "--conf", "Release"], away=lambda: called.append(1) or 1, tmp=tmp)
        case("away_state_optional", rc == 0 and r["measure_mode"] == "offscreen" and not r["evidence"] and not called)
        r, rc, _ = run(["--n", "5"], tmp=tmp)
        case("invalid_too_few", rc == 2 and r["status"] == "INVALID" and "n=5<20" in r["reason"])
        r, rc, _ = run([], Fake(timeout_at=30), tmp=tmp)
        case("invalid_timeout", rc == 2 and r["status"] == "INVALID" and "timed_out" in r["reason"])
        r, rc, _ = run([], Fake(ms=lambda i: 80.0), tmp=tmp)
        case("over_target_flag", rc == 0 and r["status"] == "RECORDED" and r["within_target"] is False)
        rejected = []
        for p in pm.REJECT_PORTS:
            r, rc, launched = run(["--port", str(p)], tmp=tmp)
            rejected.append(rc == 4 and not launched)
        r, rc, _ = run(["--port", "5833"], tmp=tmp)
        case("port_reject", all(rejected) and rc == 0)
        r, rc, launched = run(["--functional", "--away-state", "/s"], away=lambda: 1, tmp=tmp)
        case("functional_runs_when_present", rc == 0 and r["status"] == "FUNCTIONAL_PASS" and launched and r["menus"]["shell.mnuFile"]["n"] == 3)
        r, rc, _ = run(["--host", "desktop", "--conf", "Release"], meta={"status": "WAIT", "carryover": "UTODO-0031", "reason": "사용자 파일 가드 rc=9"}, tmp=tmp)
        case("guard_rc9_wait", rc == 3 and r["status"] == "WAIT" and r["carryover"] == "UTODO-0031")
        nores = []  # D-103 — 데스크톱 판 지정 없음은 기동·호출·결과 파일 쓰기 없이 rc 2(INVALID), --budget 도 같다
        for extra in ([], ["--budget"]):
            f = Fake()
            r, rc, launched = run(["--host", "desktop"] + extra, f, tmp=tmp + "/noconf")
            nores.append(rc == 2 and r["status"] == "INVALID" and "--conf" in r["reason"] and not launched and not f.calls
                         and not os.path.exists(tmp + "/noconf/r.json"))
        r, rc, _ = run(["--host", "desktop", "--conf", "Debug"], tmp=tmp)  # 명시한 판은 그대로 재고 조건에 남긴다
        case("desktop_conf_required", all(nores) and rc == 0 and r["conditions"]["build_conf"] == "Debug")
        r, rc, _ = run(["--functional", "--menus", "shell.mnuNotExist"], Fake(missing={"shell.mnuNotExist"}), tmp=tmp)
        case("canary_missing_menu_fail", rc == 1 and r["status"] == "FAIL")
        r, rc, _ = run([], Fake(already={"shell.mnuView"}), tmp=tmp)
        case("menu_already_open_error", rc == 2 and r["status"] == "INVALID" and "이미 열린" in r["reason"])
        r, rc, _ = run(["--away-state", "/s"], away=lambda: 1, tmp=tmp)
        case("user_present_no_stop", rc == 0 and r["status"] == "RECORDED" and r["pooled"]["n"] == 80)
        r, rc, _ = run(["--functional"], Fake(modules=False), tmp=tmp)
        case("functional_modules_missing_fail", rc == 1 and "perf.modules" in r["reason"])
        f0 = Fake()
        zero = lambda cmd, **a: ({"ok": True, "result": {"recorded": True, "build_ms": 15.8, "total_configure_ms": 0, "count": 0, "modules": []}}
                                 if cmd == "perf.modules" else f0(cmd, **a))  # 실측과 같은 응답: Build 는 했고 모듈 0
        r, rc, _ = run(["--functional"], zero, tmp=tmp)
        case("functional_modules_count0_note", rc == 0 and r["status"] == "FUNCTIONAL_PASS" and "count=0" in r.get("modules_note", "")
             and r["modules"]["count"] == 0 and r["modules_within_target"] is None)  # UTODO-0038 — count=0 은 true 가 아니라 null
        r, rc, _ = run([], Fake(count=0, tc=0), tmp=tmp)  # UTODO-0038 — RECORDED 에도 사유를 남기고 null, 예산은 FAIL
        case("recorded_modules_count0_null", rc == 0 and r["status"] == "RECORDED" and r["modules_within_target"] is None
             and "UTODO-0038" in r.get("modules_note", "") and r["budget"]["modules_result"] == "FAIL" and r["budget"]["result"] == "FAIL")
        r, rc, _ = run(["--budget"], Fake(count=0, tc=0), tmp=tmp)
        case("budget_modules_count0_fail", rc == 1 and r["status"] == "FAIL" and r["modules_within_target"] is None
             and r["budget"]["menu_result"] == "PASS" and "모듈 기록 없음" in r["reason"])
        r, rc, _ = run(["--budget"], Fake(modules=False, count=3), tmp=tmp)
        case("budget_modules_unrecorded_fail", rc == 1 and r["modules_within_target"] is None and r["budget"]["modules_result"] == "FAIL")
        r, rc, _ = run(["--budget", "--host", "desktop", "--conf", "R2R"], tmp=tmp)
        b = r["budget"]
        case("budget_pass", rc == 0 and r["status"] == "PASS" and b["result"] == "PASS" and b["p95_ms"] == 10.0 and b["n"] == 80
             and b["n_required"] == 80 and b["modules_total_configure_ms"] == 6.0 and r["modules_within_target"] is True and not r.get("modules_note"))
        c = r["conditions"]  # UTODO-0039·D-74 — 측정 조건을 결과와 함께 남긴다
        case("conditions_recorded", c["build_conf"] == "R2R" and c["warmup"] == 2 and c["n"] == 20 and c["n_total"] == 80
             and c["measure_mode"] == "offscreen" and c["pc_away_required"] is False and len(c["load1"]) == 4
             and all("load1" in x and "cpu_pct" in x and x["menu"] for x in c["load1"]) and "cpu_pct" in c and c["p95_method"] == "nearest-rank")
        r, rc, _ = run(["--budget", "--host", "web"], tmp=tmp)
        case("conditions_web", rc == 0 and r["conditions"]["measure_mode"] == "headless" and r["conditions"]["bundle"]
             and r["conditions"]["build_conf"].startswith("Release"))
        r, rc, _ = run(["--budget"], Fake(fw=55.5), tmp=tmp)  # D-90 — 선행 초기화는 기록만, MODULES 는 total_configure_ms 로 판정
        case("framework_init_recorded", rc == 0 and r["status"] == "PASS" and r["modules"]["framework_init_ms"] == 55.5
             and r["modules"]["build_ms"] == 8.0 and r["budget"]["framework_init_ms"] == 55.5 and r["budget"]["build_ms"] == 8.0
             and r["budget"]["modules_result"] == "PASS")
        r, rc, _ = run(["--budget"], Fake(tc=25.0, fw=1.0), tmp=tmp)
        case("framework_init_not_offset", rc == 1 and r["budget"]["modules_result"] == "FAIL" and r["budget"]["framework_init_ms"] == 1.0)
        r, rc, _ = run([], tmp=tmp)
        case("framework_init_absent_null", r["modules"]["framework_init_ms"] is None and r["budget"]["framework_init_ms"] is None
             and r["budget"]["build_ms"] == 8.0)
        r, rc, _ = run(["--budget"], Fake(ms=lambda i: 50.0, tc=20.0), tmp=tmp)
        case("budget_boundary_equal_pass", rc == 0 and r["status"] == "PASS" and r["budget"]["result"] == "PASS")
        r, rc, _ = run(["--budget"], Fake(ms=lambda i: 50.5), tmp=tmp)
        case("budget_menu_over_fail", rc == 1 and r["status"] == "FAIL" and r["budget"]["menu_result"] == "FAIL" and "p95" in r["reason"])
        r, rc, _ = run(["--budget"], Fake(tc=20.1), tmp=tmp)
        case("budget_modules_over_fail", rc == 1 and r["modules_within_target"] is False and r["budget"]["modules_result"] == "FAIL")
        r, rc, _ = run(["--budget", "--n", "5"], tmp=tmp)
        case("budget_too_few_invalid", rc == 2 and r["status"] == "INVALID" and r["budget"]["result"] == "FAIL"
             and any("n=20<80" in w for w in r["budget"]["reasons"]))
        r, rc, _ = run(["--budget"], Fake(timeout_at=1), tmp=tmp)
        case("budget_p95_missing_fail", rc == 2 and r["budget"]["p95_ms"] is None and r["budget"]["result"] == "FAIL"
             and "메뉴 p95 없음" in r["budget"]["reasons"])
        r, rc, _ = run(["--functional"], Fake(build=False), tmp=tmp)
        case("functional_build_missing_fail", rc == 1 and "ui.menu.build" in r["reason"])
        r, rc, _ = run(["--functional"], meta={"pageerror": 1}, tmp=tmp)
        case("functional_pageerror_fail", rc == 1 and "pageerror" in r["reason"])
        r, rc, _ = run([], meta={"status": "INVALID", "reason": "기동 실패"}, tmp=tmp)
        case("launch_fail_invalid", rc == 2 and r["status"] == "INVALID")
        S.load_self_test_cases(case)  # 부하 계산·요약·비움 기록만(D-58)
    except Exception as e:  # noqa: BLE001
        cases.append(("예외 %r" % (e,), False))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for name, ok in cases:
        print("SELFTEST %s %s" % ("PASS" if ok else "FAIL", name))
    passed = sum(1 for _, ok in cases if ok)
    print("self-test %d/%d" % (passed, len(cases)))
    return 0 if passed == len(cases) else 1
