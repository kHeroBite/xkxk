# B20 웹 PERF-05 절대 측정(D-84) — 제품판 Release 를 헤드리스 Chromium 새 문맥마다 열어 first-frame total 과 tPaint(pdchrome navReady 방식)를 잰다
"""
perf_budget_web.py --part perf05 가 부른다(직접 실행하지 않는다). 자기시험은 perf_budget_web_selftest.py 에 있다.
값
  first_frame_ms : main.js 시작 표식 window.__pdStartup.measures.total(탐색 시작 → 'first-frame' 표식). firstFrameSource 가 'frame' 일 때만 쓰고,
                   'fallback'(표식 대신 대체 경로)·미완료는 null 이다.
  tpaint_ms      : Page.navigate 명령 → 첫 내용 프레임. pdchrome.mjs navReady 와 같은 규칙이다 — 로딩 문구가 보일 때 기준 화면 크기(base,
                   0.25 배 PNG 바이트)를 잡고, 캔버스가 생기고 로딩 문구가 사라진 뒤 크기가 max(base×3, base+6000) 을 넘는 첫 시각. test/web/measure/perf05_web.py 는 고치지 않는다.
조건: 회차마다 새 브라우저 문맥(빈 캐시·저장소), 127.0.0.1, 제품판(PdDiagnostics=false, publish_product). 판정: 각 중앙값 ≤5000ms, 유효 표본 ≥5(부족은 MISSING).
압축 전송(D-93): 서버는 perf_web_serve(사전 압축본 .br>.gz → Content-Encoding)다. 회차마다 브라우저가 실제로 받은 _framework 응답의
  content-encoding(CDP Network.responseReceived)을 세어, 사전 압축본이 있는 응답이 하나라도 무압축이면 그 회차 값을 None 으로 넣는다
  (기존 MISSING 규칙). 증거·제외 사유는 web.perf05.compression·excluded 에 기록만 한다. 같은 회차에 무압축 현재판도 1회 재어
  reference_uncompressed 에 참고로만 남긴다(판정 아님).
기준판 25c31b6 제품판 캐시(perf_alt_hosts_cache diag=false)가 있으면 같은 방식으로 재고 first-frame 상대값을 참고로만 남긴다(판정 아님).
"""
import os
import statistics
import time

import perf_web_serve as WS

LIMIT_MS, MIN_RUNS = 5000.0, 5
STATE_JS = "({h: location.href, c: !!document.querySelector('#out canvas'), l: !!document.getElementById('pd-loading')})"
STARTUP_JS = ("(() => { const s = globalThis.__pdStartup; return s ? {done: !!s.done, source: s.firstFrameSource,"
              " total: s.measures ? s.measures.total : null} : null })()")


def product_bundle(ui, project_dir):
    """현재판 제품판 wwwroot — build_browser.sh 가 PD_DIAG=false 면 publish_product 에 낸다."""
    return os.path.join(ui, *project_dir.split("/"), "bin", "Release", "net11.0-browser", "publish_product", "wwwroot")


def serve(port, root):
    """PERF-05 전용 압축 서버(perf_budget_web.run 이 part=perf05 일 때 공용 _serve 대신 부른다)."""
    return WS.serve(port, root)


def compression_evidence(responses, bundle, exists=os.path.isfile):
    """브라우저가 받은 응답 [{url, encoding, status}] → 압축 증거. ok 는 사전 압축본이 있는 _framework 응답이 1건 이상이고 전부 br/gzip 일 때만."""
    fw = [r for r in responses if "/_framework/" in (r.get("url") or "") and r.get("status") == 200]
    enc = {}
    pre, plain = 0, []
    for r in fw:
        e = (r.get("encoding") or "identity").lower()
        enc[e] = enc.get(e, 0) + 1
        name = r["url"].split("?", 1)[0].rsplit("/_framework/", 1)[1]
        if bundle and any(exists(os.path.join(bundle, "_framework", *name.split("/")) + x) for _, x in WS.ENCODINGS):
            pre += 1
            if e not in ("br", "gzip"):
                plain.append(name)
    ok = pre > 0 and not plain
    why = None if ok else ("사전 압축본 있는 _framework 응답 0건" if pre == 0 else "무압축으로 받은 응답 %d건: %s" % (len(plain), ", ".join(plain[:5])))
    return {"framework_responses": len(fw), "with_precompressed": pre, "encodings": enc, "uncompressed": plain[:10], "ok": ok, "reason": why}


def judge_median(values, limit=LIMIT_MS, n_min=MIN_RUNS, clean=None):
    """(결과, 중앙값). 유효 표본(clean 통과)이 n_min 보다 적으면 MISSING — 부재는 PASS 가 아니다."""
    v = clean(values) if clean else [x for x in values if isinstance(x, (int, float))]
    if len(v) < n_min:
        return "MISSING", (statistics.median(v) if v else None)
    med = statistics.median(v)
    return ("PASS" if med <= limit + 1e-9 else "FAIL"), med


