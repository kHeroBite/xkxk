#!/usr/bin/env python3
# 별별UI MCP 도구(xkxkui-mcp) 스모크 판정기 — stdio JSON-RPC 로 initialize·tools/list·도구 6종·매니페스트 3사례와 mcp 층 규칙을 판정한다(B24-3, AC-1410·1411·1412)
"""사용: mcp_smoke.py --all | --case <이름>[,<이름>…] [--exe <실행 파일>] [--no-build] [--json <출력>] | --list | --self-test(판정 함수 음성 사례, 앱 없음)
사례: init·tools·search_docs·get_api·explain_diagnostic·new_project_guide·get_version_info·manifest(정상·오류 2종)·layers·selftest.
--case manifest 는 시험대 Manifest 폴더 전체(진단 0)·JSON 문법 오류(XKUIGEN001)·없는 commandId(XKUIGEN006)를 실제 생성기 결과로 판정한다.
--case layers 는 실제 tools/check_layers_rules.json 으로 mcp 층을 판정한다(실제 csproj 통과, Avalonia·shell 참조·역방향 참조는 위반).
실행 파일이 없거나 소스보다 오래되면 Release 잠금(tools/build_lock.sh) 안에서 Windows dotnet.exe build 한다(--no-build 면 rc 2).
결과: logs/b24/mcp_smoke.json(고정 경로 덮어쓰기, HEAD·시각 포함). 끝 줄: mcp_smoke cases=N passed=N failed=N result=PASS|FAIL rc=N
종료코드: 0 PASS · 1 FAIL · 2 실행 불가(빌드 실패·실행 파일 없음·인자 오류)
"""
import argparse, json, os, re, subprocess, sys, time  # noqa: E401

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
MCP = "mcp/xkxk.frameworks.ui.mcp"
EXE = os.path.join(ROOT, MCP, "bin/Release/net11.0/xkxk.frameworks.ui.mcp.exe")
DOTNET = os.environ.get("DOTNET_EXE", "/mnt/c/Program Files/dotnet/dotnet.exe")
TOOLS = ["search_docs", "get_api", "explain_diagnostic", "validate_manifest", "new_project_guide", "get_version_info"]
CASES = ["init", "tools", "search_docs", "get_api", "explain_diagnostic", "new_project_guide", "get_version_info", "manifest", "layers", "selftest"]
TESTBED_MANIFEST = "testbed/xkxk.frameworks.ui.testbed/Manifest"
BROKEN = '{"schema":"xkxkui-manifest/1","commands":['
MISSING_LINES = ('{\n  "schema": "xkxkui-manifest/1",\n  "menus": [\n'
                 '    { "id": "smoke.m", "kind": "command", "titleKey": "smoke.t", "commandId": "smoke.none" }\n  ]\n}')  # commandId 는 4번째 줄
MISSING = '{"schema":"xkxkui-manifest/1","menus":[{"id":"smoke.m","kind":"command","titleKey":"smoke.t","commandId":"smoke.none"}]}'


def winpath(p):
    return subprocess.run(["wslpath", "-w", p], capture_output=True, text=True, check=True).stdout.strip()


def stale(exe):
    """실행 파일이 없거나 MCP 소스·임베디드 원천(docs·PublicAPI·생성기)보다 오래됐는지."""
    if not os.path.isfile(exe):
        return True
    built = os.path.getmtime(exe)
    for base in (MCP, "docs", "src/xkxk.frameworks.ui.generators"):
        for d, dirs, files in os.walk(os.path.join(ROOT, base)):
            dirs[:] = [x for x in dirs if x not in ("bin", "obj")]
            if any(os.path.getmtime(os.path.join(d, f)) > built for f in files):
                return True
    return False


