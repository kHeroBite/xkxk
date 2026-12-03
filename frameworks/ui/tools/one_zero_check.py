# 별별UI 1.0 체크리스트(a19 §6 ①~⑭) 판정기 — 증거 파일만 읽어 pre(①~⑩)·post(①~⑭)를 판정하고 one_zero_pre.json·AC-1130.json 을 쓴다
"""사용: one_zero_check.py --ac-dir logs/b21 --q4 A|B|C --phase pre|post [--base <1a 커밋>] [--pack-log <pack_local 로그>]
       [--pack-consume <json>] [--template-smoke <json>] [--since <ISO>] [--root <영역 루트>] | --self-test
  pre  : ①~⑩ → <ac-dir>/raw/one_zero_pre.json (AC-1130 을 쓰지 않는다)
  post : one_zero_pre.json 의 pre 전용 ④⑤⑥ 결과 + ①~③·⑦~⑩ 재판정 + ⑪~⑭ → <ac-dir>/AC-1130.json (q4 C 면 ⑪~⑭ 생략·deferred)
  ⑭ 는 --base 필수(라이브러리 8개 PublicAPI*.txt 줄 집합, product·diagnostics 하위 포함, 헤더·빈 줄 제외)
  증거 파일이 없거나 --since 보다 오래됐으면 MISSING·STALE 로 FAIL 이다(골라 쓰기·무시 없음).
종료코드: 0 전부 PASS, 1 FAIL 있음, 2 인자 오류"""
import argparse, datetime, glob, json, os, re, shutil, subprocess, sys, tempfile, time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIBS_BASE = "567fb6a"  # 라이브러리 목록이 리터럴이던 마지막 커밋 — 자기시험이 도출 목록과 대조한다


def derive_libs(root):
    """src 직속 폴더 중 PublicAPI.Shipped.txt 를 가진 것(정렬) — 공개 API 를 추적하는 라이브러리가 곧 패키지 대상이다.
    시험·생성기·픽스처 폴더는 PublicAPI.Shipped.txt 가 없어 빠진다. bin·obj 는 src 직속이 아니라 대상이 아니다."""
    s = os.path.join(root, "src")
    return sorted(n for n in os.listdir(s) if os.path.isfile(os.path.join(s, n, "PublicAPI.Shipped.txt")))


P = "static xkxk.frameworks.ui.shell."
# a19 §3.3 삭제 19줄(위임 접근자 9종 11줄 + App 호스트 주입 setter 8줄) — b21_gate A8·A9 와 같은 목록
REMOVED = [P + x for x in ("App.MainViewModel.get", "App.Shell.get", "ViewRegistry.Current.get", "ViewRegistry.Current.set",
                           "Localization.Loc.Instance.get", "Theming.UiSettings.Current.get", "Theming.ThemeCatalog.Current.get",
                           "Tour.TourCatalog.Current.get", "ViewModels.MonitorMenuViewModel.Instance.get",
                           "ViewModels.MonitorMenuViewModel.Provider.get", "ViewModels.MonitorMenuViewModel.Provider.set")] + \
          [P + "App.%s.set" % n for n in ("StartupArgs", "LayoutStore", "SettingsStore", "ConfigureMainWindow", "VisibleFrameOf",
                                          "CreateHostWindow", "WindowHost", "LayoutLibraryStore")]
KEEP = [P + "Localization.Loc.Tr(string! key)", P + "Theming.DesignThemeResolver.Current.get"]
# 패키지 검증 억제 Target 이 가리켜도 되는 멤버(형식.멤버) — 위 19줄과 같은 대상
REVIEWED = ["App.MainViewModel", "App.Shell", "ViewRegistry.Current", "Loc.Instance", "UiSettings.Current", "ThemeCatalog.Current",
            "TourCatalog.Current", "MonitorMenuViewModel.Instance", "MonitorMenuViewModel.Provider"] + \
           ["App." + n for n in ("StartupArgs", "LayoutStore", "SettingsStore", "ConfigureMainWindow", "VisibleFrameOf",
                                 "CreateHostWindow", "WindowHost", "LayoutLibraryStore")]
BUILD_AXES = ["desktop_release", "desktop_r2r", "desktop_work", "web_diag", "web_prod", "android_diag", "android_prod"]
NAMES = {1: "접근자·setter 제거", 2: "계약 시험", 3: "판정기 전수 회귀", 4: "일괄 실행기 full", 5: "7축 빌드·IL 0", 6: "성능 예산",
         7: "소비자 3종 빌드", 8: "문서 검사기·명세", 9: "패키지 검증 리뷰", 10: "Q5 결과 반영", 11: "구성별 Unshipped",
         12: "pack NU 경고", 13: "템플릿 판", 14: "줄 집합 대조"}
MARK = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭"
PRE_ONLY = (4, 5, 6)


class Fail(Exception):
    pass


