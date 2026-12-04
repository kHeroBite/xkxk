# 별별UI 로컬 피드(nupkg) 검사기 — 11개 패키지(라이브러리 8·템플릿·생성기·MCP 도구) id·판·nuspec 메타·내부 의존 판·lib dll·docs 동봉·셸 buildTransitive·템플릿·생성기 구성·Avalonia.Browser·시험대 패키지 부재·판 번호 드리프트를 판정한다(B17 D12·B23)
"""사용: pack_check.py <피드 폴더…> [--expect-version V] [--docs-root docs] [--root <영역 루트>] [--json <출력>] | --self-test
피드마다 ① 8개 `<id>.<V>.nupkg`·nuspec id/version/authors·description 한글 ② xkxk.* 내부 의존 같은 판 ③ `lib/<tfm>/<id>.dll`
④ xkxk.frameworks.ui 의 docs/ 집합(_repo 제외) = 저장소 docs, md 상대 링크 전부 패키지 안에서 해석, readme=docs/README.md
⑤ 셸 buildTransitive targets(_ILLinkSuppressions)·억제 XML ⑥ Avalonia.Browser 12.1.4-pd.1 존재·시험대/소비자 패키지 없음.
⑦ (B23) 템플릿·생성기 2개 — ①② 공통 nuspec 판정 + pack_check_b23.py(Template 형식·content/, 분석기 DLL 9·ko 위성·props·lib 없음). (B24) MCP 도구 1개 — pack_check_mcp.py(DotnetTool·명령 xkxkui-mcp·생성기 DLL·ko 위성).
전역: testbed props XkxkUiPackageVersion = src props PackageVersion = V. 종료코드 0 PASS·1 FAIL·2 입력 오류.
끝 줄: pack_check feeds=N packages=N docs=N links=N errors=N result=PASS|FAIL rc=N
"""
import argparse, json, os, posixpath, re, shutil, sys, tempfile, urllib.parse, zipfile  # noqa: E401
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pack_check_b23 as B23, pack_check_mcp as MC  # noqa: E401,E402 — 템플릿·생성기 판정(B23)·MCP 도구 판정(B24)

LIBS = ["xkxk.frameworks.ui" + s for s in ("", ".data", ".fonts", ".shell", ".views", ".hosting.desktop", ".hosting.browser", ".hosting.android")]
DOCS_PKG = "xkxk.frameworks.ui"
SHELL_PKG = "xkxk.frameworks.ui.shell"
SHELL_BT = ["buildTransitive/xkxk.frameworks.ui.shell.targets", "buildTransitive/ILLink.Suppressions.DataGrid.xml"]
BROWSER_PKG = "Avalonia.Browser.12.1.4-pd.1.nupkg"
TESTBED_PREFIX = "xkxk.frameworks.ui.testbed"
HANGUL = re.compile("[가-힣]")
LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
REF = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?([^\s>]+)>?")  # 참조 정의형 링크 [id]: 경로 (pack_docs_stage 도 재작성한다)
DEFAULT_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))


class InputError(Exception):  # 입력 오류(rc 2)
    pass


def prop(path, name):
    # props 파일에서 속성 값 하나를 읽는다(첫 정의)
    try:
        with open(path, encoding="utf-8-sig") as f:
            m = re.search(r"<%s(?:\s[^>]*)?>([^<]+)</%s>" % (name, name), f.read())
    except OSError as e:
        raise InputError(f"props 읽기 실패: {path} ({e})")
    if not m:
        raise InputError(f"{path} 에 {name} 없음")
    return m.group(1).strip()


def nuspec_of(z, pid):
    names = [n for n in z.namelist() if "/" not in n and n.lower().endswith(".nuspec")]
    if len(names) != 1:
        return None
    meta = next((c for c in ET.fromstring(z.read(names[0])) if c.tag.rsplit("}", 1)[-1] == "metadata"), None)
    if meta is None:
        return None
    out = {"deps": []}
    for c in meta.iter():
        k = c.tag.rsplit("}", 1)[-1]
        if k in ("id", "version", "authors", "description", "readme"):
            out[k] = (c.text or "").strip()
        elif k == "dependency":
            out["deps"].append((c.get("id", ""), c.get("version", "")))
    return out


def dep_ver(v):
    # NuGet 판 범위 '0.1.0-alpha.1' · '[0.1.0-alpha.1, )' 의 하한만 꺼낸다
    return v.strip().lstrip("[(").split(",")[0].strip().rstrip("])")


def md_links(text):
    # 코드 울타리(```) 안은 건너뛰고 마크다운 링크 대상만 모은다
    out, fence = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        if not fence:
            out += LINK.findall(line) + REF.findall(line)
    return out


