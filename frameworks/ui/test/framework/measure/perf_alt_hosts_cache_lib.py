# 기준판 트리(git archive) 안에서 실행 프로젝트 폴더·데스크톱 실행 파일 이름을 찾는 보조 함수 — perf_alt_hosts_cache.py 에서 300줄 분할(D-102)
import glob
import json
import os
import re

# 기준판 트리 전용: host_identity 키, 그 키가 없는 옛 커밋(25c31b6 등)에서 실행 프로젝트를 찾을 대상 프레임워크
BASE_TFM = {"web": ("browser.project_dir", "net11.0-browser"), "fold5": ("android.project_dir", "net11.0-android"),
            "desktop": ("desktop.project_dir", "net11.0")}


def base_project_dir(tree, host):
    """기준판 트리 전용(현재판에는 쓰지 않는다). 트리 자신의 host_identity.json 키가 있으면 그 값,
    없으면(25c31b6 처럼 host_identity 이전 커밋) 트리의 src·testbed 에서 대상 프레임워크 + OutputType Exe 인 csproj 가 정확히 하나일 때 그 폴더."""
    ui = os.path.join(tree, "frameworks", "ui")
    key, tfm = BASE_TFM[host]
    hp = os.path.join(ui, "tools", "host_identity.json")
    rel = json.load(open(hp, encoding="utf-8-sig")).get(key) if os.path.exists(hp) else None
    if rel:
        d = os.path.join(ui, *rel.split("/"))
    else:
        hits = []
        for cp in glob.glob(os.path.join(ui, "src", "*", "*.csproj")) + glob.glob(os.path.join(ui, "testbed", "*", "*.csproj")):
            t = open(cp, encoding="utf-8-sig", errors="replace").read()
            if "<TargetFramework>%s</TargetFramework>" % tfm in t and re.search(r"<OutputType>(Win)?Exe</OutputType>", t):
                hits.append(os.path.dirname(cp))
        if len(hits) != 1:
            raise RuntimeError("기준판 %s 실행 프로젝트를 하나로 특정하지 못함: %s" % (tfm, hits))
        d = hits[0]
    if not os.path.isdir(d):
        raise RuntimeError("기준판 실행 프로젝트 폴더 없음: %s" % d)
    return d


def base_exe_name(tree, d):
    """기준판 트리 전용 데스크톱 실행 파일 이름. 트리의 host_identity desktop.exe_name, 없으면 csproj(정확히 1개)의 AssemblyName, 그것도 없으면 프로젝트 이름."""
    hp = os.path.join(tree, "frameworks", "ui", "tools", "host_identity.json")
    name = json.load(open(hp, encoding="utf-8-sig")).get("desktop.exe_name") if os.path.exists(hp) else None
    if name:
        return name
    cps = glob.glob(os.path.join(d, "*.csproj"))
    if len(cps) != 1:
        raise RuntimeError("기준판 데스크톱 csproj 를 하나로 특정하지 못함: %s" % cps)
    m = re.search(r"<AssemblyName>\s*([^<\s]+)\s*</AssemblyName>", open(cps[0], encoding="utf-8-sig", errors="replace").read())
    return (m.group(1) if m else os.path.splitext(os.path.basename(cps[0]))[0]) + ".exe"
