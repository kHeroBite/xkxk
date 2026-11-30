# B15 시나리오 판정기 — testbed/scenarios/*.json 을 원격 scenario.* 로 적용·되돌리며 expect 를 화면·레지스트리 실제 상태와 대조한다(D11, AC-505·509·510·524)
"""사용:
  python3 -B test/framework/judge/scenario_judge.py [all|<이름>[,<이름>…]] --host web --bundle <진단판 wwwroot> [--port 5838] [--ac AC-509]
  python3 -B test/framework/judge/scenario_judge.py all --host desktop [--conf Work] [--by <슬롯 소유자>] [--ac AC-510]   (임시 --data-dir)
  python3 -B test/framework/judge/scenario_judge.py all --host android [--serial R3CW70202FP] [--apk-conf Debug|Release|--apk <경로>|--no-install] [--ac AC-524]
  python3 -B test/framework/judge/scenario_judge.py --self-test --check [--ac AC-505]   (앱 없음 — select·op 사례·흐름 모의 / 형식·name=파일명·ID 중복·expect 문법·D9·8섹션 합집합, 따로도 가능)
흐름: 기동(인자 없음 — customization_smoke 기동기) → scenario.list sha256 를 저장소 파일 바이트와 대조(불일치 = STALE FAIL, 적용 안 함)
  → registry.dump 시작본 → 시나리오마다 [적용 전 값 → scenario.apply name= → expect → scenario.reset → expectAfterReset → reset_complete]
  → 끝 registry.dump 의 menus·commands·windows id·icons.explicit = 시작본(reset_complete) → status(앱 생존). 결과 logs/b15/scenario_<host>.json(--out), --ac 면 logs/b15/<AC>.json.
rc: 0=PASS 1=FAIL(STALE·형식 오류 포함) 2=기동 실패 3=WAIT(기기 미연결·사용자 파일 가드 rc=9) 4=금지 포트(5180·5220·5242·5791)"""
import argparse, datetime, hashlib, json, os, pathlib, sys, time  # noqa: E401

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
MEASURE = os.path.join(UI, "test", "framework", "measure")
SCN_DIR = os.path.join(UI, "testbed", "scenarios")
LOGS = os.path.join(UI, "logs", "b15")
sys.path.insert(0, HERE)
sys.path.insert(0, MEASURE)
import scenario_expect as sx  # noqa: E402
import customization_smoke as cs  # noqa: E402 — 호스트 기동기·예외(Wait·Launch·Reject) 재사용(수정 금지)
import extension_smoke as es  # noqa: E402 — adb 해석·APK 재설치 md5 대조 재사용(수정 금지)

REJECT = cs.REJECT
SOURCE_CMD = sx.IMPLICIT
RETRY = {"s": 3.0, "poll": 0.5}  # 화면 반영 지연 대비 — 실패 항목이 있으면 이 시간 안에서 다시 읽는다(self-test 는 0)
res = cs.res
file_sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()  # noqa: E731 — 앱 리소스 원본 바이트와 같은 값
fmt_errors = lambda scens: [e for s in scens for e in ([s["error"]] if s["error"] else sx.check_scenario(s["data"], s["name"]))]  # noqa: E731


def load_scenarios(sel="all", root=SCN_DIR):
    """[{name, path, sha256, data|None, error|None}] — 파일 바이트 sha256(앱 리소스 원본과 같은 값)."""
    names = sorted(n[:-5] for n in (os.listdir(root) if os.path.isdir(root) else []) if n.endswith(".json")) if sel == "all" else [s.strip() for s in sel.split(",") if s.strip()]
    out = []
    for n in names:
        p = os.path.join(root, n + ".json")
        item = {"name": n, "path": p, "sha256": None, "data": None, "error": None}
        try:
            item["sha256"] = file_sha(p)
            with open(p, encoding="utf-8-sig") as f:
                item["data"] = sx.loads_lenient(f.read())
        except (OSError, ValueError) as e:
            item["error"] = "%s: %s" % (n, e)
        out.append(item)
    return out


