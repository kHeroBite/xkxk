# gitlab_ctl.py check 의 소비자 문서·블라인드 시험·정본 반영 판정 — AC-1414·AC-1415·AC-1419 와 그 self-test(B24-4, gitlab_ctl_check.py 300줄 분할)
"""판정(기준은 plans/acceptance_criteria.json 그대로, 느슨하게 하지 않는다):
  AC-1414  docs/09_MCP_서버.md·docs/10_판_호환_변경기록.md 가 있고 docs/README.md 표에 둘 다 있다.
           결손 목록 logs/b24/blind_consumer.md 의 항목마다(「1차 항목 상태」 표 행 + 「새 결손(2차)」 항목, '결손 아님' 제외)
           해결 문서 위치가 있다. 위치 = 근거(새 결손은 '해결:' 뒤) 글에 지금 있는 문서를 가리키는 표기
           (docs/…md 경로, 'NN §…'·'NN N절'·'NN·'·'README' 꼴, NN 은 docs/NN_*.md 가 있는 번호)가 1개 이상.
           신선도(R10): 결손 목록이 결과 JSON 이후에 쓰였고, 목록 뒤에 바뀐 docs/*.md 가 없다(위치를 다시 확인해야 한다).
  AC-1415  logs/b24/blind_consumer.json 이 rc 0·모든 단계 rc 0·필수 단계(install·create·restore·build·extend) 있음,
           저장소 밖 근거(outside_evidence 의 rev-parse rc≠0)·upward_configs 0·판 = 현재 PackageVersion·패키지 전부 @판.
           extend = 메뉴·명령·창을 1개씩 더해 빌드한 단계(AC 정의의 '1개씩 더해 빌드 rc 0'). 미해결 결손 0
           (결손 목록에서 상태가 '해소' 로 시작하지 않는 항목, 새 결손은 '해소' 표기가 없는 항목). 신선도: 결과 JSON 끝 시각이
           docs/**/*.md 최종 수정 이후(보강 뒤 재시험)이고 결손 목록이 결과 JSON 이후다.
  AC-1419  plan/index.json 에 UADR-0029·a21 문서가 있고, a4 배치표에 '| B24 |' 행, 향후과제 TODO 의 UTODO-0026·0027·0028·0103·0109·0084
           행 상태 칸이 '완료' 로 시작하며, plan_audit.py --project <영역> 이 rc 0 이다(실행 시점 판정이라 신선도 충족).
판정 함수는 gitlab_ctl_check.Ctx 를 받는다(run·root 를 바꿔 끼워 시험한다). 토큰은 다루지 않는다.
"""
import datetime
import glob
import json
import os
import re

MD, JS = os.path.join("logs", "b24", "blind_consumer.md"), os.path.join("logs", "b24", "blind_consumer.json")
NEW_DOCS = ("09_MCP_서버", "10_판_호환_변경기록")
NEED_STEPS = ("install", "create", "restore", "build", "extend")
TODO_IDS = ("0026", "0027", "0028", "0103", "0109", "0084")
A4 = os.path.join("plan", "05_아키텍처", "02_별별UI_프레임워크화_계획_부록", "a4_단계별_배치계획.md")
TODO = os.path.join("plan", "90_결정관리", "03_향후과제_TODO.md")
_REF = re.compile(r"(?<![0-9.:\-])(0[1-9]|1[0-9])(?=\s*(?:§|[0-9]+(?:\.[0-9]+)?절|[0-9]+(?:·[0-9]+)*행|·|,|\s|$))")


def _mtime(p):
    return datetime.datetime.fromtimestamp(os.path.getmtime(p)) if os.path.isfile(p) else None


def _docs(root):
    return sorted(glob.glob(os.path.join(root, "docs", "**", "*.md"), recursive=True))


def doc_refs(root, text):
    # 글 속 문서 위치 표기 → 실제 있는 docs 파일 상대경로 목록
    out = []
    for m in re.finditer(r"docs/[^\s`)'\"]+?\.md", text):
        if os.path.isfile(os.path.join(root, m.group(0))):
            out.append(m.group(0))
    for m in _REF.finditer(text):
        hit = glob.glob(os.path.join(root, "docs", m.group(1) + "_*.md"))
        if hit:
            out.append(os.path.relpath(hit[0], root).replace(os.sep, "/"))
    if "README" in text and os.path.isfile(os.path.join(root, "docs", "README.md")):
        out.append("docs/README.md")
    return sorted(set(out))


