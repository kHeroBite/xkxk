# B20 데스크톱 성능 예산 측정기 공용부 — p95·비율 판정(순수 함수), 결과 칸 조립, 기준판 캐시 찾기, 화면 밖 기동·원격 호출·자기 PID 종료
"""
perf_budget_desktop.py 가 import 한다. 판정 함수는 앱 없이 perf_budget_desktop_selftest.py 가 시험한다.
판정 값: PASS(한도 이내, 경계 같음 포함) · FAIL(한도 초과) · MISSING(표본 부족·값 없음·None/NaN/inf·기준 0 이하 — 부재는 통과가 아니다).
p95 는 nearest-rank(정렬 뒤 ceil(0.95·n) 번째). 부하(load1·cpu_pct)는 시행마다 기록만 하고 시행을 버리지 않는다(D-58·D-74).
기동(D-80): 현재판은 tools/run_desktop_bg.sh(화면 밖 --bg-pos auto·--multi-instance on), 기준판은 캐시 실행 파일을 같은 인자로 직접 기동.
데이터는 logs/proddata/b20_* 임시 --data-dir 에만 쓰고 끝나면 그 폴더만 지운다. 종료는 app.shutdown → 자기 PID 만 taskkill.exe /PID.
"""
import contextlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
REPO = os.path.normpath(os.path.join(UI, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(UI, "tools"))
import perf_baseline_runs as S  # noqa: E402 — PC_AWAY_REQUIRED·MEASURE_MODE·with_load(부하 기록만)
import perf_alt_hosts_cache as C  # noqa: E402 — 기준판 캐시 키·찾기(빌드는 하지 않는다)

REJECT_PORTS = (5180, 5220, 5242, 5791)
PROD = os.path.join(UI, "logs", "proddata")
EPS = 1e-9


def clean(vals):
    """유한한 숫자만 남긴다(None·NaN·inf·문자열은 표본이 아니다)."""
    return [float(v) for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)]


def nearest_rank(vals, p=95):
    s = sorted(clean(vals))
    return s[max(1, math.ceil(p / 100.0 * len(s))) - 1] if s else None


def judge_abs(samples, limit_ms, min_n):
    """p95 ≤ limit_ms. 표본이 min_n 보다 적으면 MISSING."""
    v = clean(samples)
    p95 = nearest_rank(v)
    st = "MISSING" if len(v) < min_n or p95 is None else ("PASS" if p95 <= limit_ms + EPS else "FAIL")
    return {"status": st, "p95_ms": p95, "n": len(v), "limit_ms": limit_ms, "min_n": min_n}


def judge_ratio(target, base, limit_ratio, min_n):
    """p95(target) ≤ p95(base) × limit_ratio. 어느 쪽이든 표본 부족·기준 p95 0 이하는 MISSING."""
    t, b = clean(target), clean(base)
    pt, pb = nearest_rank(t), nearest_rank(b)
    ok_n = len(t) >= min_n and len(b) >= min_n and pt is not None and pb is not None and pb > 0
    st = "MISSING" if not ok_n else ("PASS" if pt <= pb * limit_ratio + EPS else "FAIL")
    return {"status": st, "target_p95": pt, "base_p95": pb, "n_target": len(t), "n_base": len(b),
            "ratio": round(pt / pb, 4) if ok_n else None, "limit_ratio": limit_ratio, "min_n": min_n}


def conditions(conf, warmup, n, loads):
    """D-74 측정 조건. loads = 시행마다 {load1, cpu_pct}."""
    return {"build_conf": conf, "warmup": warmup, "n": n, "measure_mode": S.MEASURE_MODE["desktop"],
            "pc_away_required": S.PC_AWAY_REQUIRED, "load1": [x.get("load1") for x in loads],
            "cpu_pct": [x.get("cpu_pct") for x in loads], "load_summary": S.load_summary(loads)}


PERF11_SOURCE = "plan/04_기술스택/03_PoC_UI_합격기준_Mars실측.md:252"


def perf11_block(samples, loads, conf, warmup, n, limit_ms=200.0, min_n=20, ref_open=()):
    """정본 정의대로 sdi.host.firstframe(docs.sdi on=true, 콜드 포함 all)으로 판정. 생성 → OnOpened(sdi.host.open)와 회차별 합은 참고 기록."""
    j = judge_abs(samples, limit_ms, min_n)
    ref = list(ref_open)
    tot = [a + b if None not in (a, b) and clean([a, b]) == [a, b] else None for a, b in zip(samples, ref)] if ref else []
    return dict(j, id="PERF-11", metric="sdi.host.firstframe", judged_metric="sdi.host.firstframe",
                definition="docs.sdi on=true 분리창 OnOpened → 첫 프레임, 판정 표본 콜드 포함 전체(all) n≥20",
                definition_source=PERF11_SOURCE, trigger="docs.sdi on=true", offscreen=True, samples=list(samples),
                reference={"sdi.host.open": {"note": "생성 → OnOpened(sync) — 참고, 판정 아님", "samples": ref, "p95_ms": nearest_rank(ref)},
                           "open_plus_firstframe": {"note": "회차별 합(생성 → 첫 프레임) — 참고, 판정 아님", "samples": tot,
                                                    "p95_ms": nearest_rank(tot)}},
                conditions=conditions(conf, warmup, n, loads))


