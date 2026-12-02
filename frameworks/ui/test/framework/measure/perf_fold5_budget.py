# PERF-09 Fold5 첫 화면 예산 측정 — 펼친 화면·전면(커버) 화면 각 5회 am start -W TotalTime 중앙값 ≤2000ms, 기준판 대비 +5% 는 perf_alt_hosts.py 를 그대로 부른다(D-70·D-74·D-58)
"""
사용  python3 -B perf_fold5_budget.py --out logs/b20/perf_fold5_budget.json [--runs 5] [--rel-runs 5] [--base-commit 25c31b6]
                                        [--target-apk <현재 Signed APK>] [--build-conf Release] [--skip-rel]
      python3 -B perf_fold5_budget.py --self-test     (adb·빌드 호출 없이 1초 안)
순서  0. 실기기 R3CW70202FP(get-state=device) 없으면 WAIT(rc=3). 에뮬레이터 금지·접지 않음(folded_physically=false). 시험대(android.package) 설치 필요.
      1. print-states 에서 OPENED·CLOSED 번호를 이름으로 찾고 시작 상태(print-state)를 적는다.
      2. 펼친 화면 state <OPENED> → print-state 확인 → 회차마다 force-stop → pm clear(시험대만) → am start -W → TotalTime(+logcat Displayed 대조, 검토 R-2).
      3. 전면 화면 state <CLOSED> 로 같은 절차. 전환이 확인되지 않으면 그 항목 FAIL(사유 기록) — 우회하지 않는다.
      4. finally state reset → 시작 상태와 같은지 확인(다르면 1회 재시도, 그래도 다르면 ERROR·상대 측정 생략).
      5. 상대 perf_alt_hosts.py --host fold5 --runs 5 를 그대로 부르고 fold5_total_time_ms delta_pct ≤ +5% 를 본다.
      conditions(build_conf·warmup·n·measure_mode·pc_away_required=false·회차별 load1·cpu_pct)·원본 표본을 남긴다. 부하는 기록만(D-58).
      종료 코드 0=PASS 1=FAIL 2=ERROR·INVALID 3=WAIT
"""
import argparse
import datetime
import json
import os
import re
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import perf_alt_hosts_lib as L  # noqa: E402 — adb·am start 해석·pm clear 제한(시험대·perfbase 만)
import perf_alt_hosts_retry as R  # noqa: E402 — adb 환경 오류 같은 회차 재시도
import perf_baseline_runs as S  # noqa: E402 — 부하 기록(D-58)

LIMIT_MS = 2000.0
REL_PCT = 5.0
METRIC = "fold5_total_time_ms"
SCREENS = (("open", "OPENED"), ("cover", "CLOSED"))
RC = {"PASS": 0, "FAIL": 1, "WAIT": 3}
TTID_NOTE = ("am start -W TotalTime 을 판정 값으로 쓴다(D-70). Android 문서(developer.android.com/topic/performance/vitals/launch-time)는 "
             "logcat Displayed 를 TTID(첫 프레임 표시까지)로 정의하고 TotalTime 정의는 적지 않는다 — 회차별 displayed_ms 를 함께 남겨 대조한다")


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def parse_states(out):
    """print-states/print-state 출력 → [(번호 문자열, 이름)]."""
    return re.findall(r"identifier=(\d+),\s*name='([^']+)'", out or "")


def parse_state_id(out):
    """print-state 출력 → 번호 문자열. 'identifier=N, name=…' 형식과 숫자만 형식(Fold5 Android 16 실측 "3", D-97)을 둘 다 읽는다. 못 읽으면 None."""
    st = parse_states(out)
    if st:
        return st[0][0]
    m = re.fullmatch(r"\s*(\d+)\s*", out or "")
    return m.group(1) if m else None


def parse_displayed(out, pkg):
    """logcat ActivityTaskManager 의 'Displayed pkg/…: +1s234ms' → ms(마지막 줄). Android 16 의 'Displayed pkg/… for user 0: +694ms' 도 읽는다(D-99). 없으면 None."""
    hits = re.findall(r"Displayed %s/\S+(?: for user \d+)?:\s*\+(?:(\d+)s)?(\d+)ms" % re.escape(pkg), out or "")
    return int(hits[-1][0] or 0) * 1000 + int(hits[-1][1]) if hits else None


def summarize(samples, need):
    vals = [s["value"] for s in samples if isinstance(s.get("value"), (int, float)) and not isinstance(s.get("value"), bool)]
    med = statistics.median(vals) if vals else None
    ok = len(vals) >= need and med is not None and med <= LIMIT_MS
    return {"median_ms": med, "runs": len(vals), "runs_required": need, "limit_ms": LIMIT_MS, "pass": ok}


