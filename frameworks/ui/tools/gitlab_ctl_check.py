# gitlab_ctl.py check <AC> 판정과 --self-test — 원격·미러·러너·CI·피드 설정·비밀값 누출을 실측하고 증거의 HEAD sha·시각 신선도까지 본다(B24, 값 출력 금지)
"""판정 항목:
  AC-1401  원격 gitlab URL 일치 + git ls-remote gitlab main == 로컬 HEAD
  AC-1403  GitLab push 미러 상태 finished + GitHub main sha == GitLab main sha == 로컬 HEAD
  AC-1404  프로젝트 러너 online·태그 xkxk-win-shell + config.toml concurrent=1·shell=pwsh(LOCALAPPDATA)
  AC-1405  HEAD 커밋 파이프라인의 xkxk_ui_verify success + 작업 종료 시각이 커밋 시각 뒤(증거 신선도)
  AC-1406  feed_config.py status rc 0 + 출력에 토큰 패턴 0
  AC-1407·1408·1413  사내 피드 게시 대상 전부(feed_config targets, 현재 12개)·서버 소비·MCP 게시와 저장소 밖 dnx(gitlab_ctl_check_feed.py)
  AC-1417  작업 트리 diff(027b721 기준, 더한 줄만)·저장소 미추적 파일·logs/b24·logs/runner·logs/ci·git log 027b721..HEAD 메시지에 토큰 형식(접두어+16자 이상)·INFRA 실제 값 0
  CANARY-1401  git ls-remote --exit-code gitlab <없는 브랜치> 의 rc 가 정확히 2 일 때만 '기대대로 FAIL'(rc 0 반환)
모든 판정은 'evidence head=<sha12> at=<시각>' 줄을 찍고 logs/b24/check_<AC>.json 에 같은 내용을 남긴다.
rc: 0 PASS · 1 FAIL · 2 판정불가·알 수 없는 항목 · 3 설정 없음.
"""
import datetime
import json
import os
import re
import subprocess

import gitlab_ctl_api as G
import gitlab_ctl_check_feed as F  # AC-1407·1408·1413(사내 피드·MCP) 판정 — 300줄 분할(B24-2)
import gitlab_ctl_check_docs as D  # AC-1414·1415·1419(소비자 문서·블라인드 시험·정본 반영) 판정 — 300줄 분할(B24-4)
import gitlab_ctl_check_rel as R  # AC-1502·1504·1505·1506·1512·1513·1515(1.0.1 판 게시·기준판·원천·토큰) 판정 — 300줄 분할(B25)

BASE = "027b7214501f0384161f58f0772ef60262bc4d0f"
TAG, JOB = "xkxk-win-shell", "xkxk_ui_verify"
SCAN_DIRS = ("logs/b24", "logs/runner", "logs/ci")
PREFIX_RE = G.PREFIX_RE
FAKE = "gl" + "pat-TESTONLYabcdefghij0123"  # 시험용 가짜 토큰(리터럴 접두어를 소스에 두지 않는다)


class Ctx:
    # 판정에 쓰는 외부 호출 묶음(시험 때 바꿔 끼운다)
    def __init__(self, cfg, infra, api=None, git=G.git, run=G.run, root=G.ROOT, localappdata=None):
        self.cfg, self.infra, self.git, self.run, self.root = cfg, infra, git, run, root
        self.api = api if api is not None else (G.Api(cfg["XKXK_GITLAB_URL"], cfg["XKXK_GITLAB_OPS_TOKEN"])
                                               if cfg.get("XKXK_GITLAB_OPS_TOKEN") else None)
        self.lad = localappdata

    def head(self):
        return self.git("rev-parse", "HEAD")[1].strip()

    def head_time(self):
        return self.git("log", "-1", "--format=%cI", "HEAD")[1].strip()

    def project(self):
        st, p = self.api.get("/projects/" + self.api.pid(self.cfg["XKXK_GITLAB_PROJECT"]))
        return p if st == 200 else None


