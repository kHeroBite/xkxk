# 성능 기준선 교대 측정 — PC 사용 중에도 화면 밖(--bg-pos auto)에서 기준판(git archive 빌드 또는 캐시)과 대상판을 번갈아 기동해 시간을 재고 임시 폴더를 반드시 지운다(D-58: 비움 비요구·부하 기록만)
"""
사용
  python3 -B perf_baseline.py --target-run <bin/run/…/net11.0> --runs 5 --out logs/b05_perf.json [--away-state logs/pcaway/pc_away.json]
                              [--base-commit 25c31b6] [--repo /mnt/c/DATA/Project/xkxk] [--pct 5] [--abs PERF-01=2000] [--abs-conf R2R[,구성…] | --no-abs] [--carryover UTODO-0029]
    절대 한도: 기본은 구성과 무관하게 --abs(기본 PERF-01=2000)를 적용(예전 동작). --abs-conf 는 대상판 구성이 목록에 있을 때만, --no-abs 는 아예 적용하지 않는다(상대 비교만).
    AC-308 판정 구성은 절대=R2R·상대=Work 이므로 Work 진단판 측정은 --abs-conf R2R 로 절대 한도를 건너뛴다. 결과 JSON 에 abs_applied·abs_note 가 남는다.
  python3 -B perf_baseline.py --abs-only --target-run <bin/R2R/…/net11.0> --target-conf R2R --runs 5 --out <json> [--abs PERF-01=2000]
    절대 측정 모드(D-61): 기준판을 만들거나 비교하지 않고 대상판만 N회(≥3) 같은 기동 경로(Runner.launch, 화면 밖·임시 data-dir)로 재
    실측 중앙값 ≤ 한도(기본 PERF-01=2000ms)면 PASS. 결과 mode=abs_only·threshold_ms·median_ms·values_ms·samples·load. 상대 판정(Work +5%)은 이 모드와 무관하다.
  python3 -B perf_baseline.py --out <json> --prepare-only   (기준판만 빌드해 캐시에 넣는다. 측정 없음·--target-run 불필요)
  python3 -B perf_baseline.py --self-test

순서(계획서 §4.5 v2 — git worktree 를 쓰지 않는다)
  0. PC 비움은 요구하지 않는다(D-58, 결과 pc_away_required=false·measure_mode=offscreen). --away-state 를 주면 측정 전·매 회차 직전 상태를 evidence 에 기록만 하고(record_only) 멈추지 않는다.
  1. 기준판 실행 파일 — perf_alt_hosts_cache.obtain_base(host=desktop). 캐시(%TEMP%/xkxk_perfbase_cache, 커밋·Work 구성 키) 적중이면 그대로.
     --target-conf R2R 이면 R2R 구성 키(<커밋>_desktop_R2R_diag-true, PD_OUT_NAME=R2R build_desktop.sh R2R)를 따로 쓴다(D-102, 같은 구성끼리 비교).
     없으면 %TEMP%/xkxk_b12_base_<uuid 8자> 를 만들고 곧바로 --out 에 위치를 쓴 뒤 git archive <기준 커밋> frameworks/ui → PD_OUT_NAME=Work build_desktop.sh Work
     (현재 저장소 빌드 잠금 아래, rc·오류 0개 확인) → 출력 폴더를 캐시에 담고 트리를 지운다(finally).
     실행 파일 위치는 기준 트리 자신의 host_identity.json 이 있으면 그 값, 없으면(25c31b6) 트리의 net11.0 + OutputType Exe/WinExe csproj 정확히 1개와
     그 AssemblyName(없으면 프로젝트 이름)으로 정한다. 0개·2개 이상이면 오류. 현재판 실행 경로는 그대로 현재 host_identity 다.
  1.5 구성 일치(B05 와 같이 현재판도 Work·PdDiagnostics true·PdBench false 빌드여야 공정) — 양쪽 profiles(conf·bench)를 결과에 남기고 다르면 INVALID(rc=2).
     현재판 conf 는 --target-conf 또는 경로 …/bin/<구성>/net11.0, PdDiagnostics 는 기동 때 perf-out 산출(diag_check)로 확인.
  2. 회차별 임시 폴더 %TEMP%/xkxk_b05_runs_<uuid 8자> 를 만들고 두 판 출력 폴더를 그 아래 app_base·app_target 로 새로 복사해(perf_baseline_runs, D-19 — 실행 위치 대칭.
     --no-stage 면 원래 위치, 어느 쪽이든 결과 run_locations 기록) 교대(B,T,B,T…) N회. 사용자가 PC 를 써도 멈추지 않는다(앱은 화면 밖·임시 data-dir 이라 사용자 화면·입력과 겹치지 않음).
     기동 인자: --fresh --bg-pos auto(화면 밖) --multi-instance on --data-dir·--profile-dir(회차별 임시) --perf-out --exit-after. 제한 시간을 넘기면 명령줄에 회차 고유 data-dir 이 든 자기 프로세스만 taskkill.exe /PID 로 끝낸다(/IM 금지).
  3. finally: 회차 폴더를 지우고 부재를 기록한다(runs_removed). 지표가 빠진 회차는 폴더(앱 data·stdout·stderr·perf 산출)를 남겨 runs_kept 에 적고, 표본에 returncode·perf_wait_s·diag 를 남긴다(D-62). 캐시는 재사용이 목적이라 지우지 않는다.
  4. perf_regress_judge.py(PERF-01=startup_ms, 중앙값 +pct%, 절대 기준) → status PASS|FAIL|INVALID, judge_rc. 부하(회차별 load1·cpu_pct, 요약 load)는 기록만 하고 그 값으로 시행을 무효 처리하거나 결과를 골라 쓰지 않는다. 판정은 실측 ms 로만 한다.
종료 코드: 0=PASS·PREPARED 1=FAIL 2=INVALID·오류
"""
import argparse
import datetime
import os
import subprocess
import sys
import tempfile
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import perf_alt_hosts_lib as L  # noqa: E402 — 비움 확인·%TEMP%·archive·트리 삭제·커밋 확인 공용
import perf_alt_hosts_cache as C  # noqa: E402 — 기준판 빌드·실행 파일 찾기·캐시 공용
import perf_baseline_runs as S  # noqa: E402 — 실행 위치 대칭화(D-19)·부하·비움 기록만(D-58)
JUDGE = os.path.join(HERE, "..", "judge", "perf_regress_judge.py")
EXE = L.host_identity.get("desktop.exe_name")  # 현재판 실행 파일(정체성 단일 출처)
METRIC_MAP = {"PERF-01": "startup_ms"}
RC = {"PASS": 0, "PREPARED": 0, "FAIL": 1}


