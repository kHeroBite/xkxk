# 웹·Fold5 기준판 교대 측정 — 기준판(git archive 임시 트리)을 빌드해 현재판과 번갈아 기동 시간을 재고 perf_regress_judge 로 판정한 뒤 트리·perfbase 앱을 반드시 지운다(D-58: PC 비움 비요구·부하 기록만)
"""
사용
  python3 -B perf_alt_hosts.py --host web   --out logs/b12/perf_web.json [--away-state logs/pcaway/pc_away.json] [--target-bundle <wwwroot>] [--port 5260]
  python3 -B perf_alt_hosts.py --host fold5 --out logs/b12/perf_fold5.json [--target-apk <현재 Signed APK>]
  python3 -B perf_alt_hosts.py --host web|fold5 --out <json> --prepare-only   (기준판만 빌드해 캐시에 넣는다. 측정 없음)
      공통 [--runs 3] [--base-commit 25c31b6] [--repo /mnt/c/DATA/Project/xkxk] [--pct 5] [--abs 지표=ms] [--carryover UTODO-0029]
  python3 -B perf_alt_hosts.py --self-test     (adb·빌드·브라우저 호출 없이 1초 안)
순서
  0. 사전 확인(--prepare-only 는 건너뜀) — web: PC 비움은 요구하지 않는다(D-58, 헤드리스라 사용자 화면·입력과 겹치지 않음). --away-state 가 있으면 기록만(record_only). fold5: 실기기 R3CW70202FP(adb get-state=device) 없으면 WAIT(rc=3). 에뮬레이터 금지·접지 않음·PC 비움과 무관. 현재판은 --target-apk 면 패키지명이 host_identity android.package 와 같은지 확인 후 설치(-r), 없으면 이미 설치돼 있어야 한다.
  1. 기준판 산출물 — 캐시(perf_alt_hosts_cache.py, %TEMP%/xkxk_perfbase_cache, 커밋·호스트·구성 키) 적중이면 바로 측정으로 간다.
     없으면 %TEMP%/xkxk_b12_base_<uuid 8자> 에 git archive → 현재 저장소 빌드 잠금 아래 Release 빌드(fold5 는 ApplicationId=perfbase) → 캐시 저장 → 트리 삭제(finally).
  2. fold5: 설치 전 aapt2 로 패키지명 검증 — 옛 앱(host_identity legacy.android_packages)·현재 시험대 id 와 같거나 perfbase 가 아니면 설치하지 않고 REJECTED(rc=2).
  3. 교대(B,T,B,T…) ≥3회 — web: 같은 포트·같은 정적 서버·회차별 새 headless Chromium 문맥으로 pdAutomation 준비까지 web_startup_ms(--away-state 가 있으면 매 회차 직전 기록만, 멈추지 않음). fold5: force-stop·pm clear(기본, --no-pm-clear 로 끔) 뒤 am start -W 의 TotalTime(fold5_total_time_ms, 원문 am_start 보존). finally 에서 perfbase 패키지만 uninstall.
  4. <out>.base.json·<out>.target.json(perf_regress_judge 입력 형식)을 쓰고 판정(실측 ms 중앙값 +pct%, 절대 기준). 회차별 load1·cpu_pct 와 요약 load 는 기록만(무효·선택에 쓰지 않음). 종료 코드: 0=PASS·PREPARED 1=FAIL 2=REJECTED·INVALID·ERROR 3=WAIT
"""
import argparse
import datetime
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perf_alt_hosts_lib as L  # noqa: E402
import perf_alt_hosts_cache as C  # noqa: E402
import perf_alt_hosts_retry as R  # noqa: E402 — adb 환경 오류(vsock) 같은 회차 재시도(D-18)
import perf_baseline_runs as S  # noqa: E402 — 부하·PC 비움 기록만(D-58)

RC = {"PASS": 0, "PREPARED": 0, "FAIL": 1, "WAIT": 3}


