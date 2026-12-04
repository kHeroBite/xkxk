# 로컬 피드 nupkg 의 자기 이름 dll 에 박힌 PdChannel(AssemblyMetadata) 값을 바이트로 읽어 기대 채널(prod|dev)과 대조하는 게시 전 관문(B25 D-B25-4)
"""사용: pack_channel_check.py --feed <피드 폴더> --expect prod|dev [--json <출력>] | --self-test
대상: 라이브러리 8개(pack_check.LIBS) nupkg 안의 `lib/*/<패키지 id>.dll`.
      --expect prod 일 때만 생성기·MCP 도구(pack_check_b23.GENERATORS·pack_check_mcp.PKGS)의 자기 이름 dll 도 본다
      (두 패키지는 prod 로 한 번 만들어 진단 피드에 복사하므로 진단 피드(dev) 판정에서는 제외한다 — 리드 해석).
판정: dll 바이트에서 AssemblyMetadata 블롭 `\x09PdChannel` + 길이 접두 값(SerString)을 모두 찾아, 1개 이상이고 전부 기대값이면 OK.
      블롭이 없거나·값이 다르거나·패키지/자기 dll 이 없거나·같은 id 의 nupkg 가 2개 이상이면 FAIL.
rc: 0 PASS · 1 FAIL · 2 입력 오류. 끝 줄: pack_channel_check feed=<폴더> expect=<값> checked=N bad=N result=PASS|FAIL rc=N
"""
import argparse
import glob
import json
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pack_check as PC  # noqa: E402 — 패키지 id 상수 정본(LIBS·B23·MC)

KEY = b"\x09PdChannel"


def blobs(data):
    """dll 바이트 → PdChannel 값 목록(길이 접두 1바이트 SerString, 0x7F 이하만 — 채널 문자열은 짧다)."""
    out, i = [], data.find(KEY)
    while i >= 0:
        j = i + len(KEY)
        n = data[j] if j < len(data) else 0xFF
        out.append(data[j + 1:j + 1 + n].decode("utf-8", "replace") if n <= 0x7F and j + 1 + n <= len(data) else "<길이 오류>")
        i = data.find(KEY, j)
    return out


def targets(expect):
    ids = list(PC.LIBS)
    if expect == "prod":
        ids += [PC.B23.GENERATORS] + list(PC.MC.PKGS)
    return ids


def check_feed(feed, expect):
    """→ (rows, bad). row = {id, nupkg, dll, values, ok, why}"""
    rows = []
    for pid in targets(expect):
        pat = re.compile(re.escape(pid) + r"\.\d[^/]*\.nupkg$")
        pk = sorted(p for p in glob.glob(os.path.join(feed, pid + ".*.nupkg")) if pat.search(os.path.basename(p)))
        row = {"id": pid, "nupkg": [os.path.basename(p) for p in pk], "dll": [], "values": [], "ok": False, "why": ""}
        if len(pk) != 1:
            row["why"] = "nupkg 없음" if not pk else f"nupkg {len(pk)}개(판당 1개여야 함)"
            rows.append(row)
            continue
        with zipfile.ZipFile(pk[0]) as z:
            dl = [n for n in z.namelist() if n.split("/")[-1] == pid + ".dll" and not n.startswith("_")]
            vals = []
            for n in dl:
                vs = blobs(z.read(n))
                row["dll"].append(n)
                vals.append(vs)
        row["values"] = vals
        if not dl:
            row["why"] = "자기 이름 dll 없음"
        elif any(not vs for vs in vals):
            row["why"] = "PdChannel 블롭 없음"
        elif any(v != expect for vs in vals for v in vs):
            row["why"] = "값 다름"
        else:
            row["ok"] = True
        rows.append(row)
    return rows, sum(1 for r in rows if not r["ok"])


def run(feed, expect, json_out=None, out=sys.stdout):
    if not os.path.isdir(feed):
        print(f"입력 오류: 피드 폴더 없음 {feed}", file=out)
        return 2
    rows, bad = check_feed(feed, expect)
    for r in rows:
        print(f"  {'ok ' if r['ok'] else 'NG '} {r['id']} dll={len(r['dll'])} values={r['values']} {r['why']}", file=out)
    rc = 0 if bad == 0 else 1
    if json_out:
        os.makedirs(os.path.dirname(os.path.abspath(json_out)) or ".", exist_ok=True)
        with open(json_out, "w", encoding="utf-8") as f:
            json.dump({"feed": feed, "expect": expect, "rows": rows, "bad": bad, "rc": rc}, f, ensure_ascii=False, indent=1)
    print(f"pack_channel_check feed={feed} expect={expect} checked={len(rows)} bad={bad} result={'PASS' if rc == 0 else 'FAIL'} rc={rc}", file=out)
    return rc


