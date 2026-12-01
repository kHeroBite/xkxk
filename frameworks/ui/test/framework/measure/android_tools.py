# Android SDK 도구(adb·aapt2) 경로를 환경변수 → INFRA.md Android 절 → Windows SDK 기본 위치 순으로 찾는 공용 모듈(UTODO-0087)
"""
사용(모듈):
  import android_tools
  adb = android_tools.find_adb()        # 못 찾으면 None
  adb = android_tools.require_adb()     # 못 찾으면 RuntimeError(찾아본 곳 목록 포함)
  aapt2 = android_tools.find_aapt2()    # build-tools 의 가장 높은 판
  info = android_tools.resolve()        # {adb, aapt2, adb_source, aapt2_source, env_adb_set, env_aapt2_set, tried}
사용(명령): python3 -B android_tools.py [--json]  |  python3 -B android_tools.py --self-test (기기·SDK 없이, 1초 안)
탐색 순서:
  1. 환경변수 ADB·AAPT2(도구 파일 경로, WSL 경로 또는 Windows 경로)
  2. 환경변수 PD_ANDROID_SDK·ANDROID_HOME·ANDROID_SDK_ROOT(SDK 루트)
  3. INFRA.md(영역 루트) Android 줄에 적힌 SDK 위치(예 `%USERPROFILE%\\pd-android\\{sdk,jdk}`, `C:\\...\\sdk`)
  4. Windows 기본 위치: %LOCALAPPDATA%\\Android\\Sdk, C:\\Program Files (x86)\\Android\\android-sdk, C:\\Android\\sdk
adb 를 실행하지 않는다(경로만 정한다). cmd.exe 도 부르지 않는다(사용자 폴더는 USERPROFILE·USER 환경변수와 /mnt/c/Users 로 정한다).
"""
import argparse, functools, glob, json, os, re, sys, time  # noqa: E401

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
INFRA = os.path.join(UI, "INFRA.md")
ENV_SDK = ("PD_ANDROID_SDK", "ANDROID_HOME", "ANDROID_SDK_ROOT")
WIN_DEFAULTS = (r"%LOCALAPPDATA%\Android\Sdk", r"C:\Program Files (x86)\Android\android-sdk", r"C:\Android\sdk")
ADB_REL = ("platform-tools/adb.exe", "platform-tools/adb")
AAPT2_GLOB = ("build-tools/*/aapt2.exe", "build-tools/*/aapt2")


def to_wsl(p):
    """Windows 경로(C:\\a\\b)를 WSL 경로(/mnt/c/a/b)로. 이미 WSL 경로면 그대로."""
    p = (p or "").strip().strip('"').strip("`")
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p


def user_homes():
    """Windows 사용자 폴더 후보(WSL 경로). USERPROFILE → /mnt/c/Users/$USER → /mnt/c/Users/* 순."""
    out = []
    if os.environ.get("USERPROFILE"):
        out.append(to_wsl(os.environ["USERPROFILE"]))
    if os.environ.get("USER"):
        out.append("/mnt/c/Users/" + os.environ["USER"])
    out += sorted(d for d in glob.glob("/mnt/c/Users/*") if os.path.basename(d) not in ("Public", "Default", "All Users", "Default User"))
    return list(dict.fromkeys(out))


def expand_win(p, homes):
    """%USERPROFILE%·%LOCALAPPDATA% 를 사용자 폴더 후보마다 펼쳐 WSL 경로 목록으로."""
    if "%USERPROFILE%" in p or "%LOCALAPPDATA%" in p:
        rel = p.replace("%LOCALAPPDATA%", "%USERPROFILE%\\AppData\\Local").replace("%USERPROFILE%", "").replace("\\", "/")
        return [h.rstrip("/") + rel for h in homes]
    return [to_wsl(p)]


def infra_sdk_paths(text):
    """INFRA.md 본문에서 Android SDK 위치 문구를 뽑는다. `{sdk,jdk}` 묶음은 sdk 만 남긴다."""
    out = []
    for ln in (text or "").splitlines():
        if "android" not in ln.lower() and "sdk" not in ln.lower():
            continue
        for m in re.finditer(r"(%USERPROFILE%|%LOCALAPPDATA%|[A-Za-z]:)((?:\\[^\\`\s|,;)]+)+?)(?:\\\{([^}]*)\})?(?=[`\s|,;)]|$)", ln):
            base, rest, group = m.group(1), m.group(2), m.group(3)
            if group is not None:
                if "sdk" not in [g.strip() for g in group.split(",")]:
                    continue
                rest += "\\sdk"
            if "sdk" in rest.lower():
                out.append(base + rest)
    return list(dict.fromkeys(out))


def sdk_roots(infra_path=INFRA, homes=None):
    """(SDK 루트 WSL 경로, 출처) 후보 목록 — 탐색 순서 2·3·4."""
    homes = user_homes() if homes is None else homes
    out = [(to_wsl(os.environ[k]), "env:" + k) for k in ENV_SDK if os.environ.get(k)]
    try:
        with open(infra_path, encoding="utf-8-sig") as f:
            txt = f.read()
    except OSError:
        txt = ""
    for p in infra_sdk_paths(txt):
        out += [(r, "infra") for r in expand_win(p, homes)]
    for p in WIN_DEFAULTS:
        out += [(r, "default") for r in expand_win(p, homes)]
    seen, uniq = set(), []
    for r, s in out:
        if r not in seen:
            seen.add(r)
            uniq.append((r, s))
    return uniq


