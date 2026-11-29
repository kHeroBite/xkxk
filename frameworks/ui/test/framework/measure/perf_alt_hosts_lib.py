# 웹·Fold5 기준판 교대 측정의 부품 — 패키지명 검증·출력 해석·교대 순서·트리 삭제와 외부 동작(archive·빌드·adb·headless Chromium)
import contextlib  # perf_alt_hosts.py 가 쓴다. 외부 동작은 HostOps 메서드로 분리해 자체 시험에서 가짜로 바꿔 끼운다
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
JUDGE = os.path.join(HERE, "..", "judge", "perf_regress_judge.py")
AWAY = os.path.join(UI, "test", "desktop", "measure", "pc_away_monitor.py")
sys.path.insert(0, os.path.join(UI, "tools"))
import host_identity  # noqa: E402 — 정체성 값 단일 출처(tools/host_identity.json)

CUR_PKG = host_identity.get("android.package")
PERFBASE_ID = "xkxk.frameworks.ui.testbed.perfbase"
FORBIDDEN_PKGS = tuple(host_identity.get("legacy.android_packages"))  # 옛 앱 — 설치·삭제·실행 금지(값은 host_identity.json)
REJECT_PORTS = (5180, 5220, 5242, 5791)
SERIAL = "R3CW70202FP"
ADB = os.environ.get("ADB", "/mnt/c/Program Files (x86)/Android/android-sdk/platform-tools/adb.exe")
METRIC = {"web": "web_startup_ms", "fold5": "fold5_total_time_ms"}


def check_package(pkg, current=CUR_PKG, expected=PERFBASE_ID):
    """기준판 APK 패키지명 검증. 옛 앱·현재 시험대 id 와 같으면 거부, 기대값(perfbase)과 다르면 거부."""
    if not pkg:
        return False, "패키지명을 읽지 못함"
    if pkg in FORBIDDEN_PKGS or pkg == current:
        return False, "거부: 기준판 패키지명 %s 가 옛 앱·현재 시험대 id(%s)와 같다" % (pkg, current)
    if pkg != expected:
        return False, "거부: 기준판 패키지명 %s 가 기대값 %s 와 다르다" % (pkg, expected)
    return True, "ok"


def parse_badging(out):
    m = re.search(r"package: name='([^']+)'", out or "")
    return m.group(1) if m else None


def parse_am_start(out):
    """am start -W 원문의 Status·LaunchState·Activity·TotalTime·WaitTime·ThisTime(시간은 정수)."""
    d = {k: v.strip() for k, v in re.findall(r"^(Status|LaunchState|Activity|TotalTime|WaitTime|ThisTime):[ \t]*(.*)$", out or "", re.M)}
    return {k: (int(v) if k.endswith("Time") and v.isdigit() else v) for k, v in d.items()}


def parse_total_time(out):
    m = re.search(r"^TotalTime:\s*(\d+)", out or "", re.M)
    return int(m.group(1)) if m else None


def plan_order(runs):
    # 두 판을 정확히 번갈아(B,T,B,T…) — seq 는 1부터
    return [("base" if i % 2 == 0 else "target", i + 1) for i in range(runs * 2)]


def port_ok(port):
    return isinstance(port, int) and 1024 < port < 65536 and port not in REJECT_PORTS


def remove_tree(tree, tries=20, wait=3.0):
    # Windows 쪽 핸들이 늦게 풀려 빈 폴더가 잠시 남을 수 있다 — 재시도 뒤 부재를 돌려준다
    for _ in range(tries):
        shutil.rmtree(tree, ignore_errors=True)
        if not os.path.exists(tree):
            return True
        time.sleep(wait)
    return not os.path.exists(tree)


def write_json(path, d):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def judge_inputs(samples, metric, base_commit, target_ref):
    """교대 표본 → perf_regress_judge 입력 형식 두 개(base·target)."""
    b = {"version": "base", "commit": base_commit, "samples": []}
    t = {"version": "target", "commit": target_ref, "samples": []}
    for s in samples:
        (b if s["version"] == "base" else t)["samples"].append({"seq": s["seq"], "metrics": {metric: s["value"]}})
    return b, t


def run_judge(base_path, target_path, pct, abs_items, out_path):
    cmd = ["python3", "-B", JUDGE, base_path, target_path, "--pct", str(pct), "--out", out_path]
    for x in abs_items or []:
        cmd += ["--abs", x]
    rc = subprocess.run(cmd, capture_output=True, text=True, timeout=60).returncode
    j = json.load(open(out_path, encoding="utf-8")) if os.path.exists(out_path) else {}
    return rc, j


