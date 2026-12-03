# 별별UI dotnet new 템플릿 소비 시험 — 격리 hive 설치 → dotnet new xkxkui → 로컬 피드 격리 restore → build 를 돌려 AC-1120 증거를 남긴다(B21 A11)
"""template_smoke.py — dotnet new 템플릿 패키지(xkxk.frameworks.ui.templates) 소비 시험.

순서: 템플릿 판 대조 → 사용자 템플릿 캐시(%USERPROFILE%\\.templateengine) 스냅숏 →
`dotnet new install <nupkg> --debug:custom-hive <임시 hive>` → `dotnet new xkxkui -n SmokeApp --debug:custom-hive …` →
`dotnet restore --configfile <임시 nuget.config> --packages <새 임시 NUGET_PACKAGES> --no-http-cache` → `dotnet build -c Release --no-restore`(생성 파일 출력 켬) →
생성기 실동작 확인(XkxkUiManifest.g.cs 의 등록 호출·XKUIGEN 진단 0, a20 §9.11) →
사용자 템플릿 캐시 재스냅숏(달라지면 격리 실패) → 임시 폴더 삭제.

--debug:custom-hive 는 공식 문서에 없는 디버그 옵션이다(SDK 11.0.100 실측 동작, 출처는 a19 §5).
임시 작업 폴더는 영역 bin_pkg/template_smoke_<시각>(git 제외)이고 끝나면 지운다. 생성 프로젝트가 영역 props 를 물려받지 않게
빈 Directory.Build.props·targets 를 작업 폴더에 둔다(저장소 밖 소비 앱 모사). 웹 번들은 만들지 않는다.
빌드가 들어가므로 빌드 담당(obuild) 1명만 돌린다. 피드는 tools/pack_local.sh 로 먼저 만든다.

사용: python3 -B test/framework/measure/template_smoke.py [--feed artifacts/feed] [--out logs/b21/AC-1120.json] [--keep]
      python3 -B test/framework/measure/template_smoke.py --self-test
종료코드: 0 PASS, 1 FAIL, 2 입력 오류(피드·패키지 없음 등).
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DOTNET = os.environ.get("DOTNET_EXE", "/mnt/c/Program Files/dotnet/dotnet.exe")
TEMPLATE_ID = "xkxk.frameworks.ui.templates"
TEMPLATE_CSPROJ = os.path.join(ROOT, "templates", TEMPLATE_ID, "content", "xkxkui-app", "XkxkUiApp.csproj")
SRC_PROPS = os.path.join(ROOT, "src", "Directory.Build.props")
SHORT_NAME = "xkxkui"
APP_NAME = "SmokeApp"
EXPECT_FILES = [APP_NAME + ".csproj", "Program.cs", "AppModule.cs", os.path.join("Manifest", "app.xkxkui.json")]
GEN_PACKAGE = "xkxk.frameworks.ui.generators"
GEN_SOURCE = "XkxkUiManifest.g.cs"
GEN_COPY = os.path.join(ROOT, "logs", "b21", "raw", GEN_SOURCE)
_APP = APP_NAME.lower()
# 견본 매니페스트가 만들어야 하는 등록 호출(sourceName 의 소문자형이 ID 접두어가 된다)
GEN_EXPECT = ['commands.Add("%s.hello"' % _APP, 'menus.Add("%s.menu"' % _APP, 'menus.Add("%s.menu.hello"' % _APP,
              "o.Execute = AppModule.SayHello;", "AddDictionary("]
RAW_LOG = os.path.join(ROOT, "logs", "b21", "raw", "template_smoke.log")
NUGET_CONFIG = """<?xml version="1.0" encoding="utf-8"?>
<!-- template_smoke 임시 설정: 로컬 피드와 nuget.org 만 쓴다 -->
<configuration>
  <packageSources>
    <clear />
    <add key="xkxk-local" value="{feed}" />
    <add key="nuget.org" value="https://api.nuget.org/v3/index.json" />
  </packageSources>
