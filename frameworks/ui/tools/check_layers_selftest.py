#!/usr/bin/env python3
# 클라이언트 계층 정적 검사의 자체 시험 사례 모음 — check_layers.py --self-test 가 부른다(진양성·진음성 내장 사례, B24-3 분할)
"""check_layers.py 의 self_test 를 옮겨 온 모듈이다. 단독 실행하지 않는다(check_layers.py --self-test).
check_all 은 순환 import 를 피하려고 인자로 받는다. 사례를 더할 때 기대값은 위반 0(통과)·1 이상(위반) 두 갈래로만 본다.
"""
from check_layers_consumer import run_self_test as consumer_self_test


def self_test(rules, check_all):
    """규칙이 실제로 위반을 잡는지(진양성)와 주석·허용 경로를 건너뛰는지(진음성)를 내장 사례로 확인한다."""
    ok = "// 정상 헤더\nusing System;\n"
    src, tb, mcp = "src/", "testbed/xkxk.frameworks.ui.testbed/", "mcp/xkxk.frameworks.ui.mcp/"
    mcp_proj = lambda refs: "<!-- 헤더 -->\n<Project><ItemGroup>" + refs + "</ItemGroup></Project>\n"
    parts, tpl = rules["template_parts"]["contract"], src + "xkxk.frameworks.ui.views/T.axaml"
    part = lambda **kv: "// 헤더\n" + "".join(f'public const string {k} = "{v}";\n' for k, v in kv.items())
    base = {
        src + "xkxk.frameworks.ui/xkxk.frameworks.ui.csproj": '<!-- 헤더 -->\n<Project><PackageReference Include="Avalonia" Version="12.1.4" /></Project>\n',
        src + "xkxk.frameworks.ui.shell/xkxk.frameworks.ui.shell.csproj": '<!-- 헤더 -->\n<Project><ProjectReference Include="..\\xkxk.frameworks.ui\\xkxk.frameworks.ui.csproj" /></Project>\n',
        src + "xkxk.frameworks.ui.views/xkxk.frameworks.ui.views.csproj": '<!-- 헤더 -->\n<Project><ProjectReference Include="..\\xkxk.frameworks.ui.shell\\xkxk.frameworks.ui.shell.csproj" /></Project>\n',
        src + "xkxk.frameworks.ui.data/xkxk.frameworks.ui.data.csproj": '<!-- 헤더 -->\n<Project></Project>\n',
        parts: part(Prefix="PART_", Header="PART_Header", Pin="PART_PinButton"),
        tpl: '<!-- 헤더 -->\n<Border x:Name="PART_Header" />\n',
    }
    dock = "PART_PinButton".encode("utf-16-le") + b"\0\0"
    cases = [
        ("정상 기준", {}, 0),
        ("Ui→Shell using", {src + "xkxk.frameworks.ui/A.cs": "// 헤더\nusing xkxk.frameworks.ui.shell.Views;\n"}, 1),
        ("Ui→Shell 문자열 avares", {src + "xkxk.frameworks.ui/A.cs": '// 헤더\nvar u = "avares://xkxk.frameworks.ui.shell/x";\n'}, 1),
        ("Ui→Shell axaml", {src + "xkxk.frameworks.ui/A.axaml": '<!-- 헤더 -->\n<A xmlns:v="using:xkxk.frameworks.ui.shell.Views" />\n'}, 1),
        ("Ui→Data 코드", {src + "xkxk.frameworks.ui/A.cs": "// 헤더\nusing xkxk.frameworks.ui.data;\n"}, 1),
        ("Ui→Views 코드", {src + "xkxk.frameworks.ui/A.cs": "// 헤더\nusing xkxk.frameworks.ui.views;\n"}, 1),
        ("주석 안 언급은 통과", {src + "xkxk.frameworks.ui/A.cs": "// 헤더 xkxk.frameworks.ui.shell\nint a; // xkxk.frameworks.ui.views\n/* xkxk.frameworks.ui.data */\n"}, 0),
        ("Ui→Shell 프로젝트", {src + "xkxk.frameworks.ui/xkxk.frameworks.ui.csproj": '<!-- 헤더 -->\n<Project><PackageReference Include="Avalonia" Version="12.1.4" /><ProjectReference Include="..\\xkxk.frameworks.ui.shell\\xkxk.frameworks.ui.shell.csproj" /></Project>\n'}, 1),
        ("Ui 허용 밖 패키지", {src + "xkxk.frameworks.ui/xkxk.frameworks.ui.csproj": '<!-- 헤더 -->\n<Project><PackageReference Include="Avalonia" Version="12.1.4" /><PackageReference Include="Dock.Avalonia" Version="1" /></Project>\n'}, 1),
        ("Ui 빌드 전용 분석기 허용", {src + "xkxk.frameworks.ui/xkxk.frameworks.ui.csproj": '<!-- 헤더 -->\n<Project><PackageReference Include="Avalonia" Version="12.1.4" /><PackageReference Include="Microsoft.CodeAnalysis.PublicApiAnalyzers" Version="5.6.0" PrivateAssets="all" IncludeAssets="runtime; build; analyzers" /></Project>\n'}, 0),
        ("Ui PrivateAssets 없는 분석기 거부", {src + "xkxk.frameworks.ui/xkxk.frameworks.ui.csproj": '<!-- 헤더 -->\n<Project><PackageReference Include="Avalonia" Version="12.1.4" /><PackageReference Include="Microsoft.CodeAnalysis.PublicApiAnalyzers" Version="5.6.0" /></Project>\n'}, 1),
        ("Ui 패키지 버전 불일치", {src + "xkxk.frameworks.ui/xkxk.frameworks.ui.csproj": '<!-- 헤더 -->\n<Project><PackageReference Include="Avalonia" Version="12.0.0" /></Project>\n'}, 1),
        ("Shell→Views 프로젝트", {src + "xkxk.frameworks.ui.shell/xkxk.frameworks.ui.shell.csproj": '<!-- 헤더 -->\n<Project><ProjectReference Include="../xkxk.frameworks.ui.views/xkxk.frameworks.ui.views.csproj" /></Project>\n'}, 1),
        ("Shell→Views 코드", {src + "xkxk.frameworks.ui.shell/A.cs": "using xkxk.frameworks.ui.views;\n"}, 1),
        ("Shell 에 axaml", {src + "xkxk.frameworks.ui.shell/A.axaml": "<A />\n"}, 1),
        ("Data→Shell 코드", {src + "xkxk.frameworks.ui.data/A.cs": "// 헤더\nusing xkxk.frameworks.ui.shell.Docking;\n"}, 1),
        ("Views→Shell 허용", {src + "xkxk.frameworks.ui.views/xkxk.frameworks.ui.views.csproj": '<!-- 헤더 -->\n<Project><ProjectReference Include="..\\xkxk.frameworks.ui.shell\\xkxk.frameworks.ui.shell.csproj" /></Project>\n', src + "xkxk.frameworks.ui.views/A.cs": "// 헤더\nusing xkxk.frameworks.ui.shell.Views;\n"}, 0),
        ("Data→Avalonia 패키지", {src + "xkxk.frameworks.ui.data/xkxk.frameworks.ui.data.csproj": '<!-- 헤더 -->\n<Project><PackageReference Include="Avalonia" Version="12.1.4" /></Project>\n'}, 1),
        ("Data→Avalonia 코드", {src + "xkxk.frameworks.ui.data/A.cs": "// 헤더\nusing Avalonia.Controls;\n"}, 1),
        ("Data→Shell 프로젝트", {src + "xkxk.frameworks.ui.data/xkxk.frameworks.ui.data.csproj": '<!-- 헤더 -->\n<Project><ProjectReference Include="..\\xkxk.frameworks.ui.shell\\xkxk.frameworks.ui.shell.csproj" /></Project>\n'}, 1),
        ("신규 파일 301줄", {src + "xkxk.frameworks.ui/A.cs": ok + "\n" * 299}, 1),
        ("신규 파일 300줄 통과", {src + "xkxk.frameworks.ui/A.cs": ok + "\n" * 298}, 0),
        ("헤더 없음", {src + "xkxk.frameworks.ui/A.cs": "using System;\n"}, 1),
        ("영문 헤더", {src + "xkxk.frameworks.ui/A.cs": "// english only\n"}, 1),
        ("BOM 뒤 헤더 통과", {src + "xkxk.frameworks.ui/A.cs": "﻿// 정상 헤더\n"}, 0),
        ("Shell 기존 파일은 헤더 면제", {src + "xkxk.frameworks.ui.shell/A.cs": "using System;\n"}, 0),
        ("Shell 301줄", {src + "xkxk.frameworks.ui.shell/A.cs": "using System;\n" * 301}, 1),
        ("Shell 300줄 통과", {src + "xkxk.frameworks.ui.shell/A.cs": "using System;\n" * 300}, 0),
        ("Shell axaml 301줄", {src + "xkxk.frameworks.ui.shell/A.axaml": "\n" * 301}, 2),
        ("Shell PART_ 리터럴", {src + "xkxk.frameworks.ui.shell/A.cs": 'var n = "PART_Header";\n'}, 1),
        ("Shell 선택자 안 PART_", {src + "xkxk.frameworks.ui.shell/A.cs": 'var n = "#PART_Header";\n'}, 1),
        ("Shell 주석 PART_ 통과", {src + "xkxk.frameworks.ui.shell/A.cs": "// 템플릿 PART_Header\nint a;\n"}, 0),
        ("Shell 계약 상수 통과", {src + "xkxk.frameworks.ui.shell/A.cs": "var n = TemplateParts.Header;\n"}, 0),
        ("계약 파일 없음", {parts: None}, 1),
        ("계약 상수 없음", {parts: part(Prefix="PART_")}, 1),
        ("계약 값이 PART_ 아님", {parts: part(Header="Header")}, 1),
        ("계약 이름이 어디에도 없음", {parts: part(Ghost="PART_Ghost")}, 1),
        ("axaml 주석 안 정의는 불인정", {tpl: '<!-- 헤더 x:Name="PART_Header" -->\n<Border />\n'}, 1),
        ("axaml 선택자만 있으면 불인정", {tpl: '<!-- 헤더 -->\n<Style Selector="Border#PART_Header" />\n'}, 1),
        ("Name= 정의 통과", {tpl: '<!-- 헤더 -->\n<Border Name="PART_Header" />\n'}, 0),
        ("Testbed→프레임워크 허용·헤더 통과", {tb + "x.csproj": '<!-- 헤더 -->\n<Project><ProjectReference Include="..\\..\\src\\xkxk.frameworks.ui.shell\\xkxk.frameworks.ui.shell.csproj" /></Project>\n', tb + "A.cs": "// 헤더\\nusing xkxk.frameworks.ui.shell;\\n"}, 0),
        ("Testbed 헤더 없음", {tb + "A.cs": "using System;\\n"}, 1),
        ("Shell→Testbed 코드", {src + "xkxk.frameworks.ui.shell/A.cs": "using xkxk.frameworks.ui.testbed;\\n"}, 1),
        ("Views→Testbed 프로젝트", {src + "xkxk.frameworks.ui.views/xkxk.frameworks.ui.views.csproj": '<!-- 헤더 -->\n<Project><ProjectReference Include="..\\..\\testbed\\xkxk.frameworks.ui.testbed\\xkxk.frameworks.ui.testbed.csproj" /></Project>\n'}, 1),
        ("Dock 이름의 앞부분만 일치", {parts: part(Pin="PART_Pin")}, 1),
        # MCP 도구 층(B24-3, a21 §6.2): src_root 밖 path 층이 실제로 판정되는지 확인한다(규칙만 고치고 안 보는 거짓 통과 방지)
        ("Mcp→Avalonia 패키지", {mcp + "xkxk.frameworks.ui.mcp.csproj": mcp_proj('<PackageReference Include="Avalonia" Version="12.1.4" />')}, 1),
        ("Mcp→Shell 프로젝트", {mcp + "xkxk.frameworks.ui.mcp.csproj": mcp_proj('<ProjectReference Include="..\\..\\src\\xkxk.frameworks.ui.shell\\xkxk.frameworks.ui.shell.csproj" />')}, 1),
        ("Mcp→생성기·허용 패키지 통과", {mcp + "xkxk.frameworks.ui.mcp.csproj": mcp_proj('<ProjectReference Include="..\\..\\src\\xkxk.frameworks.ui.generators\\xkxk.frameworks.ui.generators.csproj" /><PackageReference Include="ModelContextProtocol" Version="2.4.0" /><PackageReference Include="Microsoft.Extensions.Hosting" Version="11.0.0" /><PackageReference Include="Microsoft.CodeAnalysis.CSharp" Version="5.0.0" />'), mcp + "A.cs": "// 헤더\nusing xkxk.frameworks.ui.generators;\nusing xkxk.frameworks.ui.mcp.Data;\n"}, 0),
        ("Shell→Mcp 프로젝트(역방향)", {src + "xkxk.frameworks.ui.shell/xkxk.frameworks.ui.shell.csproj": '<!-- 헤더 -->\n<Project><ProjectReference Include="..\\xkxk.frameworks.ui\\xkxk.frameworks.ui.csproj" /><ProjectReference Include="..\\..\\mcp\\xkxk.frameworks.ui.mcp\\xkxk.frameworks.ui.mcp.csproj" /></Project>\n'}, 1),
    ]
    failed = 0
    for name, extra, expected in cases:
        got = len(check_all({k: v for k, v in {**base, **extra}.items() if v is not None}, rules, dock))
        passed = (got > 0) == (expected > 0)
        failed += 0 if passed else 1
        print(f"{'ok  ' if passed else 'FAIL'} {name} 위반={got}")
    missing = check_all({}, rules)
    if len(missing) != 5:
        failed += 1
        print(f"FAIL 필수 프로젝트·계약 누락 위반={len(missing)}")
    no_dock = check_all(base, rules)
    if len(no_dock) != 1 or "Dock 패키지" not in no_dock[0]:
        failed += 1
        print(f"FAIL Dock 패키지 부재는 위반이어야 한다 위반={len(no_dock)}")
    failed += consumer_self_test(rules)
    print(f"self_test cases={len(cases) + 2} failed={failed}")
    return 0 if failed == 0 else 1
