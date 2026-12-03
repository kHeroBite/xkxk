# B20 웹 성능 예산 측정기 — 헤드리스 Chromium 에서 PERF-12 등록 창 열기(현재판 대 기준판 25c31b6 직접 열기 ×1.05)와 효과 켬/끔(×1.15)을 doc.open.grid p95 로 잰다(D-58·D-69·D-80)
"""
사용
  python3 -B perf_budget_web.py --out logs/b20/raw/perf_budget_web.json [--part both|rel|effect] [--n 20] [--warmup 2] [--rounds 2]
         [--target-bundle <현재판 wwwroot>] [--base-bundle <기준판 wwwroot>] [--base-commit 25c31b6] [--repo /mnt/c/DATA/Project/xkxk]
         [--port 5262] [--effect fadeZoom] [--motion subtle] [--gate-limit-s 7200]   |  --part perf05 [--perf05-runs 5] — 제품판 first-frame·tPaint(D-84, perf_budget_web_perf05.py)
  python3 -B perf_budget_web.py --self-test      (브라우저·서버 없이 계산만, perf_budget_web_selftest.py)
조건: 자체 headless Chromium(Playwright launch, 임시 프로필)·정적 서버 127.0.0.1 만, 사용자 Chrome 무접촉, 종료는 자기 브라우저·서버만.
  포트 5180·5220·5242·5791 은 REJECTED. PC 비움 비요구(pc_away_required=false, D-58). 회차별 load1·cpu_pct 는 기록만(D-74).
  기준판 번들은 perf_alt_hosts.py --host web --prepare-only 캐시(perf_alt_hosts_cache 키)만 쓰고, 없으면 MISSING(빌드 안 함).
값: perf.reset 뒤 docs.open grid 1건의 doc.open.grid(열기 명령 → 첫 프레임, perf.ops frame_p50_ms). 1건이 아니면 표본 제외.
  rel 은 판(B·T)을 블록으로 번갈아(rounds) 띄우고 블록마다 warmup 회를 버린다. effect 는 현재판에서 motion 을 덮어쓰고
  motion.open=effect·none 을 번갈아 잰 뒤(첫 1+warmup 회 버림) 되돌린다(perf_motion_open.py 와 같은 절차, 화면 밖).
판정: target p95 <= base p95 × 1.05, on p95 <= off p95 × 1.15, 각 n >= --n(최소 20). p95 는 nearest-rank(ceil(0.95n) 번째, D-87).
부하 관문(D-165): effect 는 시행 쌍(on·off), rel 은 시행마다 그 직전에 load1/코어 ≤ 1.0 을 확인하고, 넘으면 30초 간격으로 내려갈 때까지
  기다린 뒤 잰다. 전체 대기 합이 --gate-limit-s(기본 7200초=Q6 상한)를 넘으면 timed_out 으로 표시하고 기다리지 않고 잰다.
  표본마다 gate_load1·gate_wait_s·gate_timed_out 을 남기고 conditions.load_gate 에 요약한다. 판정·표본 선택에는 쓰지 않는다(D-58).
참고(D-165): web.effect·web.open_rel 의 reference 에 라벨 순열 p95 비 분포(5/50/95%)·중앙값 비를 남긴다. 판정 필드와 분리된 참고값이다.
종료 코드: 0=PASS 1=FAIL 2=REJECTED·INVALID·ERROR 3=MISSING(표본 부족·캐시 없음)
"""
import argparse, datetime, json, math, os, random, statistics, sys, time  # noqa: E401

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import perf_alt_hosts_lib as L  # noqa: E402 — 금지 포트·정적 서버·HostOps(커밋 확인·%TEMP%)
import perf_baseline_runs as S  # noqa: E402 — load1·cpu_pct 기록만(D-58)
import perf_budget_web_perf05 as P  # noqa: E402 — PERF-05 절대(first-frame·tPaint, D-84)

TOOL, METRIC = "perf_budget_web", "doc.open.grid"
REL_RATIO, EFFECT_RATIO, MIN_N = 1.05, 1.15, 20
RC = {"PASS": 0, "FAIL": 1, "REJECTED": 2, "INVALID": 2, "ERROR": 2, "MISSING": 3}
ORDER = ["ERROR", "REJECTED", "INVALID", "MISSING", "FAIL", "PASS"]  # 앞쪽이 더 나쁘다
VIEWPORT = {"width": 1600, "height": 900}  # PC형(자동=PC형) 폭
GATE_PER_CORE, GATE_INTERVAL_S, GATE_LIMIT_S = 1.0, 30, 7200  # 부하 관문(D-165) — Q6 와 같은 코어당 1.0·30초 간격·2h 상한
PERM_ITER, PERM_SEED = 2000, 165  # 라벨 순열 참고값(D-165) — 고정 씨앗이라 같은 표본이면 같은 값


