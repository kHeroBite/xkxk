# B14 확장점(문구·설정 페이지·독 패널·저장소) 런타임 스모크 — 원격 ext.info 의 실제 화면 상태를 B13 기준·시험대 표본과 대조한다(AC-441·442·443·446)
"""
사용: --host desktop [--conf Release](AC-446 기본값 불변) | --host desktop --extend(AC-442) | --host web --bundle <진단판 wwwroot> --extend(AC-441, 포트 5837)
  | --host android --extend [--serial R3CW70202FP] [--apk-conf Debug|Release(생략=최근)|--apk <경로>|--no-install](Fold5 — APK md5 → install -r → 설치본 md5 대조, 별도 파일) | --self-test
adb.exe 는 ADB 환경변수 → PATH → SDK 기본 경로 → WinGet platform-tools 순. 기본값 기준(D9·F4): git show 239e15f 의 Localization/<영역>.ko.json 12개 합집합 키(수 + 정렬 키 sha256).
키 sha256 = 정렬 키를 "\n" 으로 이은 UTF-8 의 SHA-256 소문자 16진(RemoteExtensionCommands.cs 와 같음). 표본 값은 시험대 TestbedExtensions.cs·TestbedDockPanel.axaml.cs·TestbedRecordingStore.cs 와 같다.
기동·정리는 customization_smoke.py 기동기 재사용(인자 이름만 testbed-extend — 이름은 tools/host_identity.json, 데스크톱 임시 --data-dir, adb shell 인자 shlex.quote, 자기 PID 만 정리).
읽는 원격 명령: ext.info·sys.open view=Settings·settings.esc. 금지 포트 5180·5220·5242·5791. rc: 0=PASS 1=FAIL 2=기동 실패 3=WAIT(가드 rc=9·기기 미연결) 4=포트 거부
"""
import argparse, datetime, hashlib, json, os, subprocess, sys, time  # noqa: E401

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
import customization_smoke as cs  # noqa: E402 — 호스트 기동기·예외(Wait·Launch·Reject) 재사용

REJECT = cs.REJECT
FLAG = "testbed-extend"
B13_COMMIT = "239e15f"
B13_AREAS = ("chrome", "common", "doc", "dock", "host", "log", "notify", "panel", "shell", "system", "sysview", "theme")
B13_KEY_COUNT = 1212
BUILTIN = ["xkxk.settings.appearance", "xkxk.settings.window", "xkxk.settings.language", "xkxk.settings.layout", "xkxk.settings.system"]
PAGE_ID, HIDDEN_ID = "testbed.extend.settings", "xkxk.settings.layout"  # TestbedExtensions.SettingsPageId·HiddenCategoryId(Order 600 → 맨 뒤)
EXTEND_ORDER = [k for k in BUILTIN if k != HIDDEN_ID] + [PAGE_ID]
PANEL_ID = "testbed.extend.panel"  # TestbedDockPanel.PanelId
EXT_KEYS = ("testbed.extend.settings.title", "testbed.extend.panel.title")  # TestbedExtensions.SettingsPageTitleKey·TestbedDockPanel.TitleKey
EXTRA_LANG, SOURCE_MARK = "ja", "testbed.extend.{lang}.json"
RECORD_STORE = "TestbedRecordingStore"
TOOL_COUNT = 3  # 기본 패널 3도구(B13)
ACS = {("desktop", False): "AC-446", ("desktop", True): "AC-442", ("web", True): "AC-441"}  # android 는 AC-443(재설치 포함)의 일부라 별도 파일

res = cs.res
SDK_ADB = "/mnt/c/Program Files (x86)/Android/android-sdk/platform-tools/adb.exe"  # 기존 measure 도구 기본값(smoke_fold5.py 등)
WINGET_ADB_GLOB = "/mnt/c/Users/*/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools*/platform-tools/adb.exe"


