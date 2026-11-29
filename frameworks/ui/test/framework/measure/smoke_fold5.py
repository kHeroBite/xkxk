# B12 Fold5 실기기 스모크 — 시험대 APK 설치(-r)·기동·첫 화면(uiautomator dump·screencap)·진단 원격 명령 menu.list·docs.open 1건을 확인한다
"""
사용:
  python3 -B smoke_fold5.py [--serial R3CW70202FP] [--apk <진단판 APK>] [--out logs/b12/smoke_fold5.json]
  python3 -B smoke_fold5.py --self-test      (adb 호출 없이 판정 계산부만, 1초 안)
대상 패키지는 tools/host_identity.json 의 android.package 하나뿐이다. 접지 않고, 에뮬레이터는 거부한다(serial 이 emulator-* 이면 rc=2).
옛 앱(host_identity.json 의 legacy.android_packages)은 pm list packages 로 전후 대조만 하고 설치·제거·실행·데이터 삭제를 하지 않는다.
순서: adb devices → pm list(전) → install -r → am force-stop → run-as 로 지난 remote-control.json 삭제(시험대 앱 데이터만)·기기 시각 기록
      → am start(LAUNCHER) → forward tcp:<host_port> tcp:5960 → run-as 로 remote-control.json(started 가 이번 기동 이후인 것만, 옛 토큰 거부)
      → 첫 화면(uiautomator dump·기본 디스플레이 -d 지정 screencap, PNG 앞 경고 문구 제거) → menu.list(루트 4개 중 응답한 것) → docs.open 1건·docs.list
      → finally: docs.close·forward 해제·am force-stop·stay_on 원값·토큰 임시 파일 삭제 → pm list(후) 대조. 시험대 앱은 지우지 않는다.
원격 제어는 진단 빌드(PdDiagnostics=true)에서만 켜진다. 제품 빌드 APK 면 원격 연결 단계가 실패한다(rc=2).
rc: 0=PASS 1=FAIL 2=기동 실패(설치·기동·원격 연결) 3=WAIT(기기 미연결·미인증)
"""
import argparse, datetime, json, os, re, subprocess, sys, tempfile, time  # noqa: E401 — 300줄 한도

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(UI, "tools"))
import host_identity  # noqa: E402 — 정체성 값 단일 출처(tools/host_identity.json)

ADB = os.environ.get("ADB", "/mnt/c/Program Files (x86)/Android/android-sdk/platform-tools/adb.exe")  # SDK 위치가 다르면 ADB 환경변수로 지정
SERIAL = "R3CW70202FP"
OLD_PKGS = tuple(host_identity.get("legacy.android_packages"))  # 전후 대조만 하는 옛 앱(무접촉)
DEVICE_PORT, HOST_PORT = 5960, 15962
REJECT_PORTS = (5180, 5220, 5242, 5791)  # 사용자 앱·도구 포트
ROOTS = ("shell.mnuFile", "shell.mnuWindow", "shell.mnuView", "shell.mnuSys")
DOC_WINDOW = "xkxk.demo.grid"
DEFAULT_OUT = os.path.join(UI, "logs", "b12", "smoke_fold5.json")


# ── 판정 계산부(adb 없이 시험 가능) ─────────────────────────────
def device_state(devices_text, serial):
    """adb devices 출력에서 serial 상태(device·unauthorized·offline 등). 없으면 None."""
    rows = [ln.split() for ln in devices_text.replace("\r", "").splitlines()[1:]]
    return next((r[1] for r in rows if len(r) >= 2 and r[0] == serial), None)


def packages(pm_text):
    """pm list packages 출력에서 패키지 이름 집합."""
    return {ln.strip()[8:] for ln in pm_text.replace("\r", "").splitlines() if ln.strip().startswith("package:")}


def old_pkg_problems(before, after, watch=OLD_PKGS):
    """옛 앱 설치 상태가 전후로 달라졌으면 문제 목록(무접촉 위반)."""
    return ["옛 앱 %s 설치 상태 변화(전 %s → 후 %s)" % (p, p in before, p in after) for p in watch if (p in before) != (p in after)]


def fix_info(info, port):
    """기기 안 연결 정보를 forward 한 PC 포트 기준으로 고친다."""
    if int(port) in REJECT_PORTS:
        raise ValueError("거부 포트 %d" % port)
    return dict(info, port=int(port), **({"url": "http://localhost:%d/" % int(port)} if "url" in info else {}))


