# 서버 GitLab 의 xkxk 정본(그룹·프로젝트·토큰·미러·CI 변수·러너 토큰)을 멱등하게 만들고 상태·AC 를 판정하는 운영 도구(B24, 값 출력 금지)
"""사용(영역 루트 기준):
  python3 -B tools/gitlab_ctl.py status                      조회만(그룹·프로젝트·미러·러너·변수·파이프라인 요약)
  python3 -B tools/gitlab_ctl.py setup                       ensure-group → ensure-project → ensure-remote 를 차례로(멱등)
  python3 -B tools/gitlab_ctl.py ensure-token                pd-front 운영 PAT(api, 364일 — 서버 상한이 발급일+365일 미만)를 gitlab-shell 로 발급해 INFRA §10.4 에 기록(있으면 건너뜀)
  python3 -B tools/gitlab_ctl.py ensure-group|ensure-project|ensure-remote|ensure-mirror|ensure-feed-tokens|ensure-variables
  python3 -B tools/gitlab_ctl.py runner-token                프로젝트 러너 인증 토큰을 만들어 --out 파일(600)에만 쓴다
  python3 -B tools/gitlab_ctl.py pipeline [<sha>]            그 커밋(기본 HEAD)의 파이프라인·작업 상태
  python3 -B tools/gitlab_ctl.py packages                    프로젝트 패키지 목록(이름·판)
  python3 -B tools/gitlab_ctl.py check <AC-ID>               AC-1401·1403·1404·1405·1406·1417·CANARY-1401 판정(gitlab_ctl_check.py), AC-1407·1408·1413(_feed)·
                                                             AC-1414·1415·1419(_docs)·AC-1502·1504·1505·1506·1512·1513·1515(_rel, B25 판 게시)
  python3 -B tools/gitlab_ctl.py --self-test                 모의 응답으로 자체 확인
설정은 환경변수 → INFRA.md §10(gitlab_ctl_api.py 머리말) 순으로 읽는다. 쓰기는 xkxk 네임스페이스와 pd-front 본인 토큰에만 한다.
rc: 0 정상 · 1 실패 · 2 인자 오류 · 3 설정 없음(WAIT_USER_ACTION).
"""
import argparse
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gitlab_ctl_api as G  # noqa: E402

GROUP, MIRROR_TITLE, TAG = "xkxk", "gitlab-push-mirror-xkxk", "xkxk-win-shell"
# 피드 토큰은 배포 토큰(같은 사용자명 FEED_USER) — 프로젝트 액세스 토큰은 토큰마다 봇 사용자명이 달라 USER 키 1개로 둘 다 인증할 수 없고 scope 도 넓다(B24 실측)
FEED_USER = "xkxk-feed"
FEED_TOKENS = (("xkxk-feed-push", ["read_package_registry", "write_package_registry"], "XKXK_FEED_PUSH_TOKEN"),
               ("xkxk-feed-read", ["read_package_registry"], "XKXK_FEED_READ_TOKEN"))


def say(msg, cfg=None):
    sec = [cfg.get(k) for k in G.SECRET_KEYS] if cfg else []
    print(G.scrub(str(msg), sec))


def need_api(cfg):
    if not cfg.get("XKXK_GITLAB_OPS_TOKEN"):
        say("WAIT_USER_ACTION XKXK_GITLAB_OPS_TOKEN (먼저 ensure-token)")
        return None
    return G.Api(cfg["XKXK_GITLAB_URL"], cfg["XKXK_GITLAB_OPS_TOKEN"])


def project(api, cfg):
    st, p = api.get("/projects/" + api.pid(cfg["XKXK_GITLAB_PROJECT"]))
    return p if st == 200 else None