def defects(text):
    # 결손 목록 → [(id, 상태, 근거/해결 글, 해소 여부)]
    items, sec = [], None
    for ln in text.splitlines():
        if ln.startswith("### "):
            sec = "t1" if "1차 항목 상태" in ln else ("new" if "새 결손" in ln else None)
            continue
        if ln.startswith("## "):
            sec = None
        if sec == "t1" and ln.startswith("|") and not ln.startswith("|---"):
            cells = [x.strip() for x in ln.strip().strip("|").split("|")]
            m = re.match(r"([A-Z]-\d+)\b", cells[0]) if len(cells) >= 3 else None
            if m:
                items.append((m.group(1), cells[1], cells[2], cells[1].startswith("해소")))
        elif sec == "new":
            m = re.match(r"-\s+([A-Z]-\d+)\b(.*)", ln)
            if m and "결손 아님" not in ln:
                fix = ln.split("해결:", 1)[1] if "해결:" in ln else ""
                items.append((m.group(1), "해소" if re.search(r"→\s*해소|상태:\s*해소", ln) else "잔존", fix,
                              bool(re.search(r"→\s*해소|상태:\s*해소", ln))))
    return items


def _read(p):
    return open(p, encoding="utf-8").read() if os.path.isfile(p) else None


def ac1414(c):
    r, lines, ok = c.root, [], True
    readme = _read(os.path.join(r, "docs", "README.md")) or ""
    for n in NEW_DOCS:
        have, listed = os.path.isfile(os.path.join(r, "docs", n + ".md")), n in readme
        ok &= have and listed
        lines.append(f"docs/{n}.md 있음={have} README 표기={listed}")
    md = _read(os.path.join(r, MD))
    if md is None:
        return None, lines + [f"{MD} 없음"]
    its = defects(md)
    nolocs = [i for i, _, why, _ in its if not doc_refs(r, why)]
    ok &= bool(its) and not nolocs
    lines.append(f"결손 항목={len(its)} 위치 없음={len(nolocs)}" + (f" ({', '.join(nolocs)})" if nolocs else ""))
    tm, tj = _mtime(os.path.join(r, MD)), _mtime(os.path.join(r, JS))
    newer = [os.path.relpath(p, r) for p in _docs(r) if _mtime(p) > tm]
    fresh = tj is not None and tm >= tj and not newer
    ok &= fresh
    lines.append(f"신선도 목록={tm:%H:%M:%S} 결과JSON={tj:%H:%M:%S}" if tj else "신선도: 결과 JSON 없음")
    lines += [f"  목록 뒤 바뀐 문서: {x}" for x in newer]
    return ok, lines