def _ts(s):
    try:
        return datetime.datetime.fromisoformat((s or "").replace("Z", "+00:00"))
    except ValueError:
        return None


def ac1401(c):
    host, _, port = c.cfg["XKXK_GITLAB_SSH"].partition(":")
    want = f"ssh://git@{host}:{port}/{c.cfg['XKXK_GITLAB_PROJECT']}.git"
    rc, url, _ = c.git("remote", "get-url", "gitlab")
    rc2, out, err = c.git("ls-remote", "gitlab", "refs/heads/main", timeout=40)
    remote_sha = out.split()[0] if rc2 == 0 and out.strip() else ""
    head = c.head()
    ok = rc == 0 and url.strip() == want and remote_sha == head
    return ok, [f"remote gitlab={url.strip() or '없음'} (기대 {want})", f"ls-remote rc={rc2} remote_main={remote_sha[:12] or '-'} local_head={head[:12]}"]


def ac1403(c):
    p = c.project()
    if not p:
        return None, ["프로젝트 조회 실패"]
    _, ms = c.api.get(f"/projects/{p['id']}/remote_mirrors")
    ms = [m for m in ms or [] if "github.com" in m.get("url", "")]
    _, br = c.api.get(f"/projects/{p['id']}/repository/branches/main")
    gl = (br or {}).get("commit", {}).get("id", "") if isinstance(br, dict) else ""
    rc, gh, err = c.run(["gh", "api", f"repos/{c.cfg['XKXK_GITHUB_MIRROR']}/branches/main", "--jq", ".commit.sha"])
    gh = gh.strip()
    st = ms[0].get("update_status") if ms else None
    head = c.head()
    ok = bool(ms) and st == "finished" and gl and gl == gh == head
    lines = [f"mirror={'id=' + str(ms[0]['id']) if ms else '없음'} update_status={st} last_ok={ms[0].get('last_successful_update_at') if ms else '-'}",
             f"gitlab_main={gl[:12]} github_main={gh[:12] or '-'}(gh rc={rc}) local_head={head[:12]}"]
    return ok, lines


def _config_toml(c):
    lad = c.lad
    if lad is None:
        rc, out, _ = c.run(["cmd.exe", "/d", "/c", "echo %LOCALAPPDATA%"], timeout=20)
        win = out.strip().splitlines()[-1] if rc == 0 and out.strip() else ""
        rc, lad, _ = c.run(["wslpath", "-u", win]) if win else (1, "", "")
        lad = lad.strip()
    path = os.path.join(lad, "xkxk", "gitlab-runner", "config.toml")
    return path, (open(path, encoding="utf-8").read() if lad and os.path.isfile(path) else "")


def ac1404(c):
    p = c.project()
    if not p:
        return None, ["프로젝트 조회 실패"]
    _, rs = c.api.get(f"/projects/{p['id']}/runners", type="project_type")
    lines, online = [], []
    for r in rs or []:
        _, d = c.api.get(f"/runners/{r['id']}")
        tags = (d or {}).get("tag_list", []) if isinstance(d, dict) else []
        lines.append(f"runner id={r['id']} status={r.get('status')} tags={','.join(tags)}")
        if r.get("status") == "online" and TAG in tags:
            online.append(r["id"])
    path, toml = _config_toml(c)
    conc = re.search(r"(?m)^\s*concurrent\s*=\s*(\d+)", toml)
    shell = re.search(r'(?m)^\s*shell\s*=\s*"([^"]+)"', toml)
    lines.append(f"config.toml={'있음' if toml else '없음'} concurrent={conc.group(1) if conc else '-'} shell={shell.group(1) if shell else '-'}")
    ok = bool(online) and conc and conc.group(1) == "1" and shell and shell.group(1) == "pwsh"
    return ok, lines


