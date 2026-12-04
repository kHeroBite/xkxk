# ohoops_notice.py(ohoops UI 개발 알림 판정)의 자체 시험 — 증거 판·게시 시각(B25)을 포함한 READY·NOT_READY·쓰기 거부 사례
"""ohoops_notice.py --self-test 가 부른다: run(NS) → rc. NS 는 ohoops_notice 모듈이다.
사례마다 임시 증거 폴더·게시 기록 폴더(publish_feed 꼴 <YYYYmmdd_HHMMSS>.json)를 만들고 check 의 rc·알림문 문구를 대조한다.
"""
import json
import os
import shutil
import tempfile

V = "0.1.0-alpha.1"
AT = "2026-12-04T15:00:00+09:00"  # 게시(14:00) 뒤 증거
PUB_OK = {"20261204_140000.json": {"version": V, "dry_run": False, "rc": 0}}


def run(NS):
    tmp = tempfile.mkdtemp(prefix="ohoops_notice_st_")
    results = []
    try:
        def case(name, files, expect_rc, expect_in=(), expect_not=(), version=V,
                 todo_text=None, keep_out=None, ev_missing=False, pub=None):
            ev = os.path.join(tmp, name)
            os.makedirs(ev)
            for fn, body in files.items():
                with open(os.path.join(ev, fn), "w", encoding="utf-8") as f:
                    f.write(body if isinstance(body, str) else json.dumps(body))
            pub_dir = os.path.join(ev, "pub")
            os.makedirs(pub_dir)
            for fn, body in (PUB_OK if pub is None else pub).items():
                with open(os.path.join(pub_dir, fn), "w", encoding="utf-8") as f:
                    f.write(json.dumps(body))
            todo = os.path.join(ev, "todo.md")
            if todo_text is not None:
                with open(todo, "w", encoding="utf-8") as f:
                    f.write(todo_text)
            out = os.path.join(ev, "out", "ohoops_notice.md")
            if keep_out is not None:
                os.makedirs(os.path.dirname(out))
                with open(out, "w", encoding="utf-8") as f:
                    f.write(keep_out)
            rc = NS.check(os.path.join(ev, "nope") if ev_missing else ev, out, version, todo,
                          os.path.join(ev, "none.props"), quiet=True, pub_dir=pub_dir)
            ok = rc == expect_rc
            text = NS.rd(out) if os.path.isfile(out) else ""
            ok &= all(s in text for s in expect_in) and not any(s in text for s in expect_not)
            if keep_out is not None:
                ok &= text == keep_out
            results.append(ok)
            print("SELFTEST %s %s expect_rc=%d got_rc=%d" % ("PASS" if ok else "FAIL", name, expect_rc, rc))

        p812 = {"id": "AC-1407", "result": "PASS", "evidence": f"version={V} publish_feed rc=0 pushed=12", "at": AT}
        p813 = {"id": "AC-1408", "result": "PASS", "evidence": f"pack_consume feed=server version={V}(현재 {V}) rc=0", "at": AT}
        c812 = {"ac": "AC-1407", "verdict": "PASS", "at": AT, "lines": [f"version={V} targets=12 missing=0"]}
        c813 = {"ac": "AC-1408", "verdict": "PASS", "at": AT, "lines": [f"pack_consume feed=server rc=0 version={V}(현재 {V})"]}
        todo_open = ("| UTODO-0026 | 사용자 조치(Q1) — GitLab 이전 | x | y | 열림 |\n"
                     "| UTODO-0027 | 사용자 조치(Q2) — 러너 등록 | x | y | 열림 |\n"
                     "| UTODO-0028 | 사용자 조치 — 머신 정보 | x | y | 열림 |\n")
        todo_closed = todo_open.replace("| 열림 |", "| 닫힘(2026-12) |")
        both = {"AC-1407.json": p812, "AC-1408.json": p813}
        case("ready", both, 0, ["status: READY", NS.ENTRY, "UI 개발 가능", "- 없음", "판: " + V], ["NOT_READY"], todo_text=todo_closed)
        case("ready_check_format", {"check_AC-1407.json": c812, "check_AC-1408.json": c813}, 0,
             ["status: READY"], ["NOT_READY"], todo_text=todo_closed)
        # B25 — 옛 판·게시 전·판 표기 없음·게시 기록 없음은 READY 가 아니다
        old = dict(c813, lines=["pack_consume feed=server rc=0 version=0.0.9(현재 0.0.9)"])
        case("not_ready_old_version", {"check_AC-1407.json": c812, "check_AC-1408.json": old}, 3,
             ["status: NOT_READY", "옛 판 증거(version=0.0.9"])
        case("not_ready_before_publish", {"AC-1407.json": p812, "AC-1408.json": dict(p813, at="2026-12-04T13:38:17+09:00")}, 3,
             ["status: NOT_READY", "게시(2026-12-04 14:00:00) 전 증거"])
        case("not_ready_no_version_mark", {"AC-1407.json": p812, "AC-1408.json": dict(p813, evidence="restore rc=0")}, 3,
             ["판 표기(version=…) 없음"])
        case("not_ready_no_publish_log", both, 3, ["게시 기록 없음"], pub={})
        case("not_ready_publish_dry_run_only", both, 3, ["게시 기록 없음"],
             pub={"20261204_140000.json": {"version": V, "dry_run": True, "rc": 0}})
        case("not_ready_publish_other_version", both, 3, ["게시 기록 없음"],
             pub={"20261204_140000.json": {"version": "0.0.9", "dry_run": False, "rc": 0}})
        case("not_ready_latest_publish_after_evidence", both, 3, ["전 증거"],
             pub=dict(PUB_OK, **{"20261204_160000.json": {"version": V, "dry_run": False, "rc": 0}}))
        case("ready_failed_publish_ignored", both, 0, ["status: READY"],
             pub=dict(PUB_OK, **{"20261204_160000.json": {"version": V, "dry_run": False, "rc": 1}}), todo_text=todo_closed)
        # 기존 사례(B18·B24)
        case("not_ready_check_fail", {"check_AC-1407.json": c812, "check_AC-1408.json": dict(c813, verdict="FAIL")}, 3, ["result=FAIL"])
        case("not_ready_none", {}, 3, ["status: NOT_READY", NS.ENTRY, "UTODO-0026", "UTODO-0027", "UTODO-0028",
                                     "보내지 않는다"], ["status: READY"], todo_text=todo_open)
        case("not_ready_publish_only", {"AC-1407.json": p812}, 3, ["status: NOT_READY", "증거 파일 없음"])
        case("not_ready_wait", {"AC-1407.json": dict(p812, result="WAIT"), "AC-1408.json": p813}, 3, ["status: NOT_READY", "result=WAIT"])
        case("not_ready_skip", {"AC-1407.json": p812, "AC-1408.json": dict(p813, result="SKIP")}, 3, ["result=SKIP"])
        case("not_ready_broken_json", {"AC-1407.json": "{not json", "AC-1408.json": p813}, 3, ["증거 판독 불가"])
        case("not_ready_id_mismatch", {"AC-1407.json": dict(p812, id="AC-999"), "AC-1408.json": p813}, 3, ["증거 id 불일치"])
        case("not_ready_empty_evidence", {"AC-1407.json": dict(p812, evidence=""), "AC-1408.json": p813}, 3, ["evidence 비어 있음"])
        case("not_ready_no_todo", {}, 3, ["상태 미확인"])
        case("reject_uuid", both, 2, version="0.1.0-" + "0" * 8 + "-1111-2222-3333-" + "4" * 12)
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
