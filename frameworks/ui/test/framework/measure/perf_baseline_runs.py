# 성능 교대 측정 회차 공용 부품 — 실행 위치 대칭화(D-19, 두 판을 같은 회차 폴더 아래 새 복사본에서 기동)와 부하·PC 비움 기록만(D-58)
"""
실행 위치 대칭화(D-19)
  배경: 기준판은 %TEMP% 캐시 복사본, 현재판은 저장소 bin\\Work 에서 기동해 실행 위치가 판마다 달랐다(측정 대상이 아닌 변수).
  같은 빌드라도 위치만 바뀌면 결과가 크게 달랐다(r5 정식 +12.33% ↔ 현재판도 %TEMP% 복사본 +1.2%).
  두 판을 모두 같은 부모(회차 폴더)·같은 복사 시각으로 맞춘다. 복사본은 회차 폴더와 함께 perf_baseline 의 finally 가 지운다.
  --no-stage 는 옛 방식(원래 위치에서 기동) 대조용이다. 어느 쪽이든 결과 JSON run_locations 에 원본·실행 위치를 남긴다.
부하·PC 비움 기록(D-58) — perf_baseline·perf_alt_hosts·perf_menu_open 이 함께 쓴다
  PC 사용 중에도 화면 밖(데스크톱 --bg-pos auto)·헤드리스(웹 Chromium)로 잰다. PC 비움은 요구하지 않고(pc_away_required=false)
  --away-state 가 있으면 상태를 기록만 한다. 회차마다 load1·CPU(WSL /proc/stat)를 남기되 그 값으로 시행을 무효 처리하거나 결과를 골라 쓰지 않는다.
"""
import json
import os
import shutil
import statistics
import time

PC_AWAY_REQUIRED = False  # D-58 — 측정 조건에서 PC 비움을 뺐다
MEASURE_MODE = {"desktop": "offscreen", "web": "headless", "fold5": "device"}


