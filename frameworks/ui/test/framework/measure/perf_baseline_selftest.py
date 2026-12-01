# perf_baseline.py --self-test 본문 — 가짜 Runner 로 비움 비요구·부하 기록(D-58)·예외 정리·교대·구성 불일치·캐시·준비 전용·실행 위치 대칭화(D-19) 경로를 앱·빌드 없이 확인한다
import json
import os
import tempfile

import perf_alt_hosts_cache as C
import perf_alt_hosts_lib as L
import perf_baseline as P
import perf_baseline_runs as S


def self_test():
    ok_all = []

    def case(name, cond):
        print("SELFTEST %s %s" % ("PASS" if cond else "FAIL", name))
        ok_all.append(bool(cond))

    class A:
        target_run, runs, base_commit, repo, pct, abs, carryover, exit_after = "/x", 3, "25c31b6", "/r", 5, ["PERF-01=2000"], "UTODO-0029", 3
        host, prepare_only, away_state, target_conf, no_stage = "desktop", False, "/s", "Work", False

    class Fake(P.Runner):
        def __init__(self, a, root, away_rc=0, fail_at=None):
            super().__init__(a)
            self.root, self.away_rc, self.fail_at, self.seen_running, self.calls, self.exes = root, away_rc, fail_at, None, [], []

        def away(self):
            self.calls.append("away")
            return self.away_rc, "fake"

        def win_temp(self):
            return self.root

        def resolve_commit(self, c):
            return "b" * 40

        def archive(self, tree):
            self.calls.append("archive")
            self.seen_running = json.load(open(self.a.out))  # archive 시점에 RUNNING·트리 위치가 먼저 기록돼 있어야 한다
            if self.fail_at == "archive":
                raise RuntimeError("의도한 실패")

        def build_base(self, tree, host):  # 실제 파일을 만들어 캐시 복사까지 지나가게 한다
            p = os.path.join(tree, "out", "base.exe")
            os.makedirs(os.path.dirname(p))
            open(p, "w").write("x")
            return p

        def remove_tree(self, tree):
            return L.remove_tree(tree, tries=2, wait=0)

        def launch(self, exe, run_dir):
            os.makedirs(run_dir, exist_ok=True)
            self.calls.append(os.path.basename(exe))
            self.exes.append(exe)
            return {"metrics": {"PERF-01": self.ms.pop(0) if getattr(self, "ms", None) else 1000.0}, "wall_s": 0, "killed": []}

    def go(root=None, prep=False, conf="Work", no_stage=False, **kw):  # root 를 주지 않으면 회차마다 빈 캐시
        a = A()
        a.out, a.prepare_only, a.target_conf, a.no_stage, a.target_run = os.path.join(td, "perf.json"), prep, conf, no_stage, tgt
        fk = Fake(a, root or tempfile.mkdtemp(dir=td), **kw)
        rc = P.run(a, fk)
        return rc, json.load(open(a.out)), fk

    with tempfile.TemporaryDirectory() as td:
        tgt = os.path.join(td, "repo", "bin", "Work", "net11.0")  # 현재판 출력 폴더(실행 파일 1개) — 대칭화가 실제로 복사한다
        os.makedirs(tgt)
        open(os.path.join(tgt, P.EXE), "w").write("x")
        temps = lambda: [n for _, ds, _ in os.walk(td) for n in ds if n.startswith(("xkxk_b12_base_", "xkxk_b05_runs_"))]  # noqa: E731
        rc, d, fk = go(away_rc=1)  # 사용자가 PC 를 쓰는 중(present)이어도 멈추지 않고 재며 상태는 기록만 한다(D-58)
        case("away_present_still_measures", rc == 0 and d["status"] == "PASS" and d["pc_away_required"] is False and d["measure_mode"] == "offscreen"
             and d["n_base"] == 3 and d["n_target"] == 3 and len(d["evidence"]) == 7 and all(e["record_only"] and e["pc_away_rc"] == 1 for e in d["evidence"])
             and "carryover" not in d and d["runs_removed"] is True and not temps())
        case("load_recorded_per_run", all("load1" in s and "cpu_pct" in s for s in d["samples"]) and d["load"]["n"] == 6
             and "기록만" in d["load"]["note"])
        A.away_state = None
        rc, d, fk = go()
        A.away_state = "/s"
        case("away_state_optional", rc == 0 and d["status"] == "PASS" and d["pc_away_checked"] is False and not d["evidence"] and "away" not in fk.calls)
        case("alternate_order", [v for v, _ in P.plan_order(3)] == ["base", "target"] * 3 and [s for _, s in P.plan_order(3)] == list(range(1, 7)))
        rc, d, fk = go(fail_at="archive")
        case("finally_removes_on_exception", rc == 2 and d["status"] == "ERROR" and d["base_tree_removed"] is True
             and not os.path.exists(d["base_tree_wsl"]) and not temps())
        case("running_written_first", fk.seen_running and fk.seen_running["status"] == "RUNNING"
             and fk.seen_running["base_tree_removed"] is False and fk.seen_running["base_tree_wsl"])
        r = tempfile.mkdtemp(dir=td)
        rc, d, fk = go(r)
        loc = d.get("run_locations") or {}
        case("full_pass_path", rc == 0 and d["status"] == "PASS" and d["alternated"] is True and d["n_base"] == 3 and d["cache"] == "miss"
             and d["base_tree_removed"] is True and d["runs_removed"] is True and d["pc_away_checked"] is True and not temps()
             and [c for c in fk.calls if c != "away"][1:] == ["base.exe", P.EXE] * 3 and d["profiles_match"] is True and d["diag_check"] is True
             and d["profiles"]["base"] == {"conf": "Work", "bench": False})
        case("staged_same_parent", loc.get("staged") is True and loc.get("target_source") == tgt
             and os.path.dirname(loc["base"]) == os.path.join(d["runs_dir"], "app_base") and os.path.dirname(loc["target"]) == os.path.join(d["runs_dir"], "app_target")
             and all(os.path.dirname(os.path.dirname(e)) == d["runs_dir"] for e in fk.exes) and not os.path.exists(d["runs_dir"]))
        rc, d, fk = go(r, no_stage=True)
        loc = d.get("run_locations") or {}
        case("no_stage_original_location", rc == 0 and loc.get("staged") is False and loc.get("target") == os.path.join(tgt, P.EXE)
             and fk.exes[1] == os.path.join(tgt, P.EXE) and fk.exes[0] == d["base_artifact"])
        rc, d, fk = go(r, conf="Release")
        case("profile_mismatch_invalid", rc == 2 and d["status"] == "INVALID" and d["profiles_match"] is False and d["runs_dir"] is None
             and not [c for c in fk.calls if c not in ("archive", "away")] and C.build_profile(os.path.join(td, "q", "bin", "Work", "net11.0"))["conf"] == "Work"
             and not C.profiles_match({"conf": "Work", "bench": False}, {"conf": None, "bench": False})[0]
             and not C.profiles_match({"conf": "Work", "bench": False}, {"conf": "Work", "bench": True})[0] and not temps())
        real_judge, L.run_judge = L.run_judge, lambda *x: (0, {})  # 아래 캐시 사례는 판정기 실호출 생략(위 사례로 충분)
        rc, d, fk = go(r)
        case("cache_hit_no_build", rc == 0 and d["cache"] == "hit" and "archive" not in fk.calls and d["base_tree_wsl"] is None
             and os.path.basename(d["base_artifact"]) == "base.exe" and d["runs_removed"] is True and not temps())
        rc, d, fk = go(prep=True, away_rc=1)
        case("prepare_only_no_away_no_measure", rc == 0 and d["status"] == "PREPARED" and not d["pc_away_checked"] and not d["samples"] and "away" not in fk.calls
             and d["runs_dir"] is None and os.path.isfile(os.path.join(d["cache_dir"], "key.json")) and not temps())
        L.run_judge = real_judge

        def go_abs(ms, conf="R2R", **kw):  # 절대 측정(--abs-only, D-61) — 기준판 없이 대상판만
            a = A()
            a.out, a.target_conf, a.target_run, a.abs_only = os.path.join(td, "abs.json"), conf, tgt, True
            for k, v in kw.items():
                setattr(a, k, v)
            fk = Fake(a, tempfile.mkdtemp(dir=td))
            fk.ms = list(ms)
            rc = P.run_abs(a, fk)
            return rc, json.load(open(a.out)), fk

        rc, d, fk = go_abs([1900.0, 1500.0, 2100.0])
        case("abs_only_pass_median", rc == 0 and d["status"] == "PASS" and d["mode"] == "abs_only" and d["median_ms"] == 1900.0
             and d["threshold_ms"] == 2000.0 and d["values_ms"] == [1900.0, 1500.0, 2100.0] and len(d["samples"]) == 3
             and d["load"]["n"] == 3 and d["profiles"]["target"]["conf"] == "R2R" and d["pc_away_required"] is False
             and "archive" not in fk.calls and [c for c in fk.calls if c != "away"] == [P.EXE] * 3
             and all(os.path.dirname(os.path.dirname(e)) == d["runs_dir"] for e in fk.exes) and d["runs_removed"] is True and not temps())
        rc, d, fk = go_abs([2100.0, 2000.5, 1500.0])
        case("abs_only_fail_over", rc == 1 and d["status"] == "FAIL" and d["median_ms"] == 2000.5)
        rc, d, fk = go_abs([2000.0, 2000.0, 2000.0], abs=["PERF-01=2000"])
        case("abs_only_boundary_pass", rc == 0 and d["status"] == "PASS")
        rc, d, fk = go_abs([1000.0, None, 1000.0])  # 지표가 빠진 회차 폴더만 남긴다(D-62)
        case("abs_only_metric_missing_invalid", rc == 2 and d["status"] == "INVALID" and d["median_ms"] is None and d["runs_removed"] is False
             and d["runs_kept"] == [os.path.join(d["runs_dir"], "02_target")] and sorted(os.listdir(d["runs_dir"])) == ["02_target"])
        L.remove_tree(d["runs_dir"], tries=2, wait=0)
        real_judge, L.run_judge = L.run_judge, lambda *x: (2, {})
        fk_ms = [1000.0, 1000.0, None, 1000.0, 1000.0, 1000.0]
        a = A()
        a.out, a.target_run = os.path.join(td, "miss.json"), tgt
        fk = Fake(a, r)
        fk.ms = fk_ms
        rc = P.run(a, fk)
        d = json.load(open(a.out))
        case("relative_missing_keeps_failed_run", rc == 2 and d["runs_removed"] is False and d["runs_kept"] == [os.path.join(d["runs_dir"], "03_base")]
             and sorted(os.listdir(d["runs_dir"])) == ["03_base"])
        L.remove_tree(d["runs_dir"], tries=2, wait=0)
        L.run_judge = real_judge
        rc, d, fk = go_abs([1000.0] * 3, abs=[])
        case("abs_only_no_threshold_invalid", rc == 2 and d["status"] == "INVALID" and d["runs_dir"] is None and not fk.exes)
        S.keep_self_test_cases(case, td)  # perf.json 늦게 보임·진단 단서·실패 회차만 남기기(D-62)
        S.self_test_cases(case, td)  # 대칭화 단위 사례(복사·경로·옛 방식·실행 파일 누락 거부)
        S.load_self_test_cases(case)  # 부하 계산·요약·비움 기록만(D-58)
    try:
        P.kill_cmd("1234 /IM x")
        bad = False
    except ValueError:
        bad = True
    case("own_pid_kill_cmd", P.kill_cmd(4321) == ["taskkill.exe", "/PID", "4321", "/F"] and bad
         and P.pids_with_marker("11\tC:\\a.exe --data-dir C:\\T\\run1\\data\n4700\tC:\\a.exe\n", "C:\\T\\run1\\data") == [11])
    C.self_test_cases(case)  # 기준 트리 실행 파일 찾기(host_identity 없음 → csproj·AssemblyName)·빌드 판정·캐시 공용 사례
    return 0 if all(ok_all) else 1