class Fold5:
    """기기 조작 묶음. ops 는 perf_alt_hosts_lib.HostOps(자기시험은 가짜). 상태 전환 뒤 4초 안정 대기(선례 motion_nav_fold5_close.py)."""

    def __init__(self, ops):
        self.ops, self.settle_s, self._table = ops, getattr(ops, "state_settle_s", 4), None

    def sh(self, cmd, timeout=60):
        return self.ops.adb("shell", cmd, timeout=timeout)

    def table(self):
        """print-states 표 {번호: 이름} — 처음 한 번 읽어 둔다(숫자만 오는 print-state 의 이름 찾기용, D-97)."""
        if self._table is None:
            self._table = dict(parse_states(self.sh("cmd device_state print-states")[1]))
        return self._table

    def state(self):
        rc, out = self.sh("cmd device_state print-state")
        st, sid = parse_states(out), parse_state_id(out)
        name = st[0][1] if st else (self.table().get(sid) if sid is not None else None)
        return {"rc": rc, "id": sid, "name": name, "raw": out.strip()[-200:], "format": "named" if st else "number" if sid else "unknown"}

    def switch(self, arg):
        rc, out = self.sh("cmd device_state state %s" % arg)
        time.sleep(self.settle_s)
        return rc, out.strip()[-200:], self.state()

    def run_once(self, pkg):
        """force-stop → pm clear → am start -W(HostOps.cold_start_ms) + 같은 회차 logcat Displayed."""
        rc, t0 = self.sh("date '+%m-%d %H:%M:%S.000'")
        v, ld = S.with_load(lambda: R.measure_with_retry(lambda: self.ops.cold_start_ms(pkg), self.ops))
        raw = dict(self.ops.last_raw or {})
        _, log = self.sh("logcat -d -v time -T '%s' -s ActivityTaskManager:I" % t0.strip())
        return dict({"value": v, "displayed_ms": parse_displayed(log, pkg), "am_start": raw}, **ld)


def run_rel(a, path):
    cmd = ["python3", "-B", os.path.join(HERE, "perf_alt_hosts.py"), "--host", "fold5", "--runs", str(a.rel_runs),
           "--base-commit", a.base_commit, "--out", path] + (["--target-apk", a.target_apk] if a.target_apk else [])
    return subprocess.run(cmd, timeout=7200).returncode, cmd


def relative(a, res, rel_runner):
    path = os.path.splitext(a.out)[0] + ".rel.json"
    rc, cmd = rel_runner(a, path)
    r = json.load(open(path, encoding="utf-8")) if os.path.isfile(path) else {}
    m = (r.get("metrics") or {}).get(METRIC) or {}
    d = m.get("delta_pct")
    n = min(r.get("n_target") or 0, r.get("n_base") or 0)
    ok = rc == 0 and r.get("status") == "PASS" and isinstance(d, (int, float)) and d <= REL_PCT and n >= a.rel_runs
    return {"tool": "perf_alt_hosts.py", "command": " ".join(cmd), "rc": rc, "status": r.get("status"), "source": path,
            "base_commit": r.get("base_commit") or a.base_commit, "delta_pct": d, "runs": n, "pct_limit": REL_PCT,
            "base_median_ms": m.get("base_median_ms"), "target_median_ms": m.get("target_median_ms"),
            "load": r.get("load"), "pass": ok, "reason": None if ok else (r.get("judge_reasons") or r.get("reason") or "상대 판정 미달·결과 없음")}


