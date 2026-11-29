# 기준판 빌드·산출물 영속 캐시 — git archive 트리에서 기준판을 빌드하고 커밋·호스트·구성 키로 Windows %TEMP% 고정 폴더에 키당 1벌 보관해 재사용한다
"""
perf_alt_hosts.py(web·fold5)와 perf_baseline.py(desktop)가 쓴다(각 Runner·HostOps 의 build_base 는 이 모듈의 build_base 로 넘긴다).

캐시 폴더: <Windows %TEMP%>/xkxk_perfbase_cache/<커밋 12자>_<호스트>_<구성>_diag-<값>/{key.json, wwwroot/ | base.apk | app/ + exe.txt}
- desktop 은 Work 출력 폴더(bin/Work/net11.0)를 통째로 app/ 에 담고 실행 파일 이름을 exe.txt 에 적는다.
- 고정 경로다(회차별 새 이름을 만들지 않는다). 키당 1벌이고 전체 키 폴더는 CACHE_MAX 개까지(오래된 것부터 삭제).
- 재사용이 목적이라 측정이 끝나도 지우지 않는다(정리 대상 아님). 측정 끝에 지우는 것은 임시 트리 xkxk_b12_base_* 와 perfbase 앱뿐이다.
- 적중 조건: key.json 내용이 요청 키와 정확히 같고 산출물(wwwroot/index.html 또는 base.apk)이 있다. 어긋나면 재빌드해 덮어쓴다.
- key.json 은 산출물 복사가 끝난 뒤 마지막에 쓴다(중간 실패 시 키 없음 → 다음 실행에서 재빌드).
기준판 빌드
- 현재 저장소 빌드 잠금(logs/.build_Release.lock, build_lock.sh 와 같은 flock) 아래 Release·PdDiagnostics true 로 빌드한다. fold5 는 ApplicationId=perfbase.
- 25c31b6 의 build_android.sh 는 APK 를 옛 고정 이름으로 검사해 ApplicationId 를 바꾸면 rc=3(APK 누락)을 낸다.
  rc=3 이어도 컴파일 오류 0개이고 bin/Release/net11.0-android/*-Signed.apk 가 정확히 1개면 그 APK 로 진행한다(패키지명 aapt2 검증은 그대로).
- 실패하면 트리를 지우기 전에 빌드 로그를 logs/b12/perf_alt_hosts_base_build_<호스트>.log(고정 이름, 덮어씀)로 남긴다.
"""
import contextlib
import fcntl
import glob
import json
import os
import re
import shutil
import subprocess
import time
import uuid

import perf_alt_hosts_lib as L

CACHE_DIR, CACHE_MAX, CONF, DIAG = "xkxk_perfbase_cache", 4, "Release", "true"
LOG_KEEP_DIR = os.path.join(L.UI, "logs", "b12")
# 기준판 트리 전용: host_identity 키, 그 키가 없는 옛 커밋(25c31b6 등)에서 실행 프로젝트를 찾을 대상 프레임워크
BASE_TFM = {"web": ("browser.project_dir", "net11.0-browser"), "fold5": ("android.project_dir", "net11.0-android"),
            "desktop": ("desktop.project_dir", "net11.0")}
BUILD = {"web": ("build_browser.sh", [CONF]), "fold5": ("build_android.sh", [CONF, DIAG]), "desktop": ("build_desktop.sh", ["Work"])}


def cache_key(commit, host):
    return {"format": 1, "commit": commit, "host": host, "conf": BUILD[host][1][0], "diag": DIAG,
            "app_id": L.PERFBASE_ID if host == "fold5" else None}


def cache_paths(root, key):
    d = os.path.join(root, CACHE_DIR, "%s_%s_%s_diag-%s" % (key["commit"][:12], key["host"], key["conf"], key["diag"]))
    return d, os.path.join(d, {"fold5": "base.apk", "web": "wwwroot", "desktop": "app"}[key["host"]])


def lookup(root, key):
    """적중이면 산출물 경로(desktop 은 실행 파일), 아니면 None."""
    d, art = cache_paths(root, key)
    try:
        same = json.load(open(os.path.join(d, "key.json"), encoding="utf-8")) == key
        if key["host"] == "desktop":
            art = os.path.join(art, open(os.path.join(d, "exe.txt"), encoding="utf-8").read().strip())
    except (OSError, ValueError):
        return None
    ok = os.path.isfile(os.path.join(art, "index.html")) if key["host"] == "web" else os.path.isfile(art)
    return art if same and ok else None