def ac1415(c, version_of=None):
    r, lines = c.root, []
    js = _read(os.path.join(r, JS))
    if js is None:
        return None, [f"{JS} 없음"]
    d = json.loads(js)
    if version_of is None:
        from gitlab_ctl_check_feed import version_of
    ver, steps = version_of(r), {s.get("name"): s.get("rc") for s in d.get("steps", [])}
    miss = [n for n in NEED_STEPS if n not in steps]
    bad = [n for n, rc in steps.items() if rc != 0]
    m = re.search(r"rc=(-?\d+)", str(d.get("outside_evidence", "")))
    outside = d.get("outside_repo") is True and m is not None and int(m.group(1)) != 0
    pk_ok = bool(d.get("packages")) and all(p.endswith("@" + ver) for p in d.get("packages", []))
    ok = d.get("rc") == 0 and not miss and not bad and outside and d.get("upward_configs") == 0 and d.get("version") == ver and pk_ok
    lines.append(f"rc={d.get('rc')} version={d.get('version')}/{ver} 패키지판일치={pk_ok} 단계 rc≠0={bad} 필수 단계 없음={miss}")
    lines.append(f"저장소 밖 근거 rev-parse rc={m.group(1) if m else '없음'} outside_repo={d.get('outside_repo')} upward_configs={d.get('upward_configs')}")
    try:
        fin = datetime.datetime.strptime(d.get("finished", ""), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        fin = None
    newer = [os.path.relpath(p, r) for p in _docs(r) if fin is None or _mtime(p) > fin]
    md = _read(os.path.join(r, MD))
    tm = _mtime(os.path.join(r, MD))
    md_fresh = md is not None and fin is not None and tm >= fin
    ok &= fin is not None and not newer and md_fresh
    lines.append(f"신선도 결과끝={d.get('finished')} 목록={tm:%H:%M:%S}" if tm else "결손 목록 없음")
    lines += [f"  재시험 뒤 바뀐 문서: {x}" for x in newer]
    its = defects(md or "")
    open_ = [f"{i}({st})" for i, st, _, done in its if not done]
    ok &= md is not None and not open_
    lines.append(f"결손 항목={len(its)} 미해결={len(open_)}" + (f" {', '.join(open_)}" if open_ else ""))
    return ok, lines


def plan_audit_path():
    h = os.environ.get("HARNESS_HOME") or os.path.join(os.path.expanduser("~"), ".harness")
    return os.path.join(h, "scripts", "plan_audit.py")


def ac1419(c):
    r, lines = c.root, []
    idx, a4, todo = _read(os.path.join(r, "plan", "index.json")), _read(os.path.join(r, A4)), _read(os.path.join(r, TODO))
    if idx is None or a4 is None or todo is None:
        return None, [f"읽기 실패 index={idx is not None} a4={a4 is not None} TODO={todo is not None}"]
    ix = {"UADR-0029": "UADR-0029" in idx, "a21": "a21_소비자지원_MCP_GitLab정본" in idx}
    b24 = any(ln.startswith("| B24 |") for ln in a4.splitlines())
    st = {}
    for u in TODO_IDS:
        row = next((ln for ln in todo.splitlines() if ln.startswith(f"| UTODO-{u} ")), None)
        st[u] = row.rstrip().rstrip("|").rsplit("|", 1)[-1].strip() if row else "행 없음"
    shut = [u for u, s in st.items() if not s.startswith("완료")]
    rc, out, err = c.run(["python3", "-B", plan_audit_path(), "--project", r], timeout=80)
    lines.append(f"index.json {ix} a4 B24 행={b24}")
    lines += [f"  UTODO-{u}: {s}" for u, s in st.items()]
    tail = ((out or "") + (err or "")).strip().splitlines()
    lines.append(f"plan_audit rc={rc}" + (f" 끝줄: {tail[-1]}" if tail else ""))
    return all(ix.values()) and b24 and not shut and rc == 0, lines


CHECKS = {"AC-1414": ac1414, "AC-1415": ac1415, "AC-1419": ac1419}


def self_test(t, make_ctx, tmp):
    # t(이름, 조건) 기록 함수, make_ctx(run, root) → Ctx, tmp 임시 폴더(호출자가 지운다)
    def w(rel, s, ts=None):
        p = os.path.join(tmp, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(s)
        if ts:
            os.utime(p, (ts, ts))
    base = datetime.datetime(2026, 12, 4, 11, 0).timestamp()
    w(os.path.join("src", "Directory.Build.props"), "<Project><PropertyGroup><PackageVersion>9.9.9</PackageVersion></PropertyGroup></Project>")
    for n in ("01_시작하기", "07_템플릿으로_시작하기") + NEW_DOCS:
        w(os.path.join("docs", n + ".md"), "# x\n", base)
    readme = "| [09](09_MCP_서버.md) |\n| [10](10_판_호환_변경기록.md) |\n"
    w(os.path.join("docs", "README.md"), readme, base)
    md = ("# 목록\n### 1차 항목 상태\n| 항목 | 상태 | 근거 |\n|---|---|---|\n| B-1 견본 | 해소 | 07 §1 견본·README |\n"
          "| H-1 01 | 해소 | 01 1절 |\n### 새 결손(2차)\n- N-1 [07 §4] 헷갈림 → 해소. 해결: 07 §4 WSL 항목\n- N-3 확인 안 함(결손 아님)\n")
    w(MD, md, base + 600)
    run = {"rc": 0}
    c = make_ctx(lambda cmd, **k: (run["rc"], "plan_audit 끝", ""), tmp)
    js = {"version": "9.9.9", "outside_repo": True, "outside_evidence": "git rev-parse --is-inside-work-tree rc=128", "upward_configs": 0,
          "steps": [{"name": n, "rc": 0} for n in ("ws", "outside") + NEED_STEPS], "packages": ["xkxk.frameworks.ui@9.9.9"],
          "rc": 0, "finished": "2026-12-04 11:05:00"}

    def put(x, ts=base + 300):
        w(JS, json.dumps(x), ts)
    put(js)
    t("AC-1414 문서·표기·위치·신선도 PASS", ac1414(c)[0] is True)
    t("doc_refs 07 §1·README 해석", doc_refs(tmp, "07 §1 견본·README") == ["docs/07_템플릿으로_시작하기.md", "docs/README.md"])
    t("doc_refs 숫자만(5초·10초)은 위치 아님", doc_refs(tmp, "실측 5초, 10초") == [])
    w(MD, md.replace("| 01 1절 |", "| 확인함 |"), base + 600)
    t("AC-1414 근거 '확인함'(위치 없음) FAIL", ac1414(c)[0] is False)
    w(MD, md.replace("해결: 07 §4 WSL 항목", "제안만"), base + 600)
    t("AC-1414 새 결손 해결 위치 없음 FAIL", ac1414(c)[0] is False)
    w(MD, md, base + 600)
    w(os.path.join("docs", "10_판_호환_변경기록.md"), "# y\n", base + 900)
    t("AC-1414 목록 뒤 문서 변경 FAIL(R10)", ac1414(c)[0] is False)
    w(os.path.join("docs", "10_판_호환_변경기록.md"), "# x\n", base)
    w(os.path.join("docs", "README.md"), readme.splitlines()[0] + "\n", base)
    t("AC-1414 README 에 10 없음 FAIL", ac1414(c)[0] is False)
    w(os.path.join("docs", "README.md"), readme, base)
    vo = lambda r: "9.9.9"  # noqa: E731
    t("AC-1415 재시험 rc 0·미해결 0 PASS", ac1415(c, vo)[0] is True)
    put(dict(js, steps=[s for s in js["steps"] if s["name"] != "extend"]))
    t("AC-1415 메뉴·명령·창 추가 단계 없음 FAIL", ac1415(c, vo)[0] is False)
    put(dict(js, outside_evidence="git rev-parse --is-inside-work-tree rc=0"))
    t("AC-1415 저장소 안(rev-parse rc 0) FAIL", ac1415(c, vo)[0] is False)
    put(dict(js, packages=["xkxk.frameworks.ui@9.9.8"]))
    t("AC-1415 다른 판 패키지 FAIL", ac1415(c, vo)[0] is False)
    put(js)
    w(MD, md.replace("| H-1 01 | 해소 |", "| H-1 01 | 잔존(다음 판 예정) |"), base + 600)
    t("AC-1415 잔존 결손 FAIL", ac1415(c, vo)[0] is False)
    w(MD, md.replace(" → 해소.", "."), base + 600)
    t("AC-1415 새 결손 미해소 FAIL", ac1415(c, vo)[0] is False)
    w(MD, md, base + 600)
    w(os.path.join("docs", "07_템플릿으로_시작하기.md"), "# y\n", base + 400)
    t("AC-1415 재시험 뒤 문서 변경 FAIL(R10)", ac1415(c, vo)[0] is False)
    w(os.path.join("plan", "index.json"), '{"documents":[{"id":"UADR-0029"},{"path":"a21_소비자지원_MCP_GitLab정본.md"}]}')
    w(A4, "| B23 | F7 | x |\n| B24 | F8 | y |\n")
    rows = "".join(f"| UTODO-{u} | 내용 | 출처 | 시점 | 완료(2026-12-04) |\n" for u in TODO_IDS)
    w(TODO, rows)
    t("AC-1419 색인·a4·TODO 닫힘·plan_audit PASS", ac1419(c)[0] is True)
    w(TODO, rows.replace("| UTODO-0109 | 내용 | 출처 | 시점 | 완료(2026-12-04) |", "| UTODO-0109 | 내용 | 출처 | 시점 | 열림 |"))
    t("AC-1419 UTODO-0109 열림 FAIL", ac1419(c)[0] is False)
    w(TODO, rows)
    run["rc"] = 1
    t("AC-1419 plan_audit rc 1 FAIL", ac1419(c)[0] is False)
    run["rc"] = 0
    w(A4, "| B23 | F7 | x |\n")
    t("AC-1419 a4 B24 행 없음 FAIL", ac1419(c)[0] is False)