def started_epoch(s):
    """연결 정보 started(.NET "o" 형식, 예 2026-11-28T23:50:42.1234567+09:00) → epoch 초. 오프셋이 없으면 PC 지역 시각으로 본다. 해석 못 하면 None."""
    m = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d+)?(Z|[+-]\d\d:\d\d)?$", str(s or "").strip())
    return datetime.datetime.fromisoformat(m.group(1) + (m.group(2) or "").replace("Z", "+00:00")).timestamp() if m else None


def fresh_info(info, t0):
    """이번 기동(t0, 기기 시각 epoch) 이후에 쓴 연결 정보인지 — 지난 실행이 남긴 옛 토큰 파일 거부(2초 여유)."""
    e = started_epoch((info or {}).get("started"))
    return e is not None and e >= t0 - 2


def strip_png(b):
    """screencap 출력 앞에 붙은 경고 문구(예 다중 디스플레이 [Warning])를 PNG 서명 앞에서 잘라낸다."""
    i = (b or b"").find(b"\x89PNG")
    return b[i:] if i > 0 else (b or b"")


def primary_display(text):
    """dumpsys SurfaceFlinger --display-id 출력에서 기본(HWC display 0) 디스플레이 id. 없으면 첫 id, 그것도 없으면 None."""
    m = re.search(r"Display (\d+) \(HWC display 0\)", text or "") or re.search(r"Display (\d+)", text or "")
    return m.group(1) if m else None


def first_screen_problems(xml_text, png, pkg):
    """첫 화면: dump 에 대상 패키지 노드가 있고 screencap 이 PNG 인지."""
    p = [] if 'package="%s"' % pkg in (xml_text or "") else ["uiautomator dump 에 %s 노드 없음(전경 아님)" % pkg]
    return p + ([] if (png or b"").startswith(b"\x89PNG") else ["screencap PNG 아님(%d바이트)" % len(png or b"")])


def menu_problems(resps):
    """menu.list 루트별 응답 중 ok 이고 items 1개 이상인 루트가 하나라도 있어야 한다(폼팩터별로 없는 루트는 허용)."""
    hit = [r["root"] for r in resps if (r.get("response") or {}).get("ok") and ((r["response"].get("result") or {}).get("items") or [])]
    return ([] if hit else ["menu.list 응답한 루트 없음(%s)" % [r["root"] for r in resps]]), hit


def doc_problems(open_resp, list_resp, window_id):
    """docs.open 이 ok 이고 docs.list 에 그 창(창 ID 또는 데모 kind)이 보여야 한다."""
    p = [] if (open_resp or {}).get("ok") else ["docs.open 실패: %s" % str((open_resp or {}).get("error"))[:200]]
    kind, rows = window_id.rsplit(".", 1)[-1], (list_resp or {}).get("result") or []
    rows = rows if isinstance(rows, list) else rows.get("docs") or rows.get("items") or []
    if not any(window_id in json.dumps(d, ensure_ascii=False) or str(d.get("kind", "")).lower() == kind for d in rows if isinstance(d, dict)):
        p.append("docs.list 에 %s 없음(%d건)" % (window_id, len(rows)))
    return p


def verdict(report):
    """보고서 → (status, rc). wait > launch_fail > 문제 > PASS 순."""
    bad = any(s["problems"] for s in report.get("steps", [])) or report.get("old_pkg_problems")
    return ("WAIT", 3) if report.get("wait") else ("LAUNCH_FAIL", 2) if report.get("launch_fail") else ("FAIL", 1) if bad else ("PASS", 0)