def _serve(port, root):
    import http.server
    import socketserver

    class H(http.server.SimpleHTTPRequestHandler):
        extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map,
                              **{".wasm": "application/wasm", ".js": "text/javascript", ".mjs": "text/javascript",
                                 ".json": "application/json", ".dat": "application/octet-stream"})

        def translate_path(self, p):
            import posixpath
            import urllib.parse
            p = urllib.parse.unquote(p.split("?", 1)[0].split("#", 1)[0])
            parts = [x for x in posixpath.normpath(p).split("/") if x and x not in (".", "..")]
            return os.path.join(root.path or "/nonexistent", *parts)

        def log_message(self, *a):
            pass

    socketserver.TCPServer.allow_reuse_address = True
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class HostOps:
    """외부 동작 모음. 자체 시험은 이 클래스를 상속한 가짜로 바꾼다."""

    def __init__(self, a):
        self.a = a

    def away(self):
        p = subprocess.run(["python3", "-B", AWAY, "check", "--state", self.a.away_state], capture_output=True, text=True, timeout=30)
        return p.returncode, (p.stdout + p.stderr).strip()[-300:]

    def win_temp(self):
        w = subprocess.run(["cmd.exe", "/c", "echo %TEMP%"], capture_output=True, text=True, timeout=30, cwd="/mnt/c").stdout.strip()
        return subprocess.run(["wslpath", w], capture_output=True, text=True, timeout=30).stdout.strip()

    def resolve_commit(self, c):
        p = subprocess.run(["git", "-C", self.a.repo, "rev-parse", "--verify", c + "^{commit}"], capture_output=True, text=True, timeout=60)
        if p.returncode != 0:
            raise RuntimeError("기준 커밋 확인 실패: %s" % c)
        return p.stdout.strip()  # 캐시 키는 전체 sha(약칭·전체 표기가 달라도 같은 키)

    def archive(self, tree):
        g = subprocess.Popen(["git", "-C", self.a.repo, "archive", self.a.base_commit, "frameworks/ui"], stdout=subprocess.PIPE)
        t = subprocess.run(["tar", "-x", "-C", tree], stdin=g.stdout, timeout=600)
        g.stdout.close()
        if g.wait(timeout=60) != 0 or t.returncode != 0:
            raise RuntimeError("git archive|tar 실패 git=%s tar=%s" % (g.returncode, t.returncode))

    def remove_tree(self, tree):
        return remove_tree(tree)

    def build_base(self, tree, host):
        import perf_alt_hosts_cache as C  # 순환 import 를 피해 호출 시점에 부른다
        return C.build_base(tree, host)

    def wpath(self, p):
        return subprocess.run(["wslpath", "-w", p], capture_output=True, text=True, timeout=30).stdout.strip()

    def adb(self, *args, timeout=120):
        p = subprocess.run([ADB, "-s", SERIAL] + list(args), capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def device_ok(self):
        rc, out = self.adb("get-state", timeout=30)
        return rc == 0 and out.strip() == "device"

    def aapt_pkg(self, apk):
        cands = [os.environ.get("AAPT2", "")] + sorted(glob.glob("/mnt/c/Program Files (x86)/Android/android-sdk/build-tools/*/aapt2.exe"), reverse=True)
        exe = next((c for c in cands if c and os.path.exists(c)), None)
        if not exe:
            raise RuntimeError("aapt2 없음 — AAPT2 환경변수로 지정하라(패키지명 검증 없이 설치하지 않는다)")
        p = subprocess.run([exe, "dump", "badging", self.wpath(apk)], capture_output=True, text=True, timeout=120)
        return parse_badging(p.stdout)

    def installed(self, pkg):
        rc, out = self.adb("shell", "pm", "list", "packages", pkg)
        return ("package:%s" % pkg) in out.split()

    def install(self, apk):
        rc, out = self.adb("install", "-r", self.wpath(apk), timeout=600)
        if rc != 0 or "Success" not in out:
            raise RuntimeError("설치 실패 rc=%d %s" % (rc, out[-300:]))

    def uninstall(self, pkg):
        if pkg != PERFBASE_ID:  # perfbase 외 패키지는 지우지 않는다
            raise ValueError("perfbase 외 삭제 거부: %s" % pkg)
        return self.adb("uninstall", pkg)[0]

    settle_s = 1  # force-stop 뒤 안정 대기(자체 시험은 0)
    last_raw = None  # 직전 회차 am start -W 원문·해석(측정기가 표본에 붙인다)

    def pm_clear(self, pkg):
        if pkg not in (PERFBASE_ID, CUR_PKG):  # 시험대 앱·perfbase 만 — 옛 앱·그 밖 패키지는 데이터 삭제 거부
            raise ValueError("pm clear 거부: %s" % pkg)
        rc, out = self.adb("shell", "pm", "clear", pkg)
        if rc != 0 or "Success" not in out:
            raise RuntimeError("pm clear 실패 %s rc=%d %s" % (pkg, rc, out[-200:]))

    def resolve_activity(self, pkg):
        """런처 activity 컴포넌트(패키지/클래스). 출력이 비면 None(설치 확인·재시도는 perf_alt_hosts_retry.resolve_activities)."""
        rc, out = self.adb("shell", "cmd", "package", "resolve-activity", "--brief", "-c", "android.intent.category.LAUNCHER", pkg)
        comp = [ln.strip() for ln in out.splitlines() if "/" in ln][-1:]
        return comp[0] if comp else None

    def cold_start_ms(self, pkg):
        """회차마다 force-stop → (기본) pm clear 로 두 앱을 같은 상태(빈 데이터)로 맞춘 뒤 am start -W. TotalTime 을 돌려주고 원문은 last_raw."""
        if pkg in FORBIDDEN_PKGS:
            raise ValueError("옛 앱 실행 거부: %s" % pkg)
        self.adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
        comp = (getattr(self, "components", None) or {}).get(pkg) or self.resolve_activity(pkg)  # 측정기는 판마다 한 번 확인해 둔 값을 쓴다(D-18)
        if not comp:
            raise RuntimeError("실행 activity 를 찾지 못함: %s" % pkg)
        self.adb("shell", "am", "force-stop", pkg)
        clear = getattr(self.a, "pm_clear", True)
        if clear:
            self.pm_clear(pkg)
        time.sleep(self.settle_s)
        rc, out = self.adb("shell", "am", "start", "-W", "-n", comp, timeout=180)
        self.last_raw = dict(parse_am_start(out), rc=rc, pkg=pkg, pm_clear=bool(clear), raw=out.strip()[-800:])
        time.sleep(self.a.exit_after)
        self.adb("shell", "am", "force-stop", pkg)
        return parse_total_time(out)

    @contextlib.contextmanager
    def web_meter(self):
        """같은 포트·같은 서버로 번들 폴더만 바꿔 가며 잰다. 회차마다 새 브라우저 문맥(캐시·저장소 비공유)."""
        from playwright.sync_api import sync_playwright
        root = type("Root", (), {"path": None})()  # 서버가 읽는 현재 번들 폴더(회차마다 바꾼다)
        srv = _serve(self.a.port, root)
        try:
            with sync_playwright() as p:
                br = p.chromium.launch(headless=True)  # 사용자 Chrome 과 무관한 자체 headless Chromium
                try:
                    def measure(bundle):
                        root.path = bundle
                        ctx = br.new_context()
                        try:
                            pg = ctx.new_page()
                            t0 = time.perf_counter()
                            pg.goto("http://127.0.0.1:%d/?fresh" % self.a.port, wait_until="load", timeout=90000)
                            pg.wait_for_function("() => window.pdAutomation && window.pdAutomation.invoke", timeout=120000)
                            return round((time.perf_counter() - t0) * 1000, 1)
                        finally:
                            ctx.close()
                    yield measure
                finally:
                    br.close()
        finally:
            srv.shutdown()
            srv.server_close()


def self_test_cases(case):
    """perf_alt_hosts.py --self-test 가 부른다. adb 를 가짜로 바꿔 cold_start_ms 의 상태 맞춤 순서와 원문 보존을 확인한다."""
    out = {"resolve-activity": "priority=0\n%s/.Main\n" % PERFBASE_ID, "clear": "Success",
           "start": "Starting: Intent\nStatus: ok\nLaunchState: COLD\nActivity: x/.Main\nTotalTime: 900\nWaitTime: 950\nThisTime: 880\nComplete"}

    class FakeAdb(HostOps):
        settle_s = 0

        def adb(self, *args, timeout=120):
            self.seq.append(" ".join(args[1:3]))
            return 0, next((v for k, v in out.items() if k in args), "")

    for clear in (True, False):
        a = type("A", (), {"exit_after": 0, "pm_clear": clear})()
        g = FakeAdb(a)
        g.seq = []
        ms = g.cold_start_ms(PERFBASE_ID)
        steps = [s for s in g.seq if s in ("am force-stop", "pm clear", "am start")]
        want = ["am force-stop", "pm clear", "am start", "am force-stop"] if clear else ["am force-stop", "am start", "am force-stop"]
        case("fold5_cold_start_%s" % ("pm_clear" if clear else "no_pm_clear"), ms == 900 and steps == want
             and {k: g.last_raw.get(k) for k in ("Status", "TotalTime", "WaitTime", "ThisTime", "LaunchState", "pm_clear")}
             == {"Status": "ok", "TotalTime": 900, "WaitTime": 950, "ThisTime": 880, "LaunchState": "COLD", "pm_clear": clear}
             and "TotalTime: 900" in g.last_raw["raw"])