def resolve_adb():
    """ADB 환경변수(기존 관례) → PATH 의 adb.exe → SDK 기본 경로 → WinGet platform-tools 순. 못 찾으면 None."""
    import glob, shutil  # noqa: E401
    if os.environ.get("ADB"):
        return os.environ["ADB"]
    for c in [shutil.which("adb.exe"), SDK_ADB] + sorted(glob.glob(WINGET_ADB_GLOB)):
        if c and os.path.exists(c):
            return c
    return None


def file_md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def android_install(a, log):
    """AC-443 재설치: 로컬 APK md5 → install -r → 기기에 설치된 base.apk md5 대조. 결과 dict(불일치·실패는 Launch, 기기 없음은 Wait)."""
    import _paths
    _paths.add()
    import smoke_fold5 as sf
    import host_identity
    pkg, s = host_identity.get("android.package"), a.serial
    cands = [os.path.join(UI, host_identity.get("android.project_dir"), "bin", c, "net11.0-android", host_identity.get("android.apk_name")) for c in ([a.apk_conf] if a.apk_conf else ["Debug", "Release"])]
    apk = a.apk or max(cands, key=lambda p: os.path.getmtime(p) if os.path.isfile(p) else 0)  # 구성 미지정이면 가장 최근 빌드
    if not os.path.isfile(apk):
        raise cs.Launch("APK 없음: %s (--apk 또는 --apk-conf 확인)" % apk)
    if s.startswith("emulator-") or sf.device_state(sf.adb(None, "devices", timeout=30)[1], s) != "device":
        raise cs.Wait("기기 %s 미연결·미인증(에뮬레이터 금지)" % s)
    local = file_md5(apk)
    rc, out = sf.adb(s, "install", "-r", sf.win_path(apk), timeout=300)
    log("install -r rc=%d %s" % (rc, out.strip().splitlines()[-1:] if out.strip() else ""))
    rc_p, path_out = sf.adb(s, "shell", "pm", "path", pkg)
    paths = [ln.split(":", 1)[1].strip() for ln in path_out.splitlines() if ln.startswith("package:") and ln.strip().endswith("base.apk")]
    device = None
    if paths:
        rc_m, md5_out = sf.adb(s, "shell", "md5sum", paths[0])
        device = md5_out.split()[0] if rc_m == 0 and md5_out.split() else None
    info = {"apk": apk, "apk_md5": local, "device_md5": device, "install_rc": rc, "package": pkg}
    log("apk_md5=%s device_md5=%s" % (local, device))
    if rc != 0 or device != local:
        raise cs.Launch("재설치 확인 실패 install_rc=%d apk_md5=%s device_md5=%s" % (rc, local, device))
    return info


def key_sha(keys):
    return hashlib.sha256("\n".join(sorted(keys)).encode("utf-8")).hexdigest()


def b13_baseline():
    """239e15f 의 영역 ko 사전 12개 합집합 → {count, sha256, keys(set)}. git 실패면 RuntimeError."""
    keys = set()
    for area in B13_AREAS:
        p = subprocess.run(["git", "show", "%s:./src/xkxk.frameworks.ui.shell/Localization/%s.ko.json" % (B13_COMMIT, area)],
                           cwd=UI, capture_output=True, timeout=60)
        if p.returncode != 0:
            raise RuntimeError("git show %s %s.ko.json rc=%d %s" % (B13_COMMIT, area, p.returncode, p.stderr.decode("utf-8", "replace")[:200]))
        keys |= set(json.loads(p.stdout.decode("utf-8-sig")).keys())
    return {"count": len(keys), "sha256": key_sha(keys), "keys": keys}


