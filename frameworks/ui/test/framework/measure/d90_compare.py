# D-90 판 대 판 기동 비교(수정 전 62e9bcd 판 대 현재판) — 데스크톱·웹, 기동 지표 7개·파생 구간, 예열 버림·ABBA 교대·묶음, 공식은 build_ms 중앙값 규칙
"""
사용:
  python3 -B d90_compare.py --host desktop --out <결과.json> --jsonl <원자료.jsonl> [--pairs 5] [--batch A] [--warmup 1] [--base-commit 62e9bcd] [--port 5893]
  python3 -B d90_compare.py --host web --base-bundle <62e9bcd wwwroot> --target-bundle <현재 wwwroot> --out ... --jsonl ... [--shots <폴더>]
  python3 -B d90_compare.py --host desktop|web --summarize --jsonl <원자료.jsonl>... --out <결과.json>   (원자료만으로 다시 요약 — 묶음 A·B 합치기)
  python3 -B d90_compare.py --self-test                                                                  (앱 없음 — 계산·순서·요약만)
절차(odev-9 d90_build_ms_analysis.md §R5, 리드 확정): 판마다 예열 --warmup 회(버림, warmup=true 로 남김) → 쌍 i 가 홀수면 기준→현재, 짝수면 현재→기준(ABBA).
  기동은 1회마다 자식 프로세스(--once)로 띄워 같은 프로세스 웹 재기동 멈춤을 피한다. 데스크톱은 perf_budget_desktop_lib.launch(화면 밖·임시 --data-dir·자기 PID),
  웹은 perf_menu_open_hosts.launch_web(자체 헤드리스·임시 프로필). 금지 포트 5180·5220·5242·5791 은 거부한다. PC 비움 요구 없음(D-58), load1 은 기록만.
지표: perf.get 의 host_main·host_platform·host_lifetime_start·app_settings·app_vm·app_view·host_main_created(_ms), perf.modules 의 build_ms·framework_init_ms·
  total_configure_ms·count·stages. 파생 구간 seg_* 는 §R5-1 정의. 웹에서 없는 지표는 null 로 남긴다.
공식 출력(summary): 지표마다 기준·현재 중앙값, n, result = 현재 ≤ 기준이면 PASS(판마다 n≥5 아니면 MISSING). 공식은 데스크톱 build_ms·host_main_created_ms,
  웹 build_ms(D-115, official_result = FAIL > MISSING > PASS, a18 §4.2·D-114)이고 perf_budget_judge --build-compare-<host> 가 다시 계산해 판정한다. 나머지는 참고. 2배 재측정(D-75)은 --summarize 로 합친다.
보조 기록(aux, 판정 아님): 지표마다 쌍 차 d=현재−기준의 중앙값·평균·부호 수·붓스트랩 95% 구간(2000회, 시드 고정)과 묶음별 값, 묶음 재현
  ('증가' = 모든 묶음에서 중앙값 d>0 이고 구간 하한>0, 그 밖은 '판정 불가(잡음 범위)' 또는 '증가 아님'). FAIL 을 덮지 않는다.
"""
import argparse
import json
import os
import random
import statistics
import subprocess
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REJECT_PORTS = (5180, 5220, 5242, 5791)
PERF_KEYS = ("host_main_ms", "host_platform_ms", "host_lifetime_start_ms", "app_settings_ms", "app_vm_ms", "app_view_ms", "host_main_created_ms")
MOD_KEYS = ("build_ms", "framework_init_ms", "total_configure_ms", "count")
SEGS = ("seg_runtime", "seg_host_pre", "seg_build", "seg_platform", "seg_settings", "seg_vm", "seg_view", "seg_window")
SUMMARY_KEYS = ("build_ms", "host_main_created_ms", "total_configure_ms", "framework_init_ms") + PERF_KEYS[:-1] + SEGS
MIN_N, BOOT = 5, 2000  # 판마다 표본 하한(§4.2), 붓스트랩 재표본 수(§R5-3)
OFFICIAL = {"desktop": ("build_ms", "host_main_created_ms"), "web": ("build_ms",)}  # D-114·D-115 — 웹 호스트는 host_main_created_ms 미기록
worst = lambda rs: "FAIL" if "FAIL" in rs else "MISSING" if "MISSING" in rs else "PASS"  # noqa: E731


