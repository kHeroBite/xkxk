# 사내 NuGet 피드 설정(주소·사용자·게시/읽기 토큰)을 환경변수 → INFRA.md §10 순서로 읽고 임시 nuget.config 를 만드는 도구(B18 D2, 값은 출력하지 않는다)
"""사용:
  python3 -B tools/feed_config.py status [--infra <INFRA.md>]
  python3 -B tools/feed_config.py nugetconfig --mode push|read --out <파일> [--source-name xkxk-feed] [--infra …]
  python3 -B tools/feed_config.py targets --feed-dir <폴더> --version <판>
  python3 -B tools/feed_config.py mask [--infra …]      (표준입력의 설정 값·URL 을 *** 로 가려 표준출력으로)
  python3 -B tools/feed_config.py --self-test
키: XKXK_FEED_URL(NuGet v3 index, 게시는 프로젝트 엔드포인트)·XKXK_FEED_USER·XKXK_FEED_PUSH_TOKEN·XKXK_FEED_READ_TOKEN.
읽는 순서: 환경변수(CI 러너 변수) → INFRA.md '## 10.' 절의 '- <키>: <값>' 줄.
빈 값 정의: 비었거나 공백뿐이거나 자리표시 문구('사용자 기재'·'<' 로 시작·'TODO'·'미정')면 그 키는 missing 이다.
rc: 0 정상 · 1 실패(targets 누락·self-test 실패) · 2 인자 오류 · 3 WAIT_USER_ACTION <빠진 키>(부재는 통과가 아니다).
값(주소·토큰)은 어떤 출력에도 내지 않고 *** 로 가린다.
"""
import argparse
import os
import re
import shutil
import sys
import tempfile
from xml.sax.saxutils import quoteattr

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
DEFAULT_INFRA = os.path.join(ROOT, "INFRA.md")
KEY_URL, KEY_USER, KEY_PUSH, KEY_READ = "XKXK_FEED_URL", "XKXK_FEED_USER", "XKXK_FEED_PUSH_TOKEN", "XKXK_FEED_READ_TOKEN"
KEYS = [KEY_URL, KEY_USER, KEY_PUSH, KEY_READ]
MODE_KEYS = {"push": [KEY_URL, KEY_USER, KEY_PUSH], "read": [KEY_URL, KEY_USER, KEY_READ]}
MASK = "***"
SECTION = re.compile(r"^##\s*10\.")
LINE = re.compile(r"^\s*[-*]\s*`?(XKXK_FEED_[A-Z_]+)`?\s*:\s*(.*?)\s*$")
URL_RE = re.compile(r"https?://\S+")
NUGET_ORG = "https://api.nuget.org/v3/index.json"


def is_placeholder(v):
    # 빈 값·공백·자리표시 문구는 missing 이다(design_contract I1·I5)
    if v is None:
        return True
    s = v.strip().strip("`").strip()
    return s == "" or s.startswith("<") or "사용자 기재" in s or "TODO" in s.upper() or "미정" in s


def read_infra(path):
    # INFRA.md 의 '## 10.' 절 안 '- <키>: <값>' 줄만 읽는다(다른 절의 같은 키는 무시)
    vals = {}
    if not path or not os.path.isfile(path):
        return vals
    inside = False
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            if line.startswith("## "):
                inside = bool(SECTION.match(line))
                continue
            m = LINE.match(line) if inside else None
            if m and m.group(1) in KEYS:
                vals[m.group(1)] = m.group(2).strip().strip("`").strip()
    return vals


def resolve(env, infra_path):
    # 키 → (값|None, 출처 env|infra|-)
    infra = read_infra(infra_path)
    out = {}
    for k in KEYS:
        if not is_placeholder(env.get(k)):
            out[k] = (env[k].strip(), "env")
        elif not is_placeholder(infra.get(k)):
            out[k] = (infra[k], "infra")
        else:
            out[k] = (None, "-")
    return out