def summarize(info):
    """ext.info 결과에서 판정·보고에 쓰는 값만 뽑는다. 키 sha 는 받은 키로 직접 계산(앱 값은 일치 확인용)."""
    loc, st, dk, sto = (info.get(k) or {} for k in ("loc", "settings", "dock", "storage"))
    keys = loc.get("koKeys")
    win = st.get("window")
    tools = [t for t in (dk.get("tools") or []) if isinstance(t, dict)]
    return {"keys": set(keys) if isinstance(keys, list) else None, "count": loc.get("koKeyCount"), "app_sha": loc.get("koKeySha256"),
            "sha": key_sha(keys) if isinstance(keys, list) else loc.get("koKeySha256"), "languages": loc.get("languages") or [],
            "sources": loc.get("sources") or [], "categoryIds": st.get("categoryIds"), "window": (win or {}).get("keys") if isinstance(win, dict) else None,
            "search": (win or {}).get("search") if isinstance(win, dict) else None, "rootReady": dk.get("rootReady"), "tools": tools,
            "layoutStore": sto.get("layoutStore"), "settingsStore": sto.get("settingsStore"), "layoutLibraryStore": sto.get("layoutLibraryStore"),
            "logSinks": sto.get("logSinks") or []}


def judge(info, base, extend):
    """info=ext.info 결과(dict 또는 None), base=b13_baseline(), extend=확장 모드 여부 → 판정 목록."""
    out = []
    def ck(name, ok, detail=""):
        out.append({"name": name, "pass": bool(ok), "detail": str(detail)[:300]})
    ck("ext.info 응답", isinstance(info, dict), info if not isinstance(info, dict) else "ok")
    if not isinstance(info, dict):
        return out
    s = summarize(info)
    ck("ko 키 목록 수신(keys=1)·키 수 일치", s["keys"] is not None and s["count"] == len(s["keys"]), "%s/%s" % (s["count"], None if s["keys"] is None else len(s["keys"])))
    ck("앱 sha256 = 받은 키로 계산한 sha256(앱이 해시 미지원이면 null 허용)", s["app_sha"] in (None, s["sha"]), "%s/%s" % (s["app_sha"], s["sha"]))
    ids = [t.get("id") for t in s["tools"]]
    ext_tools = [t for t in s["tools"] if t.get("extension")]
    ck("독 레이아웃 준비(rootReady)", s["rootReady"] is True, s["rootReady"])
    ck("기본 패널 도구 %d개 유지(확장 도구 제외)" % TOOL_COUNT, len(s["tools"]) - len(ext_tools) == TOOL_COUNT, ids)
    ck("설정 창이 열려 실제 Categories 를 읽음(검색어 없음)", s["window"] is not None and not s["search"], s["search"])
    if extend:
        ks = s["keys"] or set()
        ck("병합 ko 키 ⊇ B13 %d키 + 확장 키(%s)" % (base["count"], ",".join(EXT_KEYS)), base["keys"] <= ks and all(k in ks for k in EXT_KEYS), sorted(set(EXT_KEYS) - ks) or sorted(base["keys"] - ks)[:5])
        ck("추가 언어 %s 등록" % EXTRA_LANG, EXTRA_LANG in s["languages"], s["languages"])
        ck("문구 원본에 %s" % SOURCE_MARK, any(SOURCE_MARK in str(x) for x in s["sources"]), s["sources"])
        ck("설정 창 범주 = %s(%s 숨김·표본 페이지 맨 뒤)" % (EXTEND_ORDER, HIDDEN_ID), s["window"] == EXTEND_ORDER, s["window"])
        ck("레지스트리 categoryIds = 설정 창 범주", s["categoryIds"] == EXTEND_ORDER, s["categoryIds"])
        hit = [t for t in ext_tools if t.get("id") == PANEL_ID and t.get("panelId") == PANEL_ID]
        ck("독 트리에 확장 패널 %s(ExtensionPanelTool)" % PANEL_ID, len(hit) == 1, ext_tools)
        stores = [s["layoutStore"], s["settingsStore"], s["layoutLibraryStore"]]
        ck("저장소 3종(Layout·Settings·LayoutLibrary) = %s" % RECORD_STORE, stores == [RECORD_STORE] * 3, stores)
        ck("로그 싱크에 %s" % RECORD_STORE, RECORD_STORE in s["logSinks"], s["logSinks"])
    else:
        ck("B13 keys %d = 앱 ko 키 수" % base["count"], s["count"] == base["count"] and s["keys"] is not None and len(s["keys"]) == base["count"], "%s/%s" % (s["count"], base["count"]))
        ck("B13 정렬 키 sha256 일치", s["sha"] == base["sha256"], "%s/%s" % (s["sha"], base["sha256"]))
        ck("추가 언어 %s 없음" % EXTRA_LANG, EXTRA_LANG not in s["languages"], s["languages"])
        ck("확장 사전 원본 없음", not any(SOURCE_MARK in str(x) for x in s["sources"]), s["sources"])
        ck("설정 창 범주 = 내장 5개(B13 순서)", s["window"] == BUILTIN, s["window"])
        ck("레지스트리 categoryIds = 내장 5개", s["categoryIds"] == BUILTIN, s["categoryIds"])
        ck("확장 독 도구 없음", not ext_tools and PANEL_ID not in ids, ext_tools)
        ck("레이아웃 저장소가 호스트 기본(%s 아님)" % RECORD_STORE, s["layoutStore"] not in (None, RECORD_STORE), s["layoutStore"])
        ck("설정·라이브러리 저장소에 %s 없음" % RECORD_STORE, RECORD_STORE not in (s["settingsStore"], s["layoutLibraryStore"]), [s["settingsStore"], s["layoutLibraryStore"]])
        ck("로그 싱크에 %s 없음" % RECORD_STORE, RECORD_STORE not in s["logSinks"], s["logSinks"])
    return out


