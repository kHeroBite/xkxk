# 별별UI CI 정의 정합 판정기 — 저장소 루트 .gitlab-ci.yml(include local)과 영역 ci/gitlab-ci.yml(태그·resource_group·wsl.exe·ci_job.sh·rules changes·publish·consume manual+main·비밀 리터럴 0)을 검사한다(B18 D6)
# 사용: python3 -B ci_config_check.py [--root <저장소 루트, 기본 이 파일의 git toplevel>]  ·  python3 -B ci_config_check.py --self-test
# 종료코드: 0 PASS, 1 정합 위반, 2 입력 오류(파일 없음·YAML 파싱 실패·PyYAML 없음). 끝 줄 'ci_config_check jobs=<n> result=PASS|FAIL'
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

AREA_CI = "frameworks/ui/ci/gitlab-ci.yml"
TAG = "xkxk-win-shell"
GROUP = "xkxk-ui-build"
CHANGES_PREFIX = "frameworks/ui/"
STAGES = ["verify", "pack", "publish", "consume"]
MANUAL_STAGES = {"publish", "consume"}
RESERVED = {"stages", "variables", "include", "default", "workflow", "image", "services", "cache",
            "before_script", "after_script"}
SECRET_LITERALS = ["glpat-", "api/v4", "https://", "http://"]
SECRET_KEY_WORDS = ["TOKEN", "PASSWORD", "SECRET", "XKXK_FEED_"]


class InputError(Exception):
    pass


def load(path):
    try:
        import yaml
    except ImportError as e:
        raise InputError("PyYAML 없음: %s" % e)
    if not os.path.isfile(path):
        raise InputError("파일 없음: %s" % path)
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise InputError("YAML 파싱 실패 %s: %s" % (path, str(e).splitlines()[0]))
    if not isinstance(data, dict):
        raise InputError("최상위가 매핑이 아님: %s" % path)
    return data, text


def as_list(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def include_locals(data):
    out = []
    for item in as_list(data.get("include")):
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, dict) and isinstance(item.get("local"), str):
            out.append(item["local"])
    return [p.lstrip("/") for p in out]


def resolve(data, name, seen=None):
    # extends 를 따라 합친다(앞 템플릿 → 뒤 템플릿 → 작업 자신 순서로 덮어쓴다, 얕은 병합)
    seen = seen or set()
    if name in seen:
        raise InputError("extends 순환: %s" % name)
    seen.add(name)
    job = data.get(name)
    if not isinstance(job, dict):
        raise InputError("extends 대상 없음: %s" % name)
    merged = {}
    for parent in as_list(job.get("extends")):
        merged.update(resolve(data, parent, seen))
    merged.update({k: v for k, v in job.items() if k != "extends"})
    return merged


