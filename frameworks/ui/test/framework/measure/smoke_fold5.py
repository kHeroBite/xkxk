# B12 Fold5 실기기 스모크 — 시험대 APK 설치(-r)·기동·첫 화면(uiautomator dump·screencap)·진단 원격 명령 menu.list·docs.open 1건을 확인한다
"""
사용:
  python3 -B smoke_fold5.py [--serial R3CW70202FP] [--config Debug|Release] [--apk <APK>] [--out logs/b12/smoke_fold5.json]
  python3 -B smoke_fold5.py --self-test      (adb 호출 없이 판정 계산부·도구 경로 해석부만, 1초 안)
대상 패키지는 tools/host_identity.json 의 android.package 하나뿐이다. 접지 않고, 에뮬레이터는 거부한다(serial 이 emulator-* 이면 rc=2).
옛 앱(host_identity.json 의 legacy.android_packages)은 pm list packages 로 전후 대조만 하고 설치·제거·실행·데이터 삭제를 하지 않는다.
adb 경로는 android_tools.py 가 정한다(ADB 환경변수 → SDK 환경변수 → INFRA.md Android 절 → Windows SDK 기본 위치, UTODO-0087).
순서: adb devices → pm list(전) → install -r → am force-stop → run-as 가능 여부 확인
  run-as 가능(debuggable): 지난 remote-control.json 삭제·기기 시각 기록 → am start(LAUNCHER) → forward tcp:<host_port> tcp:5960
      → run-as 로 remote-control.json(started 가 이번 기동 이후인 것만, 옛 토큰 거부) → 첫 화면 → menu.list(루트 4개 중 응답한 것) → docs.open 1건·docs.list
  run-as 불가(Release 비 debuggable, UTODO-0086): 원격 없이 am start -W(TotalTime)·pidof(5초 생존)·logcat 크래시 0·첫 화면(uiautomator)으로 확인한다.
      보고서 run_as_fallback_used=true, 원격 단계는 remote_skipped 에 사유를 남기고 세지 않는다.
  → finally: docs.close·forward 해제·am force-stop·stay_on 원값·토큰 임시 파일 삭제 → pm list(후) 대조. 시험대 앱은 지우지 않는다.
원격 제어는 진단 빌드(PdDiagnostics=true)에서만 켜진다. debuggable 인데 제품 빌드 APK 면 원격 연결 단계가 실패한다(rc=2).
판정 계산부는 smoke_fold5_lib.py 에 있다. 다른 도구가 import 하는 이름(ADB·adb·device_state·wait_info·make_call·win_path·포트 상수)은 이 모듈에 남긴다.
rc: 0=PASS 1=FAIL 2=기동 실패(설치·기동·원격 연결) 3=WAIT(기기 미연결·미인증)
"""
import argparse, datetime, json, os, subprocess, sys, tempfile, time  # noqa: E401

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import android_tools  # noqa: E402 — adb 경로 탐색(UTODO-0087)
from smoke_fold5_lib import (  # noqa: E402,F401 — 다른 도구가 sf.<이름> 으로 쓰는 것 포함
    ALIVE_SEC, DEVICE_PORT, DOC_WINDOW, HOST_PORT, OLD_PKGS, REJECT_PORTS, ROOTS, SERIAL, UI, am_start_parse, crash_lines,
    device_state, doc_problems, fallback_problems, first_screen_problems, fix_info, fresh_info, host_identity, menu_problems,
    old_pkg_problems, packages, primary_display, resolve_component, run_as_ok, started_epoch, strip_png, verdict)
import smoke_fold5_lib  # noqa: E402

ADB = android_tools.find_adb() or "adb.exe"  # 다른 도구가 sf.ADB 로 덮어쓸 수 있다(호출 때마다 이 값을 읽는다)
DEFAULT_OUT = os.path.join(UI, "logs", "b12", "smoke_fold5.json")


def self_test():
    rc = smoke_fold5_lib.self_test()
    return rc or android_tools.self_test()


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


def device_t0(s):
    rc, out = adb(s, "shell", "date", "+%s")
    return int(out.strip()) if rc == 0 and out.strip().isdigit() else time.time()  # 기기 시각 기준(실패 시 PC 시각)


