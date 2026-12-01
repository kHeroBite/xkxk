# fg_web_headless.py 자기시험 — 브라우저·앱 없이 판정 경계·금지 포트 REJECT·가짜 헤드리스 페이지로 F1 Tab 순환·H16 흐름과 결과 JSON 모양을 본다
"""사용: python3 -B fg_web_headless.py --self-test (또는 이 파일을 직접 실행). 종료 코드 0=전부 통과 1=실패."""
import contextlib
import json
import os
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fg_web_headless as fg  # noqa: E402

RESULTS = []


def expect(name, ok, detail=""):
    RESULTS.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)[:300]), flush=True)


class FakePage:
    """헤드리스 페이지 흉내 — keyboard.press·mouse.move/down/up 만 받는다(실제 입력 없음)."""

    def __init__(self, app):
        self.app = app
        self.keyboard = types.SimpleNamespace(press=app.key)
        self.mouse = types.SimpleNamespace(move=app.move, down=lambda: app.btn(True), up=lambda: app.btn(False))

    def evaluate(self, js, *a):
        return "Mozilla/5.0 HeadlessChrome/0 (가짜)"


class FakeApp:
    """pdAutomation 원격 명령 흉내. shift_ok=False 면 Shift+Tab 이 무시된다. session=False 면 세션이 안 뜬다."""

    def __init__(self, n=3, shift_ok=True, session=True, wrap=True):
        self.n, self.shift_ok, self.session, self.wrap = n, shift_ok, session, wrap
        self.docs, self.active, self.focus, self.down, self.pos = [], False, 0, False, (0, 0)
        self.page = FakePage(self)

    def state(self):
        return "active=%s scope=Mdi layout=quad cells=4 filled=[0] activeCell=1 candidates=%d focus=%d lastEnd=" % (self.active, self.n, self.focus)

    def key(self, name):
        if not self.active:
            return
        if name == "Tab":
            self.focus = (self.focus + 1) % self.n if self.wrap else min(self.focus + 1, self.n - 1)
        elif name == "Shift+Tab" and self.shift_ok:
            self.focus = (self.focus - 1) % self.n

    def move(self, x, y):
        self.pos = (x, y)

    def btn(self, down):
        if self.down and not down and self.pos[0] <= 10 + fg.EDGE + 1 and self.session:  # 영역 왼쪽 가장자리에서 놓음 → 세션
            self.active, self.focus = True, 0
        self.down = down

    def res(self, cmd, **a):
        if cmd == "docs.close":
            self.docs = []
        elif cmd == "docs.open":
            self.docs.append("Grid-%d" % (len(self.docs) + 1))
        elif cmd == "docs.list":
            return [{"id": d} for d in self.docs]
        elif cmd == "snapassist.cancel":
            self.active = False
        elif cmd == "placement.state":
            return {"area": {"x": 10, "y": 40, "w": 1200, "h": 700},
                    "docs": [{"id": d, "bounds": {"x": 200 + i * 70, "y": 150 + i * 60, "w": 300, "h": 220}} for i, d in enumerate(self.docs)]}
        elif cmd in ("snapflyout.hover", "snapflyout.state"):
            return {"state": {"open": True}} if cmd == "snapflyout.hover" else {"open": True}
        elif cmd == "snapflyout.pick":
            self.active, self.focus = self.session, 0
            return {"done": True}
        elif cmd == "snapassist.state":
            return {"isActive": self.active, "state": self.state()}
        elif cmd == "ui.find":
            return {"bounds": {"x": 1, "y": 1, "w": 10, "h": 10}, "effectivelyVisible": True} if self.active else None
        elif cmd == "snapcell.lastdrag":
            return {"lastOutcome": "drop:zone=Edge|layout=half|cell=0"}
        return {}


@contextlib.contextmanager
def no_sleep():
    """w24·본체의 time.sleep 을 없앤다(자기시험을 빨리 끝내려고). perf_counter 는 그대로."""
    fake = types.SimpleNamespace(sleep=lambda s: None, perf_counter=time.perf_counter)
    old = (fg.w24.time, fg.time)
    fg.w24.time, fg.time = fake, fake
    try:
        yield
    finally:
        fg.w24.time, fg.time = old


