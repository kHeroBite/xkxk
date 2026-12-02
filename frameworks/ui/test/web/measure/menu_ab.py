# 웹 메뉴 열기 성능 A/B 교대 실행기 — 기존 perf_menu_open.py --host web --budget 을 기준판(B)→변형판(V) 순서로 N쌍 번갈아 부르고 실험 채택 문턱(중앙값 −5%·7/10쌍)을 계산한다(B20 D-109)
"""사용
  python3 -B menu_ab.py --base <B wwwroot> --var <V wwwroot> --outdir <결과 폴더> [--pairs 10] [--port 5833] [--n 20] [--warmup 2]
  python3 -B menu_ab.py --self-test        (앱 없음 — 요약·문턱 계산)
회차 결과는 <outdir>/B_NN.json·V_NN.json(perf_menu_open 결과 그대로), 요약은 <outdir>/summary.json(회차마다 덮어써 중단에 대비)이다.
모든 회차를 기록하고 고르지 않는다. 부하(load1)는 기록만 한다. 문턱은 실험 채택 판단용이고 성능 한도(50ms)와 별개다.
채택(adopt) = V 의 pooled p95 중앙값이 B 대비 −5% 이상 줄고, 유효 쌍 중 7/10 비율 이상에서 V 가 빠름.
포트 5180·5220·5242·5791 은 거부한다(rc 4). rc 0=끝까지 실행(채택 여부와 무관) 2=인자 오류
"""
import argparse
import json
import math
import os
import statistics as st
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
TOOL = os.path.join(UI, "test", "framework", "measure", "perf_menu_open.py")
REJECT = (5180, 5220, 5242, 5791)


def one(bundle, out, a):
    rc = subprocess.run([sys.executable, "-B", TOOL, "--host", "web", "--budget", "--bundle", bundle, "--port", str(a.port),
                         "--n", str(a.n), "--warmup", str(a.warmup), "--out", out], cwd=UI, capture_output=True, text=True, timeout=1800).returncode
    try:
        with open(out, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {"rc": rc, "status": "NO_RESULT", "out": out}
    pooled = d.get("pooled") or {}
    return {"rc": rc, "status": d.get("status"), "p50": pooled.get("p50"), "p95": pooled.get("p95"), "n": pooled.get("n"),
            "menus": {m: {k: v.get(k) for k in ("p50", "p95")} for m, v in (d.get("menus") or {}).items()},
            "load1": (d.get("load") or {}).get("load1_median"), "out": out}


def summarize(rows):
    """쌍 목록 → 요약(p50·p95 의 B·V 중앙값, 변화율, V 가 빠른 쌍 수, adopt). 값이 숫자인 쌍만 센다."""
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    ok = [r for r in rows if num(r["B"].get("p95")) and num(r["V"].get("p95"))]
    res = {"pairs_valid": len(ok), "pairs_total": len(rows), "adopt": False}
    if not ok:
        return res
    for k in ("p50", "p95"):
        pk = [r for r in ok if num(r["B"].get(k)) and num(r["V"].get(k))]
        if not pk:
            continue
        bm, vm = st.median(r["B"][k] for r in pk), st.median(r["V"][k] for r in pk)
        res[k] = {"B_median": bm, "V_median": vm, "delta_pct": round((vm / bm - 1) * 100, 2) if bm else None,
                  "V_faster_pairs": sum(1 for r in pk if r["V"][k] < r["B"][k]), "pairs": len(pk)}
    p95 = res.get("p95") or {}
    need = math.ceil(0.7 * p95.get("pairs", 0))
    res["adopt"] = p95.get("delta_pct") is not None and p95["delta_pct"] <= -5 and p95["V_faster_pairs"] >= need
    res["rule"] = "p95 중앙값 −5%% 이상 + V 가 빠른 쌍 ≥ %d/%d" % (need, p95.get("pairs", 0))
    return res


def execute(a):
    os.makedirs(a.outdir, exist_ok=True)
    rows, path = [], os.path.join(a.outdir, "summary.json")
    for i in range(1, a.pairs + 1):
        b = one(a.base, os.path.join(a.outdir, "B_%02d.json" % i), a)
        v = one(a.var, os.path.join(a.outdir, "V_%02d.json" % i), a)
        rows.append({"pair": i, "B": b, "V": v})
        print("pair %d B p50=%s p95=%s | V p50=%s p95=%s" % (i, b.get("p50"), b.get("p95"), v.get("p50"), v.get("p95")), flush=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"rows": rows}, f, ensure_ascii=False, indent=1)
    res = dict(summarize(rows), rows=rows, base=a.base, var=a.var)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, ensure_ascii=False))
    return 0


def self_test():
    mk = lambda b95, v95, b50=10.0, v50=10.0: {"B": {"p50": b50, "p95": b95}, "V": {"p50": v50, "p95": v95}}
    cases = []
    s = summarize([mk(100, 90)] * 7 + [mk(100, 110)] * 3)
    cases.append(("adopt_when_7of10_and_minus5", s["adopt"] and s["p95"]["V_faster_pairs"] == 7 and s["p95"]["delta_pct"] == -10.0))
    s = summarize([mk(100, 90)] * 6 + [mk(100, 110)] * 4)
    cases.append(("reject_6of10", not s["adopt"]))
    s = summarize([mk(100, 97)] * 10)
    cases.append(("reject_minus3pct", not s["adopt"] and s["p95"]["delta_pct"] == -3.0))
    s = summarize([mk(100, 95)] * 10)
    cases.append(("boundary_minus5_adopt", s["adopt"]))
    s = summarize([mk(None, 90), mk(100, 90)])
    cases.append(("skip_missing_pairs", s["pairs_valid"] == 1 and s["pairs_total"] == 2))
    cases.append(("empty_no_adopt", summarize([])["adopt"] is False))
    for name, ok in cases:
        print("SELFTEST %s %s" % ("PASS" if ok else "FAIL", name))
    return 0 if all(ok for _, ok in cases) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base")
    ap.add_argument("--var")
    ap.add_argument("--outdir")
    ap.add_argument("--pairs", type=int, default=10)
    ap.add_argument("--port", type=int, default=5833)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--warmup", type=int, default=2)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not (a.base and a.var and a.outdir) or a.pairs < 1:
        ap.print_usage()
        print("--base·--var·--outdir 가 필요하고 --pairs ≥ 1 이다")
        return 2
    if a.port in REJECT:
        print("포트 거부 %d" % a.port)
        return 4
    a.outdir = os.path.abspath(a.outdir)
    return execute(a)


if __name__ == "__main__":
    sys.exit(main())