def build(log):
    """Release 잠금 안에서 빌드한다. 잠금 규칙은 tools/build_lock.sh(같은 Configuration 직렬)."""
    proj = winpath(os.path.join(ROOT, MCP, "xkxk.frameworks.ui.mcp.csproj"))
    script = ('. "$1/tools/build_lock.sh"; pd_build_lock "$1" Release "$2"; '
              '"$3" build "$4" -c Release -nologo -v:minimal -clp:Summary >>"$2" 2>&1 9>&-')
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, "w", encoding="utf-8") as f:
        f.write(f"# mcp_smoke build {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    return subprocess.run(["bash", "-c", script, "_", ROOT, log, DOTNET, proj]).returncode


class Server:
    """실행 파일을 자식으로 띄워 줄 단위 JSON-RPC 로 대화한다. stdout 의 모든 줄은 JSON 이어야 한다(출력 규칙)."""

    def __init__(self, exe):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.n = 0
        self.noise = []

    def send(self, obj):
        self.p.stdin.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
        self.p.stdin.flush()

    def call(self, method, params):
        self.n += 1
        self.send({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params})
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError(f"서버 stdout 이 닫혔다({method})")
            try:
                msg = json.loads(line)
            except ValueError:
                self.noise.append(line[:120].decode("utf-8", "replace"))
                continue
            if msg.get("id") == self.n and "method" not in msg:
                return msg

    def tool(self, name, args):
        r = self.call("tools/call", {"name": name, "arguments": args}).get("result", {})
        text = next((c.get("text") for c in r.get("content", []) if c.get("type") == "text"), None)
        return r.get("isError") is True, json.loads(text) if text else None

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=10)
        except Exception:  # noqa: BLE001 — 정리 실패는 판정과 무관
            self.p.kill()


def codes(result):
    return [d.get("id") for d in (result or {}).get("diagnostics", [])]


def guide_ok(r):
    """new_project_guide(desktop) 판정 — B24-2 HTTP 실측 안내: new install 은 --force, 허용 속성은 사내 소스 한 줄에만, TODO 없음."""
    lines = r["nuget_config"].splitlines()
    insecure = [ln for ln in lines if 'allowInsecureConnections="true"' in ln]
    return bool(r["template_available"] and any("dotnet new xkxkui" in c for c in r["commands"]) and not r["error"]
                and any(c.startswith("dotnet new install xkxk.frameworks.ui.templates@") and c.endswith(" --force") for c in r["commands"])  # rc 103 회피·SDK 11 @ 꼴
                and not any("::" in c for c in r["commands"])
                and len(insecure) == 1 and 'key="xkxk-feed"' in insecure[0] and "<XKXK_FEED_URL>" in insecure[0]
                and r["feed"]["allow_insecure_connections"] and "TODO" not in json.dumps(r["feed"], ensure_ascii=False))


def self_test():
    """판정 함수 자체 시험(앱 없음): 올바른 안내는 통과, 틀린 안내 3종은 실패해야 한다."""
    cfg = ('<add key="nuget.org" value="https://api.nuget.org/v3/index.json" />\n'
           '<add key="xkxk-feed" value="<XKXK_FEED_URL>" allowInsecureConnections="true" />\n')
    good = {"template_available": True, "error": None, "nuget_config": cfg,
            "commands": ["dotnet new install xkxk.frameworks.ui.templates@1.0.0 --force", "dotnet new xkxkui -n A"],
            "feed": {"allow_insecure_connections": True, "notes": ["내부망에서만 쓴다"]}}
    bad_force = dict(good, commands=["dotnet new install xkxk.frameworks.ui.templates@1.0.0", "dotnet new xkxkui -n A"])
    bad_colon = dict(good, commands=["dotnet new install xkxk.frameworks.ui.templates::1.0.0 --force", "dotnet new xkxkui -n A"])
    bad_org = dict(good, nuget_config=cfg.replace('index.json" />', 'index.json" allowInsecureConnections="true" />'))
    bad_todo = dict(good, feed={"allow_insecure_connections": True, "notes": ["TODO(B24-2) 실측 뒤 채운다"]})
    cases = [("올바른 안내 통과", good, True), ("--force 누락 거부", bad_force, False),
             ("nuget.org 줄 허용 속성 거부", bad_org, False), ("feed TODO 남김 거부", bad_todo, False), ("옛 :: 판 표기 거부", bad_colon, False)]
    failed = 0
    for name, r, want in cases:
        got = guide_ok(r)
        failed += got != want
        print(f"{'PASS' if got == want else 'FAIL'} self-test {name} 판정={got} 기대={want}")
    print(f"mcp_smoke self-test cases={len(cases)} failed={failed}")
    return 0 if failed == 0 else 1


