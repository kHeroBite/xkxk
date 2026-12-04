# 게시 판의 원천 스냅샷(경로별 git blob id·sha256)과 게시 매니페스트(nupkg 11개 sha256·크기·pack 로그·기준 커밋)를 남기는 도구(B25 D-B25-9·§2-5)
"""사용(영역 루트 기준):
  python3 -B tools/release_manifest.py sources --out logs/b25/source_hashes.json
  python3 -B tools/release_manifest.py publish --feed artifacts/feed --pack-log logs/pack_local_<시각>.log --out logs/b25/publish_manifest.json
  python3 -B tools/release_manifest.py --self-test
sources: 영역(frameworks/ui) 의 src·templates·mcp·docs 아래 추적 파일(git ls-files)과 새 파일(git status --porcelain -uall 의 '??')마다
         `git hash-object`(저장소 필터 적용) blob id·sha256·mtime 을 저장소 최상위 기준 경로(frameworks/ui/… 접두)로 남긴다.
         추적 중인데 작업 트리에 없는 파일은 deleted 목록에 둔다. pack 직전에 한 번 돌린다.
publish: src props 판의 게시 대상(feed_config.targets 에서 Avalonia.Browser 제외 = xkxk 패키지)을 --feed 에서 찾아 이름·sha256·크기를,
         pack 로그 경로·머리 시작 시각·.rc, base_sha(git rev-parse HEAD)·created_at 과 함께 쓴다. 게시 전에 한 번만 쓴다(덮어쓰기 거부).
rc: 0 성공 · 1 대상 누락·pack 로그 rc≠0·이미 있음 · 2 입력 오류·git 실패.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import feed_config as FC  # noqa: E402

AREAS = ("src", "templates", "mcp", "docs")
START_RE = re.compile(r"^# pack_local start (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", re.M)


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def git(top, *a, inp=None):
    p = subprocess.run(["git", "-c", "core.quotepath=off", "-C", top] + list(a), input=inp, capture_output=True, text=True, timeout=120)
    return p.returncode, p.stdout, p.stderr


def repo_top(root):
    rc, out, _ = git(root, "rev-parse", "--show-toplevel")
    return out.strip() if rc == 0 else ""


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sources(out, root=ROOT):
    top = repo_top(root)
    if not top:
        print("git 저장소가 아니다")
        return 2
    pre = os.path.relpath(root, top).replace(os.sep, "/").strip(".") + "/" if os.path.relpath(root, top) != "." else ""
    specs = [pre + a for a in AREAS]
    rc, tracked, err = git(top, "ls-files", "-z", "--", *specs)
    rc2, st, _ = git(top, "status", "--porcelain", "-uall", "-z", "--", *specs)
    if rc or rc2:
        print(f"git 실패 ls-files rc={rc} status rc={rc2}")
        return 2
    paths = set(x for x in tracked.split("\0") if x)
    news = [e[3:] for e in st.split("\0") if e.startswith("?? ")]
    paths |= set(news)
    exist = sorted(p for p in paths if os.path.isfile(os.path.join(top, p)))
    deleted = sorted(p for p in paths if not os.path.lexists(os.path.join(top, p)))
    rc, ids, err = git(top, "hash-object", "--stdin-paths", inp="\n".join(exist) + "\n") if exist else (0, "", "")
    ids = ids.split()
    if rc or len(ids) != len(exist):
        print(f"git hash-object 실패 rc={rc} ids={len(ids)}/{len(exist)}")
        return 2
    files = {}
    for p, b in zip(exist, ids):
        fp = os.path.join(top, p)
        files[p] = {"blob": b, "sha256": sha_file(fp), "mtime": datetime.datetime.fromtimestamp(os.path.getmtime(fp)).astimezone().isoformat(timespec="seconds")}
    _, head, _ = git(top, "rev-parse", "HEAD")
    doc = {"created_at": now(), "head": head.strip(), "prefix": pre, "areas": list(AREAS), "count": len(files),
           "new": sorted(n for n in news if n in files), "deleted": deleted, "files": files}
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(f"release_manifest sources files={len(files)} new={len(doc['new'])} deleted={len(deleted)} head={doc['head'][:12]} out={out}")
    return 0


def version_of(root):
    t = open(os.path.join(root, "src", "Directory.Build.props"), encoding="utf-8").read()
    m = re.search(r"<PackageVersion>\s*([^<\s]+)\s*</PackageVersion>", t)
    return m.group(1) if m else ""


def rc_of(log):
    """pack 로그의 rc 파일 내용. 규칙은 pack_local.sh 의 `$LOG.rc`(= `<로그>.log.rc`) 하나뿐이다(실측). 없으면 None."""
    p = log + ".rc"
    return open(p).read().strip() if os.path.isfile(p) else None


def xkxk_targets(ver):
    return [n for n in FC.targets(ver) if n.startswith("xkxk.")]


def publish(feed, pack_log, out, root=ROOT):
    if os.path.exists(out):
        print(f"이미 있음: {out} — 게시 매니페스트는 덮어쓰지 않는다(게시 뒤 재pack 금지)")
        return 1
    ver = version_of(root)
    if not ver or not os.path.isdir(feed) or not os.path.isfile(pack_log):
        print(f"입력 오류 version={ver or '없음'} feed={os.path.isdir(feed)} pack_log={os.path.isfile(pack_log)}")
        return 2
    want = xkxk_targets(ver)
    items, miss = [], []
    for n in want:
        p = os.path.join(feed, n)
        if os.path.isfile(p):
            items.append({"name": n, "sha256": sha_file(p), "size": os.path.getsize(p)})
        else:
            miss.append(n)
    head_txt = open(pack_log, encoding="utf-8", errors="replace").read(4000)
    m = START_RE.search(head_txt)
    prc = rc_of(pack_log)
    top = repo_top(root)
    _, base, _ = git(top or root, "rev-parse", "HEAD")
    doc = {"version": ver, "created_at": now(), "base_sha": base.strip(), "feed": os.path.relpath(os.path.abspath(feed), root),
           "pack_log": os.path.relpath(os.path.abspath(pack_log), root), "pack_log_start": m.group(1) if m else None,
           "pack_log_rc": prc, "expected": len(want), "count": len(items), "missing": miss, "items": items}
    rc = 0 if not miss and prc == "0" and m else 1
    doc["rc"] = rc
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(f"release_manifest publish version={ver} items={len(items)}/{len(want)} pack_log_rc={prc} start={doc['pack_log_start']} "
          f"base={doc['base_sha'][:12]} rc={rc} out={out}")
    return rc


def self_test():
    import shutil
    import tempfile
    base = tempfile.mkdtemp(prefix="relman_st_")
    fails = []

    def t(name, cond):
        print(f"  {'ok ' if cond else 'NG '} {name}")
        if not cond:
            fails.append(name)
    try:
        top = os.path.join(base, "repo")
        root = os.path.join(top, "frameworks", "ui")

        def w(rel, s):
            p = os.path.join(root, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(s)
        w("src/Directory.Build.props", "<Project><PropertyGroup><PackageVersion>9.9.9</PackageVersion></PropertyGroup></Project>\n")
        w("src/a/A.cs", "// a\n")
        w("docs/한글.md", "# 문서\n")
        w("docs/gone.md", "x\n")
        w("tools/skip.py", "# 범위 밖\n")
        for a in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"], ["add", "-A"], ["commit", "-qm", "c"]):
            git(top, *a)
        os.remove(os.path.join(root, "docs", "gone.md"))
        w("mcp/new.txt", "새 파일\n")
        out = os.path.join(base, "s.json")
        rc = sources(out, root)
        d = json.load(open(out, encoding="utf-8"))
        fs = d["files"]
        t("sources rc 0·접두 경로·범위 밖 제외", rc == 0 and "frameworks/ui/docs/한글.md" in fs and not any("tools/" in k for k in fs))
        t("새 파일 포함·삭제 파일 deleted", "frameworks/ui/mcp/new.txt" in d["new"] and d["deleted"] == ["frameworks/ui/docs/gone.md"])
        git(top, "add", "-A")
        git(top, "commit", "-qm", "c2")
        _, tree, _ = git(top, "ls-tree", "-r", "HEAD")
        blobs = {ln.split("\t", 1)[1]: ln.split()[2] for ln in tree.splitlines()}
        t("blob id = 커밋 트리 blob", all(blobs.get(k) == v["blob"] for k, v in fs.items()))
        feed = os.path.join(base, "feed")
        os.makedirs(feed)
        names = xkxk_targets("9.9.9")
        for n in names:
            with open(os.path.join(feed, n), "wb") as f:
                f.write(n.encode())
        log = os.path.join(base, "pack_local_x.log")
        with open(log, "w") as f:
            f.write("# pack_local start 2026-12-04 12:00:00 variant=none version=9.9.9\n")
        with open(log + ".rc", "w") as f:
            f.write("0\n")
        pm = os.path.join(base, "p.json")
        rc = publish(feed, log, pm, root)
        d = json.load(open(pm, encoding="utf-8"))
        t("publish 11개 rc 0·시작 시각", rc == 0 and d["count"] == 11 == len(names) and d["pack_log_start"] == "2026-12-04 12:00:00")
        t("publish 덮어쓰기 거부 rc 1", publish(feed, log, pm, root) == 1)
        os.remove(os.path.join(feed, names[3]))
        t("publish 대상 누락 rc 1", publish(feed, log, os.path.join(base, "p2.json"), root) == 1)
        with open(log + ".rc", "w") as f:
            f.write("1\n")
        t("publish pack 로그 rc≠0 rc 1", publish(feed, log, os.path.join(base, "p3.json"), root) == 1)
        os.remove(log + ".rc")
        with open(log[:-4] + ".rc", "w") as f:  # 옛 이름(<로그>.rc)만 있고 pack_local 규칙 <로그>.log.rc 는 없음
            f.write("0\n")
        with open(os.path.join(feed, names[3]), "wb") as f:
            f.write(names[3].encode())
        t("publish 옛 이름 .rc 만 있음 rc 1", publish(feed, log, os.path.join(base, "p4.json"), root) == 1
          and json.load(open(os.path.join(base, "p4.json")))["pack_log_rc"] is None)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print(f"release_manifest self-test: {'PASS' if not fails else 'FAIL ' + ','.join(fails)}")
    return 0 if not fails else 1


def main(argv):
    if argv and argv[0] == "--self-test":
        return self_test()
    ap = argparse.ArgumentParser(description="원천 스냅샷·게시 매니페스트(B25)")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("sources")
    s.add_argument("--out", required=True)
    p = sub.add_parser("publish")
    p.add_argument("--feed", required=True)
    p.add_argument("--pack-log", required=True)
    p.add_argument("--out", required=True)
    try:
        a = ap.parse_args(argv)
    except SystemExit as x:
        return 0 if x.code == 0 else 2
    if a.cmd == "sources":
        return sources(a.out)
    if a.cmd == "publish":
        return publish(a.feed, a.pack_log, a.out)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