log = lambda m: print(time.strftime("%H:%M:%S"), m, flush=True)  # noqa: E731


def load1():
    try:
        return float(open("/proc/loadavg").read().split()[0])
    except (OSError, ValueError):
        return None


def num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def find(d, key):
    """중첩 응답에서 key 의 스칼라 값을 찾는다(perf.get·perf.modules 응답 모양 차이 흡수)."""
    if isinstance(d, dict):
        if key in d and not isinstance(d[key], (dict, list)):
            return d[key]
        for v in d.values():
            r = find(v, key)
            if r is not None:
                return r
    elif isinstance(d, list):
        for v in d:
            r = find(v, key)
            if r is not None:
                return r
    return None


def segments(s):
    """§R5-1 파생 구간(ms). 재료가 하나라도 없으면 그 구간은 null."""
    g = {k: num(s.get(k)) for k in PERF_KEYS + ("build_ms",)}

    def sub(a, *bs):
        return None if g[a] is None or any(g[b] is None for b in bs) else round(g[a] - sum(g[b] for b in bs), 3)
    return {"seg_runtime": g["host_main_ms"], "seg_host_pre": sub("host_lifetime_start_ms", "host_main_ms", "build_ms"),
            "seg_build": g["build_ms"], "seg_platform": sub("host_platform_ms", "host_lifetime_start_ms"),
            "seg_settings": sub("app_settings_ms", "host_platform_ms"), "seg_vm": sub("app_vm_ms", "app_settings_ms"),
            "seg_view": sub("app_view_ms", "app_vm_ms"), "seg_window": sub("host_main_created_ms", "app_view_ms")}


def sample(call, meta):
    m, g = call("perf.modules") or {}, call("perf.get") or {}
    s = dict(meta, load1=load1())
    s.update({k: find(g, k) for k in PERF_KEYS})
    s.update({k: find(m, k) for k in MOD_KEYS})
    st = m.get("stages") if isinstance(m, dict) else None
    s["stages"] = st if isinstance(st, (list, dict)) else None
    s.update(segments(s))
    return s


def plan(pairs, warmup, batch):
    """(which, meta) 순서 — 판마다 예열 warmup 회 → 쌍 i 홀수 base→target, 짝수 target→base."""
    out = [(w, {"batch": batch, "warmup": True, "seq": k + 1}) for k in range(warmup) for w in ("base", "target")]
    for i in range(1, pairs + 1):
        order = ("base", "target") if i % 2 else ("target", "base")
        out += [(w, {"batch": batch, "warmup": False, "pair": i, "first": order[0]}) for w in order]
    return out


def launch_once(a, which, meta):
    """현재 프로세스에서 기동 1회 → 표본 1개(실패는 error 칸)."""
    sys.path.insert(0, HERE)
    meta = dict(meta, which=which, host=a.host)
    if a.host == "web":
        import perf_menu_open_hosts as H
        ns = types.SimpleNamespace(bundle=a.base_bundle if which == "base" else a.target_bundle, port=a.port, host="web", shots=a.shots)
        ctx = H.launch_web(ns, log)
    else:
        import perf_budget_desktop_lib as L
        exe, why = L.base_exe_from_cache(a.base_commit) if which == "base" else (None, None)
        if which == "base" and not exe:
            return dict(meta, error="기준판 캐시 없음: %s" % why)
        ctx = L.launch(which, exe, a.conf, a.port, a.by, log, "d90")
    with ctx as (call, info):
        if call is None:
            return dict(meta, error=(info or {}).get("reason"))
        time.sleep(a.settle)
        s = sample(call, meta)
        s["pid"] = (info or {}).get("pid")
        return s


