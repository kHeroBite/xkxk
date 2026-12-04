# gitlab_ctl.py check 의 사내 피드 판정 — AC-1407(게시 대상 전부, 현재 12개)·AC-1408(서버 소비·시험대 server 빌드)·AC-1413(MCP 게시·저장소 밖 dnx)과 그 self-test(B24-2, gitlab_ctl_check.py 300줄 분할)
"""판정:
  AC-1407  packages API(xkxk/xkxk, nuget)의 이름·판이 feed_config.py targets(현재 12개, 개수는 feed_config.expected_count())의 src/Directory.Build.props 판을 모두 덮는다.
  AC-1408  logs/b24/pack_consume_server/pack_consume.json 이 feed=server·rc 0·residual 0 이고 consumer·smoke·testbed.server 3축이 모두 rc 0,
           시험대 빌드 로그 .rc 도 0 이며 판이 현재 PackageVersion 과 같다. 신선도: 단계 실행 시각이 소비 대상 패키지(feed_config.consumed — 템플릿·MCP 도구 제외)의 최신 게시 시각 이후다.
  AC-1413  packages API 에 MCP 도구(xkxk.frameworks.ui.mcp, 현재 판)가 있고, 저장소 밖 dnx 실측 증거 logs/b24/mcp_external.json 이
           rc 0·initialize serverInfo xkxkui-mcp·도구 6종·get_version_info 판 = 현재 판·stdout 오염 0 이며, 실측 시각이 그 패키지 게시 시각 이후다.
           저장소 밖 근거: outside_repo_check(git -C <폴더> rev-parse rc≠0, 스크립트 판정)와 ancestor_configs=[](위쪽 nuget.config·Directory.*.props 없음).
판정 함수는 gitlab_ctl_check.Ctx 를 받는다(api·git·run·root 를 바꿔 끼워 시험한다). 값(토큰)은 다루지 않는다.
"""
import datetime
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feed_config  # noqa: E402

PC_JSON = os.path.join("logs", "b24", "pack_consume_server", "pack_consume.json")
MCP_ID, MCP_JSON = "xkxk.frameworks.ui.mcp", os.path.join("logs", "b24", "mcp_external.json")
MCP_TOOLS = sorted(["search_docs", "get_api", "explain_diagnostic", "validate_manifest", "new_project_guide", "get_version_info"])
NEED_STEPS = ("consumer", "smoke", "testbed.server.desktop", "testbed.server.web.product", "testbed.server.android")


def version_of(root):
    p = os.path.join(root, "src", "Directory.Build.props")
    m = re.search(r"<PackageVersion>\s*([^<\s]+)\s*</PackageVersion>", open(p, encoding="utf-8").read()) if os.path.isfile(p) else None
    return m.group(1) if m else ""


def _packages(c):
    p = c.project()
    if not p:
        return None
    st, pk = c.api.get(f"/projects/{p['id']}/packages", per_page=100, package_type="nuget")
    return pk if st == 200 and isinstance(pk, list) else None


def _ts(s):
    try:
        return datetime.datetime.fromisoformat((s or "").replace("Z", "+00:00"))
    except ValueError:
        return None


def ac1407(c, targets=feed_config.targets):
    ver = version_of(c.root)
    pk = _packages(c)
    if not ver or pk is None:
        return None, [f"판 읽기={ver or '실패'} packages API={'실패' if pk is None else 'ok'}"]
    have = {f"{x['name']}.{x['version']}.nupkg" for x in pk}
    want = targets(ver)
    miss = [n for n in want if n not in have]
    lines = [f"version={ver} targets={len(want)} published={len(have)} missing={len(miss)}"] + [f"  missing: {n}" for n in miss]
    return not miss and len(want) == feed_config.expected_count(), lines


