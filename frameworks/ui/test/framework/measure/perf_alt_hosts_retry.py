# Fold5 교대 측정의 adb 환경 오류(WSL→adb.exe vsock 일시 끊김) 재시도 — 값을 못 얻은 같은 회차만 최대 2회 다시 재고 원문 오류를 표본에 남긴다(D-18)
"""
환경 오류 판정: 원문(am start 출력 또는 adb 단계 예외 메시지)에 ENV_MARKERS 중 하나가 있고 측정값(TotalTime)을 얻지 못한 경우만.
근거 logs/b12/perf_fold5_r7.json seq9·perf_fold5_r7b.json seq5 — am start rc=1, 원문 "<3>WSL (...) ERROR: UtilAcceptVsock:271: accept4 failed 110".
앱 오류(그 밖의 rc·출력·예외)는 재시도하지 않는다 — 값 None 이면 기존처럼 표본에 None 이 남아 판정기가 INVALID 로 보고, 예외는 그대로 올라가 ERROR 가 된다.
재시도한 표본은 am_start.env_retries=[{attempt, error}]·am_start.env_retry_count 로 남긴다(감추지 않음).
"""
import time

ENV_MARKERS = ("UtilAcceptVsock", "accept4 failed")
MAX_RETRIES = 2
WAIT_S = 1.5


def is_env_error(text):
    return any(m in (text or "") for m in ENV_MARKERS)


def measure_with_retry(once, ops, wait_s=WAIT_S, max_retries=MAX_RETRIES):
    """once() 는 측정값(None=실패)을 돌려주고 ops.last_raw 에 원문을 남긴다(HostOps.cold_start_ms). 환경 오류일 때만 같은 회차를 다시 잰다."""
    retries = []
    while True:
        ops.last_raw = None  # 이전 회차 원문이 남아 판정을 흐리지 않게 시도마다 비운다
        try:
            v, exc = once(), None
            raw = (ops.last_raw or {}).get("raw") or ""
        except RuntimeError as e:  # adb 단계(pm clear·activity 찾기 등)가 환경 오류로 실패해도 같은 규칙
            v, exc, raw = None, e, str(e)
        if v is not None or not is_env_error(raw) or len(retries) >= max_retries:
            break
        retries.append({"attempt": len(retries) + 1, "error": raw[-300:]})
        time.sleep(wait_s)
    if retries:
        ops.last_raw = dict(ops.last_raw or {}, env_retries=retries, env_retry_count=len(retries))
    if exc is not None:
        raise exc
    return v


def resolve_activities(ops, pkgs, res, wait_s=WAIT_S, max_retries=MAX_RETRIES):
    """두 판 설치 직후·교대 측정 전에 판마다 런처 activity 를 한 번만 확인해 ops.components 에 둔다(회차마다 묻지 않음).
    출력이 비면 pm list 로 설치를 확인하고, 설치돼 있으면 최대 2회 다시 묻는다. 미설치면 재시도 없이 RuntimeError(기존과 같은 ERROR).
    결과 res["activity_resolve"][패키지] = {component, retries, installed_checks}(실패 때는 error 포함)."""
    ops.components, log = {}, res.setdefault("activity_resolve", {})
    for pkg in pkgs:
        ent = log[pkg] = {"component": None, "retries": 0, "installed_checks": 0}
        while True:
            comp = ops.resolve_activity(pkg)
            if comp:
                ent["component"] = ops.components[pkg] = comp
                break
            ent["installed_checks"] += 1
            if not ops.installed(pkg):
                ent["error"] = "resolve-activity 빈 출력·pm list 미설치 — 재시도 안 함"
                raise RuntimeError("실행 activity 를 찾지 못함: %s (미설치)" % pkg)
            if ent["retries"] >= max_retries:
                ent["error"] = "resolve-activity 빈 출력(설치됨) %d회 재시도 뒤에도 실패" % ent["retries"]
                raise RuntimeError("실행 activity 를 찾지 못함: %s (설치됨, 재시도 %d회)" % (pkg, ent["retries"]))
            ent["retries"] += 1
            time.sleep(wait_s)
    return ops.components