def summarize(samples):
    """공식(중앙값 규칙) + 보조(쌍 차·묶음 재현)."""
    use = [s for s in samples if not s.get("warmup") and not s.get("error")]
    summ, aux = {}, {}
    for k in SUMMARY_KEYS:
        b = [num(s.get(k)) for s in use if s.get("which") == "base" and num(s.get(k)) is not None]
        t = [num(s.get(k)) for s in use if s.get("which") == "target" and num(s.get(k)) is not None]
        bm = round(statistics.median(b), 3) if b else None
        tm = round(statistics.median(t), 3) if t else None
        res = "MISSING" if bm is None or tm is None or len(b) < MIN_N or len(t) < MIN_N else ("PASS" if tm <= bm else "FAIL")
        summ[k] = {"before_median": bm, "after_median": tm, "n_before": len(b), "n_after": len(t), "result": res}
        aux[k] = pair_stats(use, k)
    return summ, aux


def boot_ci(d, seed=90):
    if len(d) < 2:
        return None
    rnd = random.Random(seed)
    meds = sorted(statistics.median(rnd.choices(d, k=len(d))) for _ in range(BOOT))
    return [round(meds[int(0.025 * BOOT)], 3), round(meds[int(0.975 * BOOT) - 1], 3)]


def diffs(use, k, batch=None):
    by = {}
    for s in use:
        if batch is None or str(s.get("batch")) == batch:
            p = s.get("pair", s.get("seq"))  # otest-1 임시본 원자료는 seq 로 짝을 맞춘다
            if num(s.get(k)) is not None and p is not None:
                by.setdefault((s.get("batch"), p), {})[s.get("which")] = num(s.get(k))
    return [round(v["target"] - v["base"], 3) for _, v in sorted(by.items(), key=lambda t: (str(t[0][0]), t[0][1])) if "base" in v and "target" in v]


def one_stats(d):
    if not d:
        return {"n_pairs": 0}
    ci = boot_ci(d)
    return {"n_pairs": len(d), "median_d": round(statistics.median(d), 3), "mean_d": round(statistics.mean(d), 3),
            "plus": sum(1 for x in d if x > 0), "minus": sum(1 for x in d if x < 0), "ci95": ci,
            "increase": bool(statistics.median(d) > 0 and ci and ci[0] > 0)}


def pair_stats(use, k):
    batches = sorted({str(s.get("batch")) for s in use})
    per = {b: one_stats(diffs(use, k, b)) for b in batches}
    live = [v for v in per.values() if v.get("n_pairs")]
    flags = [v["increase"] for v in live]
    if not live:
        verdict = None
    elif all(flags):  # §R5-3: 묶음 A·B 둘 다에서 증가여야 '증가' — 묶음 1개면 재현 미확인
        verdict = "증가" if len(live) >= 2 else "판정 불가(묶음 1개 — 재현 미확인)"
    elif any(flags) or any(v["median_d"] > 0 for v in live):
        verdict = "판정 불가(잡음 범위)"
    else:
        verdict = "증가 아님"
    return {"all": one_stats(diffs(use, k)), "batches": per, "reproduce": verdict}


def cause_segment(aux):
    """보조: '증가' 지표가 있으면 파생 구간 가운데 중앙값 d 가 가장 큰 곳."""
    segs = [(aux[k]["all"].get("median_d"), k) for k in SEGS if aux.get(k, {}).get("all", {}).get("median_d") is not None]
    return max(segs)[1] if segs and any(aux.get(k, {}).get("reproduce") == "증가" for k in ("build_ms", "host_main_created_ms")) else None