class Ctx:
    def __init__(s, a):
        s.a, s.root = a, os.path.abspath(a.root)
        s.ac = os.path.join(s.root, a.ac_dir)
        s.since = datetime.datetime.fromisoformat(a.since).timestamp()
        s.used = {}
        s.libs = derive_libs(s.root) if os.path.isdir(os.path.join(s.root, "src")) else []

    def p(s, rel):
        return rel if os.path.isabs(rel) else os.path.join(s.root, rel)

    def text(s, rel, fresh=True):
        f = s.p(rel)
        if not os.path.isfile(f):
            raise Fail("MISSING " + rel)
        if fresh and os.path.getmtime(f) < s.since:
            raise Fail("STALE %s(수정 시각이 --since 이전)" % rel)
        s.used[rel] = True
        with open(f, encoding="utf-8-sig") as h:
            return h.read()

    def js(s, rel, fresh=True):
        try:
            return json.loads(s.text(rel, fresh))
        except ValueError as e:
            raise Fail("JSON 오류 %s: %s" % (rel, e))

    def acev(s, ac):
        rel = os.path.join(s.a.ac_dir, ac + ".json")
        d = s.js(rel)
        if d.get("id") != ac or d.get("result") != "PASS" or not isinstance(d.get("evidence"), dict):
            raise Fail("%s id·result PASS·evidence 아님(result=%s)" % (rel, d.get("result")))
        return d["evidence"]

    def pkgver(s):
        m = re.search(r"<PackageVersion>([^<]+)</PackageVersion>", s.text("src/Directory.Build.props", False))
        if not m:
            raise Fail("src/Directory.Build.props PackageVersion 없음")
        return m.group(1).strip()

    def packlog(s):
        if s.a.pack_log:
            return s.a.pack_log
        # pack_local --bg 는 <로그>.rc 를 쓴다. 기준판만 만든 로그(머리 variant=none)는 피드 pack 이 아니라 고르지 않는다
        c = [f for f in sorted(glob.glob(s.p("logs/pack_local_*.log")), key=os.path.getmtime, reverse=True)
             if os.path.isfile(f + ".rc") and open(f + ".rc").read().strip() == "0"
             and (pack_head(open(f, encoding="utf-8-sig", errors="replace").read()) or {}).get("variant") not in (None, "none")]
        if not c:
            raise Fail("MISSING logs/pack_local_*.log(.rc=0, 피드 pack)")
        return os.path.relpath(c[0], s.root)


def need(cond, msg):
    if not cond:
        raise Fail(msg)


def payload(t):
    return {x.strip() for x in t.splitlines() if x.strip() and not x.strip().startswith("#")}


def has_sym(lines, sym):
    return any(x == sym or x.startswith(sym + " ") for x in lines)


def i1(c):
    sh = "src/xkxk.frameworks.ui.shell/"
    s = payload(c.text(sh + "PublicAPI.Shipped.txt", False)) | payload(c.text(sh + "PublicAPI.Unshipped.txt", False))
    left = [x for x in REMOVED if has_sym(s, x)]
    need(not left, "제거 대상 %d줄 남음: %s" % (len(left), left[:3]))
    miss = [k for k in KEEP if not any(y.startswith(k) for y in s)]
    need(not miss, "남겨야 할 표면 없음: %s" % miss)
    return {"removed_checked": len(REMOVED), "keep": KEEP}


def i2(c):
    k = (c.acev("AC-1110").get("contract") or {})
    need(isinstance(k.get("passed"), int) and k["passed"] >= 121 and k.get("failed") == 0, "contract %s" % k)
    return {"passed": k["passed"], "failed": 0}


def i3(c):
    d = c.js("logs/b21_regress.json")
    need(d.get("new_failures") == 0 and d.get("wait") == 0 and d.get("results") and int(d.get("judges", 0)) >= 16,
         "new_failures=%s wait=%s judges=%s" % (d.get("new_failures"), d.get("wait"), d.get("judges")))
    return {"judges": d.get("judges"), "new_failures": 0, "before_file": d.get("before_file")}


def i4(c):
    d = c.js("logs/verify_framework_summary.json")
    st = d.get("stages") or {}
    bad = {k: (v or {}).get("rc") for k, v in st.items() if (v or {}).get("rc") != 0}
    need(d.get("profile") == "full" and d.get("rc") == 0 and st and not bad, "profile=%s rc=%s 실패 단계=%s" % (d.get("profile"), d.get("rc"), bad))
    return {"profile": "full", "stages": len(st), "started": d.get("started")}


def i5(c):
    rows = [r for r in c.acev("AC-1104").get("builds") or [] if isinstance(r, dict)]
    m = {str(r.get("axis")): r for r in rows}
    bad = [a for a in BUILD_AXES if a not in m or m[a].get("rc") != 0 or m[a].get("il_warnings", 0) != 0]
    need(not bad, "축 실패·누락·IL 경고: %s" % bad)
    return {"axes": BUILD_AXES}


def find_key(o, key):
    if isinstance(o, dict):
        if key in o:
            return True
        return any(find_key(v, key) for v in o.values())
    return isinstance(o, list) and any(find_key(v, key) for v in o)


