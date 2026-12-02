# 메뉴를 열고 닫은 뒤(아이콘 부착·분리) 테마를 바꿔 다시 연 팝업 그림이, 처음부터 그 테마로 연 그림과 같은지 화소로 비교하는 웹 회귀 시험(B20 D-109, H1 류 캐시 변경의 옛 브러시 잔존 검출)
"""사용
  python3 -B menu_theme_reopen.py --bundle <진단판 wwwroot> --out <결과.json> [--port 5833] [--menu shell.mnuWindow] [--cases contrast,dark,light]
  python3 -B menu_theme_reopen.py --self-test        (앱 없음 — 비교·팝업 영역 찾기)
헤드리스 Chromium(ui28_web.Web, 임시 프로필)만 쓴다. 포트 5180·5220·5242·5791 은 거부한다(rc 4).
경우마다 두 번 띄운다.
  warm: 기동 → 메뉴 열고 닫기 2회 → settings.set → 다시 열어 팝업 호스트(OverlayPopupHost) 영역 캡처
  cold: 새 브라우저 기동 → settings.set → 처음 열어 캡처
판정은 두 그림의 다른 화소 수(채널 차 > 8)가 0이면 PASS 다. 메뉴는 Esc(CDP 키 입력, OS 실입력 아님)로 닫는다.
그림은 --out 과 같은 이름 접두로 <경우>_<warm|cold>.png 를 남긴다. 기준판(변경 전)에도 같이 돌려 시험 자체의 흔들림이 없는지 본다.
rc: 0=전부 PASS 1=FAIL 2=실행 오류 4=포트 거부
"""
import argparse
import io
import json
import os
import socketserver
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(UI, "test", "common"))
sys.path.insert(0, HERE)
REJECT = (5180, 5220, 5242, 5791)
CASES = {"contrast": {"themeId": "pd-contrast"}, "dark": {"theme": "Dark"}, "light": {"theme": "Light"}}


def host_box(tree):
    """tree.get(named=false) 결과에서 첫 OverlayPopupHost 의 bounds(x·y·w·h, DIP). 없으면 None."""
    found = []

    def walk(n):
        if n.get("type") == "OverlayPopupHost":
            found.append(n.get("bounds"))
        for c in n.get("children") or []:
            walk(c)
    for t in tree:
        walk(t)
    return found[0] if found else None


def diff(a, b):
    """PNG 바이트 두 개의 다른 화소 수. 크기가 다르면 diff_px=None."""
    from PIL import Image, ImageChops
    ia, ib = Image.open(io.BytesIO(a)).convert("RGBA"), Image.open(io.BytesIO(b)).convert("RGBA")
    if ia.size != ib.size:
        return {"size_a": list(ia.size), "size_b": list(ib.size), "diff_px": None}
    d = ImageChops.difference(ia, ib).convert("L")
    data = d.get_flattened_data() if hasattr(d, "get_flattened_data") else d.getdata()
    return {"size": list(ia.size), "diff_px": sum(1 for v in data if v > 8)}


def shot(w, menu, settle_ms=400):
    r = w.call("menu.open", id=menu, close=False, timeoutMs=1000)
    w.page.wait_for_timeout(settle_ms)
    t = w.call("tree.get", window=0, named=False, depth=400).get("result") or {}
    b = host_box(t.get("tree") or [])
    png = None
    if isinstance(b, dict):
        png = w.page.screenshot(clip={"x": b.get("x", 0), "y": b.get("y", 0), "width": max(1, b.get("w", 1)), "height": max(1, b.get("h", 1))})
    w.page.keyboard.press("Escape")
    w.page.wait_for_timeout(300)
    return png, b, r.get("ok"), t.get("truncated")


def open_web(Web, a):
    socketserver.TCPServer.allow_reuse_address = True  # 이 프로세스만 — 직전 경우의 TIME_WAIT 로 bind 가 실패하지 않게
    err = None
    for _ in range(40):
        try:
            return Web(os.path.abspath(a.bundle), a.port, os.path.join(os.path.dirname(a.out), "shots"))
        except OSError as e:
            err = e
            time.sleep(2)
    raise RuntimeError("포트 %d 사용 불가: %s" % (a.port, err))


