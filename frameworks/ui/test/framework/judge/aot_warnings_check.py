# 빌드 로그의 트리밍·AOT 경고(IL2xxx·IL3xxx)를 세어 판정하고 억제 등록부와 대조하는 정식 판정 도구
# 사용 aot_warnings_check.py <로그...> | --inventory <out.json> <로그...> | --audit | --self-test
# rc 0=PASS(IL 경고 0·Release·rc=0) 1=FAIL 2=판정불가(로그 없음·형식 불명)
import glob
import json
import os
import re
import sys
import tempfile

R = os.environ.get("AOT_ROOT", os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../..")))
REG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "aot_suppressions.json")
WARN = re.compile(r"(?P<file>[^\s()][^()]*?)(?:\((?P<line>\d+)(?:,\d+)?\))?: (?:[A-Za-z]+ analysis )?warning (?P<code>IL[23]\d{3}): (?P<msg>.*)")
RS16 = re.compile(r"warning RS0016.*\[(?P<proj>[^\]]+\.csproj)\]")
HEAD = re.compile(r"^# build_(?P<host>\w+) start .*conf=(?P<conf>\w+)")
RC = re.compile(r"rc=(\d+)\s*$")
SUPP_CS = re.compile(r"UnconditionalSuppressMessage\s*\(\s*\"(?P<cat>[^\"]*)\"\s*,\s*\"(?P<code>IL[23]\d{3})")
IL_NOWARN = re.compile(r"<NoWarn>[^<]*IL\d{4}")
SKIP_DIRS = {"bin", "obj", "node_modules", ".git", "__pycache__"}


def parse_log(text):
    # 로그 한 개를 host·diag·conf·rc·IL 코드별 수·지점·RS0016 프로젝트별 수로 요약한다
    lines = text.splitlines()
    h = HEAD.match(lines[0]) if lines else None
    d = {"host": h and {"browser": "web"}.get(h.group("host"), h.group("host")), "conf": h and h.group("conf"), "rc": None, "il": {}, "sites": [], "rs0016": {}}
    d["diag"] = not re.search(r"PdDiagnostics=false|publish_product|PD_DIAG=false", text[:2000] + text[-600:])
    seen = set()
    for ln in lines:
        m = WARN.search(ln)
        if m:
            key = (m.group("file").strip(), m.group("line"), m.group("code"), m.group("msg")[:120])
            if key not in seen:
                seen.add(key)
                d["il"][key[2]] = d["il"].get(key[2], 0) + 1
                d["sites"].append({"file": key[0], "line": int(key[1] or 0), "code": key[2], "msg": key[3]})
            continue
        m = RS16.search(ln)
        if m and ln not in seen:
            seen.add(ln)
            d["rs0016"][m.group("proj")] = d["rs0016"].get(m.group("proj"), 0) + 1
    for ln in reversed(lines[-8:]):
        m = RC.search(ln)
        if m and "end" in ln:
            d["rc"] = int(m.group(1))
            break
    return d


def judge(d):
    if not d["host"] or d["conf"] is None or d["rc"] is None:
        return 2
    if d["conf"] != "Release" or d["rc"] != 0 or d["il"]:
        return 1
    return 0


