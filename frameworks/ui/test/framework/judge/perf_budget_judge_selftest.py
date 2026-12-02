# 성능 예산 종합 판정기(perf_budget_judge.py) 경계 사례 자기시험 — 본체 --self-test 가 run(모듈)을 불러 rc 를 그대로 돌려준다
"""
사례: 한도와 같은 값 PASS·초과 FAIL·p95 표본 없음·inf·표본 부족 MISSING·보고값 불일치 FAIL, D-81 Work 두 기준 중 하나만 FAIL·부재,
F-2 PERF-12 한쪽 표본 부재, D-83·D-84 PERF-05 세 하위 칸(first-frame PASS·tPaint FAIL → FAIL), D-86 Displayed 부재 MISSING·FAIL,
도구 상태·D-58 조건, AC 요약 불일치, 재측정 최신 판정·이전 회차 보존, fold5 relative.source 따라가기, AC evidence 경로 수집.
가짜 원본은 각 측정 도구의 실제 결과 키(perf_baseline·perf_alt_hosts·perf_budget_desktop·perf_budget_web·perf_fold5_budget·perf_menu_open·
web_bundle_size)를 본뜬다. 임시 폴더만 쓰고 끝나면 지운다.
"""
import copy
import json
import os
import tempfile

OK = {"status": "PASS", "pc_away_required": False}


def alt(mk, commit, b, t, n, value_key=False, **kw):
    """교대 측정 원본 — perf_baseline 은 metrics{mk}, perf_alt_hosts 는 value 칸."""
    def one(v, x):
        return {"version": v, "value": x} if value_key else {"version": v, "metrics": {mk: x}}
    return dict(OK, base_commit=commit, samples=[one(v, x) for _ in range(n) for v, x in (("base", b), ("target", t))], **kw)


def p12(base=100, target=105, off=100, on=115, n=20):
    return {"open_rel": {"base_commit": "25c31b6", "samples_base": [base] * n, "samples_target": [target] * n},
            "effect": {"samples_off": [off] * n, "samples_on": [on] * n}}


def menu(h):
    return dict(OK, schema="perf-menu-open/1", host=h, conditions={"menus": ["a", "b"]}, menus={"a": {"samples": [50] * 20}, "b": {"samples": [10] * 20}},
                modules={"recorded": True, "count": 3, "total_configure_ms": 20.0, "framework_init_ms": 5.0, "build_ms": 3.0}, budget={"p95_ms": 50, "n": 40, "n_required": 40})


def cmpfix(h, b=100.0, t=100.0, n=5, hb=2000.0, ht=2000.0, **kw):
    """d90_compare.py 결과 JSON 을 본뜬 비교 원본(D-112·D-114 build_ms·host_main_created_ms). 예열 표본은 판정에서 빠져야 한다. hb=None 이면 hmc 미기록."""
    sm = [{"which": w, "warmup": True, "build_ms": 999.0, "host_main_created_ms": 9999.0} for w in ("base", "target")]
    sm += [{"which": w, "batch": "A", "pair": k + 1, "build_ms": x, "host_main_created_ms": hx}
           for k in range(n) for w, x, hx in (("base", b, hb), ("target", t, ht))]
    summ = {"build_ms": {"before_median": b, "after_median": t}, "host_main_created_ms": {"before_median": hb, "after_median": ht}}
    return dict(OK, tool="d90_compare", host=h, before_commit="62e9bcd8b589", finished="2026-12-02T11:00:00", samples=sm, summary=summ, **kw)


def fold5_side(tt, disp, n=5):
    return {"median_ms": tt, "samples": [{"seq": k, "value": tt, "displayed_ms": disp} for k in range(n)]}