def check(sel="all", root=SCN_DIR):
    """--check → (rc, 요약 줄). 선택한 시나리오의 형식 오류 + all 이면 8섹션 합집합."""
    scens = load_scenarios(sel, root)
    errs, seen = fmt_errors(scens), set().union(*(sx.sections_of(s["data"]) for s in scens))
    miss = sorted(set(sx.SECTIONS) - seen)
    if sel == "all" and miss:
        errs.append("8섹션 합집합 누락: %s" % miss)
    for e in errs:
        print("FAIL " + e)
    rc = 0 if scens and not errs else 1
    line = "check rc=%d scenarios=%d errors=%d sections=%d/%d (%s)" % (rc, len(scens), len(errs), len(seen), len(sx.SECTIONS), ",".join(s["name"] for s in scens))
    print("RESULT " + line)
    return rc, line


def reader(call):
    """한 번 읽기 라운드 → value(exp) 함수. 같은 원천·cmd·args 는 한 번만 부른다. menu.open 은 close=true 강제(D8)."""
    cache = {}

    def value(exp):
        cmd = exp.get("cmd") if exp.get("source") == "remote" else SOURCE_CMD.get(exp.get("source"))
        args = dict(exp.get("args") or {}, **({"close": True} if cmd == "menu.open" else {}))
        key = sx.canon([cmd, args])
        r = cache[key] = cache[key] if key in cache else call(cmd, **args)
        if not (isinstance(r, dict) and r.get("ok")):
            return (False, None), "원격 %s 실패: %s" % (cmd, sx.short(r))
        try:
            return sx.select(r.get("result"), exp.get("select", "")), ""
        except ValueError as e:
            return (False, None), str(e)
    return value


def snapshot(call, exps):
    rd = reader(call)
    return {e.get("id"): rd(e)[0] for e in exps if isinstance(e, dict) and e.get("op") in sx.NEED_BEFORE}


def eval_list(call, exps, before, label):
    deadline = time.time() + RETRY["s"]
    while True:
        rd, rows = reader(call), []
        for e in exps:
            cur, err = rd(e)
            ok, detail = sx.evaluate(e, cur, before.get(e.get("id")))
            rows.append({"name": "%s %s %s" % (label, e.get("id"), e.get("desc", "")), "pass": ok, "detail": (err + " " + detail).strip()[:300]})
        if all(r["pass"] for r in rows) or time.time() >= deadline:
            return rows
        time.sleep(RETRY["poll"])


def reg_ids(r):
    d = res(r) or {}
    return dict({k: sorted(str(x.get("id")) for x in d.get(k) or [] if isinstance(x, dict)) for k in ("menus", "commands", "windows")},
                icons=sorted(str(x) for x in (d.get("icons") or {}).get("explicit") or []))


def reg_diff(a, b):
    return "; ".join("%s +%s -%s" % (k, sorted(set(b[k]) - set(a[k]))[:5], sorted(set(a[k]) - set(b[k]))[:5]) for k in a if a[k] != b.get(k)) or "같음"