def wait(missing, out):
    print("WAIT_USER_ACTION " + ",".join(missing), file=out)
    return 3


def cmd_status(env, infra, out):
    r = resolve(env, infra)
    for k in KEYS:
        v, src = r[k]
        print(f"{k}: {'set' if v else 'missing'} ({MASK if v else '-'}, source={src})", file=out)
    missing = [k for k in KEYS if not r[k][0]]
    return wait(missing, out) if missing else 0


def build_config(url, user, token, name):
    # 사내 피드가 http 면 그 소스 한 곳에만 allowInsecureConnections="true"(D-B24-4). .NET 11 NuGet 은 http 원본 push·restore 를 오류로 막는다(B24 실측)
    q = quoteattr
    insecure = ' allowInsecureConnections="true"' if url.lower().startswith("http://") else ""
    return ("<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<configuration>\n  <packageSources>\n    <clear />\n"
            f"    <add key=\"nuget.org\" value={q(NUGET_ORG)} />\n    <add key={q(name)} value={q(url)}{insecure} />\n"
            f"  </packageSources>\n  <packageSourceCredentials>\n    <{name}>\n"
            f"      <add key=\"Username\" value={q(user)} />\n      <add key=\"ClearTextPassword\" value={q(token)} />\n"
            f"    </{name}>\n  </packageSourceCredentials>\n</configuration>\n")


def cmd_nugetconfig(env, infra, mode, dst, name, out):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", name):
        print("source-name 은 영문·숫자·_·- 만 쓴다", file=out)
        return 2
    r = resolve(env, infra)
    missing = [k for k in MODE_KEYS[mode] if not r[k][0]]
    if missing:
        return wait(missing, out)
    tok = r[KEY_PUSH if mode == "push" else KEY_READ][0]
    os.makedirs(os.path.dirname(os.path.abspath(dst)) or ".", exist_ok=True)
    fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(build_config(r[KEY_URL][0], r[KEY_USER][0], tok, name))
    print(f"nugetconfig written mode={mode} source={name} url={MASK} user={MASK} token={MASK}", file=out)
    return 0


def _pack_check():
    sys.path.insert(0, os.path.join(ROOT, "test", "framework", "judge"))
    import pack_check  # noqa: E402
    return pack_check


def expected_count():
    """게시 대상 개수 = pack_check 의 패키지 상수 묶음 크기 합 + Avalonia.Browser 1. AC-1407 이 targets 와 대조한다(숫자 고정 금지)."""
    pc = _pack_check()
    return len(pc.LIBS) + len(pc.B23.PKGS) + len(pc.MC.PKGS) + 1


def targets(version):
    # 게시 대상 12개 = 라이브러리 8개(제품판) + 템플릿·생성기(B23 PKGS, UTODO-0109) + MCP 도구(B24-3 MC.PKGS) + 피드용 Avalonia.Browser.
    # 이름은 pack_check 상수에서 읽는다(D-47). 개수는 expected_count() 가 같은 상수로 따로 센다
    pack_check = _pack_check()
    ids = list(pack_check.LIBS) + list(pack_check.B23.PKGS) + list(pack_check.MC.PKGS)
    return [f"{p}.{version}.nupkg" for p in ids] + [pack_check.BROWSER_PKG]


def consumed(version):
    """pack_consume --feed server 가 PackageReference 로 restore 하는 대상 = targets 에서 템플릿(dotnet new 전용)·도구(dnx 전용) 패키지를 뺀 것.
    AC-1408 신선도가 이 목록과만 비교한다(소비 시험과 무관한 패키지 게시로 판정이 깨지지 않게, B24-3)."""
    pc = _pack_check()
    skip = {f"{p}.{version}.nupkg" for p in (pc.B23.TEMPLATES, *pc.MC.PKGS)}
    return [n for n in targets(version) if n not in skip]


def cmd_targets(feed_dir, version, out):
    miss = 0
    for n in targets(version):
        ok = os.path.isfile(os.path.join(feed_dir, n))
        miss += 0 if ok else 1
        print(("TARGET " if ok else "MISSING ") + n, file=out)
    return 1 if miss else 0