def i6(c):
    d = c.js(os.path.join(c.a.ac_dir, "perf_budget.json"))
    ms = [m for m in d.get("metrics") or [] if isinstance(m, dict)]
    bad = [m.get("id") for m in ms if str(m.get("result")).upper() != "PASS"]
    need(d.get("all_pass") is True and d.get("missing") == 0 and len(ms) == 16 and not bad,
         "all_pass=%s missing=%s n=%d FAIL=%s" % (d.get("all_pass"), d.get("missing"), len(ms), bad))
    lw = find_key(d, "load_wait")
    if not lw:
        try:
            lw = find_key(c.js(os.path.join(c.a.ac_dir, "AC-1016.json")), "load_wait")
        except Fail:
            pass
    need(lw, "Q6 load_wait 기록 없음(perf_budget.json·AC-1016.json)")
    return {"metrics": 16, "load_wait": True}


def i7(c):
    pv = c.pkgver()
    pc = c.js(c.a.pack_consume)
    steps = [s for s in pc.get("steps") or [] if isinstance(s, dict)]
    st = {s.get("name"): s for s in steps}
    need("consumer" in st and st["consumer"].get("rc") == 0, "pack_consume consumer 단계 rc=%s" % (st.get("consumer") or {}).get("rc"))
    # pack_consume.sh 는 시험대 단계를 testbed.desktop·testbed.web.diag·testbed.web.product·testbed.android 로 쓴다
    tb = {str(s.get("name")): s.get("rc") for s in steps if str(s.get("name")) == "testbed" or str(s.get("name")).startswith("testbed.")}
    need(tb, "pack_consume testbed 단계 0개")
    bad = {k: v for k, v in tb.items() if v != 0}
    need(not bad, "pack_consume testbed 단계 rc≠0: %s" % bad)
    need(str(pc.get("version")) == pv, "pack_consume version %s ≠ PackageVersion %s" % (pc.get("version"), pv))
    ts = c.js(c.a.template_smoke)
    # template_smoke.py 출력은 AC 형식({id, result, evidence:{builds, template_cache_isolated, template_package_version …}})이다 — 최상위 형식도 받는다
    if isinstance(ts.get("evidence"), dict):
        ts = ts["evidence"]
    b = [x for x in ts.get("builds") or [] if isinstance(x, dict)]
    need(b and all(x.get("rc") == 0 for x in b), "template_smoke builds %s" % b)
    need(ts.get("template_cache_isolated") is True, "template_cache_isolated 아님")
    need(str(ts.get("template_package_version")) == pv, "template_package_version %s ≠ %s" % (ts.get("template_package_version"), pv))
    return {"version": pv, "testbed": tb, "consumer": 0, "template_builds": len(b)}


def rc_of(e, n):
    v = e.get(n)
    if isinstance(v, dict):
        v = v.get("rc")
    if v is None:
        v = (e.get("judges") or {}).get(n)
    return v


def i8(c):
    e = c.acev("AC-1121")
    r = {n: rc_of(e, n) for n in ("consumer_docs_check", "gen_api_docs")}
    need(all(type(v) is int and v == 0 for v in r.values()), "rc %s" % r)
    return r


def pack_head(t):
    """pack_local 머리 줄 '# pack_local start <시각> variant=… baseline=… version=… out=…' 의 키=값(pack_local.sh). 없으면 None"""
    m = re.search(r"^# pack_local start\b(.*)$", t, re.M)
    return dict(re.findall(r"\b(variant|baseline|version)=(\S+)", m.group(1))) if m else None


def pack_end_ok(c, log, t):
    """pack_local 끝 줄은 '# pack_local end <시각> rc=N' 이다(pack_local.sh). 마지막 끝 줄이 rc=0 이고 같은 이름 .rc 가 있으면 그 값도 0 이어야 한다.
    머리 줄은 피드 pack(variant≠none)이고 판이 현재 PackageVersion 과 같아야 한다 — 기준판 전용·이전 판 로그로 판정하지 않는다"""
    h = pack_head(t)
    need(h and h.get("variant") not in (None, "none"), "%s 머리 줄이 피드 pack 아님(%s)" % (log, h))
    need(h.get("version") == c.pkgver(), "%s 판 %s ≠ PackageVersion %s" % (log, h.get("version"), c.pkgver()))
    ends = re.findall(r"^# pack_local end\b.*$", t, re.M)
    need(ends, "%s 끝 줄(# pack_local end) 없음" % log)
    need(re.fullmatch(r"# pack_local end .*\brc=0\s*", ends[-1]), "%s 끝 줄 rc≠0: %s" % (log, ends[-1].strip()))
    rcf = c.p(log) + ".rc"
    if os.path.isfile(rcf):
        v = open(rcf, encoding="utf-8-sig").read().strip()
        need(v == "0", "%s.rc=%s" % (log, v))


