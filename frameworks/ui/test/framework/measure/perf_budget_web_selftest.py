# perf_budget_web.py 자체 시험 — 브라우저·서버·캐시 없이 p95·비율 판정·부재 처리·결과 키(b20_gate a10·종합 판정기 입력)만 확인한다
"""
사용: python3 -B perf_budget_web_selftest.py   (또는 perf_budget_web.py --self-test)
종료 코드: 0=전부 통과 1=실패 사례 있음. 1초 안에 끝난다(네트워크·adb·브라우저 호출 없음).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perf_budget_web as W  # noqa: E402


def args(**kw):
    d = dict(part="both", n=20, warmup=2, rounds=2, port=5262, base_commit="25c31b6", target_bundle="/t/wwwroot",
             base_bundle=None, effect="fadeZoom", motion="subtle", out="/o/perf_budget_web.json", repo="/r", perf05_runs=5, gate_limit_s=7200)
    d.update(kw)
    return argparse.Namespace(**d)


def rel_samples(target, base):
    s = [{"part": "rel", "version": "target", "seq": i, "value": v, "load1": 1.0, "cpu_pct": 10.0} for i, v in enumerate(target)]
    return s + [{"part": "rel", "version": "base", "seq": i, "value": v, "load1": 2.0, "cpu_pct": 20.0} for i, v in enumerate(base)]


def eff_samples(on, off):
    s = [{"part": "effect", "version": "on", "seq": i, "value": v, "load1": 1.0, "cpu_pct": 10.0} for i, v in enumerate(on)]
    return s + [{"part": "effect", "version": "off", "seq": i, "value": v, "load1": 1.0, "cpu_pct": 10.0} for i, v in enumerate(off)]


def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False


def main():
    cases = []

    def case(name, cond):
        cases.append((name, bool(cond)))

    # 백분위 — nearest-rank(D-87): ceil(0.95·n) 번째 값(1부터)
    case("p95_nr_n20", W.percentile(list(range(1, 21)), 95) == 19)  # ceil(19.0)=19, 부동소수 오차로 20 이 되면 안 된다
    case("p95_nr_n21", W.percentile(list(range(1, 22)), 95) == 20)  # ceil(19.95)=20
    case("p95_nr_n40", W.percentile(list(range(40, 0, -1)), 95) == 38)  # 정렬 뒤 ceil(38.0)=38
    case("p95_nr_표본값", W.percentile([10.0, 30.0, 20.0], 95) == 30.0)  # 보간 없이 실제 표본값
    case("p95_1개", W.percentile([7.0], 95) == 7.0 and W.percentile([], 95) is None)
    # 표본 정리 — None·NaN·inf·0 이하·문자·bool 은 세지 않는다
    case("표본_정리", W.clean([1, None, float("nan"), float("inf"), 0, -3, "5", True, 2.5]) == [1.0, 2.5])
    # rel ×1.05
    st, b = W.judge_ratio([105.0] * 20, [100.0] * 20, W.REL_RATIO)
    case("rel_경계_PASS", st == "PASS" and b["limit_ms"] == 105.0 and b["ratio"] == 1.05)
    case("rel_초과_FAIL", W.judge_ratio([105.2] * 20, [100.0] * 20, W.REL_RATIO)[0] == "FAIL")
    case("rel_표본19_MISSING", W.judge_ratio([1.0] * 19, [1.0] * 20, W.REL_RATIO)[0] == "MISSING")
    case("rel_기준없음_MISSING", W.judge_ratio([1.0] * 20, [], W.REL_RATIO)[0] == "MISSING")
    case("rel_대상없음_MISSING", W.judge_ratio([], [1.0] * 20, W.REL_RATIO)[0] == "MISSING")
    case("rel_None표본_MISSING", W.judge_ratio([None] * 20, [1.0] * 20, W.REL_RATIO)[0] == "MISSING")
    case("rel_inf표본_MISSING", W.judge_ratio([float("inf")] * 20, [1.0] * 20, W.REL_RATIO)[0] == "MISSING")
    # effect ×1.15
    case("effect_경계_PASS", W.judge_ratio([115.0] * 20, [100.0] * 20, W.EFFECT_RATIO)[0] == "PASS")
    case("effect_초과_FAIL", W.judge_ratio([115.2] * 20, [100.0] * 20, W.EFFECT_RATIO)[0] == "FAIL")
    # perf.ops 에서 doc.open.grid 1건만 표본
    ops1 = [{"name": "doc.open.grid", "count": 1, "frame_p50_ms": 42.5}, {"name": "remote.docs.open", "count": 1, "frame_p50_ms": 9}]
    case("ops_1건_값", W.pick_single(ops1) == 42.5)
    case("ops_2건_None", W.pick_single([{"name": "doc.open.grid", "count": 2, "frame_p50_ms": 4}]) is None)
    case("ops_없음_None", W.pick_single([]) is None and W.pick_single(None) is None)
    # 종합 상태 — 나쁜 쪽
    case("worst_순서", W.worst(["PASS", "FAIL"]) == "FAIL" and W.worst(["FAIL", "MISSING"]) == "MISSING"
         and W.worst(["PASS", "PASS"]) == "PASS" and W.worst([]) == "MISSING")
    # 결과 JSON — b20_gate a10 키·조건·원본 표본
    a = args()
    res = W.assemble(a, rel_samples([100.0] * 20, [100.0] * 20) + eff_samples([110.0] * 20, [100.0] * 20), "/b/wwwroot")
    o, f = res["web"]["open_rel"], res["web"]["effect"]
    case("결과_PASS_rc0", res["status"] == "PASS" and res["rc"] == 0)
    case("open_rel_키", o["base_commit"] == "25c31b6" and o["n_base"] == 20 and o["n_target"] == 20
         and o["base_p95_ms"] == 100.0 and o["target_p95_ms"] == 100.0 and o["metric"] == "doc.open.grid" and o["id"] == "PERF-12-rel-web")
    case("effect_키", f["n_on"] == 20 and f["n_off"] == 20 and f["on_p95_ms"] == 110.0 and f["off_p95_ms"] == 100.0
         and f["id"] == "PERF-12-effect-web" and f["result"] == "PASS")
    c = res["conditions"]
    case("조건_D74", c["pc_away_required"] is False and c["measure_mode"] == "headless" and c["n"] == 20 and c["warmup"] == 2
         and len(c["load1"]) == 80 and len(c["cpu_pct"]) == 80 and "build_conf" in c and c["bind"] == "127.0.0.1")
    case("최상위_pc_away", res["pc_away_required"] is False and res["measure_mode"] == "headless")
    case("원본_표본", len(res["samples"]) == 80 and o["samples_base"] == [100.0] * 20 and len(f["samples_on"]) == 20)
    case("metrics_행", [m["id"] for m in res["metrics"]] == ["PERF-12-rel-web", "PERF-12-effect-web"]
         and all(m["source"] == a.out and m["unit"] == "ms" for m in res["metrics"]))
    # 한쪽 FAIL·표본 없음·중단 상태
    r2 = W.assemble(a, rel_samples([200.0] * 20, [100.0] * 20) + eff_samples([100.0] * 20, [100.0] * 20), "/b")
    case("rel_FAIL_전체_FAIL", r2["status"] == "FAIL" and r2["rc"] == 1 and r2["web"]["effect"]["result"] == "PASS")
    r3 = W.assemble(a, [], None)
    case("표본0_MISSING_rc3", r3["status"] == "MISSING" and r3["rc"] == 3 and r3["web"]["open_rel"]["base_p95_ms"] is None)
    r4 = W.assemble(a, [], None, {"reason": "x"}, "REJECTED")
    case("중단상태_우선", r4["status"] == "REJECTED" and r4["rc"] == 2 and r4["reason"] == "x")
    r5 = W.assemble(args(part="rel"), rel_samples([1.0] * 20, [1.0] * 20), "/b")
    case("part_rel_만", list(r5["web"]) == ["open_rel"] and r5["status"] == "PASS")
    # PERF-05 절대(D-84) — first-frame total·tPaint 각 중앙값 ≤5000ms, 유효 표본 ≥5
    P = W.P
    case("p05_경계_PASS", P.judge_median([5000.0] * 5, clean=W.clean) == ("PASS", 5000.0))
    case("p05_초과_FAIL", P.judge_median([5000.1] * 5, clean=W.clean)[0] == "FAIL")
    case("p05_표본4_MISSING", P.judge_median([1.0] * 4 + [None, float("inf")], clean=W.clean)[0] == "MISSING")
    case("p05_중앙값", P.judge_median([9000.0, 1000.0, 2000.0, 3000.0, 4000.0], clean=W.clean) == ("PASS", 3000.0))

    def p05(ver, ff, tp):
        return [{"part": "perf05", "version": ver, "seq": i + 1, "value": f, "first_frame_ms": f, "tpaint_ms": t,
                 "first_frame_source": "frame" if f else "fallback", "load1": 1.0, "cpu_pct": 5.0} for i, (f, t) in enumerate(zip(ff, tp))]
    a5 = args(part="perf05")
    r6 = W.assemble(a5, p05("target", [4000.0] * 5, [4500.0] * 5) + p05("base", [3000.0] * 5, [3500.0] * 5), "/b/product")
    s6 = r6["web"]["perf05"]
    case("p05_키", s6["config"] == "product" and s6["samples_first_frame"] == [4000.0] * 5 and s6["samples_tpaint"] == [4500.0] * 5
         and s6["first_frame_median_ms"] == 4000.0 and s6["tpaint_median_ms"] == 4500.0 and s6["result"] == "PASS" and r6["id"] == "PERF-05")
    case("p05_기준판_참고만", s6["base_reference"]["first_frame_median_ms"] == 3000.0 and s6["base_reference"]["delta_pct"] == 33.33
         and r6["status"] == "PASS" and list(r6["web"]) == ["perf05"])
    case("p05_조건_제품판", "PdDiagnostics=false" in r6["conditions"]["build_conf"] and r6["conditions"]["n"] == 5
         and r6["conditions"]["pc_away_required"] is False and len(r6["samples"]) == 10)
    r7 = W.assemble(a5, p05("target", [4000.0] * 4 + [None], [6000.0] * 5), None)
    s7 = r7["web"]["perf05"]
    case("p05_tPaint_FAIL_ff_MISSING", s7["result_tpaint"] == "FAIL" and s7["result_first_frame"] == "MISSING" and s7["result"] == "MISSING"
         and s7["samples_first_frame"][-1] is None and s7["base_reference"] is None and r7["rc"] == 3)
    r8 = W.assemble(a5, p05("target", [4000.0] * 5, [5200.0] * 5), None)
    case("p05_한쪽_FAIL", r8["web"]["perf05"]["result"] == "FAIL" and r8["rc"] == 1)
    case("p05_제품판_경로", W.P.product_bundle("/u", "testbed/x").endswith("/testbed/x/bin/Release/net11.0-browser/publish_product/wwwroot"))
    # PERF-05 압축 전송(D-93) — 서버 협상(perf_web_serve)·브라우저 수신 증거·미충족 회차 None·무압축 참고
    WS = P.WS
    files = {"/w/index.html", "/w/_framework/a.wasm", "/w/_framework/a.wasm.br", "/w/_framework/a.wasm.gz", "/w/_framework/b.js",
             "/w/_framework/b.js.gz", "/w/_framework/c.dat"}
    ex = files.__contains__
    case("ae_파싱", WS.accepted("gzip, deflate, br;q=0.9, zstd;q=0") == {"gzip", "deflate", "br"} and WS.accepted(None) == set())
    case("협상_br_우선", WS.plan_response("/w", "/_framework/a.wasm?x=1", "gzip, br", True, ex) == ("/w/_framework/a.wasm.br", "br", "application/wasm"))
    case("협상_gzip_대체", WS.plan_response("/w", "/_framework/a.wasm", "gzip", True, ex)[1] == "gzip"
         and WS.plan_response("/w", "/_framework/b.js", "br, gzip", True, ex) == ("/w/_framework/b.js.gz", "gzip", "text/javascript"))
    case("협상_identity", WS.plan_response("/w", "/_framework/a.wasm", "identity", True, ex) == ("/w/_framework/a.wasm", None, "application/wasm")
         and WS.plan_response("/w", "/_framework/c.dat", "br", True, ex)[1] is None)
    case("협상_무압축모드", WS.plan_response("/w", "/_framework/a.wasm", "br", False, ex)[1] is None)
    case("협상_404·탈출·색인", WS.plan_response("/w", "/nope.js", "br", True, ex) is None and WS.plan_response(None, "/", "", True, ex) is None
         and WS.plan_response("/w", "/../index.html", "", True, ex)[0] == "/w/index.html" and WS.plan_response("/w", "/", "", True, ex)[0] == "/w/index.html")
    case("서버_금지포트", all(_raises(lambda p=p: WS.serve(p, type("R", (), {"path": None})())) for p in (5180, 5220, 5242, 5791)))
    ok_resp = [{"url": "http://127.0.0.1:1/_framework/a.wasm", "status": 200, "encoding": "br"},
               {"url": "http://127.0.0.1:1/_framework/b.js", "status": 200, "encoding": "gzip"},
               {"url": "http://127.0.0.1:1/_framework/c.dat", "status": 200, "encoding": None},
               {"url": "http://127.0.0.1:1/index.html", "status": 200, "encoding": None}]
    e1 = P.compression_evidence(ok_resp, "/w", ex)
    case("증거_충족", e1["ok"] and e1["with_precompressed"] == 2 and e1["framework_responses"] == 3 and e1["encodings"] == {"br": 1, "gzip": 1, "identity": 1})
    e2 = P.compression_evidence([dict(ok_resp[0], encoding=None)] + ok_resp[1:], "/w", ex)
    case("증거_무압축_미충족", not e2["ok"] and e2["uncompressed"] == ["a.wasm"] and "무압축" in e2["reason"])
    case("증거_응답없음_미충족", not P.compression_evidence([], "/w", ex)["ok"])
    g1 = P.gate({"first_frame_ms": 4000.0, "tpaint_ms": 4100.0, "responses": [dict(ok_resp[0], encoding=None)]}, "/w", True)
    g2 = P.gate({"first_frame_ms": 4000.0, "tpaint_ms": 4100.0, "responses": [dict(ok_resp[0], encoding=None)]}, "/w", False)
    case("게이트_압축미충족_None", g1["first_frame_ms"] is None and g1["tpaint_ms"] is None and "압축 전송 미충족" in g1["excluded_reason"] and "responses" not in g1)
    case("게이트_무압축참고_값유지", g2["first_frame_ms"] == 4000.0 and "excluded_reason" not in g2 and g2["compression"]["ok"] is False)
    cs = p05("target", [4000.0] * 5, [4500.0] * 5)
    cs[0].update(first_frame_ms=None, tpaint_ms=None, excluded_reason="압축 전송 미충족: x")
    raw = [dict(s, version="target_uncompressed", first_frame_ms=3000.0, tpaint_ms=3200.0) for s in p05("target", [1.0] * 5, [1.0] * 5)]
    r9 = W.assemble(a5, cs + raw, None)
    s9 = r9["web"]["perf05"]
    case("p05_압축미충족_MISSING", s9["result"] == "MISSING" and r9["rc"] == 3 and s9["excluded"] == [{"seq": 1, "reason": "압축 전송 미충족: x"}]
         and s9["samples_first_frame"][0] is None and len(s9["samples_first_frame"]) == 5)
    case("p05_무압축_참고만", s9["reference_uncompressed"]["first_frame_median_ms"] == 3000.0 and s9["transfer"] == "compressed"
         and s6["reference_uncompressed"] is None and s6["excluded"] == [])

    # 부하 관문(D-165) — 모의 load1·시계로 대기·상한·기록을 확인(실제로 자지 않는다)
    def gate_with(loads, limit_s=7200, ncpu=8):
        clk, it = [0.0], iter(loads)

        def sleep(s):
            clk[0] += s
        return W.LoadGate(limit_s=limit_s, l1=lambda: next(it), ncpu=ncpu, sleep=sleep, clock=lambda: clk[0])
    g1 = gate_with([5.0])
    r1 = g1.before()
    case("관문_기준이하_대기없음", r1["gate_wait_s"] == 0 and r1["gate_load1"] == 5.0 and r1["gate_timed_out"] is False and r1["gate_threshold"] == 8.0)
    g2 = gate_with([12.0, 10.0, 8.0])  # 8.0 은 경계(≤) 라 통과
    r2 = g2.before()
    case("관문_30초간격_대기", r2["gate_wait_s"] == 60.0 and r2["gate_load1"] == 12.0 and r2["gate_load1_go"] == 8.0 and not r2["gate_timed_out"])
    g3 = gate_with([20.0] * 300 + [3.0, 20.0, 20.0], limit_s=90)
    r3a = g3.before()
    case("관문_상한_timed_out", r3a["gate_timed_out"] is True and r3a["gate_wait_s"] == 90.0 and r3a["gate_load1_go"] == 20.0)
    r3b = g3.before()
    case("관문_상한후_대기안함", r3b["gate_wait_s"] == 0 and r3b["gate_timed_out"] is True and r3b["gate_unit"] == 2)
    g4 = gate_with([None])
    case("관문_load없음_대기안함", g4.before()["gate_wait_s"] == 0)
    g5 = gate_with([20.0, 20.0, 5.0, 20.0, 20.0, 20.0], limit_s=90)  # 상한은 측정 전체 합
    case("관문_상한_누적", g5.before()["gate_wait_s"] == 60.0 and g5.before()["gate_timed_out"] is True and g5.waited == 90.0)
    case("관문_0초_기록만", gate_with([20.0], limit_s=0).before()["gate_timed_out"] is True)
    gs = eff_samples([110.0] * 20, [100.0] * 20)
    for k, s in enumerate(gs):  # 쌍마다 같은 기록 — 앞 10쌍은 30초 대기, 1쌍은 상한 넘어 기준 위에서 잼
        u = k % 20 + 1
        s.update(gate_unit=u, gate_threshold=8.0, gate_load1=12.0 if u <= 10 else 4.0, gate_load1_go=9.0 if u == 20 else 4.0,
                 gate_wait_s=30.0 if u <= 10 else 0.0, gate_timed_out=u == 20)
    rg = W.assemble(args(part="effect"), gs, None)
    lg = rg["conditions"]["load_gate"]
    case("관문_요약", lg["units"] == 20 and lg["waited_units"] == 10 and lg["wait_total_s"] == 300.0 and lg["timed_out"] is True
         and lg["samples_over_threshold"] == 2 and lg["limit_s"] == 7200 and lg["interval_s"] == 30)
    case("관문_판정불변", rg["web"]["effect"]["result"] == "PASS" and rg["web"]["effect"]["ratio"] == 1.1 and len(rg["samples"]) == 40
         and all("gate_wait_s" in s for s in rg["samples"]))
    case("관문_기록없음_요약0", res["conditions"]["load_gate"]["units"] == 0 and res["conditions"]["load_gate"]["timed_out"] is False)
    # 참고값(D-165) — 라벨 순열 p95 비·중앙값 비, 판정 필드와 분리
    ref = f["reference"]
    case("참고_키", ref["median_ratio"] == 1.1 and set(ref["label_permutation"]) >= {"p95_ratio_p5", "p95_ratio_p50", "p95_ratio_p95", "share_gt_limit"}
         and "reference" not in {m["id"] for m in res["metrics"]})
    same = [float(v) for v in range(100, 140)]
    rp = W.ratio_reference(same[::2], same[1::2], W.EFFECT_RATIO)
    lp = rp["label_permutation"]
    case("참고_순열_분포", lp["p95_ratio_p5"] <= lp["p95_ratio_p50"] <= lp["p95_ratio_p95"] and 0.9 < lp["p95_ratio_p50"] < 1.1
         and rp == W.ratio_reference(same[::2], same[1::2], W.EFFECT_RATIO))  # 고정 씨앗 — 같은 표본이면 같은 값
    case("참고_표본부족_None", W.ratio_reference([1.0] * 19, [1.0] * 20, W.EFFECT_RATIO) is None and r3["web"]["effect"]["reference"] is None)
    case("참고_rel_분리", "reference" in o and o["result"] == "PASS" and o["target_p95_ms"] == 100.0)

    # 포트 — 금지 4개는 거부(run 이 REJECTED 를 낸다, 서버·브라우저를 띄우기 전)
    case("금지포트_REJECTED", all(W.run(args(port=p))["status"] == "REJECTED" for p in (5180, 5220, 5242, 5791)))
    case("번들없음_MISSING", W.run(args(target_bundle="/nonexistent/wwwroot"))["status"] == "MISSING")

    bad = [n for n, ok in cases if not ok]
    for n, ok in cases:
        print(("OK  " if ok else "BAD ") + n)
    print("self-test %s %d/%d" % ("PASS" if not bad else "FAIL", len(cases) - len(bad), len(cases)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