def now(): return datetime.datetime.now().astimezone().isoformat(timespec="seconds")  # noqa: E704


def clean(values):
    """유한한 양수만 표본으로 센다. None·NaN·inf·0 이하·비숫자는 뺀다."""
    return [float(v) for v in values or [] if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0]


def percentile(values, q):
    """nearest-rank(D-87) — 정렬 뒤 ceil(q/100·n) 번째 값(1부터). 부동소수 오차는 round(…, 9) 로 막는다."""
    v = sorted(values)
    return v[max(1, math.ceil(round(q / 100.0 * len(v), 9))) - 1] if v else None


def judge_ratio(target, base, ratio, n_min=MIN_N):
    """(결과, 본문). target p95 <= base p95 × ratio. 표본 부족은 MISSING, 기준 p95 가 없으면 INVALID — 부재는 PASS 가 아니다."""
    t, b = clean(target), clean(base)
    body = {"n_target": len(t), "n_base": len(b), "n_min": n_min, "limit_ratio": ratio,
            "target_p95_ms": percentile(t, 95), "base_p95_ms": percentile(b, 95)}
    if len(t) < n_min or len(b) < n_min:
        return "MISSING", body
    if not body["base_p95_ms"] or body["target_p95_ms"] is None:
        return "INVALID", body
    body["limit_ms"] = round(body["base_p95_ms"] * ratio, 3)
    body["ratio"] = round(body["target_p95_ms"] / body["base_p95_ms"], 4)
    return ("PASS" if body["target_p95_ms"] <= body["limit_ms"] + 1e-9 else "FAIL"), body


def ratio_reference(target, base, ratio, n_min=MIN_N, iterations=PERM_ITER, seed=PERM_SEED):
    """참고값(D-165) — 판정에 쓰지 않는다. 중앙값 비와, 두 묶음의 라벨(target·base)을 고정 씨앗으로 무작위로 섞었을 때의 p95 비 분포.
    분포가 넓으면 관측 p95 비가 잡음 범위인지 가늠할 수 있다. 표본 부족·기준 p95 0 이면 None."""
    t, b = clean(target), clean(base)
    if len(t) < n_min or len(b) < n_min or not percentile(b, 95):
        return None
    obs, pool, rng, rs = percentile(t, 95) / percentile(b, 95), t + b, random.Random(seed), []
    for _ in range(iterations):
        rng.shuffle(pool)
        rs.append(percentile(pool[:len(t)], 95) / percentile(pool[len(t):], 95))
    rs.sort()
    q = lambda p: round(rs[min(len(rs) - 1, int(p * len(rs)))], 4)  # noqa: E731
    return {"median_ratio": round(statistics.median(t) / statistics.median(b), 4),
            "label_permutation": {"iterations": iterations, "seed": seed, "p95_ratio_p5": q(0.05), "p95_ratio_p50": q(0.50), "p95_ratio_p95": q(0.95),
                                  "share_ge_observed": round(sum(r >= obs - 1e-12 for r in rs) / float(len(rs)), 4),
                                  "share_gt_limit": round(sum(r > ratio + 1e-9 for r in rs) / float(len(rs)), 4)},
            "note": "참고만 — 판정·표본 선택에 쓰지 않음(D-165)"}


def rel_section(samples, base_commit, n_min=MIN_N):
    """PERF-12-rel-web — b20_gate a10 이 읽는 web.open_rel 키(base_commit·n_base·n_target·base_p95_ms·target_p95_ms)."""
    tv = [s["value"] for s in samples if s.get("part") == "rel" and s.get("version") == "target"]
    bv = [s["value"] for s in samples if s.get("part") == "rel" and s.get("version") == "base"]
    r, body = judge_ratio(tv, bv, REL_RATIO, n_min)
    return dict(body, id="PERF-12-rel-web", metric=METRIC, base_commit=base_commit, result=r, samples_target=tv, samples_base=bv,
                reference=ratio_reference(tv, bv, REL_RATIO, n_min))