</configuration>
"""
STOP_PROPS = "<!-- template_smoke 작업 폴더: 영역 Directory.Build.* 상속을 끊는 빈 파일 -->\n<Project />\n"


class InputError(Exception):
    pass


def read(p):
    with open(p, encoding="utf-8-sig") as f:
        return f.read()


def src_package_version(text):
    # src/Directory.Build.props 의 PackageVersion(첫 값)
    m = re.search(r"<PackageVersion>([^<]+)</PackageVersion>", text)
    return m.group(1).strip() if m else None


def template_ref_versions(text):
    # 견본 csproj 의 xkxk.* PackageReference 판 목록 {id: 판}
    return {m.group(1): m.group(2) for m in re.finditer(r'<PackageReference\s+Include="(xkxk\.[^"]+)"\s+Version="([^"]+)"', text)}


def template_package_version(refs):
    # 견본의 별별UI 패키지 판이 하나로 모이면 그 판, 비었거나 갈리면 None
    vals = set(refs.values())
    return vals.pop() if len(vals) == 1 else None


def nuspec_info(nupkg):
    # 템플릿 nupkg 의 nuspec id·version·packageType 이름 목록
    with zipfile.ZipFile(nupkg) as z:
        names = [n for n in z.namelist() if n.endswith(".nuspec") and "/" not in n]
        if len(names) != 1:
            return None
        x = z.read(names[0]).decode("utf-8-sig", "replace")
        content = sorted({n for n in z.namelist() if n.startswith("content/")})
    g = lambda t: (re.search(r"<%s>([^<]*)</%s>" % (t, t), x) or [None, None])[1]
    return {"id": g("id"), "version": g("version"), "package_types": re.findall(r'<packageType\s+name="([^"]+)"', x),
            "content_files": len(content), "has_template_json": any(n.endswith(".template.config/template.json") for n in content)}


def snapshot(folder):
    # 폴더 아래 파일의 (상대경로 → [크기, mtime]) — 사용자 템플릿 캐시 변경 감지용
    out = {}
    for base, _, files in os.walk(folder):
        for f in files:
            p = os.path.join(base, f)
            try:
                st = os.stat(p)
            except OSError:
                continue
            out[os.path.relpath(p, folder)] = [st.st_size, round(st.st_mtime, 3)]
    return out


def snapshot_diff(before, after):
    keys = sorted(set(before) | set(after))
    return [k for k in keys if before.get(k) != after.get(k)]


def generated_info(app_dir, log_text):
    # obj 아래 생성 파일을 찾아 기대 등록 호출 누락과 생성기 진단(XKUIGEN)을 모은다
    found = sorted(os.path.join(b, GEN_SOURCE) for b, _, fs in os.walk(os.path.join(app_dir, "obj")) if GEN_SOURCE in fs)
    text = read(found[0]) if found else ""
    return {"file": os.path.relpath(found[0], app_dir) if found else None, "source": text,
            "missing_calls": [x for x in GEN_EXPECT if x not in text],
            "diagnostics": sorted(set(re.findall(r"XKUIGEN\d{3}", log_text)))}


def judge(ev):
    # 증거 dict → (PASS 여부, 실패 사유 목록)
    why = []
    if not ev.get("version_match"):
        why.append("템플릿 견본 판 %s ≠ src PackageVersion %s" % (ev.get("template_package_version"), ev.get("src_package_version")))
    if not ev.get("nupkg_ok"):
        why.append("템플릿 nupkg 의 id·판·PackageType Template·template.json 확인 실패")
    for s in ev.get("steps", []):
        if s.get("rc") != 0:
            why.append("%s rc=%s" % (s.get("name"), s.get("rc")))
    if ev.get("missing_files"):
        why.append("생성 파일 누락 %s" % ev["missing_files"])
    if GEN_PACKAGE not in ev.get("template_refs", {}):
        why.append("견본이 생성기 패키지 %s 를 참조하지 않음" % GEN_PACKAGE)
    gen = ev.get("generator") or {}
    if not gen.get("file"):
        why.append("생성 파일 %s 없음" % GEN_SOURCE)
    if gen.get("missing_calls") != []:
        why.append("생성 등록 호출 누락 %s" % gen.get("missing_calls"))
    if gen.get("diagnostics") != []:
        why.append("생성기 진단 %s" % gen.get("diagnostics"))
    if not ev.get("template_cache_isolated"):
        why.append("템플릿 캐시 격리 실패(사용자 캐시 변경 %d건)" % len(ev.get("isolation", {}).get("user_cache_changed", [])))
    if not ev.get("builds"):
        why.append("restore·build 기록 없음")
    return (not why), why


def win(p):
    return subprocess.run(["wslpath", "-w", p], capture_output=True, text=True, check=True).stdout.strip()


def user_templateengine():
    r = subprocess.run(["cmd.exe", "/c", "echo %USERPROFILE%"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    prof = r.stdout.strip().replace("\r", "")
    p = subprocess.run(["wslpath", "-u", prof], capture_output=True, text=True).stdout.strip() if prof else ""
    return os.path.join(p, ".templateengine") if p else None


def run_step(name, args, log, env=None, timeout=900):
    t0 = time.time()
    with open(log, "a", encoding="utf-8") as f:
        f.write("\n# step %s: %s\n" % (name, " ".join(args)))
        f.flush()
        try:
            rc = subprocess.run(args, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, timeout=timeout).returncode
        except subprocess.TimeoutExpired:
            rc = 124
        f.write("# step %s rc=%s\n" % (name, rc))
    return {"name": name, "rc": rc, "sec": round(time.time() - t0, 1)}


def rm_tries(p, n):
    for _ in range(n):
        shutil.rmtree(p, ignore_errors=True)
        if not os.path.exists(p):
            return True
        time.sleep(2)
    return False


def kill_holders(p):
    # 이번 실행 작업 폴더 경로(시각이 붙어 이 실행에만 있는 경로)를 명령줄에 가진 Windows 프로세스만 끈다 — 남의 프로세스는 건드리지 않는다.
    # 예: Avalonia.BuildServices 가 분리 실행하는 'dotnet exec … Avalonia.BuildServices.Collector.dll'(opt-out 이 안 먹을 때의 안전망)
    w = win(p).replace("'", "''")
    ps = ("$p=Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine.Contains('%s') };"
          " $p | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; $_.ProcessId }" % w)
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=60)
    return [int(x) for x in r.stdout.split() if x.strip().isdigit()]


def rm_tree(p):
    # 2초 간격 6회 삭제 → 남으면 이 실행 경로를 잡은 프로세스만 정리 → 다시 6회. (남은 파일 수, 정리한 PID) 를 돌려준다
    if rm_tries(p, 6):
        return 0, []
    try:
        killed = kill_holders(p)
    except (OSError, subprocess.SubprocessError):
        killed = []
    if rm_tries(p, 6):
        return 0, killed
    return sum(len(fs) for _, _, fs in os.walk(p)), killed


def run(feed, out, keep):
    src_ver = src_package_version(read(SRC_PROPS))
    refs = template_ref_versions(read(TEMPLATE_CSPROJ))
    tpl_ver = template_package_version(refs)
    nupkg = os.path.join(feed, "%s.%s.nupkg" % (TEMPLATE_ID, src_ver))
    if not os.path.isfile(nupkg):
        raise InputError("템플릿 패키지 없음: %s (tools/pack_local.sh 먼저)" % nupkg)
    info = nuspec_info(nupkg) or {}
    ute = user_templateengine()
    if not ute:
        raise InputError("사용자 프로필 경로를 찾지 못함 — 격리 확인 불가라 실행하지 않는다")
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    work = os.path.join(ROOT, "bin_pkg", "template_smoke_" + ts)
    hive, gen, pkgs, http = (os.path.join(work, n) for n in ("hive", "out", "nuget-packages", "http-cache"))
    for d in (hive, gen, pkgs, http):
        os.makedirs(d, exist_ok=True)
    for n in ("Directory.Build.props", "Directory.Build.targets"):
        with open(os.path.join(work, n), "w", encoding="utf-8") as f:
            f.write(STOP_PROPS)
    cfg = os.path.join(work, "nuget.config")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write(NUGET_CONFIG.format(feed=win(feed)))
    os.makedirs(os.path.dirname(RAW_LOG), exist_ok=True)
    with open(RAW_LOG, "w", encoding="utf-8") as f:
        f.write("# template_smoke start %s feed=%s nupkg=%s work=%s\n" % (ts, feed, nupkg, work))
    # AVALONIA_TELEMETRY_OPTOUT: Avalonia.BuildServices 빌드 원격 수집을 끈다(패키지 README 39행). 이 작업은 빌드 중 'dotnet exec … Collector.dll' 을
    #   분리 프로세스로 띄우고(dll 문자열 실측) 그 프로세스가 임시 NUGET_PACKAGES 의 avalonia.buildservices 를 잡아 작업 폴더가 남았다(2026-12-03 residual=1)
    env = dict(os.environ, NUGET_PACKAGES=pkgs, NUGET_HTTP_CACHE_PATH=http, MSBUILDDISABLENODEREUSE="1", DOTNET_CLI_TELEMETRY_OPTOUT="1",
               AVALONIA_TELEMETRY_OPTOUT="1",
               WSLENV=":".join(x for x in (os.environ.get("WSLENV", ""), "NUGET_PACKAGES/p:NUGET_HTTP_CACHE_PATH/p:MSBUILDDISABLENODEREUSE:"
                                                                         "DOTNET_CLI_TELEMETRY_OPTOUT:AVALONIA_TELEMETRY_OPTOUT") if x))
    before = snapshot(ute)
    sdk = subprocess.run([DOTNET, "--version"], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout.strip()
    h = ["--debug:custom-hive", win(hive)]
    app_dir = os.path.join(gen, APP_NAME)
    proj = os.path.join(app_dir, APP_NAME + ".csproj")
    steps = [run_step("dotnet new install", [DOTNET, "new", "install", win(nupkg)] + h, RAW_LOG, env)]
    if steps[-1]["rc"] == 0:
        steps.append(run_step("dotnet new " + SHORT_NAME, [DOTNET, "new", SHORT_NAME, "-n", APP_NAME, "-o", win(app_dir)] + h, RAW_LOG, env))
    builds = []
    if steps[-1]["rc"] == 0:
        builds.append(run_step("restore", [DOTNET, "restore", win(proj), "--configfile", win(cfg), "--packages", win(pkgs), "--no-http-cache",
                                           "-nologo", "-nodeReuse:false"], RAW_LOG, env))
        if builds[-1]["rc"] == 0:
            builds.append(run_step("build", [DOTNET, "build", win(proj), "-c", "Release", "--no-restore", "-nologo", "-nodeReuse:false",
                                             "-p:UseSharedCompilation=false",
                                             "-p:EmitCompilerGeneratedFiles=true"], RAW_LOG, env))
    steps += builds
    gen_files = sorted(os.path.relpath(os.path.join(b, f), app_dir) for b, _, fs in os.walk(app_dir) for f in fs
                       if not os.path.relpath(b, app_dir).split(os.sep)[0] in ("bin", "obj"))
    with open(RAW_LOG, encoding="utf-8", errors="replace") as f:
        generator = generated_info(app_dir, f.read())
    source = generator.pop("source")
    if os.path.exists(GEN_COPY):
        os.remove(GEN_COPY)  # 지난 실행의 사본이 이번 증거로 읽히지 않게
    if source:
        with open(GEN_COPY, "w", encoding="utf-8") as f:
            f.write(source)
        generator["copy"] = GEN_COPY
    changed = snapshot_diff(before, snapshot(ute))
    hive_used = any(fs for _, _, fs in os.walk(hive))
    ev = {
        "sdk": sdk, "feed": feed, "template_package": os.path.basename(nupkg), "nuspec": info,
        "nupkg_ok": info.get("id") == TEMPLATE_ID and info.get("version") == src_ver and "Template" in info.get("package_types", [])
        and bool(info.get("has_template_json")),
        "src_package_version": src_ver, "template_package_version": tpl_ver, "template_refs": refs,
        "version_match": bool(tpl_ver) and tpl_ver == src_ver,
        "generator": generator, "short_name": SHORT_NAME, "generated_files": gen_files, "missing_files": [x for x in EXPECT_FILES if x not in gen_files],
        "isolation": {"method": "dotnet new --debug:custom-hive <임시 폴더>", "hive_used": hive_used,
                      "user_templateengine": ute, "user_cache_files": len(before), "user_cache_changed": changed[:20],
                      "nuget_packages": "새 임시 폴더(NUGET_PACKAGES·--packages), 실행 뒤 삭제", "no_http_cache": True,
                      "http_cache": "새 임시 폴더(NUGET_HTTP_CACHE_PATH)"},
        "template_cache_isolated": hive_used and not changed,
        "steps": steps, "builds": builds, "log": RAW_LOG, "work_dir": work,
    }
    ev["residual"], ev["cleanup_killed_pids"] = (0, []) if keep else rm_tree(work)
    ok, why = judge(ev)
    doc = {"id": "AC-1120", "result": "PASS" if ok else "FAIL", "generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
           "tool": "test/framework/measure/template_smoke.py", "evidence": ev, "fail_reasons": why}
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    print("template_smoke result=%s version=%s/%s isolated=%s steps=%s residual=%s out=%s"
          % (doc["result"], tpl_ver, src_ver, ev["template_cache_isolated"], ",".join("%s:%s" % (s["name"], s["rc"]) for s in steps), ev["residual"], out))
    for w in why:
        print("  FAIL:", w)
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="별별UI dotnet new 템플릿 소비 시험(AC-1120)")
    ap.add_argument("--feed", default=os.path.join(ROOT, "artifacts", "feed"))
    ap.add_argument("--out", default=os.path.join(ROOT, "logs", "b21", "AC-1120.json"))
    ap.add_argument("--keep", action="store_true", help="임시 작업 폴더를 지우지 않는다(조사용)")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        from template_smoke_selftest import self_test
        return self_test()
    try:
        return run(os.path.abspath(a.feed), os.path.abspath(a.out), a.keep)
    except InputError as e:
        print("template_smoke 입력 오류:", e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