class _Stop(Exception):
    pass


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def kill_cmd(pid):
    # 자기 PID 한 개만 끝내는 명령. 이름(/IM) 일괄 종료는 만들지 않는다
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        raise ValueError("PID 아님: %r" % (pid,))
    return ["taskkill.exe", "/PID", str(pid), "/F"]


plan_order = L.plan_order  # 두 판을 정확히 번갈아(B,T,B,T…) — seq 는 1부터


class Runner(L.HostOps):
    """외부 동작(비움 확인·%TEMP%·archive·빌드·기동)은 메서드로 분리해 자체 시험에서 바꿔 끼운다. 공용 부분은 HostOps 를 물려받는다."""

    base_exe = None  # 기준판 실행 파일 이름(run 이 채운다)

    def own_pids(self, marker):
        names = [n for n in dict.fromkeys([EXE, self.base_exe]) if n]
        flt = " OR ".join("Name='%s'" % n for n in names)
        ps = "Get-CimInstance Win32_Process -Filter \"%s\" | ForEach-Object { \"$($_.ProcessId)`t$($_.CommandLine)\" }" % flt
        out = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60).stdout
        return pids_with_marker(out, marker)

    def launch(self, exe, run_dir):
        os.makedirs(os.path.join(run_dir, "data"), exist_ok=True)
        os.makedirs(os.path.join(run_dir, "profile"), exist_ok=True)
        w = self.wpath
        args = [exe, "--fresh", "--bg-pos", "auto", "--multi-instance", "on", "--data-dir", w(os.path.join(run_dir, "data")),
                "--profile-dir", w(os.path.join(run_dir, "profile")), "--perf-out", w(run_dir) + "\\perf.json",
                "--exit-after", str(self.a.exit_after)]
        t0 = time.time()
        with open(os.path.join(run_dir, "stdout.txt"), "w") as so, open(os.path.join(run_dir, "stderr.txt"), "w") as se:  # 지표 누락 원인 단서(D-62)
            pr = subprocess.Popen(args, cwd=os.path.dirname(exe), stdin=subprocess.DEVNULL, stdout=so, stderr=se, start_new_session=True)
            killed = []
            try:
                pr.wait(timeout=self.a.exit_after + 90)
            except subprocess.TimeoutExpired:
                for pid in self.own_pids(w(os.path.join(run_dir, "data"))):
                    subprocess.run(kill_cmd(pid), capture_output=True, timeout=30)
                    killed.append(pid)
                pr.wait(timeout=30)
        wall = round(time.time() - t0, 1)
        d, waited = S.read_perf(run_dir)  # 종료 직후 늦게 보이는 perf.json 을 최대 5초 다시 본다
        r = {"metrics": {k: d.get(v) for k, v in METRIC_MAP.items()}, "wall_s": wall, "killed": killed, "returncode": pr.returncode, "perf_wait_s": waited}
        return dict(r, diag=S.diagnose(run_dir, pr.returncode)) if None in r["metrics"].values() else r