def store(root, key, built):
    d, art = cache_paths(root, key)
    L.remove_tree(d, tries=5, wait=1)
    os.makedirs(d)
    if key["host"] == "desktop":  # 실행 파일이 든 출력 폴더 전체를 담는다
        shutil.copytree(os.path.dirname(built), art)
        with open(os.path.join(d, "exe.txt"), "w", encoding="utf-8") as f:
            f.write(os.path.basename(built))
        art = os.path.join(art, os.path.basename(built))
    else:
        (shutil.copy2 if key["host"] == "fold5" else shutil.copytree)(built, art)
    L.write_json(os.path.join(d, "key.json"), key)
    prune(os.path.join(root, CACHE_DIR), CACHE_MAX)
    return art


def prune(top, keep):
    ds = sorted((os.path.join(top, n) for n in os.listdir(top)), key=os.path.getmtime, reverse=True)
    for x in ds[keep:]:
        L.remove_tree(x, tries=5, wait=1)


def obtain_base(a, ops, res):
    """기준판 산출물 경로. 캐시 적중이면 그대로, 아니면 임시 트리(git archive)에서 빌드해 캐시에 넣고 트리를 반드시 지운다."""
    root = ops.win_temp()
    key = cache_key(ops.resolve_commit(a.base_commit), a.host)
    art = lookup(root, key)
    res.update(cache_key=key, cache="hit" if art else "miss", cache_dir=cache_paths(root, key)[0])
    if art:
        return art
    tree = os.path.join(root, "xkxk_b12_base_" + uuid.uuid4().hex[:8])
    os.makedirs(tree)
    res.update(base_tree_wsl=tree, base_tree_removed=False)
    L.write_json(a.out, res)  # 트리 생성 직후 위치를 먼저 남긴다(강제 종료 대비)
    try:
        ops.archive(tree)
        return store(root, key, ops.build_base(tree, a.host))
    finally:
        res["base_tree_removed"] = ops.remove_tree(tree)
        L.write_json(a.out, res)


def base_project_dir(tree, host):
    """기준판 트리 전용(현재판에는 쓰지 않는다). 트리 자신의 host_identity.json 키가 있으면 그 값,
    없으면(25c31b6 처럼 host_identity 이전 커밋) 트리의 src·testbed 에서 대상 프레임워크 + OutputType Exe 인 csproj 가 정확히 하나일 때 그 폴더."""
    ui = os.path.join(tree, "frameworks", "ui")
    key, tfm = BASE_TFM[host]
    hp = os.path.join(ui, "tools", "host_identity.json")
    rel = json.load(open(hp, encoding="utf-8-sig")).get(key) if os.path.exists(hp) else None
    if rel:
        d = os.path.join(ui, *rel.split("/"))
    else:
        hits = []
        for cp in glob.glob(os.path.join(ui, "src", "*", "*.csproj")) + glob.glob(os.path.join(ui, "testbed", "*", "*.csproj")):
            t = open(cp, encoding="utf-8-sig", errors="replace").read()
            if "<TargetFramework>%s</TargetFramework>" % tfm in t and re.search(r"<OutputType>(Win)?Exe</OutputType>", t):
                hits.append(os.path.dirname(cp))
        if len(hits) != 1:
            raise RuntimeError("기준판 %s 실행 프로젝트를 하나로 특정하지 못함: %s" % (tfm, hits))
        d = hits[0]
    if not os.path.isdir(d):
        raise RuntimeError("기준판 실행 프로젝트 폴더 없음: %s" % d)
    return d


def base_exe_name(tree, d):
    """기준판 트리 전용 데스크톱 실행 파일 이름. 트리의 host_identity desktop.exe_name, 없으면 csproj(정확히 1개)의 AssemblyName, 그것도 없으면 프로젝트 이름."""
    hp = os.path.join(tree, "frameworks", "ui", "tools", "host_identity.json")
    name = json.load(open(hp, encoding="utf-8-sig")).get("desktop.exe_name") if os.path.exists(hp) else None
    if name:
        return name
    cps = glob.glob(os.path.join(d, "*.csproj"))
    if len(cps) != 1:
        raise RuntimeError("기준판 데스크톱 csproj 를 하나로 특정하지 못함: %s" % cps)
    m = re.search(r"<AssemblyName>\s*([^<\s]+)\s*</AssemblyName>", open(cps[0], encoding="utf-8-sig", errors="replace").read())
    return (m.group(1) if m else os.path.splitext(os.path.basename(cps[0]))[0]) + ".exe"


@contextlib.contextmanager
def build_lock(conf="Release", wait_s=1800):
    """현재 저장소 빌드 잠금(build_lock.sh 와 같은 파일·flock)을 잡는다 — obuild 와 겹치지 않게."""
    os.makedirs(os.path.join(L.UI, "logs"), exist_ok=True)
    f = open(os.path.join(L.UI, "logs", ".build_%s.lock" % conf), "w")
    try:
        t0 = time.time()
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.time() - t0 > wait_s:
                    raise RuntimeError("빌드 잠금 대기 초과(%d초)" % wait_s)
                time.sleep(5)
        yield
    finally:
        f.close()


