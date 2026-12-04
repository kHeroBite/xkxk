# 사내 피드에 실제로 게시된 기준판 라이브러리 8개를 받아 sha256 을 대조해 artifacts/baseline 에 두고, 패키지 검증 기준판 경로를 msbuild 로 평가해 기록하는 도구(B25 D-B25-1·D-B25-10, 토큰 출력 금지)
"""사용(영역 루트 기준):
  python3 -B tools/baseline_fetch.py fetch --version 1.0.0 --out artifacts/baseline [--compare-dir artifacts/feed] --manifest logs/b25/baseline_manifest.json [--infra INFRA.md]
  python3 -B tools/baseline_fetch.py eval --out logs/b25/baseline_eval.json
  python3 -B tools/baseline_fetch.py --self-test
fetch: feed_config 순서(환경변수 → INFRA §10)로 URL·사용자·읽기 토큰을 메모리로만 읽고, 서비스 색인의 PackageBaseAddress 로
       라이브러리 8개(pack_check.LIBS)를 urllib 로 받는다(NuGet 캐시 미사용). 서버 sha256 과 --compare-dir 의 같은 파일 sha 가 같으면
       로컬 파일을, 다르면 서버 파일을 --out 에 둔다. 매니페스트에 판·항목별 server/local sha·크기·사용 출처·시각을 남긴다(주소·토큰 없음).
eval : src/<lib>/<lib>.csproj 8개에 `dotnet.exe msbuild <csproj> -getProperty:PackageValidationBaselinePath -p:Configuration=Release`
       를 돌려 명령·rc·시작/끝 시각·값을 JSON 에 쓴다. 값이 모두 `<lib>.<XkxkUiBaselineVersion>.nupkg` 로 끝나고 rc 0 이면 rc 0.
rc: 0 성공 · 1 판정 실패(eval 값 불일치) · 2 색인·다운로드 실패·입력 오류 · 3 자격증명 없음(WAIT_USER_ACTION <키>).
"""
import argparse
import base64
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "test", "framework", "judge"))
import feed_config as FC  # noqa: E402
import pack_check as PC  # noqa: E402 — 라이브러리 8개 id 정본

DOTNET = os.environ.get("DOTNET_EXE", "/mnt/c/Program Files/dotnet/dotnet.exe")


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def _get(url, user, token, opener, timeout=60):
    req = urllib.request.Request(url)
    req.add_header("Authorization", "Basic " + base64.b64encode(f"{user}:{token}".encode()).decode())
    with opener(req, timeout=timeout) as r:
        return r.read()


def feed_client(env=None, infra=FC.DEFAULT_INFRA, opener=urllib.request.urlopen, log=print):
    """읽기 자격증명으로 서비스 색인의 PackageBaseAddress 를 찾아 (rc, get(pid, ver) → bytes) 를 돌려준다. rc 3 자격증명 없음·2 색인 실패.
    gitlab_ctl_check_rel(AC-1504) 도 서버 nupkg 해시를 이 함수로 구한다(GitLab packages API 는 file_sha256 을 비워 준다, 실측)."""
    r = FC.resolve(os.environ if env is None else env, infra)
    miss = [k for k in FC.MODE_KEYS["read"] if not r[k][0]]
    if miss:
        log("WAIT_USER_ACTION " + ",".join(miss))
        return 3, None
    url, user, tok = r[FC.KEY_URL][0], r[FC.KEY_USER][0], r[FC.KEY_READ][0]
    try:
        idx = json.loads(_get(url, user, tok, opener).decode("utf-8"))
        base = next((x.get("@id") for x in idx.get("resources", []) if str(x.get("@type", "")).startswith("PackageBaseAddress")), None)
    except (urllib.error.URLError, OSError, ValueError) as e:
        log(f"서비스 색인 읽기 실패: {type(e).__name__}")
        return 2, None
    if not base:
        log("서비스 색인에 PackageBaseAddress 없음")
        return 2, None

    def get(pid, ver):
        lo, lv = pid.lower(), ver.lower()
        return _get(f"{base.rstrip('/')}/{lo}/{lv}/{lo}.{lv}.nupkg", user, tok, opener)
    return 0, get