def pids_with_marker(ps_out, marker):
    # 명령줄에 회차 고유 marker(data-dir)가 든 프로세스만 자기 것으로 본다
    res = []
    for line in ps_out.splitlines():
        pid, _, cmd = line.partition("\t")
        if pid.strip().isdigit() and marker and marker.lower() in cmd.lower():
            res.append(int(pid.strip()))
    return res


write = L.write_json


def run(a, rn):
    res = {"status": None, "started": now(), "base_commit": a.base_commit, "target_run": a.target_run, "runs": a.runs,
           "prepare_only": a.prepare_only, "pc_away_required": S.PC_AWAY_REQUIRED, "measure_mode": S.MEASURE_MODE["desktop"], "pc_away_checked": False, "cache": None, "base_tree_wsl": None, "base_tree_removed": None,
           "runs_dir": None, "runs_removed": None, "evidence": [], "samples": []}
    if not a.prepare_only and a.away_state:
        res["pc_away_checked"] = True
        S.away_record(rn.away, a.away_state, res["evidence"])  # 기록만 — 비움이 아니어도 측정한다(D-58)
    res["status"] = "RUNNING"
    write(a.out, res)
    base, target = {"version": "base", "commit": a.base_commit, "samples": []}, {"version": "target", "commit": a.target_run, "samples": []}
    runs = None
    try:
        base_exe = C.obtain_base(a, rn, res)  # 캐시 적중이면 빌드 없이, 아니면 임시 트리 빌드 → 캐시 저장 → 트리 삭제
        res["base_artifact"] = base_exe
        if a.prepare_only:
            res.update(status="PREPARED", reason="기준판 캐시 준비 완료(cache=%s) — 측정하지 않음" % res["cache"])
        else:
            prof = {"base": C.build_profile(os.path.dirname(base_exe), res["cache_key"]["conf"]), "target": C.build_profile(a.target_run, a.target_conf)}
            ok, why = C.profiles_match(prof["base"], prof["target"])
            res.update(profiles=prof, profiles_match=ok)
            if not ok:
                res.update(status="INVALID", reason=why)
                raise _Stop()
            rn.base_exe = os.path.basename(base_exe)
            runs = os.path.join(rn.win_temp(), "xkxk_b05_runs_" + uuid.uuid4().hex[:8])
            os.makedirs(runs)
            res.update(runs_dir=runs, runs_removed=False)
            write(a.out, res)  # 회차 폴더 위치를 먼저 남긴다(강제 종료 대비)
            exes, res["run_locations"] = S.stage_apps(runs, base_exe, a.target_run, EXE, stage=not getattr(a, "no_stage", False))  # 두 판을 같은 회차 폴더 아래 새 복사본에서 기동(D-19)
            write(a.out, res)
            for ver, seq in plan_order(a.runs):
                S.away_record(rn.away, a.away_state, res["evidence"], seq=seq)  # 기록만 — 사용자가 PC 를 써도 계속 잰다(D-58)
                r, ld = S.with_load(lambda: rn.launch(exes[ver], os.path.join(runs, "%02d_%s" % (seq, ver))))
                s = dict({"seq": seq, "metrics": r["metrics"], "wall_s": r.get("wall_s"), "killed": r.get("killed", [])}, **ld,
                         **{k: r[k] for k in ("returncode", "perf_wait_s", "diag") if k in r})
                (base if ver == "base" else target)["samples"].append(s)
                res["samples"].append(dict(s, version=ver))
            res["load"] = S.load_summary(res["samples"])  # 부하 요약 — 기록만
            res["diag_check"] = bool(res["samples"]) and all(s["metrics"].get("PERF-01") is not None for s in res["samples"])  # 거짓이면 PdDiagnostics 꺼진 빌드 의심(판정기도 지표 누락으로 INVALID)
    except _Stop:
        pass
    except Exception as e:  # noqa: BLE001 — 어떤 예외든 finally 로 회차 폴더를 지우고 기록한다(빌드 트리는 obtain_base 의 finally 가 지운다)
        res.update(status="ERROR", reason="%s: %s" % (type(e).__name__, e))
    finally:
        if runs:  # 지표가 빠진 회차 폴더는 남긴다(D-62 — runs_kept, 원인 확인 뒤 사람이 지운다)
            res["runs_removed"], res["runs_kept"] = S.prune_runs(runs, S.failed_run_dirs(res["samples"]), rn.remove_tree)
        write(a.out, res)
    if res["status"] == "RUNNING":
        with tempfile.TemporaryDirectory() as td:
            bp, tp = os.path.join(td, "base.json"), os.path.join(td, "target.json")
            write(bp, base)
            write(tp, target)
            items, res["abs_note"] = abs_items(a, (res.get("profiles") or {}).get("target", {}).get("conf"))  # 절대 한도 옵션화(UTODO-0071)
            res["abs_applied"] = items
            jr, j = L.run_judge(bp, tp, a.pct, items, os.path.join(td, "j.json"))
        res.update(judge_rc=jr, n_base=j.get("n_base"), n_target=j.get("n_target"), alternated=j.get("alternated"),
                   metrics=j.get("metrics", {}), judge_reasons=j.get("reasons"), status={0: "PASS", 1: "FAIL"}.get(jr, "INVALID"))
    res["finished"] = now()
    write(a.out, res)
    return RC.get(res["status"], 2)


