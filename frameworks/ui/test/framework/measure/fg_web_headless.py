#!/usr/bin/env python3
# 웹 Snap Assist 포그라운드 항목(F1 Tab·Shift+Tab 순환, H16 끌기 → 후보 카드 표시 ms)을 헤드리스 Chromium 안에서 재는 정식 도구 — 실입력 0(D-54, UTODO-0092)
"""사용: python3 -B fg_web_headless.py [--bundle <진단판 wwwroot>] [--out <결과.json>] [--port 5864] [--items F1,H16] [--runs 3]
       python3 -B fg_web_headless.py --self-test   (브라우저·앱 없이 판정 경계·금지 포트·가짜 페이지 흐름 확인)
기동: perf_menu_open_hosts.launch_web 을 그대로 쓴다 — 127.0.0.1 정적 서버 + Playwright headless Chromium(실행마다 새 임시 프로필).
  사용자 Chrome·사용자 데이터 폴더와 무관하고, 정리는 자기가 띄운 브라우저 close·자기 서버 shutdown 뿐이다.
조작: 키·포인터는 Playwright page.keyboard·page.mouse(CDP Input.dispatch*, 헤드리스 페이지 안)만 쓴다. OS 입력 API 호출은 0 이다(real_input_calls).
  MDI 준비·세션 진입은 test/web/w24_snap_assist.py 의 함수(open_mdi·enter_l0·wait_assist 등)를 읽기 전용으로 import 해 같은 절차를 쓴다.
F1: MDI 문서 4개 → snapflyout quad 0칸 진입 → Tab, Tab, Shift+Tab, Shift+Tab. 앞으로 두 칸 → 한 칸씩 되돌아 시작 칸 복귀면 PASS
  (snap_assist_fg_offscreen 과 같은 판정). 키마다 포커스가 바뀔 때까지의 ms 를 재고, 끝에 Tab 을 후보 수만큼 눌러 순환 복귀 여부를 기록한다(판정 밖).
H16: 회차마다 MDI 문서 4개 → 첫 문서 제목줄(grab 안 60 px)을 MDI 영역 왼쪽 가장자리 안쪽 4 px 까지 끌어 놓기 →
  놓은 뒤 세션 활성·후보 카드(snap.assist.card.0) 표시까지의 ms. 모든 회차에서 카드가 뜨면 PASS(시간 기준 판정 없음, 실측 ms 기록).
금지 포트 5180·5220·5242·5791 은 기동 전에 REJECT 한다.
rc: 0=PASS 1=FAIL 2=기동 실패·잘못된 인자 4=금지 포트 REJECT
결과 JSON: {tool, headless:true, real_input_calls:0, cdp_input_calls, items:[{item,result,ms,detail}], load_before/after, ...}"""
import argparse
import contextlib
import datetime
import inspect
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(UI, "test", "web"))
sys.path.insert(0, os.path.join(UI, "test", "common"))
sys.path.insert(0, HERE)
import _paths  # noqa: E402
_paths.add()
import perf_menu_open_hosts as hosts  # noqa: E402  웹 기동부 재사용
import w24_snap_assist as w24  # noqa: E402  MDI·Snap 조회 함수 재사용(읽기만)

REJECT_PORTS = hosts.REJECT_PORTS
ITEM_NAMES = ("F1", "H16")
HEAD, GRAB_X, EDGE = 16, 60, 4  # 제목줄 가운데·grab 안 x(px)·왼쪽 가장자리 안쪽(px)
DRAG_STEPS = 24
KEYS = ("Tab", "Tab", "Shift+Tab", "Shift+Tab")
INPUT = {"cdp": 0, "os": 0}  # os 는 늘리는 코드가 없다 — OS 입력 API 를 쓰지 않는다
OS_INPUT_TOKENS = ("Send" + "Input", "xdo" + "tool", "pyauto" + "gui", "pyn" + "put", "keybd" + "_event", "SetCursor" + "Pos")


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def load1():
    try:
        return [round(v, 2) for v in os.getloadavg()]
    except OSError:
        return None