def run_flow(call, scens, log):
    """판정 흐름 → (checks, summary). 앱·모의 call 공통."""
    checks, summ = [], {"scenarios": [], "stale": [], "sha256": {}, "reset_complete": False}

    def ck(name, ok, detail=""):
        checks.append({"name": name, "pass": bool(ok), "detail": str(detail)[:300]})
        return bool(ok)
    lst = res(call("scenario.list"))
    app = {x.get("name"): x.get("sha256") for x in (lst or {}).get("scenarios") or [] if isinstance(x, dict)}
    ck("scenario.list 응답", isinstance(lst, dict) and app, sx.short(lst))
    for s in scens:
        summ["sha256"][s["name"]] = s["sha256"]
        if not ck("sha256 %s 저장소=앱 리소스(STALE 아님)" % s["name"], app.get(s["name"]) == s["sha256"], "repo=%s app=%s" % (s["sha256"], app.get(s["name"]))):
            summ["stale"].append(s["name"])
    if summ["stale"]:
        log("STALE — 낡은 빌드라 적용하지 않는다: %s" % summ["stale"])
        return checks, summ
    start = reg_ids(call("registry.dump"))
    ck("registry.dump 시작본", any(start.values()), {k: len(v) for k, v in start.items()})
    for s in scens:
        n, d, first = s["name"], s["data"], len(checks)
        exps, after = d.get("expect") or [], d.get("expectAfterReset") or []
        b1, b2 = snapshot(call, exps), snapshot(call, after)
        a = res(ap := call("scenario.apply", name=n)) or {}
        ck("[%s] scenario.apply 응답" % n, a.get("name") == n, sx.short(ap, 300))
        log("[%s] apply ok=%s applied=%s errors=%d ms=%s" % (n, a.get("ok"), sx.short(a.get("applied")), len(a.get("errors") or []), a.get("ms")))
        checks.extend(eval_list(call, exps, b1, "[%s expect]" % n))
        r = res(rs := call("scenario.reset"))
        ck("[%s] scenario.reset 응답(errors 0)" % n, isinstance(r, dict) and not r.get("errors"), sx.short(rs, 300))
        checks.extend(eval_list(call, after, b2, "[%s reset]" % n))
        now = reg_ids(call("registry.dump"))
        ck("[%s] reset 뒤 레지스트리 = 시작본(reset_complete)" % n, now == start, reg_diff(start, now))
        part = checks[first:]
        summ["scenarios"].append({"name": n, "pass": all(c["pass"] for c in part), "checks": len(part), "applied": a.get("applied"),
                                  "errors": len(a.get("errors") or []), "diagnostics": len(a.get("diagnostics") or []), "ms": a.get("ms")})
    end = reg_ids(call("registry.dump"))
    summ["reset_complete"] = ck("끝 registry.dump menus·commands·windows·icons.explicit = 시작본(reset_complete)", end == start, reg_diff(start, end))
    st = call("status")
    ck("앱 생존(status)", isinstance(st, dict) and st.get("ok"), sx.short(st))
    return checks, summ


def _fake(stale=False, leak=False, noop=False):
    """모의 앱 — 메뉴 하나를 더하고 되돌리는 시나리오 't' 만 안다."""
    st, ok = {"menus": [{"id": "xkxk.file"}], "calls": []}, lambda r: {"ok": True, "result": r}

    def call(cmd, **args):
        st["calls"].append((cmd, args))
        if cmd == "scenario.list":
            return ok({"scenarios": [{"name": "t", "sha256": "0" * 64 if stale else "ab" * 32}]})
        if cmd == "registry.dump":
            return ok({"menus": list(st["menus"]), "commands": [{"id": "c"}], "windows": [], "icons": {"explicit": ["i"]}})
        if cmd == "scenario.apply":
            st["menus"] += [] if noop else [{"id": "testbed.sc.m"}]
            return ok({"name": args.get("name"), "ok": True, "applied": {"menus": 1}, "errors": [], "ms": 1})
        if cmd == "scenario.reset":
            st["menus"] = st["menus"] if leak else [m for m in st["menus"] if m["id"] != "testbed.sc.m"]
            return ok({"undone": 1, "errors": []})
        if cmd == "menu.open":
            return ok({"id": args.get("id"), "items": len(st["menus"])})
        return ok({"pid": 1}) if cmd == "status" else {"ok": False, "error": "unknown " + cmd}
    return call, st


