# B13 사용자화 확장점 런타임 스모크 — --testbed-customize 의 토큰·글꼴·꺼진 셸 기능을 원격 진단 명령으로 읽어 판정한다(AC-202·203·204·212)
"""
사용:
  python3 -B customization_smoke.py --host web --bundle <진단판 wwwroot> [--port 5836]      (AC-202)
  python3 -B customization_smoke.py --host desktop [--conf Release]                        (AC-203)
  python3 -B customization_smoke.py --host desktop --persist                               (AC-212 — 같은 임시 --data-dir 로 3회 기동)
  python3 -B customization_smoke.py --host android [--serial R3CW70202FP]                  (AC-204 customize 실행 확인)
  python3 -B customization_smoke.py --self-test                                            (앱 없음 — 판정 로직만)
기대값은 시험대 TestbedCustomization.cs·Samples/TestbedTokens.axaml 과 같다(토큰 3키·글꼴 Noto Sans KR·셸 15/문서 17·Tour·Tray 끔).
전달 인자: 웹 URL 쿼리 `?fresh&testbed-customize`, 데스크톱 `--testbed-customize`, Android files/pdargs.txt. 읽는 원격 명령: settings.get·settings.fonts·resource.get·menu.list·tray.state·tour.start.
금지 포트 5180·5220·5242·5791. rc: 0=PASS 1=FAIL 2=기동 실패 3=WAIT(가드 rc=9·기기 미연결) 4=포트 거부
"""
import argparse, contextlib, datetime, json, os, re, shlex, subprocess, sys, tempfile, time  # noqa: E401 — 300줄 한도

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(UI, "test", "common"))
sys.path.insert(0, HERE)
REJECT = (5180, 5220, 5242, 5791)
FLAG = "testbed-customize"
TOKENS = {"PdBrushAccent": "ff00aa", "PdBrushChromeGlyphHover": "00ffaa", "PdBrushMainTitleText": "ffee00"}
FONT, SHELL_SIZE, DOC_SIZE = "Noto Sans KR", 15, 17
OFF_MENU_IDS = ("shell.mnuTray", "shell.mnuTour")  # 끈 기능(Tray·Tour)의 메뉴 행 — 있다면 숨겨져야 한다(현재 표에는 없을 수 있음)
SAVED_SIZE = 18  # --persist 에서 사용자가 저장하는 셸 글자 크기(구성 기본값 15 와 달라야 한다)
ACS = {("web", False): "AC-202", ("desktop", False): "AC-203", ("desktop", True): "AC-212", ("android", False): "AC-204"}


res = lambda r: r.get("result") if isinstance(r, dict) and r.get("ok") else None  # noqa: E731


def hex_of(v):
    """resource.get 결과 {key,found,value:#AARRGGBB}에서 색 6자리(소문자). found 가 아니거나 형식 밖이면 None."""
    val = v.get("value") if isinstance(v, dict) and v.get("found") is True else None
    m = re.fullmatch(r"#(?:[0-9a-fA-F]{2})?([0-9a-fA-F]{6})", val) if isinstance(val, str) else None
    return m.group(1).lower() if m else None


num_of = lambda v: float(v["value"]) if isinstance(v, dict) and v.get("found") is True and re.fullmatch(r"[0-9]+(\.[0-9]+)?", str(v.get("value"))) else None  # noqa: E731 — resource.get 숫자값(PdFontBase=셸 크기)
menu_ids = lambda v: set(re.findall(r'"(?:automationId|AutomationId|id)"\s*:\s*"([^"]+)"', json.dumps(v, ensure_ascii=False)))  # noqa: E731