class _Stop(Exception):
    pass


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def precheck(a, ops, res):
    """사전 확인. 계속하면 None, 끝내면 상태 문자열."""
    if a.host == "web":
        res["pc_away_checked"] = bool(a.away_state)
        S.away_record(ops.away, a.away_state, res["evidence"])  # 기록만 — 비움이 아니어도 잰다(D-58)
        return None
    if not ops.device_ok():
        res.update(status="WAIT", carryover=a.carryover, reason="실기기 %s 미연결 — 대기(에뮬레이터 대체 금지)" % L.SERIAL)
        return "WAIT"
    if a.target_apk:
        tp = ops.aapt_pkg(a.target_apk)
        res["target_pkg"] = tp
        if tp != L.CUR_PKG:
            res.update(status="REJECTED", reason="현재판 APK 패키지명 %s 가 시험대 id %s 와 다르다" % (tp, L.CUR_PKG))
            return "REJECTED"
    elif not ops.installed(L.CUR_PKG):
        res.update(status="INVALID", reason="현재 시험대 %s 미설치 — --target-apk 로 지정하라" % L.CUR_PKG)
        return "INVALID"
    return None


def run(a, ops):
    metric = L.METRIC[a.host]
    res = {"host": a.host, "metric": metric, "status": None, "started": now(), "base_commit": a.base_commit,
           "target": a.target_apk or a.target_bundle or L.CUR_PKG, "runs": a.runs, "prepare_only": a.prepare_only,
           "pc_away_required": S.PC_AWAY_REQUIRED, "measure_mode": S.MEASURE_MODE[a.host], "pc_away_checked": False, "cache": None, "base_tree_wsl": None, "base_tree_removed": None, "base_pkg": None,
           "base_uninstalled": None, "evidence": [], "samples": []}
    if not a.prepare_only and precheck(a, ops, res):
        res["finished"] = now()
        L.write_json(a.out, res)
        return RC.get(res["status"], 2)
    res["status"] = "RUNNING"
    L.write_json(a.out, res)
    install_tried = False

    def loop(measure):
        for ver, seq in L.plan_order(a.runs):
            if a.host == "web":
                S.away_record(ops.away, a.away_state, res["evidence"], seq=seq)  # 기록만 — 사용자가 PC 를 써도 계속 잰다
            v, ld = S.with_load(lambda: measure(ver))  # fold5 는 회차별 am start -W 원문(TotalTime·WaitTime·ThisTime·Status)을 함께 보존
            res["samples"].append(dict({"seq": seq, "version": ver, "value": v}, **ld, **({"am_start": ops.last_raw} if a.host == "fold5" else {})))
        res["load"] = S.load_summary(res["samples"])  # 부하 요약 — 기록만

    try:
        art = C.obtain_base(a, ops, res)  # 캐시 적중이면 빌드 없이, 아니면 임시 트리 빌드 → 캐시 저장 → 트리 삭제
        res["base_artifact"] = art
        if a.prepare_only:
            res.update(status="PREPARED", reason="기준판 캐시 준비 완료(cache=%s) — 측정하지 않음" % res["cache"])
            raise _Stop()
        if a.host == "fold5":
            pkg = ops.aapt_pkg(art)
            res["base_pkg"] = pkg
            ok, why = L.check_package(pkg)
            if not ok:
                res.update(status="REJECTED", reason=why)
                raise _Stop()
            if a.target_apk:
                ops.install(a.target_apk)
            install_tried = True
            ops.install(art)
            res["state_reset"] = "회차마다 force-stop + pm clear(두 앱 같은 빈 데이터)" if a.pm_clear else "회차마다 force-stop 만(--no-pm-clear)"
            R.resolve_activities(ops, (L.PERFBASE_ID, L.CUR_PKG), res)  # 두 판 설치 직후 런처 activity 를 판마다 한 번만 확인(빈 출력이면 설치 확인 뒤 최대 2회, D-18)
            loop(lambda ver: R.measure_with_retry(lambda: ops.cold_start_ms(L.PERFBASE_ID if ver == "base" else L.CUR_PKG), ops))
        else:
            bundles = {"base": art, "target": a.target_bundle}
            with ops.web_meter() as m:
                loop(lambda ver: m(bundles[ver]))
    except _Stop:
        pass
    except Exception as e:  # noqa: BLE001 — 어떤 예외든 finally 로 정리하고 기록한다
        res.update(status="ERROR", reason="%s: %s" % (type(e).__name__, e))
    finally:
        if install_tried:
            try:
                res["base_uninstalled"] = ops.uninstall(L.PERFBASE_ID) == 0
            except Exception as e:  # noqa: BLE001
                res["base_uninstalled"] = False
                res["uninstall_error"] = str(e)[:200]
        L.write_json(a.out, res)
    if res["status"] == "RUNNING":
        stem = a.out[:-5] if a.out.endswith(".json") else a.out
        bp, tp = stem + ".base.json", stem + ".target.json"
        b, t = L.judge_inputs(res["samples"], metric, a.base_commit, res["target"])
        L.write_json(bp, b)
        L.write_json(tp, t)
        with tempfile.TemporaryDirectory() as td:
            jr, j = L.run_judge(bp, tp, a.pct, a.abs, os.path.join(td, "j.json"))
        res.update(judge_inputs=[bp, tp], judge_rc=jr, n_base=j.get("n_base"), n_target=j.get("n_target"),
                   alternated=j.get("alternated"), metrics=j.get("metrics", {}), judge_reasons=j.get("reasons"),
                   status={0: "PASS", 1: "FAIL"}.get(jr, "INVALID"))
    res["finished"] = now()
    L.write_json(a.out, res)
    return RC.get(res["status"], 2)


