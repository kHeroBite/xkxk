# perf_fold5_budget.py 자체 시험 — adb·빌드 없이 가짜 기기로 상태 전환(이름 형식·숫자만 형식)·판정·원복·부재 처리를 1초 안에 확인한다
"""
사용: python3 -B perf_fold5_budget_selftest.py   (또는 perf_fold5_budget.py --self-test)
종료 코드: 0=전부 통과 1=실패 사례 있음. 네트워크·adb·기기 호출 없음.
D-97: Fold5(Android 16)는 print-state 가 숫자 한 글자("3")만 낸다 — number_only 가짜 기기로 그 형식을 재현한다.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perf_fold5_budget as M  # noqa: E402

L = M.L


def self_test():
    results = []

    def case(name, cond):
        results.append(bool(cond))
        print("SELFTEST %s %s" % ("PASS" if cond else "FAIL", name))

    class A:
        runs, rel_runs, base_commit, target_apk, build_conf, skip_rel, pm_clear, exit_after = 5, 5, "25c31b6", None, "Release", False, True, 0
        out = os.path.join(tempfile.gettempdir(), "pf5_selftest.json")

    states = "DeviceState{identifier=0, name='CLOSED', app_accessible=true}\nDeviceState{identifier=1, name='HALF_OPENED'}\nDeviceState{identifier=2, name='OPENED'}"

    class Fake(L.HostOps):
        settle_s = state_settle_s = 0

        def __init__(self, times, cover_ok=True, reset_ok=True, device=True, boom=False, number_only=False):
            super().__init__(A())
            self.times, self.cover_ok, self.reset_ok, self.dev, self.boom = list(times), cover_ok, reset_ok, device, boom
            self.number_only, self.cur, self.calls = number_only, "2", []

        def adb(self, *args, timeout=120):
            c = " ".join(args)
            self.calls.append(c)
            if "device_state state" in c:  # reset 은 물리 상태(펼침 2)로, 전면 0 은 cover_ok 일 때만 바뀐다
                arg = c.split()[-1]
                self.cur = "2" if arg == "reset" and self.reset_ok else arg if arg == "2" or arg == "0" and self.cover_ok else self.cur
                return 0, ""
            if "am start -W" in c:
                if self.boom:
                    raise KeyError("가짜 도구 오류")
                t = self.times.pop(0) if self.times else None
                return 0, "Status: ok\nLaunchState: COLD\n" + ("TotalTime: %d\n" % t if t is not None else "") + "Complete"
            cur = self.cur + "\n" if self.number_only else "DeviceState{identifier=%s, name='%s'}" % (self.cur, {"0": "CLOSED", "2": "OPENED"}[self.cur])
            table = (("get-state", "device" if self.dev else "error"), ("print-states", states), ("print-state", cur),
                     ("pm list packages", "package:" + L.CUR_PKG), ("resolve-activity", L.CUR_PKG + "/.Main"), ("pm clear", "Success"),
                     ("logcat", "I/ActivityTaskManager( 1): Displayed %s/.Main: +1s50ms" % L.CUR_PKG), ("date", "12-02 10:00:00.000"))
            return next(((0, v) for k, v in table if k in c), (0, "Physical size: 904x2316"))

    def rel_ok(delta, n=5, rc=0):
        def runner(a, path):
            M.write(path, {"status": "PASS" if rc == 0 else "FAIL", "n_base": n, "n_target": n, "base_commit": "25c31b6",
                           "metrics": {M.METRIC: {"delta_pct": delta, "base_median_ms": 1000, "target_median_ms": 1000 * (1 + delta / 100)}}})
            return rc, ["perf_alt_hosts.py", "--host", "fold5", "--runs", "5"]
        return runner

    case("parse_states", M.parse_states(states)[0] == ("0", "CLOSED") and len(M.parse_states(states)) == 3)
    case("parse_state_id 이름 형식", M.parse_state_id("DeviceState{identifier=2, name='OPENED'}") == "2")
    case("parse_state_id 숫자만(Android 16)", M.parse_state_id("3") == "3" and M.parse_state_id(" 0\r\n") == "0")
    case("parse_state_id 못 읽음 None", M.parse_state_id("") is None and M.parse_state_id(None) is None and M.parse_state_id("abc 3") is None)
    case("parse_displayed +1s50ms=1050", M.parse_displayed("Displayed %s/.M: +1s50ms" % L.CUR_PKG, L.CUR_PKG) == 1050)
    case("parse_displayed 820ms·없음", M.parse_displayed("Displayed %s/.M: +820ms" % L.CUR_PKG, L.CUR_PKG) == 820
         and M.parse_displayed("x", L.CUR_PKG) is None)
    a16 = "I/ActivityTaskManager( 1): Displayed %s/crc64.MainActivity for user 0: +694ms" % L.CUR_PKG
    case("parse_displayed Android 16 'for user 0' +694ms(D-99)", M.parse_displayed(a16, L.CUR_PKG) == 694)
    case("parse_displayed 'for user 10' +1s234ms(D-99)",
         M.parse_displayed("Displayed %s/.MainActivity for user 10: +1s234ms" % L.CUR_PKG, L.CUR_PKG) == 1234)
    case("parse_displayed 여러 줄 → 마지막 줄·다른 패키지 무시",
         M.parse_displayed("Displayed other.pkg/.A for user 0: +5ms\n%s\nDisplayed %s/.M: +2s5ms" % (a16, L.CUR_PKG), L.CUR_PKG) == 2005
         and M.parse_displayed("Displayed other.pkg/.A for user 0: +5ms", L.CUR_PKG) is None)
    r = M.measure(A(), f := Fake([900] * 10), rel_ok(4.0))
    case("정상 → PASS·A8 키", r["status"] == "PASS" and r["open"]["runs"] == 5 and r["cover"]["median_ms"] == 900
         and r["relative"]["delta_pct"] == 4.0 and r["folded_physically"] is False and r["device"] == "R3CW70202FP")
    case("원복 확인·접지 않음", r["device_state"]["restore_ok"] and f.cur == "2" and any(c.endswith("state reset") for c in f.calls))
    case("pm clear 는 시험대만", all(c.endswith(L.CUR_PKG) for c in f.calls if "pm clear" in c) and any("pm clear" in c for c in f.calls))
    case("conditions·원본 표본", r["conditions"]["pc_away_required"] is False and len(r["conditions"]["load1"]) == 10
         and r["open"]["samples"][0]["am_start"]["TotalTime"] == 900 and r["open"]["samples"][0]["displayed_ms"] == 1050)
    r = M.measure(A(), f := Fake([900] * 10, number_only=True), rel_ok(4.0))
    ds = r["device_state"]
    case("숫자만 출력 → 표로 이름 찾아 PASS(D-97)", r["status"] == "PASS" and r["open"]["runs"] == 5 and r["cover"]["runs"] == 5
         and ds["initial"]["id"] == "2" and ds["initial"]["name"] == "OPENED" and ds["initial"]["format"] == "number"
         and r["cover"]["switch"]["after"]["name"] == "CLOSED" and ds["restore_ok"] and f.cur == "2")
    case("숫자만 출력 · print-states 1회만 읽음", sum(1 for c in f.calls if c.endswith("print-states")) == 1)
    r = M.measure(A(), Fake([900] * 5, cover_ok=False, number_only=True), rel_ok(1.0))
    case("숫자만 · 전면 전환 실패 → cover FAIL·원복", r["status"] == "FAIL" and "전환 확인 실패" in r["cover"]["reason"]
         and r["device_state"]["restore_ok"] and r["open"]["pass"])
    for name, times, kw, rel, want in (
            ("중앙값 2000 = 한도·상대 +5.0 → PASS", [1000, 1500, 2000, 2000, 2000] * 2, {}, rel_ok(5.0), "PASS"),
            ("중앙값 2001 → FAIL", [2001] * 10, {}, rel_ok(1.0), "FAIL"), ("상대 +5.01% → FAIL", [900] * 10, {}, rel_ok(5.01), "FAIL"),
            ("상대 표본 4 → FAIL", [900] * 10, {}, rel_ok(1.0, n=4), "FAIL"), ("상대 rc=1 → FAIL", [900] * 10, {}, rel_ok(1.0, rc=1), "FAIL"),
            ("TotalTime 누락 1회(표본 4) → FAIL", [900, 900, None, 900, 900] + [900] * 5, {}, rel_ok(1.0), "FAIL"),
            ("기기 없음 → WAIT(rc 3)", [], {"device": False}, rel_ok(1.0), "WAIT")):
        case(name, M.measure(A(), Fake(times, **kw), rel)["status"] == want)
    r = M.measure(A(), Fake([900] * 5, cover_ok=False), rel_ok(1.0))
    case("전면 전환 실패 → cover FAIL·사유·원복", r["status"] == "FAIL" and "전환 확인 실패" in r["cover"]["reason"]
         and r["device_state"]["restore_ok"] and r["open"]["pass"])
    f, called = Fake([900] * 10, reset_ok=False), []
    r = M.measure(A(), f, lambda a, p: called.append(1) or (0, []))
    case("원복 실패 → ERROR·상대 생략·reset 2회", r["status"] == "ERROR" and not called and len(r["device_state"]["reset"]) == 2)
    r = M.measure(A(), f := Fake([], boom=True), rel_ok(1.0))
    case("도구 오류 → ERROR 이지만 finally 원복", r["status"] == "ERROR" and r["device_state"]["restore_ok"] and f.cur == "2")
    _ = os.path.exists(A.out[:-5] + ".rel.json") and os.remove(A.out[:-5] + ".rel.json")
    print("SELFTEST %d/%d" % (sum(results), len(results)))
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(self_test())