def judge(raw, customize, persist_tag=None, host="desktop"):
    """raw={settings,shell,fonts,tokens{키:응답},menu_window,tray,tour}. customize=True 면 구성이 적용된 상태를 기대, False 면 기본(토큰·끔 없음)을 기대. 셸 크기는 앱 리소스 PdFontBase(UiSettingsApplier.ApplyShell, settings.get baseFontSize 는 문서 현재 크기). 트레이는 데스크톱 수명에서만 연결(App.cs ShellPlatform.Attach) — 웹·Android 는 declared=false 가 정상."""
    out = []
    def ck(name, ok, detail=""):
        out.append({"name": name, "pass": bool(ok), "detail": str(detail)[:300]})
    st = res(raw.get("settings")) or {}
    ck("settings.get 응답", bool(st), raw.get("settings"))
    names = json.dumps(res(raw.get("fonts")), ensure_ascii=False)
    for k, want in TOKENS.items():
        got = hex_of(res((raw.get("tokens") or {}).get(k)))
        ck("토큰 %s %s" % (k, "= #%s" % want if customize else "≠ 구성값(기본)"), (got == want) if customize else (got != want), got)
    tray, tour = res(raw.get("tray")) or {}, raw.get("tour")
    started = bool(isinstance(tour, dict) and tour.get("ok") and json.dumps(res(tour)).lower().count("true"))
    ids = menu_ids(raw.get("menu_window"))
    if customize:
        ck("글꼴 목록에 %s" % FONT, FONT in names, names[:120])
        if persist_tag is None:
            ck("셸 글자 크기(PdFontBase) 구성 기본값 %s·문서 %s" % (SHELL_SIZE, DOC_SIZE), num_of(res(raw.get("shell"))) == SHELL_SIZE and st.get("documentDefaultFontSize") == DOC_SIZE, "%s/%s" % (num_of(res(raw.get("shell"))), st.get("documentDefaultFontSize")))
        ck("꺼진 Tray: tray.state.visible=false" if host == "desktop" else "꺼진 Tray: %s 는 트레이 미연결(declared=false·visible 없음)" % host, tray.get("visible") is False if host == "desktop" else (tray.get("declared") is False and tray.get("visible") is None), tray)
        ck("꺼진 Tour: tour.start 가 시작하지 않음", not started, tour)
        ck("꺼진 기능 메뉴 행(%s) 숨김" % ",".join(OFF_MENU_IDS), not (ids & set(OFF_MENU_IDS)), sorted(ids & set(OFF_MENU_IDS)))
    else:
        ck("기본 글자 크기가 구성 기본값 %s 가 아님(구성이 새지 않음)" % SHELL_SIZE, persist_tag is not None or st.get("baseFontSize") != SHELL_SIZE, st.get("baseFontSize"))
    return out


def judge_persist(stage, raw, saved):
    """stage 1=저장 직후 2=customize 재기동(저장값이 구성 기본값을 이김) 3=customize 없이 재기동(원래 설정 복원). saved={size, tray}."""
    out = judge(raw, stage != 3, persist_tag=stage)
    st, tray = res(raw.get("settings")) or {}, res(raw.get("tray")) or {}
    def ck(name, ok, detail=""):
        out.append({"name": "[%d회] %s" % (stage, name), "pass": bool(ok), "detail": str(detail)[:300]})
    if stage in (2, 3):
        ck("저장한 글자 크기 %s 유지(구성 기본값 %s 가 덮지 않음)" % (SAVED_SIZE, SHELL_SIZE), st.get("baseFontSize") == saved["size"], st.get("baseFontSize"))
        ck("기능을 꺼도 저장한 트레이 상주값 보존(trayEnabled=%s)" % saved["tray"], tray.get("trayEnabled") == saved["tray"], tray.get("trayEnabled"))
    if stage == 3:
        ck("customize 없이 재기동 → 끈 Tray 가 다시 선언됨(declared)", tray.get("declared") is not False, tray.get("declared"))
    return out


def collect(call):
    """원격 읽기 묶음. 응답 원문 그대로 모은다."""
    return {"settings": call("settings.get"), "shell": call("resource.get", key="PdFontBase"), "fonts": call("settings.fonts"), "tokens": {k: call("resource.get", key=k) for k in TOKENS},
            "menu_window": call("menu.list", id="shell.mnuWindow"), "tray": call("tray.state"), "tour": call("tour.start", scope="main")}


