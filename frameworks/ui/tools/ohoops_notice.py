# ohoops UI 개발 가능 알림 판정기 — 게시·서버 소비 증거로 READY|NOT_READY 를 정해 알림문을 쓴다(B18 D7, UTODO-0025)
"""사용:
  python3 -B tools/ohoops_notice.py check [--evidence-dir logs/b24] [--out <md>] [--version V] [--todo <TODO.md>]
  python3 -B tools/ohoops_notice.py --self-test

판정:
  READY     = 사내 피드 게시(AC-1407)와 서버 피드 소비(AC-1408) 증거가 둘 다 PASS 일 때(rc 0). B24 에서 A23(AC-812·813)을 이 둘로 바꿨다.
  NOT_READY = 하나라도 없거나 PASS 가 아닐 때(rc 3). WAIT·SKIP·판독 불가는 PASS 가 아니다.
  입력 오류 = 증거 폴더 없음·인자 오류·금지 문자열 검출(rc 2). 금지 문자열이면 파일을 쓰지 않는다.
증거 파일은 <evidence-dir>/<AC>.json {"id","result","evidence"}(design_contract I7)이다. 없으면 gitlab_ctl.py check 가 쓰는
<evidence-dir>/check_<AC>.json {"ac","verdict","lines"} 를 같은 뜻으로 읽는다.
--out 기본값은 <evidence-dir>/ohoops_notice.md, --version 기본값은 src/Directory.Build.props 의 PackageVersion 이다.
실제 통지(사용자 알림·ohoops 세션 통지)는 이 도구가 하지 않는다. odone 에서 리드가 이 알림문을 보고 한다.
"""
import json
import os
import re
import shutil
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPO = os.path.abspath(os.path.join(ROOT, "..", ".."))
AREA_REL = os.path.relpath(ROOT, REPO).replace(os.sep, "/")
# 하위 프로젝트 이름 규칙(저장소.하위폴더) — 이름 리터럴을 박지 않고 경로에서 만든다
PROJECT = ".".join([os.path.basename(REPO)] + AREA_REL.split("/"))
ENTRY = AREA_REL + "/docs/README.md"
CONDS = [("AC-1407", "사내 피드 게시(publish_feed.sh, 11개)"), ("AC-1408", "서버 피드 소비(pack_consume.sh --feed server·시험대 server 빌드)")]
ACTIONS = ["UTODO-0026", "UTODO-0027", "UTODO-0028"]
DEFAULT_TODO = os.path.join(ROOT, "plan", "90_결정관리", "03_향후과제_TODO.md")
DEFAULT_PROPS = os.path.join(ROOT, "src", "Directory.Build.props")
# 타 세션 정보 노출 금지 — UUID 형식·team_name·state 낱말
FORBIDDEN = [
    ("UUID", re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")),
    ("team_name", re.compile(r"team_name", re.I)),
    ("state", re.compile(r"(?<![A-Za-z_])state(?![A-Za-z_])", re.I)),
]


def rd(p):
    with open(p, encoding="utf-8-sig") as f:
        return f.read()


def cond_status(ev_dir, ac):
    """(충족 여부, 사유) — PASS 이고 id 가 맞고 evidence 가 비어 있지 않을 때만 충족."""
    p = os.path.join(ev_dir, ac + ".json")
    alt = os.path.join(ev_dir, "check_" + ac + ".json")  # gitlab_ctl.py check 형식(B24)
    if not os.path.isfile(p) and not os.path.isfile(alt):
        return False, "증거 파일 없음"
    try:
        d = json.loads(rd(p if os.path.isfile(p) else alt))
        if not os.path.isfile(p) and isinstance(d, dict):
            d = {"id": d.get("ac"), "result": d.get("verdict"), "evidence": "; ".join(d.get("lines") or [])}
    except (OSError, ValueError):
        return False, "증거 판독 불가"
    if not isinstance(d, dict) or d.get("id") != ac:
        return False, "증거 id 불일치"
    if d.get("result") != "PASS":
        return False, "result=%s" % d.get("result")
    if not d.get("evidence"):
        return False, "evidence 비어 있음"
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


def check(ev_dir, out=None, version=None, todo=DEFAULT_TODO, props=DEFAULT_PROPS, quiet=False):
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
    conds = [(ac, name) + cond_status(ev_dir, ac) for ac, name in CONDS]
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
    tmp = tempfile.mkdtemp(prefix="ohoops_notice_st_")
    results = []
    try:
        def case(name, files, expect_rc, expect_in=(), expect_not=(), version="0.1.0-alpha.1",
                 todo_text=None, keep_out=None, ev_missing=False):
            ev = os.path.join(tmp, name)
            os.makedirs(ev)
            for fn, body in files.items():
                with open(os.path.join(ev, fn), "w", encoding="utf-8") as f:
                    f.write(body if isinstance(body, str) else json.dumps(body))
            todo = os.path.join(ev, "todo.md")
            if todo_text is not None:
                with open(todo, "w", encoding="utf-8") as f:
                    f.write(todo_text)
            out = os.path.join(ev, "out", "ohoops_notice.md")
            if keep_out is not None:
                os.makedirs(os.path.dirname(out))
                with open(out, "w", encoding="utf-8") as f:
                    f.write(keep_out)
            rc = check(os.path.join(ev, "nope") if ev_missing else ev, out, version, todo,
                       os.path.join(ev, "none.props"), quiet=True)
            ok = rc == expect_rc
            text = rd(out) if os.path.isfile(out) else ""
            ok &= all(s in text for s in expect_in) and not any(s in text for s in expect_not)
            if keep_out is not None:
                ok &= text == keep_out
            results.append(ok)
            print("SELFTEST %s %s expect_rc=%d got_rc=%d" % ("PASS" if ok else "FAIL", name, expect_rc, rc))

        p812 = {"id": "AC-1407", "result": "PASS", "evidence": "publish_feed rc=0 pushed=11"}
        p813 = {"id": "AC-1408", "result": "PASS", "evidence": "pack_consume --feed server restore rc=0"}
        c812 = {"ac": "AC-1407", "verdict": "PASS", "lines": ["packages 11/11"]}
        c813 = {"ac": "AC-1408", "verdict": "PASS", "lines": ["pack_consume server PASS"]}
        todo_open = ("| UTODO-0026 | 사용자 조치(Q1) — GitLab 이전 | x | y | 열림 |\n"
                     "| UTODO-0027 | 사용자 조치(Q2) — 러너 등록 | x | y | 열림 |\n"
                     "| UTODO-0028 | 사용자 조치 — 머신 정보 | x | y | 열림 |\n")
        todo_closed = todo_open.replace("| 열림 |", "| 닫힘(2026-12) |")
        case("ready", {"AC-1407.json": p812, "AC-1408.json": p813}, 0,
             ["status: READY", ENTRY, "UI 개발 가능", "- 없음", "판: 0.1.0-alpha.1"], ["NOT_READY"],
             todo_text=todo_closed)
        case("ready_check_format", {"check_AC-1407.json": c812, "check_AC-1408.json": c813}, 0,
             ["status: READY"], ["NOT_READY"], todo_text=todo_closed)
        case("not_ready_check_fail", {"check_AC-1407.json": c812, "check_AC-1408.json": dict(c813, verdict="FAIL")}, 3,
             ["result=FAIL"])
        case("not_ready_none", {}, 3, ["status: NOT_READY", ENTRY, "UTODO-0026", "UTODO-0027", "UTODO-0028",
                                     "보내지 않는다"], ["status: READY"], todo_text=todo_open)
        case("not_ready_publish_only", {"AC-1407.json": p812}, 3, ["status: NOT_READY", "증거 파일 없음"])
        case("not_ready_wait", {"AC-1407.json": dict(p812, result="WAIT"), "AC-1408.json": p813}, 3,
             ["status: NOT_READY", "result=WAIT"])
        case("not_ready_skip", {"AC-1407.json": p812, "AC-1408.json": dict(p813, result="SKIP")}, 3,
             ["result=SKIP"])
        case("not_ready_broken_json", {"AC-1407.json": "{not json", "AC-1408.json": p813}, 3, ["증거 판독 불가"])
        case("not_ready_id_mismatch", {"AC-1407.json": dict(p812, id="AC-999"), "AC-1408.json": p813}, 3,
             ["증거 id 불일치"])
        case("not_ready_empty_evidence", {"AC-1407.json": dict(p812, evidence=""), "AC-1408.json": p813}, 3,
             ["evidence 비어 있음"])
        case("not_ready_no_todo", {}, 3, ["상태 미확인"])
        case("reject_uuid", {"AC-1407.json": p812, "AC-1408.json": p813}, 2,
             version="0.1.0-" + "0" * 8 + "-1111-2222-3333-" + "4" * 12)
        case("reject_team_name", {}, 2, version="0.1.0 team_name")
        case("reject_state", {}, 2, version="0.1.0 state=DEV")
        case("reject_keeps_old_out", {}, 2, version="x team_name", keep_out="옛 알림문\n")
        case("missing_evidence_dir", {}, 2, ev_missing=True)
        case("bad_version_newline", {}, 2, version="0.1\n0")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    n, ok = len(results), sum(results)
    rc = 0 if ok == n else 1
    print("ohoops_notice self-test passed=%d total=%d rc=%d" % (ok, n, rc))
    return rc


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
            "--todo": DEFAULT_TODO}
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
    return check(ev, out, opts["--version"], opts["--todo"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
