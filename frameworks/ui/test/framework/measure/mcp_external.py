# 사내 피드에 게시된 MCP 도구를 저장소 밖 Windows 임시 폴더에서 dotnet dnx 로 실측하고, 게시판 실행 파일로 mcp_smoke 를 돌리는 재사용 측정기(B25 D-B25-5, 토큰은 환경변수 참조만)
"""사용(영역 루트 기준):
  python3 -B test/framework/measure/mcp_external.py [--version V] [--infra INFRA.md] [--skip-smoke]
  python3 -B test/framework/measure/mcp_external.py --self-test
절차: Windows %TEMP% 아래 임시 폴더(work·packages·tool)를 만들고, work 에 nuget.config(feed_config.build_config, 비밀번호 자리는
      %XKXK_FEED_READ_TOKEN% 환경변수 참조)를 둔다. NUGET_PACKAGES 를 그 임시 packages 로 격리해(WSLENV 로 전달)
      `dotnet dnx xkxk.frameworks.ui.mcp@<판> --yes --configfile nuget.config` 를 띄워 initialize·tools/list·get_version_info·
      validate_manifest(깨진 JSON)·search_docs("판 호환" → docs/10 적중)를 JSON-RPC 로 실측한다 → logs/b24/mcp_external.json(AC-1413 스키마
      + docs_hit + nuget_packages_isolated). 이어 같은 격리로 `dotnet tool install --tool-path <임시 tool>` 한 실행 파일로
      mcp_smoke.py --all --exe <그 파일> --no-build --json logs/b25/mcp_smoke_published.json 을 돌린다. 임시 폴더는 finally 로 지운다.
저장소 밖 근거: git -C <work> rev-parse --show-toplevel 의 rc(≠0) 와 work 위쪽 폴더의 nuget.config·Directory.*·global.json 목록(빈 목록).
rc: 0 실측·스모크 PASS · 1 FAIL · 2 실행 불가(임시 폴더·dotnet) · 3 자격증명 없음(WAIT_USER_ACTION).
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "test", "framework", "judge"))
import feed_config as FC  # noqa: E402
import mcp_smoke as MS  # noqa: E402 — JSON-RPC Server·도구 목록·DOTNET 경로 재사용

PKG = "xkxk.frameworks.ui.mcp"
OUT_JSON = os.path.join(ROOT, "logs", "b24", "mcp_external.json")
SMOKE_JSON = os.path.join(ROOT, "logs", "b25", "mcp_smoke_published.json")
ANCESTOR_NAMES = ("nuget.config", "NuGet.Config", "NuGet.config", "Directory.Build.props", "Directory.Build.targets",
                  "Directory.Packages.props", "global.json")
TOKEN_ENV, DOCS_QUERY, DOCS_WANT = "XKXK_FEED_READ_TOKEN", "판 호환", "10_판_호환_변경기록"
PASS_ENV = (TOKEN_ENV, "NUGET_PACKAGES", "DOTNET_CLI_TELEMETRY_OPTOUT", "DOTNET_NOLOGO")


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def version_of(root=ROOT):
    t = open(os.path.join(root, "src", "Directory.Build.props"), encoding="utf-8").read()
    m = re.search(r"<PackageVersion>\s*([^<\s]+)\s*</PackageVersion>", t)
    return m.group(1) if m else ""


def win_temp():
    """Windows %TEMP% 의 WSL 경로(저장소 밖). cmd.exe 는 /mnt/c 에서 띄워 UNC 경고를 피한다."""
    p = subprocess.run(["cmd.exe", "/d", "/c", "echo %TEMP%"], cwd="/mnt/c", capture_output=True, text=True, timeout=30)
    win = (p.stdout.strip().splitlines() or [""])[-1].strip()
    q = subprocess.run(["wslpath", "-u", win], capture_output=True, text=True, timeout=20) if win else None
    return q.stdout.strip() if q and q.returncode == 0 else ""


def ancestors(d):
    """d 의 위쪽 폴더(자기 제외)에 있는 NuGet·MSBuild 설정 파일 목록 — 비어 있어야 저장소·사용자 설정에 끌려가지 않는다."""
    out, cur = [], os.path.dirname(os.path.abspath(d))
    while True:
        out += [os.path.join(cur, n) for n in ANCESTOR_NAMES if os.path.isfile(os.path.join(cur, n))]
        nxt = os.path.dirname(cur)
        if nxt == cur:
            return sorted(set(out))
        cur = nxt


def make_env(token, pkgs_win, base=None):
    env = dict(os.environ if base is None else base)
    env.update({TOKEN_ENV: token, "NUGET_PACKAGES": pkgs_win, "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1"})
    have = [x for x in env.get("WSLENV", "").split(":") if x and x.split("/")[0] not in PASS_ENV]
    env["WSLENV"] = ":".join(have + list(PASS_ENV))
    return env


def docs_hit(results):
    docs = [str(h.get("doc")) for h in results or [] if isinstance(h, dict)]
    return {"query": DOCS_QUERY, "docs": docs, "ok": any(DOCS_WANT in d for d in docs)}


def probe(cmd, cwd, env, timeout=240):
    """dnx 로 띄운 서버와 JSON-RPC 실측 → 결과 dict(rc 는 finalize 가 정한다)."""
    d = {"command": " ".join(cmd[1:]), "stdout_noise": []}
    s = MS.Server.__new__(MS.Server)
    s.p = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    s.n, s.noise = 0, []
    dog = threading.Timer(timeout, s.p.kill)
    dog.start()
    t0 = time.time()
    try:
        init = s.call("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "mcp_external", "version": "1"}})
        info = init.get("result", {}).get("serverInfo", {})
        d["initialize"] = {"name": info.get("name"), "version": info.get("version")}
        s.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        d["tools"] = [t["name"] for t in s.call("tools/list", {}).get("result", {}).get("tools", [])]
        _, gv = s.tool("get_version_info", {})
        d["get_version_info"] = {"version": (gv or {}).get("version")}
        _, vm = s.tool("validate_manifest", {"json": MS.BROKEN})
        d["validate_manifest_broken"] = MS.codes(vm)
        _, sd = s.tool("search_docs", {"query": DOCS_QUERY, "limit": 5})
        d["docs_hit"] = docs_hit(sd)
    except (RuntimeError, OSError, ValueError, KeyError, TypeError) as e:
        d["error"] = f"{type(e).__name__}: {e}"[:300]
    finally:
        dog.cancel()
        s.close()
        d["stdout_noise"] = s.noise
        d["elapsed_s"] = round(time.time() - t0, 1)
    return d


def finalize(d, ver):
    """판정: 서버 이름·도구 6종·판·깨진 JSON 진단·docs/10 적중·stdout 오염 0·저장소 밖·격리 캐시."""
    chk = d.get("outside_repo_check") or {}
    d["outside_repo"] = isinstance(chk.get("rc"), int) and chk["rc"] != 0 and d.get("ancestor_configs") == []
    ok = ((d.get("initialize") or {}).get("name") == "xkxkui-mcp" and sorted(d.get("tools") or []) == sorted(MS.TOOLS)
          and (d.get("get_version_info") or {}).get("version") == ver and "XKUIGEN001" in (d.get("validate_manifest_broken") or [])
          and (d.get("docs_hit") or {}).get("ok") is True and not d.get("stdout_noise") and not d.get("error") and d["outside_repo"]
          and (d.get("nuget_packages_isolated") or {}).get("ok") is True)
    d["rc"] = 0 if ok else 1
    return d


def rm_retry(p):
    for _ in range(5):
        shutil.rmtree(p, ignore_errors=True)
        if not os.path.exists(p):
            return True
        time.sleep(2)
    return False


def run(ver, infra, skip_smoke=False, out_json=OUT_JSON, smoke_json=SMOKE_JSON):
    r = FC.resolve(os.environ, infra)
    miss = [k for k in FC.MODE_KEYS["read"] if not r[k][0]]
    if miss:
        print("WAIT_USER_ACTION " + ",".join(miss))
        return 3
    base = win_temp()
    if not base or not os.path.isdir(base):
        print("Windows %TEMP% 를 찾지 못함 rc=2")
        return 2
    tmp = tempfile.mkdtemp(prefix="xkxkui_ext_", dir=base)
    work, pk, tool = (os.path.join(tmp, n) for n in ("work", "packages", "tool"))
    rc_smoke = None
    try:
        for x in (work, pk, tool):
            os.makedirs(x)
        with open(os.path.join(work, "nuget.config"), "w", encoding="utf-8") as f:
            f.write(FC.build_config(r[FC.KEY_URL][0], r[FC.KEY_USER][0], "%" + TOKEN_ENV + "%", "xkxk-feed"))
        env = make_env(r[FC.KEY_READ][0], MS.winpath(pk))
        g = subprocess.run(["git", "-C", work, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        head = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short=12", "HEAD"], capture_output=True, text=True).stdout.strip()
        at = now()
        d = probe([MS.DOTNET, "dnx", f"{PKG}@{ver}", "--yes", "--configfile", "nuget.config"], work, env)
        found = os.path.isdir(os.path.join(pk, PKG, ver.lower()))
        d = {"tool": "mcp_external", "head": head, "at": at, "version": ver, "workdir": work,
             "config": "feed_config.build_config — 주소·사용자는 설정값, 비밀번호는 %XKXK_FEED_READ_TOKEN% 환경변수 참조(값은 파일·로그에 없음)",
             "outside_repo_check": {"method": "git -C <workdir> rev-parse --show-toplevel", "rc": g.returncode},
             "ancestor_configs": ancestors(work), "isolated_nuget_cache": found,
             "nuget_packages_isolated": {"env": "NUGET_PACKAGES", "path": MS.winpath(pk), "under_temp_workdir": True,
                                         "package_found": found, "ok": found}, **d}
        finalize(d, ver)
        os.makedirs(os.path.dirname(out_json), exist_ok=True)
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        print(f"mcp_external dnx rc={d['rc']} init={(d.get('initialize') or {}).get('name')} tools={len(d.get('tools') or [])} "
              f"version={(d.get('get_version_info') or {}).get('version')} docs_hit={(d.get('docs_hit') or {}).get('ok')} "
              f"isolated={found} outside={d['outside_repo']} noise={len(d['stdout_noise'])} {d.get('error', '')} → {out_json}")
        if not skip_smoke:
            ti = subprocess.run([MS.DOTNET, "tool", "install", PKG, "--version", ver, "--tool-path", MS.winpath(tool),
                                 "--configfile", MS.winpath(os.path.join(work, "nuget.config"))],
                                cwd=work, env=env, capture_output=True, text=True, timeout=300)
            exe = os.path.join(tool, "xkxkui-mcp.exe")
            print(f"mcp_external tool install rc={ti.returncode} exe={'있음' if os.path.isfile(exe) else '없음'}")
            rc_smoke = 2
            if ti.returncode == 0 and os.path.isfile(exe):
                rc_smoke = subprocess.run(["python3", "-B", os.path.join(ROOT, "test", "framework", "judge", "mcp_smoke.py"), "--all",
                                           "--exe", exe, "--no-build", "--json", smoke_json], timeout=300).returncode
            print(f"mcp_external mcp_smoke(게시판) rc={rc_smoke} → {smoke_json}")
    finally:
        print(f"mcp_external 임시 폴더 정리={'완료' if rm_retry(tmp) else '실패(수동 삭제 필요) ' + tmp}")
    return 0 if d["rc"] == 0 and (skip_smoke or rc_smoke == 0) else 1


def self_test():
    fails = []

    def t(name, cond):
        print(f"  {'ok ' if cond else 'NG '} {name}")
        if not cond:
            fails.append(name)
    base = tempfile.mkdtemp(prefix="mcpext_st_")
    try:
        deep = os.path.join(base, "a", "b", "work")
        os.makedirs(deep)
        t("위쪽 설정 없음 → 빈 목록", ancestors(deep) == [] or all(not p.startswith(base) for p in ancestors(deep)))
        open(os.path.join(base, "a", "nuget.config"), "w").close()
        t("위쪽 nuget.config 감지", os.path.join(base, "a", "nuget.config") in ancestors(deep))
        open(os.path.join(deep, "nuget.config"), "w").close()
        t("자기 폴더 nuget.config 는 제외", os.path.join(deep, "nuget.config") not in ancestors(deep))
        env = make_env("st-token-999", "C:\\t\\packages", {"WSLENV": "FOO/u:NUGET_PACKAGES/p", "PATH": "/bin"})
        t("WSLENV 에 토큰·격리 경로 전달, 기존 항목 유지·중복 없음",
          env["WSLENV"].split(":") == ["FOO/u"] + list(PASS_ENV) and env["NUGET_PACKAGES"] == "C:\\t\\packages")
        cfg = FC.build_config("http://feed.invalid/i.json", "u", "%" + TOKEN_ENV + "%", "xkxk-feed")
        t("nuget.config 에는 토큰 값이 아니라 환경변수 참조", "%XKXK_FEED_READ_TOKEN%" in cfg and "st-token-999" not in cfg)
        t("docs_hit docs/10 적중", docs_hit([{"doc": "01_시작하기.md"}, {"doc": "10_판_호환_변경기록.md"}])["ok"] is True)
        t("docs_hit 미적중", docs_hit([{"doc": "01_시작하기.md"}])["ok"] is False and docs_hit(None)["ok"] is False)
        good = {"initialize": {"name": "xkxkui-mcp"}, "tools": list(MS.TOOLS), "get_version_info": {"version": "9.9.9"},
                "validate_manifest_broken": ["XKUIGEN001"], "docs_hit": {"ok": True}, "stdout_noise": [],
                "outside_repo_check": {"rc": 128}, "ancestor_configs": [], "nuget_packages_isolated": {"ok": True}}
        t("finalize 정상 rc 0·outside_repo 계산", finalize(dict(good), "9.9.9")["rc"] == 0 and finalize(dict(good), "9.9.9")["outside_repo"])
        for name, mut in (("다른 판", {"get_version_info": {"version": "9.9.8"}}), ("docs/10 미적중", {"docs_hit": {"ok": False}}),
                          ("저장소 안(rev-parse rc 0)", {"outside_repo_check": {"rc": 0}}), ("위쪽 설정 있음", {"ancestor_configs": ["/x/nuget.config"]}),
                          ("격리 캐시에 패키지 없음", {"nuget_packages_isolated": {"ok": False}}), ("stdout 오염", {"stdout_noise": ["x"]}),
                          ("도구 5종", {"tools": list(MS.TOOLS)[:5]}), ("실측 오류", {"error": "RuntimeError"})):
            t(f"finalize {name} rc 1", finalize(dict(good, **mut), "9.9.9")["rc"] == 1)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print(f"mcp_external self-test: {'PASS' if not fails else 'FAIL ' + ','.join(fails)}")
    return 0 if not fails else 1


def main(argv):
    if argv and argv[0] == "--self-test":
        return self_test()
    ap = argparse.ArgumentParser(description="게시된 MCP 도구 저장소 밖 실측(B25)")
    ap.add_argument("--version")
    ap.add_argument("--infra", default=FC.DEFAULT_INFRA)
    ap.add_argument("--skip-smoke", action="store_true")
    ap.add_argument("--json", default=OUT_JSON, help="실측 결과(기본 logs/b24/mcp_external.json)")
    ap.add_argument("--smoke-json", default=SMOKE_JSON, help="게시판 스모크 결과(기본 logs/b25/mcp_smoke_published.json)")
    a = ap.parse_args(argv)
    return run(a.version or version_of(), a.infra, a.skip_smoke, os.path.abspath(a.json), os.path.abspath(a.smoke_json))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