def self_test():
    ok_raw = {"settings": {"ok": True, "result": {"baseFontSize": 17, "documentDefaultFontSize": 17}}, "shell": {"ok": True, "result": {"key": "PdFontBase", "found": True, "value": "15"}}, "fonts": {"ok": True, "result": ["Noto Sans KR", "Segoe UI"]},
              "tokens": {k: {"ok": True, "result": {"key": k, "found": True, "value": "#FF" + v.upper()}} for k, v in TOKENS.items()}, "menu_window": {"ok": True, "result": {"items": [{"id": "shell.mnuWinSnap"}]}},
              "tray": {"ok": True, "result": {"visible": False, "trayEnabled": True, "declared": True}}, "tour": {"ok": False, "error": "disabled"}}
    cp = lambda: json.loads(json.dumps(ok_raw))  # noqa: E731
    bad, plain, p2 = cp(), cp(), cp()
    bad["tokens"]["PdBrushAccent"]["result"]["value"], bad["tray"]["result"]["visible"], bad["tour"] = "#ff112233", True, {"ok": True, "result": {"started": True}}
    bad["menu_window"]["result"]["items"].append({"id": "shell.mnuTray"})
    plain["tokens"], plain["settings"]["result"]["baseFontSize"] = {k: {"ok": True, "result": {"key": k, "found": False, "value": None}} for k in TOKENS}, 13
    p2["settings"]["result"]["baseFontSize"] = SAVED_SIZE
    p3 = json.loads(json.dumps(plain))
    p3["settings"]["result"]["baseFontSize"], p3["tray"]["result"]["visible"] = SAVED_SIZE, True
    saved = {"size": SAVED_SIZE, "tray": True}
    cases = [("구성 적용 PASS", all(c["pass"] for c in judge(ok_raw, True))),
             ("토큰·Tray·Tour·메뉴 위반을 4건 모두 잡음", sum(not c["pass"] for c in judge(bad, True)) == 4),
             ("기본 상태 PASS(구성 안 샘)", all(c["pass"] for c in judge(plain, False))),
             ("구성이 새면 FAIL", not all(c["pass"] for c in judge(ok_raw, False))),
             ("저장값 우선 2회 PASS", all(c["pass"] for c in judge_persist(2, p2, saved))),
             ("저장값이 구성 기본값에 덮이면 FAIL", not all(c["pass"] for c in judge_persist(2, ok_raw, saved))),
             ("복원 3회 PASS", all(c["pass"] for c in judge_persist(3, p3, saved))),
             ("복원 3회에 구성이 남아 있으면 FAIL", not all(c["pass"] for c in judge_persist(3, p2, saved))),
             ("셸 크기 17(구성 미적용)이면 FAIL·웹 트레이 미연결 PASS·웹에 트레이가 선언되면 FAIL", not all(c["pass"] for c in judge(dict(ok_raw, shell={"ok": True, "result": {"found": True, "value": "17"}}), True)) and all(c["pass"] for c in judge(dict(ok_raw, tray={"ok": True, "result": {"declared": False, "visible": None}}), True, host="web")) and not all(c["pass"] for c in judge(ok_raw, True, host="web"))),
             ("hex_of 형식", hex_of({"found": True, "value": "#FFFF00AA"}) == "ff00aa" and hex_of({"found": False, "value": None}) is None and hex_of(None) is None)]
    print("\n".join(("PASS " if ok else "FAIL ") + n for n, ok in cases))
    print("self-test %d/%d" % (sum(o for _, o in cases), len(cases)))
    return 0 if all(o for _, o in cases) else 1


@contextlib.contextmanager
def web_host(a, log, customize):
    import _paths
    _paths.add()
    from playwright.sync_api import sync_playwright
    import ui28_web
    class W(ui28_web.Web):  # URL 쿼리로만 인자를 넘긴다(웹 호스트는 쿼리 키를 --키 로 바꿈)
        def open(self, p):
            self.browser = p.chromium.launch(headless=True, args=ui28_web.ARGS)
            self.page = self.browser.new_page(viewport={"width": 1400, "height": 900})
            self.page.on("pageerror", lambda e: self.errors.append("pageerror: " + str(e)[:300]))
            self.page.goto("http://127.0.0.1:%d/?fresh%s" % (self.port, "&" + FLAG if customize else ""), wait_until="load", timeout=90000)
            self.page.wait_for_function("() => window.pdAutomation && window.pdAutomation.invoke", timeout=120000)
            for _ in range(60):
                if self.call("status").get("ok"):
                    break
                time.sleep(1)
    w = W(os.path.abspath(a.bundle), a.port, a.shots)
    with sync_playwright() as p:
        w.open(p)
        try:
            yield w.call, {"pageerror": len([e for e in w.errors if e.startswith("pageerror:")])}
        finally:
            w.close()