def ac1405(c):
    p = c.project()
    if not p:
        return None, ["프로젝트 조회 실패"]
    head, htime = c.head(), _ts(c.head_time())
    _, pls = c.api.get(f"/projects/{p['id']}/pipelines", sha=head)
    if not pls:
        return False, [f"HEAD {head[:12]} 파이프라인 없음"]
    best, lines = None, []
    for pl in pls:
        _, jobs = c.api.get(f"/projects/{p['id']}/pipelines/{pl['id']}/jobs")
        for j in jobs or []:
            if j.get("name") == JOB:
                lines.append(f"pipeline={pl['id']} job={j['id']} status={j['status']} sha={(j.get('commit') or {}).get('id', '')[:12]} finished={j.get('finished_at')}")
                if j["status"] == "success" and best is None:
                    best = j
    if not best:
        return False, lines or ["verify 작업 없음"]
    fin = _ts(best.get("finished_at"))
    fresh = (best.get("commit") or {}).get("id") == head and fin and htime and fin >= htime
    lines.append(f"freshness: job_sha==HEAD {(best.get('commit') or {}).get('id') == head}, finished>=commit_time {bool(fin and htime and fin >= htime)}")
    return bool(fresh), lines


def ac1406(c):
    rc, out, err = c.run(["python3", "-B", os.path.join(c.root, "tools", "feed_config.py"), "status", "--infra", c.infra])
    leak = bool(PREFIX_RE.search(out + err))
    return rc == 0 and not leak, [f"feed_config status rc={rc} token_pattern_in_output={leak}"] + [G.scrub(x) for x in out.splitlines()]


def ac1417(c):
    secrets = [v for k, v in G.read_infra(c.infra).items() if ("TOKEN" in k and not k.endswith("EXPIRES")) and v and not G.is_empty(v)]
    hits = []

    def scan(label, text):
        if PREFIX_RE.search(text) or any(s in text for s in secrets):
            hits.append(label)

    # diff 는 이번에 더한 줄('+')만 본다 — 문맥 줄은 기준 커밋에 이미 있던 내용(예 a17 의 접두어 설명 문장)이라 누출이 아니다
    _, diff, _ = c.git("diff", BASE, "--", ".", timeout=60)
    scan("worktree diff(+줄)", "\n".join(x for x in diff.splitlines() if x.startswith("+") and not x.startswith("+++")))
    _, msgs, _ = c.git("log", "--format=%B", f"{BASE}..HEAD")
    scan("git log msg", msgs)
    _, untracked, _ = c.git("ls-files", "--others", "--exclude-standard")
    files = [os.path.join(G.REPO, f) for f in untracked.splitlines()]
    for d in SCAN_DIRS:
        for top, _, fs in os.walk(os.path.join(c.root, d)):
            files += [os.path.join(top, f) for f in fs]
    for f in files:
        if os.path.abspath(f) == os.path.abspath(c.infra) or not os.path.isfile(f) or os.path.getsize(f) > 20_000_000:
            continue
        with open(f, encoding="utf-8", errors="replace") as fh:
            scan(os.path.relpath(f, G.REPO), fh.read())
    return not hits, [f"scanned diff·log·{len(files)} files, secrets_known={len(secrets)}(값 비교, 출력 안 함), hits={len(hits)}"] + [f"  hit: {h}" for h in hits]


def canary1401(c):
    rc, _, _ = c.git("ls-remote", "--exit-code", "gitlab", "refs/heads/__b24_no_such_branch__", timeout=40)
    return rc == 2, [f"ls-remote --exit-code 없는 브랜치 rc={rc} (기대 2 = 원격에 실제로 물어 없음 확인)"]


CHECKS = {"AC-1401": ac1401, "AC-1403": ac1403, "AC-1404": ac1404, "AC-1405": ac1405, "AC-1406": ac1406,
          "AC-1417": ac1417, "CANARY-1401": canary1401, **F.CHECKS, **D.CHECKS, **R.CHECKS}
NEED_API = {"AC-1403", "AC-1404", "AC-1405", "AC-1407", "AC-1408", "AC-1413"} | R.NEED_API