def abs_threshold(items, metric="PERF-01"):
    """--abs 목록에서 지표 한도(ms). 없으면 None."""
    for x in items or []:
        k, _, v = x.partition("=")
        if k.strip() == metric:
            return float(v)
    return None


def run_abs(a, rn):
    """절대 측정(--abs-only, D-61) — 대상판만 교대 없이 N회 기동해 실측 중앙값을 한도와 비교한다. 회차 폴더는 finally 로 지운다."""
    import statistics
    thr = abs_threshold(a.abs)
    res = {"mode": "abs_only", "status": "RUNNING", "started": now(), "target_run": a.target_run, "runs": a.runs, "metric": "PERF-01",
           "threshold_ms": thr, "pc_away_required": S.PC_AWAY_REQUIRED, "measure_mode": S.MEASURE_MODE["desktop"],
           "pc_away_checked": bool(a.away_state), "profiles": {"target": C.build_profile(a.target_run, a.target_conf)},
           "runs_dir": None, "runs_removed": None, "evidence": [], "samples": []}
    S.away_record(rn.away, a.away_state, res["evidence"])  # 기록만(D-58)
    write(a.out, res)
    runs = None
    try:
        if thr is None:
            res.update(status="INVALID", reason="--abs 에 PERF-01=<ms> 한도가 없음")
            raise _Stop()
        runs = os.path.join(rn.win_temp(), "xkxk_b05_runs_" + uuid.uuid4().hex[:8])
        os.makedirs(runs)
        res.update(runs_dir=runs, runs_removed=False)
        write(a.out, res)  # 회차 폴더 위치를 먼저 남긴다(강제 종료 대비)
        exe, res["run_locations"] = S.stage_target(runs, a.target_run, EXE, stage=not getattr(a, "no_stage", False))
        for seq in range(1, a.runs + 1):
            S.away_record(rn.away, a.away_state, res["evidence"], seq=seq)
            r, ld = S.with_load(lambda: rn.launch(exe, os.path.join(runs, "%02d_target" % seq)))
            res["samples"].append(dict({"seq": seq, "version": "target", "metrics": r["metrics"], "wall_s": r.get("wall_s"), "killed": r.get("killed", [])}, **ld,
                                       **{k: r[k] for k in ("returncode", "perf_wait_s", "diag") if k in r}))
        res["load"] = S.load_summary(res["samples"])  # 기록만
    except _Stop:
        pass
    except Exception as e:  # noqa: BLE001 — 어떤 예외든 회차 폴더를 지우고 기록한다
        res.update(status="ERROR", reason="%s: %s" % (type(e).__name__, e))
    finally:
        if runs:  # 지표가 빠진 회차 폴더는 남긴다(D-62 — runs_kept, 원인 확인 뒤 사람이 지운다)
            res["runs_removed"], res["runs_kept"] = S.prune_runs(runs, S.failed_run_dirs(res["samples"]), rn.remove_tree)
    if res["status"] == "RUNNING":
        vals = [s["metrics"].get("PERF-01") for s in res["samples"]]
        res["values_ms"] = vals
        res["diag_check"] = bool(vals) and all(isinstance(v, (int, float)) for v in vals)
        if not res["diag_check"] or len(vals) < 3:
            res.update(status="INVALID", median_ms=None, reason="지표 누락 또는 회차 < 3 — PdDiagnostics 꺼진 빌드 의심")
        else:
            res["median_ms"] = statistics.median(vals)
            ok = res["median_ms"] <= thr
            res.update(status="PASS" if ok else "FAIL", reason="실측 중앙값 %.1fms %s 한도 %.0fms" % (res["median_ms"], "≤" if ok else ">", thr))
    res["finished"] = now()
    write(a.out, res)
    return RC.get(res["status"], 2)