def collect(call, log):
    """설정 창을 연 뒤 ext.info(keys=1)를 읽는다. 창이 늦게 뜨면 최대 10초 다시 읽고, 끝에 설정 창을 닫는다(Esc)."""
    opened = call("sys.open", view="Settings")
    log("sys.open view=Settings ok=%s" % (isinstance(opened, dict) and opened.get("ok")))
    raw = None
    for _ in range(20):
        raw = call("ext.info", keys=True)
        r = res(raw)
        if isinstance(r, dict) and (r.get("settings") or {}).get("window") is not None and (r.get("dock") or {}).get("rootReady"):
            break
        time.sleep(0.5)
    call("settings.esc")
    return raw


def _adb_env_case():
    old, os.environ["ADB"] = os.environ.get("ADB"), "/x/adb.exe"
    hit = resolve_adb() == "/x/adb.exe"
    os.environ.pop("ADB") if old is None else os.environ.__setitem__("ADB", old)
    return hit


def self_test():
    keys = {"a.x", "b.y", "c.z"}
    base = {"count": 3, "sha256": key_sha(keys), "keys": keys}
    tools = [{"id": i, "extension": False} for i in ("Explorer", "Log", "Notifications")]
    def info(ks, langs, srcs, cats, tl, store, sinks, search=""):
        return {"loc": {"koKeys": sorted(ks), "koKeyCount": len(ks), "koKeySha256": key_sha(ks), "languages": langs, "sources": srcs},
                "settings": {"categoryIds": cats, "window": {"search": search, "keys": cats}}, "dock": {"rootReady": True, "tools": tl},
                "storage": {"layoutStore": store, "settingsStore": store, "layoutLibraryStore": store, "logSinks": sinks}}
    ext_tool = {"id": PANEL_ID, "extension": True, "panelId": PANEL_ID}
    plain = info(keys, ["ko", "en"], [], BUILTIN, tools, "FileLayoutStore", ["MemoryLogSink", "FileLogSink"])
    ext = info(keys | set(EXT_KEYS), ["ko", "en", "ja"], ["avares://x/testbed.extend.{lang}.json"], EXTEND_ORDER, tools + [ext_tool], RECORD_STORE, ["MemoryLogSink", RECORD_STORE])
    def mod(d, sec, key, val):  # 깊은 복사 뒤 한 값만 바꾼 변형
        x = json.loads(json.dumps(d))
        x[sec][key] = val
        return x
    leak = info(keys | {"testbed.extend.panel.title"}, ["ko", "en"], [], BUILTIN, tools, "FileLayoutStore", ["MemoryLogSink", "FileLogSink"])
    nohide = mod(ext, "settings", "window", {"search": "", "keys": BUILTIN + [PAGE_ID]})
    nopanel, closed = mod(ext, "dock", "tools", tools), mod(plain, "settings", "window", None)
    badsha, nullsha = mod(plain, "loc", "koKeySha256", "0" * 64), mod(plain, "loc", "koKeySha256", None)
    try:
        b13 = b13_baseline()
        b13_ok, b13_note = b13["count"] == B13_KEY_COUNT, "B13 keys=%d sha256=%s" % (b13["count"], b13["sha256"])
    except (RuntimeError, OSError, subprocess.SubprocessError, ValueError) as e:
        b13_ok, b13_note = False, str(e)
    ok = lambda d, e: all(c["pass"] for c in judge(d, base, e))  # noqa: E731
    cases = [("기본값 PASS", ok(plain, False)),
             ("확장 PASS", ok(ext, True)),
             ("기본 모드에 확장 키가 새면 FAIL", not ok(leak, False)),
             ("기본 상태를 확장 모드로 판정하면 FAIL", not ok(plain, True)),
             ("확장 상태를 기본 모드로 판정하면 FAIL", not ok(ext, False)),
             ("숨긴 범주가 보이면 FAIL", not ok(nohide, True)),
             ("확장 패널이 독 트리에 없으면 FAIL", not ok(nopanel, True)),
             ("앱 sha 불일치 FAIL·null 허용", not ok(badsha, False) and ok(nullsha, False)),
             ("설정 창이 닫혀 있으면 FAIL", not ok(closed, False)),
             ("응답 없음 FAIL", not ok(None, False)),
             ("adb 탐색: ADB 환경변수 우선", _adb_env_case()),
             ("key_sha 순서 무관", key_sha(["b", "a"]) == key_sha(["a", "b"]) == hashlib.sha256(b"a\nb").hexdigest()),
             ("B13 기준 git show 12개 합집합 = %d키 (%s)" % (B13_KEY_COUNT, b13_note), b13_ok)]
    print("\n".join(("PASS " if o else "FAIL ") + n for n, o in cases))
    rc = 0 if all(o for _, o in cases) else 1
    print("RESULT rc=%d self-test %d/%d %s" % (rc, sum(o for _, o in cases), len(cases), b13_note))
    return rc


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", choices=["web", "desktop", "android"])
    ap.add_argument("--extend", action="store_true", help="--testbed-extend 로 기동해 확장 표본을 판정(없으면 기본값 불변 판정)")
    ap.add_argument("--bundle")
    ap.add_argument("--port", type=int, default=5837)
    ap.add_argument("--conf", default="Release")
    ap.add_argument("--serial", default="R3CW70202FP")
    ap.add_argument("--apk", help="Android 재설치 APK(기본: android.project_dir/bin/<--apk-conf>/net11.0-android/android.apk_name)")
    ap.add_argument("--apk-conf", choices=["Debug", "Release"], help="생략하면 Debug·Release 중 가장 최근 APK")
    ap.add_argument("--no-install", action="store_true", help="Android 재설치(install -r·md5 대조) 생략")
    ap.add_argument("--by", default=os.environ.get("PD_SLOT_OWNER", "extension_smoke"))
    ap.add_argument("--out")
    ap.add_argument("--shots", default=os.path.join(UI, "logs", "b14", "shots"))
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.host or (a.host == "web" and not a.bundle):
        ap.error("--host 필요(web 은 --bundle)")
    if a.port in REJECT:
        print("RESULT rc=4 금지 포트 %d" % a.port)
        return 4
    mode = "extend" if a.extend else "default"
    ac = ACS.get((a.host, a.extend))
    out = a.out or os.path.join(UI, "logs", "b14", (ac or "extension_smoke_%s_%s" % (a.host, mode)) + ".json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = "python3 -B test/framework/measure/extension_smoke.py " + " ".join(sys.argv[1:])
    lines = []
    log = lambda m: (lines.append(m), print(m))  # noqa: E731
    report = {"id": ac or "extension_smoke", "host": a.host, "mode": mode, "at": datetime.datetime.now().isoformat(timespec="seconds"), "checks": [], "result": "FAIL"}
    rc, s, base = 1, None, None
    cs.FLAG = FLAG  # 기동기가 읽는 인자 이름(웹 ?testbed-extend · 데스크톱 --testbed-extend · Android pdargs.txt)
    try:
        base = b13_baseline()
        if a.host == "android":
            adb = resolve_adb()
            if not adb:
                raise cs.Wait("adb.exe 를 찾지 못함(ADB 환경변수·PATH·SDK·WinGet)")
            os.environ["ADB"] = adb
            import smoke_fold5 as sf  # 같은 모듈 객체를 customization_smoke.android_host 도 쓴다
            sf.ADB = adb
            log("ADB=%s" % adb)
            report["install"] = None if a.no_install else android_install(a, log)
        with {"web": cs.web_host, "desktop": cs.desktop_host, "android": cs.android_host}[a.host](a, log, a.extend) as (call, meta):
            raw = collect(call, log)
            info = res(raw)
            report["meta"], report["raw"] = meta, raw if not isinstance(info, dict) else dict(raw, result=dict(info, loc=dict(info.get("loc") or {}, koKeys="(생략)")))
            report["checks"] = judge(info, base, a.extend)
            s = summarize(info) if isinstance(info, dict) else None
        rc = 0 if report["checks"] and all(c["pass"] for c in report["checks"]) else 1
        report["result"] = "PASS" if rc == 0 else "FAIL"
    except cs.Wait as e:
        report["result"], report["reason"], rc = "WAIT", str(e), 3
    except cs.Launch as e:
        report["result"], report["reason"], rc = "FAIL", str(e), 2
    except cs.Reject:
        report["result"], report["reason"], rc = "FAIL", "금지 포트(5180·5220·5242·5791)", 4
    except RuntimeError as e:
        report["result"], report["reason"], rc = "FAIL", "B13 기준 추출 실패: %s" % e, 1
    cks = report["checks"]
    tools = [t.get("id") for t in s["tools"]] if s else None
    result_line = "RESULT rc=%d host=%s mode=%s keys=%s sha256=%s B13_keys=%s B13_sha256=%s settings=%s tools=%s layoutStore=%s logSinks=%s pass=%d/%d" % (
        rc, a.host, mode, s and s["count"], s and s["sha"], base and base["count"], base and base["sha256"],
        s and json.dumps(s["window"]), json.dumps(tools), s and s["layoutStore"], s and json.dumps(s["logSinks"]), sum(c["pass"] for c in cks), len(cks))
    inst = report.get("install")
    if inst:
        result_line += " install_rc=%d apk_md5=%s device_md5=%s" % (inst["install_rc"], inst["apk_md5"], inst["device_md5"])
    report["evidence"] = "명령: %s | %s | 실패: %s" % (cmd, result_line, "; ".join(c["name"] for c in cks if not c["pass"]) or report.get("reason") or "없음")
    report["log"] = lines[-40:]
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    for c in cks:
        print(("PASS " if c["pass"] else "FAIL ") + c["name"] + ("" if c["pass"] else "  → " + c["detail"]))
    print(result_line)
    print("result=%s out=%s" % (report["result"], out))
    return rc


if __name__ == "__main__":
    sys.exit(main())