def effect_section(samples, n_min=MIN_N):
    """PERF-12-effect-web — web.effect 키(n_on·n_off·on_p95_ms·off_p95_ms)."""
    on = [s["value"] for s in samples if s.get("part") == "effect" and s.get("version") == "on"]
    off = [s["value"] for s in samples if s.get("part") == "effect" and s.get("version") == "off"]
    r, b = judge_ratio(on, off, EFFECT_RATIO, n_min)
    body = {"n_on": b["n_target"], "n_off": b["n_base"], "n_min": n_min, "limit_ratio": EFFECT_RATIO,
            "on_p95_ms": b["target_p95_ms"], "off_p95_ms": b["base_p95_ms"], "limit_ms": b.get("limit_ms"), "ratio": b.get("ratio")}
    return dict(body, id="PERF-12-effect-web", metric=METRIC, result=r, samples_on=on, samples_off=off,
                reference=ratio_reference(on, off, EFFECT_RATIO, n_min))


def worst(results):
    return min(results, key=ORDER.index) if results else "MISSING"


def metrics_rows(web, src):  # 종합 판정기용 PERF-12 요약 행(판정기는 web.* 원본 표본으로 다시 계산한다)
    keys = (("open_rel", "target_p95_ms", "base_p95_ms"), ("effect", "on_p95_ms", "off_p95_ms"))
    return [{"id": s["id"], "host": "web", "value": s.get(val), "base": s.get(base), "limit": s.get("limit_ms"), "limit_ratio": s["limit_ratio"],
             "unit": "ms", "result": s["result"], "source": src} for s, val, base in ((web.get(k), v, b) for k, v, b in keys) if s]


def conditions(a, samples, base_bundle):
    pick = lambda k: [s.get(k) for s in samples]  # noqa: E731
    p5 = a.part == "perf05"
    return {"build_conf": "Release(PdDiagnostics=false, 제품판)" if p5 else "Release(PdDiagnostics=true, 진단 브리지 pdAutomation)",
            "warmup": 0 if p5 else a.warmup, "n": a.perf05_runs if p5 else a.n, "rounds": a.rounds,
            "measure_mode": S.MEASURE_MODE["web"], "pc_away_required": S.PC_AWAY_REQUIRED, "load1": pick("load1"), "cpu_pct": pick("cpu_pct"),
            "load": S.load_summary(samples), "browser": "Playwright Chromium headless(임시 프로필, 사용자 Chrome 무접촉)",
            "bind": "127.0.0.1", "port": a.port, "viewport": VIEWPORT, "target_bundle": a.target_bundle, "base_bundle": base_bundle,
            "effect": a.effect, "motion": a.motion, "load_gate": gate_summary(samples, a)}


def gate_summary(samples, a):
    """부하 관문 요약(D-165) — 표본의 gate_* 기록에서 계산한다. 기록만 하며 판정·표본 선택에 쓰지 않는다."""
    g = [s for s in samples if "gate_wait_s" in s]
    units = {(s.get("part"), s.get("gate_unit")): s for s in g}.values()  # 쌍(effect)·시행(rel) 단위로 한 번씩
    thr = g[0]["gate_threshold"] if g else GATE_PER_CORE * (os.cpu_count() or 1)
    return {"applies_to": "effect=시행 쌍 직전, rel=시행 직전 (perf05 는 미적용)", "per_core": GATE_PER_CORE, "threshold_load1": round(thr, 3),
            "interval_s": GATE_INTERVAL_S, "limit_s": getattr(a, "gate_limit_s", GATE_LIMIT_S),
            "units": len(units), "waited_units": sum(1 for s in units if s["gate_wait_s"] > 0),
            "wait_total_s": round(sum(s["gate_wait_s"] for s in units), 1), "timed_out": any(s.get("gate_timed_out") for s in units),
            "samples_over_threshold": sum(1 for s in g if isinstance(s.get("gate_load1_go"), (int, float)) and s["gate_load1_go"] > s["gate_threshold"]),
            "note": "기록만 — 판정·시행 무효·결과 선택에 쓰지 않음(D-58·D-165)"}