def self_test_cases(case):
    """perf_alt_hosts.py --self-test 가 부른다. 가짜 측정으로 환경 오류 재시도·앱 오류 비재시도·상한·예외 경로를 확인한다."""
    env = "<3>WSL (1 - ) ERROR: UtilAcceptVsock:271: accept4 failed 110"

    class Ops:
        last_raw = None

    def fake(script):
        ops, it = Ops(), iter(script)

        def once():
            kind, payload = next(it)
            if kind == "raise":
                raise RuntimeError(payload)
            ops.last_raw = {"raw": payload, "rc": 0 if kind == "ok" else 1}
            return 900 if kind == "ok" else None
        return ops, once

    ops, once = fake([("fail", env), ("ok", "TotalTime: 900")])
    v = measure_with_retry(once, ops, wait_s=0)
    case("retry_env_once_then_ok", v == 900 and ops.last_raw["env_retry_count"] == 1
         and ops.last_raw["env_retries"][0]["attempt"] == 1 and "UtilAcceptVsock" in ops.last_raw["env_retries"][0]["error"])

    ops, once = fake([("fail", "Error: Activity class does not exist"), ("ok", "TotalTime: 900")])
    v = measure_with_retry(once, ops, wait_s=0)
    case("no_retry_app_error", v is None and "env_retries" not in ops.last_raw and ops.last_raw["rc"] == 1)

    ops, once = fake([("fail", env)] * 3 + [("ok", "TotalTime: 900")])
    v = measure_with_retry(once, ops, wait_s=0)
    case("retry_env_cap_2", v is None and ops.last_raw["env_retry_count"] == 2)

    ops, once = fake([("raise", "pm clear 실패 rc=1 " + env), ("ok", "TotalTime: 900")])
    v = measure_with_retry(once, ops, wait_s=0)
    case("retry_env_exception_then_ok", v == 900 and ops.last_raw["env_retry_count"] == 1)

    ops, once = fake([("raise", "실행 activity 를 찾지 못함: x")])
    try:
        measure_with_retry(once, ops, wait_s=0)
        raised = False
    except RuntimeError:
        raised = True
    case("no_retry_app_exception", raised)

    class ROps:
        def __init__(self, answers, installed=True):
            self.answers, self.inst, self.asked = list(answers), installed, 0

        def resolve_activity(self, pkg):
            self.asked += 1
            return self.answers.pop(0) if self.answers else None

        def installed(self, pkg):
            return self.inst

    res, ro = {}, ROps(["a/.Main", "b/.Main"])
    comps = resolve_activities(ro, ["a", "b"], res, wait_s=0)
    case("resolve_once_per_version", comps == {"a": "a/.Main", "b": "b/.Main"} and ro.asked == 2
         and res["activity_resolve"]["a"] == {"component": "a/.Main", "retries": 0, "installed_checks": 0})
    res, ro = {}, ROps([None, "a/.Main"])
    resolve_activities(ro, ["a"], res, wait_s=0)
    case("resolve_empty_installed_retry_ok", ro.components["a"] == "a/.Main" and res["activity_resolve"]["a"]["retries"] == 1
         and res["activity_resolve"]["a"]["installed_checks"] == 1)
    for name, ro, want in (("resolve_not_installed_no_retry", ROps([None, "a/.Main"], installed=False), 0),
                           ("resolve_empty_cap_2", ROps([None] * 5), 2)):
        res = {}
        try:
            resolve_activities(ro, ["a"], res, wait_s=0)
            raised = False
        except RuntimeError as e:
            raised = "실행 activity 를 찾지 못함" in str(e)
        case(name, raised and res["activity_resolve"]["a"]["retries"] == want and "error" in res["activity_resolve"]["a"]
             and ro.asked == want + 1)