def median(vals):
    v = sorted(x for x in vals if x is not None)
    return v[len(v) // 2] if v else None


def port_ok(port):
    return int(port) not in REJECT_PORTS


def parse_items(text):
    names = [n.strip().upper() for n in (text or "").split(",") if n.strip()]
    return names if names and all(n in ITEM_NAMES for n in names) else None


def os_input_api_refs(paths=None):
    """이 도구가 쓰는 모듈(본체·w24·ui28_web·기동부) 소스에 OS 입력 API 이름이 있는지 본다 — 있으면 실입력 가능성이므로 FAIL 근거."""
    import ui28_web
    hits = []
    for p in paths or [__file__, w24.__file__, ui28_web.__file__, hosts.__file__]:
        with open(p, encoding="utf-8") as f:
            src = f.read()
        hits += ["%s:%s" % (os.path.basename(p), t) for t in OS_INPUT_TOKENS if t in src]
    return hits


def launched_headless(web_cls):
    """ui28_web.Web.open 이 headless=True 로 띄우는지 소스로 확인한다(Playwright 는 실행 뒤 headless 여부를 돌려주지 않는다)."""
    try:
        return "headless=True" in inspect.getsource(web_cls.open)
    except (OSError, TypeError):
        return False


# 판정(순수 함수) ---------------------------------------------------------------
def judge_f1(n, seq):
    """seq = [(이름, focus, isActive)×5] (start 뒤 Tab, Tab, Shift+Tab, Shift+Tab)."""
    if n < 2 or len(seq) != 5 or not all(s[2] for s in seq):
        return "FAIL"
    start, t1, t2, s1, s2 = [s[1] for s in seq]
    return "PASS" if None not in (start, t1, t2) and t1 != start and s1 != t2 and s1 == t1 and s2 == start else "FAIL"


def judge_h16(rows, runs):
    vals = [r.get("ret_to_card_ms") for r in rows if r.get("ret_to_card_ms") is not None]
    return "PASS" if runs >= 1 and len(vals) >= runs else "FAIL"


def overall(report):
    ok = report.get("headless") is True and report.get("real_input_calls") == 0 and not report.get("os_input_api_refs")
    return "PASS" if ok and report.get("items") and all(i.get("result") == "PASS" for i in report["items"]) else "FAIL"


# 페이지 조작 --------------------------------------------------------------------
def press(w, name):
    INPUT["cdp"] += 1
    w.page.keyboard.press(name)


def poll(w, pred, tries=40, gap=0.02):
    """pred(state) 가 참이 될 때까지 snapassist.state 를 읽는다 → (state, 경과 ms 또는 None)."""
    t0 = time.perf_counter()
    s = {}
    for _ in range(tries):
        s = w24.assist(w)
        if pred(s):
            return s, round((time.perf_counter() - t0) * 1000)
        time.sleep(gap)
    return s, None


def drag(w, start, end, steps=DRAG_STEPS):
    m = w.page.mouse
    INPUT["cdp"] += 1
    m.move(*start)
    m.down()
    for i in range(1, steps + 1):
        m.move(start[0] + (end[0] - start[0]) * i / steps, start[1] + (end[1] - start[1]) * i / steps)
        time.sleep(0.015)
    time.sleep(0.15)  # 가장자리에서 잠시 멈춤(놓기 칸 판정이 마지막 점을 보게)
    m.up()


def card_visible(w):
    for cid in ("snap.assist.card.0.thumb", "snap.assist.card.0"):
        f = w.res("ui.find", id=cid) or {}
        if f.get("bounds") and f.get("effectivelyVisible", True):
            return True
    return False


def item_f1(w, runs=None):
    ids = w24.open_mdi(w, 4)
    ent = w24.enter_l0(w, ids[0], "quad", 0)
    s0 = w24.wait_assist(w, True)
    out = {"ids": ids, "flyout": ent, "start": s0.get("state"), "via": "page.keyboard(CDP)"}
    if not s0.get("isActive") or len(ids) < 2:
        return "FAIL", None, dict(out, why="세션이 뜨지 않음")
    n = s0["parsed"].get("candidates") or 0
    seq, lat = [("start", s0["parsed"].get("focus"), True)], []
    for name in KEYS:
        before = seq[-1][1]
        press(w, name)
        s, ms = poll(w, lambda st, b=before: st.get("parsed", {}).get("focus") != b or not st.get("isActive"))
        seq.append((name, s.get("parsed", {}).get("focus"), bool(s.get("isActive"))))
        lat.append({"key": name, "ms": ms})
    wrap = []
    for _ in range(max(n, 0)):  # Tab 순환 관찰 — 후보 수만큼 Tab 을 더 누르면 시작 칸으로 돌아오는가(기록만)
        press(w, "Tab")
        time.sleep(0.1)
        wrap.append(w24.assist(w).get("parsed", {}).get("focus"))
    w.res("snapassist.cancel")
    time.sleep(0.3)
    res = judge_f1(n, seq)
    out.update(candidates=n, seq=seq, key_ms=lat, tab_cycle={"after_tabs": wrap, "returned_to_start": bool(wrap) and wrap[-1] == seq[0][1]},
               expect="Tab,Tab 으로 앞으로 두 칸 → Shift+Tab 으로 한 칸씩 되돌아 start 복귀(snap_assist_fg_offscreen 과 같은 판정)")
    return res, median([k["ms"] for k in lat]), out


def item_h16(w, runs):
    rows = []
    for i in range(runs):
        ids = w24.open_mdi(w, 4)
        r, a = w24.mdi_page(w, ids[0]), w24.area(w)
        row = {"run": i, "via": "page.mouse(CDP)"}
        if not r or not a.get("h"):
            rows.append(dict(row, why="문서 창·MDI 영역 좌표 없음", ret_to_card_ms=None))
            continue
        start, end = (r["x"] + GRAB_X, r["y"] + HEAD), (a["x"] + EDGE, a["y"] + a["h"] / 2)
        t0 = time.perf_counter()
        drag(w, start, end)
        t_ret = time.perf_counter()
        s, act_ms = poll(w, lambda st: bool(st.get("isActive")), tries=60)
        card_ms = None
        if act_ms is not None:
            for _ in range(40):
                if card_visible(w):
                    card_ms = round((time.perf_counter() - t_ret) * 1000)
                    break
                time.sleep(0.02)
        row.update(start=[round(v) for v in start], end=[round(v) for v in end], drag_total_ms=round((t_ret - t0) * 1000),
                   ret_to_active_ms=act_ms, ret_to_card_ms=card_ms, state=s.get("state"), skip=s.get("lastSkipReason"),
                   lastOutcome=(w.res("snapcell.lastdrag") or {}).get("lastOutcome"), load=load1())
        rows.append(row)
        print("  H16(headless) run%d %s" % (i, json.dumps(row, ensure_ascii=False, default=str)), flush=True)
        w.res("snapassist.cancel")
        time.sleep(0.5)
    vals = [x["ret_to_card_ms"] for x in rows if x.get("ret_to_card_ms") is not None]
    summary = {"n": len(vals), "ms": vals, "min": min(vals) if vals else None, "max": max(vals) if vals else None, "median": median(vals)}
    return judge_h16(rows, runs), summary["median"], {"rows": rows, "summary": summary, "expect": "모든 회차에서 놓은 뒤 후보 카드 표시(ms 는 기록)"}


ITEMS = {"F1": item_f1, "H16": item_h16}


@contextlib.contextmanager
def open_web(a, log):
    """기동부(launch_web)가 내준 call 은 ui28_web.Web 의 bound method 다 — page(키·포인터)가 필요해 그 객체(__self__)를 꺼낸다."""
    with hosts.launch_web(a, log) as (call, meta):
        yield (call.__self__ if call else None), meta


def run(a, log=print):
    import ui28_web
    INPUT.update(cdp=0, os=0)
    report = {"tool": "fg_web_headless", "started": now(), "bundle": a.bundle, "port": a.port, "items_req": a.items, "runs": a.runs,
              "engine": "WSL python playwright chromium headless(ui28_web.Web, 127.0.0.1 정적 서버, 임시 프로필)",
              "input_via": "Playwright page.keyboard·page.mouse(CDP Input.dispatch*) — OS 입력 아님",
              "headless": launched_headless(ui28_web.Web), "os_input_api_refs": os_input_api_refs(), "load_before": load1(), "items": []}
    with open_web(a, log) as (w, meta):
        report["launch"] = meta
        if w is None:
            report.update(result="INVALID", reason=meta.get("reason"), rc=2, real_input_calls=INPUT["os"], cdp_input_calls=INPUT["cdp"])
            return report
        try:
            report["ua"] = w.page.evaluate("navigator.userAgent")
        except Exception as e:  # noqa: BLE001
            report["ua"] = "EXC " + str(e)[:120]
        for name in a.item_list:
            try:
                res, ms, detail = ITEMS[name](w, a.runs)
            except Exception as e:  # noqa: BLE001
                res, ms, detail = "FAIL", None, {"error": str(e)[:300]}
            report["items"].append({"item": name, "result": res, "ms": ms, "detail": detail})
            log("%s %s ms=%s" % (res, name, ms))
    report.update(real_input_calls=INPUT["os"], cdp_input_calls=INPUT["cdp"], load_after=load1(), ended=now())
    report["result"] = overall(report)
    report["rc"] = 0 if report["result"] == "PASS" else 1
    return report


def write(out, report):
    if out:
        os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1, default=str)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bundle", default=_paths.path("browser.bundle_release"), help="웹 진단판 wwwroot")
    ap.add_argument("--out", default=os.path.join(UI, "logs", "fg_web_headless.json"), help="결과 JSON(커밋 대상 밖)")
    ap.add_argument("--port", type=int, default=5864, help="정적 서버 포트(5180·5220·5242·5791 은 REJECT)")
    ap.add_argument("--items", default="F1,H16")
    ap.add_argument("--runs", type=int, default=3, help="H16 회차 수")
    ap.add_argument("--self-test", action="store_true", help="브라우저·앱 없이 판정 경계·금지 포트 REJECT·가짜 페이지 흐름 확인")
    a = ap.parse_args(argv)
    if a.self_test:
        import fg_web_headless_selftest as st
        return st.run()
    if not port_ok(a.port):
        report = {"tool": "fg_web_headless", "result": "REJECT", "rc": 4, "port": a.port, "reason": "금지 포트(5180·5220·5242·5791)",
                  "headless": True, "real_input_calls": 0, "items": []}
        print("REJECT 금지 포트 %d" % a.port, flush=True)
        write(a.out, report)
        return 4
    a.item_list = parse_items(a.items)
    if a.item_list is None or a.runs < 1:
        print("잘못된 인자: --items %s(F1·H16 만) --runs %d(1 이상)" % (a.items, a.runs), flush=True)
        return 2
    a.shots = tempfile.mkdtemp(prefix="fg_web_headless_")  # Web 이 요구하는 캡처 폴더 — 캡처는 하지 않고 끝나면 지운다
    try:
        report = run(a)
    finally:
        shutil.rmtree(a.shots, ignore_errors=True)
    write(a.out, report)
    print("%s rc=%d headless=%s real_input_calls=%s out=%s" % (report["result"], report["rc"], report.get("headless"),
                                                               report.get("real_input_calls"), a.out), flush=True)
    return report["rc"]


if __name__ == "__main__":
    sys.exit(main())