def check(ac, cfg, infra, ctx=None, write=True):
    fn = CHECKS.get(ac.upper())
    if not fn:
        print(f"알 수 없는 항목: {ac} (가능: {', '.join(CHECKS)})")
        return 2
    c = ctx or Ctx(cfg, infra)
    if ac.upper() in NEED_API and c.api is None:
        print("WAIT_USER_ACTION XKXK_GITLAB_OPS_TOKEN")
        return 3
    ok, lines = fn(c)
    head, now = c.head(), datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    verdict = "PASS" if ok else ("판정불가" if ok is None else "FAIL")
    lines = [G.scrub(x) for x in lines]
    for x in lines:
        print(x)
    print(f"evidence head={head[:12]} at={now}")
    print(f"{ac.upper()}: {verdict}")
    if write:
        d = os.path.join(c.root, "logs", "b24")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, f"check_{ac.upper()}.json"), "w", encoding="utf-8") as f:
            json.dump({"ac": ac.upper(), "verdict": verdict, "head": head, "at": now, "lines": lines}, f, ensure_ascii=False, indent=1)
    return 0 if ok else (2 if ok is None else 1)


class _FakeApi:
    def __init__(self, routes):
        self.routes = routes

    def pid(self, p):
        return p.replace("/", "%2F")

    def get(self, path, **kw):
        return self.routes.get(path, (404, None))