def load1():
    """1분 부하(/proc/loadavg). 참고 기록만."""
    try:
        return float(open("/proc/loadavg").read().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def cpu_ticks():
    """/proc/stat 첫 줄 (유휴, 전체) 틱. 읽지 못하면 None."""
    try:
        v = [int(x) for x in open("/proc/stat").readline().split()[1:]]
        return v[3] + (v[4] if len(v) > 4 else 0), sum(v)
    except (OSError, ValueError, IndexError):
        return None


def cpu_pct(t0, t1):
    if not t0 or not t1 or t1[1] <= t0[1]:
        return None
    return round(100.0 * (1 - (t1[0] - t0[0]) / float(t1[1] - t0[1])), 1)


def with_load(fn, ticks=cpu_ticks, l1=load1):
    """fn() 을 실행하며 부하를 잰다 → (fn 결과, {load1, cpu_pct}). 기록만 하고 값으로 시행을 버리지 않는다."""
    t0 = ticks()
    v = fn()
    return v, {"load1": l1(), "cpu_pct": cpu_pct(t0, ticks())}


def load_summary(samples):
    """회차 부하 요약(기록만). samples 는 load1·cpu_pct 키를 가진 사전 목록."""
    pick = lambda k: [s[k] for s in samples if isinstance(s.get(k), (int, float)) and not isinstance(s.get(k), bool)]  # noqa: E731
    l1, cp = pick("load1"), pick("cpu_pct")
    return {"n": len(samples), "load1_min": min(l1) if l1 else None, "load1_max": max(l1) if l1 else None,
            "load1_median": statistics.median(l1) if l1 else None, "cpu_pct_median": statistics.median(cp) if cp else None,
            "cpu_source": "WSL /proc/stat", "note": "기록만 — 판정·시행 무효·결과 선택에 쓰지 않음(D-58)"}


def away_record(away, away_state, evidence, seq=None):
    """away_state 가 있으면 away() 결과를 evidence 에 기록만 한다(D-58). 결과와 무관하게 측정은 계속한다. 없으면 None."""
    if not away_state:
        return None
    try:
        rc, msg = away()
    except Exception as e:  # noqa: BLE001 — 기록 실패도 측정을 막지 않는다
        rc, msg = None, "%s: %s" % (type(e).__name__, e)
    evidence.append({"when": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "pc_away_rc": rc, "detail": str(msg)[-300:], "seq": seq, "record_only": True})
    return rc


def load_self_test_cases(case):
    """세 측정기의 자체 시험이 부른다. 부하 계산·요약·비움 기록만(멈추지 않음)을 확인한다."""
    seq = iter([(100, 1000), (150, 1100)])
    v, ld = with_load(lambda: 7, ticks=lambda: next(seq), l1=lambda: 3.5)
    case("load_with_cpu_pct", v == 7 and ld == {"load1": 3.5, "cpu_pct": 50.0} and cpu_pct(None, (1, 2)) is None)
    sm = load_summary([{"load1": 1.0, "cpu_pct": 10.0}, {"load1": 9.0, "cpu_pct": None}, {"load1": 5.0}])
    case("load_summary_record_only", sm["load1_min"] == 1.0 and sm["load1_max"] == 9.0 and sm["load1_median"] == 5.0
         and sm["cpu_pct_median"] == 10.0 and "기록만" in sm["note"] and load_summary([])["load1_median"] is None)
    ev = []
    case("away_record_only", away_record(lambda: (1, "present"), "/s", ev, seq=2) == 1 and ev[0]["record_only"] is True
         and ev[0]["seq"] == 2 and away_record(lambda: 1 / 0, "/s", ev) is None and "ZeroDivisionError" in ev[1]["detail"]
         and away_record(lambda: (0, ""), None, ev) is None and len(ev) == 2 and PC_AWAY_REQUIRED is False)


def stage_apps(runs, base_exe, target_dir, target_exe, stage=True, copy=shutil.copytree):
    """(실행 파일 경로 {base, target}, run_locations) 를 돌려준다. stage=True 면 두 출력 폴더를 runs/app_base·runs/app_target 로 복사한다."""
    src = {"base": base_exe, "target": os.path.join(target_dir, target_exe)}
    loc = {"base_source": os.path.dirname(base_exe), "target_source": target_dir, "staged": bool(stage)}
    if not stage:
        loc.update(base=src["base"], target=src["target"])
        return src, loc
    exes = {}
    for ver in ("base", "target"):
        dst = os.path.join(runs, "app_" + ver)
        t0 = time.time()
        copy(os.path.dirname(src[ver]), dst)
        loc[ver + "_copy_s"] = round(time.time() - t0, 1)
        exes[ver] = os.path.join(dst, os.path.basename(src[ver]))
        if not os.path.isfile(exes[ver]):
            raise RuntimeError("복사본에 실행 파일 없음: %s" % exes[ver])
    loc.update(base=exes["base"], target=exes["target"])
    return exes, loc


def read_perf(run_dir, wait_s=5.0, step=0.5, sleep=time.sleep):
    """회차 perf.json 을 읽는다 → (dict, 기다린 초). 앱 종료 직후 파일이 늦게 보이거나 쓰는 중일 수 있어 최대 wait_s 동안 다시 본다(D-62). 끝내 없으면 {}."""
    p, waited = os.path.join(run_dir, "perf.json"), 0.0
    while True:
        if os.path.exists(p):
            try:
                with open(p, encoding="utf-8-sig") as f:
                    return json.load(f), waited
            except ValueError:
                pass  # 아직 쓰는 중 — 다시 본다
        if waited >= wait_s:
            return {}, waited
        sleep(step)
        waited += step


def diagnose(run_dir, returncode):
    """지표 누락 회차의 원인 단서(D-62) — 앱 종료 코드·회차 폴더 파일 목록(최대 60)·perf.json.error.txt·stdout/stderr 앞부분."""
    files = []
    for root, _, fs in os.walk(run_dir):
        for f in fs:
            fp = os.path.join(root, f)
            try:
                files.append({"path": os.path.relpath(fp, run_dir), "size": os.path.getsize(fp)})
            except OSError:
                pass
    head = {}
    for name in ("perf.json.error.txt", "stdout.txt", "stderr.txt"):
        fp = os.path.join(run_dir, name)
        if os.path.isfile(fp):
            with open(fp, encoding="utf-8", errors="replace") as f:
                head[name] = f.read(2000)
    return {"returncode": returncode, "files": files[:60], "files_total": len(files), "heads": head}


def failed_run_dirs(samples, metric="PERF-01"):
    """지표가 빠진 회차의 폴더 이름(<seq 2자리>_<판>) 목록."""
    return ["%02d_%s" % (s["seq"], s.get("version", "target")) for s in samples if (s.get("metrics") or {}).get(metric) is None]


def prune_runs(runs, failed, remove_tree):
    """회차 폴더 정리(D-62) → (runs_removed, runs_kept). 지표가 빠진 회차(failed)는 앱 로그·perf 산출을 보려고 남기고 나머지(성공 회차·앱 복사본)만 지운다."""
    if not failed:
        return remove_tree(runs), []
    for n in os.listdir(runs):
        if n not in failed:
            remove_tree(os.path.join(runs, n))
    return False, [os.path.join(runs, n) for n in failed if os.path.isdir(os.path.join(runs, n))]


def keep_self_test_cases(case, td):
    """perf_baseline_selftest 가 부른다. perf.json 늦게 보임·쓰는 중·없음, 진단 단서, 실패 회차만 남기기를 확인한다."""
    d = os.path.join(td, "k_run")
    os.makedirs(d)
    calls = []

    def late(_s):  # 두 번째 대기 뒤에야 파일이 보인다(쓰는 중 → 완성)
        calls.append(1)
        open(os.path.join(d, "perf.json"), "w").write("{" if len(calls) == 1 else '{"startup_ms": 9}')
    v, w = read_perf(d, wait_s=5, step=0.5, sleep=late)
    case("read_perf_late_file", v == {"startup_ms": 9} and w == 1.0)
    v, w = read_perf(os.path.join(td, "k_none"), wait_s=1, step=0.5, sleep=lambda s: None)
    case("read_perf_missing_empty", v == {} and w == 1.0)
    open(os.path.join(d, "perf.json.error.txt"), "w").write("System.IO.IOException: 잠김")
    g = diagnose(d, -1)
    case("diagnose_clues", g["returncode"] == -1 and "IOException" in g["heads"]["perf.json.error.txt"] and g["files_total"] == 2)
    runs = os.path.join(td, "k_runs")
    for n in ("app_base", "app_target", "01_base", "02_target", "03_base"):
        os.makedirs(os.path.join(runs, n))
    sm = [{"seq": 1, "version": "base", "metrics": {"PERF-01": 1.0}}, {"seq": 2, "version": "target", "metrics": {"PERF-01": None}}]
    rm = lambda p: shutil.rmtree(p) or not os.path.exists(p)  # noqa: E731
    removed, kept = prune_runs(runs, failed_run_dirs(sm), rm)
    case("prune_keeps_failed_only", removed is False and kept == [os.path.join(runs, "02_target")] and sorted(os.listdir(runs)) == ["02_target"])
    removed, kept = prune_runs(runs, [], rm)
    case("prune_all_when_no_failure", removed is True and kept == [] and not os.path.exists(runs))


def stage_target(runs, target_dir, target_exe, stage=True, copy=shutil.copytree):
    """절대 측정(--abs-only, D-61) 용 — 대상판 한 벌만 runs/app_target 로 복사(stage=False 면 원래 위치). (실행 파일, run_locations)."""
    src = os.path.join(target_dir, target_exe)
    loc = {"target_source": target_dir, "staged": bool(stage)}
    if not stage:
        loc["target"] = src
        return src, loc
    dst = os.path.join(runs, "app_target")
    t0 = time.time()
    copy(target_dir, dst)
    loc["target_copy_s"] = round(time.time() - t0, 1)
    exe = os.path.join(dst, target_exe)
    if not os.path.isfile(exe):
        raise RuntimeError("복사본에 실행 파일 없음: %s" % exe)
    loc["target"] = exe
    return exe, loc


def self_test_cases(case, td):
    """perf_baseline_selftest 가 부른다. 실제 폴더로 복사·경로·옛 방식·실행 파일 누락 거부를 확인한다."""
    def make(d, name):
        os.makedirs(d)
        open(os.path.join(d, name), "w").write("x")
        open(os.path.join(d, "dep.dll"), "w").write("y")
        return os.path.join(d, name)

    b = make(os.path.join(td, "s_cache", "app"), "base.exe")
    t = os.path.dirname(make(os.path.join(td, "s_repo", "bin", "Work", "net11.0"), "cur.exe"))
    runs = os.path.join(td, "s_runs")
    os.makedirs(runs)
    exes, loc = stage_apps(runs, b, t, "cur.exe")
    case("stage_both_under_runs", exes == {"base": os.path.join(runs, "app_base", "base.exe"), "target": os.path.join(runs, "app_target", "cur.exe")}
         and all(os.path.isfile(p) for p in exes.values()) and os.path.isfile(os.path.join(runs, "app_target", "dep.dll"))
         and loc["staged"] is True and loc["base_source"] == os.path.dirname(b) and loc["target_source"] == t and "target_copy_s" in loc)
    exes, loc = stage_apps(runs, b, t, "cur.exe", stage=False)
    case("no_stage_original_paths", exes == {"base": b, "target": os.path.join(t, "cur.exe")} and loc["staged"] is False
         and loc["target"] == os.path.join(t, "cur.exe"))
    try:
        stage_apps(os.path.join(td, "s_runs2"), b, t, "missing.exe", copy=lambda s, d: os.makedirs(d))
        rejected = False
    except RuntimeError:
        rejected = True
    case("stage_missing_exe_rejected", rejected)