def ensure_token(cfg, infra):
    if cfg.get("XKXK_GITLAB_OPS_TOKEN"):
        say(f"ensure-token: 있음 token={G.MASK} fp={G.fp(cfg['XKXK_GITLAB_OPS_TOKEN'])}")
        return 0
    rc, tok, exp, msg = G.ssh_pat(cfg["XKXK_GITLAB_SSH"], "xkxk-ops-" + datetime.date.today().strftime("%Y%m%d"), ["api"], 364)
    if rc != 0 or not tok:
        say(f"ensure-token: 실패 rc={rc} {msg}")
        return 1
    G.set_infra(infra, "XKXK_GITLAB_OPS_TOKEN", tok)
    G.set_infra(infra, "XKXK_GITLAB_OPS_TOKEN_EXPIRES", exp or "?")
    say(f"ensure-token: 발급·기록 token={G.MASK} fp={G.fp(tok)} expires={exp}", {"XKXK_GITLAB_OPS_TOKEN": tok})
    return 0


def ensure_group(api, cfg):
    st, g = api.get("/groups/" + GROUP)
    if st == 200:
        say(f"ensure-group: 있음 id={g['id']} visibility={g['visibility']}")
        return 0
    st, g = api.call("POST", "/groups", {"name": GROUP, "path": GROUP, "visibility": "private"})
    say(f"ensure-group: 생성 http={st} id={g.get('id') if isinstance(g, dict) else '-'} {'' if st == 201 else g}")
    return 0 if st == 201 else 1


def ensure_project(api, cfg):
    if project(api, cfg):
        say("ensure-project: 있음")
        return 0
    st, g = api.get("/groups/" + GROUP)
    if st != 200:
        say("ensure-project: 그룹 없음(먼저 ensure-group)")
        return 1
    name = cfg["XKXK_GITLAB_PROJECT"].split("/")[-1]
    st, p = api.call("POST", "/projects", {"name": name, "path": name, "namespace_id": g["id"], "visibility": "private",
                                           "default_branch": "main", "initialize_with_readme": False})
    say(f"ensure-project: 생성 http={st} id={p.get('id') if isinstance(p, dict) else '-'} {'' if st == 201 else p}")
    return 0 if st == 201 else 1


def ensure_remote(cfg):
    host, _, port = cfg["XKXK_GITLAB_SSH"].partition(":")
    url = f"ssh://git@{host}:{port}/{cfg['XKXK_GITLAB_PROJECT']}.git"
    rc, cur, _ = G.git("remote", "get-url", "gitlab")
    if rc == 0:
        ok = cur.strip() == url
        say(f"ensure-remote: 있음 일치={ok} {cur.strip()}")
        return 0 if ok else 1
    rc, _, err = G.git("remote", "add", "gitlab", url)
    say(f"ensure-remote: 추가 rc={rc} {url} {err.strip()}")
    return rc


def mirror_of(api, pid):
    st, ms = api.get(f"/projects/{pid}/remote_mirrors")
    return [m for m in ms if "github.com" in m.get("url", "")] if st == 200 else []


def ensure_mirror(api, cfg):
    # GitLab push 미러(SSH 공개키) → 공개키를 GitHub 쓰기 배포 키로 등록 → 미러 동기화 요청
    p = project(api, cfg)
    if not p:
        say("ensure-mirror: 프로젝트 없음")
        return 1
    ms = mirror_of(api, p["id"])
    if not ms:
        url = f"ssh://git@github.com/{cfg['XKXK_GITHUB_MIRROR']}.git"
        st, m = api.call("POST", f"/projects/{p['id']}/remote_mirrors",
                         {"url": url, "enabled": True, "auth_method": "ssh_public_key", "keep_divergent_refs": False})
        say(f"ensure-mirror: 생성 http={st} {'' if st == 201 else m}")
        if st != 201:
            return 1
        ms = [m]
    m = ms[0]
    st, k = api.get(f"/projects/{p['id']}/remote_mirrors/{m['id']}/public_key")
    key = k.get("public_key") if st == 200 and isinstance(k, dict) else None
    if not key:
        say(f"ensure-mirror: 공개키 조회 실패 http={st}")
        return 1
    rc, out, err = G.run(["gh", "api", f"repos/{cfg['XKXK_GITHUB_MIRROR']}/keys", "--jq", ".[].key"])
    have = any(key.split()[1] in ln for ln in out.splitlines()) if rc == 0 else False
    if not have:
        rc, out, err = G.run(["gh", "api", "-X", "POST", f"repos/{cfg['XKXK_GITHUB_MIRROR']}/keys", "-f", f"title={MIRROR_TITLE}",
                              "-F", "read_only=false", "-f", f"key={key}"])
        say(f"ensure-mirror: GitHub 배포 키 등록 rc={rc} {err.strip()[:200]}")
        if rc != 0:
            return 1
    else:
        say("ensure-mirror: GitHub 배포 키 있음")
    st, _ = api.call("POST", f"/projects/{p['id']}/remote_mirrors/{m['id']}/sync")
    say(f"ensure-mirror: 동기화 요청 http={st} mirror_id={m['id']} 이전상태={m.get('update_status') or m.get('last_update_status')}")
    return 0 if st in (200, 201, 204) else 1