def _ver_key(path):
    v = os.path.basename(os.path.dirname(path))
    return [int(x) if x.isdigit() else -1 for x in re.split(r"[.\-]", v)]


def _locate(env_key, finder, infra_path):
    tried = []
    if os.environ.get(env_key):
        p = to_wsl(os.environ[env_key])
        tried.append(p)
        if os.path.isfile(p):
            return p, "env:" + env_key, tried
    for root, src in sdk_roots(infra_path):
        hit = finder(root)
        tried.append(root)
        if hit:
            return hit, src, tried
    return None, None, tried


def _adb_in(root):
    return next((os.path.join(root, r) for r in ADB_REL if os.path.isfile(os.path.join(root, r))), None)


def _aapt2_in(root):
    hits = [h for g in AAPT2_GLOB for h in glob.glob(os.path.join(root, g)) if os.path.isfile(h)]
    return sorted(hits, key=_ver_key, reverse=True)[0] if hits else None


@functools.lru_cache(maxsize=4)
def resolve(infra_path=INFRA):
    """adb·aapt2 경로와 출처. 같은 프로세스에서 한 번만 찾는다."""
    adb, adb_src, t1 = _locate("ADB", _adb_in, infra_path)
    aapt2, aapt2_src, t2 = _locate("AAPT2", _aapt2_in, infra_path)
    return {"adb": adb, "aapt2": aapt2, "adb_source": adb_src, "aapt2_source": aapt2_src,
            "env_adb_set": bool(os.environ.get("ADB")), "env_aapt2_set": bool(os.environ.get("AAPT2")),
            "tried": list(dict.fromkeys(t1 + t2))}


def find_adb(infra_path=INFRA):
    return resolve(infra_path)["adb"]


def find_aapt2(infra_path=INFRA):
    return resolve(infra_path)["aapt2"]


def _require(key, env_key, infra_path):
    r = resolve(infra_path)
    if not r[key]:
        raise RuntimeError("%s 없음 — %s 환경변수로 지정하거나 INFRA.md Android 절에 SDK 위치를 적어라(찾아본 곳: %s)"
                           % (key, env_key, ", ".join(r["tried"][:8])))
    return r[key]


def require_adb(infra_path=INFRA):
    return _require("adb", "ADB", infra_path)


def require_aapt2(infra_path=INFRA):
    return _require("aapt2", "AAPT2", infra_path)


def self_test():
    """파일 시스템·기기 없이 문자열 처리부만 확인한다."""
    t0 = time.time()
    assert to_wsl(r"C:\Users\u\pd-android\sdk") == "/mnt/c/Users/u/pd-android/sdk" and to_wsl("/mnt/c/x") == "/mnt/c/x"
    assert to_wsl('"D:\\A b\\sdk"') == "/mnt/d/A b/sdk"
    line = "- Android SDK·JDK 는 사용자 공간 `%USERPROFILE%\\pd-android\\{sdk,jdk}` 에 있다."
    assert infra_sdk_paths(line) == ["%USERPROFILE%\\pd-android\\sdk"], infra_sdk_paths(line)
    assert infra_sdk_paths("- Android: `C:\\Android\\sdk` 사용") == ["C:\\Android\\sdk"]
    assert infra_sdk_paths("- JDK `%USERPROFILE%\\pd-android\\{jdk}`") == [] and infra_sdk_paths("- 웹 `C:\\web\\root`") == []
    assert expand_win("%USERPROFILE%\\pd-android\\sdk", ["/mnt/c/Users/u"]) == ["/mnt/c/Users/u/pd-android/sdk"]
    assert expand_win("%LOCALAPPDATA%\\Android\\Sdk", ["/mnt/c/Users/u"]) == ["/mnt/c/Users/u/AppData/Local/Android/Sdk"]
    assert expand_win(r"C:\Program Files (x86)\Android\android-sdk", []) == ["/mnt/c/Program Files (x86)/Android/android-sdk"]
    vs = ["/s/build-tools/9.0.0/aapt2.exe", "/s/build-tools/37.0.0/aapt2.exe", "/s/build-tools/36.1.0-rc1/aapt2.exe"]
    assert sorted(vs, key=_ver_key, reverse=True)[0].endswith("37.0.0/aapt2.exe")
    saved = {k: os.environ.pop(k, None) for k in ENV_SDK + ("ADB", "AAPT2")}
    try:  # 환경변수가 맨 앞, INFRA 가 기본 위치보다 앞
        os.environ["PD_ANDROID_SDK"] = r"E:\sdk"
        roots = sdk_roots(os.devnull, homes=["/mnt/c/Users/u"])
        assert roots[0] == ("/mnt/e/sdk", "env:PD_ANDROID_SDK") and roots[-1][1] == "default", roots
    finally:
        for k, v in saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
    dt = time.time() - t0
    assert dt < 1.0, dt
    print("self-test OK (%.3fs)" % dt)
    return 0


def main():
    p = argparse.ArgumentParser(description="adb·aapt2 경로 탐색(환경변수 → INFRA.md → Windows 기본 위치)")
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    if a.self_test:
        return self_test()
    r = resolve()
    print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else "adb=%s (%s)\naapt2=%s (%s)" % (r["adb"], r["adb_source"], r["aapt2"], r["aapt2_source"]))
    return 0 if r["adb"] and r["aapt2"] else 1


if __name__ == "__main__":
    sys.exit(main())
