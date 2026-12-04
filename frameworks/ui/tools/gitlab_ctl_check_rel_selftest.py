# gitlab_ctl_check_rel.py(B25 판 게시 판정 AC-1502·1504·1505·1506·1512·1513·1515)의 자체 시험 — 모의 API·git·증거 파일로 양성·음성 사례를 확인한다
"""gitlab_ctl_check.self_test 가 부른다: self_test(t, make_ctx, tmp)
  t(이름, 조건) 기록 함수, make_ctx(routes, root, git) → gitlab_ctl_check.Ctx, tmp 임시 폴더(호출자가 지운다).
판정 기준을 느슨하게 하지 않는다 — 각 판정마다 PASS 1건 이상과 기준 위반 FAIL 사례를 둔다.
"""
import hashlib
import json
import os

import gitlab_ctl_check_rel as R

H, BASE = "c" * 40, "b" * 40
V, BV = "9.9.9", "9.9.8"


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def self_test(t, make_ctx, tmp):
    root = os.path.join(tmp, "frameworks", "ui")

    def w(rel, s, mode="w"):
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
            f.write(s if "b" in mode or isinstance(s, str) else json.dumps(s, ensure_ascii=False))
        return p
    props = f"<Project><PropertyGroup><PackageVersion>{V}</PackageVersion><XkxkUiBaselineVersion>{BV}</XkxkUiBaselineVersion></PropertyGroup></Project>"
    w("src/Directory.Build.props", props)
    items = []
    for pid in R.LIBS:
        b = ("bl-" + pid).encode()
        w(f"artifacts/baseline/{pid}.{BV}.nupkg", b, "wb")
        items.append({"id": pid, "file": f"{pid}.{BV}.nupkg", "server_sha256": _sha(b), "local_match": False})
    w(R.BM, {"version": BV, "rc": 0, "started_at": "2026-12-04T09:50:00+09:00", "items": items})
    ev = {"rc": 0, "finished_at": "2026-12-04T10:00:00+09:00",
          "rows": [{"id": p, "rc": 0, "value": f"C:\\x\\artifacts\\baseline\\{p}.{BV}.nupkg"} for p in R.LIBS]}
    w(R.BE, ev)
    log = "logs/pack_local_20261204_101000.log"
    w(log, f"# pack_local start 2026-12-04 10:10:00 variant=none version={V} channel_product=prod extra=none\n빌드 완료\n# pack_local end rc=0\n")
    w(log + ".rc", "0\n")
    names = R._xk(V)
    for n in names:
        w(f"artifacts/feed/{n}", n.encode(), "wb")
    pm = {"version": V, "created_at": "2026-12-04T10:30:00+09:00", "base_sha": BASE, "pack_log": log, "pack_log_start": "2026-12-04 10:10:00",
          "items": [{"name": n, "sha256": _sha(n.encode())} for n in names]}
    w(R.PM, pm)
    w(R.SH, {"created_at": "2026-12-04T10:05:00+09:00", "files": {"frameworks/ui/src/a.cs": {"blob": "1" * 40, "mtime": ""}}})
    pk, k = [], 100
    for ver, made in ((V, "2026-12-04T01:40:00Z"), (BV, "2026-12-04T00:00:00Z")):
        for n in R._xk(ver):
            k += 1
            pk.append({"id": k, "name": n[: -len(f".{ver}.nupkg")], "version": ver, "created_at": made})
    routes = {"/projects/xkxk%2Fxkxk": (200, {"id": 2}), "/projects/2/packages": (200, pk),
              "/projects/2/repository/branches/main": (200, {"commit": {"id": H}}), "/projects/2/pipelines": (200, [{"id": 9}]),
              "/projects/2/pipelines/9/jobs": (200, [{"id": 1, "name": "xkxk_ui_verify", "status": "success"},
                                                     {"id": 2, "name": "xkxk_ui_pack", "status": "success"}]),
              "/projects/2/repository/files/frameworks%2Fui%2Fsrc%2FDirectory.Build.props/raw": (200, props)}
    for x in pk:
        routes[f"/projects/2/packages/{x['id']}/package_files"] = (200, [{"file_name": f"{x['name']}.{x['version']}.nupkg"}])
    st = {"tree": f"100644 blob {'1' * 40}\tframeworks/ui/src/a.cs\0", "cat": 0, "diff": "+정상 줄\n", "msg": "B25 게시"}

    def git(*a, timeout=60):
        if a[0] == "cat-file":
            return st["cat"], "", ""
        if a[0] == "ls-tree":
            return 0, st["tree"], ""
        if a[0] == "diff" and "--name-only" not in a:
            return 0, st["diff"], ""
        if a[0] == "log":
            return 0, st["msg"], ""
        if a[:2] == ("rev-parse", "HEAD"):
            return 0, H + "\n", ""
        return 0, "", ""
    c = make_ctx(routes, root, git)
    c.feed_get = lambda pid, ver: f"{pid}.{ver}.nupkg".encode()

    def case(ac, name, want):
        got = R.CHECKS[ac](c)[0]
        t(f"{ac} {name}", got is want)
    case("AC-1502", "기준판·평가·pack 로그·억제 0 PASS", True)
    sp = w(R.SUPP, "<Suppressions/>")
    case("AC-1502", "셸 억제 파일 남음 FAIL", False)
    os.remove(sp)
    w(R.BE, dict(ev, finished_at="2026-12-04T10:20:00+09:00"))
    case("AC-1502", "평가가 pack 시작 뒤 FAIL", False)
    w(R.BE, ev)
    w(log, f"# pack_local start 2026-12-04 10:10:00 version={V} extra=none\nerror CP0002: 멤버 없음\n")
    case("AC-1502", "pack 로그 error CP FAIL", False)
    w(log, f"# pack_local start 2026-12-04 10:10:00 version={V} extra=-p:{R.PERMIT}=true\n")
    case("AC-1502", "머리 extra 에 허용 속성 FAIL", False)
    w(log, f"# pack_local start 2026-12-04 10:10:00 version={V} extra=none\n")
    os.remove(os.path.join(root, log + ".rc"))
    old_rc = w(log[:-4] + ".rc", "0\n")
    case("AC-1502", "옛 이름 <로그>.rc 만 있음(pack_local 규칙 아님) FAIL", False)
    os.remove(old_rc)
    w(log + ".rc", "0\n")
    w(f"artifacts/baseline/{R.LIBS[2]}.{BV}.nupkg", b"changed", "wb")
    case("AC-1502", "기준판 파일 sha ≠ 서버 FAIL", False)
    w(f"artifacts/baseline/{R.LIBS[2]}.{BV}.nupkg", ("bl-" + R.LIBS[2]).encode(), "wb")
    case("AC-1504", "서버·로컬 sha·판당 1개·기준판 불변 PASS", True)
    c.feed_get = lambda pid, ver: b"other"
    case("AC-1504", "서버 sha 불일치 FAIL", False)
    c.feed_get = lambda pid, ver: f"{pid}.{ver}.nupkg".encode()
    w(f"artifacts/feed/{names[0]}", b"repacked", "wb")
    case("AC-1504", "로컬 재pack(sha 다름) FAIL", False)
    w(f"artifacts/feed/{names[0]}", names[0].encode(), "wb")
    key = f"/projects/2/packages/{pk[3]['id']}/package_files"
    routes[key] = (200, routes[key][1] * 2)
    case("AC-1504", "판당 nupkg 2개 FAIL", False)
    routes[key] = (200, routes[key][1][:1])
    old = pk[-1]["created_at"]
    pk[-1]["created_at"] = "2026-12-04T02:00:00Z"
    case("AC-1504", "기준판 패키지가 매니페스트 뒤 게시(재게시) FAIL", False)
    pk[-1]["created_at"] = old
    smoke = w("logs/b24/smoke.log", "# smoke\n# --- 앱 로그\nhost start allow-duplicate=False channel=prod debug=False\n")
    w(R.F.PC_JSON, {"feed": "server", "version": V, "rc": 0, "steps": [{"name": "smoke", "rc": 0, "log": smoke}]})
    case("AC-1505", "앱 로그 channel=prod debug=False PASS", True)
    w("logs/b24/smoke.log", "# smoke\n# --- 앱 로그\nhost start channel=dev debug=True\n")
    case("AC-1505", "앱 로그 channel=dev FAIL", False)
    w("logs/b24/smoke.log", "# smoke\nchannel=prod debug=False\n")
    case("AC-1505", "앱 로그 구간 없음 FAIL", False)
    ext = {"rc": 0, "get_version_info": {"version": V}, "docs_hit": {"ok": True, "docs": ["10_판_호환_변경기록.md"]},
           "nuget_packages_isolated": {"ok": True}}
    w(R.F.MCP_JSON, ext)
    ms = {"rc": 0, "failed": 0, "started": "2026-12-04T11:00:00+0900", "exe": "/mnt/c/Users/u/AppData/Local/Temp/x/tool/xkxkui-mcp.exe",
          "cases": [{"name": n, "ok": True} for n in R.MCASES]}
    w(R.MS, ms)
    case("AC-1506", "dnx·격리·docs/10·게시판 스모크 PASS", True)
    for name, mut in (("게시 전 스모크", {"started": "2026-12-04T10:00:00+0900"}), ("exe 저장소 안", {"exe": os.path.join(tmp, "x.exe")}),
                      ("M-1 사례 없음", {"cases": [{"name": n, "ok": True} for n in R.MCASES[1:]]}), ("failed 1", {"failed": 1})):
        w(R.MS, dict(ms, **mut))
        case("AC-1506", f"{name} FAIL", False)
    w(R.MS, ms)
    w(R.F.MCP_JSON, dict(ext, docs_hit={"ok": False, "docs": []}))
    case("AC-1506", "docs/10 미적중 FAIL", False)
    w(R.F.MCP_JSON, ext)
    case("AC-1512", "원격 main 파이프라인 verify·pack success·판 PASS", True)
    routes["/projects/2/pipelines/9/jobs"] = (200, [{"id": 1, "name": "xkxk_ui_verify", "status": "success"},
                                                    {"id": 2, "name": "xkxk_ui_pack", "status": "failed"}])
    case("AC-1512", "pack 작업 failed FAIL", False)
    routes["/projects/2/pipelines/9/jobs"] = (200, [{"id": 1, "name": "xkxk_ui_verify", "status": "success"},
                                                    {"id": 2, "name": "xkxk_ui_pack", "status": "failed"},
                                                    {"id": 3, "name": "xkxk_ui_pack", "status": "success"}])
    case("AC-1512", "재시도 성공(마지막 작업 기준) PASS", True)
    routes["/projects/2/repository/files/frameworks%2Fui%2Fsrc%2FDirectory.Build.props/raw"] = (200, props.replace(V, BV))
    case("AC-1512", "원격 커밋 판 다름 FAIL", False)
    routes["/projects/2/repository/files/frameworks%2Fui%2Fsrc%2FDirectory.Build.props/raw"] = (200, props)
    case("AC-1513", "원천 blob = 원격 트리·재pack 0 PASS", True)
    st["tree"] = f"100644 blob {'2' * 40}\tframeworks/ui/src/a.cs\0"
    case("AC-1513", "blob 다름 FAIL", False)
    st["tree"] = f"100644 blob {'1' * 40}\tframeworks/ui/src/a.cs\0100644 blob {'3' * 40}\tframeworks/ui/docs/new.md\0"
    case("AC-1513", "스냅샷 뒤 새 파일 커밋 FAIL", False)
    st["tree"] = f"100644 blob {'1' * 40}\tframeworks/ui/src/a.cs\0"
    later = w("logs/pack_local_20261204_110000.log", "# pack_local start 2026-12-04 11:00:00 version=9.9.9\n")
    case("AC-1513", "매니페스트 뒤 pack FAIL", False)
    os.remove(later)
    st["cat"] = 128
    case("AC-1513", "원격 커밋 로컬 없음 판정불가", None)
    st["cat"] = 0
    case("AC-1515", "토큰 적중 0 PASS", True)
    leak = w("logs/b25/x.log", "token " + c.cfg["XKXK_GITLAB_OPS_TOKEN"])
    case("AC-1515", "logs/b25 토큰 값 FAIL", False)
    os.remove(leak)
    st["msg"] = "msg " + "gl" + "dt-ABCDEFGHIJKLMNOPQRST"
    case("AC-1515", "커밋 메시지 토큰 형식 FAIL", False)
    st["msg"] = "B25 게시"
    os.remove(os.path.join(root, R.PM))
    case("AC-1515", "publish_manifest 없음 판정불가", None)