@contextlib.contextmanager
def desktop_host(a, log, customize, data_dir=None):
    import _paths
    _paths.add()
    import pdctl
    args = ["--remote-control"] + (["--" + FLAG] if customize else []) + (["--data-dir", data_dir] if data_dir else [])
    pr = subprocess.run(["bash", os.path.join(UI, "tools", "run_desktop_bg.sh"), "--conf", a.conf, "--"] + args, cwd=UI,
                        env=dict(os.environ, PD_SLOT_OWNER=a.by), capture_output=True, text=True, timeout=180)
    out = pr.stdout + pr.stderr
    log("run_desktop_bg rc=%d\n%s" % (pr.returncode, out[-1500:]))
    pid, dd = re.search(r"^PID=(\d+)", out, re.M), re.search(r"^임시 데이터 폴더: (.+)$", out, re.M)
    if pr.returncode == 9:
        raise Wait("사용자 파일 가드 rc=9(USER_FILES_CHANGED) — 가드를 풀지 않고 대기")
    if pr.returncode != 0 or not pid or not dd:
        raise Launch("데스크톱 기동 실패 rc=%d" % pr.returncode)
    pid, ddw = pid.group(1), dd.group(1).strip()
    info = subprocess.run(["wslpath", "-u", ddw], capture_output=True, text=True).stdout.strip() + "/remote-control.json"
    for _ in range(60):
        if os.path.exists(info):
            break
        time.sleep(1)
    os.environ["PD_REMOTE_INFO"] = info  # 격리 인스턴스에만 붙는다
    try:
        ci = pdctl.load_info()
        if int(ci.get("port") or 0) in REJECT:
            raise Reject()

        def call(cmd, **args):
            try:
                return json.loads(pdctl.curl(ci, "api/cmd", json.dumps({"cmd": cmd, "args": args}, ensure_ascii=False), timeout=60))
            except (ValueError, SystemExit) as e:
                return {"ok": False, "error": "호출 실패: %s" % e}

        for _ in range(60):
            if call("status").get("ok"):
                break
            time.sleep(1)
        yield call, {"pid": int(pid), "data_dir": ddw}
        call("app.shutdown")
    finally:
        time.sleep(3)
        from perf_menu_open_hosts import decode_console
        if pid in decode_console(subprocess.run(["tasklist.exe", "/FI", "PID eq %s" % pid, "/NH"], capture_output=True).stdout):
            subprocess.run(["taskkill.exe", "/PID", pid, "/F"], capture_output=True)  # 자기 PID 만
            log("자기 PID %s 강제 종료" % pid)