def fake_launcher(app):
    @contextlib.contextmanager
    def launch_web(a, log):
        yield (app.res if app else None), ({"port": a.port} if app else {"status": "INVALID", "reason": "가짜 기동 실패"})
    return launch_web


def run():
    RESULTS.clear()
    orig_launch = fg.hosts.launch_web
    tmp = tempfile.mkdtemp(prefix="fgwh_st_")
    try:
        # 1) 금지 포트 REJECT — 기동부를 부르지 않고 rc=4
        called = []
        fg.hosts.launch_web = lambda *a, **k: called.append(1)
        for p in (5180, 5220, 5242, 5791):
            out = os.path.join(tmp, "rej_%d.json" % p)
            rc = fg.main(["--port", str(p), "--out", out])
            with open(out, encoding="utf-8") as f:
                rep = json.load(f)
            expect("금지 포트 %d → REJECT rc=4" % p, rc == 4 and rep["result"] == "REJECT" and rep["real_input_calls"] == 0, (rc, rep))
        expect("금지 포트에서 기동부 호출 0", not called, called)
        expect("허용 포트 5864·5861 통과", fg.port_ok(5864) and fg.port_ok(5861) and not any(fg.port_ok(p) for p in fg.REJECT_PORTS))
        # 2) 인자 경계
        expect("items 해석 F1,H16·h16", fg.parse_items("F1,H16") == ["F1", "H16"] and fg.parse_items(" h16 ") == ["H16"])
        expect("items 거부(모르는 항목·빈 값)", fg.parse_items("F1,X") is None and fg.parse_items("") is None)
        expect("잘못된 인자 rc=2", fg.main(["--items", "Z", "--out", os.path.join(tmp, "z.json")]) == 2
               and fg.main(["--runs", "0", "--out", os.path.join(tmp, "r0.json")]) == 2)
        # 3) F1 판정 경계
        ok_seq = [("start", 0, True), ("Tab", 1, True), ("Tab", 2, True), ("Shift+Tab", 1, True), ("Shift+Tab", 0, True)]
        expect("F1 정상 순환 PASS", fg.judge_f1(3, ok_seq) == "PASS")
        expect("F1 시작 칸 복귀 안 함 FAIL", fg.judge_f1(3, ok_seq[:4] + [("Shift+Tab", 1, True)]) == "FAIL")
        expect("F1 Shift+Tab 무시 FAIL", fg.judge_f1(3, ok_seq[:3] + [("Shift+Tab", 2, True), ("Shift+Tab", 2, True)]) == "FAIL")
        expect("F1 후보 1개 FAIL", fg.judge_f1(1, ok_seq) == "FAIL")
        expect("F1 도중 세션 끝 FAIL", fg.judge_f1(3, ok_seq[:2] + [("Tab", 2, False)] + ok_seq[3:]) == "FAIL")
        expect("F1 Tab 무반응 FAIL", fg.judge_f1(3, [("start", 0, True), ("Tab", 0, True), ("Tab", 1, True), ("Shift+Tab", 0, True), ("Shift+Tab", 0, True)]) == "FAIL")
        expect("F1 회차 수 부족 FAIL", fg.judge_f1(3, ok_seq[:4]) == "FAIL")
        # 4) H16 판정 경계·중앙값
        expect("H16 전 회차 카드 PASS", fg.judge_h16([{"ret_to_card_ms": 900}, {"ret_to_card_ms": 1100}], 2) == "PASS")
        expect("H16 한 회차 카드 없음 FAIL", fg.judge_h16([{"ret_to_card_ms": 900}, {"ret_to_card_ms": None}], 2) == "FAIL")
        expect("H16 회차 0 FAIL", fg.judge_h16([], 0) == "FAIL")
        expect("중앙값(None 제외)", fg.median([3, None, 1, 2]) == 2 and fg.median([]) is None)
        # 5) 가짜 헤드리스 페이지 흐름
        with no_sleep():
            app = FakeApp()
            r, ms, d = fg.item_f1(app)
            expect("F1 가짜 페이지 Tab·Shift+Tab 순환 PASS", r == "PASS" and [s[0] for s in d["seq"]] == ["start"] + list(fg.KEYS), d.get("seq"))
            expect("F1 키별 ms 기록·Tab 순환 복귀 관찰", ms is not None and len(d["key_ms"]) == 4 and d["tab_cycle"]["returned_to_start"] is True, d)
            r2, _, d2 = fg.item_f1(FakeApp(shift_ok=False))
            expect("F1 Shift+Tab 무시 앱 FAIL", r2 == "FAIL", d2.get("seq"))
            r3, _, d3 = fg.item_f1(FakeApp(wrap=False))
            expect("F1 순환 없는 앱 — 판정 PASS·순환 복귀 false 기록", r3 == "PASS" and d3["tab_cycle"]["returned_to_start"] is False, d3["tab_cycle"])
            r4, _, d4 = fg.item_f1(FakeApp(session=False))
            expect("F1 세션 안 뜸 FAIL", r4 == "FAIL" and "why" in d4, d4)
            r5, ms5, d5 = fg.item_h16(FakeApp(), 2)
            rows = d5["rows"]
            expect("H16 가짜 끌기 → 카드 PASS·ms 기록", r5 == "PASS" and ms5 is not None and len(rows) == 2
                   and all(x["end"][0] == 10 + fg.EDGE and x["start"] == [10 + 200 + fg.GRAB_X, 40 + 150 + fg.HEAD] for x in rows), rows[:1])
            r6, _, _ = fg.item_h16(FakeApp(session=False), 2)
            expect("H16 세션 안 뜸 FAIL", r6 == "FAIL")
            # 6) 전체 실행(가짜 기동부) — 결과 JSON 모양
            fg.hosts.launch_web = fake_launcher(FakeApp())
            out = os.path.join(tmp, "full.json")
            rc = fg.main(["--out", out, "--runs", "2", "--port", "5864"])
            with open(out, encoding="utf-8") as f:
                rep = json.load(f)
            items = {i["item"]: i for i in rep["items"]}
            expect("전체 실행 rc=0·PASS", rc == 0 and rep["result"] == "PASS", (rc, rep.get("result")))
            expect("결과 headless:true·real_input_calls:0·cdp_input_calls>0", rep["headless"] is True and rep["real_input_calls"] == 0
                   and rep["cdp_input_calls"] > 0, {k: rep.get(k) for k in ("headless", "real_input_calls", "cdp_input_calls")})
            expect("결과 items F1·H16 각 {item,result,ms}", set(items) == {"F1", "H16"} and all({"item", "result", "ms"} <= set(i) for i in rep["items"]))
            fg.hosts.launch_web = fake_launcher(None)
            rc = fg.main(["--out", os.path.join(tmp, "inv.json")])
            expect("기동 실패 → rc=2(INVALID)", rc == 2)
        # 7) 실입력 경로 없음·파일 규칙
        expect("OS 입력 API 참조 0(본체·w24·ui28_web·기동부)", fg.os_input_api_refs() == [], fg.os_input_api_refs())
        expect("OS 입력 API 탐지기 진양성(가짜 소스)", (lambda p: (open(p, "w").write("x = 'Send" + "Input'\n"), fg.os_input_api_refs([p]))[1])(os.path.join(tmp, "pos.py")) != [])
        expect("ui28_web.Web 은 headless=True 로 띄운다", fg.launched_headless(__import__("ui28_web").Web) is True)
        for p in (fg.__file__, __file__):
            with open(p, encoding="utf-8") as f:
                lines = f.read().splitlines()
            first = lines[1] if lines[0].startswith("#!") else lines[0]
            expect("%s 300줄 이하·첫 줄 한국어 헤더" % os.path.basename(p), len(lines) <= 300 and first.startswith("#")
                   and any("가" <= ch <= "힣" for ch in first), len(lines))
    finally:
        fg.hosts.launch_web = orig_launch
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
    print("self-test %d/%d" % (sum(RESULTS), len(RESULTS)), flush=True)
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(run())