def run_server_cases(exe, wanted, add):
    srv = Server(exe)
    try:
        init = srv.call("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                       "clientInfo": {"name": "mcp_smoke", "version": "1"}})
        info = init.get("result", {}).get("serverInfo", {})
        if "init" in wanted:
            add("init", info.get("name") == "xkxkui-mcp" and bool(info.get("version")), f"serverInfo={info}")
        srv.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        names = [t["name"] for t in srv.call("tools/list", {}).get("result", {}).get("tools", [])]
        if "tools" in wanted:
            add("tools", sorted(names) == sorted(TOOLS), f"tools={names}")
        checks = {
            "search_docs": ({"query": "매니페스트 메뉴", "limit": 5},
                            lambda r: isinstance(r, list) and 0 < len(r) <= 5 and all({"doc", "heading", "line", "snippet"} <= set(h) for h in r)),
            "get_api": ({"name": "IUiCommandRegistry"}, lambda r: r["found"] and r["shipped"] and r["doc"].startswith("api/")),
            "explain_diagnostic": ({"code": "XKUIGEN006"},
                                   lambda r: r["found"] and r["severity"] == "Error" and all(r.get(k) for k in ("title", "fix", "doc"))),
            "new_project_guide": ({"host": "desktop", "name": "Acme.Smoke"},
                                  guide_ok),
            "get_version_info": ({}, lambda r: bool(r["version"]) and any(p["id"] == "xkxk.frameworks.ui.mcp" for p in r["packages"]) and len(r["compat_rules"]) > 0),
        }
        for name, (args, judge) in checks.items():
            if name in wanted:
                err, res = srv.tool(name, args)
                ok = not err and res is not None and bool(judge(res))
                add(name, ok, json.dumps(res, ensure_ascii=False)[:300])
        # 블라인드 소비 시험 회귀(M-1·M-2): 한국어 질의 정답 절이 상위 3 안, 소비자가 먼저 만나는 진단을 안다
        if "search_docs" in wanted:
            for q, answers in (("화면 추가", (("04_확장_창.md", "등록"), ("03_AI_활용안내.md", "창 등록"))),
                               ("창 열기", (("04_확장_창.md", "열기"), ("03_AI_활용안내.md", "열기")))):
                err, res = srv.tool("search_docs", {"query": q, "limit": 3})
                top = [(h["doc"], h["heading"]) for h in (res or [])[:3]]
                add(f"search_docs:{q}", not err and any(d == doc and w in hd and "예정" not in hd for d, hd in top for doc, w in answers),
                    json.dumps(top, ensure_ascii=False))
        if "explain_diagnostic" in wanted:
            for code, word in (("NU1302", "allowInsecureConnections"), ("CS0103", "@"), ("XKUIGEN006", "항목을 더하거나")):
                err, res = srv.tool("explain_diagnostic", {"code": code})
                add(f"explain_diagnostic:{code}", not err and res["found"] and word in res["fix"], res["fix"][:150] if res else "-")
        if "manifest" in wanted:
            err, res = srv.tool("validate_manifest", {"json": MISSING_LINES})
            hit = [d for d in (res or {}).get("diagnostics", []) if d["id"] == "XKUIGEN006"]
            add("manifest:location", not err and len(hit) == 1 and hit[0]["line"] == 4 and hit[0].get("path") == "menus[0].commandId",
                json.dumps(hit, ensure_ascii=False)[:200])
            err, res = srv.tool("validate_manifest", {"path": winpath(os.path.join(ROOT, TESTBED_MANIFEST)),
                                                      "rootNamespace": "xkxk.frameworks.ui.testbed"})
            add("manifest:testbed", not err and res["ok"] and res["generated"] and codes(res) == [] and len(res["files"]) >= 5,
                f"files={len((res or {}).get('files', []))} diagnostics={codes(res)}")
            for label, body, code in (("broken_json", BROKEN, "XKUIGEN001"), ("missing_command", MISSING, "XKUIGEN006")):
                err, res = srv.tool("validate_manifest", {"json": body})
                add(f"manifest:{label}", not err and res["ok"] is False and code in codes(res), f"expect={code} diagnostics={codes(res)}")
        if srv.noise:
            add("stdout", False, f"stdout 에 JSON 이 아닌 줄 {len(srv.noise)}개: {srv.noise[:2]}")
    finally:
        srv.close()


def run_layers(add):
    """실제 규칙 파일로 mcp 층 판정을 확인한다(규칙 JSON 만 바꾸고 mcp 를 안 보는 거짓 통과 방지)."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import check_layers as CL  # noqa: E402
    with open(os.path.join(ROOT, "tools/check_layers_rules.json"), encoding="utf-8") as f:
        rules = json.load(f)
    layer = "xkxk.frameworks.ui.mcp"
    csproj = f"{MCP}/{layer}.csproj"
    with open(os.path.join(ROOT, csproj), encoding="utf-8") as f:
        real = f.read()
    shell = "src/xkxk.frameworks.ui.shell/xkxk.frameworks.ui.shell.csproj"

    def violations(rel, text):
        name = CL.layer_of(rel, rules)
        if name is None:
            return None
        pats = [re.compile(p) for p in rules["layers"][name].get("forbid_code", [])]
        return CL.check_layer_file(rel, text, name, rules["layers"][name], pats)

    add("layers:scan_paths", MCP.split("/")[0] in rules["scan_paths"] and "mcp/" in rules["new_files"]["prefixes"],
        f"scan_paths={rules['scan_paths']}")
    add("layers:real_csproj", violations(csproj, real) == [], f"{violations(csproj, real)}")
    bad = real.replace("</Project>", '<ItemGroup><PackageReference Include="Avalonia" Version="12.1.4" /></ItemGroup></Project>')
    add("layers:avalonia_package", bool(violations(csproj, bad)), f"{violations(csproj, bad)}")
    bad = real.replace("</Project>", '<ItemGroup><ProjectReference Include="../../src/xkxk.frameworks.ui.shell/xkxk.frameworks.ui.shell.csproj" /></ItemGroup></Project>')
    add("layers:shell_project", bool(violations(csproj, bad)), f"{violations(csproj, bad)}")
    v = violations(f"{MCP}/X.cs", "// 헤더\nusing Avalonia.Controls;\n")
    add("layers:avalonia_code", bool(v), f"{v}")
    v = violations(shell, '<!-- 헤더 -->\n<Project><ProjectReference Include="../../mcp/xkxk.frameworks.ui.mcp/xkxk.frameworks.ui.mcp.csproj" /></Project>\n')
    add("layers:reverse_reference", bool(v), f"{v}")


def main():
    ap = argparse.ArgumentParser(description="별별UI MCP 도구 스모크 판정기(B24-3)")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--case")
    ap.add_argument("--exe", default=EXE)
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--json", default=os.path.join(ROOT, "logs/b24/mcp_smoke.json"))
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.list:
        print("\n".join(CASES))
        return 0
    wanted = set(CASES) if a.all else set(filter(None, (a.case or "").split(",")))
    if not wanted or wanted - set(CASES):
        print(f"--all 또는 --case <{'|'.join(CASES)}> 가 필요하다(모르는 사례: {sorted(wanted - set(CASES))})", file=sys.stderr)
        return 2
    results = []

    def add(name, ok, detail):
        results.append({"name": name, "ok": bool(ok), "detail": detail})
        print(f"{'PASS' if ok else 'FAIL'} {name} {detail[:200]}")

    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    if "layers" in wanted:
        run_layers(add)
    server_cases = wanted - {"layers"}
    if server_cases:
        if a.exe == EXE and stale(a.exe):
            if a.no_build:
                print(f"실행 파일이 없거나 소스보다 오래됐다: {a.exe} (--no-build)", file=sys.stderr)
                return 2
            rc = build(os.path.join(ROOT, "logs/b24/mcp_smoke_build.log"))
            if rc != 0 or not os.path.isfile(a.exe):
                print(f"빌드 실패 rc={rc} (logs/b24/mcp_smoke_build.log)", file=sys.stderr)
                return 2
        if "selftest" in server_cases:
            p = subprocess.run([a.exe, "--self-test"], stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
            tail = p.stderr.decode("utf-8", "replace").strip().splitlines()[-1:] or [""]
            add("selftest", p.returncode == 0, f"rc={p.returncode} {tail[0]}")
        if server_cases - {"selftest"}:
            try:
                run_server_cases(a.exe, server_cases, add)
            except (RuntimeError, OSError, ValueError, KeyError, TypeError) as e:
                add("rpc", False, f"{type(e).__name__}: {e}")
    failed = sum(1 for r in results if not r["ok"])
    rc = 1 if failed else 0
    head = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    os.makedirs(os.path.dirname(a.json), exist_ok=True)
    with open(a.json, "w", encoding="utf-8") as f:
        json.dump({"tool": "mcp_smoke", "head": head, "started": started, "finished": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                   "exe": a.exe, "cases": results, "passed": len(results) - failed, "failed": failed, "rc": rc}, f, ensure_ascii=False, indent=1)
    print(f"mcp_smoke cases={len(results)} passed={len(results) - failed} failed={failed} result={'FAIL' if failed else 'PASS'} rc={rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