def i9(c):
    log = c.packlog()
    t = c.text(log)
    pack_end_ok(c, log, t)
    cp = sorted({m.group(0) for m in re.finditer(r"error CP\d{4}[^\r\n]*", t)})
    need(not cp, "억제되지 않은 CP 오류 %d건: %s" % (len(cp), cp[:2]))
    x = c.text("src/xkxk.frameworks.ui.shell/CompatibilitySuppressions.xml", False)
    sup = re.findall(r"<Suppression>(.*?)</Suppression>", x, re.S)
    rows = []
    for s in sup:
        d = re.search(r"<DiagnosticId>([^<]+)</DiagnosticId>", s)
        g = re.search(r"<Target>([^<]+)</Target>", s)
        rows.append({"id": d.group(1).strip() if d else "", "target": g.group(1).strip() if g else ""})
    bad = [r for r in rows if not re.fullmatch(r"CP\d{4}", r["id"]) or
           not any(k in r["target"].replace(".get_", ".").replace(".set_", ".") for k in REVIEWED)]
    need(rows and not bad, "억제 항목 %d건 중 리뷰 밖 %s" % (len(rows), bad[:3]))
    return {"pack_log": log, "suppressions": len(rows), "cp_errors": 0}


def i10(c):
    a19 = c.text("plan/05_아키텍처/02_별별UI_프레임워크화_계획_부록/a19_1.0판정_템플릿_접근자제거.md", False)
    m = re.search(r"Q5 결정: *([ABC])\b", a19)
    need(m, "a19 Q5 결정 줄 없음")
    g = c.text("docs/07_템플릿으로_시작하기.md", False)
    need(g.strip(), "docs/07 비어 있음")
    return {"q5": m.group(1)}


def i11(c):
    need(c.libs, "src 아래 PublicAPI.Shipped.txt 를 가진 라이브러리 없음")
    bad = []
    for lib in c.libs:
        f = "src/%s/PublicAPI.Unshipped.txt" % lib
        if payload(c.text(f, False)):
            bad.append(f)
    pu = "src/xkxk.frameworks.ui.shell/PublicAPI/product/PublicAPI.Unshipped.txt"
    if payload(c.text(pu, False)):
        bad.append(pu)
    need(not bad, "Unshipped 비지 않음: %s" % bad)
    ps = c.text("src/xkxk.frameworks.ui.shell/PublicAPI/product/PublicAPI.Shipped.txt", False)
    need(any("RemoteControlServer()" in x for x in ps.splitlines()), "product Shipped 에 RemoteControlServer() 없음")
    diag = {os.path.relpath(f, c.root): len(open(f, encoding="utf-8-sig").read().splitlines())
            for f in sorted(glob.glob(c.p("src/*/PublicAPI/diagnostics/*.txt")))}
    return {"diagnostics": diag, "diagnostics_lines": sum(diag.values())}


def i12(c):
    log = c.packlog()
    t = c.text(log)
    pack_end_ok(c, log, t)
    rows = sorted({x.strip() for x in t.splitlines() if re.search(r"warning NU\d{4}", x)})
    bad = [x for x in rows if "NU5104" not in x or "hosting.browser" not in x]
    need(not bad, "허용 밖 NU 경고 %d행: %s" % (len(bad), bad[:2]))
    return {"pack_log": log, "nu_rows": rows}


def i13(c):
    pv = c.pkgver()
    f = "templates/xkxk.frameworks.ui.templates/content/xkxkui-app/XkxkUiApp.csproj"
    refs = re.findall(r'<PackageReference Include="(xkxk\.[^"]+)" Version="([^"]+)"', c.text(f, False))
    need(refs, "%s 에 xkxk 패키지 참조 없음" % f)
    bad = [r for r in refs if r[1] != pv]
    need(not bad, "판 불일치 %s ≠ %s" % (bad, pv))
    if c.a.q4 in ("A", "B"):
        need(pv == "1.0.0", "q4 %s 인데 PackageVersion %s" % (c.a.q4, pv))
    return {"package_version": pv, "refs": dict(refs)}


def git(c, *args):
    r = subprocess.run(["git", "-C", c.root] + list(args), capture_output=True, text=True, encoding="utf-8")
    need(r.returncode == 0, "git %s rc=%d %s" % (" ".join(args[:2]), r.returncode, r.stderr.strip()[:200]))
    return r.stdout


def i14(c):
    c.line_set = out = {}
    need(c.a.base, "--base(1a 커밋) 없음")
    need(c.libs, "src 아래 PublicAPI.Shipped.txt 를 가진 라이브러리 없음")
    bad = []
    for lib in c.libs:
        names = [x for x in git(c, "ls-tree", "-r", "--name-only", c.a.base, "--", "src/%s/" % lib).splitlines()
                 if re.search(r"(^|/)PublicAPI[^/]*\.txt$", x) and "/bin/" not in x and "/obj/" not in x]
        before = set()
        for n in names:
            before |= payload(git(c, "show", "%s:./%s" % (c.a.base, n)))  # ./ = 영역 루트 기준(모노레포 하위 폴더)
        after = set()
        for f in glob.glob(c.p("src/%s/PublicAPI*.txt" % lib)) + glob.glob(c.p("src/%s/PublicAPI/*/PublicAPI*.txt" % lib)):
            with open(f, encoding="utf-8-sig") as h:
                after |= payload(h.read())
        out[lib] = {"before": len(before), "after": len(after), "missing": len(before - after), "added": len(after - before)}
        # fonts 처럼 공개 표면이 0줄인 라이브러리도 있다 — 기준 커밋에 txt 가 하나도 없을 때만 기준 부재로 FAIL
        out[lib]["base_files"] = len(names)
        if not names or before != after:
            bad.append(lib)
    c.line_set = out
    need(not bad, "줄 집합 불일치·기준 비어 있음: %s" % bad)
    return {"base": c.a.base}