def section(samples, base_commit, clean, worst):
    """web.perf05 — odev-5 판정기 입력(config·samples_first_frame·samples_tpaint·first_frame_median_ms·tpaint_median_ms)."""
    tg = [s for s in samples if s.get("part") == "perf05" and s.get("version") == "target"]
    bs = [s for s in samples if s.get("part") == "perf05" and s.get("version") == "base"]
    ff, tp = [s.get("first_frame_ms") for s in tg], [s.get("tpaint_ms") for s in tg]
    rf, mf = judge_median(ff, clean=clean)
    rt, mt = judge_median(tp, clean=clean)
    ref = None
    if bs:
        bff = [s.get("first_frame_ms") for s in bs]
        bm = statistics.median(clean(bff)) if clean(bff) else None
        ref = {"base_commit": base_commit, "samples_first_frame": bff, "samples_tpaint": [s.get("tpaint_ms") for s in bs],
               "first_frame_median_ms": bm, "delta_pct": round((mf / bm - 1) * 100, 2) if bm and mf else None,
               "note": "참고 기록만(D-84) — 판정에 쓰지 않는다"}
    raw = [s for s in samples if s.get("part") == "perf05" and s.get("version") == "target_uncompressed"]
    rff, rtp = [s.get("first_frame_ms") for s in raw], [s.get("tpaint_ms") for s in raw]
    med = lambda v: statistics.median(clean(v)) if clean(v) else None  # noqa: E731
    unc = {"samples_first_frame": rff, "samples_tpaint": rtp, "first_frame_median_ms": med(rff), "tpaint_median_ms": med(rtp),
           "compression": [s.get("compression") for s in raw], "note": "무압축 전송 참고 기록만(D-93) — 판정에 쓰지 않는다"} if raw else None
    return {"id": "PERF-05", "config": "product", "n_min": MIN_RUNS, "limit_ms": LIMIT_MS, "samples_first_frame": ff, "samples_tpaint": tp,
            "first_frame_sources": [s.get("first_frame_source") for s in tg], "samples_tcanvas": [s.get("tcanvas_ms") for s in tg],
            "first_frame_median_ms": mf, "tpaint_median_ms": mt, "result_first_frame": rf, "result_tpaint": rt,
            "result": worst([rf, rt]), "base_reference": ref, "transfer": "compressed",
            "compression": [s.get("compression") for s in tg],
            "excluded": [{"seq": s.get("seq"), "reason": s["excluded_reason"]} for s in tg if s.get("excluded_reason")],
            "reference_uncompressed": unc}


def shot_size(cdp):
    lm = cdp.send("Page.getLayoutMetrics")
    v = lm["cssLayoutViewport"]
    r = cdp.send("Page.captureScreenshot", {"format": "png", "clip": {"x": 0, "y": 0, "width": v["clientWidth"], "height": v["clientHeight"], "scale": 0.25}})
    return len(r.get("data") or "")


def _eval(page, js):
    try:
        return page.evaluate(js)
    except Exception:  # noqa: BLE001 — 탐색 중 문맥 교체는 다음 회차에 다시 읽는다
        return None


def one_run(br, port, viewport, timeout_s=120.0):
    """새 문맥 1회 → {first_frame_ms, tpaint_ms, tcanvas_ms, first_frame_source, base_shot, responses}. 문맥은 반드시 닫는다.
    responses 는 브라우저가 실제로 받은 응답의 url·status·content-encoding(CDP Network.responseReceived)이다."""
    ctx = br.new_context(viewport=viewport)
    try:
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        responses = []

        def on_resp(ev):
            r = ev.get("response") or {}
            h = {str(k).lower(): v for k, v in (r.get("headers") or {}).items()}
            responses.append({"url": r.get("url"), "status": r.get("status"), "encoding": h.get("content-encoding")})
        cdp.on("Network.responseReceived", on_resp)
        cdp.send("Network.enable")
        t0 = time.perf_counter()
        el = lambda: round((time.perf_counter() - t0) * 1000, 1)  # noqa: E731
        cdp.send("Page.navigate", {"url": "http://127.0.0.1:%d/" % port})
        base, t_canvas, t_paint = 0, None, None
        while t_paint is None and el() < timeout_s * 1000:
            st = _eval(page, STATE_JS)
            if st and st.get("h") != "about:blank":
                if not base and st.get("l") and not st.get("c"):
                    base = shot_size(cdp)
                if st.get("c") and not st.get("l") and t_canvas is None:
                    t_canvas = el()
                if t_canvas is not None and shot_size(cdp) > max(base * 3, base + 6000):
                    t_paint = el()
            time.sleep(0.03 if t_canvas is None else 0.08)
        info = None
        while el() < timeout_s * 1000:
            info = _eval(page, STARTUP_JS)
            if info and info.get("done"):
                break
            time.sleep(0.2)
        ok = bool(info and info.get("done") and info.get("source") == "frame" and isinstance(info.get("total"), (int, float)))
        return {"first_frame_ms": float(info["total"]) if ok else None, "tpaint_ms": t_paint, "tcanvas_ms": t_canvas,
                "first_frame_source": (info or {}).get("source"), "base_shot": base, "responses": list(responses)}
    finally:
        ctx.close()


def gate(r, bundle, compress):
    """측정 1회 결과 r 에 압축 증거를 붙인다. 압축 회차인데 증거가 미충족이면 first_frame_ms·tpaint_ms 를 None 으로(판정 표본 제외)."""
    ev = compression_evidence(r.pop("responses", []) or [], bundle)
    out = dict(r, compression=ev)
    if compress and not ev["ok"]:
        out.update(first_frame_ms=None, tpaint_ms=None, excluded_reason="압축 전송 미충족: %s" % ev["reason"])
    return out


def measure(br, root, a, target, base, samples, with_load, viewport):
    """회차마다 현재판(압축, 판정) → 현재판(무압축, 참고) → 기준판(압축, 참고) 순서로 runs 회. 기준판이 없으면 건너뛴다. load1·cpu_pct 는 기록만."""
    for i in range(a.perf05_runs):
        for ver, bundle, compress in (("target", target, True), ("target_uncompressed", target, False), ("base", base, True)):
            if not bundle:
                continue
            root.path, root.compress = bundle, compress
            r, ld = with_load(lambda: one_run(br, a.port, viewport))
            r = gate(r, bundle, compress)
            samples.append(dict({"part": "perf05", "version": ver, "seq": i + 1, "value": r.get("first_frame_ms")}, **r, **ld))
    root.compress = True
