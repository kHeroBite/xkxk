# ohoops UI 개발 가능 알림 판정기 — 게시·서버 소비 증거로 READY|NOT_READY 를 정해 알림문을 쓴다(B18 D7, UTODO-0025)
"""사용:
  python3 -B tools/ohoops_notice.py check [--evidence-dir logs/b24] [--out <md>] [--version V] [--todo <TODO.md>] [--publish-dir logs/publish_feed]
  python3 -B tools/ohoops_notice.py --self-test   (사례는 tools/ohoops_notice_selftest.py)

판정:
  READY     = 사내 피드 게시(AC-1407)와 서버 피드 소비(AC-1408) 증거가 둘 다 PASS 일 때(rc 0). B24 에서 A23(AC-812·813)을 이 둘로 바꿨다.
              B25: 각 증거의 판 표기(version=…)가 현재 판이고, 증거 시각(at, 없으면 파일 수정 시각)이 현재 판 실게시 시각
              (--publish-dir 의 publish_feed 기록 중 version=현재 판·dry_run false·rc 0 인 가장 늦은 <YYYYmmdd_HHMMSS>.json) 이후여야 한다.
              옛 판 증거·게시 전 증거·판 표기 없음·게시 기록 없음은 NOT_READY 와 사유로 남는다.
  NOT_READY = 하나라도 없거나 PASS 가 아닐 때(rc 3). WAIT·SKIP·판독 불가는 PASS 가 아니다.
  입력 오류 = 증거 폴더 없음·인자 오류·금지 문자열 검출(rc 2). 금지 문자열이면 파일을 쓰지 않는다.
증거 파일은 <evidence-dir>/<AC>.json {"id","result","evidence"}(design_contract I7)이다. 없으면 gitlab_ctl.py check 가 쓰는
<evidence-dir>/check_<AC>.json {"ac","verdict","lines"} 를 같은 뜻으로 읽는다.
--out 기본값은 <evidence-dir>/ohoops_notice.md, --version 기본값은 src/Directory.Build.props 의 PackageVersion 이다.
실제 통지(사용자 알림·ohoops 세션 통지)는 이 도구가 하지 않는다. odone 에서 리드가 이 알림문을 보고 한다.
"""
import datetime
import glob
import json
import os
import re
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPO = os.path.abspath(os.path.join(ROOT, "..", ".."))
AREA_REL = os.path.relpath(ROOT, REPO).replace(os.sep, "/")
# 하위 프로젝트 이름 규칙(저장소.하위폴더) — 이름 리터럴을 박지 않고 경로에서 만든다
PROJECT = ".".join([os.path.basename(REPO)] + AREA_REL.split("/"))
ENTRY = AREA_REL + "/docs/README.md"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feed_config  # noqa: E402 — 게시 대상 개수는 feed_config.expected_count() 가 정본(B25, 숫자 하드코딩 금지)