FUNCS = {1: i1, 2: i2, 3: i3, 4: i4, 5: i5, 6: i6, 7: i7, 8: i8, 9: i9, 10: i10, 11: i11, 12: i12, 13: i13, 14: i14}


def judge(c, n):
    c.used = {}
    try:
        det, res = FUNCS[n](c), "PASS"
    except Fail as e:
        det, res = {"reason": str(e)}, "FAIL"
    except Exception as e:  # 판정기 예외도 통과가 아니다
        det, res = {"reason": "판정 예외 %s: %s" % (type(e).__name__, e)}, "FAIL"
    return {"item": MARK[n - 1], "no": n, "name": NAMES[n], "result": res, "evidence_files": sorted(c.used), "detail": det}


def run(a):
    c = Ctx(a)
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    pre_path = os.path.join(c.ac, "raw", "one_zero_pre.json")
    ck = []
    if a.phase == "pre":
        ck = [judge(c, n) for n in range(1, 11)]
    else:
        try:
            pre = c.js(pre_path)
            need(pre.get("id") == "one_zero_pre", "one_zero_pre.json id 아님")
            prev = {x.get("no"): x for x in (pre.get("evidence") or {}).get("checklist") or []}
        except Fail as e:
            pre, prev = None, {}
            pre_err = str(e)
        for n in range(1, 11):
            if n in PRE_ONLY:
                x = prev.get(n)
                ck.append(dict(x, source="pre") if x else {"item": MARK[n - 1], "no": n, "name": NAMES[n], "result": "FAIL",
                                                            "source": "pre", "detail": {"reason": pre_err if pre is None else "pre 결과에 항목 없음"}})
            else:
                ck.append(judge(c, n))
        if a.q4 != "C":
            ck += [judge(c, n) for n in range(11, 15)]
    ok = all(x["result"] == "PASS" for x in ck)
    ev = {"rc": 0 if ok else 1, "q4_choice": a.q4, "phase": a.phase, "tool": "tools/one_zero_check.py", "since": a.since,
          "checklist": ck}
    if a.phase == "post":
        ev["pre_file"] = os.path.relpath(pre_path, c.root)
        if a.q4 == "C":
            ev["deferred"] = True
        if getattr(c, "line_set", None) is not None:
            ev["line_set_equal"] = c.line_set
    doc = {"id": "AC-1130" if a.phase == "post" else "one_zero_pre", "result": "PASS" if ok else "FAIL",
           "by": "one_zero_check", "when": now, "evidence": ev}
    out = os.path.join(c.ac, "AC-1130.json") if a.phase == "post" else pre_path
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as h:
        json.dump(doc, h, ensure_ascii=False, indent=2)
    for x in ck:
        print("%s %-4s %s %s" % (x["item"], x["result"], x["name"], x["detail"].get("reason", "")))
    print("one_zero_check phase=%s q4=%s result=%s out=%s" % (a.phase, a.q4, doc["result"], out))
    return 0 if ok else 1


def parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ac-dir", default="logs/b21")
    ap.add_argument("--q4", choices=["A", "B", "C"])
    ap.add_argument("--phase", choices=["pre", "post"])
    ap.add_argument("--base", help="⑭ 기준 커밋(1a 커밋)")
    ap.add_argument("--pack-log", help="⑨⑫ pack_local 로그(기본 최신 .rc=0 로그)")
    ap.add_argument("--pack-consume", default="logs/pack_consume/pack_consume.json")
    ap.add_argument("--template-smoke", default="logs/b21/raw/template_smoke.json")
    ap.add_argument("--since", default="2026-12-03T07:55:00+09:00", help="증거 최소 수정 시각(B21 사이클 시작)")
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--self-test", action="store_true")
    return ap


