# Fold5 실기기 스모크 판정 계산부(adb 없이 시험 가능) — smoke_fold5.py 에서 분리, Release run-as 대체 경로 판정 포함(UTODO-0086)
"""
smoke_fold5.py 가 import 한다. 여기 함수는 adb 를 부르지 않고 문자열·바이트만 다룬다.
Release(비 debuggable) APK 는 run-as 가 거부돼 앱 전용 폴더의 remote-control.json 을 읽을 수 없다.
연결 정보 파일은 앱 내부 files/ 에만 쓰이므로(hosting.android XkxkAndroidApplication·RemoteInfoPath, 읽기만 확인)
외부 앱 폴더로 읽는 길(①)은 src 변경이 필요하다 → 원격 없이 am start -W·pidof·logcat 크래시·uiautomator 첫 화면으로 확인한다(②).
"""
import datetime, json, os, re, sys, time  # noqa: E401

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(UI, "tools"))
import host_identity  # noqa: E402 — 정체성 값 단일 출처(tools/host_identity.json)

SERIAL = "R3CW70202FP"
OLD_PKGS = tuple(host_identity.get("legacy.android_packages"))  # 전후 대조만 하는 옛 앱(무접촉)
DEVICE_PORT, HOST_PORT = 5960, 15962
REJECT_PORTS = (5180, 5220, 5242, 5791)  # 사용자 앱·도구 포트
ROOTS = ("shell.mnuFile", "shell.mnuWindow", "shell.mnuView", "shell.mnuSys")
DOC_WINDOW = "xkxk.demo.grid"
ALIVE_SEC = 5  # 대체 경로: 기동 뒤 이 시간 동안 프로세스가 살아 있어야 한다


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


# ── Release run-as 대체 경로(UTODO-0086) ────────────────────────
def run_as_ok(rc, out):
    """adb shell run-as <pkg> true 결과 → run-as 사용 가능 여부. 비 debuggable·미설치면 False."""
    return rc == 0 and not re.search(r"run-as:|not debuggable|unknown package|Permission denied", out or "", re.I)


def resolve_component(text):
    """cmd package resolve-activity --brief 출력의 마지막 'pkg/activity' 줄. 없으면 None."""
    rows = [ln.strip() for ln in (text or "").replace("\r", "").splitlines() if "/" in ln and " " not in ln.strip()]
    return rows[-1] if rows else None


def am_start_parse(text):
    """am start -W 출력 → {status, total_ms, error}."""
    t = (text or "").replace("\r", "")
    st = re.search(r"^Status:\s*(\S+)", t, re.M)
    tot = re.search(r"^TotalTime:\s*(\d+)", t, re.M)
    err = re.search(r"^(Error[^\n]*)", t, re.M)
    return {"status": st.group(1) if st else None, "total_ms": int(tot.group(1)) if tot else None, "error": err.group(1) if err else None}


def crash_lines(text, pkg, t0):
    """logcat -b crash -v epoch 출력에서 t0(기기 epoch) 이후 pkg 관련 줄. 시각을 못 읽는 줄은 이어진 앞줄을 따른다."""
    out, keep = [], False
    for ln in (text or "").replace("\r", "").splitlines():
        m = re.match(r"\s*(\d+\.\d+)\s", ln)
        if m:
            keep = float(m.group(1)) >= t0 - 1
        if keep and (pkg in ln or "FATAL EXCEPTION" in ln):
            out.append(ln.strip()[:300])
    return out


def fallback_problems(am, pid_start, pid_later, crashes):
    """대체 경로 기동 확인: am start ok·TotalTime 있음, 기동 뒤 pid 있음, ALIVE_SEC 뒤 같은 pid, 크래시 0."""
    p = [] if (am or {}).get("status") == "ok" and (am or {}).get("total_ms") is not None else ["am start -W 실패: %s" % am]
    if not pid_start:
        p.append("기동 뒤 pidof 없음")
    elif pid_later != pid_start:
        p.append("%d초 뒤 프로세스 바뀜·사라짐(%s → %s)" % (ALIVE_SEC, pid_start, pid_later))
    return p + (["logcat 크래시 %d줄: %s" % (len(crashes), crashes[0])] if crashes else [])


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
    # UTODO-0086: run-as 판정·대체 경로
    assert run_as_ok(0, "") and not run_as_ok(1, "run-as: package not debuggable: %s" % pkg) and not run_as_ok(0, "run-as: unknown package")
    assert resolve_component("priority=0 preferredOrder=0\n%s/crc64.MainActivity\n" % pkg) == pkg + "/crc64.MainActivity" and resolve_component("No activity found") is None
    am = am_start_parse("Starting: Intent { cmp=x/.A }\r\nStatus: ok\r\nLaunchState: COLD\r\nTotalTime: 1234\r\nComplete\r\n")
    assert am == {"status": "ok", "total_ms": 1234, "error": None} and am_start_parse("Error: Activity not started")["error"]
    cl = ("--------- beginning of crash\n1000.100  123  123 E AndroidRuntime: FATAL EXCEPTION: main\n1000.101  123  123 E AndroidRuntime: Process: %s, PID: 123\n"
          "2000.000  9 9 E AndroidRuntime: FATAL EXCEPTION: main\n2000.001  9 9 E AndroidRuntime: Process: %s, PID: 9\n" % (pkg, pkg))
    assert len(crash_lines(cl, pkg, 1500.0)) == 2 and len(crash_lines(cl, pkg, 900.0)) == 4 and crash_lines(cl, pkg, 3000.0) == []
    assert fallback_problems(am, "123", "123", []) == []
    assert len(fallback_problems({"status": "ok", "total_ms": None}, "", "", ["x"])) == 3 and fallback_problems(am, "1", "2", [])
    dt = time.time() - t0
    assert dt < 1.0, dt
    print("self-test OK (%.3fs)" % dt)
    return 0