def self_test():
    t0 = time.time()
    dv = "List of devices attached\r\nR3CW70202FP\tdevice\r\nemulator-5554\toffline\n"
    assert device_state(dv, SERIAL) == "device" and device_state(dv, "X") is None and device_state(dv.replace("\tdevice", "\tunauthorized"), SERIAL) == "unauthorized"
    b = packages("package:com.pd.poc\r\npackage:xkxk.frameworks.ui.testbed\n")
    assert b == {"com.pd.poc", "xkxk.frameworks.ui.testbed"} and old_pkg_problems(b, b) == [] and len(old_pkg_problems(b, {"xkxk.frameworks.ui.testbed"})) == 1
    assert len(OLD_PKGS) >= 2 and old_pkg_problems(set(), {OLD_PKGS[-1]})  # 옛 이름 앱이 새로 생겨도 위반
    assert fix_info({"port": 5960, "token": "t", "url": "http://localhost:5960/"}, HOST_PORT)["url"].endswith(":15962/") and "url" not in fix_info({}, HOST_PORT)
    try:  # 거부 포트
        fix_info({}, 5791), sys.exit("self-test FAIL: 거부 포트 통과")
    except ValueError:
        pass
    pkg = host_identity.get("android.package")
    assert pkg == "xkxk.frameworks.ui.testbed" and pkg not in OLD_PKGS
    assert first_screen_problems('<node package="%s"/>' % pkg, b"\x89PNG..", pkg) == []
    assert len(first_screen_problems('<node package="com.android.launcher"/>', b"", pkg)) == 2
    ok_m = {"ok": True, "result": {"items": [{"id": "shell.mnuSysAbout"}]}}
    assert menu_problems([{"root": "shell.mnuFile", "response": {"ok": False}}, {"root": "shell.mnuSys", "response": ok_m}]) == ([], ["shell.mnuSys"])
    assert menu_problems([{"root": "shell.mnuFile", "response": {"ok": True, "result": {"items": []}}}])[0]
    lst = {"ok": True, "result": [{"id": "d1", "kind": "grid"}]}
    assert doc_problems({"ok": True}, lst, DOC_WINDOW) == [] and doc_problems({"ok": True}, {"ok": True, "result": [{"windowId": DOC_WINDOW}]}, DOC_WINDOW) == []
    assert len(doc_problems({"ok": False, "error": "x"}, {"ok": True, "result": []}, DOC_WINDOW)) == 2
    st = lambda *p: [{"name": "s", "problems": list(p)}]  # noqa: E731
    assert verdict({"steps": st()}) == ("PASS", 0) and verdict({"steps": st("x")}) == ("FAIL", 1) and verdict({"steps": st(), "old_pkg_problems": ["y"]})[1] == 1
    assert verdict({"launch_fail": True, "steps": st("x")})[1] == 2 and verdict({"wait": True, "launch_fail": True})[1] == 3
    t_new = started_epoch("2026-11-28T23:50:42.1234567+09:00")  # D-10 ①: 기동(23:50:26) 이후 새 파일만 받고 옛 started 는 거부
    assert t_new == started_epoch("2026-11-28T14:50:42Z") and fresh_info({"started": "2026-11-28T23:50:42.1234567+09:00"}, t_new - 16)
    assert not fresh_info({"started": "2026-11-28T23:41:05.5+09:00"}, t_new - 16) and not fresh_info({"token": "t"}, 0)
    warn = b"[Warning] Multiple displays were found, but no display id was specified!\n"  # D-10 ②: PNG 앞 문구 제거
    assert strip_png(warn + b"\x89PNGabc") == b"\x89PNGabc" and strip_png(b"\x89PNGx") == b"\x89PNGx" and strip_png(warn) == warn
    assert first_screen_problems('package="%s"' % pkg, strip_png(warn + b"\x89PNG.."), pkg) == []
    assert primary_display("Display 4619827259835644672 (HWC display 0): port=0\nDisplay 4619827551948147201 (HWC display 1): port=1") == "4619827259835644672" and primary_display("") is None
    dt = time.time() - t0
    assert dt < 1.0, dt
    print("self-test OK (%.3fs)" % dt)
    return 0


# ── 실행부(실기기) ──────────────────────────────────────────────
def adb(serial, *args, timeout=120, binary=False):
    """Windows adb.exe 호출 → (rc, stdout). serial 이 None 이면 -s 없이."""
    p = subprocess.run([ADB] + (["-s", serial] if serial else []) + list(args), capture_output=True, timeout=timeout)
    return p.returncode, (p.stdout if binary else p.stdout.decode("utf-8", "replace").replace("\r", ""))


def win_path(p):
    return subprocess.run(["wslpath", "-w", p], capture_output=True, text=True).stdout.strip()