def run_case(p, Web, a, setting, warm):
    w = open_web(Web, a)
    try:
        w.open(p)
        if warm:
            for _ in range(2):
                w.call("menu.open", id=a.menu, close=True, timeoutMs=1000)
        s = w.call("settings.set", **setting)
        w.page.wait_for_timeout(800)
        png, box, ok, trunc = shot(w, a.menu)
        return png, {"set_ok": s.get("ok"), "set_err": s.get("error"), "open_ok": ok, "box": box, "truncated": trunc,
                     "pageerror": len([e for e in w.errors if e.startswith("pageerror:")])}
    finally:
        w.close()
        w.httpd.server_close()  # 같은 프로세스에서 다음 경우가 같은 포트를 쓰므로 듣기 소켓까지 닫는다(Web.close 는 shutdown 만)


def execute(a):
    import _paths
    _paths.add()
    from playwright.sync_api import sync_playwright
    from ui28_web import Web
    res, allpass, stem = {"bundle": a.bundle, "menu": a.menu, "cases": {}}, True, os.path.splitext(a.out)[0]
    with sync_playwright() as p:
        for name in a.case_list:
            pw, mw = run_case(p, Web, a, CASES[name], True)
            pc, mc = run_case(p, Web, a, CASES[name], False)
            for tag, png in (("warm", pw), ("cold", pc)):
                if png:
                    with open("%s_%s_%s.png" % (stem, name, tag), "wb") as f:
                        f.write(png)
            d = diff(pw, pc) if pw and pc else {"diff_px": None}
            ok = d.get("diff_px") == 0 and mw["set_ok"] and mc["set_ok"]
            allpass = allpass and bool(ok)
            res["cases"][name] = {"warm": mw, "cold": mc, "diff": d, "pass": bool(ok)}
            print(name, "PASS" if ok else "FAIL", json.dumps(d, ensure_ascii=False), flush=True)
    res["pass"] = allpass
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0 if allpass else 1


def self_test():
    from PIL import Image
    cases = []

    def png(c, size=(4, 4)):
        b = io.BytesIO()
        Image.new("RGBA", size, c).save(b, "PNG")
        return b.getvalue()
    cases.append(("diff_same", diff(png((0, 0, 0, 255)), png((0, 0, 0, 255)))["diff_px"] == 0))
    cases.append(("diff_changed", diff(png((0, 0, 0, 255)), png((255, 0, 0, 255)))["diff_px"] == 16))
    cases.append(("diff_threshold", diff(png((10, 10, 10, 255)), png((14, 14, 14, 255)))["diff_px"] == 0))
    cases.append(("diff_size", diff(png((0, 0, 0, 255)), png((0, 0, 0, 255), (5, 4)))["diff_px"] is None))
    tree = [{"type": "Window", "children": [{"type": "Border"}, {"type": "OverlayPopupHost", "bounds": {"x": 1, "y": 2, "w": 3, "h": 4}}]}]
    cases.append(("host_box_found", host_box(tree) == {"x": 1, "y": 2, "w": 3, "h": 4}))
    cases.append(("host_box_none", host_box([{"type": "Window"}]) is None))
    cases.append(("reject_ports", all(p in REJECT for p in (5180, 5220, 5242, 5791))))
    for name, ok in cases:
        print("SELFTEST %s %s" % ("PASS" if ok else "FAIL", name))
    return 0 if all(ok for _, ok in cases) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bundle")
    ap.add_argument("--port", type=int, default=5833)
    ap.add_argument("--out")
    ap.add_argument("--menu", default="shell.mnuWindow")
    ap.add_argument("--cases", default="contrast,dark,light")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not a.bundle or not a.out:
        ap.error("--bundle 과 --out 이 필요하다")
    if a.port in REJECT:
        print("포트 거부 %d" % a.port)
        return 4
    a.case_list = [c for c in a.cases.split(",") if c]
    bad = [c for c in a.case_list if c not in CASES]
    if bad:
        ap.error("모르는 경우: %s (가능: %s)" % (",".join(bad), ",".join(CASES)))
    a.out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    try:
        return execute(a)
    except Exception as e:  # noqa: BLE001
        print("실행 오류: %r" % (e,))
        return 2


if __name__ == "__main__":
    sys.exit(main())
