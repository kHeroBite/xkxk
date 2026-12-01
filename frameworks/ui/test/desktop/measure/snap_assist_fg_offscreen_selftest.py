# snap_assist_fg --self-test 본체 — 가짜 rig·원격으로 offscreen 모드의 실입력 0·화면 밖 좌표 판정·복귀 플래그 무시를 확인한다(앱·PowerShell 미사용)
import json
import os
import shutil
import sys
import tempfile
import time
from types import SimpleNamespace

import retest_real_input as rr
import snap_assist_fg_offscreen as off
import user_away_guard as away

MONS = [{"device": "DISPLAY1", "bounds": {"l": 0, "t": 0, "r": 1920, "b": 1080}, "work": {"l": 0, "t": 0, "r": 1920, "b": 1040}},
        {"device": "DISPLAY2", "bounds": {"l": -1920, "t": -200, "r": 0, "b": 880}, "work": {"l": -1920, "t": -200, "r": 0, "b": 840}}]
OUT_RECT = {"l": 4000, "t": 100, "r": 5400, "b": 1000}  # 가상 화면(-1920..1920) 오른쪽 바깥


class FakeRemote:
    def __init__(self):
        self.focus, self.active, self.log, self.docs = 0, False, [], {}

    def call(self, cmd, **kw):
        self.log.append((cmd, kw))
        if cmd == "docs.list":
            return [{"id": "d%d" % i} for i in range(4)]
        if cmd == "snapflyout.hover":
            return {"state": {"open": True}}
        if cmd == "ui.pointerDrag":  # x·y 를 아는 빌드는 누른 점을 돌려준다. old_build 는 옛 빌드(x·y 무시·point 없음)
            self.active = True
            return {"handled": {"pressed": True}} if FakeRig.old_build else {"handled": {"pressed": True}, "point": {"x": kw.get("x"), "y": kw.get("y")}}
        if cmd == "snapflyout.pick":
            self.active = True
            return {"done": True, "state": {}}
        if cmd == "snapassist.state":
            return {"isActive": self.active, "state": "candidates=3 focus=%d" % self.focus}
        if cmd == "tour.key":
            self.focus = (self.focus + (-1 if kw.get("shift") else 1)) % 3
            return {"handled": True}
        if cmd == "snapassist.cancel":
            self.active = False
        if cmd == "placement.markPlaced":
            self.docs[kw["doc"]] = {"x": kw["x"], "y": kw["y"], "w": kw["w"], "h": kw["h"]}
        if cmd == "placement.state":
            return {"area": {"x": OUT_RECT["l"] + 10, "y": OUT_RECT["t"] + 40, "w": 1200, "h": 800, "dipW": 1200, "dipH": 800},
                    "docs": [{"id": k, "bounds": dict(b), "grab": {"left": 60, "rightInset": 310, "titleBottom": 33}} for k, b in self.docs.items()]}
        if cmd == "snapcell.lastdrag":
            return {"lastDrag": "moves=%d" % len(self.log), "lastOutcome": "snap" if self.active else "none"}
        if cmd == "ui.find":
            b = self.docs.get(kw.get("doc"))
            if kw.get("id") in off.DRAG_TARGETS and b:  # 창 DIP = MDI 영역 왼쪽(10) + 문서 x, 제목줄 높이 30
                return {"bounds": {"x": 10 + b["x"], "y": 40 + b["y"], "w": b["w"], "h": 30}}
            return {"effectivelyVisible": True}
        return {}