def ensure_feed_tokens(api, cfg, infra):
    # 피드 게시(write+read_package_registry)·읽기(read_package_registry) 배포 토큰(364일). 이미 INFRA 에 있으면 건너뜀
    p = project(api, cfg)
    if not p:
        return 1
    exp = (datetime.date.today() + datetime.timedelta(days=364)).isoformat()
    rc = 0
    for name, scopes, key in FEED_TOKENS:
        if cfg.get(key):
            say(f"ensure-feed-tokens: {key} 있음 fp={G.fp(cfg[key])}")
            continue
        st, t = api.call("POST", f"/projects/{p['id']}/deploy_tokens",
                         {"name": name, "username": FEED_USER, "scopes": scopes, "expires_at": exp + "T00:00:00Z"})
        if st != 201:
            say(f"ensure-feed-tokens: {name} 실패 http={st} {t}")
            rc = 1
            continue
        G.set_infra(infra, key, t["token"])
        cfg[key] = t["token"]
        say(f"ensure-feed-tokens: {name} 발급·기록 token={G.MASK} fp={G.fp(t['token'])} expires={exp}", cfg)
    if rc == 0:
        G.set_infra(infra, "XKXK_FEED_URL", f"{cfg['XKXK_GITLAB_URL']}/api/v4/projects/{p['id']}/packages/nuget/index.json")
        G.set_infra(infra, "XKXK_FEED_USER", FEED_USER)
        G.set_infra(infra, "XKXK_FEED_TOKEN_EXPIRES", exp)
    return rc


def ensure_variables(api, cfg):
    # CI 변수 4키(masked·비보호) — 값은 INFRA 에서 읽어 넣고 출력하지 않는다
    p = project(api, cfg)
    if not p:
        return 1
    rc = 0
    for k in ("XKXK_FEED_URL", "XKXK_FEED_USER", "XKXK_FEED_PUSH_TOKEN", "XKXK_FEED_READ_TOKEN"):
        v = cfg.get(k)
        if not v:
            say(f"ensure-variables: {k} 값 없음")
            rc = 3
            continue
        body = {"key": k, "value": v, "masked": len(v) >= 8, "protected": False, "raw": True}
        st, _ = api.call("PUT", f"/projects/{p['id']}/variables/{k}", body)
        if st == 404:
            st, _ = api.call("POST", f"/projects/{p['id']}/variables", body)
        say(f"ensure-variables: {k} http={st} masked={body['masked']} value={G.MASK}")
        rc = rc or (0 if st in (200, 201) else 1)
    return rc


def runner_token(api, cfg, out):
    p = project(api, cfg)
    if not p or not out:
        say("runner-token: 프로젝트 또는 --out 없음")
        return 2
    st, r = api.call("POST", "/user/runners", {"runner_type": "project_type", "project_id": p["id"], "tag_list": TAG,
                                               "run_untagged": False, "locked": True, "description": "xkxk-win-shell (user process)"})
    if st != 201:
        say(f"runner-token: 실패 http={st} {r}")
        return 1
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(r["token"])
    say(f"runner-token: 생성 runner_id={r['id']} token={G.MASK} fp={G.fp(r['token'])} → {out}")
    return 0


