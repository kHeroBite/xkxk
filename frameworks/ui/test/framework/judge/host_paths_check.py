# test·tools 의 실행 호스트 정체성 리터럴 하드코딩과 저장소 밖을 가리키는 상대경로 고정을 찾는 판정기
"""정체성 리터럴(실행 파일·패키지·데이터 폴더·경로)이나 `..` 상대경로 고정이 허용 목록 밖에 있으면 rc=1.

사용: python3 -B test/framework/judge/host_paths_check.py [--report] [--self-test]
  (기본)      본 검사. 정체성은 test·tools, 상대경로(UTODO-0096)는 test·tools·src·testbed. 검출 rc=1, 없으면 rc=0.
  --report    정체성 리터럴이 검출된 모든 경로(허용 포함, 라이브러리 경로 제외)를 영역 루트 기준 1줄 1경로로 출력.
  --self-test 가짜 트리로 검출·허용·제외 양방향을 확인.
"""
import ast
import os
import re
import sys
import tempfile
import shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SCAN_DIRS = ("test", "tools")
SELF_REL = "test/framework/judge/host_paths_check.py"  # 검출 규칙 정의 파일 자신은 제외
EXCLUDE_DIRS = {"bin", "obj", "logs", "archive", "__pycache__"}

# 정체성 리터럴 규칙 R1~R5 (계획서 rg 패턴 P2 와 동일)
PATTERNS = [
    r"xkxk\.frameworks\.ui(?![.\w])",                                   # R1 패키지·접두
    r"xkxk\.frameworks\.ui\.(desktop|browser|android)(?!\w)",           # R2 실행 프로젝트·exe 이름
    r"[\"']xkxk[\"']\s*,\s*[\"']frameworks[\"']",                       # R3 데이터 폴더 세그먼트
    r"xkxk[\\/]+frameworks[\\/]+ui",                                    # R4 경로
    r"frameworks[\\/]+ui[\\/]+testbed",                                 # R5 시험대 경로
]
REGEX = re.compile("|".join("(?:%s)" % p for p in PATTERNS))

# 순수 UI 라이브러리(xkxk.frameworks.ui) 자체의 소스 경로·이름이라 검출 규칙에서 제외(라이브러리 경로 6)
LIB_PATHS = {
    "test/desktop/judge/dense_wheel_check.py",
    "test/desktop/judge/scan_hardcoded_colors.py",
    "test/desktop/judge/title_tab_width_check.py",
    "tools/check_layers.py",
    "tools/check_tour_catalog_rules.py",
    "tools/classify_layers_overrides.json",
    # B11-2: 레이어 검사 규칙·분류기는 프로젝트 이름·소스 폴더(xkxk.frameworks.ui, src/xkxk.frameworks.ui/)를 다루는 것이 목적이다.
    # 실측 매칭이 R1(패키지·접두 = 프로젝트 이름) 뿐이고 R2~R5(실행 파일·데이터 폴더·시험대 경로)는 0건이라 정체성 값이 아니다.
    "tools/check_layers_rules.json",
    "tools/classify_layers.py",
    # B11-2: 같은 근거(실측 R1 만, R2~R5 0건). pcaway_gate.py 는 라이브러리 소스 폴더 src/xkxk.frameworks.ui/ 경로,
    # inspect_specs_ui28.json 은 문서 점검 문구의 라이브러리 이름이다.
    "test/desktop/judge/pcaway_gate.py",
    "test/desktop/judge/inspect_specs_ui28.json",
    # B17: 패키지 id(라이브러리 이름)만 다룬다. 실측 R1 만, R2~R5 0건(pack_check.py 4·21·22행, pack_local.sh 21·108행).
    "test/framework/judge/pack_check.py",
    "tools/pack_local.sh",
}

# 허용 목록: 경로 -> 사유 (B11-3 끝에 해당 항목 제거)
ALLOW = {
    "tools/host_identity.json": "값 단일 출처",
    "test/desktop/judge/judge_session.py": "주석·도움말·증거 문자열",
    "test/desktop/measure/h15_binding_check.py": "주석·도움말·증거 문자열",
    "test/desktop/measure/retest_remote_z.py": "주석·도움말·증거 문자열",
    "test/web/measure/web_input_scale_probe.py": "주석·도움말·증거 문자열",
    "tools/q9_product_allowlist.json": "제품판 허용 목록 고정 데이터",
    "test/framework/judge/consumer_docs_selftest.py": "고정 시험 문자열",
    "test/framework/contract/HostingIdentityChecks.cs": "AppDataFolder.UseSegments 계약 시험 고정 기대값(기본 xkxk/frameworks/ui·입력 testbed 세그먼트, AC-301·308)",
    "test/framework/contract/HostOptionsChecks.cs": "빌더 옵션 ApplicationId 계약 시험 고정값",
    "tools/check_assembly_closure.py": "어셈블리 이름 접두 폐포 검사",
    "test/mobile/judge/c5_splash_judge.py": "logcat 표본 고정 시험 문자열",
    "test/mobile/measure/retest_android_pcaway_splash.py": "logcat 표본 고정 시험 문자열",
    "test/mobile/measure/retest_panel_feature_on.py": "docstring",
    "test/web/w24_snap_assist.py": "docstring·저장소 경로 거부 규칙(데이터 폴더 아님)",
    "tools/check_tour_catalog.py": "docstring",
    "tools/build_lock.sh": "주석(공유 라이브러리 이름 나열)",
}


