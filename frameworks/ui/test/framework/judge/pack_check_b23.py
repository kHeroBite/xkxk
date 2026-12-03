# pack_check B23 확장 — 템플릿·생성기 패키지 내용 판정과 자체 시험용 합성 패키지(a20 §5·§9.11, AC-1330 권장④ 10개 판정)
"""pack_check.py 가 불러 쓴다. 라이브러리 8개(pack_check.LIBS) 판정은 바꾸지 않고 아래 2개를 더해 10개를 판정한다.
templates  — nuspec packageTypes 에 Template, content/ 아래 .template.config/template.json(JSON) 1개 이상, lib/ 없음
generators — analyzers/dotnet/cs/ DLL 9개(정확히 같은 집합)·ko 위성 1개, build·buildTransitive props(XML,
             *.xkxkui.json AdditionalFiles·CompilerVisibleProperty RootNamespace·XkxkUiManifestMode), developmentDependency=true,
             의존 0, lib/ 없음
공통 nuspec 판정(id·version·authors·description 한글·xkxk 내부 의존 같은 판)은 pack_check.check_feed 가 10개 모두에 한다."""
import json
import re
import xml.etree.ElementTree as ET

TEMPLATES = "xkxk.frameworks.ui.templates"
GENERATORS = "xkxk.frameworks.ui.generators"
PKGS = (TEMPLATES, GENERATORS)
GEN_DIR = "analyzers/dotnet/cs/"
GEN_DLLS = frozenset(GEN_DIR + n + ".dll" for n in (
    GENERATORS, "System.Text.Json", "Microsoft.Bcl.AsyncInterfaces", "System.Buffers", "System.Memory", "System.Numerics.Vectors",
    "System.Runtime.CompilerServices.Unsafe", "System.Text.Encodings.Web", "System.Threading.Tasks.Extensions"))
GEN_SAT = GEN_DIR + "ko/" + GENERATORS + ".resources.dll"
GEN_PROPS = ("build/" + GENERATORS + ".props", "buildTransitive/" + GENERATORS + ".props")
PROPS_NEED = ("*.xkxkui.json", "AdditionalFiles", 'CompilerVisibleProperty Include="RootNamespace"', 'CompilerVisibleProperty Include="XkxkUiManifestMode"')


def meta(z):
    """nuspec metadata 의 packageType 이름 목록·developmentDependency 값."""
    nus = [n for n in z.namelist() if "/" not in n and n.lower().endswith(".nuspec")]
    types, dev = [], None
    if len(nus) == 1:
        for c in ET.fromstring(z.read(nus[0])).iter():
            k = c.tag.rsplit("}", 1)[-1]
            if k == "packageType":
                types.append(c.get("name", ""))
            elif k == "developmentDependency":
                dev = (c.text or "").strip().lower()
    return types, dev


def check(z, pid, fn, nus, errs):
    """템플릿·생성기 패키지 하나를 판정해 errs 에 더한다(z 는 열린 nupkg, nus 는 pack_check.nuspec_of 결과)."""
    names = set(z.namelist())
    if any(n.startswith("lib/") for n in names):
        errs.append(f"{fn}: lib/ 가 있다(빌드 출력이 들어가면 안 된다)")
    types, dev = meta(z)
    if pid == TEMPLATES:
        if "Template" not in types:
            errs.append(f"{fn}: packageType Template 없음 — 현재 {types}")
        tj = sorted(n for n in names if n.startswith("content/") and n.endswith("/.template.config/template.json"))
        if not tj:
            errs.append(f"{fn}: content/ 아래 .template.config/template.json 없음")
        for n in tj:
            try:
                json.loads(z.read(n).decode("utf-8-sig"))
            except ValueError as e:
                errs.append(f"{fn}: {n} JSON 오류 {e}")
        return
    dlls = {n for n in names if n.startswith(GEN_DIR) and n.count("/") == 3 and n.lower().endswith(".dll")}
    errs += [f"{fn}: 분석기 DLL 누락 {n}" for n in sorted(GEN_DLLS - dlls)]
    errs += [f"{fn}: 분석기 DLL 목록 밖 {n}" for n in sorted(dlls - GEN_DLLS)]
    if GEN_SAT not in names:
        errs.append(f"{fn}: ko 위성 어셈블리 {GEN_SAT} 없음")
    for n in GEN_PROPS:
        if n not in names:
            errs.append(f"{fn}: {n} 없음")
            continue
        try:
            ET.fromstring(z.read(n))
        except ET.ParseError as e:
            errs.append(f"{fn}: {n} XML 오류 {e}")
            continue
        text = re.sub(r"\s+", " ", z.read(n).decode("utf-8-sig", "replace"))
        errs += [f"{fn}: {n} 에 '{w}' 없음" for w in PROPS_NEED if w not in text]
    if dev != "true":
        errs.append(f"{fn}: developmentDependency=true 아님 — 현재 {dev}")
    if nus.get("deps"):
        errs.append(f"{fn}: 의존이 있다 {nus['deps'][:3]} (분석기 패키지는 의존 0)")


