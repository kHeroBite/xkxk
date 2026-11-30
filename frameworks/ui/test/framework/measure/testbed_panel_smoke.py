# B15 시험대 설정 패널 스모크 — --testbed-panel(웹 ?testbed-panel) 기동 뒤 메뉴→패널 열기·시나리오 적용/되돌리기·빠른 바꾸기 8종·reset 원복을 원격 명령으로 판정한다(D12·D13, AC-521·522)
"""사용:
  python3 -B test/framework/measure/testbed_panel_smoke.py --host desktop [--conf Work] [--by <슬롯 소유자>] [--ac AC-521]   (임시 --data-dir)
  python3 -B test/framework/measure/testbed_panel_smoke.py --host web --bundle <진단판 wwwroot> [--port 5839] [--ac AC-522]
  python3 -B test/framework/measure/testbed_panel_smoke.py --self-test                                                    (앱 없음 — 모의 앱으로 흐름·판정만)
흐름: registry.dump 시작본 → 메뉴 testbed.panel.menu(부모 xkxk.view) 존재 → command.run testbed.panel.open → ui.find testbed.panel.root
  → ui.select .scenarios(menus_commands)·ui.click .apply → registry.dump·scenario.dump 반영 → ui.click .reset → 시작본 원복
  → 빠른 바꾸기 8종(메뉴·명령·창·아이콘·독·테마·글꼴·문구) 각각 ui.setText/ui.select·ui.click 뒤 registry.dump/scenario.dump/status 반영
  → ui.click .reset → 레지스트리·테마·글꼴·독·연 창 원복 → status(앱 생존). AutomationId 는 a14 §8 표.
결과 logs/b15/panel_<host>.json(--out), --ac 면 logs/b15/<AC>.json(evidence 에 cmd·rc·ui.click·registry.dump 횟수).
rc: 0=PASS 1=FAIL 2=기동 실패 3=WAIT(사용자 파일 가드 rc=9) 4=금지 포트(5180·5220·5242·5791)"""
import argparse, datetime, json, os, sys, time  # noqa: E401

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
JUDGE = os.path.join(UI, "test", "framework", "judge")
LOGS = os.path.join(UI, "logs", "b15")
sys.path.insert(0, HERE)
sys.path.insert(0, JUDGE)
import customization_smoke as cs  # noqa: E402 — 호스트 기동기·예외 재사용(수정 금지, FLAG 만 바꿔 쓴다)
import scenario_expect as sx  # noqa: E402 — select 경로 문법 재사용
import scenario_judge as sj  # noqa: E402 — reg_ids·reg_diff·write_ac 재사용(수정 금지)

FLAG = "testbed-panel"  # 데스크톱 --testbed-panel, 웹 ?testbed-panel
P = "testbed.panel."
SCENARIO = "menus_commands"
IDS = {"menu": "testbed.ps.menu", "command": "testbed.ps.cmd", "window": "testbed.ps.win", "icon": "testbed.ps.icon",
       "dock": "testbed.ps.dock", "string": "testbed.panel.title"}
ICON_PATH = "M2 2 L22 2 L12 22 Z"
STRING_VALUE = "B15 panel smoke"
RETRY = {"s": 5.0, "poll": 0.5}
res = cs.res


def sel(r, path):
    """원격 응답 r 의 result 에서 select 경로 값 → (있음, 값)."""
    try:
        return sx.select(res(r), path)
    except (ValueError, TypeError):
        return (False, None)


def wait(fn):
    """화면·레지스트리 반영 지연 대비 — fn() 이 참이 될 때까지 RETRY 안에서 다시 읽는다. → 마지막 값."""
    deadline = time.time() + RETRY["s"]
    while True:
        v = fn()
        if v or time.time() >= deadline:
            return v
        time.sleep(RETRY["poll"])