def write_result(a, samples):
    summ, aux = summarize(samples)
    res = {"tool": "d90_compare", "schema": "d90-compare/1", "host": a.host, "before_commit": a.base_commit,
           "after": a.after, "base": a.base_bundle if a.host == "web" else "62e9bcd 캐시 %s(perf_baseline --prepare-only)" % a.conf,
           "target": a.target_bundle if a.host == "web" else "현재 %s 빌드(run_desktop_bg)" % a.conf, "pc_away_required": False,
           "measure_mode": "headless" if a.host == "web" else "offscreen", "procedure": "예열 %d회 버림·ABBA 교대·프로세스당 1회" % a.warmup,
           "official": "build_ms·host_main_created_ms 중앙값 비증가(a18 §4.2·D-112·D-114), 2배 재측정 포함", "official_keys": list(OFFICIAL[a.host]),
           "official_result": worst([summ[k]["result"] for k in OFFICIAL[a.host]]), "finished": time.strftime("%Y-%m-%dT%H:%M:%S+09:00"),
           "status": "RECORDED" if summ["build_ms"]["result"] != "MISSING" else "INVALID",
           "summary": summ, "aux": {"note": "보조 기록 — 판정에 쓰지 않음(리드 확정 2026-12-02)", "pairs": aux, "cause_segment": cause_segment(aux)},
           "samples": samples}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: summ[k] for k in ("build_ms", "host_main_created_ms")}, ensure_ascii=False))
    return 0 if res["status"] == "RECORDED" else 2


def read_jsonl(paths):
    out = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            out += [json.loads(x) for x in f if x.strip()]
    return out


def run(a):
    """계획대로 자식 프로세스를 하나씩 띄워 jsonl 에 쌓고 요약한다."""
    for which, meta in plan(a.pairs, a.warmup, a.batch):
        cmd = [sys.executable, "-B", os.path.abspath(__file__), "--once", which, "--meta", json.dumps(meta)] + a.passthru
        r = subprocess.run(cmd, timeout=a.launch_timeout)
        if r.returncode != 0:
            log("자식 rc=%d (%s %s)" % (r.returncode, which, meta))
    return write_result(a, read_jsonl([a.jsonl]))