def make_call(info):
    import pdctl  # tools/pdctl.py — Windows curl.exe 로 api/cmd 호출
    def call(cmd, **args):
        try:
            return json.loads(pdctl.curl(info, "api/cmd", json.dumps({"cmd": cmd, "args": args}, ensure_ascii=False), timeout=60))
        except SystemExit as e:  # pdctl.curl 은 연결 실패 시 sys.exit(2)
            return {"ok": False, "error": "curl 실패(%s)" % e.code}
        except ValueError as e:
            return {"ok": False, "error": "JSON 아님: %s" % e}
    return call


def wait_info(s, pkg, rc_rel, t0, report):
    """이번 기동 이후 started 인 remote-control.json 만 받는다(최대 약 80초). 옛 파일은 세고 버린다."""
    ri = report["remote_info"] = {"device_t0": t0, "stale_reads": 0, "started": None}
    for _ in range(40):
        rc, out = adb(s, "exec-out", "run-as", pkg, "cat", rc_rel)
        if rc == 0 and out.strip().startswith("{"):
            info = json.loads(out)
            if fresh_info(info, t0):
                ri["started"] = info.get("started")
                return fix_info(info, HOST_PORT)
            ri["stale_reads"] += 1
        time.sleep(2)
    return None


def run(a, report, state):
    pkg, s, shots = host_identity.get("android.package"), a.serial, os.path.splitext(a.out)[0]
    report["device_state"] = device_state(adb(None, "devices", timeout=30)[1], s)
    if report["device_state"] != "device":
        report["wait"] = "기기 %s 미연결·미인증(%s) — 연결되면 재실행" % (s, report["device_state"])
        return
    report["pkgs_before"] = sorted(packages(adb(s, "shell", "pm", "list", "packages")[1]) & set(OLD_PKGS + (pkg,)))
    state["stay_on"] = adb(s, "shell", "settings", "get", "global", "stay_on_while_plugged_in")[1].strip() or "0"
    adb(s, "shell", "settings", "put", "global", "stay_on_while_plugged_in", "3")
    adb(s, "shell", "input", "keyevent", "224")  # 화면 깨우기
    rc, out = adb(s, "install", "-r", win_path(a.apk), timeout=300)
    report["install"] = {"rc": rc, "tail": out.strip().splitlines()[-1:] if out.strip() else []}
    if rc != 0 or "Success" not in out:
        report["launch_fail"] = "install -r 실패"
        return
    adb(s, "shell", "am", "force-stop", pkg)
    rc_rel = "files/" + "/".join(host_identity.get("data.segments")) + "/remote-control.json"
    adb(s, "shell", "run-as", pkg, "rm", "-f", rc_rel)  # 지난 실행의 옛 토큰 파일(시험대 앱 데이터만) — install -r 뒤에도 남는다
    rc, out = adb(s, "shell", "date", "+%s")
    t, t0 = time.time(), (int(out.strip()) if rc == 0 and out.strip().isdigit() else time.time())  # 기기 시각 기준(실패 시 PC 시각)
    adb(s, "shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1")
    state["started"] = True
    adb(s, "forward", "tcp:%d" % HOST_PORT, "tcp:%d" % DEVICE_PORT)
    state["forwarded"] = True
    info = wait_info(s, pkg, rc_rel, t0, report)
    if not info:
        report["launch_fail"] = "이번 기동의 remote-control.json 없음(진단 빌드가 아니거나 기동 실패, 옛 파일 %d회 거부)" % report["remote_info"]["stale_reads"]
        return
    fd, state["info_path"] = tempfile.mkstemp(prefix="smoke_fold5_", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(info, f)
    os.environ["PD_REMOTE_INFO"] = state["info_path"]  # 이 인스턴스에만 붙는다
    call = make_call(info)
    for _ in range(30):
        if call("status").get("ok"):
            break
        time.sleep(1)
    report["remote_ready_ms"] = round((time.time() - t) * 1000)
    adb(s, "shell", "uiautomator", "dump", "/sdcard/smoke_fold5.xml")
    xml = adb(s, "exec-out", "cat", "/sdcard/smoke_fold5.xml")[1]
    adb(s, "shell", "rm", "-f", "/sdcard/smoke_fold5.xml")
    report["display_id"] = disp = primary_display(adb(s, "shell", "dumpsys", "SurfaceFlinger", "--display-id")[1])  # Fold5 는 디스플레이 2개 — 기본(안쪽) 지정
    png = strip_png(adb(s, "exec-out", "screencap", "-p", *(["-d", disp] if disp else []), binary=True)[1])  # 앞 경고 문구는 폴백으로 잘라냄
    os.makedirs(shots, exist_ok=True)
    for name, data in (("first_screen.png", png or b""), ("first_screen.xml", (xml or "").encode("utf-8"))):
        with open(os.path.join(shots, name), "wb") as f:
            f.write(data)
    report["steps"].append({"name": "첫 화면", "problems": first_screen_problems(xml, png, pkg), "raw": {"png": os.path.join(shots, "first_screen.png"), "xml_len": len(xml or "")}})
    resps = [{"root": r, "response": call("menu.list", id=r, depth=1)} for r in ROOTS]
    probs, hit = menu_problems(resps)
    report["steps"].append({"name": "menu.list", "problems": probs, "raw": {"hit": hit, "responses": resps}})
    state["call"] = call
    op = call("docs.open", window=DOC_WINDOW)
    time.sleep(1)
    ls = call("docs.list")
    report["steps"].append({"name": "docs.open 1건", "problems": doc_problems(op, ls, DOC_WINDOW), "raw": {"open": op, "list": ls}})


def cleanup(a, report, state):
    """finally 원복. 단계마다 독립 시도, 실패는 기록만. 시험대 앱은 지우지 않는다(종료만)."""
    s, pkg = a.serial, host_identity.get("android.package")
    steps = [
        ("docs.close", lambda: state.get("call") and state["call"]("docs.close", all=True)),
        ("forward 해제", lambda: state.get("forwarded") and adb(s, "forward", "--remove", "tcp:%d" % HOST_PORT)),
        ("시험대 앱 종료", lambda: state.get("started") and adb(s, "shell", "am", "force-stop", pkg)),
        ("stay_on 원복", lambda: "stay_on" in state and adb(s, "shell", "settings", "put", "global", "stay_on_while_plugged_in", state["stay_on"])),
        ("토큰 임시 파일 삭제", lambda: state.get("info_path") and os.path.exists(state["info_path"]) and os.remove(state["info_path"])),
    ]
    report["cleanup"] = []
    for name, fn in steps:
        try:
            fn()
            report["cleanup"].append(name)
        except Exception as e:  # noqa: BLE001 — 한 단계 실패가 나머지 원복을 막지 않게
            report["cleanup"].append("%s 실패: %s" % (name, e))
    if "pkgs_before" in report:
        try:
            report["pkgs_after"] = sorted(packages(adb(s, "shell", "pm", "list", "packages")[1]) & set(OLD_PKGS + (pkg,)))
            report["old_pkg_problems"] = old_pkg_problems(set(report["pkgs_before"]), set(report["pkgs_after"]))
        except Exception as e:  # noqa: BLE001
            report["old_pkg_problems"] = ["pm list(후) 실패: %s" % e]


def main():
    p = argparse.ArgumentParser(description="Fold5 실기기 스모크(설치·기동·첫 화면·menu.list·docs.open)")
    p.add_argument("--serial", default=SERIAL)
    p.add_argument("--apk", default=host_identity.apk_path("Debug"))
    p.add_argument("--out", default=DEFAULT_OUT)
    p.add_argument("--self-test", action="store_true")
    a = p.parse_args()
    if a.self_test:
        return self_test()
    if a.serial.startswith("emulator-"):
        print("에뮬레이터 금지: %s" % a.serial)
        return 2
    report, state = {"started": datetime.datetime.now().isoformat(timespec="seconds"), "serial": a.serial, "apk": a.apk,
                     "package": host_identity.get("android.package"), "folded": False, "steps": []}, {}
    try:
        if not os.path.isfile(a.apk):
            report["launch_fail"] = "APK 없음: %s" % a.apk
        else:
            report["apk_mtime"] = datetime.datetime.fromtimestamp(os.path.getmtime(a.apk)).isoformat(timespec="seconds")
            run(a, report, state)
    except Exception as e:  # noqa: BLE001 — 오류도 보고서에 남기고 원복은 finally
        report["launch_fail"] = report.get("launch_fail") or repr(e)
    finally:
        cleanup(a, report, state)
        report["status"], rc = verdict(report)
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print("status=%s rc=%d 결과: %s" % (report["status"], rc, a.out))
    return rc


if __name__ == "__main__":
    sys.exit(main())