def run_flow(call, log, scenario=SCENARIO):
    """판정 흐름 → (checks, counts). 앱·모의 call 공통."""
    checks, counts = [], {"ui.click": 0, "ui.setText": 0, "ui.select": 0, "registry.dump": 0, "scenario.dump": 0}

    def c(cmd, **kw):
        if cmd in counts:
            counts[cmd] += 1
        r = call(cmd, **kw)
        if cmd.startswith("ui.") and not (isinstance(r, dict) and r.get("ok")):
            log("%s %s 실패: %s" % (cmd, kw, sx.short(r)))
        return r

    def ck(name, ok, detail=""):
        checks.append({"name": name, "pass": bool(ok), "detail": str(detail)[:300]})
        log(("PASS " if ok else "FAIL ") + name)
        return bool(ok)
    reg = lambda: sj.reg_ids(c("registry.dump"))  # noqa: E731
    dump = lambda path: sel(c("scenario.dump"), path)[1]  # noqa: E731
    stat = lambda key: (res(c("status")) or {}).get(key)  # noqa: E731
    start, theme0, font0 = reg(), dump("theme.settingThemeId"), stat("baseFontSize")
    ck("registry.dump 시작본", any(start.values()), {k: len(v) for k, v in start.items()})
    ck("메뉴 testbed.panel.menu 등록(부모 xkxk.view)", sel(c("registry.dump"), "menus[id=testbed.panel.menu].parent") == (True, "xkxk.view"))
    run = res(c("command.run", id="testbed.panel.open")) or {}
    ck("command.run testbed.panel.open 실행", run.get("executed") is True, run)
    if not ck("ui.find testbed.panel.root(패널 열림)", wait(lambda: (call("ui.find", id=P + "root") or {}).get("ok"))):
        return checks, counts
    # 시나리오 적용·되돌리기
    c("ui.select", id=P + "scenarios", text=scenario)
    c("ui.click", id=P + "apply")
    ck("[시나리오] ui.click apply 뒤 registry.dump 반영", wait(lambda: reg() != start), "시작본과 같음")
    ck("[시나리오] scenario.dump applied 에 %s" % scenario, wait(lambda: scenario in (dump("applied") or [])), dump("applied"))
    c("ui.click", id=P + "reset")
    now = wait(lambda: (lambda r: r if r == start else None)(reg())) or reg()
    ck("[시나리오] ui.click reset 뒤 registry.dump = 시작본", now == start, sj.reg_diff(start, now))
    # 빠른 바꾸기 8종 — (이름, setText 목록, 클릭 버튼, 반영 확인)
    size = (font0 or 14) + 3
    quick = [
        ("메뉴", [("menu.id", IDS["menu"])], "menu.add", lambda: sel(c("registry.dump"), "menus[id=%s].parent" % IDS["menu"]) == (True, "xkxk.file")),
        ("명령", [("command.id", IDS["command"])], "command.add", lambda: sel(c("registry.dump"), "commands[id=%s].id" % IDS["command"])[0]),
        ("창", [("window.id", IDS["window"])], "window.add",
         lambda: sel(c("registry.dump"), "windows[id=%s].id" % IDS["window"])[0] and IDS["window"] in (dump("openDocs") or [])),
        ("아이콘", [("icon.key", IDS["icon"]), ("icon.path", ICON_PATH)], "icon.add", lambda: IDS["icon"] in (sel(c("registry.dump"), "icons.explicit")[1] or [])),
        ("독", [("dock.id", IDS["dock"])], "dock.add", lambda: IDS["dock"] in (dump("docks.definitions") or [])),
        ("테마", None, "theme.apply", lambda: dump("theme.settingThemeId") not in (None, theme0)),
        ("글꼴", [("font.size", str(size))], "font.apply", lambda: stat("baseFontSize") == size),
        ("문구", [("string.key", IDS["string"]), ("string.value", STRING_VALUE)], "string.apply", lambda: dump("strings.probe{%s}" % IDS["string"]) == STRING_VALUE),
    ]
    for name, texts, button, probe in quick:
        if texts is None:  # 테마 — 현재 선택 다음 항목(ID 를 추측하지 않는다)
            tf = res(c("ui.find", id=P + "theme")) or {}
            idx, cnt = tf.get("selectedIndex", -1), tf.get("itemCount", 0)
            c("ui.select", id=P + "theme", index=(max(idx, 0) + 1) % cnt if cnt > 1 else 0)
        for box, text in texts or []:
            c("ui.setText", id=P + box, text=text)
        c("ui.click", id=P + button)
        ck("[빠른 %s] ui.click %s 뒤 반영" % (name, button), wait(probe), sx.short(res(c("ui.find", id=P + "result"))))
    c("ui.click", id=P + "reset")
    now = wait(lambda: (lambda r: r if r == start else None)(reg())) or reg()
    ck("[빠른 8종] ui.click reset 뒤 registry.dump = 시작본", now == start, sj.reg_diff(start, now))
    ck("[빠른 8종] reset 뒤 테마 원복", wait(lambda: dump("theme.settingThemeId") == theme0), "%s → %s" % (theme0, dump("theme.settingThemeId")))
    ck("[빠른 8종] reset 뒤 글꼴 원복", wait(lambda: stat("baseFontSize") == font0), "%s → %s" % (font0, stat("baseFontSize")))
    ck("[빠른 8종] reset 뒤 독·연 창 원복", wait(lambda: IDS["dock"] not in (dump("docks.definitions") or []) and IDS["window"] not in (dump("openDocs") or [])))
    st = call("status")
    ck("앱 생존(status)", isinstance(st, dict) and st.get("ok"), sx.short(st))
    return checks, counts