def abs_items(a, conf):
    """절대 한도(--abs)를 이 측정에 적용할지 정한다 → (적용할 항목 목록, 사유). 기본(옵션 없음)은 예전처럼 구성과 무관하게 모두 적용.
    --no-abs 면 적용하지 않고(상대 비교만), --abs-conf R2R[,…] 면 대상판 구성이 그 목록에 있을 때만 적용한다(AC-308 판정 구성: 절대=R2R·상대=Work)."""
    items = list(a.abs or [])
    if getattr(a, "no_abs", False):
        return [], "--no-abs: 절대 한도 미적용(상대 비교만)"
    only = [c.strip().lower() for c in (getattr(a, "abs_conf", None) or "").split(",") if c.strip()]
    if only and str(conf or "").lower() not in only:
        return [], "--abs-conf %s: 대상판 구성 %s 에는 절대 한도 미적용(상대 비교만)" % (",".join(only), conf)
    return items, "적용: %s" % (",".join(items) or "없음")


def self_test():
    import types
    import perf_baseline_selftest as T  # 본문은 별도 파일(300줄 규칙, D-19)
    mk = lambda **kw: types.SimpleNamespace(**dict({"abs": ["PERF-01=2000"]}, **kw))  # noqa: E731
    cases = [("절대 한도 기본은 구성과 무관하게 적용(호환)", abs_items(mk(), "Work")[0] == ["PERF-01=2000"]),
             ("--no-abs 면 미적용", abs_items(mk(no_abs=True), "R2R")[0] == []),
             ("--abs-conf R2R 는 R2R 에만 적용(대소문자 무시)", abs_items(mk(abs_conf="R2R"), "r2r")[0] == ["PERF-01=2000"] and abs_items(mk(abs_conf="R2R"), "Work")[0] == []),
             ("--abs-conf 는 구성을 모르면(None) 미적용", abs_items(mk(abs_conf="R2R"), None)[0] == []),
             ("--abs-conf 여러 구성(쉼표)", abs_items(mk(abs_conf="R2R,Release"), "Release")[0] == ["PERF-01=2000"])]
    print("\n".join(("PASS " if ok else "FAIL ") + n for n, ok in cases))
    print("abs self-test %d/%d" % (sum(o for _, o in cases), len(cases)))
    rc = T.self_test()
    return rc if rc else (0 if all(o for _, o in cases) else 1)