def pipeline(api, cfg, sha):
    p = project(api, cfg)
    sha = sha or G.git("rev-parse", "HEAD")[1].strip()
    st, pls = api.get(f"/projects/{p['id']}/pipelines", sha=sha)
    if st != 200 or not pls:
        say(f"pipeline: {sha[:12]} 없음 http={st}")
        return 1
    pl = pls[0]
    _, jobs = api.get(f"/projects/{p['id']}/pipelines/{pl['id']}/jobs")
    say(f"pipeline: id={pl['id']} sha={sha[:12]} status={pl['status']} updated={pl.get('updated_at')}")
    for j in jobs or []:
        say(f"  job {j['name']} id={j['id']} status={j['status']} runner={(j.get('runner') or {}).get('id')}")
    return 0


def status(api, cfg):
    say(f"gitlab={cfg['XKXK_GITLAB_URL']} project={cfg['XKXK_GITLAB_PROJECT']} ops_token={'set fp=' + G.fp(cfg['XKXK_GITLAB_OPS_TOKEN']) if cfg.get('XKXK_GITLAB_OPS_TOKEN') else 'missing'}")
    rc, cur, _ = G.git("remote", "get-url", "gitlab")
    say(f"remote gitlab: {cur.strip() if rc == 0 else '없음'}")
    if not api:
        return 3
    st, g = api.get("/groups/" + GROUP)
    say(f"group {GROUP}: {'id=' + str(g['id']) if st == 200 else '없음 http=' + str(st)}")
    p = project(api, cfg)
    if not p:
        say("project: 없음")
        return 1
    say(f"project: id={p['id']} default_branch={p.get('default_branch')} visibility={p.get('visibility')}")
    for m in mirror_of(api, p["id"]):
        say(f"mirror: id={m['id']} enabled={m['enabled']} status={m.get('update_status')} last_ok={m.get('last_successful_update_at')}")
    _, rs = api.get(f"/projects/{p['id']}/runners")
    for r in rs or []:
        say(f"runner: id={r['id']} status={r.get('status')} desc={r.get('description')}")
    _, vs = api.get(f"/projects/{p['id']}/variables")
    say("variables: " + ",".join(f"{v['key']}(masked={v['masked']})" for v in vs or []))
    return 0


def packages(api, cfg):
    p = project(api, cfg)
    _, pk = api.get(f"/projects/{p['id']}/packages", per_page=100)
    for x in pk or []:
        say(f"package {x['name']} {x['version']} type={x['package_type']}")
    say(f"packages: {len(pk or [])}")
    return 0


def main(argv):
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("cmd", nargs="?")
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--infra", default=G.DEFAULT_INFRA)
    ap.add_argument("--out")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        import gitlab_ctl_check as C
        return C.self_test()
    cfg = G.load_cfg(infra=a.infra)
    if a.cmd == "check":
        import gitlab_ctl_check as C
        return C.check(a.arg or "", cfg, a.infra)
    if a.cmd == "ensure-token":
        return ensure_token(cfg, a.infra)
    if a.cmd == "ensure-remote":
        return ensure_remote(cfg)
    api = need_api(cfg)
    if a.cmd == "status":
        return status(api, cfg)
    if api is None:
        return 3
    table = {"ensure-group": lambda: ensure_group(api, cfg), "ensure-project": lambda: ensure_project(api, cfg),
             "ensure-mirror": lambda: ensure_mirror(api, cfg), "ensure-variables": lambda: ensure_variables(api, cfg),
             "ensure-feed-tokens": lambda: ensure_feed_tokens(api, cfg, a.infra),
             "runner-token": lambda: runner_token(api, cfg, a.out), "pipeline": lambda: pipeline(api, cfg, a.arg),
             "packages": lambda: packages(api, cfg),
             "setup": lambda: ensure_group(api, cfg) or ensure_project(api, cfg) or ensure_remote(cfg)}
    if a.cmd not in table:
        ap.print_help()
        return 2
    return table[a.cmd]()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