def cmd_mask(env, infra, inp, out):
    vals = sorted({v for v, _ in resolve(env, infra).values() if v}, key=len, reverse=True)
    for line in inp:
        for v in vals:
            line = line.replace(v, MASK)
        out.write(URL_RE.sub(MASK, line))
    return 0


def self_test():
    import io
    base = tempfile.mkdtemp(prefix="feedcfg_st_")
    fails = 0
    fake = {KEY_URL: "https://feed.invalid/api/v4/projects/1/packages/nuget/index.json", KEY_USER: "st-user",
            KEY_PUSH: "st-push-secret-0001", KEY_READ: "st-read-secret-0002"}

    def infra(name, body):
        p = os.path.join(base, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(body)
        return p

    def sec10(vals):
        return "# INFRA\n## 9. 보조\n- 없음\n## 10. 패키지 피드·CI 러너\n" + "".join(f"- {k}: {v}\n" for k, v in vals.items()) + "## 11. 끝\n"

    full = infra("full.md", sec10(fake))
    ph = {k: "사용자 기재" for k in KEYS}
    cases = [
        ("env 4키", fake, None, 0),
        ("설정 없음", {}, infra("none.md", "# INFRA\n## 1. 메타\n"), 3),
        ("INFRA §10 값", {}, full, 0),
        ("자리표시 '사용자 기재'", {}, infra("ph.md", sec10(ph)), 3),
        ("자리표시 '<…>'", {}, infra("lt.md", sec10({**fake, KEY_URL: "<프로젝트 index.json>"})), 3),
        ("자리표시 'TODO'", {}, infra("todo.md", sec10({**fake, KEY_PUSH: "TODO"})), 3),
        ("자리표시 '미정'", {}, infra("mj.md", sec10({**fake, KEY_READ: "미정"})), 3),
        ("빈 값·공백", {KEY_URL: "   "}, infra("blank.md", sec10({**fake, KEY_USER: ""})), 3),
        ("env 공백 → INFRA 로", {KEY_URL: "  "}, full, 0),
        ("env 자리표시 → INFRA 로", {KEY_PUSH: "사용자 기재"}, full, 0),
        ("§10 밖 줄 무시", {}, infra("out.md", "## 9. 보조\n" + "".join(f"- {k}: {v}\n" for k, v in fake.items())), 3),
    ]
    placeholder_rc = None
    for i, (name, env, ip, want) in enumerate(cases, 1):
        buf = io.StringIO()
        got = cmd_status(env, ip, buf)
        leak = any(v in buf.getvalue() for v in fake.values())
        ok = got == want and not leak and (want == 0 or "WAIT_USER_ACTION" in buf.getvalue())
        if name.startswith("자리표시 '사용자"):
            placeholder_rc = got
        fails += 0 if ok else 1
        print(f"  {'PASS' if ok else 'FAIL'} {i:02d} status {name}: rc={got} 기대={want} 값노출={leak}")
    # nugetconfig — 파일에는 값이 들어가고 출력에는 없다, 읽기 토큰 부재는 rc3
    n = len(cases)
    for j, (name, env, mode, want) in enumerate([("push 작성", fake, "push", 0), ("read 토큰 없음", {**fake, KEY_READ: ""}, "read", 3),
                                                  ("read 작성", fake, "read", 0)], n + 1):
        dst = os.path.join(base, f"cfg{j}", "nuget.config")
        buf = io.StringIO()
        got = cmd_nugetconfig(env, None, mode, dst, "xkxk-feed", buf)
        body = open(dst, encoding="utf-8").read() if os.path.isfile(dst) else ""
        tok = fake[KEY_PUSH if mode == "push" else KEY_READ]
        ok = got == want and not any(v in buf.getvalue() for v in fake.values())
        ok &= (tok in body and fake[KEY_URL] in body and "packageSourceCredentials" in body) if want == 0 else not body
        fails += 0 if ok else 1
        print(f"  {'PASS' if ok else 'FAIL'} {j:02d} nugetconfig {name}: rc={got} 기대={want}")
    # http 사내 피드만 allowInsecureConnections — https·nuget.org 에는 붙이지 않는다(D-B24-4)
    j += 1
    hb = build_config("http://feed.invalid/i.json", "u", "t", "xkxk-feed")
    sb = build_config(fake[KEY_URL], "u", "t", "xkxk-feed")
    ok = hb.count('allowInsecureConnections="true"') == 1 and 'value="http://feed.invalid/i.json" allowInsecureConnections' in hb \
        and "allowInsecureConnections" not in sb
    fails += 0 if ok else 1
    print(f"  {'PASS' if ok else 'FAIL'} {j:02d} http 사내 소스만 allowInsecureConnections")
    # mask — 값과 URL 이 *** 로 바뀐다
    j += 1
    buf = io.StringIO()
    cmd_mask(fake, None, io.StringIO(f"Pushing a to '{fake[KEY_URL]}' key {fake[KEY_PUSH]} http://x.invalid/y\n"), buf)
    ok = not any(v in buf.getvalue() for v in fake.values()) and "http://" not in buf.getvalue() and MASK in buf.getvalue()
    fails += 0 if ok else 1
    print(f"  {'PASS' if ok else 'FAIL'} {j:02d} mask 값·URL 가림")
    # targets — 12개(템플릿·생성기·MCP 포함), 하나 빠지면 rc1
    j += 1
    names = targets("0.0.0-st")
    feed = os.path.join(base, "feed")
    os.makedirs(feed)
    for nm in names[:-1]:
        open(os.path.join(feed, nm), "w").close()
    r1 = cmd_targets(feed, "0.0.0-st", io.StringIO())
    open(os.path.join(feed, names[-1]), "w").close()
    r0 = cmd_targets(feed, "0.0.0-st", io.StringIO())
    ok = len(names) == expected_count() == 12 and r1 == 1 and r0 == 0 and any(".templates." in n for n in names) and any(".generators." in n for n in names) and any(".mcp." in n for n in names)
    fails += 0 if ok else 1
    print(f"  {'PASS' if ok else 'FAIL'} {j:02d} targets 12개(템플릿·생성기·MCP 포함)·누락 rc1: count={len(names)} 누락rc={r1} 전부rc={r0}")
    shutil.rmtree(base, ignore_errors=True)
    print(f"placeholder_rc={placeholder_rc}")
    print(f"feed_config self-test cases={j} failed={fails} result={'PASS' if fails == 0 else 'FAIL'}")
    return 0 if fails == 0 and placeholder_rc == 3 else 1


def main(argv):
    if argv and argv[0] == "--self-test":
        return self_test()
    ap = argparse.ArgumentParser(description="사내 NuGet 피드 설정 도구(B18 D2)")
    sub = ap.add_subparsers(dest="cmd")
    for c in ("status", "nugetconfig", "mask"):
        p = sub.add_parser(c)
        p.add_argument("--infra", default=DEFAULT_INFRA)
        if c == "nugetconfig":
            p.add_argument("--mode", choices=["push", "read"], required=True)
            p.add_argument("--out", required=True)
            p.add_argument("--source-name", default="xkxk-feed")
    t = sub.add_parser("targets")
    t.add_argument("--feed-dir", required=True)
    t.add_argument("--version", required=True)
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 2
    env = dict(os.environ)
    if a.cmd == "status":
        return cmd_status(env, a.infra, sys.stdout)
    if a.cmd == "nugetconfig":
        return cmd_nugetconfig(env, a.infra, a.mode, a.out, a.source_name, sys.stdout)
    if a.cmd == "mask":
        return cmd_mask(env, a.infra, sys.stdin, sys.stdout)
    if a.cmd == "targets":
        return cmd_targets(a.feed_dir, a.version, sys.stdout)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