def budget(res):
    """종합 판정기 입력(odev-5 규약): 판정 id → 유효 표본(숫자만)·p95·n_invalid. 판정기가 nearest-rank 로 다시 계산한다(D-87)."""
    out = {}

    def vals(xs):
        return clean(xs), len(xs) - len(clean(xs))

    if "perf11" in res:
        v, bad = vals(res["perf11"]["samples"])
        out["PERF-11"] = {"values_ms": v, "p95_ms": nearest_rank(v), "n_invalid": bad, "metric": "sdi.host.firstframe"}
    if "open_rel" in res:
        o = res["open_rel"]
        t, bt = vals(o["samples_target"])
        b, bb = vals(o["samples_base"])
        out["PERF-12-rel-desktop"] = {"base_commit": o["base_commit"], "target_values_ms": t, "base_values_ms": b,
                                      "target_p95_ms": nearest_rank(t), "base_p95_ms": nearest_rank(b), "n_invalid": bt + bb}
    if "effect" in res:
        e = res["effect"]
        on, b1 = vals(e["samples_on"])
        off, b2 = vals(e["samples_off"])
        out["PERF-12-effect-desktop"] = {"on_values_ms": on, "off_values_ms": off, "on_p95_ms": nearest_rank(on),
                                         "off_p95_ms": nearest_rank(off), "n_invalid": b1 + b2}
    return out


def open_rel_block(target, base, loads_t, loads_b, conf, warmup, n, base_commit, limit_ratio=1.05, min_n=20):
    j = judge_ratio(target, base, limit_ratio, min_n)
    return {"id": "PERF-12-rel-desktop", "metric": "doc.open.grid", "status": j["status"], "base_commit": base_commit,
            "target_p95_ms": j["target_p95"], "base_p95_ms": j["base_p95"], "n_target": j["n_target"], "n_base": j["n_base"],
            "ratio": j["ratio"], "limit_ratio": limit_ratio, "min_n": min_n, "target_path": "등록 창(docs.open kind=grid → 창 레지스트리)",
            "base_path": "직접 열기(25c31b6 docs.open kind=grid → DocumentKind)", "samples_target": list(target), "samples_base": list(base),
            "conditions": dict(conditions(conf, warmup, n, loads_t + loads_b), load1_target=[x.get("load1") for x in loads_t],
                               load1_base=[x.get("load1") for x in loads_b])}


def effect_block(on, off, loads, conf, warmup, n, motion, limit_ratio=1.15, min_n=20):
    j = judge_ratio(on, off, limit_ratio, min_n)
    return {"id": "PERF-12-effect-desktop", "metric": "doc.open.grid", "status": j["status"], "on_p95_ms": j["target_p95"],
            "off_p95_ms": j["base_p95"], "n_on": j["n_target"], "n_off": j["n_base"], "ratio": j["ratio"], "limit_ratio": limit_ratio,
            "min_n": min_n, "motion": motion, "samples_on": list(on), "samples_off": list(off),
            "conditions": conditions(conf, warmup, n, loads)}


def overall(blocks):
    """(status, rc) — 모두 PASS 면 0, FAIL 이 있으면 1, MISSING 이 있으면 2(FAIL 보다 앞선다: 판정 불가)."""
    sts = [b.get("status") for b in blocks]
    if not sts or any(s not in ("PASS", "FAIL") for s in sts):
        return "MISSING", 2
    return ("FAIL", 1) if "FAIL" in sts else ("PASS", 0)


def single(ops, name, field="frame_p50_ms"):
    """perf.reset 뒤 1건만 기록됐을 때 그 값(perf_effect_common.single 과 같은 규칙)."""
    o = {x.get("name"): x for x in ops if isinstance(x, dict)}.get(name) if isinstance(ops, list) else None
    v = (o or {}).get(field)
    return float(v) if o and o.get("count") == 1 and isinstance(v, (int, float)) else None


def kill_cmd(pid):
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        raise ValueError("PID 아님: %r" % (pid,))
    return ["taskkill.exe", "/PID", str(pid), "/F"]


def win_temp():
    w = subprocess.run(["cmd.exe", "/c", "echo %TEMP%"], capture_output=True, text=True, timeout=30, cwd="/mnt/c").stdout.strip()
    return subprocess.run(["wslpath", w], capture_output=True, text=True, timeout=30).stdout.strip()