def main():
    ap = argparse.ArgumentParser(description="기준판·대상판 교대 성능 측정(화면 밖, PC 비움 비요구·--away-state 는 기록만, --prepare-only 는 기준판 캐시만)")
    for name, kw in (("--target-run", {}), ("--target-conf", {}), ("--runs", {"type": int, "default": 5}), ("--out", {}), ("--away-state", {}),
                     ("--base-commit", {"default": "25c31b6"}), ("--repo", {"default": "/mnt/c/DATA/Project/xkxk"}),
                     ("--pct", {"type": float, "default": 5.0}), ("--abs", {"action": "append", "default": None}),
                     ("--carryover", {"default": "UTODO-0029"}), ("--exit-after", {"type": int, "default": 3}),
                     ("--no-abs", {"action": "store_true"}), ("--abs-conf", {}), ("--abs-only", {"action": "store_true"}),
                     ("--prepare-only", {"action": "store_true"}), ("--no-stage", {"action": "store_true"}), ("--self-test", {"action": "store_true"})):
        ap.add_argument(name, **kw)
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    a.host, a.abs = "desktop", a.abs or ["PERF-01=2000"]
    a.target_run = os.path.abspath(a.target_run) if a.target_run else a.target_run  # 기동 cwd 가 실행 폴더라 상대경로면 대상판을 못 찾는다
    if a.abs_only and a.prepare_only:
        print("--abs-only 와 --prepare-only 는 함께 쓸 수 없다(절대 측정은 기준판이 필요 없다)")
        return 2
    if not a.out or (not a.prepare_only and (not a.target_run or a.runs < 3)):
        ap.print_usage()
        print("--out 필수. 측정은 --target-run 필수, --runs ≥ 3(--away-state 는 선택 — 기록만)")
        return 2
    a.out = os.path.abspath(a.out)
    if not a.prepare_only and not os.path.exists(os.path.join(a.target_run, EXE)):
        print("대상판 실행 파일 없음: %s" % a.target_run)
        return 2
    return run_abs(a, Runner(a)) if a.abs_only else run(a, Runner(a))


if __name__ == "__main__":
    sys.exit(main())