def first_screen(s, pkg, shots, report):
    """uiautomator dump·기본 디스플레이 screencap 을 저장하고 첫 화면 단계를 보고서에 더한다."""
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


def run_fallback(s, pkg, shots, report, state):
    """Release(run-as 불가) 대체 경로(UTODO-0086 ②): 원격 없이 기동·생존·크래시·첫 화면만 확인한다."""
    report["remote_skipped"] = "run-as 불가(비 debuggable) — remote-control.json 은 앱 내부 폴더라 읽을 수 없어 menu.list·docs.open 생략"
    t0 = device_t0(s)
    comp = resolve_component(adb(s, "shell", "cmd", "package", "resolve-activity", "--brief", "-c", "android.intent.category.LAUNCHER", pkg)[1])
    if not comp:
        report["launch_fail"] = "LAUNCHER 활동을 찾지 못함(%s)" % pkg
        return
    state["started"] = True
    am = am_start_parse(adb(s, "shell", "am", "start", "-W", "-n", comp, timeout=90)[1])
    pid1 = adb(s, "shell", "pidof", pkg)[1].strip()
    time.sleep(ALIVE_SEC)
    pid2 = adb(s, "shell", "pidof", pkg)[1].strip()
    crashes = crash_lines(adb(s, "logcat", "-d", "-b", "crash", "-v", "epoch", timeout=60)[1], pkg, t0)
    report["fallback"] = {"mode": "am_start_pidof_logcat_uiautomator", "component": comp, "am_start": am, "pid_start": pid1,
                          "pid_after_%ds" % ALIVE_SEC: pid2, "crash_lines": crashes, "device_t0": t0}
    report["steps"].append({"name": "기동 확인(대체 경로)", "problems": fallback_problems(am, pid1, pid2, crashes), "raw": {"total_ms": am.get("total_ms")}})
    first_screen(s, pkg, shots, report)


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
    ra_rc, ra_out = adb(s, "shell", "run-as", pkg, "true")
    report["run_as_ok"] = run_as_ok(ra_rc, ra_out)
    report["run_as_fallback_used"] = not report["run_as_ok"]
    if not report["run_as_ok"]:
        report["run_as_probe"] = {"rc": ra_rc, "out": ra_out.strip()[:200]}
        return run_fallback(s, pkg, shots, report, state)
    rc_rel = "files/" + "/".join(host_identity.get("data.segments")) + "/remote-control.json"
    adb(s, "shell", "run-as", pkg, "rm", "-f", rc_rel)  # 지난 실행의 옛 토큰 파일(시험대 앱 데이터만) — install -r 뒤에도 남는다
    t, t0 = time.time(), device_t0(s)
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
    first_screen(s, pkg, shots, report)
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
    p = argparse.ArgumentParser(description="Fold5 실기기 스모크(설치·기동·첫 화면·menu.list·docs.open, Release 는 대체 경로)")
    p.add_argument("--serial", default=SERIAL)
    p.add_argument("--config", default="Debug", choices=("Debug", "Release"), help="--apk 를 생략했을 때 고를 빌드 구성")
    p.add_argument("--apk", default=None)
    p.add_argument("--out", default=DEFAULT_OUT)
    p.add_argument("--self-test", action="store_true")
    a = p.parse_args()
    if a.self_test:
        return self_test()
    a.apk = a.apk or host_identity.apk_path(a.config)
    if a.serial.startswith("emulator-"):
        print("에뮬레이터 금지: %s" % a.serial)
        return 2
    tools = android_tools.resolve()
    report, state = {"started": datetime.datetime.now().isoformat(timespec="seconds"), "serial": a.serial, "apk": a.apk, "config": a.config,
                     "package": host_identity.get("android.package"), "folded": False, "steps": [], "adb": ADB,
                     "adb_source": tools["adb_source"] if ADB == tools["adb"] else "override",
                     "env_adb_set": tools["env_adb_set"], "env_aapt2_set": tools["env_aapt2_set"]}, {}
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
