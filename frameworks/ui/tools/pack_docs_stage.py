#!/usr/bin/env python3
# nupkg 에 실을 영역 docs/ 를 단계 폴더로 복사하고 docs 밖 상대 링크를 docs/_repo/ 사본으로 고쳐 쓰는 도구(B17 D8, UTODO-0035)
"""사용: pack_docs_stage.py [--src docs] [--out bin_pkg/docs_stage] [--check-only] | --self-test

- <src>/** 를 <out>/docs/** 로 복사한다(원본은 고치지 않는다). 상대 경로는 영역 루트 기준이다.
- .md 의 상대 링크(인라인 `](대상)`·참조 정의 `[x]: 대상`)를 원본 위치 기준으로 푼다.
  · docs 안 대상: 그대로 둔다(파일이 없으면 unresolved).
  · docs 밖·저장소 안 대상: <out>/docs/_repo/<저장소 상대경로> 로 복사하고 링크를 그 위치로 고친다.
    복사한 _repo 문서의 링크도 같은 규칙으로 따라간다.
  · 저장소 밖·없는 파일·docs 밖 폴더: unresolved.
- 코드 펜스(``` ~~~)와 인라인 코드 안의 링크, URL(스킴)·앵커(#)·절대 경로는 건드리지 않는다.
- stdout 마지막 줄 JSON {files, rewritten, unresolved, rewritten_links, unresolved_links}. unresolved>0 이면 rc 1, 인자 오류 rc 2.
- --check-only: 파일을 쓰지 않고 판정만 한다.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.parse

TOOLS = os.path.dirname(os.path.abspath(__file__))
AREA = os.path.dirname(TOOLS)
LINK_INLINE = re.compile(r"(!?\[[^\]]*\]\()(<[^>]*>|[^)\s]+)((?:\s+\"[^\"]*\")?\))")
LINK_REF = re.compile(r"^(\s{0,3}\[[^\]]+\]:\s*)(<[^>]*>|\S+)(.*)$")
FENCE = re.compile(r"^\s{0,3}(```|~~~)")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def find_repo(start):
    # .git(폴더 또는 파일)이 있는 가장 가까운 상위 폴더를 저장소 루트로 본다. 없으면 영역의 두 단계 위
    d = os.path.abspath(start)
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        up = os.path.dirname(d)
        if up == d:
            return os.path.normpath(os.path.join(AREA, "..", ".."))
        d = up


def code_spans(line):
    spans, i = [], 0
    while True:
        a = line.find("`", i)
        if a < 0:
            return spans
        n = len(line[a:]) - len(line[a:].lstrip("`"))
        b = line.find("`" * n, a + n)
        if b < 0:
            return spans
        spans.append((a, b + n))
        i = b + n


def in_spans(pos, spans):
    return any(a <= pos < b for a, b in spans)


class Stager:
    def __init__(self, src, out, repo, write):
        self.src, self.repo, self.write = os.path.realpath(src), os.path.realpath(repo), write
        self.dst = os.path.join(out, "docs")
        self.rewritten, self.unresolved, self.files = [], [], 0
        self.queue, self.done = [], set()

    def staged_of(self, real):
        # 원본 실제 경로 → 단계 폴더 안 위치(docs 안이면 같은 상대 위치, 밖이면 _repo/<저장소 상대>)
        if real == self.src or real.startswith(self.src + os.sep):
            return os.path.join(self.dst, os.path.relpath(real, self.src)), True
        return os.path.join(self.dst, "_repo", os.path.relpath(real, self.repo)), False

    def fix(self, target, from_real, from_staged, label):
        raw = target[1:-1] if target.startswith("<") and target.endswith(">") else target
        if not raw or raw.startswith("#") or raw.startswith("/") or SCHEME.match(raw):
            return target
        path, sep, frag = raw.partition("#")
        path = path.split("?", 1)[0]
        if not path:
            return target
        real = os.path.realpath(os.path.join(os.path.dirname(from_real), urllib.parse.unquote(path)))
        inside_repo = real == self.repo or real.startswith(self.repo + os.sep)
        staged, in_docs = self.staged_of(real)
        if not os.path.exists(real) or not inside_repo or (not in_docs and os.path.isdir(real)):
            self.unresolved.append({"file": label, "link": raw})
            return target
        if not in_docs and real not in self.done:
            self.done.add(real)
            self.queue.append(real)
        new = os.path.relpath(staged, os.path.dirname(from_staged)).replace(os.sep, "/")
        old = os.path.relpath(real, os.path.dirname(from_real)).replace(os.sep, "/")
        if new == old:
            return target
        new = urllib.parse.quote(new, safe="/._-~") if "%" in path else new
        out = new + (sep + frag if sep else "")
        self.rewritten.append({"file": label, "from": raw, "to": out})
        return "<" + out + ">" if target.startswith("<") else out

    def process(self, real, staged):
        label = os.path.relpath(staged, self.dst).replace(os.sep, "/")
        with open(real, encoding="utf-8", newline="") as f:
            lines = f.read().split("\n")
        fenced = None
        for i, line in enumerate(lines):
            m = FENCE.match(line)
            if m:
                fenced = None if fenced == m.group(1) else (fenced or m.group(1))
                continue
            if fenced:
                continue
            spans = code_spans(line)
            r = LINK_REF.match(line)
            if r and not in_spans(r.start(2), spans):
                lines[i] = r.group(1) + self.fix(r.group(2), real, staged, label) + r.group(3)
                continue
            lines[i] = LINK_INLINE.sub(lambda mm: mm.group(0) if in_spans(mm.start(2), spans) else
                                       mm.group(1) + self.fix(mm.group(2), real, staged, label) + mm.group(3), line)
        if self.write:
            os.makedirs(os.path.dirname(staged), exist_ok=True)
            with open(staged, "w", encoding="utf-8", newline="") as f:
                f.write("\n".join(lines))

    def run(self):
        if self.write and os.path.isdir(self.dst):
            shutil.rmtree(self.dst)
        for root, dirs, names in os.walk(self.src):
            dirs.sort()
            for n in sorted(names):
                real = os.path.realpath(os.path.join(root, n))
                staged = os.path.join(self.dst, os.path.relpath(os.path.join(root, n), self.src))
                self.files += 1
                if n.lower().endswith(".md"):
                    self.process(real, staged)
                elif self.write:
                    os.makedirs(os.path.dirname(staged), exist_ok=True)
                    shutil.copy2(real, staged)
        while self.queue:
            real = self.queue.pop(0)
            staged, _ = self.staged_of(real)
            self.files += 1
            if real.lower().endswith(".md"):
                self.process(real, staged)
            elif self.write:
                os.makedirs(os.path.dirname(staged), exist_ok=True)
                shutil.copy2(real, staged)
        return {"files": self.files, "rewritten": len(self.rewritten), "unresolved": len(self.unresolved),
                "rewritten_links": self.rewritten, "unresolved_links": self.unresolved}


def stage(src, out, repo=None, write=True):
    return Stager(src, out, repo or find_repo(src), write).run()


def self_test():
    cases, fails = [], []

    def check(name, cond):
        cases.append(name)
        if not cond:
            fails.append(name)

    tmp = tempfile.mkdtemp(prefix="pack_docs_stage_selftest_")
    try:
        repo = os.path.join(tmp, "repo")
        os.makedirs(os.path.join(repo, ".git"))
        os.makedirs(os.path.join(repo, "docs", "standards"))
        os.makedirs(os.path.join(repo, "area", "docs", "api"))
        with open(os.path.join(repo, "docs", "standards", "std.md"), "w", encoding="utf-8") as f:
            f.write("# 표준\n[영역 안내](../../area/docs/README.md)\n[다른 표준](other.md)\n")
        with open(os.path.join(repo, "docs", "standards", "other.md"), "w", encoding="utf-8") as f:
            f.write("# 다른\n")
        with open(os.path.join(repo, "area", "docs", "README.md"), "w", encoding="utf-8") as f:
            f.write("# 안내\n[표준](../../docs/standards/std.md#절) [API](api/a.md) [웹](https://x.y/z)\n"
                    "[앵커](#위) ![그림](img.png) `[코드](../../nope.md)`\n```\n[펜스](../../nope.md)\n```\n"
                    "[ref]: ../../docs/standards/std.md\n")
        with open(os.path.join(repo, "area", "docs", "api", "a.md"), "w", encoding="utf-8") as f:
            f.write("# a\n[위로](../README.md) [표준](../../../docs/standards/std.md)\n")
        with open(os.path.join(repo, "area", "docs", "img.png"), "wb") as f:
            f.write(b"\x89PNG")
        out = os.path.join(tmp, "out")
        src = os.path.join(repo, "area", "docs")
        before = open(os.path.join(src, "README.md"), encoding="utf-8").read()
        r = stage(src, out, repo)
        st = os.path.join(out, "docs")
        readme = open(os.path.join(st, "README.md"), encoding="utf-8").read()
        check("1 unresolved 0", r["unresolved"] == 0)
        check("2 _repo 사본 생성", os.path.isfile(os.path.join(st, "_repo", "docs", "standards", "std.md")))
        check("3 링크 재작성+앵커 유지", "](_repo/docs/standards/std.md#절)" in readme)
        check("4 docs 안 링크 유지", "](api/a.md)" in readme)
        check("5 URL·앵커 유지", "](https://x.y/z)" in readme and "](#위)" in readme)
        check("6 코드·펜스 무변경", "`[코드](../../nope.md)`" in readme and "[펜스](../../nope.md)" in readme)
        check("7 참조 정의 재작성", "[ref]: _repo/docs/standards/std.md" in readme)
        check("8 하위 폴더 링크", "](../_repo/docs/standards/std.md)" in
              open(os.path.join(st, "api", "a.md"), encoding="utf-8").read())
        std = open(os.path.join(st, "_repo", "docs", "standards", "std.md"), encoding="utf-8").read()
        check("9 _repo 문서 링크 추적", "](../../../README.md)" in std and "](other.md)" in std
              and os.path.isfile(os.path.join(st, "_repo", "docs", "standards", "other.md")))
        check("10 바이너리 복사·원본 무변경", os.path.isfile(os.path.join(st, "img.png"))
              and open(os.path.join(src, "README.md"), encoding="utf-8").read() == before)
        check("11 파일 수(docs 3 + _repo 2)", r["files"] == 5 and len(os.listdir(st)) == 4)
        with open(os.path.join(src, "bad.md"), "w", encoding="utf-8") as f:
            f.write("[없음](../../docs/missing.md) [밖](../../../outside.md)\n")
        r2 = stage(src, os.path.join(tmp, "out2"), repo, write=False)
        check("12 풀 수 없는 링크 2건·check-only 미기록", r2["unresolved"] == 2
              and not os.path.exists(os.path.join(tmp, "out2")))
        rc = main(["--src", src, "--out", os.path.join(tmp, "out3"), "--check-only"], repo=repo)
        check("13 unresolved 면 rc 1", rc == 1)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for n in cases:
        print(("FAIL " if n in fails else "PASS ") + n)
    print("SELFTEST %s %d/%d" % ("PASS" if not fails else "FAIL", len(cases) - len(fails), len(cases)))
    return 0 if not fails else 1


def main(argv, repo=None):
    src, out, check_only = "docs", os.path.join("bin_pkg", "docs_stage"), False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--self-test":
            return self_test()
        if a in ("--src", "--out") and i + 1 < len(argv):
            if a == "--src":
                src = argv[i + 1]
            else:
                out = argv[i + 1]
            i += 2
            continue
        if a == "--check-only":
            check_only, i = True, i + 1
            continue
        if a in ("-h", "--help"):
            print(__doc__)
            return 0
        print("알 수 없는 인자: %s" % a, file=sys.stderr)
        return 2
    src = src if os.path.isabs(src) else os.path.join(AREA, src)
    out = out if os.path.isabs(out) else os.path.join(AREA, out)
    if not os.path.isdir(src):
        print("docs 폴더 없음: %s" % src, file=sys.stderr)
        return 2
    real_out = os.path.realpath(out)
    if real_out in (os.path.realpath(AREA), os.path.realpath(src)) or os.path.realpath(src).startswith(real_out + os.sep):
        print("출력 폴더가 영역 루트·원본 docs 와 겹친다: %s" % out, file=sys.stderr)
        return 2
    r = stage(src, out, repo, write=not check_only)
    for x in r["unresolved_links"]:
        print("unresolved %s -> %s" % (x["file"], x["link"]), file=sys.stderr)
    print(json.dumps(r, ensure_ascii=False))
    return 1 if r["unresolved"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