def check(repo):
    errs = []
    root_data, root_text = load(os.path.join(repo, ".gitlab-ci.yml"))
    locals_ = include_locals(root_data)
    if AREA_CI not in locals_:
        errs.append("루트 include local 에 %s 없음" % AREA_CI)
    for p in locals_:
        if not os.path.isfile(os.path.join(repo, p)):
            errs.append("include 대상 없음: %s" % p)
    root_jobs = [k for k in root_data if k not in RESERVED and k != "include"]
    if root_jobs:
        errs.append("루트 파일에 include 밖 키가 있음(공용 자리): %s" % ",".join(map(str, root_jobs)))
    data, text = load(os.path.join(repo, AREA_CI))
    for lit in SECRET_LITERALS:
        if lit in root_text or lit in text:
            errs.append("비밀·주소 리터럴 직접 기재: %s" % lit)
    stages = as_list(data.get("stages"))
    for s in STAGES:
        if s not in stages:
            errs.append("stages 에 %s 없음" % s)
    var_blocks = [("전역", data.get("variables"))]
    jobs = {}
    for name in data:
        if not isinstance(name, str) or name in RESERVED or name.startswith("."):
            continue
        if not isinstance(data[name], dict):
            continue
        jobs[name] = resolve(data, name)
    if not jobs:
        errs.append("작업이 없음")
    seen_stages = set()
    for name, job in sorted(jobs.items()):
        var_blocks.append((name, job.get("variables")))
        stage = job.get("stage", "test")
        seen_stages.add(stage)
        if TAG not in as_list(job.get("tags")):
            errs.append("%s: tags 에 %s 없음" % (name, TAG))
        if job.get("resource_group") != GROUP:
            errs.append("%s: resource_group 이 %s 가 아님(%r)" % (name, GROUP, job.get("resource_group")))
        script = "\n".join(str(x) for x in as_list(job.get("script")))
        if "wsl.exe" not in script or "ci_job.sh" not in script:
            errs.append("%s: script 가 wsl.exe 로 ci_job.sh 를 부르지 않음" % name)
        if "when" in job and job.get("when") != "never":
            errs.append("%s: 작업 단위 when 은 쓰지 않는다(rules 안에서만)" % name)
        rules = [r for r in as_list(job.get("rules")) if isinstance(r, dict)]
        if not rules:
            errs.append("%s: rules 없음" % name)
        for i, r in enumerate(rules):
            if r.get("when") == "never":
                continue
            ch = r.get("changes")
            paths = as_list(ch.get("paths") if isinstance(ch, dict) else ch)
            if not paths or not all(isinstance(p, str) and p.startswith(CHANGES_PREFIX) for p in paths):
                errs.append("%s: rules[%d] changes 가 %s** 로 한정되지 않음" % (name, i, CHANGES_PREFIX))
            if stage in MANUAL_STAGES:
                if r.get("when") != "manual":
                    errs.append("%s: rules[%d] when: manual 아님" % (name, i))
                cond = str(r.get("if", ""))
                if "CI_DEFAULT_BRANCH" not in cond and "main" not in cond:
                    errs.append("%s: rules[%d] if 가 main(기본 브랜치)으로 한정되지 않음" % (name, i))
            elif r.get("when") == "manual":
                errs.append("%s: %s 단계는 manual 이 아니어야 함" % (name, stage))
    for s in STAGES:
        if s not in seen_stages:
            errs.append("단계 %s 의 작업이 없음" % s)
    for where, block in var_blocks:
        if isinstance(block, dict):
            for k in block:
                if any(w in str(k).upper() for w in SECRET_KEY_WORDS):
                    errs.append("%s variables 에 비밀 키 %s 정의(러너 masked 변수로만)" % (where, k))
    return errs, len(jobs)


def main_check(repo):
    try:
        errs, n = check(repo)
    except InputError as e:
        print("ERROR %s" % e)
        print("ci_config_check jobs=0 result=FAIL")
        return 2
    for e in errs:
        print("NG %s" % e)
    print("ci_config_check jobs=%d result=%s" % (n, "PASS" if not errs else "FAIL"))
    return 0 if not errs else 1


GOOD_ROOT = "include:\n  - local: frameworks/ui/ci/gitlab-ci.yml\n"
JOB_T = """{name}:
  extends: .t
  stage: {stage}
  rules:
    - {rule}changes:
        - frameworks/ui/**/*
{extra}  script:
    - 'wsl.exe -e bash frameworks/ui/test/framework/ci/ci_job.sh --from-windows "$env:CI_PROJECT_DIR" {stage}'
"""
MAN = "if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'\n      "
MAN_EXTRA = "      when: manual\n      allow_failure: true\n"


def area_yaml(tpl="  tags: [xkxk-win-shell]\n  resource_group: xkxk-ui-build\n", jobs=None, head=""):
    jobs = jobs if jobs is not None else {
        s: (MAN if s in MANUAL_STAGES else "", MAN_EXTRA if s in MANUAL_STAGES else "") for s in STAGES}
    body = head + "stages: [verify, pack, publish, consume]\n.t:\n" + tpl
    for s, (rule, extra) in jobs.items():
        body += JOB_T.format(name="j_" + s, stage=s, rule=rule, extra=extra)
    return body


