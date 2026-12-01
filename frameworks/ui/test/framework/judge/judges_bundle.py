# B19 판정기 묶음 실행기 — judges_list.json 의 기존 판정기를 차례로 돌려 rc 를 모으고 --before 기준선과 대조해 새 실패만 센다(D6)
"""사용:
  python3 -B test/framework/judge/judges_bundle.py [--before logs/b18_regress.json] [--out logs/b19_regress.json]
        [--raw-dir <원자료 폴더>] [--only <이름,…>] [--skip-group verify] [--by <슬롯 소유자>] [--dry-run]
  python3 -B test/framework/judge/judges_bundle.py --self-test     (앱·판정기 실행 없음, 1초 안팎)
목록: 같은 폴더 judges_list.json {judges:[{name,cmd,needs_app,host,timeout_sec,group?,after?,prepare?}]}.
  cmd 는 영역 루트에서 bash -c 로 돈다. 자리표시 {raw}·{bundle_release}(tools/host_identity.json)·{by}.
  needs_app 판정기는 자기 인자대로 화면 밖·임시 data-dir 로 띄우고 자기 PID 만 끈다. 시간 초과는 자기 프로세스 묶음만 끈다.
  prepare {src,key,dst} 는 앞 판정기 원자료 JSON 의 key 값을 dst 에 옮겨 쓴다(없으면 그 판정기는 rc=2 입력 부재).
판정: rc 0=PASS, 3=WAIT, 124=UNDET(시간 초과 — FAIL 이 아니라 판정 불가), 그 밖=FAIL.
  --before 가 있으면 이름이 같은 기준 행의 rc 와 대조해 같은 실패(SAME_FAIL)는 새 실패로 세지 않는다. 기준 행이 없으면 실패 = 새 실패.
결과: --out(기본 logs/judges_bundle.json) {when,by,before_file,judges,skipped,new_failures,pass,known_fail_same,wait,undet,raw_dir,results[]}
rc: 0=새 실패·WAIT·UNDET 0 / 1=새 실패 있음 / 2=입력 오류(목록·기준선) / 3=새 실패 없음이나 WAIT·UNDET 있음"""
import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
LIST = os.path.join(HERE, "judges_list.json")
LOGS = os.path.join(ROOT, "logs")
WAIT_RC, UNDET_RC = 3, 124


def load_list(path):
    with open(path, encoding="utf-8-sig") as f:
        d = json.load(f)
    rows = d.get("judges") if isinstance(d, dict) else d
    if not isinstance(rows, list) or not rows:
        raise ValueError("judges 배열이 없다: " + path)
    names = set()
    for r in rows:
        if not (isinstance(r, dict) and r.get("name") and r.get("cmd")):
            raise ValueError("name·cmd 가 없는 행: %r" % (r,))
        if r["name"] in names:
            raise ValueError("이름 중복: " + r["name"])
        names.add(r["name"])
    return rows


def load_before(path):
    with open(path, encoding="utf-8-sig") as f:
        d = json.load(f)
    rows = d.get("results") if isinstance(d, dict) else None
    if not isinstance(rows, list):
        raise ValueError("results 배열이 없는 기준선: " + path)
    return {str(r.get("name")): r.get("rc") for r in rows if isinstance(r, dict) and isinstance(r.get("rc"), int)}


def bundle_release():
    try:
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import host_identity  # noqa: E402 — 정체성 값 단일 출처(tools/host_identity.json)
        return host_identity.path("browser.bundle_release")
    except Exception as e:  # 값이 필요한 판정기만 입력 부재로 실패한다
        return "<bundle_release 없음: %s>" % e


def subst(text, ctx):
    for k, v in ctx.items():
        text = text.replace("{%s}" % k, v)
    return text


def verdict(rc, before_rc, has_before):
    """(판정 낱말, 새 실패 여부). 앱 없이 시험하는 순수 함수."""
    if rc == 0:
        return ("SAME_PASS" if before_rc == 0 else ("FIXED" if before_rc is not None else "PASS")), False
    if rc == WAIT_RC:
        return "WAIT", False
    if rc == UNDET_RC:
        return "UNDET(시간 초과)", False
    if has_before and before_rc is not None and before_rc != 0 and before_rc == rc:
        return "SAME_FAIL", False
    return "NEW_FAIL" if has_before else "FAIL", True


def prepare(spec, ctx):
    src, dst = subst(spec["src"], ctx), subst(spec["dst"], ctx)
    with open(src, encoding="utf-8-sig") as f:
        d = json.load(f)
    val = d.get(spec.get("key")) if spec.get("key") else d
    if val is None:
        raise ValueError("%s 에 %s 값이 없다" % (src, spec.get("key")))
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(val, f, ensure_ascii=False)
    return dst