def measure(a, ops, rel_runner=run_rel):
    pkg = L.CUR_PKG
    res = {"tool": "perf_fold5_budget", "id": ["PERF-09-open", "PERF-09-cover", "PERF-09-rel"], "device": L.SERIAL, "package": pkg,
           "folded_physically": False, "metric": "am_start_W_TotalTime_ms", "pc_away_required": S.PC_AWAY_REQUIRED, "started": now(),
           "ttid_note": TTID_NOTE, "open": None, "cover": None, "relative": None, "device_state": {}, "reasons": [], "status": None}
    res["conditions"] = {"build_conf": a.build_conf, "warmup": 0, "n": {"open": a.runs, "cover": a.runs, "relative": a.rel_runs},
                         "measure_mode": S.MEASURE_MODE["fold5"], "pc_away_required": S.PC_AWAY_REQUIRED,
                         "state_reset": "회차마다 force-stop + pm clear(%s 만)" % pkg, "load1": [], "cpu_pct": [],
                         "load_note": "기록만 — 판정·시행 무효·결과 선택에 쓰지 않음(D-58)"}
    if not ops.device_ok():
        res.update(status="WAIT", reasons=["실기기 %s 미연결(adb get-state≠device) — 연결 대기" % L.SERIAL], finished=now())
        return res
    dev = Fold5(ops)
    ds = res["device_state"]
    try:
        if a.target_apk:
            ops.install(a.target_apk)
        if not ops.installed(pkg):
            raise RuntimeError("현재 시험대 %s 미설치 — --target-apk 로 지정하라" % pkg)
        R.resolve_activities(ops, (pkg,), res)
        ds["initial"] = dev.state()
        names = ds["states"] = {n: i for i, n in dev.table().items()}
        for key, name in SCREENS:
            ent = res[key] = {"state_name": name, "state_id": names.get(name), "samples": [], "pass": False}
            if ent["state_id"] is None:
                ent["reason"] = "print-states 에 %s 상태가 없다 — 전환 불가(FAIL)" % name
                continue
            src, sout, after = dev.switch(ent["state_id"])
            ent["switch"] = {"rc": src, "out": sout, "after": after}
            if src != 0 or after["id"] != ent["state_id"]:
                ent["reason"] = "cmd device_state state %s 전환 확인 실패(현재 %s) — FAIL, 우회 안 함" % (ent["state_id"], after["name"])
                continue
            ent["wm_size"] = dev.sh("wm size")[1].strip()[-120:]
            for seq in range(1, a.runs + 1):
                s = dict(dev.run_once(pkg), seq=seq)
                ent["samples"].append(s)
                _ = [res["conditions"][k].append(s.get(k)) for k in ("load1", "cpu_pct")]
            ent.update(summarize(ent["samples"], a.runs))
    except Exception as e:  # noqa: BLE001 — 어떤 예외든 finally 에서 원복하고 기록한다
        res["reasons"].append("측정 오류 %s: %s" % (type(e).__name__, str(e)[:200]))
        res["status"] = "ERROR"
    finally:
        restore(dev, ds)
    if not ds.get("restore_ok"):
        res["status"] = "ERROR"
        res["reasons"].append("device_state 원복 확인 실패(시작 %s → 원복 뒤 %s) — 상대 측정 생략, 리드 보고" % (
            (ds.get("initial") or {}).get("name"), (ds.get("after_reset") or {}).get("name")))
    elif not a.skip_rel and res["status"] != "ERROR":
        res["relative"] = relative(a, res, rel_runner)
    return finish(a, res)


def restore(dev, ds):
    """state reset → print-state 가 시작 상태와 같은지 확인. 다르면 reset 1회 재시도."""
    ds["reset"] = []
    for _ in range(2):
        try:
            rc, out, after = dev.switch("reset")
        except Exception as e:  # noqa: BLE001
            rc, out, after = -1, str(e)[:200], {"id": None, "name": None}
        ds["reset"].append({"rc": rc, "out": out})
        ds["after_reset"] = after
        init = (ds.get("initial") or {}).get("id")
        ds["restore_ok"] = rc == 0 and after.get("id") is not None and (init is None or after["id"] == init)
        if ds["restore_ok"]:
            return


def finish(a, res):
    for key, _ in SCREENS:
        ent = res.get(key) or {}
        if not ent.get("pass"):
            res["reasons"].append("%s: %s" % (key, ent.get("reason") or "중앙값 %s ms·표본 %s/%d (한도 %.0f ms)" % (
                ent.get("median_ms"), ent.get("runs"), a.runs, LIMIT_MS)))
    rel = res.get("relative")
    if not a.skip_rel and not (rel or {}).get("pass"):
        res["reasons"].append("relative: %s" % ((rel or {}).get("reason") or "측정 안 됨"))
    if res["status"] is None:
        res["status"] = "FAIL" if res["reasons"] else "PASS"
    res["finished"] = now()
    return res


def write(path, res):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=str)


def self_test():
    """자기시험은 perf_fold5_budget_selftest.py 에 있다(300줄 규칙으로 분리, D-97)."""
    import perf_fold5_budget_selftest as T  # noqa: PLC0415 — 순환 import 를 피해 호출 시점에 부른다
    return T.self_test()


def main():
    ap = argparse.ArgumentParser(description="PERF-09 Fold5 펼침·전면 화면 첫 화면 예산 측정")
    for name, kw in (("--out", {}), ("--runs", {"type": int, "default": 5}), ("--rel-runs", {"type": int, "default": 5}),
                     ("--base-commit", {"default": "25c31b6"}), ("--target-apk", {}), ("--build-conf", {"default": "Release"}),
                     ("--exit-after", {"type": int, "default": 2}), ("--skip-rel", {"action": "store_true"}), ("--self-test", {"action": "store_true"})):
        ap.add_argument(name, **kw)
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.out or a.runs < 5 or a.rel_runs < 3:
        ap.print_usage()
        print("--out 필수, --runs ≥ 5, --rel-runs ≥ 3")
        return 2
    a.out, a.pm_clear = os.path.abspath(a.out), True
    a.target_apk = os.path.abspath(a.target_apk) if a.target_apk else None
    res = measure(a, L.HostOps(a))
    write(a.out, res)
    print("PERF-09 %s open=%s cover=%s rel=%s → %s" % (res["status"], (res["open"] or {}).get("median_ms"),
          (res["cover"] or {}).get("median_ms"), (res["relative"] or {}).get("delta_pct"), a.out))
    return RC.get(res["status"], 2)


if __name__ == "__main__":
    sys.exit(main())