class LoadGate:
    """시행(쌍) 직전 부하 관문(D-165). load1 이 per_core×ncpu 이하가 될 때까지 interval_s 간격으로 기다린다.
    이 측정 전체의 대기 합이 limit_s 에 닿으면 timed_out 이 되고, 그 뒤로는 기다리지 않고 바로 잰다(기준 불변, 표본은 버리지 않는다).
    load1 을 읽지 못하면(None) 기다리지 않는다. l1·sleep·clock·ncpu 는 자체 시험이 모의값으로 바꾼다."""

    def __init__(self, limit_s=GATE_LIMIT_S, per_core=GATE_PER_CORE, interval_s=GATE_INTERVAL_S, l1=None, ncpu=None, sleep=time.sleep, clock=time.monotonic):
        self.limit_s, self.interval_s, self.sleep, self.clock = limit_s, interval_s, sleep, clock
        self.l1 = l1 or S.load1
        self.threshold = per_core * (ncpu or os.cpu_count() or 1)
        self.waited, self.timed_out, self.unit = 0.0, False, 0

    def before(self):
        """관문을 통과시키고 이 단위의 기록(gate_*)을 돌려준다. 호출자는 그 단위의 표본 모두에 같은 기록을 붙인다."""
        self.unit += 1
        t0 = self.clock()
        first = cur = self.l1()
        while not self.timed_out and cur is not None and cur > self.threshold:
            if self.waited + (self.clock() - t0) >= self.limit_s:
                self.timed_out = True
                break
            self.sleep(self.interval_s)
            cur = self.l1()
        w = self.clock() - t0
        self.waited += w
        return {"gate_unit": self.unit, "gate_threshold": self.threshold, "gate_load1": first, "gate_load1_go": cur, "gate_wait_s": round(w, 1), "gate_timed_out": self.timed_out}


def assemble(a, samples, base_bundle, extra=None, status=None):
    """결과 JSON 전체. status 가 주어지면(중단) 그 값을 우선한다."""
    web = {}
    if a.part in ("both", "rel"):
        web["open_rel"] = rel_section(samples, a.base_commit, a.n)
    if a.part in ("both", "effect"):
        web["effect"] = effect_section(samples, a.n)
    if a.part == "perf05":
        web["perf05"] = P.section(samples, a.base_commit, clean, worst)
    st = status or worst([s["result"] for s in web.values()])
    res = {"tool": TOOL, "id": "PERF-05" if a.part == "perf05" else "PERF-12-web", "host": "web", "metric": METRIC, "generated": now(), "status": st, "rc": RC[st],
           "pc_away_required": S.PC_AWAY_REQUIRED, "measure_mode": S.MEASURE_MODE["web"], "base_commit": a.base_commit,
           "conditions": conditions(a, samples, base_bundle), "web": web, "metrics": metrics_rows(web, a.out), "samples": samples}
    res.update(extra or {})
    return res


def call(page, cmd, **kw):  # ---- 이 아래는 브라우저 측정(자체 시험은 여기까지 오지 않는다) ----
    body = json.dumps({"cmd": cmd, "args": kw}, ensure_ascii=False)
    try:
        return json.loads(page.evaluate("b => window.pdAutomation.invoke(b)", body))
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": "EXC " + str(e)[:200]}


def need(page, cmd, **kw):
    r = call(page, cmd, **kw)
    if not r.get("ok"):
        raise RuntimeError("%s 실패: %s" % (cmd, r.get("error")))
    return r.get("result")


def pick_single(ops, name=METRIC, field="frame_p50_ms"):
    """perf.ops 결과(목록)에서 name 이 1건만 기록됐을 때 그 값. 아니면 None."""
    o = next((x for x in ops or [] if isinstance(x, dict) and x.get("name") == name), None)
    v = (o or {}).get(field)
    return float(v) if o and o.get("count") == 1 and isinstance(v, (int, float)) and not isinstance(v, bool) else None


def open_trial(page):
    call(page, "docs.close", all=True)
    time.sleep(0.5)
    need(page, "perf.reset")
    need(page, "docs.open", kind="grid", count=1)
    need(page, "wait.for", docCount=1, timeout=20000)
    time.sleep(0.8)
    return pick_single(need(page, "perf.ops", op=METRIC))


def start_page(br, port):
    ctx = br.new_context(viewport=VIEWPORT)
    page = ctx.new_page()
    page.goto("http://127.0.0.1:%d/?fresh" % port, wait_until="load", timeout=120000)
    page.wait_for_function("() => window.pdAutomation && window.pdAutomation.invoke", timeout=180000)
    for _ in range(90):
        if call(page, "status").get("ok"):
            break
        time.sleep(1)
    time.sleep(3.0)  # 시작 직후 백그라운드 초기화가 첫 시행에 겹치지 않게
    return ctx, page