def fixtures(td):
    rel_src = os.path.join(td, "f5.rel.json")
    desk = dict(OK, tool="perf_budget_desktop", schema="perf-budget-desktop/1", finished="2026-12-02T10:00:00",
                perf11={"samples": [200] * 20 + [None], "p95_ms": 200}, **p12())
    return {"w_b06": alt("PERF-01", "b06954b", 1000, 1050, 10, cache_key={"host": "desktop", "commit": "b06954b6f3ac"}, profiles={"target": {"conf": "Work"}}),
            "w_25c": alt("PERF-01", "25c31b6", 1000, 1040, 10, cache_key={"host": "desktop", "commit": "25c31b683c0d"}, profiles={"target": {"conf": "Work"}}),
            "r2r": dict(OK, mode="abs_only", profiles={"target": {"conf": "R2R"}}, values_ms=[2000] * 5, median_ms=2000),
            "web_rel": alt("web_startup_ms", "25c31b6", 4000, 4200, 5, True, host="web", metric="web_startup_ms"),
            "f5": dict(OK, tool="perf_fold5_budget", device="R3CW70202FP", folded_physically=False, metric="am_start_W_TotalTime_ms",
                       open=fold5_side(1500, 1600), cover=fold5_side(2000, 2000), relative={"source": rel_src, "delta_pct": 5.0}),
            "f5.rel": alt("fold5_total_time_ms", "25c31b6", 800, 840, 5, True, host="fold5", metric="fold5_total_time_ms"),
            "bundle": dict(OK, tool="web_bundle_size", bundle={"config": "product", "base_commit": "25c31b6", "base_bytes": 1000, "target_bytes": 1030}),
            "desk": desk, "web": dict(OK, tool="perf_budget_web", host="web", web=p12()),  # perf05 는 --part perf05 별도 파일(odev-4)
            "web05": dict(OK, tool="perf_budget_web", host="web", web=dict(perf05={
                "config": "product", "samples_first_frame": [5000] * 5, "samples_tpaint": [4000] * 5 + [None]})),
            "menu_d": menu("desktop"), "menu_w": menu("web"), "cmp_desktop": cmpfix("desktop"), "cmp_web": cmpfix("web")}