def check_docs(z, docs_root, errs, stat):
    names = set(z.namelist())
    docs = {n for n in names if n.startswith("docs/") and not n.endswith("/")}
    repo = set()
    for base, _, files in os.walk(docs_root):
        for f in files:
            repo.add("docs/" + os.path.relpath(os.path.join(base, f), docs_root).replace(os.sep, "/"))
    body = {n for n in docs if not n.startswith("docs/_repo/")}
    stat["docs"] = len(docs)
    if not repo:
        errs.append(f"저장소 docs 가 비었다: {docs_root}")
    errs += [f"{DOCS_PKG}: docs 누락 {n}" for n in sorted(repo - body)[:5]]
    errs += [f"{DOCS_PKG}: 저장소에 없는 docs {n} (패키지 {len(body)} / 저장소 {len(repo)})" for n in sorted(body - repo)[:5]]
    dirs = {posixpath.dirname(n) for n in docs}
    for n in sorted(x for x in docs if x.lower().endswith(".md")):
        for raw in md_links(z.read(n).decode("utf-8-sig", "replace")):
            target = urllib.parse.unquote(raw.split("#", 1)[0])
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", raw) or raw.startswith("/") or not target:
                continue  # 외부 주소·절대 경로·같은 문서 앵커는 대상이 아니다
            stat["links"] += 1
            p = posixpath.normpath(posixpath.join(posixpath.dirname(n), target))
            if not (p in names or p in dirs or any(d.startswith(p + "/") for d in dirs)):
                errs.append(f"{DOCS_PKG}: {n} 의 링크 '{raw}' 를 패키지 안에서 찾지 못함")
    nus = nuspec_of(z, DOCS_PKG) or {}
    if nus.get("readme") != "docs/README.md" or "docs/README.md" not in names:
        errs.append(f"{DOCS_PKG}: readme 메타(docs/README.md) 없음 — 현재 '{nus.get('readme', '')}'")


def check_shell(z, errs):
    names = set(z.namelist())
    for n in SHELL_BT:
        try:
            ET.fromstring(z.read(n)) if n in names else errs.append(f"{SHELL_PKG}: {n} 없음")
        except ET.ParseError as e:
            errs.append(f"{SHELL_PKG}: {n} XML 오류 {e}")
    if SHELL_BT[0] in names and b"_ILLinkSuppressions" not in z.read(SHELL_BT[0]):
        errs.append(f"{SHELL_PKG}: targets 에 _ILLinkSuppressions 없음")


def check_feed(feed, ver, docs_root, stat):
    errs = []
    if not os.path.isdir(feed):
        raise InputError(f"피드 폴더 없음: {feed}")
    files = sorted(f for f in os.listdir(feed) if f.endswith(".nupkg"))
    errs += [f"시험대·소비자 패키지가 피드에 있다: {f}" for f in files if f.lower().startswith(TESTBED_PREFIX)]
    if BROWSER_PKG not in files:
        errs.append(f"{BROWSER_PKG} 없음")
    for pid in LIBS + list(B23.PKGS) + list(MC.PKGS):
        fn = f"{pid}.{ver}.nupkg"
        if fn not in files:
            errs.append(f"{fn} 없음")
            continue
        stat["packages"] += 1
        try:
            with zipfile.ZipFile(os.path.join(feed, fn)) as z:
                nus = nuspec_of(z, pid)
                if nus is None:
                    errs.append(f"{fn}: nuspec 없음·형식 오류")
                    continue
                if nus.get("id") != pid or nus.get("version") != ver:
                    errs.append(f"{fn}: nuspec id/version {nus.get('id')}/{nus.get('version')} ≠ {pid}/{ver}")
                if not nus.get("authors"):
                    errs.append(f"{fn}: authors 비어 있음")
                if not HANGUL.search(nus.get("description", "")):
                    errs.append(f"{fn}: description 에 한글 없음")
                for did, dv in nus["deps"]:
                    if did.lower().startswith("xkxk.") and dep_ver(dv) != ver:
                        errs.append(f"{fn}: 내부 의존 {did} 판 {dv} ≠ {ver}")
                if pid in B23.PKGS or pid in MC.PKGS:
                    (B23 if pid in B23.PKGS else MC).check(z, pid, fn, nus, errs)
                elif not any(re.fullmatch(r"lib/[^/]+/%s\.dll" % re.escape(pid), n) for n in z.namelist()):
                    errs.append(f"{fn}: lib/<tfm>/{pid}.dll 없음")
                if pid == DOCS_PKG:
                    check_docs(z, docs_root, errs, stat)
                if pid == SHELL_PKG:
                    check_shell(z, errs)
        except (zipfile.BadZipFile, ET.ParseError) as e:
            errs.append(f"{fn}: 열 수 없음 {e}")
    return errs