def base_exe_from_cache(commit, root=None):
    """perf_baseline.py --prepare-only 가 만든 데스크톱 기준판 캐시 실행 파일. 없으면 (None, 사유)."""
    p = subprocess.run(["git", "-C", REPO, "rev-parse", "--verify", commit + "^{commit}"], capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        return None, "기준 커밋 확인 실패: %s" % commit
    root = root or win_temp()
    exe = C.lookup(root, C.cache_key(p.stdout.strip(), "desktop"))
    return (exe, "cache hit") if exe else (None, "기준판 캐시 없음(%s) — perf_baseline.py --prepare-only --base-commit %s 먼저" % (
        C.cache_paths(root, C.cache_key(p.stdout.strip(), "desktop"))[0], commit))


def wpath(p):
    return subprocess.run(["wslpath", "-w", p], capture_output=True, text=True, timeout=30).stdout.strip()


def make_call(info):
    import pdctl

    def call(cmd, **args):
        body = json.dumps({"cmd": cmd, "args": args}, ensure_ascii=False)
        try:
            return json.loads(pdctl.curl(info, "api/cmd", body, timeout=60))
        except (ValueError, SystemExit) as e:  # pdctl.curl 은 연결 실패 때 sys.exit 한다
            return {"ok": False, "error": "원격 호출 실패: %r" % (e,)}
    return call


def _wait_info(dd, log, wait_s=90):
    info = os.path.join(dd, "remote-control.json")
    for _ in range(wait_s):
        if os.path.exists(info):
            try:
                ci = json.load(open(info, encoding="utf-8-sig"))
                if ci.get("port") and ci.get("token"):
                    return ci
            except ValueError:
                pass
        time.sleep(1)
    log("연결 정보 없음: %s" % info)
    return None


def _ready(call, wait_s=60):
    for _ in range(wait_s):
        if call("status").get("ok"):
            return True
        time.sleep(1)
    return False


def app_args(dd, port):
    return ["--fresh", "--multi-instance", "on", "--remote-control=%d" % port, "--profile-dir", os.path.join(dd, "profile")]


@contextlib.contextmanager
def launch(which, exe, conf, port, by, log, tag):
    """which=target(run_desktop_bg.sh) | base(캐시 exe 직접). (call, meta) 를 내준다. 실패면 call=None·meta.reason."""
    dd = os.path.join(PROD, "b20_%s_%s_%d" % (tag, which, int(time.time() * 1000)))
    os.makedirs(os.path.join(dd, "profile"), exist_ok=True)
    meta = {"which": which, "data_dir_wsl": dd, "temp_data_dir": True, "own_pid_only": True, "pid": None, "exe": exe}
    proc, pid, so = None, None, None
    try:
        if which == "target":
            cmd = ["bash", os.path.join(UI, "tools", "run_desktop_bg.sh"), "--conf", conf, "--no-kill", "--"] + app_args(dd, port) + ["--data-dir", dd]
            pr = subprocess.run(cmd, cwd=UI, env=dict(os.environ, PD_SLOT_OWNER=by), capture_output=True, text=True, timeout=180)
            out = pr.stdout + pr.stderr
            m = re.search(r"^PID=(\d+)", out, re.M)
            meta.update(run_rc=pr.returncode, run_tail=out[-600:])
            if pr.returncode != 0 or not m:
                yield None, dict(meta, reason="run_desktop_bg.sh rc=%d" % pr.returncode)
                return
            pid = int(m.group(1))
        else:
            w = [wpath(x) if x.startswith("/") else x for x in app_args(dd, port)]
            args = [exe, "--bg-pos", "auto", "--data-dir", wpath(dd)] + w
            so = open(os.path.join(dd, "stdout.txt"), "w")
            proc = subprocess.Popen(args, cwd=os.path.dirname(exe), stdin=subprocess.DEVNULL, stdout=so, stderr=subprocess.STDOUT,
                                    start_new_session=True)
        ci = _wait_info(dd, log)
        if ci is None:
            yield None, dict(meta, reason="remote-control.json 없음")
            return
        pid = pid or int(ci.get("pid") or 0) or None
        meta.update(pid=pid, port=int(ci["port"]))
        if meta["port"] in REJECT_PORTS:
            yield None, dict(meta, reason="거부 포트 %d" % meta["port"])
            return
        call = make_call(ci)
        if not _ready(call):
            yield None, dict(meta, reason="status 응답 없음")
            return
        log("%s 기동 pid=%s port=%s" % (which, pid, meta["port"]))
        try:
            yield call, meta
        finally:
            call("app.shutdown")
    finally:
        time.sleep(3)
        if pid:
            alive = subprocess.run(["tasklist.exe", "/FI", "PID eq %d" % pid, "/NH"], capture_output=True).stdout.decode("utf-8", "replace")
            if str(pid) in alive:
                subprocess.run(kill_cmd(pid), capture_output=True, timeout=30)  # 자기 PID 만
                meta["killed"] = True
        if proc is not None:
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                pass
        if so is not None:
            so.close()
        for _ in range(5):
            shutil.rmtree(dd, ignore_errors=True)
            if not os.path.exists(dd):
                break
            time.sleep(2)
        meta["data_dir_removed"] = not os.path.exists(dd)