def self_test():
    import contextlib
    oks = []

    def case(name, cond):
        print("SELFTEST %s %s" % ("PASS" if cond else "FAIL", name))
        oks.append(bool(cond))

    class A:
        runs, base_commit, repo, pct, abs, carryover, exit_after, port = 3, "25c31b6", "/r", 5, [], "UTODO-0029", 0, 5260
        target_apk, target_bundle, away_state, prepare_only, pm_clear = None, None, "/s", False, True

    class Fake(L.HostOps):
        def __init__(self, a, root, **kw):
            super().__init__(a)
            self.root, self.calls, self.away_seq = root, [], list(kw.pop("away_seq", []))
            self.kw = kw
        def away(self):
            return (self.away_seq.pop(0) if self.away_seq else 0), "fake"
        def win_temp(self):
            return self.root
        def resolve_commit(self, c):
            return self.kw.get("sha", "c" * 40)
        def archive(self, tree):
            self.calls.append(("archive", json.load(open(self.a.out))["status"]))
            if self.kw.get("fail_archive"):
                raise RuntimeError("의도한 실패")
        def build_base(self, tree, host):  # 실제 파일을 만들어 캐시 복사까지 지나가게 한다
            p = os.path.join(tree, "base.apk" if host == "fold5" else os.path.join("wwwroot", "index.html"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").write("x")
            return p if host == "fold5" else os.path.dirname(p)
        def device_ok(self):
            return self.kw.get("device", True)
        def installed(self, pkg):
            return True
        def resolve_activity(self, pkg): return pkg + "/.Main"  # noqa: E704 — 실제 adb 를 부르지 않게
        def aapt_pkg(self, apk):
            return self.kw.get("pkg", L.PERFBASE_ID)
        def install(self, apk):
            self.calls.append(("install", apk))
        def uninstall(self, pkg):
            self.calls.append(("uninstall", pkg))
            return super().uninstall(pkg) if pkg != L.PERFBASE_ID else 0
        def cold_start_ms(self, pkg):
            self.calls.append(("start", pkg))
            self.last_raw = {"TotalTime": 800, "WaitTime": 820, "ThisTime": 800, "Status": "ok", "pm_clear": True}
            return 800
        def remove_tree(self, tree):
            return L.remove_tree(tree, tries=2, wait=0)
        @contextlib.contextmanager
        def web_meter(self):
            yield lambda b: 1500.0

    def go(host, root=None, prep=False, **kw):  # root 를 주지 않으면 회차마다 빈 캐시
        r = root or tempfile.mkdtemp(dir=td)
        a = A()
        a.host, a.out, a.prepare_only = host, os.path.join(td, "o_%s.json" % host), prep
        a.target_bundle = os.path.join(td, "cur") if host == "web" else None
        fk = Fake(a, r, **kw)
        rc = run(a, fk)
        return rc, json.load(open(a.out)), fk

    old = L.FORBIDDEN_PKGS  # 옛 앱 목록은 host_identity.json 조회값
    case("package_reject", len(old) >= 2 and not any(L.check_package(p)[0] for p in old + (L.CUR_PKG, "x.y", ""))
         and L.check_package(L.PERFBASE_ID)[0] and L.CUR_PKG not in old)
    case("parse_badging_totaltime", L.parse_badging("package: name='a.b' versionCode='1'") == "a.b"
         and L.parse_total_time("Status: ok\nTotalTime: 912\nWaitTime: 930\n") == 912 and L.parse_total_time("x") is None)
    case("alternate_order", [v for v, _ in L.plan_order(3)] == ["base", "target"] * 3 and [s for _, s in L.plan_order(3)] == list(range(1, 7)))
    case("port_reject", not any(L.port_ok(p) for p in L.REJECT_PORTS) and L.port_ok(5260))
    with tempfile.TemporaryDirectory() as td:
        trees = lambda: [n for _, ds, _ in os.walk(td) for n in ds if n.startswith("xkxk_b12_base_")]  # noqa: E731
        rc, d, fk = go("web", away_seq=[1])  # 사용자가 PC 를 쓰는 중이어도 재고 기록만(D-58)
        case("web_away_present_still_measures", rc == 0 and d["status"] == "PASS" and d["pc_away_required"] is False and d["measure_mode"] == "headless"
             and d["evidence"][0]["record_only"] and d["evidence"][0]["pc_away_rc"] == 1 and "carryover" not in d and d["load"]["n"] == 6
             and all("load1" in s and "cpu_pct" in s for s in d["samples"]) and not trees())
        rc, d, fk = go("fold5", device=False)
        case("fold5_wait_no_device", rc == 3 and d["status"] == "WAIT" and not fk.calls and not trees())
        for p in old + (L.CUR_PKG,):
            rc, d, fk = go("fold5", pkg=p)
            case("fold5_reject_%s" % p, rc == 2 and d["status"] == "REJECTED" and d["base_pkg"] == p
                 and not [c for c in fk.calls if c[0] in ("install", "uninstall", "start")] and d["base_tree_removed"] is True and not trees())
        rc, d, fk = go("fold5", fail_archive=True)
        case("finally_removes_on_exception", rc == 2 and d["status"] == "ERROR" and d["base_tree_removed"] is True
             and not os.path.exists(d["base_tree_wsl"]) and fk.calls[0] == ("archive", "RUNNING"))
        rc, d, fk = go("fold5")
        starts = [c[1] for c in fk.calls if c[0] == "start"]
        jb = json.load(open(d["judge_inputs"][0]))
        case("fold5_full_pass", rc == 0 and d["status"] == "PASS" and d["alternated"] is True and d["n_base"] == 3
             and starts == [L.PERFBASE_ID, L.CUR_PKG] * 3 and [c for c in fk.calls if c[0] == "uninstall"] == [("uninstall", L.PERFBASE_ID)]
             and d["base_uninstalled"] is True and d["base_tree_removed"] is True and not trees()
             and jb["version"] == "base" and all(s["am_start"]["WaitTime"] == 820 for s in d["samples"]) and "pm clear" in d["state_reset"] and jb["samples"][0] == {"seq": 1, "metrics": {"fold5_total_time_ms": 800}})
        rc, d, fk = go("web")
        case("web_full_pass", rc == 0 and d["status"] == "PASS" and d["n_target"] == 3 and d["metric"] == "web_startup_ms" and not trees())
        rc, d, fk = go("web", away_seq=[0, 0, 0, 1])
        case("web_user_back_no_stop", rc == 0 and d["status"] == "PASS" and len(d["samples"]) == 6 and len(d["evidence"]) == 7 and not trees())
        r, real_judge, L.run_judge = tempfile.mkdtemp(dir=td), L.run_judge, lambda *x: (0, {})  # 캐시 회차(판정기 실호출은 위 두 사례로 충분)
        rc, d, fk = go("web", r, prep=True, away_seq=[1])
        case("prepare_only_no_away_no_measure", rc == 0 and d["status"] == "PREPARED" and d["cache"] == "miss" and not d["samples"]
             and not d["pc_away_checked"] and fk.away_seq == [1] and os.path.isfile(os.path.join(d["cache_dir"], "key.json")) and not trees())
        rc, d, fk = go("web", r)
        case("cache_hit_no_build", rc == 0 and d["status"] == "PASS" and d["cache"] == "hit" and not fk.calls and d["base_tree_wsl"] is None)
        kf = os.path.join(d["cache_dir"], "key.json")
        L.write_json(kf, dict(json.load(open(kf)), diag="false"))
        rc, d, fk = go("web", r)
        case("cache_key_mismatch_rebuild", rc == 0 and d["cache"] == "miss" and fk.calls[:1] == [("archive", "RUNNING")]
             and json.load(open(kf))["diag"] == C.DIAG and d["base_tree_removed"] is True and not trees())
        for i in range(C.CACHE_MAX + 2):
            go("fold5", r, prep=True, sha=str(i) * 40)
        case("cache_cap", len(os.listdir(os.path.join(r, C.CACHE_DIR))) == C.CACHE_MAX)
        L.run_judge = real_judge
    g = L.HostOps(A())
    errs = 0
    for fn, arg in ((g.uninstall, L.CUR_PKG), (g.uninstall, old[0]), (g.cold_start_ms, old[0]), (g.pm_clear, old[0]), (g.pm_clear, "x.y")):
        try:
            fn(arg)
        except ValueError:
            errs += 1
    case("guard_no_touch_other_pkgs", errs == 5)
    L.self_test_cases(case)  # cold_start_ms 순서(force-stop → pm clear → am start)·원문 보존·--no-pm-clear
    C.self_test_cases(case)  # 기준판 폴더 찾기·빌드 판정(rc=3 APK 1개)·실패 로그 보존 사례
    S.load_self_test_cases(case)  # 부하 계산·요약·비움 기록만(D-58)
    R.self_test_cases(case)  # adb 환경 오류(vsock) 재시도 1회 후 성공·앱 오류 비재시도·상한 2회·예외 경로(D-18)
    return 0 if all(oks) else 1


def main():
    ap = argparse.ArgumentParser(description="웹·Fold5 기준판 교대 성능 측정")
    for name, kw in (("--host", {"choices": ("web", "fold5")}), ("--out", {}), ("--away-state", {}), ("--target-bundle", {}),
                     ("--target-apk", {}), ("--port", {"type": int, "default": 5260}), ("--runs", {"type": int, "default": 3}),
                     ("--base-commit", {"default": "25c31b6"}), ("--repo", {"default": "/mnt/c/DATA/Project/xkxk"}),
                     ("--pct", {"type": float, "default": 5.0}), ("--abs", {"action": "append", "default": []}),
                     ("--carryover", {"default": "UTODO-0029"}), ("--exit-after", {"type": int, "default": 2}),
                     ("--prepare-only", {"action": "store_true"}), ("--no-pm-clear", {"action": "store_false", "dest": "pm_clear"}), ("--self-test", {"action": "store_true"})):
        ap.add_argument(name, **kw)
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not (a.host and a.out) or a.runs < 3:
        ap.print_usage()
        print("--host·--out 필수, --runs ≥ 3")
        return 2
    a.out = os.path.abspath(a.out)
    if a.host == "web":
        a.target_bundle = os.path.abspath(a.target_bundle or os.path.join(L.UI, *L.host_identity.get("browser.bundle_release").split("/")))
        if not a.prepare_only and (not L.port_ok(a.port) or not os.path.exists(os.path.join(a.target_bundle, "index.html"))):
            print("web: 포트 %s 금지 목록 아님, 현재 번들 index.html 필요(--away-state 는 선택 — 기록만): %s" % (L.REJECT_PORTS, a.target_bundle))
            return 2
    elif a.target_apk:
        a.target_apk = os.path.abspath(a.target_apk)
    return run(a, L.HostOps(a))


if __name__ == "__main__":
    sys.exit(main())