def read(p):
    with open(p, encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def load_reg(path):
    return json.loads(read(path)).get("suppressions")


def reg_errors(sups):
    errs = []
    if not isinstance(sups, list):
        return ["등록부 suppressions 가 목록이 아님"]
    for i, s in enumerate(sups):
        for k in ("id", "code", "file", "member", "reason", "doc", "verify"):
            if not s.get(k):
                errs.append("항목 %d %s 누락" % (i, k))
        if len(str(s.get("reason", ""))) < 20:
            errs.append("항목 %d reason 20자 미만" % i)
        if "a15" not in str(s.get("doc", "")):
            errs.append("항목 %d doc 에 a15 없음" % i)
    return errs


def audit(root, reg_path):
    # 소스의 억제 흔적(특성·ILLink XML)을 등록부와 대조하고 NoWarn·SuppressTrimAnalysisWarnings 를 금지한다
    errs = []
    sups = load_reg(reg_path)
    errs += reg_errors(sups)
    sups = sups if isinstance(sups, list) else []
    used = set()
    for base, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and x not in ("logs", "ref", "vendor")]
        for fn in files:
            p = os.path.join(base, fn)
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            if fn.endswith((".csproj", ".props", ".targets")):
                t = read(p)
                if IL_NOWARN.search(t):
                    errs.append("%s: <NoWarn>IL…. 금지" % rel)
                if re.search(r"<SuppressTrimAnalysisWarnings[^>]*>\s*true", t):
                    errs.append("%s: SuppressTrimAnalysisWarnings=true 금지" % rel)
            elif fn.endswith(".cs") and rel.split("/")[0] in ("src", "testbed"):
                ls = read(p).splitlines()
                for n, ln in enumerate(ls):
                    m = SUPP_CS.search(ln)
                    if m:
                        ctx = "\n".join(ls[n:n + 8])
                        hit = [i for i, s in enumerate(sups) if str(s.get("code")) == m.group("code")
                               and rel.endswith(str(s.get("file", "\0"))) and str(s.get("member", "\0")) in ctx]
                        if hit:
                            used.update(hit)
                        else:
                            errs.append("%s:%d 미등록 억제 %s" % (rel, n + 1, m.group("code")))
            elif fn.endswith(".xml") and "ILLink.Suppressions" in fn:
                if not any(str(s.get("file", "\0")) in rel for s in sups):
                    errs.append("%s: 미등록 ILLink 억제 XML" % rel)
    for i, s in enumerate(sups):
        if i not in used and not str(s.get("file", "")).endswith(".xml"):
            print("참고 등록부 항목 %s 에 해당하는 소스 억제 없음" % s.get("id"))
    return errs


