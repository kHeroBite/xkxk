# gitlab_ctl.py check 의 판 게시 판정 — AC-1502·1504·1505·1506·1512·1513·1515 와 그 self-test(B25, 판 숫자는 props·매니페스트에서 읽고 토큰은 출력하지 않는다)
"""판정(근거는 plans/acceptance_criteria.json method 그대로):
  AC-1502  baseline_manifest(8개 서버 sha = artifacts/baseline 파일 sha, 판 = XkxkUiBaselineVersion)·baseline_eval(rc 0·경로 .<기준판>.nupkg·
           평가 끝 < pack 로그 시작)·publish_manifest.pack_log(.rc 0·머리 version=<판>·'error CP'·'불필요한 비표시 오류' 0)·허용 속성 없음·
           셸 억제 파일 없음·git diff 4ca82a2 -- PublicAPI*.txt 빈 값.
  AC-1504  publish_manifest 11개 = 게시 대상(xkxk), 서버(피드 다운로드 sha)·로컬 artifacts/feed sha 가 매니페스트와 같고 판당 nupkg 1개,
           기준판(이전 판) 11개가 판당 1개로 남아 있고 매니페스트보다 먼저 게시됐다.
  AC-1505  pack_consume.json(server·현재 판) smoke 로그의 '# --- 앱 로그' 구간에 'channel=prod debug=False' 1줄 이상·'channel=dev' 0.
  AC-1506  mcp_external.json(판·docs_hit·NUGET_PACKAGES 격리) + mcp_smoke_published.json(rc 0·failed 0·M-1~M-4 사례·exe 저장소 밖·
           started ≥ MCP 패키지 게시 시각).
  AC-1512  원격 main HEAD 커밋 파이프라인의 xkxk_ui_verify·xkxk_ui_pack 이 success, 그 커밋의 src props 판 = 현재 판(git fetch 없음).
  AC-1513  source_hashes 경로·blob = 원격 main HEAD 트리(src·templates·mcp·docs), pack 로그 시작 > 스냅샷, 매니페스트 뒤 시작한 pack_local 로그 0.
  AC-1515  토큰 값(설정에서 메모리로만)·토큰 형식이 logs/b25·이번 회차 logs/b24·base_sha..원격 main 의 diff(+줄)·커밋 메시지에 없다.
"""
import datetime
import glob
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import baseline_fetch as BF  # noqa: E402 — 피드 다운로드(feed_client)·기준판 읽기
import feed_config as FC  # noqa: E402
import gitlab_ctl_api as G  # noqa: E402
import gitlab_ctl_check_feed as F  # noqa: E402 — version_of·_packages·PC_JSON·MCP_JSON

B25 = os.path.join("logs", "b25")
BM, BE, PM, SH, MS = (os.path.join(B25, n) for n in ("baseline_manifest.json", "baseline_eval.json", "publish_manifest.json",
                                                    "source_hashes.json", "mcp_smoke_published.json"))
SUPP = os.path.join("src", "xkxk.frameworks.ui.shell", "CompatibilitySuppressions.xml")
PERMIT, API_BASE, PREFIX = "ApiCompatPermitUnnecessarySuppressions", "4ca82a2", "frameworks/ui/"
JOBS, AREAS = ("xkxk_ui_verify", "xkxk_ui_pack"), ("src", "templates", "mcp", "docs")
MCASES = ("search_docs:화면 추가", "search_docs:창 열기", "explain_diagnostic:NU1302", "explain_diagnostic:CS0103", "manifest:location", "new_project_guide")
LIBS = BF.PC.LIBS


def _j(c, rel):
    p = os.path.join(c.root, rel)
    return json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else None