def ac1408(c):
    path = os.path.join(c.root, PC_JSON)
    if not os.path.isfile(path):
        return False, [f"증거 없음: {PC_JSON}"]
    d = json.load(open(path, encoding="utf-8"))
    steps = {s.get("name"): s for s in d.get("steps") or []}
    ver = version_of(c.root)
    lines = [f"pack_consume feed={d.get('feed')} rc={d.get('rc')} residual={d.get('residual')} version={d.get('version')}(현재 {ver})"]
    ok = d.get("feed") == "server" and d.get("rc") == 0 and d.get("residual") == 0 and d.get("version") == ver
    for n in NEED_STEPS:
        s = steps.get(n) or {}
        rcf = (s.get("log") or "") + ".rc"
        frc = open(rcf).read().strip() if n.startswith("testbed") and os.path.isfile(rcf) else ("-" if not n.startswith("testbed") else "없음")
        good = s.get("rc") == 0 and frc in ("-", "0")
        ok &= good
        lines.append(f"  step {n} rc={s.get('rc', '없음')} build.rc={frc} run={s.get('run', '-')}")
    runs = [datetime.datetime.strptime(s["run"], "%Y%m%d_%H%M%S").astimezone() for s in steps.values() if s.get("run")]
    # 신선도는 소비 시험이 실제로 restore 하는 패키지(feed_config.consumed)의 게시 시각과만 비교한다(템플릿·MCP 도구 게시는 무관)
    want = set(feed_config.consumed(ver))
    pk = [x for x in (_packages(c) or []) if f"{x.get('name')}.{x.get('version')}.nupkg" in want]
    newest = max((t for t in (_ts(x.get("created_at")) for x in pk) if t), default=None)
    fresh = bool(runs) and newest is not None and min(runs) >= newest
    lines.append(f"freshness: 실행 {min(runs).isoformat(timespec='seconds') if runs else '-'} >= 소비 대상 {len(pk)}개 최신 게시 "
                 f"{newest.isoformat(timespec='seconds') if newest else '-'} → {fresh}")
    return bool(ok and fresh), lines


def _outside_ok(d):
    """저장소 밖 근거: 스크립트가 git rev-parse 실패(rc≠0)로 판정했고, 작업 폴더 위쪽에 nuget.config·Directory.*.props 등이 없다(기록 필수)."""
    chk = d.get("outside_repo_check") or {}
    return (d.get("outside_repo") is True and "rev-parse" in str(chk.get("method", "")) and isinstance(chk.get("rc"), int)
            and chk["rc"] != 0 and "ancestor_configs" in d and d["ancestor_configs"] == [])


def ac1413(c):
    if c.api is None:
        return None, ["packages API 없음(XKXK_GITLAB_OPS_TOKEN) — 판정 불가"]
    ver, pk = version_of(c.root), _packages(c)
    if not ver or pk is None:
        return None, [f"판 읽기={ver or '실패'} packages API={'실패' if pk is None else 'ok'}"]
    mcp = [x for x in pk if x.get("name") == MCP_ID and x.get("version") == ver]
    lines = [f"package {MCP_ID} {ver}: {'있음' if mcp else '없음'}"]
    path = os.path.join(c.root, MCP_JSON)
    if not os.path.isfile(path):
        return False, lines + [f"증거 없음: {MCP_JSON}"]
    d = json.load(open(path, encoding="utf-8"))
    tools = sorted(d.get("tools") or [])
    ok = (bool(mcp) and d.get("rc") == 0 and (d.get("initialize") or {}).get("name") == "xkxkui-mcp" and tools == MCP_TOOLS
          and (d.get("get_version_info") or {}).get("version") == ver and not d.get("stdout_noise") and _outside_ok(d))
    chk = d.get("outside_repo_check") or {}
    lines.append(f"workdir={d.get('workdir', '-')} outside_repo={d.get('outside_repo')} check={chk.get('method', '-')} rc={chk.get('rc', '-')} "
                 f"ancestor_configs={len(d.get('ancestor_configs') or []) if 'ancestor_configs' in d else '기록 없음'}")
    lines.append(f"external rc={d.get('rc')} initialize={(d.get('initialize') or {}).get('name')} tools={len(tools)} "
                 f"version={(d.get('get_version_info') or {}).get('version')} noise={len(d.get('stdout_noise') or [])}")
    at, made = _ts(d.get("at")), max((t for t in (_ts(x.get("created_at")) for x in mcp) if t), default=None)
    fresh = at is not None and made is not None and at >= made
    lines.append(f"freshness: 실측 {d.get('at', '-')} >= 게시 {made.isoformat(timespec='seconds') if made else '-'} → {fresh}")
    return bool(ok and fresh), lines


CHECKS = {"AC-1407": ac1407, "AC-1408": ac1408, "AC-1413": ac1413}