@contextlib.contextmanager
def android_host(a, log, customize):
    import _paths
    _paths.add()
    import smoke_fold5 as sf
    import host_identity
    pkg, s = host_identity.get("android.package"), a.serial
    if s.startswith("emulator-") or sf.device_state(sf.adb(None, "devices", timeout=30)[1], s) != "device":
        raise Wait("기기 %s 미연결·미인증(에뮬레이터 금지)" % s)
    sf.adb(s, "shell", "am", "force-stop", pkg)
    base = "files/" + "/".join(host_identity.get("data.segments"))
    sf.adb(s, "shell", "run-as %s sh -c %s" % (pkg, shlex.quote("rm -f %s/remote-control.json; %s" % (base, "echo '--%s' > files/pdargs.txt" % FLAG if customize else "rm -f files/pdargs.txt"))))
    rc, out = sf.adb(s, "shell", "date", "+%s")
    t0 = int(out.strip()) if rc == 0 and out.strip().isdigit() else time.time()
    sf.adb(s, "shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1")
    sf.adb(s, "forward", "tcp:%d" % sf.HOST_PORT, "tcp:%d" % sf.DEVICE_PORT)
    try:
        info = sf.wait_info(s, pkg, base + "/remote-control.json", t0, {})
        if not info:
            raise Launch("이번 기동의 remote-control.json 없음(진단 빌드 아님·기동 실패)")
        fd, path = tempfile.mkstemp(prefix="custom_smoke_", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(info, f)
        os.environ["PD_REMOTE_INFO"] = path
        try:
            call = sf.make_call(info)
            for _ in range(30):
                if call("status").get("ok"):
                    break
                time.sleep(1)
            yield call, {"serial": s}
        finally:
            os.remove(path)
    finally:
        sf.adb(s, "forward", "--remove", "tcp:%d" % sf.HOST_PORT)
        sf.adb(s, "shell", "am", "force-stop", pkg)


Wait, Launch, Reject = (type(n, (Exception,), {}) for n in ("Wait", "Launch", "Reject"))  # 300줄 한도 — 기동 대기·기동 실패·포트 거부


def run_persist(a, log, report):
    """AC-212 — 1회 customize 기동 후 크기·트레이 저장 → 2회 customize 재기동(저장값 우선) → 3회 customize 없이 재기동(복원). 같은 임시 데이터 폴더."""
    saved, dd = {"size": SAVED_SIZE, "tray": True}, None
    for stage, cust in ((1, True), (2, True), (3, False)):
        with desktop_host(a, log, cust, dd) as (call, meta):
            dd = dd or meta["data_dir"]
            if stage == 1:
                call("settings.set", baseFontSize=SAVED_SIZE)
                call("tray.saved", on=True)
            raw = collect(call)
            report["checks"] += judge_persist(stage, raw, saved)
            report["raw_%d" % stage] = raw
        time.sleep(2)
    report["data_dir"] = dd


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", choices=["web", "desktop", "android"])
    ap.add_argument("--persist", action="store_true")
    ap.add_argument("--bundle")
    ap.add_argument("--port", type=int, default=5836)
    ap.add_argument("--conf", default="Release")
    ap.add_argument("--serial", default="R3CW70202FP")
    ap.add_argument("--by", default=os.environ.get("PD_SLOT_OWNER", "customization_smoke"))
    ap.add_argument("--out")
    ap.add_argument("--shots", default=os.path.join(UI, "logs", "b13", "shots"))  # 웹 스크린샷 폴더
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.host or (a.persist and a.host != "desktop") or (a.host == "web" and not a.bundle):
        ap.error("--host 필요(web 은 --bundle, --persist 는 desktop 만)")
    if a.port in REJECT:
        return 4
    ac = ACS[(a.host, a.persist)]
    out = a.out or os.path.join(UI, "logs", "b13", ac + ".json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    lines = []
    log = lambda m: (lines.append(m), print(m))  # noqa: E731
    report = {"ac": ac, "id": ac, "host": a.host, "persist": a.persist, "at": datetime.datetime.now().isoformat(timespec="seconds"), "checks": [], "result": "FAIL"}
    rc = 1
    try:
        if a.persist:
            run_persist(a, log, report)
        else:
            maker = {"web": web_host, "desktop": desktop_host, "android": android_host}[a.host]
            with maker(a, log, True) as (call, meta):
                raw = collect(call)
                report["meta"], report["raw"] = meta, raw
                report["checks"] = judge(raw, True, host=a.host)
        report["result"], report["evidence"] = ("PASS" if (cs := report["checks"]) and all(c["pass"] for c in cs) else "FAIL"), "%s %d/%d 판정 통과 — %s" % (a.host, sum(c["pass"] for c in cs), len(cs), "; ".join(c["name"] for c in cs if not c["pass"]) or "전 항목 PASS: " + ", ".join(c["name"] for c in cs))
        rc = 0 if report["result"] == "PASS" else 1
    except Wait as e:
        report["result"], report["reason"], rc = "WAIT", str(e), 3
    except Launch as e:
        report["result"], report["reason"], rc = "FAIL", str(e), 2
    except Reject:
        report["result"], report["reason"], rc = "FAIL", "금지 포트(5180·5220·5242·5791)", 4
    report["log"] = lines[-40:]
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    for c in report["checks"]:
        print(("PASS " if c["pass"] else "FAIL ") + c["name"] + ("" if c["pass"] else "  → " + c["detail"]))
    print("result=%s out=%s" % (report["result"], out))
    return rc


if __name__ == "__main__":
    sys.exit(main())