def _ts(s):
    try:
        d = datetime.datetime.fromisoformat(str(s or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.astimezone()


def _sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.isfile(p) else None


def _read(p):
    return open(p, encoding="utf-8", errors="replace").read() if os.path.isfile(p) else None


def _start(text):
    m = re.search(r"(?m)^# pack_local start (\S+ \S+)", text or "")
    return m.group(1) if m else None


def _xk(ver):
    return [n for n in FC.targets(ver) if n.startswith("xkxk.")]


def _remote_main(c):
    p = c.project()
    st, b = c.api.get(f"/projects/{p['id']}/repository/branches/main") if p else (0, None)
    return p, ((b or {}).get("commit") or {}).get("id") if st == 200 and isinstance(b, dict) else None


def ac1502(c):
    r, ver, bver = c.root, F.version_of(c.root), BF.baseline_version(c.root)
    bm, be, pm = _j(c, BM), _j(c, BE), _j(c, PM)
    if bm is None or be is None or pm is None:
        return False, [f"증거 없음 baseline_manifest={bm is not None} baseline_eval={be is not None} publish_manifest={pm is not None}"]
    its = bm.get("items") or []
    bad = [x.get("file") for x in its if not (str(x.get("file", "")).endswith(f".{bver}.nupkg")
                                              and _sha(os.path.join(r, "artifacts", "baseline", x["file"])) == x.get("server_sha256"))]
    good = bm.get("rc") == 0 and bm.get("version") == bver and len(its) == len(LIBS) and not bad
    rows = be.get("rows") or []
    evok = be.get("rc") == 0 and len(rows) == len(LIBS) and all(
        x.get("rc") == 0 and str(x.get("value", "")).replace("\\", "/").endswith(f"{x.get('id')}.{bver}.nupkg") for x in rows)
    lp = os.path.join(r, pm.get("pack_log") or "-")
    text = _read(lp) or ""
    prc = (_read(lp + ".rc") or "없음").strip()  # pack_local.sh 는 <로그>.log.rc 를 쓴다(실측)
    head = next((x for x in text.splitlines() if x.startswith("# pack_local start")), "")
    st, et = _ts(_start(text)), _ts(be.get("finished_at"))
    order = bool(st and et and et < st)
    cp, unn = len(re.findall(r"error CP\d*", text)), text.count("불필요한 비표시 오류")
    extra = re.search(r"extra=(\S+)", head)
    files = [p for pat in ("Directory.Build.props", "Directory.Build.targets", "src/**/*.props", "src/**/*.targets", "src/**/*.csproj")
             for p in glob.glob(os.path.join(r, pat), recursive=True)]
    permit = [os.path.relpath(p, r) for p in files if PERMIT in (_read(p) or "")]
    supp = os.path.exists(os.path.join(r, SUPP))
    rc, diff, _ = c.git("diff", "--name-only", API_BASE, "--", PREFIX + "*PublicAPI*.txt")
    lines = [f"baseline_manifest version={bm.get('version')}(기준판 {bver}) rc={bm.get('rc')} items={len(its)} sha 불일치={bad} "
             f"local_match={sum(1 for x in its if x.get('local_match'))}/{len(its)}",
             f"baseline_eval rc={be.get('rc')} rows={len(rows)} 경로 .{bver}.nupkg={evok} 평가 끝 {be.get('finished_at')} < pack 시작 {_start(text)} → {order}",
             f"pack_log={pm.get('pack_log')} .rc={prc} 머리 version={ver}={f'version={ver}' in head} error CP={cp} 불필요 억제={unn} "
             f"extra={extra.group(1) if extra else '-'}",
             f"허용 속성={permit or '없음'}(머리 {PERMIT in head}) 셸 억제 파일={supp} PublicAPI diff {API_BASE} rc={rc} 파일={len(diff.split())}"]
    ok = (good and evok and order and prc == "0" and f"version={ver}" in head and cp == 0 and unn == 0 and not permit
          and PERMIT not in head and not supp and rc == 0 and not diff.strip())
    return ok, lines


def _files(c, p, pkg):
    _, fs = c.api.get(f"/projects/{p['id']}/packages/{pkg['id']}/package_files")
    return [f for f in fs or [] if str(f.get("file_name", "")).endswith(".nupkg")]


def ac1504(c):
    r, pm = c.root, _j(c, PM)
    if pm is None:
        return False, [f"증거 없음 {PM}"]
    ver, bver = F.version_of(r), BF.baseline_version(r)
    want, man = _xk(ver), {x["name"]: x.get("sha256") for x in pm.get("items") or []}
    ok = pm.get("version") == ver and sorted(man) == sorted(want) and len(want) == FC.expected_count() - 1
    lbad = [n for n in want if _sha(os.path.join(r, "artifacts", "feed", n)) != man.get(n)]
    p, pk = c.project(), F._packages(c)
    get = getattr(c, "feed_get", None)
    if get is None:
        frc, get = BF.feed_client(log=lambda m: None)
        if frc:
            return None, [f"피드 읽기 자격증명·색인 rc={frc} — 판정 불가"]
    if not p or pk is None:
        return None, ["packages API 실패"]
    sbad = []
    for n in want:
        pid = n[: -len(f".{ver}.nupkg")]
        x = [q for q in pk if q.get("name") == pid and q.get("version") == ver]
        nf = len(_files(c, p, x[0])) if len(x) == 1 else 0
        try:
            s = BF.sha256(get(pid, ver))
        except OSError:
            s = None
        if len(x) != 1 or nf != 1 or s != man.get(n):
            sbad.append(f"{n}(pkg={len(x)} nupkg={nf} sha={'일치' if s == man.get(n) else '불일치·없음'})")
    pmt, old = _ts(pm.get("created_at")), []
    for n in _xk(bver):
        pid = n[: -len(f".{bver}.nupkg")]
        x = [q for q in pk if q.get("name") == pid and q.get("version") == bver]
        made = _ts(x[0].get("created_at")) if len(x) == 1 else None
        if len(x) != 1 or len(_files(c, p, x[0])) != 1 or not (made and pmt and made < pmt):
            old.append(n)
    lines = [f"manifest version={pm.get('version')}(현재 {ver}) items={len(man)}/{len(want)} created_at={pm.get('created_at')}",
             f"서버 sha·판당 1개 불일치={len(sbad)}/{len(want)} 로컬 artifacts/feed sha 불일치={len(lbad)}/{len(want)} 기준판 {bver} 불변 위반={len(old)}/{len(_xk(bver))}"]
    lines += [f"  server: {x}" for x in sbad] + [f"  local: {x}" for x in lbad] + [f"  {bver}: {x}" for x in old]
    return ok and not sbad and not lbad and not old, lines


def ac1505(c):
    d = _j(c, F.PC_JSON)
    if d is None:
        return False, [f"증거 없음 {F.PC_JSON}"]
    ver = F.version_of(c.root)
    sm = next((s for s in d.get("steps") or [] if s.get("name") == "smoke"), {})
    text = _read(os.path.join(c.root, sm.get("log") or "-")) or ""
    parts = re.split(r"(?m)^# --- 앱 로그$", text, maxsplit=1)
    sec = parts[1] if len(parts) == 2 else None
    n_prod = len(re.findall(r"channel=prod debug=False", sec or ""))
    n_dev = (sec or "").count("channel=dev")
    ok = d.get("feed") == "server" and d.get("version") == ver and sm.get("rc") == 0 and sec is not None and n_prod >= 1 and n_dev == 0
    return ok, [f"pack_consume feed={d.get('feed')} version={d.get('version')}(현재 {ver}) smoke rc={sm.get('rc')} log={sm.get('log')}",
                f"앱 로그 구간={'있음' if sec is not None else '없음'} 'channel=prod debug=False'={n_prod} 'channel=dev'={n_dev}"]


def ac1506(c):
    ver, ext, ms, pk = F.version_of(c.root), _j(c, F.MCP_JSON), _j(c, MS), F._packages(c)
    if pk is None:
        return None, ["packages API 실패"]
    made = max((t for t in (_ts(x.get("created_at")) for x in pk if x.get("name") == F.MCP_ID and x.get("version") == ver) if t), default=None)
    e, dh, iso = ext or {}, (ext or {}).get("docs_hit") or {}, (ext or {}).get("nuget_packages_isolated") or {}
    e_ok = (e.get("rc") == 0 and (e.get("get_version_info") or {}).get("version") == ver and dh.get("ok") is True
            and any("10_판_호환_변경기록" in str(x) for x in dh.get("docs") or []) and iso.get("ok") is True)
    m = ms or {}
    cases = {x.get("name"): x.get("ok") for x in m.get("cases") or []}
    miss = [k for k in MCASES if cases.get(k) is not True]
    repo = os.path.normpath(os.path.join(c.root, "..", ".."))
    exe = str(m.get("exe") or "")
    outside = bool(exe) and not os.path.abspath(exe).startswith(repo + os.sep)
    st = _ts(m.get("started"))
    fresh = bool(st and made and st >= made)
    ok = e_ok and bool(made) and m.get("rc") == 0 and m.get("failed") == 0 and bool(cases) and not miss and outside and fresh
    return ok, [f"mcp_external rc={e.get('rc')} version={(e.get('get_version_info') or {}).get('version')}(현재 {ver}) docs_hit={dh.get('ok')} "
                f"docs={dh.get('docs')} NUGET_PACKAGES 격리={iso.get('ok')}",
                f"mcp_smoke_published rc={m.get('rc')} cases={len(cases)} failed={m.get('failed')} M-1~M-4 누락={miss} exe 저장소 밖={outside}",
                f"freshness: started {m.get('started')} >= MCP {ver} 게시 {made.isoformat(timespec='seconds') if made else '-'} → {fresh}"]


def ac1512(c):
    p, sha = _remote_main(c)
    if not sha:
        return None, ["원격 main 조회 실패"]
    _, pls = c.api.get(f"/projects/{p['id']}/pipelines", sha=sha)
    lines, best = [f"remote main={sha[:12]} pipelines={len(pls or [])}"], None
    for pl in pls or []:
        _, jobs = c.api.get(f"/projects/{p['id']}/pipelines/{pl['id']}/jobs")
        last = {}
        for j in jobs or []:
            if j.get("name") in JOBS and j.get("id", 0) >= last.get(j["name"], {}).get("id", -1):
                last[j["name"]] = j
        lines.append(f"  pipeline={pl['id']} " + " ".join(f"{n}={last.get(n, {}).get('status', '없음')}" for n in JOBS))
        if all(last.get(n, {}).get("status") == "success" for n in JOBS):
            best = pl
            break
    _, raw = c.api.get(f"/projects/{p['id']}/repository/files/{c.api.pid(PREFIX + 'src/Directory.Build.props')}/raw", ref=sha)
    m = re.search(r"<PackageVersion>\s*([^<\s]+)\s*</PackageVersion>", raw if isinstance(raw, str) else "")
    ver = F.version_of(c.root)
    lines.append(f"원격 커밋 판={m.group(1) if m else '-'}(현재 {ver}) success 파이프라인={best['id'] if best else '없음'}")
    return bool(best and m and m.group(1) == ver), lines


def ac1513(c):
    sh, pm = _j(c, SH), _j(c, PM)
    if sh is None or pm is None:
        return False, [f"증거 없음 source_hashes={sh is not None} publish_manifest={pm is not None}"]
    _, sha = _remote_main(c)
    if not sha:
        return None, ["원격 main 조회 실패"]
    if c.git("cat-file", "-e", sha + "^{commit}")[0] != 0:
        return None, [f"원격 main {sha[:12]} 커밋이 로컬에 없다 — git fetch gitlab 뒤 다시 판정"]
    _, tree, _ = c.git("ls-tree", "-r", "-z", sha, "--", *[PREFIX + a for a in AREAS])
    remote = {e.split("\t", 1)[1]: e.split()[2] for e in tree.split("\0") if "\t" in e}
    fs = sh.get("files") or {}
    only_s, only_t = sorted(set(fs) - set(remote)), sorted(set(remote) - set(fs))
    diff = sorted(k for k in fs if k in remote and remote[k] != fs[k].get("blob"))
    t_sh, start, pmt = _ts(sh.get("created_at")), _ts(pm.get("pack_log_start")), _ts(pm.get("created_at"))
    order = bool(t_sh and start and start > t_sh)
    later = [os.path.basename(g) for g in glob.glob(os.path.join(c.root, "logs", "pack_local_*.log"))
             if pmt and (_ts(_start(_read(g))) or pmt) > pmt]
    repo = os.path.normpath(os.path.join(c.root, "..", ".."))
    mt = sum(1 for k, v in fs.items() if os.path.isfile(os.path.join(repo, k)) and datetime.datetime.fromtimestamp(
        os.path.getmtime(os.path.join(repo, k))).astimezone().isoformat(timespec="seconds") != v.get("mtime"))
    lines = [f"remote main={sha[:12]} 스냅샷 {len(fs)}개·트리 {len(remote)}개 스냅샷만={len(only_s)} 트리만={len(only_t)} blob 다름={len(diff)}",
             f"pack 시작 {pm.get('pack_log_start')} > 스냅샷 {sh.get('created_at')} → {order}, 매니페스트({pm.get('created_at')}) 뒤 pack_local 로그={later}",
             f"(보조) 스냅샷 뒤 mtime 바뀐 파일={mt}"] + [f"  {k}: {x}" for k, xs in (("스냅샷만", only_s), ("트리만", only_t), ("blob", diff)) for x in xs[:20]]
    return not only_s and not only_t and not diff and order and not later, lines


def ac1515(c):
    secrets = [c.cfg.get(k) for k in G.SECRET_KEYS if c.cfg.get(k)]
    pm = _j(c, PM)
    if not secrets or pm is None:
        return None, [f"판정 불가: 토큰 {len(secrets)}개 읽음, publish_manifest={'있음' if pm else '없음'}"]
    head, src = c.head(), "local HEAD"
    if c.api is not None:
        _, sha = _remote_main(c)
        head, src = (sha, "remote main") if sha else (head, src)
    base, hits = pm.get("base_sha") or "", []

    def scan(label, text):
        if G.PREFIX_RE.search(text or "") or any(s in (text or "") for s in secrets):
            hits.append(label)
    rc, diff, _ = c.git("diff", f"{base}..{head}", timeout=60)
    rc2, msgs, _ = c.git("log", "--format=%B", f"{base}..{head}")
    if rc or rc2:
        return None, [f"커밋 범위 {base[:12]}..{head[:12]} 읽기 실패 rc={rc}/{rc2}"]
    scan("commit diff(+줄)", "\n".join(x for x in diff.splitlines() if x.startswith("+") and not x.startswith("+++")))
    scan("commit messages", msgs)
    starts = [t for t in (_ts((_j(c, p) or {}).get(k)) for p, k in ((BM, "started_at"), (SH, "created_at"), (PM, "created_at"))) if t]
    t0 = min(starts).timestamp() if starts else 0
    files = [os.path.join(d, f) for d, _, fs in os.walk(os.path.join(c.root, B25)) for f in fs]
    files += [os.path.join(d, f) for d, _, fs in os.walk(os.path.join(c.root, "logs", "b24")) for f in fs
              if os.path.getmtime(os.path.join(d, f)) >= t0]
    for f in files:
        if os.path.getsize(f) <= 20_000_000:
            scan(os.path.relpath(f, c.root), _read(f))
    return not hits, [f"범위 {base[:12]}..{head[:12]}({src}) 토큰 {len(secrets)}개(값 비교, 출력 안 함) 파일 {len(files)}개 적중={len(hits)}"] + [f"  hit: {h}" for h in hits]


CHECKS = {"AC-1502": ac1502, "AC-1504": ac1504, "AC-1505": ac1505, "AC-1506": ac1506, "AC-1512": ac1512, "AC-1513": ac1513, "AC-1515": ac1515}
NEED_API = {"AC-1504", "AC-1506", "AC-1512", "AC-1513"}