def self_test():
    """→ (rc, 요약 줄). scenario_expect 사례 + 판정 흐름 모의."""
    menu = {"source": "remote", "cmd": "menu.open", "args": {"id": "xkxk.file"}, "select": "items"}
    data = {"name": "t", "expect": [{"id": "e1", "source": "registry", "select": "menus[id=testbed.sc.m]", "op": "exists"}, dict(menu, id="e2", op="delta", value=1)],
            "expectAfterReset": [{"id": "r1", "source": "registry", "select": "menus[id=testbed.sc.m]", "op": "absent"}, dict(menu, id="r2", op="unchanged")]}
    scens = [{"name": "t", "sha256": "ab" * 32, "data": data}]
    old, RETRY["s"] = RETRY["s"], 0.0

    def flow(**kw):
        call, st = _fake(**kw)
        c, s = run_flow(call, scens, lambda m: None)
        return all(x["pass"] for x in c), s, st
    try:
        p_ok, s_ok, st_ok = flow()
        p_stale, s_stale, st_stale = flow(stale=True)
        p_leak, s_leak, _ = flow(leak=True)
        p_noop = flow(noop=True)[0]
    finally:
        RETRY["s"] = old
    cases = sx.self_test_cases() + [
        ("흐름: 정상 적용·되돌림 PASS(reset_complete)", p_ok and s_ok["reset_complete"]),
        ("흐름: sha256 불일치 → STALE FAIL·apply 안 부름", not p_stale and s_stale["stale"] == ["t"] and not any(c == "scenario.apply" for c, _ in st_stale["calls"])),
        ("흐름: 되돌림 누락 → reset_complete FAIL", not p_leak and not s_leak["reset_complete"]),
        ("흐름: 적용이 반영 안 됨 → expect FAIL", not p_noop),
        ("흐름: menu.open 은 close=true 강제", all(a.get("close") is True for c, a in st_ok["calls"] if c == "menu.open")),
        ("reg_ids: menus·commands·windows id·icons.explicit", reg_ids({"ok": True, "result": {"menus": [{"id": "b"}, {"id": "a"}], "icons": {"explicit": ["k"]}}}) == {"menus": ["a", "b"], "commands": [], "windows": [], "icons": ["k"]}),
    ]
    print("\n".join(("PASS " if o else "FAIL ") + n for n, o in cases))
    rc = 0 if all(o for _, o in cases) else 1
    line = "self-test rc=%d %d/%d" % (rc, sum(o for _, o in cases), len(cases))
    print("RESULT " + line)
    return rc, line


