# 다국어 검사(Q17) 측정 모듈 — 소스 걷기·C#/JS 주석 제거·axaml·cs·호스트 정적 문서에서 하드코딩 한글과 사용 키를 모은다
import glob
import os
import re

import host_identity  # 호스트 경로 단일 출처(check_i18n.py 가 tools 폴더를 sys.path 에 넣는다)
from check_i18n_rules import scan_item_templates, strip_product_names

HANGUL = re.compile(r"[가-힣ᄀ-ᇿ㄰-㆏]")
SKIP_DIRS = {"bin", "obj", "Diagnostics", "Localization", "node_modules", "wwwroot"}
SKIP_ATTRS = {"AutomationProperties.AutomationId", "x:Name", "Name", "Classes", "x:Key", "x:Class", "xmlns"}
# 개발자 전용 출력만 제외한다. AddLog·_log 는 화면 '로그' 패널에 그대로 보이므로 제외하지 않는다
# (lead 01:4x: MainViewModel.Compact.cs 의 AddLog 한글 2건을 이 목록이 통째로 건너뛰어 '0건'으로 오판 — WindowCommands._log 도 AddLog 위임).
LOG_CALL = re.compile(r"\b(Log|HostLog\.Write|Trace|Warn|WarnOnce|Console\.Write\w*|Debug\.\w+|RecordStep|SetText|SetMetric|TimeOperation|Op)\s*\(|Exception\s*\(|nameof\(")
# 사용자에게 보이는 호스트 정적 문서(웹 첫 화면·Android 리소스) — 셸 밖이라 사전을 못 쓰는 곳이 있어 '호스트' 로 따로 센다
# 위치는 host_identity 가 정본이다(UADR-0018 로 실행 프로젝트가 testbed 로 옮겨졌다). 경로 값은 영역 루트 기준 상대 경로라 root 아래에 이어 쓴다.
HOST_GLOBS = (
    host_identity.get("browser.wwwroot_src") + "/*.html",
    host_identity.get("browser.wwwroot_src") + "/*.js",
    host_identity.get("android.resources_dir") + "/values*/*.xml",
    host_identity.get("android.project_dir") + "/Properties/AndroidManifest.xml",
)
KEY_AXAML = re.compile(r"\{loc:Tr\s+(?:Key=)?([A-Za-z0-9_.\-]+)\s*\}")
KEY_CS = re.compile(r"""Loc\.(?:Tr\(\s*"([^"]+)"|Instance\[\s*"([^"]+)"\s*\])""")
ATTR = re.compile(r'([\w:.]+)\s*=\s*"([^"]*)"')
CS_STR = re.compile(r'\$?@?"((?:[^"\\\n]|\\.)*)"')

# 경로 단위 제외(root 기준 상대 경로, '/' 구분). Documents/Bench 는 진단+벤치 빌드(PdBench=true)에서만 컴파일되는 시험 도구이고,
# 남은 한글은 한글 렌더링·정렬·IME 검증용 시험 데이터다(odev-gc 요청·team-lead 지시, csproj 가 제품판에서 Documents\Bench\** 를 제거).
SKIP_PATHS = ("xkxk.frameworks.ui.testbed/Bench",)


def ui_hangul(s):
    """제품 이름(허용 목록)을 지운 뒤에도 한글이 남는가."""
    return bool(HANGUL.search(strip_product_names(s)))


def _skip_path(d, name):
    """d/name 의 끝부분이 SKIP_PATHS 중 하나와 같으면 제외(walk 의 root 가 영역 루트든 src 든 같게 동작)."""
    p = (d.replace(os.sep, "/").rstrip("/") + "/" + name)
    return any(p == s or p.endswith("/" + s) for s in SKIP_PATHS)


def walk(root, exts):
    for d, ds, fs in os.walk(root):
        ds[:] = [x for x in ds if x not in SKIP_DIRS and not _skip_path(d, x)]
        for f in fs:
            if os.path.splitext(f)[1] in exts:
                yield os.path.join(d, f)