def texts(root, dirs, skip=(), ext=""):
    """검사 대상 텍스트 파일의 (상대 경로(POSIX), 절대 경로, 내용). 제외 폴더·숨김·바이너리는 뺀다."""
    for top in dirs:
        for dp, dns, fns in os.walk(os.path.join(root, top)):
            dns[:] = [d for d in dns if d not in EXCLUDE_DIRS and not d.startswith(".")]
            for fn in fns:
                full = os.path.join(dp, fn)
                rel = os.path.relpath(full, root).replace(os.sep, "/")
                if fn.startswith(".") or not fn.endswith(ext) or rel in skip or rel == SELF_REL:
                    continue
                try:
                    with open(full, "rb") as f:
                        data = f.read()
                except OSError:
                    continue
                if b"\0" not in data:
                    yield rel, full, data.decode("utf-8", "ignore")


def scan(root, scan_dirs=SCAN_DIRS, lib_paths=LIB_PATHS):
    """정체성 리터럴이 있는 파일의 상대 경로(POSIX) 정렬 목록을 돌려준다."""
    return sorted(rel for rel, _, text in texts(root, scan_dirs, lib_paths) if REGEX.search(text))


def violations(root, allow=ALLOW, lib_paths=LIB_PATHS):
    return [p for p in scan(root, lib_paths=lib_paths) if p not in allow]


# UTODO-0096: `..` 연쇄로 저장소 밖을 가리키는 상대경로 고정 검사. 과거에 놓친 두 사례(D-66·D-67)는
# <저장소>/plan(저장소 안·영역 밖)으로 풀리므로 영역 밖 plan 도 함께 잡는다. 기준 변수를 모르는 join 은 판정하지 않는다.
REL_DIRS = ("test", "tools", "src", "testbed")
REL_EXT = (".sh", ".ps1", ".cmd", ".mjs", ".js", ".json", ".cs", ".csproj", ".props", ".targets")
# (파일, 원문) -> 사유. 첫 항목은 생성 문서(docs/api/) 안에 쓰는 링크라 스크립트 위치 기준 경로가 아니다
REL_ALLOW = {("tools/gen_api_docs_render.py", "../../../../docs/standards/02_공개API_호환원칙.md"): "생성 문서 링크 문자열"}
UPDIR = re.compile(r"(?:^|[/\\])\.\.(?:[/\\]|$)")
HEREISH = re.compile(r"\$\(\s*dirname\s+\"?\$(?:0|\{BASH_SOURCE(?:\[0\])?\})\"?\s*\)"
                     r"|\$\{?PSScriptRoot\}?|\$\(MSBuildThisFileDirectory\)")
TOKEN = re.compile(r"[^\s\"'<>|()=;,`]*\.\.[^\s\"'<>|()=;,`]*")