CONDS = [("AC-1407", "사내 피드 게시(publish_feed.sh, %d개)" % feed_config.expected_count()), ("AC-1408", "서버 피드 소비(pack_consume.sh --feed server·시험대 server 빌드)")]
ACTIONS = ["UTODO-0026", "UTODO-0027", "UTODO-0028"]
DEFAULT_TODO = os.path.join(ROOT, "plan", "90_결정관리", "03_향후과제_TODO.md")
DEFAULT_PROPS = os.path.join(ROOT, "src", "Directory.Build.props")
DEFAULT_PUB = os.path.join(ROOT, "logs", "publish_feed")  # publish_feed.sh 실행 기록 <YYYYmmdd_HHMMSS>.json {version,dry_run,rc}
VER_RE = re.compile(r"version=([0-9][^\s(),|;]*)")  # 증거 줄의 판 표기(gitlab_ctl check 첫 줄 'version=<판>')
# 타 세션 정보 노출 금지 — UUID 형식·team_name·state 낱말
FORBIDDEN = [
    ("UUID", re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")),
    ("team_name", re.compile(r"team_name", re.I)),
    ("state", re.compile(r"(?<![A-Za-z_])state(?![A-Za-z_])", re.I)),
]


def rd(p):
    with open(p, encoding="utf-8-sig") as f:
        return f.read()


def _naive(t):
    return t.astimezone().replace(tzinfo=None) if t is not None and t.tzinfo else t


def published_at(pub_dir, version):
    """현재 판을 실제로 게시한(dry_run 아님·rc 0) publish_feed 로그 중 가장 늦은 것의 시각(파일 이름 <YYYYmmdd_HHMMSS>.json). 없으면 None."""
    best = None
    for p in glob.glob(os.path.join(pub_dir or "", "*.json")):
        m = re.match(r"(\d{8}_\d{6})\.json$", os.path.basename(p))
        try:
            d = json.loads(rd(p)) if m else None
        except (OSError, ValueError):
            d = None
        if isinstance(d, dict) and d.get("version") == version and d.get("dry_run") is False and d.get("rc") == 0:
            t = datetime.datetime.strptime(m.group(1), "%Y%m%d_%H%M%S")
            best = t if best is None or t > best else best
    return best


def cond_status(ev_dir, ac, version, pub_at):
    """(충족 여부, 사유) — PASS·id 일치·evidence 있음에 더해(B25) 증거 속 판(version=…)이 현재 판이고
    증거 시각(at, 없으면 파일 수정 시각)이 현재 판 게시 시각 이후일 때만 충족."""
    p = os.path.join(ev_dir, ac + ".json")
    alt = os.path.join(ev_dir, "check_" + ac + ".json")  # gitlab_ctl.py check 형식(B24)
    if not os.path.isfile(p) and not os.path.isfile(alt):
        return False, "증거 파일 없음"
    src = p if os.path.isfile(p) else alt
    try:
        d = json.loads(rd(src))
        if not os.path.isfile(p) and isinstance(d, dict):
            d = {"id": d.get("ac"), "result": d.get("verdict"), "evidence": "; ".join(d.get("lines") or []), "at": d.get("at")}
    except (OSError, ValueError):
        return False, "증거 판독 불가"
    if not isinstance(d, dict) or d.get("id") != ac:
        return False, "증거 id 불일치"
    if d.get("result") != "PASS":
        return False, "result=%s" % d.get("result")
    if not d.get("evidence"):
        return False, "evidence 비어 있음"
    m = VER_RE.search(str(d.get("evidence")))
    if not m:
        return False, "증거에 판 표기(version=…) 없음"
    if m.group(1) != version:
        return False, "옛 판 증거(version=%s, 현재 %s)" % (m.group(1), version)
    if pub_at is None:
        return False, "현재 판 %s 게시 기록 없음(publish_feed 로그)" % version
    try:
        at = _naive(datetime.datetime.fromisoformat(str(d["at"]).replace("Z", "+00:00"))) if d.get("at") else None
    except ValueError:
        at = None
    at = at or datetime.datetime.fromtimestamp(os.path.getmtime(src))
    if at < pub_at:
        return False, "게시(%s) 전 증거(%s)" % (pub_at.isoformat(sep=" "), at.isoformat(sep=" ", timespec="seconds"))
    return True, "PASS"


def action_rows(todo):
    """UTODO-0026~0028 중 닫히지 않은 항목 [(id, 요지)]. TODO 파일이 없으면 전부 상태 미확인."""
    rows = {}
    if os.path.isfile(todo):
        for m in re.finditer(r"(?m)^\| (UTODO-00\d\d) \|(.*)$", rd(todo)):
            rows[m.group(1)] = [c.strip() for c in m.group(2).split("|")]
    out = []
    for k in ACTIONS:
        cells = rows.get(k)
        if cells is None:
            out.append((k, "상태 미확인(TODO 행 없음)"))
            continue
        cells = [c for c in cells if c]
        st = cells[-1] if cells else ""
        if re.match(r"(닫힘|완료)", st):
            continue
        summary = cells[0].split(" — ", 1)[-1].split(". ")[0] if cells else ""
        out.append((k, "%s (%s)" % (summary[:70], st or "상태 미기재")))
    return out


def read_version(props):
    if os.path.isfile(props):
        m = re.search(r"<PackageVersion>\s*([^<\s]+)\s*</PackageVersion>", rd(props))
        if m:
            return m.group(1)
    return "미확인"


def render(version, conds, actions):
    ready = all(ok for _, _, ok, _ in conds)
    st = "READY" if ready else "NOT_READY"
    L = ["# ohoops UI 개발 알림 판정", "", "status: " + st, "", "판: " + version, "",
         "## 조건", "", "| 조건 | 증거 | 충족 | 사유 |", "|---|---|---|---|"]
    for ac, name, ok, why in conds:
        L.append("| %s | %s.json | %s | %s |" % (name, ac, "예" if ok else "아니오", why))
    L += ["", "## 빠진 사용자 조치", ""]
    L += ["- %s %s" % a for a in actions] if actions else ["- 없음"]
    L += ["", "## 문서 진입점", "", "- `%s` (이 파일 기준 [docs/README.md](../../docs/README.md))" % ENTRY,
          "", "## 통지 문안", ""]
    if ready:
        L.append("- ohoops 세션: `[알림][프로젝트:%s] 별별UI %s 사내 피드 게시·소비 PASS — UI 개발 가능. 진입점 %s`"
                 % (PROJECT, version, ENTRY))
        L.append("- 사용자: 별별UI %s 사내 피드 게시·소비 PASS. ohoops UI 개발을 시작할 수 있다. 진입점 %s"
                 % (version, ENTRY))
        L.append("- ohoops 세션이 없으면 이 알림문에 \"ohoops 세션 없음 — 사용자 알림으로 대체\" 를 남긴다.")
    else:
        L.append("- ohoops 세션: 보내지 않는다(조건 미충족 상태의 착수 오해 방지).")
        L.append("- 사용자: ohoops UI 개발 보류 유지. 남은 사용자 조치 %s 를 마치면 다시 판정한다. 진입점 %s"
                 % ("·".join(a[0] for a in actions) or "없음", ENTRY))
    return st, "\n".join(L) + "\n"


def forbidden_hits(text):
    return [name for name, rx in FORBIDDEN if rx.search(text)]


def write_atomic(path, text):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".ohoops_notice_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def check(ev_dir, out=None, version=None, todo=DEFAULT_TODO, props=DEFAULT_PROPS, quiet=False, pub_dir=DEFAULT_PUB):
    def say(s):
        if not quiet:
            print(s)
    if not ev_dir or not os.path.isdir(ev_dir):
        say("ohoops_notice 입력 오류: 증거 폴더 없음 %s rc=2" % ev_dir)
        return 2
    out = out or os.path.join(ev_dir, "ohoops_notice.md")
    version = version if version is not None else read_version(props)
    if not version.strip() or "\n" in version or "|" in version:
        say("ohoops_notice 입력 오류: 판 값이 비었거나 줄바꿈·| 포함 rc=2")
        return 2
    pub_at = published_at(pub_dir, version)
    conds = [(ac, name) + cond_status(ev_dir, ac, version, pub_at) for ac, name in CONDS]
    st, text = render(version, conds, action_rows(todo))
    hits = forbidden_hits(text)
    if hits:
        say("ohoops_notice 쓰기 거부: 금지 문자열 %s 검출(파일 미작성) rc=2" % ",".join(hits))
        return 2
    write_atomic(out, text)
    rc = 0 if st == "READY" else 3
    shown = os.path.abspath(out)
    if shown.startswith(ROOT + os.sep):
        shown = os.path.relpath(shown, ROOT).replace(os.sep, "/")
    say("ohoops_notice status=%s out=%s rc=%d" % (st, shown, rc))
    return rc


def self_test():
    # 사례는 300줄 분할 관례대로 tools/ohoops_notice_selftest.py 에 둔다(B25)
    import ohoops_notice_selftest
    return ohoops_notice_selftest.run(sys.modules[__name__])


def main(argv):
    if "--self-test" in argv:
        return self_test()
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    if argv[0] != "check":
        print("ohoops_notice 입력 오류: 부명령은 check 또는 --self-test rc=2")
        return 2
    opts = {"--evidence-dir": os.path.join(ROOT, "logs", "b24"), "--out": None, "--version": None,
            "--todo": DEFAULT_TODO, "--publish-dir": DEFAULT_PUB}
    it = iter(argv[1:])
    for a in it:
        if a not in opts:
            print("ohoops_notice 입력 오류: 모르는 인자 %s rc=2" % a)
            return 2
        v = next(it, None)
        if v is None:
            print("ohoops_notice 입력 오류: %s 값 없음 rc=2" % a)
            return 2
        opts[a] = v
    ev = opts["--evidence-dir"]
    ev = ev if os.path.isabs(ev) else os.path.join(ROOT, ev)
    out = opts["--out"]
    out = out if (out is None or os.path.isabs(out)) else os.path.join(ROOT, out)
    pub = opts["--publish-dir"]
    pub = pub if os.path.isabs(pub) else os.path.join(ROOT, pub)
    return check(ev, out, opts["--version"], opts["--todo"], pub_dir=pub)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