# ---- 자체 시험용 합성 패키지 ----
PROPS_OK = ('<Project><ItemGroup><AdditionalFiles Include="$(MSBuildProjectDirectory)/**/*.xkxkui.json" />'
            '<CompilerVisibleProperty Include="RootNamespace" /><CompilerVisibleProperty Include="XkxkUiManifestMode" /></ItemGroup></Project>')
CASES = [("tpl_missing", 1, "templates.", "템플릿 nupkg 누락"), ("tpl_type", 1, "packageType Template", "템플릿 packageType 없음"),
         ("tpl_json", 1, "template.json 없음", "템플릿 template.json 없음"), ("tpl_bad_json", 1, "JSON 오류", "템플릿 template.json 깨짐"),
         ("gen_missing", 1, "generators.", "생성기 nupkg 누락"), ("gen_dll", 1, "분석기 DLL 누락", "생성기 의존 DLL 누락"),
         ("gen_extra_dll", 1, "분석기 DLL 목록 밖", "생성기 DLL 목록 밖"), ("gen_sat", 1, "ko 위성", "생성기 ko 위성 없음"),
         ("gen_bt", 1, "buildTransitive/", "생성기 buildTransitive props 없음"), ("gen_props", 1, "CompilerVisibleProperty", "생성기 props 내용 빠짐"),
         ("gen_lib", 1, "lib/ 가 있다", "생성기 lib/ 존재"), ("gen_dev", 1, "developmentDependency", "생성기 developmentDependency 아님"),
         ("gen_dep", 1, "의존이 있다", "생성기 의존 있음")]


def make(feed, ver, nuspec, mut):
    """합성 피드에 템플릿·생성기 nupkg 를 쓴다(mut 로 결함 하나를 넣는다). nuspec 은 pack_check._nuspec."""
    import os
    import zipfile
    for pid in PKGS:
        if mut == ("tpl_missing" if pid == TEMPLATES else "gen_missing"):
            continue
        with zipfile.ZipFile(os.path.join(feed, f"{pid}.{ver}.nupkg"), "w") as z:
            deps = [("Avalonia", "12.1.4")] if mut == "gen_dep" and pid == GENERATORS else []
            x = nuspec(pid, ver=ver, deps=deps)
            if pid == TEMPLATES and mut != "tpl_type":
                x = x.replace("</metadata>", '<packageTypes><packageType name="Template" /></packageTypes></metadata>')
            if pid == GENERATORS and mut != "gen_dev":
                x = x.replace("</metadata>", "<developmentDependency>true</developmentDependency></metadata>")
            z.writestr(f"{pid}.nuspec", x)
            if pid == TEMPLATES:
                if mut != "tpl_json":
                    z.writestr("content/content/app/.template.config/template.json", "{" if mut == "tpl_bad_json" else '{"shortName":"x"}')
                z.writestr("content/content/app/Program.cs", "// x")
                continue
            for n in sorted(GEN_DLLS - ({GEN_DIR + "System.Memory.dll"} if mut == "gen_dll" else set())):
                z.writestr(n, b"MZ")
            if mut == "gen_extra_dll":
                z.writestr(GEN_DIR + "Microsoft.CodeAnalysis.dll", b"MZ")
            if mut != "gen_sat":
                z.writestr(GEN_SAT, b"MZ")
            for n in GEN_PROPS:
                if not (mut == "gen_bt" and n.startswith("buildTransitive/")):
                    z.writestr(n, PROPS_OK.replace("XkxkUiManifestMode", "X") if mut == "gen_props" else PROPS_OK)
            if mut == "gen_lib":
                z.writestr(f"lib/netstandard2.0/{pid}.dll", b"MZ")