def fetch(version, out, manifest, compare_dir=None, env=None, infra=FC.DEFAULT_INFRA, opener=urllib.request.urlopen, log=print):
    rc, get = feed_client(env, infra, opener, log)
    if rc == 3:
        return 3
    doc = {"version": version, "started_at": now(), "feed": FC.MASK, "out": out, "compare_dir": compare_dir, "items": [], "rc": None}
    os.makedirs(out, exist_ok=True)
    for pid in PC.LIBS if rc == 0 else []:
        name = f"{pid}.{version}.nupkg"
        it = {"id": pid, "file": name}
        try:
            data = get(pid, version)
        except (urllib.error.URLError, OSError) as e:
            it["error"] = f"다운로드 실패 {getattr(e, 'code', type(e).__name__)}"
            doc["items"].append(it)
            rc = 2
            continue
        it.update(server_sha256=sha256(data), server_size=len(data))
        lp = os.path.join(compare_dir, name) if compare_dir else None
        if lp and os.path.isfile(lp):
            lb = open(lp, "rb").read()
            it.update(local_sha256=sha256(lb), local_match=sha256(lb) == it["server_sha256"])
        else:
            it.update(local_sha256=None, local_match=None)
        dst = os.path.join(out, name)
        if it["local_match"]:
            shutil.copyfile(lp, dst)
            it["used"] = "local"
        else:
            with open(dst, "wb") as f:
                f.write(data)
            it["used"] = "server"
        it["out_sha256"] = sha256(open(dst, "rb").read())
        doc["items"].append(it)
        log(f"  {name} server={it['server_sha256'][:12]} local={'-' if it['local_sha256'] is None else it['local_sha256'][:12]} "
            f"match={it['local_match']} used={it['used']}")
    ok_n = sum(1 for x in doc["items"] if x.get("out_sha256") == x.get("server_sha256"))
    if rc == 0 and ok_n != len(PC.LIBS):
        rc = 2
    doc.update(finished_at=now(), count=ok_n, rc=rc)
    os.makedirs(os.path.dirname(os.path.abspath(manifest)) or ".", exist_ok=True)
    with open(manifest, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    log(f"baseline_fetch fetch version={version} ok={ok_n}/{len(PC.LIBS)} rc={rc} manifest={manifest}")
    return rc


def baseline_version(root=ROOT):
    t = open(os.path.join(root, "src", "Directory.Build.props"), encoding="utf-8").read()
    m = re.search(r"<XkxkUiBaselineVersion>\s*([^<\s]+)\s*</XkxkUiBaselineVersion>", t)
    return m.group(1) if m else ""


def _winpath(p):
    try:
        return subprocess.run(["wslpath", "-w", p], capture_output=True, text=True, timeout=20).stdout.strip() or p
    except OSError:
        return p


def _msbuild(csproj):
    cmd = [DOTNET, "msbuild", _winpath(csproj), "-getProperty:PackageValidationBaselinePath", "-p:Configuration=Release", "-nologo"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        return cmd, p.returncode, p.stdout.strip().splitlines()[-1].strip() if p.stdout.strip() else ""
    except (OSError, subprocess.TimeoutExpired) as e:
        return cmd, 124, f"실행 실패 {type(e).__name__}"


def evaluate(out, root=ROOT, runner=_msbuild, log=print):
    bver = baseline_version(root)
    doc = {"baseline_version": bver, "started_at": now(), "rows": []}
    bad = 0
    for pid in PC.LIBS:
        csproj = os.path.join(root, "src", pid, pid + ".csproj")
        t0 = now()
        cmd, rc, val = runner(csproj)
        ok = rc == 0 and bool(bver) and re.search(re.escape(f"{pid}.{bver}.nupkg") + r"$", val.replace("\\", "/")) is not None
        bad += 0 if ok else 1
        doc["rows"].append({"id": pid, "cmd": " ".join(cmd), "rc": rc, "started_at": t0, "finished_at": now(), "value": val, "ok": ok})
        log(f"  {'ok ' if ok else 'NG '} {pid} rc={rc} PackageValidationBaselinePath={val or '(빈 값)'}")
    doc.update(finished_at=now(), bad=bad, rc=0 if bad == 0 else 1)
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    log(f"baseline_fetch eval baseline={bver} rows={len(doc['rows'])} bad={bad} rc={doc['rc']} out={out}")
    return doc["rc"]


class _Resp:
    def __init__(self, b):
        self.b = b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return self.b


def self_test():
    import tempfile
    base = tempfile.mkdtemp(prefix="blfetch_st_")
    fails, logs = [], []
    tok = "st-read-secret-77777"
    env = {FC.KEY_URL: "http://feed.invalid/i/index.json", FC.KEY_USER: "u", FC.KEY_READ: tok}
    blobs = {pid: (pid + "-server").encode() for pid in PC.LIBS}
    state = {"index": {"resources": [{"@type": "PackageBaseAddress/3.0.0", "@id": "http://feed.invalid/dl"}]}, "fail": None}

    def opener(req, timeout=60):
        u = req.full_url
        if u.endswith("index.json"):
            return _Resp(json.dumps(state["index"]).encode())
        for pid, b in blobs.items():
            if u.endswith(f"/{pid}/9.9.9/{pid}.9.9.9.nupkg"):
                if state["fail"] == pid:
                    raise urllib.error.HTTPError(u, 404, "nf", {}, None)
                return _Resp(b)
        raise urllib.error.HTTPError(u, 404, "nf", {}, None)

    def t(name, cond):
        print(f"  {'ok ' if cond else 'NG '} {name}")
        if not cond:
            fails.append(name)
    try:
        cmp_ = os.path.join(base, "feed")
        os.makedirs(cmp_)
        for i, pid in enumerate(PC.LIBS):
            with open(os.path.join(cmp_, f"{pid}.9.9.9.nupkg"), "wb") as f:
                f.write(blobs[pid] if i else b"local-different")
        man, out = os.path.join(base, "m.json"), os.path.join(base, "bl")
        rc = fetch("9.9.9", out, man, cmp_, env=env, infra=None, opener=opener, log=logs.append)
        d = json.load(open(man, encoding="utf-8"))
        used = {x["id"]: x["used"] for x in d["items"]}
        t("fetch 8개 rc 0", rc == 0 and d["count"] == 8)
        t("sha 일치 → 로컬 사용", used[PC.LIBS[1]] == "local" and d["items"][1]["local_match"] is True)
        t("sha 불일치 → 서버 파일 사용", used[PC.LIBS[0]] == "server" and open(os.path.join(out, f"{PC.LIBS[0]}.9.9.9.nupkg"), "rb").read() == blobs[PC.LIBS[0]])
        state["fail"] = PC.LIBS[3]
        t("다운로드 실패 rc 2", fetch("9.9.9", out, man, None, env=env, infra=None, opener=opener, log=logs.append) == 2)
        state["fail"], state["index"] = None, {"resources": []}
        t("색인에 PackageBaseAddress 없음 rc 2", fetch("9.9.9", out, man, None, env=env, infra=None, opener=opener, log=logs.append) == 2)
        t("자격증명 없음 rc 3", fetch("9.9.9", out, man, None, env={}, infra=None, opener=opener, log=logs.append) == 3)
        leak = tok in "\n".join(logs) or any(tok in open(os.path.join(base, f), encoding="utf-8", errors="replace").read()
                                              for f in os.listdir(base) if f.endswith(".json"))
        t("토큰 값이 출력·매니페스트에 없음", not leak)
        root = os.path.join(base, "root")
        os.makedirs(os.path.join(root, "src"))
        with open(os.path.join(root, "src", "Directory.Build.props"), "w", encoding="utf-8") as f:
            f.write("<Project><PropertyGroup><XkxkUiBaselineVersion>9.9.9</XkxkUiBaselineVersion></PropertyGroup></Project>")
        good = lambda c: (["dotnet.exe", "msbuild", c], 0, "C:\\x\\artifacts\\baseline\\" + os.path.basename(c)[:-7] + ".9.9.9.nupkg")  # noqa: E731
        ev = os.path.join(base, "ev.json")
        t("eval 8개 경로 일치 rc 0", evaluate(ev, root, good, logs.append) == 0 and len(json.load(open(ev))["rows"]) == 8)
        t("eval 빈 값(기준판 없음) rc 1", evaluate(ev, root, lambda c: (["x"], 0, ""), logs.append) == 1)
        t("eval 다른 판 경로 rc 1", evaluate(ev, root, lambda c: (["x"], 0, "a.0.1.0-alpha.1.nupkg"), logs.append) == 1)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print(f"baseline_fetch self-test: {'PASS' if not fails else 'FAIL ' + ','.join(fails)}")
    return 0 if not fails else 1


def main(argv):
    if argv and argv[0] == "--self-test":
        return self_test()
    ap = argparse.ArgumentParser(description="기준판 수집·평가(B25)")
    sub = ap.add_subparsers(dest="cmd")
    f = sub.add_parser("fetch")
    f.add_argument("--version", required=True)
    f.add_argument("--out", required=True)
    f.add_argument("--manifest", required=True)
    f.add_argument("--compare-dir")
    f.add_argument("--infra", default=FC.DEFAULT_INFRA)
    e = sub.add_parser("eval")
    e.add_argument("--out", required=True)
    try:
        a = ap.parse_args(argv)
    except SystemExit as x:
        return 0 if x.code == 0 else 2
    if a.cmd == "fetch":
        return fetch(a.version, a.out, a.manifest, a.compare_dir, infra=a.infra)
    if a.cmd == "eval":
        return evaluate(a.out)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