def _dll(value):
    # 가짜 dll 바이트: 앞뒤 잡음 + AssemblyMetadata 블롭(prolog 0x0100 + SerString 키 + SerString 값)
    body = b"MZ\x90\x00junk" + (b"\x01\x00" + KEY + bytes([len(value)]) + value.encode() + b"\x00\x00" if value is not None else b"") + b"tail"
    return body


def _feed(base, name, chan, mut=""):
    d = os.path.join(base, name)
    os.makedirs(d)
    for pid in targets("prod"):
        if mut == "lib_missing" and pid == PC.LIBS[1]:
            continue
        v = chan
        if pid in PC.LIBS:
            v = {"other": "dev" if chan == "prod" else "prod", "noblob": None}.get(mut, chan) if pid == PC.LIBS[0] else chan
        elif mut == "diag_tools_prod":
            v = "prod"
        tfm = "analyzers/dotnet/cs" if pid == PC.B23.GENERATORS else ("tools/net11.0/any" if pid in PC.MC.PKGS else "lib/net11.0")
        with zipfile.ZipFile(os.path.join(d, f"{pid}.9.9.9.nupkg"), "w") as z:
            z.writestr(f"{tfm}/{pid}.dll", _dll(v))
            z.writestr(f"{pid}.nuspec", "<package/>")
    if mut == "dup":
        with zipfile.ZipFile(os.path.join(d, f"{PC.LIBS[2]}.9.9.8.nupkg"), "w") as z:
            z.writestr(f"lib/net11.0/{PC.LIBS[2]}.dll", _dll(chan))
    return d


def self_test():
    import io
    import shutil
    import tempfile
    base = tempfile.mkdtemp(prefix="chanchk_st_")
    fails = []
    try:
        cases = [("prod 피드 → prod PASS", "prod", "", "prod", 0), ("dev 피드 → dev PASS", "dev", "", "dev", 0),
                 ("dev 피드를 prod 로(카나리) FAIL", "dev", "", "prod", 1), ("값 다름 FAIL", "prod", "other", "prod", 1),
                 ("블롭 없음 FAIL", "prod", "noblob", "prod", 1), ("라이브러리 누락 FAIL", "prod", "lib_missing", "prod", 1),
                 ("같은 id nupkg 2개 FAIL", "prod", "dup", "prod", 1),
                 ("진단 피드 생성기·MCP prod 복사본 → dev 판정 PASS", "dev", "diag_tools_prod", "dev", 0),
                 ("진단 피드 생성기·MCP 가 dev 면 prod 판정 FAIL", "prod", "diag_tools_prod_inv", "prod", 0)]
        for i, (name, chan, mut, expect, want) in enumerate(cases):
            if mut == "diag_tools_prod_inv":
                d = _feed(base, f"f{i}", "prod")
                for pid in [PC.B23.GENERATORS] + list(PC.MC.PKGS):
                    p = os.path.join(d, f"{pid}.9.9.9.nupkg")
                    with zipfile.ZipFile(p, "w") as z:
                        z.writestr(f"tools/net11.0/any/{pid}.dll", _dll("dev"))
                want = 1
            else:
                d = _feed(base, f"f{i}", chan, mut)
            got = run(d, expect, out=io.StringIO())
            ok = got == want
            print(f"  {'ok ' if ok else 'NG '} {name}: rc={got} 기대={want}")
            if not ok:
                fails.append(name)
        ok = blobs(b"x" + KEY + b"\x04prodyy" + KEY + b"\x03dev") == ["prod", "dev"] and blobs(b"none") == []
        print(f"  {'ok ' if ok else 'NG '} blobs 여러 개·없음 해석")
        if not ok:
            fails.append("blobs")
        ok = run(os.path.join(base, "없음"), "prod", out=io.StringIO()) == 2
        print(f"  {'ok ' if ok else 'NG '} 피드 폴더 없음 rc 2")
        if not ok:
            fails.append("rc2")
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print(f"pack_channel_check self-test: {'PASS' if not fails else 'FAIL ' + ','.join(fails)}")
    return 0 if not fails else 1


def main(argv):
    if argv and argv[0] == "--self-test":
        return self_test()
    ap = argparse.ArgumentParser(description="피드 패키지 PdChannel 판정(B25)")
    ap.add_argument("--feed", required=True)
    ap.add_argument("--expect", required=True, choices=["prod", "dev"])
    ap.add_argument("--json")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 2
    return run(a.feed, a.expect, a.json)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