def write_ac(ac, rc, evidence, result=None):
    os.makedirs(LOGS, exist_ok=True)
    p = os.path.join(LOGS, ac + ".json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"id": ac, "result": result or ("PASS" if rc == 0 else "FAIL"), "evidence": evidence}, f, ensure_ascii=False, indent=1)
    print("증거: %s" % p)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenario", nargs="?", default="all", help="all(기본) 또는 이름(쉼표로 여럿)")
    ap.add_argument("--host", choices=["web", "desktop", "android"])
    ap.add_argument("--bundle", help="웹 진단판 wwwroot")
    ap.add_argument("--port", type=int, default=5838)
    ap.add_argument("--conf", default="Work", help="데스크톱 run_desktop_bg.sh --conf(기본 Work 진단판)")
    ap.add_argument("--serial", default="R3CW70202FP")
    ap.add_argument("--apk-conf", choices=["Debug", "Release"])
    for k in ("--apk", "--out"):
        ap.add_argument(k)
    for k in ("--no-install", "--check", "--self-test"):
        ap.add_argument(k, action="store_true")
    ap.add_argument("--by", default=os.environ.get("PD_SLOT_OWNER", "scenario_judge"))
    ap.add_argument("--ac", help="증거 logs/b15/<AC>.json 도 쓴다(AC-505·509·510·524)")
    ap.add_argument("--shots", default=os.path.join(LOGS, "shots"))
    ap.add_argument("--scenario-dir", default=SCN_DIR, help=argparse.SUPPRESS)
    a = ap.parse_args()
    cmd = "python3 -B test/framework/judge/scenario_judge.py " + " ".join(sys.argv[1:])
    if a.self_test or a.check:
        rc, parts = 0, []
        for on, fn in ((a.self_test, self_test), (a.check, lambda: check(a.scenario, a.scenario_dir))):
            if on:
                r, line = fn()
                rc, parts = max(rc, r), parts + [line]
        if a.ac:
            write_ac(a.ac, rc, "명령: %s | RESULT rc=%d | %s" % (cmd, rc, " | ".join(parts)))
        return rc
    if not a.host or (a.host == "web" and not a.bundle):
        ap.error("--host 필요(web 은 --bundle) — 앱 없이 돌릴 때는 --check·--self-test")
    if a.port in REJECT:
        print("RESULT rc=4 금지 포트 %d" % a.port)
        return 4
    out = a.out or os.path.join(LOGS, "scenario_%s.json" % a.host)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    lines = []
    log = lambda m: (lines.append(m), print(m, flush=True))  # noqa: E731 — 멈춤 위치가 로그에 바로 보이게
    fmt = fmt_errors(scens := load_scenarios(a.scenario, a.scenario_dir))
    report = {"id": a.ac or "scenario_judge", "host": a.host, "at": datetime.datetime.now().isoformat(timespec="seconds"), "checks": [], "result": "FAIL"}
    rc, summ = 1, {"scenarios": [], "stale": [], "sha256": {s["name"]: s["sha256"] for s in scens}, "reset_complete": False}
    try:
        if not scens or fmt:
            raise ValueError("시나리오 형식 오류(먼저 --check): %s" % ("; ".join(fmt[:5]) or "선택한 시나리오 없음"))
        if a.host == "android":
            adb = es.resolve_adb()
            if not adb:
                raise cs.Wait("adb.exe 를 찾지 못함(ADB 환경변수·PATH·SDK·WinGet)")
            os.environ["ADB"] = adb
            import smoke_fold5 as sf  # customization_smoke.android_host 와 같은 모듈 객체
            sf.ADB = adb
            report["install"] = None if a.no_install else es.android_install(a, log)
        with {"web": cs.web_host, "desktop": cs.desktop_host, "android": cs.android_host}[a.host](a, log, False) as (call, meta):
            report["meta"] = meta
            report["checks"], summ = run_flow(call, scens, log)
        rc = 0 if report["checks"] and all(c["pass"] for c in report["checks"]) else 1
        report["result"] = "PASS" if rc == 0 else "FAIL"
    except ValueError as e:
        report["reason"] = str(e)
    except cs.Wait as e:
        report["result"], report["reason"], rc = "WAIT", str(e), 3
    except cs.Reject:
        report["reason"], rc = "금지 포트(5180·5220·5242·5791)", 4
    except Exception as e:  # cs.Launch·playwright 시간 초과 등 기동 예외도 보고서를 남기고 rc=2
        report["reason"], rc = "%s: %s" % (type(e).__name__, str(e)[:300]), 2
    cks, sc = report["checks"], summ["scenarios"]
    report["summary"] = summ
    result_line = "RESULT rc=%d host=%s scenarios=%d/%d(%s) sha256=%s stale=%s reset_complete=%s pass=%d/%d" % (
        rc, a.host, sum(x["pass"] for x in sc), len(scens), ",".join("%s:%s" % (x["name"], "PASS" if x["pass"] else "FAIL") for x in sc),
        ",".join("%s:%s" % (k, (v or "")[:12]) for k, v in summ["sha256"].items()), summ["stale"] or "없음", summ["reset_complete"], sum(c["pass"] for c in cks), len(cks))
    inst = report.get("install")
    if inst:
        result_line += " serial=%s install_rc=%d apk_md5=%s device_md5=%s" % (a.serial, inst["install_rc"], inst["apk_md5"], inst["device_md5"])
    report["evidence"] = "명령: %s | %s | 실패: %s" % (cmd, result_line, "; ".join(c["name"] for c in cks if not c["pass"])[:600] or report.get("reason") or "없음")
    report["log"] = lines[-60:]
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print("\n".join([("PASS " if c["pass"] else "FAIL ") + c["name"] + ("" if c["pass"] else "  → " + c["detail"]) for c in cks]
                    + [result_line, "result=%s out=%s" % (report["result"], out)]))
    if a.ac:
        write_ac(a.ac, rc, report["evidence"], report["result"])
    return rc


if __name__ == "__main__":
    sys.exit(main())
