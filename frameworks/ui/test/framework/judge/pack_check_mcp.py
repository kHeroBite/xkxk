# pack_check B24 확장 — MCP 도구 패키지(xkxk.frameworks.ui.mcp, dotnet tool) 내용 판정과 자체 시험용 합성 패키지(a21 §6.1)
"""pack_check.py 가 불러 쓴다. 라이브러리 8개·템플릿·생성기 판정은 바꾸지 않고 MCP 도구 패키지 1개를 더한다.
mcp — nuspec packageTypes 에 DotnetTool, tools/net11.0/any/DotnetToolSettings.xml 의 Command Name = xkxkui-mcp,
      tools/net11.0/any/ 아래 진입 DLL·생성기 DLL·생성기 ko 위성 어셈블리, lib/ 없음.
판 번호(nuspec version = 다른 패키지와 같은 판)·id·authors·description 한글·xkxk 내부 의존 판은 pack_check.check_feed 공통 판정이 한다.
"""
import xml.etree.ElementTree as ET

MCP = "xkxk.frameworks.ui.mcp"
PKGS = (MCP,)
COMMAND = "xkxkui-mcp"
TOOL_DIR = "tools/net11.0/any/"
SETTINGS = TOOL_DIR + "DotnetToolSettings.xml"
NEED = (TOOL_DIR + MCP + ".dll", TOOL_DIR + "xkxk.frameworks.ui.generators.dll", TOOL_DIR + "ko/xkxk.frameworks.ui.generators.resources.dll")


def package_types(z):
    """nuspec metadata 의 packageType 이름 목록."""
    nus = [n for n in z.namelist() if "/" not in n and n.lower().endswith(".nuspec")]
    if len(nus) != 1:
        return []
    return [c.get("name", "") for c in ET.fromstring(z.read(nus[0])).iter() if c.tag.rsplit("}", 1)[-1] == "packageType"]


def check(z, pid, fn, nus, errs):
    """MCP 도구 패키지 하나를 판정해 errs 에 더한다(z 는 열린 nupkg, nus 는 pack_check.nuspec_of 결과)."""
    names = set(z.namelist())
    types = package_types(z)
    if "DotnetTool" not in types:
        errs.append(f"{fn}: packageType DotnetTool 없음 — 현재 {types}")
    if SETTINGS not in names:
        errs.append(f"{fn}: {SETTINGS} 없음")
    else:
        try:
            commands = [c.get("Name", "") for c in ET.fromstring(z.read(SETTINGS)).iter() if c.tag == "Command"]
        except ET.ParseError as e:
            commands = []
            errs.append(f"{fn}: {SETTINGS} XML 오류 {e}")
        if commands != [COMMAND]:
            errs.append(f"{fn}: ToolCommandName 이 {COMMAND} 가 아님 — 현재 {commands}")
    errs += [f"{fn}: {n} 없음" for n in NEED if n not in names]
    if any(n.startswith("lib/") for n in names):
        errs.append(f"{fn}: lib/ 가 있다(도구 패키지는 tools/ 에만 둔다)")


# ---- 자체 시험용 합성 패키지 ----
SETTINGS_OK = ('<?xml version="1.0" encoding="utf-8"?><DotNetCliTool Version="1"><Commands>'
               '<Command Name="xkxkui-mcp" EntryPoint="xkxk.frameworks.ui.mcp.dll" Runner="dotnet" /></Commands></DotNetCliTool>')
CASES = [("mcp_missing", 1, "mcp.", "MCP nupkg 누락"), ("mcp_type", 1, "packageType DotnetTool", "MCP packageType 없음"),
         ("mcp_command", 1, "ToolCommandName", "MCP 명령 이름 다름"), ("mcp_settings", 1, "DotnetToolSettings.xml 없음", "MCP 도구 설정 없음"),
         ("mcp_gen", 1, "generators.dll 없음", "MCP 안 생성기 DLL 없음"), ("mcp_sat", 1, "resources.dll 없음", "MCP 안 생성기 ko 위성 없음"),
         ("mcp_ver", 1, "nuspec id/version", "MCP 판 불일치"), ("mcp_lib", 1, "lib/ 가 있다", "MCP lib/ 존재")]


def make(feed, ver, nuspec, mut):
    """합성 피드에 MCP 도구 nupkg 를 쓴다(mut 로 결함 하나를 넣는다). nuspec 은 pack_check._nuspec."""
    import os
    import zipfile
    if mut == "mcp_missing":
        return
    with zipfile.ZipFile(os.path.join(feed, f"{MCP}.{ver}.nupkg"), "w") as z:
        x = nuspec(MCP, ver="0.0.9" if mut == "mcp_ver" else ver)
        if mut != "mcp_type":
            x = x.replace("</metadata>", '<packageTypes><packageType name="DotnetTool" /></packageTypes></metadata>')
        z.writestr(f"{MCP}.nuspec", x)
        if mut != "mcp_settings":
            z.writestr(SETTINGS, SETTINGS_OK.replace(COMMAND, "xkxkui") if mut == "mcp_command" else SETTINGS_OK)
        for n in NEED:
            if not (mut == "mcp_gen" and n.endswith("generators.dll") or mut == "mcp_sat" and n.endswith("resources.dll")):
                z.writestr(n, b"MZ")
        if mut == "mcp_lib":
            z.writestr(f"lib/net11.0/{MCP}.dll", b"MZ")