def run(J):
    """J = perf_budget_judge 모듈. 실패 0 이면 rc 0."""
    fails = []

    def go(mut=None, ac=None, skip=()):
        with tempfile.TemporaryDirectory() as td:
            d = copy.deepcopy(fixtures(td))
            if mut:
                mut(d)
            ps, cmp = [], {"desktop": [], "web": []}
            for k, v in d.items():
                p = os.path.join(td, k + ".json")
                with open(p, "w", encoding="utf-8") as f:
                    json.dump(v, f)
                if k.startswith("cmp_"):  # build_ms 비교 원본은 --build-compare-<host> 로만 받는다(D-112)
                    if k not in skip:
                        cmp[v.get("host") if v.get("host") in cmp else k.split("_")[1]].append(p)
                elif k not in skip and k != "f5.rel":  # fold5 상대 원본은 relative.source 를 따라가 읽혀야 한다
                    ps.append(p)
            J.M.set_compare(cmp)
            return J.build(ps, ac or {})

    def case(name, res, i, want, extra=True):
        r = {m["id"]: m for m in res["metrics"]}[i]
        good = r["result"] == want and bool(extra) and (res["all_pass"] is (want == "PASS")) and len(res["metrics"]) == 16
        print("SELFTEST %s %s (%s=%s %s)" % ("PASS" if good else "FAIL", name, i, r["result"], (r.get("reason") or "")[:120]))
        if not good:
            fails.append(name)

    def row(res, i):
        return {m["id"]: m for m in res["metrics"]}[i]

    def sub(res, i):
        return [row(res, i)["sub"][s]["result"] for s in J.SUBS[i]]

    full = go()
    case("all_16_pass_at_limits", full, "PERF-11", "PASS", full["missing"] == 0 and all(m["result"] == "PASS" for m in full["metrics"])
         and row(full, "PERF-09-rel")["source"].endswith("f5.rel.json"))
    for nm, fn, want in (("p95_samples_absent_missing", lambda x: x.pop("samples"), "MISSING"),
                         ("inf_missing", lambda x: x["samples"].__setitem__(3, float("inf")), "MISSING"),
                         ("reported_inf_missing", lambda x: x.update(p95_ms=float("inf")), "MISSING"),
                         ("over_limit_fail", lambda x: x.update(samples=[201] * 20, p95_ms=201), "FAIL"),
                         ("few_samples_missing", lambda x: x.update(samples=[100] * 19 + [None], p95_ms=None), "MISSING"),
                         ("reported_mismatch_fail", lambda x: x.update(p95_ms=150), "FAIL")):
        case(nm, go(lambda d, fn=fn: fn(d["desk"]["perf11"])), "PERF-11", want)
    r = go(lambda d: d.update(w_25c=alt("PERF-01", "25c31b6", 1000, 1060, 10, cache_key={"host": "desktop"}, profiles={"target": {"conf": "Work"}})))
    case("D81_work_one_base_fail", r, "PERF-01-Work", "FAIL", sub(r, "PERF-01-Work") == ["PASS", "FAIL"])
    r = go(lambda d: d.update(w_b06=alt("PERF-01", "b06954b", 1000, 1051, 10, cache_key={"host": "desktop"}, profiles={"target": {"conf": "Work"}})))
    case("D81_work_other_base_fail", r, "PERF-01-Work", "FAIL", sub(r, "PERF-01-Work") == ["FAIL", "PASS"])
    case("D81_work_one_base_absent", go(skip=("w_25c",)), "PERF-01-Work", "MISSING")
    case("work_few_runs_missing", go(lambda d: d["w_b06"]["samples"].pop()), "PERF-01-Work", "MISSING")
    case("work_wrong_conf_missing", go(lambda d: d["w_25c"].update(profiles={"target": {"conf": "Release"}})), "PERF-01-Work", "MISSING")
    for h, key in (("desktop", "desk"), ("web", "web")):
        get = (lambda d, key=key: d[key]) if h == "desktop" else (lambda d: d["web"]["web"])
        for nm, ks in (("target_only", ["samples_base"]), ("base_only", ["samples_target"]), ("none", ["samples_base", "samples_target"])):
            case("F2_p12_rel_%s_%s_missing" % (h, nm), go(lambda d, ks=ks, get=get: [get(d)["open_rel"].pop(k) for k in ks]), "PERF-12-rel-" + h, "MISSING")
        case("F2_p12_effect_%s_off_absent" % h, go(lambda d, get=get: get(d)["effect"].pop("samples_off")), "PERF-12-effect-" + h, "MISSING")
        case("F2_p12_rel_%s_section_absent" % h, go(lambda d, get=get: get(d).pop("open_rel")), "PERF-12-rel-" + h, "MISSING")
        case("p12_effect_%s_over_fail" % h, go(lambda d, get=get: get(d)["effect"].update(samples_on=[116] * 20)), "PERF-12-effect-" + h, "FAIL")
        case("p12_rel_%s_over_fail" % h, go(lambda d, get=get: get(d)["open_rel"].update(samples_target=[106] * 20)), "PERF-12-rel-" + h, "FAIL")
    P5 = lambda f: lambda d: f(d["web05"]["web"]["perf05"])  # noqa: E731
    r = go(P5(lambda x: x.update(samples_tpaint=[5001] * 5)))
    case("D84_first_frame_pass_tpaint_fail", r, "PERF-05", "FAIL", sub(r, "PERF-05") == ["PASS", "FAIL", "PASS"])
    r = go(P5(lambda x: x.update(samples_first_frame=[5001] * 5)))
    case("D84_first_frame_fail", r, "PERF-05", "FAIL", sub(r, "PERF-05") == ["FAIL", "PASS", "PASS"] and row(r, "PERF-05")["value"] == 5001)
    case("D84_tpaint_absent_missing", go(P5(lambda x: x.pop("samples_tpaint"))), "PERF-05", "MISSING")
    case("D84_not_product_missing", go(P5(lambda x: x.update(config="diag"))), "PERF-05", "MISSING")
    case("D84_perf05_absent_missing", go(lambda d: d["web05"]["web"].pop("perf05")), "PERF-05", "MISSING")
    P11 = lambda rep: lambda d: d["desk"].update(perf11={"samples": list(range(181, 201)), "p95_ms": rep})  # noqa: E731 — n=20 → 19번째
    r = go(P11(199))
    case("D87_nearest_rank_n20_19th", r, "PERF-11", "PASS", row(r, "PERF-11")["value"] == 199)
    case("D87_tool_linear_p95_inconsistent_fail", go(P11(199.05)), "PERF-11", "FAIL")
    case("D87_judged_by_recomputed_not_reported", go(P11(None)), "PERF-11", "PASS")
    md = row(full, "MODULES-desktop")
    case("D90_info_sub_not_judged", full, "MODULES-desktop", "PASS", md["sub"]["framework_init_ms"]["value"] == 5.0
         and md["sub"]["build_ms"]["value"] == 3.0 and md["sub"]["build_ms"]["result"] == "INFO" and "_info" not in md["detail"])
    W = lambda **kw: lambda d: d.update(cmp_web=cmpfix("web", **kw))  # noqa: E731
    case("D112_both_pass", full, "MODULES-web", "PASS", row(full, "MODULES-web")["sub"]["build_ms_no_increase"]["result"] == "PASS"
         and row(full, "MODULES-web")["sub"]["total_configure"]["result"] == "PASS")
    r = go(W(t=100.01))
    case("D112_build_increase_fail", r, "MODULES-web", "FAIL", row(r, "MODULES-web")["sub"]["build_ms_no_increase"]["result"] == "FAIL")
    case("D112_build_equal_pass", go(W(t=100.0)), "MODULES-web", "PASS")
    r = go(lambda d: d["menu_w"]["modules"].update(total_configure_ms=20.01), skip=("cmp_web",))
    case("D112_configure_fail_compare_absent_fail", r, "MODULES-web", "FAIL", "total_configure 초과" in row(r, "MODULES-web")["reason"])
    case("D112_configure_fail_build_pass_fail", go(lambda d: d["menu_d"]["modules"].update(total_configure_ms=21.0)), "MODULES-desktop", "FAIL")
    case("D112_compare_absent_missing", go(skip=("cmp_desktop",)), "MODULES-desktop", "MISSING")
    case("D112_compare_few_missing", go(W(n=4)), "MODULES-web", "MISSING")
    case("D112_compare_wrong_commit_missing", go(lambda d: d["cmp_web"].update(before_commit="25c31b6")), "MODULES-web", "MISSING")
    case("D112_compare_host_mismatch_missing", go(lambda d: d["cmp_web"].update(host="fold5")), "MODULES-web", "MISSING")
    case("D112_compare_zero_value_missing", go(lambda d: d["cmp_web"]["samples"][2].update(build_ms=0)), "MODULES-web", "MISSING")
    case("D112_reported_median_mismatch_fail", go(lambda d: d["cmp_web"]["summary"]["build_ms"].update(after_median=90.0)), "MODULES-web", "FAIL")
    D = lambda **kw: lambda d: d.update(cmp_desktop=cmpfix("desktop", **kw))  # noqa: E731
    r = go(D(ht=2000.01))
    case("D114_hmc_only_increase_fail", r, "MODULES-desktop", "FAIL", row(r, "MODULES-desktop")["sub"]["host_main_created_ms_no_increase"]["result"]
         == "FAIL" and row(r, "MODULES-desktop")["sub"]["build_ms_no_increase"]["result"] == "PASS")
    case("D114_both_equal_pass", full, "MODULES-desktop", "PASS", row(full, "MODULES-desktop")["sub"]["host_main_created_ms_no_increase"]["result"] == "PASS")
    r = go(D(hb=None, ht=None))
    case("D114_hmc_absent_missing", r, "MODULES-desktop", "MISSING", "host_main_created_ms" in row(r, "MODULES-desktop")["reason"])
    case("D114_hmc_absent_build_increase_fail", go(D(t=101.0, hb=None, ht=None)), "MODULES-desktop", "FAIL")
    r = go(W(hb=None, ht=None))
    case("D115_web_hmc_na_pass", r, "MODULES-web", "PASS", row(r, "MODULES-web")["sub"]["host_main_created_ms_no_increase"]
         == {"value": None, "unit": "ms", "result": "N/A", "reason": "웹 호스트 미기록(D-115)"})
    case("D115_web_hmc_not_judged", go(W(ht=9999.0)), "MODULES-web", "PASS")
    case("D115_web_build_increase_still_fail", go(W(t=100.5, hb=None, ht=None)), "MODULES-web", "FAIL")
    case("D114_hmc_few_missing", go(lambda d: [s.pop("host_main_created_ms") for s in d["cmp_desktop"]["samples"][-2:]]), "MODULES-desktop", "MISSING")
    r = go(lambda d: d.update(cmp_web_old=dict(cmpfix("web", t=150.0), finished="2026-12-02T09:00:00")))
    case("D112_latest_compare_judged_old_kept", r, "MODULES-web", "PASS", len(row(r, "MODULES-web")["detail"]["build_compare_superseded"]) == 1)
    r = go(lambda d: d["menu_w"]["modules"].pop("framework_init_ms"))
    case("D90_init_absent_reason_pass", r, "MODULES-web", "PASS", "framework_init_ms 미기록" in row(r, "MODULES-web")["reason"])
    case("D90_init_huge_still_pass", go(lambda d: d["menu_w"]["modules"].update(framework_init_ms=999.0)), "MODULES-web", "PASS")
    r = go(lambda d: d.update(web_rel=alt("web_startup_ms", "25c31b6", 4000, 4300, 5, True, host="web", metric="web_startup_ms")))
    case("D83_rel_fail_abs_pass", r, "PERF-05", "FAIL", sub(r, "PERF-05") == ["PASS", "PASS", "FAIL"])
    case("D83_rel_absent_missing", go(skip=("web_rel",)), "PERF-05", "MISSING")
    case("D83_rel_wrong_base_missing", go(lambda d: d["web_rel"].update(base_commit="b06954b")), "PERF-05", "MISSING")
    F5 = lambda side, f: lambda d: f(d["f5"][side])  # noqa: E731
    r = go(F5("open", lambda x: [s.update(displayed_ms=2001) for s in x["samples"]]))
    case("D86_total_pass_displayed_fail", r, "PERF-09-open", "FAIL", sub(r, "PERF-09-open") == ["PASS", "FAIL"])
    case("D86_displayed_one_absent_missing", go(F5("cover", lambda x: x["samples"][2].update(displayed_ms=None))), "PERF-09-cover", "MISSING")
    case("D86_total_fail", go(F5("cover", lambda x: [s.update(value=2001) for s in x["samples"]] and x.update(median_ms=2001))), "PERF-09-cover", "FAIL")
    case("fold5_cover_switch_failed_missing", go(F5("cover", lambda x: x.update(samples=[], median_ms=None))), "PERF-09-cover", "MISSING")
    case("fold5_folded_missing", go(lambda d: d["f5"].pop("folded_physically")), "PERF-09-open", "MISSING")
    case("fold5_relative_null_missing", go(lambda d: d["f5"].update(relative=None)), "PERF-09-rel", "MISSING")
    case("fold5_rel_over_fail", go(lambda d: d.update({"f5.rel": alt("fold5_total_time_ms", "25c31b6", 800, 841, 5, True, host="fold5",
                                                                     metric="fold5_total_time_ms")})), "PERF-09-rel", "FAIL")
    case("bundle_over_fail", go(lambda d: d["bundle"]["bundle"].update(target_bytes=1031)), "WEB-BUNDLE", "FAIL")
    case("bundle_diag_missing", go(lambda d: d["bundle"]["bundle"].update(config="diag")), "WEB-BUNDLE", "MISSING")
    case("r2r_over_fail", go(lambda d: d["r2r"].update(values_ms=[2001] * 5, median_ms=2001)), "PERF-01-R2R", "FAIL")
    case("modules_absent_missing", go(lambda d: d["menu_d"]["modules"].update(recorded=False)), "MODULES-desktop", "MISSING")
    case("modules_over_fail", go(lambda d: d["menu_w"]["modules"].update(total_configure_ms=20.01)), "MODULES-web", "FAIL")
    case("menu_n_per_menu_missing", go(lambda d: d["menu_w"]["menus"]["b"].update(samples=[1] * 19)), "MENU-web", "MISSING")
    case("menu_over_fail", go(lambda d: d["menu_d"].update(menus={"a": {"samples": [51] * 20}, "b": {"samples": [51] * 20}}, budget={})), "MENU-desktop", "FAIL")
    case("tool_invalid_missing", go(lambda d: d["desk"].update(status="INVALID")), "PERF-11", "MISSING")
    case("pc_away_absent_missing", go(lambda d: d["r2r"].pop("pc_away_required")), "PERF-01-R2R", "MISSING")
    case("ac_mismatch_fail", go(ac={"AC-1013": {"evidence": {"p95_ms": 150}}}), "PERF-11", "FAIL")
    case("ac_match_pass", go(ac={"AC-1011": {"evidence": {"web": {"delta_pct": 5.0}}}, "AC-1012": {"evidence": {"open": {"median_ms": 1500}}}}),
         "PERF-05", "PASS")
    r = go(lambda d: d.update(desk_old=dict(copy.deepcopy(d["desk"]), finished="2026-12-02T09:00:00", perf11={"samples": [300] * 20})))
    case("latest_rerun_judged_old_kept", r, "PERF-11", "PASS", len(row(r, "PERF-11").get("superseded") or []) == 1
         and row(r, "PERF-11")["superseded"][0]["result"] == "FAIL")
    with tempfile.TemporaryDirectory() as td:
        raw = os.path.join(td, "raw.json")
        for p, v in ((raw, {}), (os.path.join(td, "AC-1013.json"), {"id": "AC-1013", "evidence": {"raw": raw, "x": [os.path.join(td, "a.base.json")]}})):
            with open(p, "w", encoding="utf-8") as f:
                json.dump(v, f)
        got = J.collect(td, [])
    good = got[1] == [raw] and "AC-1013" in got[0]
    print("SELFTEST %s collect_raw_from_ac" % ("PASS" if good else "FAIL"))
    fails += [] if good else ["collect_raw_from_ac"]
    print("SELFTEST %s (%d fail)" % ("PASS" if not fails else "FAIL", len(fails)))
    return 0 if not fails else 1