def build_accepted(host, rc, log_text, n_apk):
    """컴파일 오류 0개가 전제. rc=0 이면 통과, fold5 의 rc=3(옛 고정 이름 APK 검사 실패)은 Signed APK 가 정확히 1개일 때만 통과."""
    clean = "오류 0개" in log_text or "0 Error(s)" in log_text
    return clean and (rc == 0 or (host == "fold5" and rc == 3 and n_apk == 1))


def _run_script(cmd, env):
    with build_lock("Release"):
        return subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=2400).returncode


def build_base(tree, host, runner=_run_script, keep_dir=LOG_KEEP_DIR):
    """기준판 빌드. 웹은 wwwroot 폴더, Fold5 는 Signed APK, desktop 은 Work 출력의 실행 파일 경로를 돌려준다. 실패하면 로그를 keep_dir 고정 이름으로 남기고 예외."""
    ui = os.path.join(tree, "frameworks", "ui")
    sh, args = BUILD[host]
    log = os.path.join(tree, "build_base_%s.log" % host)
    # 빌드 서버·노드 재사용을 끈다 — 상주 MSBuild·VBCSCompiler 가 임시 트리 폴더를 잡고 있으면 finally 삭제가 늦어진다
    props = "-p:UseSharedCompilation=false -nodeReuse:false"
    if host == "fold5":
        props = "-p:ApplicationId=%s %s" % (L.PERFBASE_ID, props)
    env = dict(os.environ, BUILD_LOG=log, PD_EXTRA_PROPS=props, PD_DIAG=DIAG, PD_OUT_NAME="Work")  # 캐시 키와 일치(PD_OUT_NAME 은 build_desktop 만 읽는다)
    rc = runner(["bash", os.path.join(ui, "tools", sh)] + args, env)
    txt = open(log, encoding="utf-8", errors="replace").read() if os.path.exists(log) else ""
    out, apks = None, []
    try:
        d = base_project_dir(tree, host)
        if host == "desktop":
            out = os.path.join(d, "bin", "Work", "net11.0", base_exe_name(tree, d))
        elif host == "web":
            out = os.path.join(d, "bin", CONF, "net11.0-browser", "publish", "wwwroot")
        else:
            apks = sorted(glob.glob(os.path.join(d, "bin", CONF, "net11.0-android", "*-Signed.apk")))
            out = apks[0] if len(apks) == 1 else None
    except RuntimeError as e:  # 폴더·실행 파일 이름을 못 찾아도 로그는 남기고 실패로 끝낸다
        txt = "# %s\n%s" % (e, txt)
    ok = build_accepted(host, rc, txt, len(apks)) and out and os.path.exists(os.path.join(out, "index.html") if host == "web" else out)
    if not ok:
        os.makedirs(keep_dir, exist_ok=True)
        kept = os.path.join(keep_dir, "perf_alt_hosts_base_build_%s.log" % host)
        with open(kept, "w", encoding="utf-8") as f:
            f.write("# rc=%s apks=%s\n%s" % (rc, apks, txt))
        raise RuntimeError("기준판 %s 빌드 실패 rc=%s apk=%d개 로그=%s %s" % (host, rc, len(apks), kept, txt[-300:]))
    return out


def build_profile(folder, conf=None):
    """실행 폴더의 빌드 구성. conf 는 지정값 또는 경로 …/bin/<구성>/net11.0 의 <구성>, bench 는 벤치 차트 dll 유무(PdBench).
    PdDiagnostics 는 파일로 판별하지 않고 기동 때 --perf-out 산출 여부로 확인한다(diag_check)."""
    p = os.path.normpath(folder).split(os.sep)
    conf = conf or (p[-2] if len(p) >= 3 and p[-3] == "bin" else None)
    names = os.listdir(folder) if os.path.isdir(folder) else []
    return {"conf": conf, "bench": any(re.match(r"(scottplot|livechartscore|procharts)", n.lower()) for n in names)}


def profiles_match(b, t):
    if not t["conf"]:
        return False, "현재판 구성을 알 수 없음(경로가 …/bin/<구성>/net11.0 아님) — --target-conf 로 지정하라"
    if b != t:
        return False, "구성 불일치 — 기준판 %s · 현재판 %s (같은 구성·PdBench 로 빌드한 현재판이 필요)" % (b, t)
    return True, "ok"