def scan_axaml(path, hard, used, tpl_hits=None):
    text = re.sub(r"<!--.*?-->", "", open(path, encoding="utf-8-sig").read(), flags=re.S)
    if tpl_hits is not None:
        scan_item_templates(path, text, tpl_hits)
    for m in KEY_AXAML.finditer(text):
        used.append((path, text[:m.start()].count("\n") + 1, m.group(1)))
    for m in ATTR.finditer(text):
        if m.group(1) not in SKIP_ATTRS and ui_hangul(m.group(2)) and "{loc:Tr" not in m.group(2):
            hard.append((path, text[:m.start()].count("\n") + 1, "%s=\"%s\"" % (m.group(1), m.group(2)[:60])))
    for m in re.finditer(r">([^<>]+)<", text):
        if ui_hangul(m.group(1)):
            hard.append((path, text[:m.start()].count("\n") + 1, "본문 " + m.group(1).strip()[:60]))


def strip_cs_comments(text):
    """C# 주석(// · /// · /* */)을 공백으로 지운다(줄바꿈 유지 → 줄 번호 보존). 문자열·문자 리터럴 안의 // 는 건드리지 않는다."""
    out, i, n = [], 0, len(text)
    while i < n:
        c, nx = text[i], text[i + 1:i + 2]
        if c == "/" and nx == "/":
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i)); i = j
        elif c == "/" and nx == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(re.sub(r"[^\n]", " ", text[i:j])); i = j
        elif c == '"' or (c in "@$" and nx in '"@$'):
            j = i
            while j < n and text[j] in "@$":
                j += 1
            verbatim = "@" in text[i:j]
            j += 1  # 여는 따옴표
            while j < n:
                if verbatim and text[j] == '"' and text[j + 1:j + 2] == '"':
                    j += 2
                elif not verbatim and text[j] == "\\":
                    j += 2
                elif text[j] == '"' or (not verbatim and text[j] == "\n"):
                    j += 1
                    break
                else:
                    j += 1
            out.append(text[i:j]); i = j
        elif c == "'":
            m = re.match(r"'(?:\\.|[^'\\\n])*'", text[i:])
            j = i + (m.end() if m else 1)
            out.append(text[i:j]); i = j
        else:
            out.append(c); i += 1
    return "".join(out)


def scan_cs(path, hard, used):
    raw = open(path, encoding="utf-8-sig").read()
    # ③ 사용 키는 주석을 지운 코드에서만 찾는다 — 문서 주석 예시(TrExtension.cs 의 {loc:Tr chrome.tip.pin} 등) 오탐 방지(리드 00:4x)
    for i, cline in enumerate(strip_cs_comments(raw).split("\n"), 1):
        for m in KEY_CS.finditer(cline):
            used.append((path, i, m.group(1) or m.group(2)))
        for m in KEY_AXAML.finditer(cline):  # C# 문자열 안 마크업 확장 표기도 사용 키로 친다
            used.append((path, i, m.group(1)))
    for i, line in enumerate(raw.split("\n"), 1):
        code = line.split("//")[0] if '"' not in line.split("//")[0][-1:] else line
        s = line.strip()
        # 줄 끝 `// i18n-ok` 표시(의도적 예외)가 있는 줄은 건너뛴다
        if s.startswith(("//", "///", "*", "/*")) or "i18n-ok" in line or not ui_hangul(code):
            continue
        if LOG_CALL.search(code) or "AutomationId" in code:
            continue
        for m in CS_STR.finditer(code):
            if ui_hangul(m.group(1)):
                hard.append((path, i, m.group(1)[:60]))


def scan_hosts(root, hard):
    """측정: 호스트 정적 문서에서 주석(<!-- --> · //) 밖의 한글 줄을 모은다."""
    for pat in HOST_GLOBS:
        for f in glob.glob(os.path.join(root, pat)):
            text = re.sub(r"<!--.*?-->", "", open(f, encoding="utf-8-sig").read(), flags=re.S)
            if f.endswith(".js"):
                text = strip_cs_comments(text)  # JS 주석(// · /* */)도 C# 과 같은 규칙 — 줄바꿈 보존
            for i, line in enumerate(text.split("\n"), 1):
                code = line
                if re.search(r"\bconsole\.\w+\s*\(", code):  # 브라우저 개발자 콘솔 — 사용자 화면 아님
                    continue
                if ui_hangul(code) and "i18n-ok" not in line:
                    hard.append((f, i, "호스트 " + code.strip()[:60]))