def record(samples, part, version, seq, fn, gate=None):
    v, ld = S.with_load(fn)
    samples.append(dict({"part": part, "version": version, "seq": seq, "value": v}, **dict(ld, **(gate or {}))))


def measure_rel(br, root, a, base_bundle, samples, gate):
    per = int(math.ceil(a.n / float(a.rounds)))
    seq = 0
    for r in range(a.rounds):
        for ver in (("base", "target") if r % 2 == 0 else ("target", "base")):
            root.path = base_bundle if ver == "base" else a.target_bundle
            ctx, page = start_page(br, a.port)
            try:
                for _ in range(a.warmup):
                    open_trial(page)  # 예열 — 버린다
                for _ in range(per):
                    seq += 1
                    g = gate.before()  # 시행 직전 부하 관문(D-165) — rel 은 쌍이 아니라 판 블록이라 시행마다
                    record(samples, "rel", ver, seq, lambda: open_trial(page), g)
            finally:
                ctx.close()


def set_open_effect(page, value):
    for key, v in (("motion.open", value), ("motion.close", "none")):
        r = need(page, "style.effect.set", key=key, value=v) or {}
        if not r.get("applied"):
            raise RuntimeError("%s=%s 가 적용되지 않았다: %s" % (key, v, r))


def measure_effect(br, root, a, samples, motion, gate):
    root.path = a.target_bundle
    ctx, page = start_page(br, a.port)
    try:
        state0 = need(page, "style.state") or {}
        motion["before_override"] = (state0.get("overrides") or {}).get("motion") or None
        try:
            need(page, "style.effect.set", key="motion", value=a.motion)
            raw = ((need(page, "style.state") or {}).get("resources") or {}).get("PdStyleMotionMs")  # 웹은 문자열('120')로 온다
            motion["applied_ms"] = ms = float(raw) if str(raw).replace(".", "", 1).isdigit() else 0.0
            if ms <= 0:
                raise ValueError("motion=%s 의 적용 재생 시간이 0ms 다(PdStyleMotionMs=%r)" % (a.motion, raw))
            seq = 0
            for i in range(1 + a.warmup + a.n):
                g = gate.before() if i > a.warmup else None  # 잴 시행 쌍 직전 부하 관문(D-165) — 버리는 예열 쌍은 기다리지 않는다
                for arm in (("on", "off") if i % 2 else ("off", "on")):
                    set_open_effect(page, a.effect if arm == "on" else "none")
                    if i <= a.warmup:
                        open_trial(page)  # 첫 1+warmup 회는 버린다
                        continue
                    seq += 1
                    record(samples, "effect", arm, seq, lambda: open_trial(page), g)
        finally:
            for key in ("motion.open", "motion.close", "motion.switch"):
                call(page, "style.effect.set", key=key, value="")
            call(page, "style.effect.set", key="motion", value=motion.get("before_override") or "")
            motion["restored_ms"] = ((call(page, "style.state").get("result") or {}).get("resources") or {}).get("PdStyleMotionMs")
    finally:
        ctx.close()


def resolve_base(a, diag="true"):
    """기준판 번들 경로(캐시 적중) 또는 None. 빌드하지 않는다. diag="false" 는 제품판 캐시(perf05 참고용)."""
    if a.base_bundle:
        return a.base_bundle if os.path.isfile(os.path.join(a.base_bundle, "index.html")) else None
    import perf_alt_hosts_cache as C  # noqa: PLC0415 — 측정 때만 부른다(자체 시험은 캐시를 읽지 않음)
    ops = L.HostOps(a)
    return C.lookup(ops.win_temp(), C.cache_key(ops.resolve_commit(a.base_commit), "web", diag))