def run(feeds, ver, docs_root, root, json_out=None, quiet=False):
    stat = {"packages": 0, "docs": 0, "links": 0}
    report = {"feeds": {}, "errors": []}
    try:
        src_ver = prop(os.path.join(root, "src", "Directory.Build.props"), "PackageVersion")
        tb_ver = prop(os.path.join(root, "testbed", "Directory.Build.props"), "XkxkUiPackageVersion")
        ver = ver or src_ver
        if not feeds:
            raise InputError("피드 폴더를 하나 이상 주어야 한다")
        if not os.path.isdir(docs_root):
            raise InputError(f"docs 폴더 없음: {docs_root}")
        if src_ver != tb_ver or src_ver != ver:
            report["errors"].append(f"판 드리프트: src PackageVersion {src_ver} / testbed XkxkUiPackageVersion {tb_ver} / 기대 {ver}")
        for feed in feeds:
            e = check_feed(feed, ver, docs_root, stat)
            report["feeds"][feed] = {"errors": e}
            report["errors"] += [f"[{os.path.basename(os.path.normpath(feed))}] {x}" for x in e]
        rc = 1 if report["errors"] else 0
    except InputError as e:
        report["errors"].append(str(e))
        rc = 2
    report.update(stat, rc=rc, version=ver)
    if not quiet:
        print("".join("  FAIL " + x + "\n" for x in report["errors"]), end="")
        print(f"pack_check feeds={len(feeds)} packages={stat['packages']} docs={stat['docs']} links={stat['links']} "
              f"errors={len(report['errors'])} result={'PASS' if rc == 0 else 'FAIL'} rc={rc}")
    if json_out:
        _w(os.path.abspath(json_out), json.dumps(report, ensure_ascii=False, indent=1))
    return rc, report["errors"]


# ---- 자체 시험(양성·음성) ----
V = "0.1.0-alpha.1"


def _nuspec(pid, ver=V, desc="별별UI 시험 패키지", deps=(), readme=None, authors="xkxk"):
    d = "".join(f'<dependency id="{i}" version="{v}" />' for i, v in deps)
    r = f"<readme>{readme}</readme>" if readme else ""
    return (f'<?xml version="1.0"?><package xmlns="http://schemas.microsoft.com/packaging/2013/05/nuspec.xsd"><metadata>'
            f"<id>{pid}</id><version>{ver}</version><authors>{authors}</authors><description>{desc}</description>{r}"
            f'<dependencies><group targetFramework="net11.0">{d}</group></dependencies></metadata></package>')


def _w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _make_root(base, tb_ver=V):
    _w(os.path.join(base, "src", "Directory.Build.props"), f"<Project><PropertyGroup><PackageVersion>{V}</PackageVersion></PropertyGroup></Project>")
    _w(os.path.join(base, "testbed", "Directory.Build.props"),
       f"<Project><PropertyGroup><XkxkUiPackageVersion>{tb_ver}</XkxkUiPackageVersion></PropertyGroup></Project>")
    docs = {"README.md": "# 별별UI\n[API](api/README.md) [원칙](_repo/docs/standards/02.md) [웹](https://x.y) [절](#a)\n"
                         "```\n[코드 안](없는파일.md)\n```\n",
            "api/README.md": "[위](../README.md#top) [폴더](./) [참조][r]\n\n[r]: ../_repo/docs/standards/02.md\n"}
    for k, v in docs.items():
        _w(os.path.join(base, "docs", k), v)
    return docs