def _fake(noop=False, leak=False, noroot=False):
    """모의 앱 — 패널 원격 조작을 레지스트리·dump·status 상태로 흉내 낸다."""
    base = {"menus": [{"id": "xkxk.file"}, {"id": "testbed.panel.menu", "parent": "xkxk.view"}], "commands": [{"id": "testbed.panel.open"}],
            "windows": [{"id": "testbed.panel"}], "icons": ["i"]}
    st = {"reg": json.loads(json.dumps(base)), "box": {}, "theme": "light", "font": 14, "docks": [], "open": [], "applied": [], "probe": {},
          "themeIdx": 0, "scn": None}
    ok = lambda r: {"ok": True, "result": r}  # noqa: E731
    snap = json.dumps(st)

    def apply(btn):
        b, r = st["box"], st["reg"]
        if btn == "apply" and st["scn"]:
            r["menus"].append({"id": "testbed.sc.menu.hello", "parent": "xkxk.file"})
            st["applied"].append(st["scn"])
        elif btn == "menu.add":
            r["menus"].append({"id": b.get("menu.id"), "parent": "xkxk.file"})
        elif btn == "command.add":
            r["commands"].append({"id": b.get("command.id")})
        elif btn == "window.add":
            r["windows"].append({"id": b.get("window.id")})
            st["open"].append(b.get("window.id"))
        elif btn == "icon.add":
            r["icons"].append(b.get("icon.key"))
        elif btn == "dock.add":
            st["docks"].append(b.get("dock.id"))
        elif btn == "theme.apply":
            st["theme"] = ["light", "dark"][st["themeIdx"]]
        elif btn == "font.apply":
            st["font"] = float(b.get("font.size"))
        elif btn == "string.apply":
            st["probe"][b.get("string.key")] = b.get("string.value")

    def call(cmd, **a):
        if cmd == "registry.dump":
            r = st["reg"]
            return ok({"menus": r["menus"], "commands": r["commands"], "windows": r["windows"], "icons": {"explicit": r["icons"]}})
        if cmd == "scenario.dump":
            return ok({"applied": st["applied"], "theme": {"settingThemeId": st["theme"]}, "docks": {"definitions": st["docks"]},
                       "openDocs": st["open"], "strings": {"probe": st["probe"]}})
        if cmd == "status":
            return ok({"pid": 1, "baseFontSize": st["font"]})
        if cmd == "command.run":
            return ok({"id": a.get("id"), "executed": True})
        if cmd == "ui.find":
            if noroot and a.get("id") == P + "root":
                return {"ok": False, "error": "없음"}
            return ok({"selectedIndex": 0, "itemCount": 2} if a.get("id") == P + "theme" else {"id": a.get("id")})
        if cmd == "ui.setText":
            st["box"][a["id"][len(P):]] = a.get("text")
            return ok({})
        if cmd == "ui.select":
            if a.get("id") == P + "theme":
                st["themeIdx"] = a.get("index")
            else:
                st["scn"] = a.get("text")
            return ok({})
        if cmd == "ui.click":
            btn = a["id"][len(P):]
            if btn == "reset":
                if not leak:
                    keep = json.loads(snap)
                    for k in ("reg", "theme", "font", "docks", "open", "probe"):
                        st[k] = keep[k]
            elif not noop:
                apply(btn)
            return ok({})
        return {"ok": False, "error": "unknown " + cmd}
    return call, st