def run(a):
    samples, motion = [], {"override": a.motion}
    extra = {"started": now(), "motion": motion}
    base = None
    if not L.port_ok(a.port):
        return assemble(a, samples, None, dict(extra, reason="금지 포트 %s(%s)" % (a.port, L.REJECT_PORTS)), "REJECTED")
    if not os.path.isfile(os.path.join(a.target_bundle, "index.html")):
        return assemble(a, samples, None, dict(extra, reason="현재판 번들 index.html 없음: %s" % a.target_bundle), "MISSING")
    if a.part in ("both", "rel"):
        base = resolve_base(a)
        if not base:
            why = "기준판 %s 웹 캐시 없음 — perf_alt_hosts.py --host web --prepare-only 먼저" % a.base_commit
            return assemble(a, samples, None, dict(extra, reason=why), "MISSING")
    elif a.part == "perf05":
        base = resolve_base(a, "false")  # 기준판 제품판 — 없으면 참고 기록 없이 현재판만 잰다
    from playwright.sync_api import sync_playwright  # noqa: PLC0415
    root = type("Root", (), {"path": None})()
    gate = LoadGate(limit_s=getattr(a, "gate_limit_s", GATE_LIMIT_S))  # rel·effect 가 함께 쓰는 관문 — 대기 상한은 측정 전체 합
    srv = (P.serve if a.part == "perf05" else L._serve)(a.port, root)  # 127.0.0.1 자기 서버 — PERF-05 는 압축 전송(D-93), 그 밖은 공용 무압축
    status = None
    try:
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)  # 자체 headless Chromium, 임시 프로필
            try:
                if a.part == "perf05":
                    P.measure(br, root, a, a.target_bundle, base, samples, S.with_load, VIEWPORT)
                elif base:
                    measure_rel(br, root, a, base, samples, gate)
                if a.part in ("both", "effect"):
                    measure_effect(br, root, a, samples, motion, gate)
            finally:
                br.close()
    except Exception as e:  # noqa: BLE001 — 기록하고 판정은 ERROR
        extra["reason"] = "%s: %s" % (type(e).__name__, str(e)[:300])
        status = "INVALID" if isinstance(e, ValueError) else "ERROR"
    finally:
        srv.shutdown()
        srv.server_close()
    extra["finished"] = now()
    return assemble(a, samples, base, extra, status)


def main():
    ap = argparse.ArgumentParser(description="B20 웹 PERF-12 예산 측정(헤드리스)")
    ap.add_argument("--self-test", action="store_true", help="계산만 시험(perf_budget_web_selftest.py)")
    ap.add_argument("--part", choices=("both", "rel", "effect", "perf05"), default="both")
    for name, kw in (("--out", {}), ("--perf05-runs", {"type": int, "default": P.MIN_RUNS}), ("--n", {"type": int, "default": MIN_N}), ("--warmup", {"type": int, "default": 2}),
                     ("--rounds", {"type": int, "default": 2}), ("--target-bundle", {}), ("--base-bundle", {}),
                     ("--base-commit", {"default": "25c31b6"}), ("--repo", {"default": "/mnt/c/DATA/Project/xkxk"}),
                     ("--port", {"type": int, "default": 5262}), ("--effect", {"default": "fadeZoom"}), ("--motion", {"default": "subtle"}),
                     ("--gate-limit-s", {"type": int, "default": GATE_LIMIT_S})):  # 부하 관문 전체 대기 상한(D-165, 0 이면 기다리지 않고 기록만)
        ap.add_argument(name, **kw)
    a = ap.parse_args()
    if a.self_test:
        import perf_budget_web_selftest as T  # noqa: PLC0415
        return T.main()
    if not a.out or a.n < MIN_N or a.rounds < 1 or a.warmup < 0 or a.perf05_runs < P.MIN_RUNS or a.gate_limit_s < 0:
        ap.print_usage()
        print("--out 필수, --n ≥ %d, --rounds ≥ 1, --perf05-runs ≥ %d, --gate-limit-s ≥ 0" % (MIN_N, P.MIN_RUNS))
        return 2
    a.out = os.path.abspath(a.out)
    dflt = (P.product_bundle(L.UI, L.host_identity.get("browser.project_dir")) if a.part == "perf05"  # 제품판(PdDiagnostics=false)
            else os.path.join(L.UI, *L.host_identity.get("browser.bundle_release").split("/")))
    a.target_bundle = os.path.abspath(a.target_bundle or dflt)
    a.base_bundle = os.path.abspath(a.base_bundle) if a.base_bundle else None
    res = run(a)
    L.write_json(a.out, res)
    print(json.dumps({"tool": TOOL, "status": res["status"], "rel": (res["web"].get("open_rel") or {}).get("result"),
                      "effect": (res["web"].get("effect") or {}).get("result"), "perf05": (res["web"].get("perf05") or {}).get("result"), "reason": res.get("reason")}, ensure_ascii=False))
    return res["rc"]


if __name__ == "__main__":
    sys.exit(main())