def self_test():
    fails = []

    def chk(name, ok):
        print("SELFTEST %s %s" % ("PASS" if ok else "FAIL", name))
        fails.extend([] if ok else [name])
    p = plan(4, 1, "A")
    chk("warmup_first_both", [w for w, m in p[:2]] == ["base", "target"] and all(m["warmup"] for _, m in p[:2]))
    chk("abba_order", [w for w, _ in p[2:]] == ["base", "target", "target", "base", "base", "target", "target", "base"])
    s = {"host_main_ms": 100, "host_lifetime_start_ms": 300, "build_ms": 80, "host_platform_ms": 400, "app_settings_ms": 450,
         "app_vm_ms": 470, "app_view_ms": 520, "host_main_created_ms": 600}
    g = segments(s)
    chk("segments", g["seg_host_pre"] == 120 and g["seg_platform"] == 100 and g["seg_window"] == 80 and g["seg_runtime"] == 100)
    chk("segments_missing_null", segments({"build_ms": 1})["seg_platform"] is None)

    def fake(bv, tv, n=5, batch="A", warm=True):
        out = [{"which": w, "warmup": True, "build_ms": 999} for w in ("base", "target")] if warm else []
        return out + [{"which": w, "batch": batch, "pair": i + 1, "warmup": False, "build_ms": v}
                      for i in range(n) for w, v in (("base", bv + i), ("target", tv + i))]
    summ, aux = summarize(fake(100, 100))
    chk("equal_pass_warmup_dropped", summ["build_ms"]["result"] == "PASS" and summ["build_ms"]["before_median"] == 102)
    chk("increase_fail", summarize(fake(100, 101))[0]["build_ms"]["result"] == "FAIL")
    chk("few_missing", summarize(fake(100, 99, n=4))[0]["build_ms"]["result"] == "MISSING")
    chk("error_sample_dropped", summarize(fake(100, 100) + [{"which": "target", "error": "x", "build_ms": 1}])[0]["build_ms"]["n_after"] == 5)
    both = fake(100, 110, 10, "A") + fake(100, 110, 10, "B", False)
    _, ax = summarize(both)
    chk("reproduce_increase", ax["build_ms"]["reproduce"] == "증가" and ax["build_ms"]["all"]["n_pairs"] == 20)
    mixed = fake(100, 110, 10, "A") + fake(100, 95, 10, "B", False)
    chk("reproduce_one_batch_unclear", summarize(mixed)[1]["build_ms"]["reproduce"] == "판정 불가(잡음 범위)")
    chk("reproduce_none", summarize(fake(100, 90, 10))[1]["build_ms"]["reproduce"] == "증가 아님")
    chk("reproduce_single_batch_unconfirmed", summarize(fake(100, 110, 10))[1]["build_ms"]["reproduce"].startswith("판정 불가(묶음 1개"))
    chk("official_worst_of_two", worst(["PASS", "MISSING"]) == "MISSING" and worst(["MISSING", "FAIL"]) == "FAIL" and worst(["PASS", "PASS"]) == "PASS")
    chk("official_ignores_aux", summarize(fake(100, 110, 10) + fake(100, 110, 10, "B", False))[0]["build_ms"]["result"] == "FAIL")
    chk("boot_ci_seeded", boot_ci([1, 2, 3, 4, 5]) == boot_ci([1, 2, 3, 4, 5]))
    chk("reject_port", main(["--host", "web", "--port", "5791", "--out", "x.json", "--jsonl", "x.jsonl"]) == 4)
    print("SELFTEST %s (%d fail)" % ("PASS" if not fails else "FAIL", len(fails)))
    return 0 if not fails else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="D-90 판 대 판 기동 비교")
    ap.add_argument("--host", choices=("desktop", "web"))
    for k, kw in (("--out", {}), ("--jsonl", {"action": "append", "default": []}), ("--pairs", {"type": int, "default": 5}),
                  ("--batch", {"default": "A"}), ("--warmup", {"type": int, "default": 1}), ("--base-commit", {"default": "62e9bcd"}),
                  ("--base-bundle", {}), ("--target-bundle", {}), ("--shots", {}), ("--port", {"type": int, "default": 5893}),
                  ("--conf", {"default": "Work"}), ("--by", {"default": "d90_compare"}), ("--settle", {"type": float, "default": 2.0}),
                  ("--after", {"default": "현재 작업 트리 정규 빌드"}), ("--launch-timeout", {"type": int, "default": 300}),
                  ("--once", {"choices": ("base", "target")}), ("--meta", {"default": "{}"})):
        ap.add_argument(k, **kw)
    [ap.add_argument(k, action="store_true") for k in ("--summarize", "--self-test")]
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not a.host or not a.out or not a.jsonl:
        ap.error("--host·--out·--jsonl 필수")
    if a.port in REJECT_PORTS:
        print("금지 포트 %d" % a.port)
        return 4
    if a.summarize:
        return write_result(a, read_jsonl(a.jsonl))
    if a.host == "web" and not (a.base_bundle and a.target_bundle):
        ap.error("웹은 --base-bundle·--target-bundle 필수")
    a.jsonl = a.jsonl[0]
    a.shots = a.shots or os.path.join(os.path.dirname(os.path.abspath(a.out)), "d90_shots")
    if a.once:
        s = launch_once(a, a.once, json.loads(a.meta))
        with open(a.jsonl, "a", encoding="utf-8") as f:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
        log("%s %s build=%s hmc=%s %s" % (a.host, a.once, s.get("build_ms"), s.get("host_main_created_ms"), s.get("error") or ""))
        os._exit(0)  # 웹 자식의 남은 스레드가 종료를 막지 않게(otest-1 임시본과 같음)
    a.passthru = [x for x in (argv if argv is not None else sys.argv[1:])]
    return run(a)


if __name__ == "__main__":
    sys.exit(main())