def self_test(t, make_ctx, tmp):
    # t(이름, 조건) 기록 함수, make_ctx(routes, root) → Ctx, tmp 임시 폴더(호출자가 지운다)
    os.makedirs(os.path.join(tmp, "src"))
    with open(os.path.join(tmp, "src", "Directory.Build.props"), "w", encoding="utf-8") as f:
        f.write("<Project><PropertyGroup><PackageVersion>9.9.9</PackageVersion></PropertyGroup></Project>")
    names = feed_config.targets("9.9.9")
    pk = [{"name": n.rsplit(".9.9.9.nupkg", 1)[0], "version": "9.9.9", "created_at": "2026-12-04T00:58:00Z"} for n in names if n.endswith(".9.9.9.nupkg")]
    pk += [{"name": "Avalonia.Browser", "version": "12.1.4-pd.1", "created_at": "2026-12-04T00:58:00Z"}]
    routes = {"/projects/xkxk%2Fxkxk": (200, {"id": 2}), "/projects/2/packages": (200, pk)}
    c = make_ctx(routes, tmp)
    t("AC-1407 targets 전부 게시 PASS", ac1407(c)[0] is True)
    routes["/projects/2/packages"] = (200, pk[1:])
    t("AC-1407 1개 누락 FAIL", ac1407(c)[0] is False)
    routes["/projects/2/packages"] = (200, pk)
    d = os.path.join(tmp, os.path.dirname(PC_JSON))
    os.makedirs(d)
    steps = []
    for n in NEED_STEPS:
        log = os.path.join(d, n + ".log")
        with open(log + ".rc", "w") as f:
            f.write("0\n")
        steps.append({"name": n, "rc": 0, "log": log, "run": "20261204_100739"})
    doc = {"feed": "server", "rc": 0, "residual": 0, "version": "9.9.9", "steps": steps}

    def put(x):
        with open(os.path.join(tmp, PC_JSON), "w", encoding="utf-8") as f:
            json.dump(x, f)
    put(doc)
    t("AC-1408 서버 소비 PASS", ac1408(c)[0] is True)
    later = "2026-12-04T03:00:00Z"  # 소비 시험(20261204_100739) 뒤 게시
    routes["/projects/2/packages"] = (200, [dict(x, created_at=later) if x["name"] == "xkxk.frameworks.ui.mcp" else x for x in pk])
    t("AC-1408 소비 대상 외(MCP) 나중 게시 PASS", ac1408(c)[0] is True)
    routes["/projects/2/packages"] = (200, [dict(x, created_at=later) if x["name"] == "xkxk.frameworks.ui.data" else x for x in pk])
    t("AC-1408 소비 대상 나중 게시 FAIL", ac1408(c)[0] is False)
    routes["/projects/2/packages"] = (200, pk)
    put(dict(doc, steps=[dict(s, run="20261204_090000") for s in steps]))
    t("AC-1408 게시보다 오래된 증거 FAIL", ac1408(c)[0] is False)
    with open(steps[-1]["log"] + ".rc", "w") as f:
        f.write("1\n")
    put(doc)
    t("AC-1408 시험대 빌드 rc≠0 FAIL", ac1408(c)[0] is False)
    ext = {"rc": 0, "initialize": {"name": "xkxkui-mcp"}, "tools": MCP_TOOLS, "get_version_info": {"version": "9.9.9"},
           "stdout_noise": [], "outside_repo": True, "at": "2026-12-04T10:00:00+09:00",
           "outside_repo_check": {"method": "git -C <workdir> rev-parse --show-toplevel", "rc": 128}, "ancestor_configs": []}

    def put_ext(x):
        with open(os.path.join(tmp, MCP_JSON), "w", encoding="utf-8") as f:
            json.dump(x, f)
    put_ext(ext)
    t("AC-1413 MCP 게시·저장소 밖 dnx PASS", ac1413(c)[0] is True)
    put_ext(dict(ext, at="2026-12-04T09:00:00+09:00"))
    t("AC-1413 게시보다 오래된 실측 FAIL", ac1413(c)[0] is False)
    put_ext(dict(ext, tools=MCP_TOOLS[:5]))
    t("AC-1413 도구 5종 FAIL", ac1413(c)[0] is False)
    put_ext(dict(ext, outside_repo_check={"method": "git -C <workdir> rev-parse --show-toplevel", "rc": 0}))
    t("AC-1413 저장소 안 실행(rev-parse 성공) FAIL", ac1413(c)[0] is False)
    put_ext({k: v for k, v in ext.items() if k != "outside_repo_check"})
    t("AC-1413 저장소 밖 근거 없음(수기 outside_repo) FAIL", ac1413(c)[0] is False)
    put_ext(dict(ext, ancestor_configs=["/x/nuget.config"]))
    t("AC-1413 위쪽 nuget.config 있음 FAIL", ac1413(c)[0] is False)