def self_test():
    """→ (rc, 요약 줄). 모의 앱으로 정상·누락·원복 실패·패널 안 열림 판정."""
    old, RETRY["s"] = RETRY["s"], 0.0

    def flow(**kw):
        call, st = _fake(**kw)
        c, n = run_flow(call, lambda m: None)
        return all(x["pass"] for x in c), c, n
    try:
        p_ok, c_ok, n_ok = flow()
        p_noop, c_noop, _ = flow(noop=True)
        p_leak, c_leak, _ = flow(leak=True)
        p_root, c_root, _ = flow(noroot=True)
    finally:
        RETRY["s"] = old
    failed = lambda cs_, word: any(word in x["name"] and not x["pass"] for x in cs_)  # noqa: E731
    cases = [
        ("정상 모의 앱 PASS(빠른 8종·reset 원복)", p_ok and sum("[빠른" in x["name"] for x in c_ok) == 12),
        ("ui.click·registry.dump 횟수 집계", n_ok["ui.click"] == 11 and n_ok["ui.setText"] == 9 and n_ok["registry.dump"] >= 9),
        ("반영 안 되는 앱 → 시나리오·빠른 8종 FAIL", not p_noop and failed(c_noop, "[시나리오] ui.click apply") and sum(failed([x], "[빠른") for x in c_noop) >= 8),
        ("reset 이 안 되는 앱 → 원복 FAIL", not p_leak and failed(c_leak, "reset 뒤 registry.dump") and failed(c_leak, "테마 원복")),
        ("패널이 안 열리면 FAIL 후 조작 생략", not p_root and failed(c_root, "testbed.panel.root") and len(c_root) == 4),
        ("select 경로: menus[id=…].parent", sel({"ok": True, "result": {"menus": [{"id": "a", "parent": "b"}]}}, "menus[id=a].parent") == (True, "b")),
        ("select 경로: 점 든 키 probe{testbed.panel.title}", sel({"ok": True, "result": {"p": {"testbed.panel.title": "v"}}}, "p{testbed.panel.title}") == (True, "v")),
        ("금지 포트 목록 = customization_smoke.REJECT", cs.REJECT == (5180, 5220, 5242, 5791) and 5839 not in cs.REJECT),
    ]
    print("\n".join(("PASS " if o else "FAIL ") + n for n, o in cases))
    rc = 0 if all(o for _, o in cases) else 1
    line = "self-test rc=%d %d/%d" % (rc, sum(o for _, o in cases), len(cases))
    print("RESULT " + line)
    return rc, line


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", choices=["desktop", "web"])
    ap.add_argument("--bundle", help="웹 진단판 wwwroot")
    ap.add_argument("--port", type=int, default=5839)
    ap.add_argument("--conf", default="Work", help="데스크톱 run_desktop_bg.sh --conf(기본 Work 진단판)")
    ap.add_argument("--scenario", default=SCENARIO, help="패널 목록에서 고를 시나리오 이름")
    ap.add_argument("--by", default=os.environ.get("PD_SLOT_OWNER", "testbed_panel_smoke"))
    ap.add_argument("--ac", help="증거 logs/b15/<AC>.json 도 쓴다(AC-521 데스크톱·AC-522 웹)")
    ap.add_argument("--out")
    ap.add_argument("--shots", default=os.path.join(LOGS, "shots"))
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    cmd = "python3 -B test/framework/measure/testbed_panel_smoke.py " + " ".join(sys.argv[1:])
    if a.self_test:
        rc, line = self_test()
        if a.ac:
            sj.write_ac(a.ac, rc, "명령(cmd): %s | RESULT rc=%d | %s" % (cmd, rc, line), "PASS" if rc == 0 else "FAIL")
        return rc
    if not a.host or (a.host == "web" and not a.bundle):
        ap.error("--host 필요(web 은 --bundle) — 앱 없이 돌릴 때는 --self-test")
    if a.port in cs.REJECT:
        print("RESULT rc=4 금지 포트 %d" % a.port)
        return 4
    out = a.out or os.path.join(LOGS, "panel_%s.json" % a.host)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    lines = []
    log = lambda m: (lines.append(m), print(m, flush=True))  # noqa: E731
    report = {"id": a.ac or "testbed_panel_smoke", "host": a.host, "at": datetime.datetime.now().isoformat(timespec="seconds"), "checks": [], "result": "FAIL"}
    rc, counts = 1, {}
    cs.FLAG = FLAG  # 기동기는 모듈 전역 FLAG 로 인자를 넘긴다(데스크톱 --testbed-panel, 웹 ?fresh&testbed-panel)
    try:
        with {"web": cs.web_host, "desktop": cs.desktop_host}[a.host](a, log, True) as (call, meta):
            report["meta"] = meta
            report["checks"], counts = run_flow(call, log, a.scenario)
        rc = 0 if report["checks"] and all(c["pass"] for c in report["checks"]) else 1
        report["result"] = "PASS" if rc == 0 else "FAIL"
    except cs.Wait as e:
        report["result"], report["reason"], rc = "WAIT", str(e), 3
    except cs.Reject:
        report["reason"], rc = "금지 포트(5180·5220·5242·5791)", 4
    except Exception as e:  # 기동 실패·playwright 시간 초과 등 — 보고서를 남기고 rc=2
        report["reason"], rc = "%s: %s" % (type(e).__name__, str(e)[:300]), 2
    cks = report["checks"]
    result_line = "RESULT rc=%d host=%s port=%s pass=%d/%d ui.click=%d ui.setText=%d ui.select=%d registry.dump=%d scenario.dump=%d" % (
        rc, a.host, a.port if a.host == "web" else "remote-control.json", sum(c["pass"] for c in cks), len(cks), counts.get("ui.click", 0),
        counts.get("ui.setText", 0), counts.get("ui.select", 0), counts.get("registry.dump", 0), counts.get("scenario.dump", 0))
    report["counts"] = counts
    report["evidence"] = "명령(cmd): %s | %s | 실패: %s" % (cmd, result_line, "; ".join(c["name"] for c in cks if not c["pass"])[:600] or report.get("reason") or "없음")
    report["log"] = lines[-80:]
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print("\n".join([result_line, "result=%s out=%s" % (report["result"], out)]))
    if a.ac:
        sj.write_ac(a.ac, rc, report["evidence"], report["result"])
    return rc


if __name__ == "__main__":
    sys.exit(main())