def self_test():
    ok = [0, 0]

    def chk(name, cond):
        ok[0 if cond else 1] += 1
        if not cond:
            print("FAIL", name)

    hd = "# build_web start 2026-11-30 09:00:00 conf=Release\n"
    end = "# build_web end 2026-11-30 09:10:00 rc=0\n"
    w1 = "C:\\a\\B.cs(10,5): warning IL2026: 멤버가 RUC 입니다. [C:\\a\\x.csproj]\n"
    w3 = "C:\\a\\C.cs(3,1): warning IL3050: 동적 코드 [C:\\a\\x.csproj]\n"
    chk("clean", judge(parse_log(hd + end)) == 0)
    chk("il2026", judge(parse_log(hd + w1 + end)) == 1)
    chk("il3050", parse_log(hd + w3 + end)["il"] == {"IL3050": 1})
    chk("dedupe", parse_log(hd + w1 + w1 + end)["il"] == {"IL2026": 1})
    chk("two codes", sorted(parse_log(hd + w1 + w3 + end)["il"]) == ["IL2026", "IL3050"])
    chk("debug", judge(parse_log(hd.replace("Release", "Debug") + end)) == 1)
    chk("rc1", judge(parse_log(hd + end.replace("rc=0", "rc=1"))) == 1)
    chk("no end", judge(parse_log(hd + w1)) == 2)
    chk("no head", judge(parse_log("garbage\n")) == 2)
    chk("empty", judge(parse_log("")) == 2)
    chk("diag default", parse_log(hd + end)["diag"] is True)
    chk("diag false", parse_log(hd + "PdDiagnostics=false\n" + end)["diag"] is False)
    chk("rs0016", parse_log(hd + "x.cs(1,1): warning RS0016: s [C:\\p\\u.csproj]\n" + end)["rs0016"] == {"C:\\p\\u.csproj": 1})
    wt = "C:\\a\\D.cs(27,17): Trim analysis warning IL2026: A.B(): Using member 'X' [C:\\a\\x.csproj]\n"
    wa = "C:\\a\\E.cs(5,2): AOT analysis warning IL3050: A.C(): dyn [C:\\a\\x.csproj]\n"
    chk("Trim analysis 접두", parse_log(hd + wt + end)["il"] == {"IL2026": 1})
    chk("AOT analysis 접두", parse_log(hd + wa + end)["il"] == {"IL3050": 1})
    chk("접두 judge", judge(parse_log(hd + wt + wa + end)) == 1)
    chk("il1 아님", parse_log(hd + "a.cs(1,1): warning CS8618: x\n" + end)["il"] == {})
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(t + "/src/p")
        reg = t + "/reg.json"
        cs = t + "/src/p/A.cs"
        open(cs, "w").write('[UnconditionalSuppressMessage("T", "IL2026", Justification = "x")]\nvoid Foo() {}\n')
        open(reg, "w").write('{"suppressions":[]}')
        chk("audit 미등록", len(audit(t, reg)) == 1)
        good = {"id": "S1", "code": "IL2026", "file": "src/p/A.cs", "member": "Foo",
                "reason": "리플렉션 대상이 고정 형식이라 안전함을 확인", "doc": "a15 §4", "verify": "빌드 로그 0"}
        open(reg, "w").write(json.dumps({"suppressions": [good]}))
        chk("audit 등록", audit(t, reg) == [])
        bad = dict(good, reason="짧음")
        open(reg, "w").write(json.dumps({"suppressions": [bad]}))
        chk("audit reason", any("reason" in e for e in audit(t, reg)))
        open(reg, "w").write('{"suppressions":[]}')
        open(t + "/src/p/p.csproj", "w").write("<Project><NoWarn>IL2026</NoWarn></Project>")
        os.remove(cs)
        chk("audit NoWarn", len(audit(t, reg)) == 1)
        open(t + "/src/p/p.csproj", "w").write("<Project><SuppressTrimAnalysisWarnings>true</SuppressTrimAnalysisWarnings></Project>")
        chk("audit Suppress", len(audit(t, reg)) == 1)
    print("self-test 통과 %d 실패 %d" % tuple(ok))
    return 0 if ok[1] == 0 else 1


def main(a):
    if a[:1] == ["--self-test"]:
        return self_test()
    if a[:1] == ["--audit"]:
        try:
            errs = audit(R, REG)
        except (OSError, ValueError) as e:
            print("UNDET", e)
            return 2
        for e in errs:
            print("FAIL", e)
        print("audit", "PASS" if not errs else "FAIL")
        return 1 if errs else 0
    out = None
    if a[:1] == ["--inventory"] and len(a) > 2:
        out, a = a[1], a[2:]
    paths = [p for x in a for p in (glob.glob(x) or [x])]
    if not paths:
        print("사용: aot_warnings_check.py [--inventory out.json] <로그...> | --audit | --self-test")
        return 2
    rc, logs, sites, rs = 0, [], [], {}
    for p in paths:
        if not os.path.isfile(p):
            print("UNDET 로그 없음", p)
            return 2
        d = parse_log(read(p))
        r = judge(d)
        print("%s %s host=%s diag=%s conf=%s rc=%s IL=%s" % (["PASS", "FAIL", "UNDET"][r], p, d["host"], d["diag"], d["conf"], d["rc"], d["il"]))
        rc = max(rc, r) if rc != 1 or r != 2 else rc
        logs.append({"path": p, "host": d["host"], "diag": d["diag"], "conf": d["conf"], "rc": d["rc"], "il": d["il"]})
        sites += [dict(s, log=p) for s in d["sites"]]
        for k, v in d["rs0016"].items():
            rs[k] = max(rs.get(k, 0), v)
    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"logs": logs, "sites": sites, "rs0016": rs}, f, ensure_ascii=False, indent=1)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
