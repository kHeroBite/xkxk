# gitlab_ctl.py check 의 사내 피드 판정 — AC-1407(게시 11개)·AC-1408(서버 소비·시험대 server 빌드)과 그 self-test(B24-2, gitlab_ctl_check.py 300줄 분할)
"""판정:
  AC-1407  packages API(xkxk/xkxk, nuget)의 이름·판이 feed_config.py targets 11개(src/Directory.Build.props 판)를 모두 덮는다.
  AC-1408  logs/b24/pack_consume_server/pack_consume.json 이 feed=server·rc 0·residual 0 이고 consumer·smoke·testbed.server 3축이 모두 rc 0,
           시험대 빌드 로그 .rc 도 0 이며 판이 현재 PackageVersion 과 같다. 신선도: 단계 실행 시각이 게시된 패키지의 최신 생성 시각 이후다.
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
    return not miss and len(want) == 11, lines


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
    pk = _packages(c) or []
    newest = max((t for t in (_ts(x.get("created_at")) for x in pk) if t), default=None)
    fresh = bool(runs) and newest is not None and min(runs) >= newest
    lines.append(f"freshness: 실행 {min(runs).isoformat(timespec='seconds') if runs else '-'} >= 최신 게시 {newest.isoformat(timespec='seconds') if newest else '-'} → {fresh}")
    return bool(ok and fresh), lines


CHECKS = {"AC-1407": ac1407, "AC-1408": ac1408}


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
    t("AC-1407 11개 게시 PASS", ac1407(c)[0] is True)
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
    put(dict(doc, steps=[dict(s, run="20261204_090000") for s in steps]))
    t("AC-1408 게시보다 오래된 증거 FAIL", ac1408(c)[0] is False)
    with open(steps[-1]["log"] + ".rc", "w") as f:
        f.write("1\n")
    put(doc)
    t("AC-1408 시험대 빌드 rc≠0 FAIL", ac1408(c)[0] is False)