def py_paths(text, full):
    """파이썬의 `..` 경로를 (원문, 풀린 경로)로 돌려준다. HERE·__file__·앞서 대입한 이름을 따라간다."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return []
    here, env, used, out = os.path.dirname(full), {}, set(), []

    def ev(n):
        if isinstance(n, ast.Constant):
            return n.value if isinstance(n.value, str) else None
        if isinstance(n, ast.Name):
            return full if n.id == "__file__" else env.get(n.id, here if n.id == "HERE" else None)
        if isinstance(n, ast.Attribute):
            return here if n.attr == "HERE" else None  # session.HERE: 같은 폴더 공용 모듈의 관례
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
            a, b = ev(n.left), ev(n.right)
            return None if a is None or b is None else a + b
        if not (isinstance(n, ast.Call) and n.args):
            return None
        name = getattr(n.func, "attr", getattr(n.func, "id", ""))
        if name == "get" and len(n.args) > 1:
            return ev(n.args[1])  # os.environ.get(키, 기본 경로)
        if (first := ev(n.args[0])) is None:
            return None
        if name == "join" and getattr(getattr(n.func, "value", None), "attr", "") == "path":
            return os.path.join(first, *[ev(a) or "_" for a in n.args[1:]])
        fix = os.path.dirname if name == "dirname" else os.path.normpath
        return fix(first) if name in ("dirname", "abspath", "normpath", "realpath") else None

    for n in sorted(ast.walk(tree), key=lambda x: (getattr(x, "lineno", 0), getattr(x, "col_offset", 0))):
        if isinstance(n, ast.Assign):
            env.update({t.id: ev(n.value) for t in n.targets if isinstance(t, ast.Name)})
        if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "join":
            strs = [a for a in n.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
            if any(UPDIR.search(a.value) for a in strs):
                used.update(id(a) for a in strs)
                if (p := ev(n)) is not None:
                    out.append(("/".join(a.value for a in strs), os.path.join(here, p)))
        elif isinstance(n, ast.Constant) and id(n) not in used and isinstance(n.value, str) \
                and re.match(r"\.\.[/\\]\S*$", n.value):
            out.append((n.value, os.path.join(here, n.value.replace("\\", "/"))))
    return out


def text_paths(text, full):
    """셸·PowerShell·프로젝트 파일의 `..` 토큰을 (원문, 풀린 경로)로 돌려준다. 주석 줄은 뺀다."""
    here = os.path.dirname(full)
    env, out = {"__HERE__": here}, []
    for line in text.splitlines():
        if line.lstrip().startswith(("#", "//", "::", "<!--")):
            continue
        line = HEREISH.sub("$__HERE__/", line)
        for raw in TOKEN.findall(line):
            tok = raw.replace("\\", "/")
            var = re.match(r"\$\{?(\w+)\}?(/.*)?$", tok)
            if not UPDIR.search(tok) or (var and var.group(1) not in env):
                continue
            if var:
                out.append((raw, env[var.group(1)] + (var.group(2) or "")))
            elif tok.startswith(("../", "/")) or tok == "..":
                out.append((raw, os.path.join(here, tok)))
        assign = re.match(r"\s*([A-Za-z_]\w*)=(.*)$", line)
        ref = assign and re.search(r"\$\{?(\w+)\}?([^\s\"')$]*)", assign.group(2))
        if ref and ref.group(1) in env:  # ROOT="$(cd "$HERE/../.." && pwd)" 꼴의 기준 변수
            env[assign.group(1)] = os.path.normpath(env[ref.group(1)] + "/" + ref.group(2))
    return out


def outside(root, path):
    """풀린 경로가 저장소 밖이거나 영역 밖 plan 이면 사유, 아니면 None. root 는 영역 루트(<저장소>/frameworks/ui)."""
    repo = os.path.dirname(os.path.dirname(root))
    if path != repo and not path.startswith(repo + os.sep):
        return "저장소 밖"
    inside = path == root or path.startswith(root + os.sep)
    return None if inside or "plan" not in os.path.relpath(path, repo).split(os.sep) else "영역 밖 plan"


def escapes(root, allow=REL_ALLOW, dirs=REL_DIRS):
    """허용 목록 밖의 (파일, 원문, 사유) 정렬 목록."""
    found = set()
    for rel, full, text in texts(root, dirs, ext=(".py",) + REL_EXT):
        for raw, p in (py_paths if rel.endswith(".py") else text_paths)(text, full) if ".." in text else ():
            why = outside(root, os.path.normpath(p))
            if why and (rel, raw) not in allow:
                found.add((rel, raw, why))
    return sorted(found)


def put(base, rel, text):
    p = os.path.join(base, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def escape_self_test():
    """UTODO-0096 검사의 양성(검출)·음성(통과)·허용 사례."""
    join = "import os\nHERE = os.path.dirname(os.path.abspath(__file__))\n"
    up = lambda n: ", ".join(['".."'] * n)
    plan, out = "영역 밖 plan", "저장소 밖"
    cases = [  # (파일, 기대 사유 — None 이면 통과, 내용). 앞 두 줄은 과거에 놓친 사례(D-66·D-67)
        ("test/desktop/judge/p_eff.py", plan, "R = os.path.join(session.HERE, %s)\nD = os.path.join(R, %s, \"plan\")\n" % (up(3), up(2))),
        ("test/desktop/judge/p_fav.py", plan, "M = os.path.join(session.HERE, %s, \"plan\")\n" % up(5)),
        ("test/p_join.py", out, join + "X = os.path.join(HERE, %s, \"other\")\n" % up(4)),
        ("test/p_var.sh", out, "HERE=\"$(cd \"$(dirname \"$0\")\" && pwd)\"\n"
         "ROOT=\"$(cd \"$HERE/..\" && pwd)\"\ncat \"$ROOT/../../../other\"\n"),
        ("testbed/p.csproj", out, "<Compile Include=\"..\\..\\..\\..\\other\\A.cs\" />\n"),
        ("tools/p_str.py", out, "open(\"../../../../other/a.txt\")\n"),
        ("test/desktop/judge/n_in.py", None, join + "P = os.path.join(HERE, %s, \"plan\")\n" % up(3)),
        ("tools/n_docs.py", None, join + "D = os.path.join(HERE, %s, \"docs\")\n" % up(3)),
        ("test/n_unknown.py", None, "def f(root):\n    return os.path.join(root, %s, \"plan\")\n" % up(5)),
        ("tools/n_md.py", None, "T = \"[x](../../../../../x.md)\"\n"),
        ("tools/n_ok.sh", None, "# source=../../../../../x\nsource \"$(dirname \"$0\")/../tools/a.sh\"\n"),
    ]
    with tempfile.TemporaryDirectory(prefix="hostpaths_rel_") as tmp:
        area = os.path.join(os.path.realpath(tmp), "repo", "frameworks", "ui")
        for rel, _, text in cases:
            put(area, rel, text)
        got = [(r, why) for r, _, why in escapes(area, allow={})]
        want = sorted((rel, why) for rel, why, _ in cases if why)
        allowed = escapes(area, allow={("tools/p_str.py", "../../../../other/a.txt"): "x"})
    if got != want or len(allowed) != len(want) - 1:
        print("self-test FAIL: 상대경로 검출·허용 불일치", got, "!=", want, "/ 허용 뒤", len(allowed))
        return 1
    return 0


def self_test():
    tmp = tempfile.mkdtemp(prefix="hostpaths_")
    try:
        w = lambda rel, text: put(tmp, rel, text)
        # 양성 4: 검출되어야 함
        w("test/a_exe.py", 'EXE = "xkxk.frameworks.ui.desktop.exe"\n')
        w("test/b_pkg.py", 'PKG = "xkxk.frameworks.ui"\n')
        w("tools/c_seg.py", 'S = ["xkxk", "frameworks", "ui"]\n')
        w("tools/d_path.sh", 'D="%LOCALAPPDATA%\\xkxk\\frameworks\\ui"\n')
        # 음성 3: 검출되면 안 됨(무관 문자열·제외 폴더·바이너리 아닌 허용 경로는 아래서 별도 확인)
        w("test/e_clean.py", 'X = "xkxk.frameworks.ui.shell"\n')
        w("test/bin/f_bin.py", 'EXE = "xkxk.frameworks.ui.desktop.exe"\n')
        w("tools/__pycache__/g.py", 'PKG = "xkxk.frameworks.ui"\n')
        hits = scan(tmp)
        want = ["test/a_exe.py", "test/b_pkg.py", "tools/c_seg.py", "tools/d_path.sh"]
        if hits != want:
            print("self-test FAIL: 검출 불일치", hits, "!=", want)
            return 1
        # 허용 양방향
        allow = {"test/a_exe.py": "x", "tools/c_seg.py": "x"}
        v = violations(tmp, allow=allow)
        if v != ["test/b_pkg.py", "tools/d_path.sh"]:
            print("self-test FAIL: 허용 목록 처리 불일치", v)
            return 1
        v = violations(tmp, allow={p: "x" for p in want})
        if v:
            print("self-test FAIL: 전부 허용인데 위반 검출", v)
            return 1
        # 라이브러리 경로 제외
        if "test/b_pkg.py" in scan(tmp, lib_paths={"test/b_pkg.py"}):
            print("self-test FAIL: 라이브러리 경로 제외 실패")
            return 1
        if escape_self_test():
            return 1
        print("self-test PASS (정체성: 양성 4·음성 3·허용·제외 / 상대경로: 양성 6·음성 5·허용)")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    if "--self-test" in argv:
        return self_test()
    if "--report" in argv:
        for p in scan(ROOT):
            print(p)
        return 0
    v, e = violations(ROOT), escapes(ROOT)
    if v:
        print("정체성 리터럴 하드코딩 %d건(허용 목록 밖):\n  %s" % (len(v), "\n  ".join(v)))
    if e:
        print("저장소 밖 상대경로 고정 %d건(허용 목록 밖):\n  %s" % (len(e), "\n  ".join("%s: %s (%s)" % x for x in e)))
    if v or e:
        return 1
    print("host_paths_check PASS (허용 %d · 상대경로 밖 0)" % len(ALLOW))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