def self_test():
    J = {s: (MAN if s in MANUAL_STAGES else "", MAN_EXTRA if s in MANUAL_STAGES else "") for s in STAGES}
    cases = [
        ("정상", GOOD_ROOT, area_yaml(), 0),
        ("루트 파일 없음", None, area_yaml(), 2),
        ("루트 include 없음", "stages: [verify]\n", area_yaml(), 1),
        ("include 대상 없음", GOOD_ROOT + "  - local: frameworks/x/ci.yml\n", area_yaml(), 1),
        ("YAML 파싱 실패", GOOD_ROOT, "stages: [verify\n  bad: :\n", 2),
        ("tags 없음", GOOD_ROOT, area_yaml(tpl="  resource_group: xkxk-ui-build\n"), 1),
        ("resource_group 다름", GOOD_ROOT, area_yaml(tpl="  tags: [xkxk-win-shell]\n  resource_group: other\n"), 1),
        ("publish manual 아님", GOOD_ROOT, area_yaml(jobs=dict(J, publish=(MAN, "")) ), 1),
        ("consume main 한정 없음", GOOD_ROOT, area_yaml(jobs=dict(J, consume=("", MAN_EXTRA))), 1),
        ("verify 가 manual", GOOD_ROOT, area_yaml(jobs=dict(J, verify=("", MAN_EXTRA))), 1),
        ("consume 작업 없음", GOOD_ROOT, area_yaml(jobs={k: v for k, v in J.items() if k != "consume"}), 1),
        ("토큰 리터럴", GOOD_ROOT, area_yaml(head="# glpat-xxxx\n"), 1),
        ("주소 리터럴", GOOD_ROOT, area_yaml(head="# https://gitlab.example/api/v4/projects\n"), 1),
        ("변수 블록 비밀", GOOD_ROOT, area_yaml(head="variables:\n  XKXK_FEED_PUSH_TOKEN: abc\n"), 1),
        ("wsl.exe 없음", GOOD_ROOT, area_yaml().replace("wsl.exe -e bash ", "bash "), 1),
        ("changes 범위 밖", GOOD_ROOT, area_yaml().replace("frameworks/ui/**/*", "src/**/*", 1), 1),
    ]
    fails = 0
    for title, root_text, area_text, want in cases:
        d = tempfile.mkdtemp(prefix="ci_config_selftest_")
        try:
            if root_text is not None:
                with open(os.path.join(d, ".gitlab-ci.yml"), "w", encoding="utf-8") as f:
                    f.write(root_text)
            os.makedirs(os.path.join(d, "frameworks/ui/ci"))
            with open(os.path.join(d, AREA_CI), "w", encoding="utf-8") as f:
                f.write(area_text)
            try:
                errs, _ = check(d)
                got = 0 if not errs else 1
            except InputError:
                got = 2
        finally:
            shutil.rmtree(d, ignore_errors=True)
        ok = got == want
        fails += 0 if ok else 1
        print("%s %s (기대 rc=%d, 실제 rc=%d)" % ("PASS" if ok else "FAIL", title, want, got))
    print("ci_config_check self-test cases=%d failed=%d result=%s" % (len(cases), fails, "PASS" if not fails else "FAIL"))
    return 0 if not fails else 1


def default_repo():
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        out = subprocess.run(["git", "-C", here, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                             timeout=20)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return os.path.abspath(os.path.join(here, "../../../../.."))


def main():
    ap = argparse.ArgumentParser(description="별별UI CI 정의 정합 판정기")
    ap.add_argument("--root", help="저장소 루트(기본: git toplevel)")
    ap.add_argument("--self-test", action="store_true", help="임시 YAML 사례로 판정기 자체를 시험한다")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    return main_check(a.root or default_repo())


if __name__ == "__main__":
    sys.exit(main())