def run_one(row, ctx, raw_dir):
    cmd = subst(row["cmd"], ctx)
    safe = "".join(c if c.isalnum() else "_" for c in row["name"])
    log = os.path.join(raw_dir, safe + ".log")
    t0 = time.time()
    with open(log, "w", encoding="utf-8") as lf:
        lf.write("# judges_bundle cmd: %s\n" % cmd)
        lf.flush()
        try:
            if row.get("prepare"):
                prepare(row["prepare"], ctx)
        except Exception as e:  # 입력 부재는 통과가 아니다
            lf.write("prepare 실패(입력 부재): %s\n" % e)
            return {"cmd": cmd, "rc": 2, "sec": round(time.time() - t0, 1), "raw": log}
        p = subprocess.Popen(["bash", "-c", cmd], cwd=ROOT, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            rc = p.wait(timeout=float(row.get("timeout_sec", 300)))
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGTERM)  # 자기가 띄운 프로세스 묶음만
                p.wait(timeout=10)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            lf.write("\n# judges_bundle 시간 초과 %ss → rc=124(UNDET)\n" % row.get("timeout_sec", 300))
            rc = UNDET_RC
    return {"cmd": cmd, "rc": rc, "sec": round(time.time() - t0, 1), "raw": log}


def tail(path, n=2):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = [x.strip() for x in f.read().splitlines() if x.strip() and not x.startswith("# judges_bundle")]
        return " | ".join(lines[-n:])[-300:]
    except OSError:
        return ""


def run_bundle(rows, before, before_file, raw_dir, by, skip_groups=(), only=None, runner=run_one):
    ctx = {"raw": raw_dir, "bundle_release": bundle_release() if runner is run_one else "<bundle>", "by": by}
    has_before = before is not None
    results, skipped = [], []
    for row in rows:
        if (only and row["name"] not in only) or (row.get("group") in skip_groups):
            skipped.append(row["name"])
            continue
        # after 행은 앞 판정기가 실패해도 돈다 — 입력 부재는 prepare·판정기 자신이 rc 로 알린다
        print("== %s" % row["name"], flush=True)
        r = runner(row, ctx, raw_dir)
        b = (before or {}).get(row["name"])
        v, new = verdict(r["rc"], b, has_before)
        results.append({"name": row["name"], "cmd": r["cmd"], "rc": r["rc"], "before_rc": b, "verdict": v,
                        "new_failure": new, "needs_app": bool(row.get("needs_app")), "host": row.get("host", "none"),
                        "sec": r["sec"], "raw": os.path.relpath(r["raw"], ROOT) if r["raw"].startswith(ROOT) else r["raw"],
                        "after": tail(r["raw"]) if runner is run_one else ""})
        print("== %s rc=%s %s" % (row["name"], r["rc"], v), flush=True)
    cnt = lambda pred: sum(1 for x in results if pred(x))  # noqa: E731
    return {"when": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "by": by, "tool": "test/framework/judge/judges_bundle.py",
            "before_file": before_file or "", "judges": len(results), "skipped": skipped,
            "new_failures": cnt(lambda x: x["new_failure"]), "pass": cnt(lambda x: x["rc"] == 0),
            "known_fail_same": [x["name"] for x in results if x["verdict"] == "SAME_FAIL"],
            "wait": cnt(lambda x: x["rc"] == WAIT_RC), "undet": cnt(lambda x: x["rc"] == UNDET_RC),
            "raw_dir": os.path.relpath(raw_dir, ROOT) if raw_dir.startswith(ROOT) else raw_dir, "results": results}


def exit_code(s):
    if s["new_failures"]:
        return 1
    return 3 if (s["wait"] or s["undet"]) else 0


