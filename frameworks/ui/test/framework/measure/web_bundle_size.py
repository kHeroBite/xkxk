# 웹 제품판 번들 크기 판정 — 제품판(Release·PdDiagnostics=false) wwwroot 바이트 합을 기준판 25c31b6 제품판과 비교해 +3% 이내인지 본다(D-72, 빌드는 하지 않고 산출물만 잰다)
"""
사용
  python3 -B web_bundle_size.py --out logs/b20/raw/web_bundle.json [--target <제품판 wwwroot>] [--base-commit 25c31b6] [--pct 3]
                                [--repo /mnt/c/DATA/Project/xkxk] [--diag-target <진단판 wwwroot>]
  python3 -B web_bundle_size.py --out <json> --prepare-only   (obuild 전용 — 기준판 제품판을 perf_alt_hosts_cache 로 빌드·캐시에 넣는다. 측정 없음)
  python3 -B web_bundle_size.py --self-test                   (빌드·cmd.exe 없이 가짜 폴더로 1초 안)
판정
  - 대상 합 = wwwroot 아래 모든 파일 바이트 합. 사전 압축본(*.br·*.gz)은 빼고, 압축본 합은 compressed{br,gz} 에 따로 적는다.
  - 기준판은 perf_alt_hosts_cache 키(commit 전체 sha·host=web·conf=Release·diag=false) 캐시 산출물만 쓴다. 캐시가 없으면 WAIT(rc=3) — obuild 가 --prepare-only 를 먼저 돌린다.
    진단판(diag=true) 기준으로 대신 판정하지 않는다(대체 판정 금지). --diag-target 진단판 크기는 reference_diag 로 기록만 한다.
  - delta_pct = (대상 − 기준) / 기준 × 100, PASS 는 대상 ≤ 기준 × (1 + pct/100). 기준·대상 0바이트·index.html 없음은 INVALID(rc=2).
  - 화면·입력과 무관한 정적 파일 측정이라 pc_away_required=false, measure_mode=static_files(D-58).
종료 코드: 0=PASS·PREPARED 1=FAIL 2=INVALID·오류 3=WAIT(기준 제품판 캐시 없음)
결과 키(b20_gate a7·perf_budget_judge WEB-BUNDLE 이 읽는다): bundle{config:"product", base_commit, base_bytes, target_bytes, delta_pct, limit_pct, …}
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import perf_alt_hosts_lib as L  # noqa: E402
import perf_alt_hosts_cache as C  # noqa: E402

TOOL = "web_bundle_size"
PRODUCT_DIAG = "false"
COMPRESSED = (".br", ".gz")
RC = {"PASS": 0, "PREPARED": 0, "FAIL": 1, "INVALID": 2, "ERROR": 2, "WAIT": 3}


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def product_bundle_default():
    """현재판 제품판 wwwroot — build_browser.sh 가 PD_DIAG=false 면 publish_product 에 낸다(host_identity browser.project_dir 기준)."""
    d = L.host_identity.get("browser.project_dir")
    return os.path.join(L.UI, *d.split("/"), "bin", "Release", "net11.0-browser", "publish_product", "wwwroot")


def measure_dir(root):
    """wwwroot 바이트 합. 압축본은 따로 — {bytes, files, compressed:{br:{bytes,files}, gz:{…}}}. 폴더·index.html 없으면 None."""
    if not os.path.isfile(os.path.join(root, "index.html")):
        return None
    r = {"dir": root, "bytes": 0, "files": 0, "compressed": {e[1:]: {"bytes": 0, "files": 0} for e in COMPRESSED}}
    for dp, _dn, fns in os.walk(root):
        for fn in fns:
            sz = os.path.getsize(os.path.join(dp, fn))
            ext = os.path.splitext(fn)[1].lower()
            slot = r["compressed"][ext[1:]] if ext in COMPRESSED else r
            slot["bytes"] += sz
            slot["files"] += 1
    return r


def judge(base, target, pct):
    """기준·대상 측정 결과로 bundle 칸을 만든다. 0바이트·부재는 INVALID(부재는 통과가 아니다)."""
    if not base or not target or base["bytes"] <= 0 or target["bytes"] <= 0:
        return "INVALID", None, "기준 또는 대상 번들 없음·0바이트"
    delta = round((target["bytes"] - base["bytes"]) / base["bytes"] * 100.0, 3)
    ok = target["bytes"] <= base["bytes"] * (1.0 + pct / 100.0)
    return ("PASS" if ok else "FAIL"), delta, "대상 %d B / 기준 %d B (%+.3f%%, 한도 +%g%%)" % (target["bytes"], base["bytes"], delta, pct)


class Ops(L.HostOps):
    """기준판 제품판 빌드에 diag 를 넘긴다(perf_alt_hosts_cache.obtain_base 가 diag≠기본일 때 diag= 로 부른다)."""

    def build_base(self, tree, host, diag=C.DIAG):
        return C.build_base(tree, host, diag=diag)


def run(a, ops):
    res = {"tool": TOOL, "status": "ERROR", "started": now(), "base_commit": a.base_commit, "pct": a.pct, "prepare_only": a.prepare_only,
           "pc_away_required": False, "measure_mode": "static_files",
           "conditions": {"build_conf": "Release", "pd_diagnostics": PRODUCT_DIAG, "warmup": 0, "n": 1, "measure_mode": "static_files",
                          "pc_away_required": False, "excluded": ["*.br", "*.gz"], "load1": None, "cpu_pct": None}}
    try:
        res["conditions"]["load1"] = round(os.getloadavg()[0], 2)  # 기록만(D-58)
    except OSError:
        pass
    try:
        if a.prepare_only:  # obuild 전용 — 캐시 적중이면 그대로, 아니면 임시 트리 빌드 → 캐시 → 트리 삭제(perf_alt_hosts_cache)
            art = C.obtain_base(a, ops, res)
            res.update(status="PREPARED", base_artifact=art)
            return res
        root = ops.win_temp()
        key = C.cache_key(ops.resolve_commit(a.base_commit), "web", PRODUCT_DIAG)
        art = C.lookup(root, key)
        res.update(cache_key=key, cache_dir=C.cache_paths(root, key)[0], cache="hit" if art else "miss")
        if not art:
            res.update(status="WAIT", reason="기준 제품판 캐시 없음 — obuild 가 web_bundle_size.py --prepare-only 를 먼저 실행(진단판 대체 판정 금지)")
            return res
        base, target = measure_dir(art), measure_dir(a.target)
        st, delta, why = judge(base, target, a.pct)
        res["bundle"] = {"config": "product", "base_commit": a.base_commit, "base_commit_full": key["commit"], "limit_pct": a.pct,
                         "base_bytes": base and base["bytes"], "target_bytes": target and target["bytes"], "delta_pct": delta,
                         "base_files": base and base["files"], "target_files": target and target["files"],
                         "base_compressed": base and base["compressed"], "target_compressed": target and target["compressed"],
                         "base_dir": art, "target_dir": a.target, "result": st}
        if a.diag_target:  # 진단판 비교는 참고 기록만(판정에 쓰지 않는다)
            dg = measure_dir(a.diag_target)
            res["reference_diag"] = {"dir": a.diag_target, "bytes": dg and dg["bytes"], "files": dg and dg["files"], "note": "참고 기록만"}
        res.update(status=st, reason=why)
    except Exception as e:  # 캐시·경로 오류는 ERROR(rc=2) — 통과로 넘기지 않는다
        res.update(status="ERROR", reason="%s: %s" % (type(e).__name__, e))
    finally:
        res["finished"] = now()
    return res


def self_test():
    import tempfile
    fails = []

    def case(name, ok):
        print("SELFTEST %s %s" % ("PASS" if ok else "FAIL", name))
        if not ok:
            fails.append(name)

    def mk(d, files):
        for rel, n in files.items():
            p = os.path.join(d, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(b"x" * n)

    with tempfile.TemporaryDirectory() as td:
        b, t = os.path.join(td, "b"), os.path.join(td, "t")
        mk(b, {"index.html": 100, "_framework/a.wasm": 900, "_framework/a.wasm.br": 300, "_framework/a.wasm.gz": 400})
        mk(t, {"index.html": 100, "_framework/a.wasm": 930, "_framework/a.wasm.br": 5000})
        mb, mt = measure_dir(b), measure_dir(t)
        case("excludes_compressed", mb["bytes"] == 1000 and mb["files"] == 2 and mb["compressed"]["br"] == {"bytes": 300, "files": 1}
             and mb["compressed"]["gz"]["bytes"] == 400)
        st, d, _ = judge(mb, mt, 3.0)
        case("equal_limit_pass", st == "PASS" and d == 3.0)  # 1030 = 1000 × 1.03 → 경계 PASS
        mk(t, {"_framework/extra.js": 1})
        st, d, _ = judge(mb, measure_dir(t), 3.0)
        case("over_limit_fail", st == "FAIL" and d > 3.0)
        case("missing_invalid", judge(mb, measure_dir(os.path.join(td, "none")), 3.0)[0] == "INVALID"
             and judge({"bytes": 0}, mt, 3.0)[0] == "INVALID")
        k = C.cache_key("c" * 40, "web", PRODUCT_DIAG)
        case("product_cache_key", k["diag"] == "false" and C.cache_paths(td, k)[0].endswith("_web_Release_diag-false")
             and C.cache_key("c" * 40, "web")["diag"] == "true")

        class A:
            base_commit, pct, prepare_only, diag_target, host, diag = "25c31b6", 3.0, False, None, "web", PRODUCT_DIAG
            out = os.path.join(td, "o.json")

        class Fake(Ops):
            def __init__(self):
                self.built = []

            def win_temp(self):
                return td

            def resolve_commit(self, c):
                return "c" * 40

            def archive(self, tree):
                pass

            def build_base(self, tree, host, diag=C.DIAG):
                self.built.append(diag)
                w = os.path.join(tree, "w")
                mk(w, {"index.html": 100, "_framework/a.wasm": 900})
                return w

            def remove_tree(self, tree):
                return L.remove_tree(tree, tries=2, wait=0)

        A.target = t
        r = run(A, Fake())
        case("no_cache_wait", r["status"] == "WAIT" and RC[r["status"]] == 3 and "bundle" not in r)
        fk = Fake()
        A.prepare_only = True
        r = run(A, fk)
        case("prepare_builds_product", r["status"] == "PREPARED" and fk.built == ["false"] and r["cache_key"]["diag"] == "false")
        A.prepare_only = False
        r = run(A, Fake())
        bd = r.get("bundle") or {}
        case("measure_from_cache", r["status"] == "FAIL" and bd.get("config") == "product" and bd.get("base_commit") == "25c31b6"
             and bd.get("base_bytes") == 1000 and bd.get("target_bytes") == 1031 and r["pc_away_required"] is False
             and r["conditions"]["pd_diagnostics"] == "false")
    print("SELFTEST %s (%d fail)" % ("PASS" if not fails else "FAIL", len(fails)))
    return 0 if not fails else 1


def main():
    ap = argparse.ArgumentParser(description="웹 제품판 번들 크기 판정(D-72)")
    ap.add_argument("--out")
    ap.add_argument("--target")
    ap.add_argument("--diag-target")
    ap.add_argument("--base-commit", default="25c31b6")
    ap.add_argument("--repo", default="/mnt/c/DATA/Project/xkxk")
    ap.add_argument("--pct", type=float, default=3.0)
    ap.add_argument("--prepare-only", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.out:
        ap.print_usage()
        return 2
    a.out = os.path.abspath(a.out)
    a.target = os.path.abspath(a.target or product_bundle_default())
    a.diag_target = os.path.abspath(a.diag_target) if a.diag_target else None
    a.host, a.diag = "web", PRODUCT_DIAG  # perf_alt_hosts_cache.obtain_base 가 읽는다(제품판 키)
    res = run(a, Ops(a))
    L.write_json(a.out, res)
    print("%s %s — %s → %s" % (TOOL, res["status"], res.get("reason", ""), a.out))
    return RC.get(res["status"], 2)


if __name__ == "__main__":
    sys.exit(main())