class FakeRig(off.OffscreenRig):
    rect = OUT_RECT
    rigs = []

    def __init__(self, args, work):
        off.OffscreenRig.__init__(self, args, work, monitors=MONS)

    def start(self, extra=(), reuse=False):
        self.r, self.pid, self.main = FakeRemote(), 1234, 77
        FakeRig.last = self
        FakeRig.rigs.append(self)

    def windows(self):
        r = self.rect
        return [{"hwnd": 77, "rect": r, "client": {"l": r["l"], "t": r["t"]}, "dpi": 96}]

    take_fg = False  # True 면 끌기 뒤 시험 앱이 전경이 된 것처럼 답한다
    old_build = False  # True 면 ui.pointerDrag 가 point 를 돌려주지 않는다(x·y 이전 빌드)

    def foreground(self):
        if FakeRig.take_fg and any(c == "ui.pointerDrag" for c, _ in self.r.log):
            return {"hwnd": 77, "pid": 1234}
        return {"hwnd": 500, "pid": 999}  # 사용자 창(시험 앱 아님) — 전경 그대로

    def stop(self):
        self.pid = None


def main(ctx_cls, real_main):
    fails, notes = [], []

    def expect(name, ok, info=""):
        (notes if ok else fails).append("%s %s %s" % ("PASS" if ok else "FAIL", name, info))

    calls = {"returned": 0, "check": 0, "ps": 0}

    def returned():
        calls["returned"] += 1
        return True  # 복귀 플래그가 있는 상황

    def check():
        calls["check"] += 1
        raise away.UserReturned("flag")

    def ps(*a, **k):
        calls["ps"] += 1
        raise AssertionError("실입력 스크립트 실행 시도")

    saved = (away.user_returned, away.check, rr.run_ps_file, time.sleep)
    away.user_returned, away.check, rr.run_ps_file, time.sleep = returned, check, ps, lambda s: None
    tmp = tempfile.mkdtemp(prefix="safg_selftest_")
    try:
        # 1) offscreen 은 복귀 플래그가 있어도 거부하지 않고, F1·H16 을 L0 명령만으로 돌려 실입력 0 이다
        a = SimpleNamespace(run_dir="x", work=os.path.join(tmp, "ok"), items="F1,H16", runs=2, monitor="DISPLAY3", user_pid=None)
        rc = off.run(a, ctx_cls, rig_cls=FakeRig, resolve=lambda args: True, virtual_screen=lambda: (-1920, -200, 3840, 1280))
        res = json.load(open(os.path.join(a.work, "snap_assist_fg.json"), encoding="utf-8"))
        expect("offscreen rc=0", rc == 0, "rc=%s items=%s" % (rc, {k: v["status"] for k, v in res["items"].items()}))
        expect("real_input_calls=0", res["real_input_calls"] == 0 and calls["ps"] == 0, "json=%s ps=%s" % (res["real_input_calls"], calls["ps"]))
        expect("flag 있어도 offscreen 거부 안 함(user_returned·check 미호출)", calls["returned"] == 0 and calls["check"] == 0, str(calls))
        f1_keys = [kw.get("shift") for c, kw in FakeRig.rigs[0].r.log if c == "tour.key"]
        expect("F1 tour.key 4회(shift 는 뒤 2회만)", f1_keys == [None, None, True, True], str(f1_keys))
        log = FakeRig.last.r.log
        keys = [kw.get("shift") for c, kw in log if c == "tour.key"]
        h16_drags = [kw for c, kw in log if c == "ui.pointerDrag"]
        expect("H16 ui.pointerDrag 2회·왼쪽(dx<0)", len(h16_drags) == 2 and all(d["dx"] < 0 for d in h16_drags), str(h16_drags[:1]))
        # 420 폭 창(x=60, grab 영역 120..170)의 30% = 135(MDI 영역 DIP). PART_Header 는 창 DIP (70,100) 420x30 → 대상 좌표 x=10+135-70=75, y=40+76-100=16
        # 누른 점(창 DIP 145,116) → 끝점(10+4, 40+400): dx=-131, dy=324
        d0 = h16_drags[0] if h16_drags else {}
        expect("H16 x·y = grab 30% 지점(PART_Header 좌표 75,16)", d0.get("id") == "PART_Header" and d0.get("x") == 75.0 and d0.get("y") == 16.0, str(d0))
        expect("H16 끝점 = 영역 안쪽 4 DIP", d0.get("dx") == round(10 + off.EDGE_DIP - (70 + 75), 1) and d0.get("dy") == round(40 + 400 - (100 + 16), 1), str(d0))
        widths = sorted({kw.get("w") for c, kw in log if c == "placement.markPlaced"})
        expect("H16 창 폭 그대로(markPlaced 는 open_mdi 420 폭뿐)", widths == [420], str(widths))
        rows = res["items"]["H16"]["detail"]["rows"]
        expect("H16 회차 전후 기록(lastDrag·lastOutcome·doc_bounds·main_rect)", all(r["before"]["lastOutcome"] == "none" and r["after"]["lastOutcome"] == "snap"
               and r["after"]["doc_bounds"] and r["before"]["main_rect"] for r in rows), str(rows[0].get("after")))
        expect("H16 window_resized_for_grab=false·point_honored·전경 전후 기록(변화 0)", res["items"]["H16"]["detail"]["window_resized_for_grab"] is False
               and all(r["window_resized_for_grab"] is False and r["point_honored"] and r["foreground_before"] == r["foreground_after"] and r["foreground_changed"] is False for r in rows)
               and res["items"]["F1"]["detail"].get("foreground_changed") is False, str({k: rows[0].get(k) for k in ("foreground_before", "foreground_after", "foreground_changed")}))
        area = {"dipW": 1200}
        expect("grab 점: 420폭(x=60) → 120..170 의 30% = 135", off.grab_point(area, {"bounds": {"x": 60, "y": 60, "w": 420}, "grab": {"left": 60, "rightInset": 310, "titleBottom": 33}}) == (135.0, 76.0, 120, 170))
        expect("grab 점: 구간 4 DIP 미만(360폭) → None", off.grab_point(area, {"bounds": {"x": 60, "y": 60, "w": 360}, "grab": {"left": 60, "rightInset": 310}}) is None)
        f1 = res["items"]["F1"]["detail"]
        expect("F1 tour.key Tab,Tab,Shift+Tab,Shift+Tab", [k["key"] for k in f1.get("keys", [])] == ["Tab", "Tab", "Shift+Tab", "Shift+Tab"], str(f1.get("keys")))
        expect("H16 마지막 rig 에 tour.key 없음", keys == [], str(keys))
        chk = res["offscreen_check"]
        num4 = lambda v: isinstance(v, list) and len(v) == 4 and all(isinstance(x, (int, float)) for x in v)  # noqa: E731
        expect("화면 밖 판정 기록 A27 형식(window_rect·virtual_screen=[x,y,w,h] 숫자, intersection_area=0)",
               chk["intersection_area"] == 0 and num4(chk["window_rect"]) and num4(chk["virtual_screen"]) and chk["window_rect"] == [4000, 100, 1400, 900], str(chk))
        # 2-0) 창 ↔ VirtualScreen 교집합 면적 — 겹침·맞닿음(0)·완전히 밖(0)
        vs = off.vs_rect((-1920, -200, 3840, 1280))
        expect("VS 겹침 면적 = 100x50", off.overlap({"l": 1820, "t": 0, "r": 2020, "b": 50}, vs) == 100 * 50)
        expect("VS 맞닿음 면적 = 0", off.overlap({"l": 1920, "t": 0, "r": 2500, "b": 500}, vs) == 0)
        expect("VS 완전히 밖 면적 = 0", off.overlap(OUT_RECT, vs) == 0)
        # 2) 화면 밖 좌표 판정 — 맞닿음 0, 음수 영역 보조 모니터와 겹침 > 0
        expect("모든 모니터 밖 = 0", off.intersection_area(OUT_RECT, MONS) == 0)
        expect("맞닿음 = 0", off.intersection_area({"l": 1920, "t": 0, "r": 2500, "b": 500}, MONS) == 0)
        expect("음수 보조 모니터 겹침 > 0", off.intersection_area({"l": -1500, "t": -100, "r": -500, "b": 300}, MONS) > 0)
        # 3) 창이 모니터와 겹치면 측정하지 않고 FAIL
        FakeRig.rect = {"l": 1800, "t": 100, "r": 3200, "b": 1000}
        b = SimpleNamespace(run_dir="x", work=os.path.join(tmp, "on"), items="H16", runs=1, monitor="DISPLAY3", user_pid=None)
        rc2 = off.run(b, ctx_cls, rig_cls=FakeRig, resolve=lambda args: True, virtual_screen=lambda: (-1920, -200, 3840, 1280))
        drags2 = [c for c, kw in FakeRig.last.r.log if c == "ui.pointerDrag"]
        expect("화면 겹침 → rc=1·끌기 0", rc2 == 1 and drags2 == [], "rc=%s drags=%d" % (rc2, len(drags2)))
        FakeRig.rect = OUT_RECT
        # 3-1) 끌기 뒤 시험 앱이 전경이 되면 그 회차에서 중단·FAIL(Mars 규칙), 실입력 계수에는 넣지 않는다
        FakeRig.take_fg = True
        t = SimpleNamespace(run_dir="x", work=os.path.join(tmp, "fg"), items="H16", runs=3, monitor="DISPLAY3", user_pid=None)
        rc4 = off.run(t, ctx_cls, rig_cls=FakeRig, resolve=lambda args: True, virtual_screen=lambda: (-1920, -200, 3840, 1280))
        FakeRig.take_fg = False
        r4 = json.load(open(os.path.join(t.work, "snap_assist_fg.json"), encoding="utf-8"))
        rows4 = r4["items"]["H16"]["detail"]["rows"]
        expect("시험 앱 전경 → 회차 중단·FAIL·real_input_calls 0", rc4 == 1 and len(rows4) == 1 and rows4[0].get("aborted") and rows4[0]["foreground_changed"]
               and r4["real_input_calls"] == 0, "rc=%s rows=%d" % (rc4, len(rows4)))
        # 3-2) 옛 빌드(ui.pointerDrag 가 x·y 를 모름 → point 없음)는 가운데를 눌렀을 수 있어 PASS 로 세지 않는다
        FakeRig.old_build = True
        o = SimpleNamespace(run_dir="x", work=os.path.join(tmp, "old"), items="H16", runs=1, monitor="DISPLAY3", user_pid=None)
        rc5 = off.run(o, ctx_cls, rig_cls=FakeRig, resolve=lambda args: True, virtual_screen=lambda: (-1920, -200, 3840, 1280))
        FakeRig.old_build = False
        r5 = json.load(open(os.path.join(o.work, "snap_assist_fg.json"), encoding="utf-8"))["items"]["H16"]["detail"]["rows"]
        expect("옛 빌드(point 없음) → H16 FAIL·point_honored=false", rc5 == 1 and r5 and r5[0]["point_honored"] is False, "rc=%s" % rc5)
        # 4) offscreen rig 의 실입력 함수는 실행하지 않고 세어 막는다
        rig = FakeRig(SimpleNamespace(monitor="DISPLAY3", user_pid=None), os.path.join(tmp, "rig"))
        refused = 0
        for fn in (lambda: rig.click(10, 10), lambda: rig.key("Tab")):
            try:
                fn()
            except rr.InputRefused:
                refused += 1
        expect("click·key 차단·계수", refused == 2 and rig.real_input_calls == 2 and calls["ps"] == 0, "count=%d" % rig.real_input_calls)
        # 5) 기존 실입력 모드는 그대로 — 복귀 플래그가 있으면 rc=5 로 거부
        argv = sys.argv
        sys.argv = ["snap_assist_fg.py", "--run-dir", "x", "--work", os.path.join(tmp, "real")]
        try:
            rc3 = real_main()
        finally:
            sys.argv = argv
        expect("실입력 모드 flag 거부 rc=5 유지", rc3 == 5, "rc=%s" % rc3)
    finally:
        away.user_returned, away.check, rr.run_ps_file, time.sleep = saved
        shutil.rmtree(tmp, ignore_errors=True)
    for line in notes + fails:
        print(line)
    print("self-test: %d PASS, %d FAIL" % (len(notes), len(fails)))
    return 1 if fails else 0