def self_test_cases(case):
    """perf_alt_hosts.py --self-test 가 부른다. 빌드 스크립트·잠금 없이 가짜 트리와 가짜 runner 로 확인한다."""
    import tempfile
    with tempfile.TemporaryDirectory() as td:  # 기준판 트리 전용 폴더 찾기 — host_identity 없는 옛 커밋은 csproj(TFM+Exe) 하나로 특정
        ui = os.path.join(td, "frameworks", "ui")
        for rel, tfm, kind in (("src/app_b", "net11.0-browser", "Exe"), ("src/host_b", "net11.0-browser", "Library"), ("src/app_a", "net11.0-android", "Exe")):
            os.makedirs(os.path.join(ui, rel))
            open(os.path.join(ui, rel, "p.csproj"), "w").write("<TargetFramework>%s</TargetFramework><OutputType>%s</OutputType>" % (tfm, kind))
        hit = base_project_dir(td, "web") == os.path.join(ui, "src", "app_b") and base_project_dir(td, "fold5") == os.path.join(ui, "src", "app_a")
        out_dir = os.path.join(ui, "src", "app_a", "bin", CONF, "net11.0-android")
        keep = os.path.join(td, "keep")

        def fake(rc, n_apk, log_text="빌드했습니다. 경고 0개 오류 0개"):
            def runner(cmd, env):
                L.remove_tree(out_dir, tries=1, wait=0)
                os.makedirs(out_dir)
                for i in range(n_apk):
                    open(os.path.join(out_dir, "p%d-Signed.apk" % i), "w").write("x")
                open(env["BUILD_LOG"], "w", encoding="utf-8").write(log_text)
                runner.cmd, runner.env = cmd, env
                return rc
            return runner

        def attempt(r):
            try:
                return build_base(td, "fold5", runner=r, keep_dir=keep)
            except RuntimeError as e:
                return e

        r = fake(3, 1)
        got = attempt(r)
        case("build_rc3_one_apk_accepted", got == os.path.join(out_dir, "p0-Signed.apk") and r.cmd[-2:] == [CONF, DIAG]
             and ("ApplicationId=%s" % L.PERFBASE_ID) in r.env["PD_EXTRA_PROPS"] and not os.path.exists(keep))
        kept = os.path.join(keep, "perf_alt_hosts_base_build_fold5.log")
        bad = [isinstance(attempt(fake(*x)), RuntimeError) and os.path.isfile(kept) and "rc=%d" % x[0] in open(kept, encoding="utf-8").read()
               for x in ((3, 2), (3, 0), (1, 1), (0, 1, "오류 2개"))]
        case("build_rejects_and_keeps_log", all(bad) and os.listdir(keep) == ["perf_alt_hosts_base_build_fold5.log"]
             and not build_accepted("web", 3, "오류 0개", 1) and build_accepted("fold5", 0, "0 Error(s)", 1))
        for rel, kind, asm in (("src/app_d", "WinExe", "<AssemblyName>base_d</AssemblyName>"), ("src/lib_d", "Library", "")):  # host_identity 없는 옛 데스크톱
            os.makedirs(os.path.join(ui, rel))
            open(os.path.join(ui, rel, "x.csproj"), "w").write("<OutputType>%s</OutputType><TargetFramework>net11.0</TargetFramework>%s" % (kind, asm))
        dd = os.path.join(ui, "src", "app_d")

        def desk_runner(cmd, env):
            od = os.path.join(dd, "bin", "Work", "net11.0")
            os.makedirs(od, exist_ok=True)
            for n in ("base_d.exe", "base_d.dll"):
                open(os.path.join(od, n), "w").write("x")
            open(env["BUILD_LOG"], "w", encoding="utf-8").write("오류 0개")
            desk_runner.cmd, desk_runner.env = cmd, env
            return 0
        exe = build_base(td, "desktop", runner=desk_runner, keep_dir=keep)
        key = cache_key("d" * 40, "desktop")
        cached = store(os.path.join(td, "croot"), key, exe)
        case("desktop_base_exe_and_cache", base_project_dir(td, "desktop") == dd and base_exe_name(td, dd) == "base_d.exe"
             and exe == os.path.join(dd, "bin", "Work", "net11.0", "base_d.exe") and desk_runner.cmd[-1] == "Work"
             and desk_runner.env["PD_OUT_NAME"] == "Work" and key["conf"] == "Work" and lookup(os.path.join(td, "croot"), key) == cached
             and os.path.basename(cached) == "base_d.exe" and os.path.isfile(os.path.join(os.path.dirname(cached), "base_d.dll")))
        os.makedirs(os.path.join(ui, "tools"))
        L.write_json(os.path.join(ui, "tools", "host_identity.json"), {"browser.project_dir": "src/host_b", "desktop.exe_name": "hi.exe"})
        case("desktop_exe_from_tree_identity", base_exe_name(td, dd) == "hi.exe")
        case("base_project_dir_tree_only", hit and base_project_dir(td, "web") == os.path.join(ui, "src", "host_b"))