def self_test():
    import tempfile
    import gitlab_ctl_check_rel_selftest as RS  # B25 판 게시 판정 자체 시험(300줄 분할)
    fails = []

    def t(name, cond):
        print(f"  {'ok ' if cond else 'NG '} {name}")
        if not cond:
            fails.append(name)

    H = "a" * 40
    t("scrub 토큰 가림", G.scrub("x " + "gl" + "pat-abcDEF123 y " + "gl" + "rt-zz_9 z", []) == "x *** y *** z")
    t("scrub 알려진 값 가림", G.scrub("값=secretvalue1", ["secretvalue1"]) == "값=***")
    with tempfile.TemporaryDirectory() as td:
        inf = os.path.join(td, "INFRA.md")
        with open(inf, "w", encoding="utf-8", newline="") as f:
            f.write("# t\r\n## 10. 피드\r\n- XKXK_FEED_URL: 사용자 기재\r\n\r\n## 11. 끝\r\n")
        G.set_infra(inf, "XKXK_FEED_URL", "http://h/i")
        G.set_infra(inf, "XKXK_GITLAB_OPS_TOKEN", FAKE)
        G.set_infra(inf, "XKXK_GITLAB_OPS_TOKEN_EXPIRES", "2027-01-01")
        raw = open(inf, "rb").read().decode()
        v = G.read_infra(inf)
        t("set_infra 교체·추가·CRLF 유지", v.get("XKXK_FEED_URL") == "http://h/i" and v.get("XKXK_GITLAB_OPS_TOKEN") == FAKE
          and "\n" not in raw.replace("\r\n", "") and raw.index("10.4") < raw.index("## 11."))
        cfg = G.load_cfg(env={}, infra=inf)
        t("load_cfg 기본값·INFRA", cfg["XKXK_GITLAB_PROJECT"] == "xkxk/xkxk" and cfg["XKXK_FEED_URL"] == "http://h/i")

        def fgit(*a, timeout=60):
            if a[:2] == ("remote", "get-url"):
                return 0, "ssh://git@172.10.74.2:2424/xkxk/xkxk.git\n", ""
            if a[0] == "ls-remote" and "--exit-code" in a:
                return 2, "", ""
            if a[0] == "ls-remote":
                return 0, f"{H}\trefs/heads/main\n", ""
            if a[:2] == ("rev-parse", "HEAD"):
                return 0, H + "\n", ""
            if a[0] == "log" and "--format=%cI" in a:
                return 0, "2026-12-04T10:00:00+09:00\n", ""
            return 0, "", ""
        pr = {"id": 2}
        routes = {"/projects/xkxk%2Fxkxk": (200, pr), "/projects/2/pipelines": (200, [{"id": 9}]),
                  "/projects/2/pipelines/9/jobs": (200, [{"id": 5, "name": JOB, "status": "success", "commit": {"id": H},
                                                          "finished_at": "2026-12-04T02:00:00Z"}]),
                  "/projects/2/remote_mirrors": (200, [{"id": 1, "url": "ssh://git@github.com/k/x.git", "update_status": "finished"}]),
                  "/projects/2/repository/branches/main": (200, {"commit": {"id": H}}),
                  "/projects/2/runners": (200, [{"id": 7, "status": "online"}]), "/runners/7": (200, {"tag_list": [TAG]})}
        lad = os.path.join(td, "lad")
        os.makedirs(os.path.join(lad, "xkxk", "gitlab-runner"))
        with open(os.path.join(lad, "xkxk", "gitlab-runner", "config.toml"), "w") as f:
            f.write('concurrent = 1\n[[runners]]\n  shell = "pwsh"\n')
        frun = lambda cmd, **k: (0, H + "\n", "")  # noqa: E731
        c = Ctx(cfg, inf, api=_FakeApi(routes), git=fgit, run=frun, root=td, localappdata=lad)
        for ac in ("AC-1401", "AC-1403", "AC-1404", "AC-1405", "CANARY-1401"):
            t(f"{ac} 모의 PASS", check(ac, cfg, inf, ctx=c, write=False) == 0)
        routes["/projects/2/pipelines/9/jobs"] = (200, [{"id": 5, "name": JOB, "status": "success", "commit": {"id": H},
                                                         "finished_at": "2026-12-03T00:00:00Z"}])
        t("AC-1405 오래된 증거 FAIL(R10)", check("AC-1405", cfg, inf, ctx=c, write=False) == 1)
        routes["/runners/7"] = (200, {"tag_list": ["other"]})
        t("AC-1404 태그 불일치 FAIL", check("AC-1404", cfg, inf, ctx=c, write=False) == 1)
        c.git = lambda *a, timeout=60: (128, "", "") if "--exit-code" in a else fgit(*a)
        t("CANARY rc≠2 이면 성립 안 함", check("CANARY-1401", cfg, inf, ctx=c, write=False) == 1)
        c.git = lambda *a, timeout=60: (0, f"+++ b/x\n {FAKE} 문맥\n", "") if a[0] == "diff" else fgit(*a)
        t("AC-1417 diff 문맥 줄은 누출 아님", check("AC-1417", cfg, inf, ctx=c, write=False) == 0)
        c.git = lambda *a, timeout=60: (0, "+++ b/x\n+문서 설명: 토큰 접두어 `" + "gl" + "pat-` 리터럴 금지\n", "") if a[0] == "diff" else fgit(*a)
        t("AC-1417 접두어 언급만은 누출 아님", check("AC-1417", cfg, inf, ctx=c, write=False) == 0)
        c.git = lambda *a, timeout=60: (0, f"+++ b/x\n+{FAKE}\n", "") if a[0] == "diff" else fgit(*a)
        t("AC-1417 diff 더한 줄 누출 탐지", check("AC-1417", cfg, inf, ctx=c, write=False) == 1)
        os.makedirs(os.path.join(td, "logs", "b24"))
        with open(os.path.join(td, "logs", "b24", "x.log"), "w") as f:
            f.write("leak " + FAKE)
        c.git = fgit
        t("AC-1417 누출 탐지(진양성)", check("AC-1417", cfg, inf, ctx=c, write=False) == 1)
        F.self_test(t, lambda r, root: Ctx(cfg, inf, api=_FakeApi(r), git=fgit, run=frun, root=root), os.path.join(td, "feed"))
        D.self_test(t, lambda run, root: Ctx(cfg, inf, git=fgit, run=run, root=root), os.path.join(td, "docs"))
        RS.self_test(t, lambda r, root, g: Ctx(cfg, inf, api=_FakeApi(r), git=g, run=frun, root=root), os.path.join(td, "rel"))
    print(f"self-test: {'PASS' if not fails else 'FAIL ' + ','.join(fails)}")
    return 0 if not fails else 1