def _make_feed(feed, docs, mut=""):
    os.makedirs(feed)
    B23.make(feed, V, _nuspec, mut)
    MC.make(feed, V, _nuspec, mut)
    for extra in [BROWSER_PKG] * (mut != "no_browser") + [f"{TESTBED_PREFIX}.consumer.{V}.nupkg"] * (mut == "testbed_pkg"):
        _w(os.path.join(feed, extra), "")
    for pid in LIBS:
        if mut == "missing_lib" and pid == "xkxk.frameworks.ui.views":
            continue
        with zipfile.ZipFile(os.path.join(feed, f"{pid}.{V}.nupkg"), "w") as z:
            deps = [("xkxk.frameworks.ui.data", "0.1.0-alpha.0" if mut == "dep_ver" else V), ("Avalonia", "12.1.4")]
            z.writestr(f"{pid}.nuspec", _nuspec(
                pid, ver="0.1.0-alpha.9" if mut == "nuspec_ver" and pid == SHELL_PKG else V,
                desc="UI framework" if mut == "no_hangul" and pid == SHELL_PKG else "별별UI 시험 패키지",
                deps=deps if pid != "xkxk.frameworks.ui.data" else [],
                readme=None if mut == "no_readme" else ("docs/README.md" if pid == DOCS_PKG else None)))
            if not (mut == "no_dll" and pid == SHELL_PKG):
                z.writestr(f"lib/net11.0/{pid}.dll", b"MZ")
            if pid == DOCS_PKG:
                for k, v in docs.items():
                    if mut == "docs_missing" and k == "api/README.md":
                        continue
                    if mut == "bad_link" and k == "api/README.md":
                        v += "[깨짐]: ../없음.md\n"  # 참조 정의형 깨진 링크도 잡아야 한다
                    z.writestr("docs/" + k, v)
                z.writestr("docs/_repo/docs/standards/02.md", "# 원칙\n")
            if pid == SHELL_PKG:
                if mut != "no_targets":
                    z.writestr(SHELL_BT[0], "<Project><ItemGroup><_ILLinkSuppressions Include=\"a.xml\" /></ItemGroup></Project>")
                z.writestr(SHELL_BT[1], "<linker><broken>" if mut == "bad_xml" else "<linker />")


def self_test():
    # (변형, 시험대 props 판, 기대 rc, 첫 오류에 있어야 할 낱말 — 음성 사례가 엉뚱한 이유로 실패해도 통과하지 않게, 이름)
    cases = [("", V, 0, "", "정상 피드(_repo 링크·외부 링크·앵커·코드 울타리 무시)"),
             ("missing_lib", V, 1, "views.0.1.0-alpha.1.nupkg 없음", "라이브러리 nupkg 누락"),
             ("nuspec_ver", V, 1, "nuspec id/version", "nuspec 판 불일치"), ("no_hangul", V, 1, "한글 없음", "description 한글 없음"),
             ("dep_ver", V, 1, "내부 의존", "내부 의존 판 불일치"), ("no_dll", V, 1, ".dll 없음", "lib dll 누락"),
             ("docs_missing", V, 1, "docs 누락", "docs 파일 누락"), ("bad_link", V, 1, "'../없음.md'", "docs 상대 링크 깨짐"),
             ("no_readme", V, 1, "readme 메타", "readme 메타 없음"), ("no_targets", V, 1, "shell.targets 없음", "셸 targets 없음"),
             ("bad_xml", V, 1, "XML 오류", "셸 억제 XML 깨짐"), ("no_browser", V, 1, BROWSER_PKG, "Avalonia.Browser 없음"),
             ("testbed_pkg", V, 1, "시험대·소비자 패키지", "시험대·소비자 패키지 존재"),
             ("", "0.1.0-alpha.0", 1, "판 드리프트", "시험대 props 판 드리프트"), ("no_feed", V, 2, "피드 폴더 없음", "피드 폴더 없음(입력 오류)")]
    cases += [(m, V, want, word, name) for m, want, word, name in B23.CASES + MC.CASES]
    fails = 0
    for i, (mut, tb_ver, want, word, name) in enumerate(cases, 1):
        base = tempfile.mkdtemp(prefix="pack_check_st_")
        try:
            docs = _make_root(base, tb_ver)
            feed = os.path.join(base, "feed")
            if mut != "no_feed":
                _make_feed(feed, docs, mut)
            got, errs = run([feed], V, os.path.join(base, "docs"), base, quiet=True)
        finally:
            shutil.rmtree(base, ignore_errors=True)
        ok = got == want and ((errs and word in errs[0]) if word else not errs)
        fails += 0 if ok else 1
        print(f"  {'PASS' if ok else 'FAIL'} {i:02d} {name}: rc={got} 기대={want} 첫 오류={errs[0] if errs else '-'}")
    print(f"pack_check self-test cases={len(cases)} failed={fails} result={'PASS' if fails == 0 else 'FAIL'}")
    return 0 if fails == 0 else 1


def main(argv):
    ap = argparse.ArgumentParser(description="별별UI 로컬 피드 nupkg 검사기(B17 D12)")
    ap.add_argument("feeds", nargs="*")
    ap.add_argument("--expect-version")
    ap.add_argument("--docs-root")
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--json")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    docs_root = a.docs_root or "docs"
    if not os.path.isabs(docs_root):
        docs_root = os.path.join(a.root, docs_root)
    return run(a.feeds, a.expect_version, docs_root, a.root, a.json)[0]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