def self_test():
    """모의 증거 트리에서 pre·post 의 PASS 와 FAIL(MISSING·줄 집합 불일치·허용 밖 NU·STALE)을 재현한다"""
    base = os.environ.get("ONE_ZERO_TMP") or tempfile.gettempdir()
    t = tempfile.mkdtemp(prefix="one_zero_st_", dir=base)
    fails = []

    def w(rel, s):
        f = os.path.join(t, rel)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w", encoding="utf-8") as h:
            h.write(s if isinstance(s, str) else json.dumps(s, ensure_ascii=False))

    def go(phase, q4="B", **kw):
        a = parser().parse_args(["--root", t, "--q4", q4, "--phase", phase, "--since", "2000-01-01T00:00:00+09:00"] +
                                sum([["--" + k.replace("_", "-"), v] for k, v in kw.items()], []))
        rc = run(a)
        n = "AC-1130.json" if phase == "post" else "raw/one_zero_pre.json"
        return rc, json.load(open(os.path.join(t, "logs/b21", n), encoding="utf-8"))

    def expect(name, cond):
        print("[self-test] %s %s" % ("OK  " if cond else "FAIL", name))
        cond or fails.append(name)

    try:
        libs = derive_libs(REPO)
        old = subprocess.run(["git", "-C", REPO, "show", "%s:./tools/one_zero_check.py" % LIBS_BASE],
                             capture_output=True, text=True, encoding="utf-8")
        m = re.search(r"^LIBS = (\[.*?\])", old.stdout, re.S | re.M) if old.returncode == 0 else None
        prev = __import__("ast").literal_eval(m.group(1)) if m else None
        expect("저장소 도출 목록 == %s 의 LIBS(집합 %s·정렬 순서 %s·%d개)" % (LIBS_BASE, prev is not None and set(libs) == set(prev),
               prev is not None and libs == sorted(prev), len(libs)),
               prev is not None and len(libs) == 8 and set(libs) == set(prev) and libs == sorted(prev))
        sh = "src/xkxk.frameworks.ui.shell/"
        hdr = "#nullable enable\n"
        w("src/fixture.tests/fixture.tests.csproj", "<Project />")  # PublicAPI.Shipped.txt 없는 시험·픽스처 폴더 — 도출에서 빠져야 한다
        w("src/gen.tool/PublicAPI.Unshipped.txt", hdr)
        for lib in libs:
            w("src/%s/PublicAPI.Shipped.txt" % lib, hdr)
            w("src/%s/PublicAPI.Unshipped.txt" % lib, hdr + "%s.Thing.Do() -> void\n" % lib)
        w(sh + "PublicAPI.Unshipped.txt", hdr + "\n".join(KEEP) + " -> x\n")
        w(sh + "PublicAPI/product/PublicAPI.Unshipped.txt", hdr + "x.RemoteControlServer.RemoteControlServer() -> void\n")
        w(sh + "PublicAPI/diagnostics/PublicAPI.Unshipped.txt", hdr + "x.Diag.Probe() -> void\n")
        w("src/Directory.Build.props", "<Project><PropertyGroup><PackageVersion>0.1.0-alpha.1</PackageVersion></PropertyGroup></Project>")
        w(sh + "CompatibilitySuppressions.xml", "<Suppressions><Suppression><DiagnosticId>CP0002</DiagnosticId>"
          "<Target>M:xkxk.frameworks.ui.shell.App.get_MainViewModel</Target></Suppression></Suppressions>")
        tpl = "templates/xkxk.frameworks.ui.templates/content/xkxkui-app/XkxkUiApp.csproj"
        w(tpl, '<PackageReference Include="xkxk.frameworks.ui.views" Version="0.1.0-alpha.1" />')
        w("plan/05_아키텍처/02_별별UI_프레임워크화_계획_부록/a19_1.0판정_템플릿_접근자제거.md", "| Q5 | Q5 결정: A |\n")
        w("docs/07_템플릿으로_시작하기.md", "<!-- 안내 -->\n본문\n")
        ac = lambda i, e: w("logs/b21/%s.json" % i, {"id": i, "result": "PASS", "evidence": e})
        ac("AC-1110", {"rc": 0, "contract": {"passed": 121, "failed": 0}})
        ac("AC-1104", {"rc": 0, "builds": [{"axis": x, "rc": 0, "il_warnings": 0} for x in BUILD_AXES]})
        ac("AC-1121", {"rc": 0, "consumer_docs_check": {"rc": 0}, "gen_api_docs": 0})
        w("logs/b21/perf_budget.json", {"all_pass": True, "missing": 0, "load_wait": {"waited_sec": 0},
                                        "metrics": [{"id": "M%d" % i, "result": "PASS"} for i in range(16)]})
        w("logs/b21_regress.json", {"judges": 17, "new_failures": 0, "wait": 0, "results": [{"rc": 0}]})
        w("logs/verify_framework_summary.json", {"profile": "full", "rc": 0, "stages": {"contract": {"rc": 0}}})
        # 실제 pack_consume.sh 결과 형식(logs/pack_consume/pack_consume.json) — 시험대 단계는 testbed.* 4개다
        steps = lambda bad=None, tb=True: [{"name": n, "feed": "local", "rc": 1 if n == bad else 0, "log": "logs/x.log", "run": "20261203_203432"}
                                           for n in ("pack", "check", "consumer", "smoke") + (("testbed.desktop", "testbed.web.diag",
                                                                                                "testbed.web.product", "testbed.android") if tb else ())]
        pcj = lambda **k: w("logs/pack_consume/pack_consume.json", {"version": "0.1.0-alpha.1", "feed": "local", "rc": 0, "steps": steps(**k)})
        pcj()
        # 실제 template_smoke.py 출력 형식(logs/b21/raw/template_smoke_b21.json) — AC 형식이고 판정 값은 evidence 아래에 있다
        def tsj(builds=((("restore", 0), ("build", 0))), iso=True, ver="0.1.0-alpha.1", top=False):
            e = {"sdk": "11.0.100", "src_package_version": "0.1.0-alpha.1", "template_package_version": ver, "version_match": True,
                 "isolation": {"hive_used": True}, "template_cache_isolated": iso,
                 "steps": [{"name": n, "rc": 0, "sec": 1.0} for n in ("install", "new", "restore", "build")],
                 "builds": [{"name": n, "rc": r, "sec": 1.0} for n, r in builds], "residual": 0}
            w("logs/b21/raw/template_smoke.json", e if top else {"id": "AC-1120", "result": "PASS", "tool": "test/framework/measure/template_smoke.py",
                                                                 "evidence": e, "fail_reasons": []})
        tsj()
        # 실제 pack_local.sh 끝 줄 형식(logs/pack_local_20261203_192259.log) — 시각이 rc 앞에 낀다
        head = lambda v="both", ver="0.1.0-alpha.1": "# pack_local start 2026-12-03 19:22:59 variant=%s baseline=none version=%s out=/x/artifacts\n" % (v, ver)
        plog = lambda end="# pack_local end 2026-12-03 19:27:11 rc=0\n", ver="0.1.0-alpha.1", v="both": w(
            "logs/pack_local_1.log", head(v, ver) + "warning NU5104: xkxk.frameworks.ui.hosting.browser 시험판 의존\n"
            "xkxk.frameworks.ui.templates.%s.nupkg\n" % ver + end)
        plog()
        w("logs/pack_local_1.log.rc", "0\n")
        g = lambda *x: subprocess.run(["git", "-C", t] + list(x), capture_output=True, check=True)
        g("init", "-q"); g("add", "-A"); g("-c", "user.name=st", "-c", "user.email=st@x", "commit", "-qm", "1a")
        bc = subprocess.run(["git", "-C", t, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        rc, d = go("pre")
        expect("pre 전부 PASS", rc == 0 and d["result"] == "PASS" and len(d["evidence"]["checklist"]) == 10)
        ckn = lambda d: {x["no"]: x for x in d["evidence"]["checklist"]}
        expect("pre ⑦ testbed.* 4개 rc 0 → PASS", ckn(d)[7]["result"] == "PASS" and len(ckn(d)[7]["detail"]["testbed"]) == 4)
        expect("pre ⑨ 시각 포함 끝 줄 rc=0 → PASS", ckn(d)[9]["result"] == "PASS")
        pcj(bad="testbed.web.product")
        rc, d = go("pre")
        expect("pre ⑦ testbed.* 중 1개 rc 1 → FAIL", rc == 1 and ckn(d)[7]["result"] == "FAIL")
        pcj(tb=False)
        rc, d = go("pre")
        expect("pre ⑦ testbed 단계 0개 → FAIL", rc == 1 and ckn(d)[7]["result"] == "FAIL")
        pcj()
        for nm, kw in (("builds 빈 목록", {"builds": ()}), ("build rc 1", {"builds": (("restore", 0), ("build", 1))}),
                       ("template_cache_isolated false", {"iso": False}), ("판 번호 불일치", {"ver": "0.0.9"})):
            tsj(**kw)
            rc, d = go("pre")
            expect("pre ⑦ template_smoke(AC 형식) %s → FAIL" % nm, rc == 1 and ckn(d)[7]["result"] == "FAIL")
        tsj(top=True)
        rc, d = go("pre")
        expect("pre ⑦ template_smoke 최상위 형식 → PASS", ckn(d)[7]["result"] == "PASS")
        tsj()
        plog("# pack_local end 2026-12-03 19:27:11 rc=1\n")
        rc, d = go("pre")
        expect("pre ⑨ 시각 포함 끝 줄 rc=1 → FAIL", rc == 1 and ckn(d)[9]["result"] == "FAIL")
        plog("")
        rc, d = go("pre")
        expect("pre ⑨ 끝 줄 없음 → FAIL", rc == 1 and ckn(d)[9]["result"] == "FAIL")
        plog()
        w("logs/pack_local_1.log.rc", "1\n")
        rc, d = go("pre", pack_log="logs/pack_local_1.log")
        expect("pre ⑨ 끝 줄 rc=0 이나 .rc=1 → FAIL", rc == 1 and ckn(d)[9]["result"] == "FAIL")
        w("logs/pack_local_1.log.rc", "0\n")
        rc, d = go("pre")
        expect("pre 복원 후 전부 PASS", rc == 0)
        w("logs/pack_local_2.log", head("none") + "# pack_local end 2026-12-03 19:30:00 rc=0\n")  # 기준판 전용(더 최신) — 고르지 않아야 한다
        w("logs/pack_local_2.log.rc", "0\n")
        os.utime(os.path.join(t, "logs/pack_local_2.log"), (time.time() + 60, time.time() + 60))
        rc, d = go("pre")
        expect("pre ⑨ 최신 로그가 기준판 전용(variant=none) → 피드 pack 로그를 고름·PASS",
               rc == 0 and ckn(d)[9]["detail"].get("pack_log") == os.path.join("logs", "pack_local_1.log"))
        rc, d = go("pre", pack_log="logs/pack_local_2.log")
        expect("pre ⑨ 기준판 전용 로그 지정 → FAIL", rc == 1 and ckn(d)[9]["result"] == "FAIL")
        for f in ("logs/pack_local_2.log", "logs/pack_local_2.log.rc"):
            os.remove(os.path.join(t, f))
        plog(ver="0.0.9")
        rc, d = go("pre")
        expect("pre ⑨ pack 로그 판 ≠ PackageVersion → FAIL", rc == 1 and ckn(d)[9]["result"] == "FAIL")
        plog()
        os.remove(os.path.join(t, "logs/b21/AC-1121.json"))
        rc, d = go("pre")
        r8 = d["evidence"]["checklist"][7]
        expect("pre ⑧ 증거 없음 → MISSING FAIL", rc == 1 and r8["result"] == "FAIL" and "MISSING" in r8["detail"]["reason"])
        ac("AC-1121", {"rc": 0, "consumer_docs_check": 0, "gen_api_docs": 0})
        go("pre")
        # 1.0 전환 모의 — Unshipped→Shipped, product Shipped, 1.0.0
        for lib in libs:
            u = os.path.join(t, "src/%s/PublicAPI.Unshipped.txt" % lib)
            w("src/%s/PublicAPI.Shipped.txt" % lib, open(u, encoding="utf-8").read())
            w("src/%s/PublicAPI.Unshipped.txt" % lib, hdr)
        w(sh + "PublicAPI/product/PublicAPI.Shipped.txt", hdr + "x.RemoteControlServer.RemoteControlServer() -> void\n")
        w(sh + "PublicAPI/product/PublicAPI.Unshipped.txt", hdr)
        for f in ("src/Directory.Build.props", tpl, "logs/pack_consume/pack_consume.json", "logs/b21/raw/template_smoke.json"):
            w(f, open(os.path.join(t, f), encoding="utf-8").read().replace("0.1.0-alpha.1", "1.0.0"))
        rc, d = go("post", base=bc)
        expect("post ⑫ pack 로그가 전환 전 판(0.1.0-alpha.1) → FAIL", rc == 1 and ckn(d)[12]["result"] == "FAIL")
        plog(ver="1.0.0")
        rc, d = go("post", base=bc)
        ls = d["evidence"].get("line_set_equal", {})
        expect("post 전부 PASS·⑭ missing·added 0", rc == 0 and d["result"] == "PASS" and len(d["evidence"]["checklist"]) == 14
               and list(ls) == libs and all(v["missing"] == 0 and v["added"] == 0 for v in ls.values()))
        expect("post ⑫ 시각 포함 끝 줄 rc=0 → PASS", ckn(d)[12]["result"] == "PASS")
        plog("# pack_local end 2026-12-03 19:27:11 rc=1\n", ver="1.0.0")
        rc, d = go("post", base=bc)
        expect("post ⑫ 시각 포함 끝 줄 rc=1 → FAIL", rc == 1 and ckn(d)[12]["result"] == "FAIL")
        plog("", ver="1.0.0")
        rc, d = go("post", base=bc)
        expect("post ⑫ 끝 줄 없음 → FAIL", rc == 1 and ckn(d)[12]["result"] == "FAIL")
        plog(ver="1.0.0")
        w(sh + "PublicAPI.Shipped.txt", open(os.path.join(t, sh + "PublicAPI.Shipped.txt"), encoding="utf-8").read() + "x.New() -> void\n")
        w("logs/pack_local_1.log", head(ver="1.0.0") + "warning NU1603: xkxk.frameworks.ui.views\n# pack_local end 2026-12-03 19:27:11 rc=0\n")
        rc, d = go("post", base=bc)
        ck = {x["no"]: x for x in d["evidence"]["checklist"]}
        expect("post ⑭ 줄 추가 → FAIL(added 1)", rc == 1 and ck[14]["result"] == "FAIL"
               and d["evidence"]["line_set_equal"]["xkxk.frameworks.ui.shell"]["added"] == 1)
        expect("post ⑫ 허용 밖 NU 경고 → FAIL", ck[12]["result"] == "FAIL")
        rc, d = go("post", base=bc, since="2999-01-01T00:00:00+09:00")
        expect("--since 이후 증거 없음 → STALE FAIL", rc == 1 and "STALE" in d["evidence"]["checklist"][1]["detail"]["reason"])
    finally:
        shutil.rmtree(t, ignore_errors=True)
    print("one_zero_check self-test %s (%d 실패)" % ("PASS" if not fails else "FAIL", len(fails)))
    return 0 if not fails else 1


def main():
    a = parser().parse_args()
    if a.self_test:
        return self_test()
    if not a.q4 or not a.phase:
        print("--q4 와 --phase 가 필요하다", file=sys.stderr)
        return 2
    return run(a)


if __name__ == "__main__":
    sys.exit(main())
