# B21 템플릿 소비 시험(template_smoke.py)의 판 대조·nupkg 확인·캐시 스냅숏·판정부 자체 시험(dotnet 없음) — template_smoke.py --self-test 가 부른다
import json
import os
import shutil
import tempfile
import zipfile

from template_smoke import (EXPECT_FILES, GEN_EXPECT, GEN_PACKAGE, GEN_SOURCE, TEMPLATE_ID, generated_info, judge, nuspec_info, rm_tree, snapshot, snapshot_diff, src_package_version,
                            template_package_version, template_ref_versions)

V = "0.1.0-alpha.1"
CSPROJ = """<Project Sdk="Microsoft.NET.Sdk">
  <ItemGroup>
    <PackageReference Include="Avalonia.Desktop" Version="12.1.4" />
    <PackageReference Include="xkxk.frameworks.ui.hosting.desktop" Version="%s" />
    <PackageReference Include="xkxk.frameworks.ui.views" Version="%s" />
  </ItemGroup>
</Project>"""
NUSPEC = """<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://schemas.microsoft.com/packaging/2013/05/nuspec.xsd"><metadata>
<id>%s</id><version>%s</version><packageTypes><packageType name="%s" /></packageTypes></metadata></package>"""


def make_nupkg(d, pid=TEMPLATE_ID, ver=V, ptype="Template", tj=True):
    p = os.path.join(d, "%s.%s.nupkg" % (pid, ver))
    with zipfile.ZipFile(p, "w") as z:
        z.writestr(pid + ".nuspec", NUSPEC % (pid, ver, ptype))
        z.writestr("content/xkxkui-app/Program.cs", "// x")
        if tj:
            z.writestr("content/xkxkui-app/.template.config/template.json", "{}")
    return p


def good_ev():
    return {"version_match": True, "nupkg_ok": True, "template_package_version": V, "src_package_version": V,
            "steps": [{"name": n, "rc": 0} for n in ("dotnet new install", "dotnet new xkxkui", "restore", "build")],
            "builds": [{"name": "restore", "rc": 0}, {"name": "build", "rc": 0}], "missing_files": [],
            "template_refs": {GEN_PACKAGE: V}, "generator": {"file": GEN_SOURCE, "missing_calls": [], "diagnostics": []},
            "template_cache_isolated": True, "isolation": {"user_cache_changed": []}}


def self_test():
    cases = []
    cases.append(("PackageVersion 읽기", src_package_version("<P><PackageVersion>%s</PackageVersion></P>" % V) == V))
    cases.append(("PackageVersion 없음 None", src_package_version("<P/>") is None))
    refs = template_ref_versions(CSPROJ % (V, V))
    cases.append(("견본 xkxk 참조 2개·Avalonia 제외", sorted(refs) == ["xkxk.frameworks.ui.hosting.desktop", "xkxk.frameworks.ui.views"]))
    cases.append(("견본 판 하나로 모임", template_package_version(refs) == V))
    cases.append(("견본 판 갈림 None", template_package_version(template_ref_versions(CSPROJ % (V, "1.0.0"))) is None))
    cases.append(("견본 xkxk 참조 없음 None", template_package_version({}) is None))
    d = tempfile.mkdtemp(prefix="tpl_selftest_")
    try:
        i = nuspec_info(make_nupkg(d))
        cases.append(("nupkg Template·template.json", i["id"] == TEMPLATE_ID and i["version"] == V and i["package_types"] == ["Template"]
                      and i["has_template_json"]))
        i = nuspec_info(make_nupkg(os.path.join(d), ver="9.9.9", ptype="Dependency", tj=False))
        cases.append(("nupkg 형식 다름 감지", i["package_types"] == ["Dependency"] and not i["has_template_json"]))
        s = os.path.join(d, "cache")
        os.makedirs(os.path.join(s, "dotnetcli"))
        with open(os.path.join(s, "dotnetcli", "templatecache.json"), "w") as f:
            f.write("{}")
        a = snapshot(s)
        cases.append(("스냅숏 같으면 변경 0", snapshot_diff(a, snapshot(s)) == []))
        with open(os.path.join(s, "dotnetcli", "templatecache.json"), "w") as f:
            f.write('{"x": 1}')
        with open(os.path.join(s, "new.json"), "w") as f:
            f.write("{}")
        cases.append(("스냅숏 변경·추가 감지", len(snapshot_diff(a, snapshot(s))) == 2))
        app = os.path.join(d, "app")
        os.makedirs(os.path.join(app, "obj", "g"))
        none = generated_info(app, "")
        cases.append(("생성 파일 없음 감지", none["file"] is None and none["missing_calls"] == GEN_EXPECT))
        with open(os.path.join(app, "obj", "g", GEN_SOURCE), "w", encoding="utf-8") as f:
            f.write("\n".join(GEN_EXPECT))
        got = generated_info(app, "warning XKUIGEN003: x")
        cases.append(("생성 호출 확인·진단 수집", got["missing_calls"] == [] and got["diagnostics"] == ["XKUIGEN003"]))
        cases.append(("작업 폴더 삭제 (0, 정리 PID 없음)", rm_tree(s) == (0, []) and not os.path.exists(s)))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    ok, why = judge(good_ev())
    cases.append(("정상 PASS", ok and why == []))
    for name, mut in (("판 불일치 FAIL", lambda e: e.update(version_match=False)),
                      ("nupkg 확인 실패 FAIL", lambda e: e.update(nupkg_ok=False)),
                      ("build rc 1 FAIL", lambda e: e["steps"][3].update(rc=1)),
                      ("생성 파일 누락 FAIL", lambda e: e.update(missing_files=[EXPECT_FILES[2]])),
                      ("캐시 격리 실패 FAIL", lambda e: e.update(template_cache_isolated=False)),
                      ("생성기 참조 없음 FAIL", lambda e: e.update(template_refs={})),
                      ("생성 파일 없음 FAIL", lambda e: e["generator"].update(file=None)),
                      ("등록 호출 누락 FAIL", lambda e: e["generator"].update(missing_calls=["x"])),
                      ("생성기 진단 FAIL", lambda e: e["generator"].update(diagnostics=["XKUIGEN003"])),
                      ("restore·build 기록 없음 FAIL", lambda e: e.update(builds=[]))):
        e = json.loads(json.dumps(good_ev()))
        mut(e)
        cases.append((name, not judge(e)[0]))
    fails = [n for n, r in cases if not r]
    for n, r in cases:
        print("  %s %s" % ("PASS" if r else "FAIL", n))
    print("template_smoke self-test cases=%d failed=%d result=%s" % (len(cases), len(fails), "PASS" if not fails else "FAIL"))
    return 0 if not fails else 1