def self_test():
    ok = True

    def ck(name, cond):
        nonlocal ok
        ok &= bool(cond)
        print(("PASS " if cond else "FAIL ") + name)

    rows = load_list(LIST)
    ck("judges_list.json 16개 이상·name·cmd", len(rows) >= 16)
    ck("b18 기준선 이름과 겹침", not os.path.isfile(os.path.join(LOGS, "b18_regress.json"))
       or len(set(load_before(os.path.join(LOGS, "b18_regress.json"))) & {r["name"] for r in rows}) >= 16)
    ck("verdict 0/0 SAME_PASS", verdict(0, 0, True) == ("SAME_PASS", False))
    ck("verdict 1/1 SAME_FAIL", verdict(1, 1, True) == ("SAME_FAIL", False))
    ck("verdict 1/0 NEW_FAIL", verdict(1, 0, True) == ("NEW_FAIL", True))
    ck("verdict 2/1 rc 다름 NEW_FAIL", verdict(2, 1, True)[1] is True)
    ck("verdict 기준 없음 FAIL", verdict(1, None, False) == ("FAIL", True))
    ck("verdict 3 WAIT·124 UNDET 새 실패 아님", verdict(3, 0, True)[1] is False and verdict(124, 0, True)[0].startswith("UNDET"))
    ck("subst 자리표시", subst("a {raw} {by}", {"raw": "/r", "by": "x"}) == "a /r x")
    tmp = tempfile.mkdtemp(prefix="judges_bundle_st_")
    try:
        src = os.path.join(tmp, "nav.json")
        with open(src, "w", encoding="utf-8") as f:
            json.dump({"ok": True, "result": {"drawer": [], "tabs": []}}, f)
        dst = prepare({"src": "{raw}/nav.json", "key": "result", "dst": "{raw}/d.json"}, {"raw": tmp})
        ck("prepare key 추출", json.load(open(dst, encoding="utf-8")) == {"drawer": [], "tabs": []})
        fake = [{"name": n, "cmd": c, "timeout_sec": t, "group": g} for n, c, t, g in (
            ("ok", "true", 5, None), ("known", "exit 1", 5, None), ("new", "exit 1", 5, None),
            ("wait", "exit 3", 5, None), ("slow", "sleep 5", 0.3, None), ("vf", "exit 1", 5, "verify"))]
        before = {"ok": 0, "known": 1, "new": 0}
        s = run_bundle(fake, before, "b.json", tmp, "st", skip_groups=("verify",))
        m = {x["name"]: x["verdict"] for x in s["results"]}
        ck("실행 rc 수집·skip-group", s["skipped"] == ["vf"] and s["judges"] == 5)
        ck("실행 판정", m == {"ok": "SAME_PASS", "known": "SAME_FAIL", "new": "NEW_FAIL", "wait": "WAIT",
                             "slow": "UNDET(시간 초과)"})
        ck("집계·rc", s["new_failures"] == 1 and s["wait"] == 1 and s["undet"] == 1 and exit_code(s) == 1)
        s2 = run_bundle(fake[:2], {"ok": 0, "known": 1}, "b.json", tmp, "st")
        ck("새 실패 0 이면 rc 0", exit_code(s2) == 0)
        bad = {"name": "p", "cmd": "true", "prepare": {"src": "{raw}/없음.json", "key": "result", "dst": "{raw}/x.json"}}
        ck("prepare 입력 부재 rc=2", run_bundle([bad], None, "", tmp, "st")["results"][0]["rc"] == 2)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("self-test " + ("ok" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv):
    ap = argparse.ArgumentParser(description="판정기 묶음 실행기(B19 D6)")
    ap.add_argument("--list", default=LIST, help="목록 JSON(기본 같은 폴더 judges_list.json)")
    ap.add_argument("--before", help="기준선 logs/b*_regress.json — 같은 실패는 새 실패로 세지 않는다")
    ap.add_argument("--out", default=os.path.join(LOGS, "judges_bundle.json"))
    ap.add_argument("--raw-dir", help="원자료 폴더(기본 <out 이름>_raw)")
    ap.add_argument("--only", help="이 이름만(쉼표)")
    ap.add_argument("--skip-group", default="", help="이 group 행은 건너뛴다(쉼표, 예 verify)")
    ap.add_argument("--by", default=os.environ.get("PD_SLOT_OWNER", "judges_bundle"))
    ap.add_argument("--dry-run", action="store_true", help="명령만 출력")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    try:
        rows = load_list(a.list)
        before = load_before(a.before) if a.before else None
    except (OSError, ValueError) as e:
        print("입력 오류: %s" % e)
        return 2
    out = os.path.abspath(a.out)
    raw = os.path.abspath(a.raw_dir or os.path.splitext(out)[0] + "_raw")
    os.makedirs(raw, exist_ok=True)
    only = set(x for x in (a.only or "").split(",") if x) or None
    skip = tuple(x for x in a.skip_group.split(",") if x)
    if a.dry_run:
        ctx = {"raw": raw, "bundle_release": bundle_release(), "by": a.by}
        for r in rows:
            mark = "SKIP " if (only and r["name"] not in only) or r.get("group") in skip else ""
            print("%s%s :: %s" % (mark, r["name"], subst(r["cmd"], ctx)))
        return 0
    s = run_bundle(rows, before, os.path.relpath(a.before, ROOT) if a.before and os.path.abspath(a.before).startswith(ROOT)
                   else (a.before or ""), raw, a.by, skip, only)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out + ".tmp", "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)
    os.replace(out + ".tmp", out)
    rc = exit_code(s)
    print("judges_bundle judges=%d pass=%d new_failures=%d known_fail_same=%d wait=%d undet=%d out=%s rc=%d"
          % (s["judges"], s["pass"], s["new_failures"], len(s["known_fail_same"]), s["wait"], s["undet"], out, rc))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
