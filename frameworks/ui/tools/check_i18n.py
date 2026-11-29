# 다국어(Q17) 정적 검사 — ① 언어별 키 집합 일치 ② 화면에 보이는 하드코딩 한글(axaml·cs) ③ 사용된 키가 사전에 있는지
"""
사용: python3 tools/check_i18n.py [--root .] [--report-only] [--json 결과.json] [--remote]
--remote: 실행 중 앱(진단 빌드, PD_REMOTE_INFO 또는 기본 연결 정보)의 lang.get keys·languages 와 i18n.missing 을 소스 사전과 대조(사전 실제 로드 확인).
사전: src/*/Localization/<영역>.<언어>.json 과 testbed/*/Localization/<영역>.<언어>.json (평면 {"키":"값"}, 기본 언어 ko, 영역에 점 허용 — 예 testbed.extend).
① 영역마다 ko 키 집합 = en 키 집합, 빈 값 없음, 키 접두(첫 마디)가 영역 이름과 같은지(소유 구분, 경고) — 위반 시 실패.
   ko·en 이 아닌 언어 파일(예 testbed.extend.ja.json)은 대조에서 빼고 ③ 사용 키 검사에만 넣는다.
② 하드코딩 한글: axaml 의 속성 값·요소 본문, cs 의 문자열 리터럴 중 한글이 든 것.
   제외: 주석·XML 주석, AutomationId·x:Name·Name·Classes·x:Key, Diagnostics/·Localization/ 폴더, bin·obj,
   개발자 전용 출력(Log·Trace·Warn·Console.Write·Debug.·Exception·RecordStep·SetText·TimeOperation·Op() — AddLog·_log 는 화면 로그 패널이라 검사 대상,
   호스트 정적 문서(wwwroot html·js, Android Resources·Manifest)의 한글은 '호스트' 로 따로 센다,
   제품 이름(고유명사, check_i18n_rules.PRODUCT_NAMES — 예 별별UI)은 지운 뒤 판정한다,
   줄 끝 `// i18n-ok` 표시(의도적 예외 — 사유를 함께 적는다). --report-only 면 ②는 보고만 하고 실패로 치지 않는다(이관 중).
③ axaml {loc:Tr 키}·{loc:Tr Key=키}, cs Loc.Tr("키" / Loc.Instance["키"] 의 키가 사전에 있어야 한다 — 없으면 실패.
   점으로 끝나는 키(코드에서 값을 이어 붙이는 동적 접두, 예 "notify.cat." + 분류)는 그 접두로 시작하는 키가 있으면 통과.
모듈: 측정 check_i18n_scan.py · 규칙(사전 대조·허용 목록·④·⑤) check_i18n_rules.py · 조립·판정·기록 이 파일. 옛 상수·함수 이름은 이 파일에서 그대로 가져올 수 있다(재수출).
종료 코드: 0=통과, 1=실패.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I(격리 실행)에서도 같은 폴더 모듈을 찾게
# 재수출: 다른 도구·판정이 check_i18n 에서 읽던 상수·함수 위치를 유지한다(B14 D7 분할)
from check_i18n_rules import (  # noqa: E402,F401  ①·④·⑤ 규칙(분리 모듈)
    AREA_PREFIX_ALIASES, CMP_LANGS, ITEMTPL_ALLOW, PRODUCT_NAMES, check_dicts, check_host_copies, load_dicts,
    scan_item_templates)
from check_i18n_scan import (  # noqa: E402,F401  ② 측정(분리 모듈)
    ATTR, CS_STR, HANGUL, HOST_GLOBS, KEY_AXAML, KEY_CS, LOG_CALL, SKIP_ATTRS, SKIP_DIRS, SKIP_PATHS, _skip_path,
    scan_axaml, scan_cs, scan_hosts, strip_cs_comments, walk)


def check_remote(dicts, keys, problems):
    """실행 중 앱의 사전 로드 확인: lang.get keys == 소스 ko 키 합계, 언어 목록 == 소스 언어, 언어마다 i18n.missing count == 0.
    점이 든 영역(예 testbed.extend)은 시험대 옵션을 켤 때만 등록되는 확장 사전이라 기본 기동 대조에서 뺀다."""
    import pdctl
    info = pdctl.load_info()

    def call(cmd, **args):
        resp = json.loads(pdctl.curl(info, "api/cmd", json.dumps({"cmd": cmd, "args": args})))
        return resp.get("result") if resp.get("ok") else {"error": resp.get("error")}

    base = {a: v for a, v in dicts.items() if "." not in a}
    base_keys = set().union(*[set(v.get("ko", {})) for v in base.values()]) if base else set()
    got = call("lang.get") or {}
    langs = sorted({lang for a in base.values() for lang in a})
    loaded = sorted(x.get("code") for x in got.get("languages") or [])
    print("원격 lang.get: language=%s keys=%s languages=%s (소스 ko 키 %d, 언어 %s)" % (
        got.get("language"), got.get("keys"), loaded, len(base_keys), langs))
    if got.get("keys") != len(base_keys):
        problems.append("원격 사전 키 수 %s ≠ 소스 %d (사전 로드 실패·빌드가 소스보다 오래됨)" % (got.get("keys"), len(base_keys)))
    if loaded != langs:
        problems.append("원격 언어 %s ≠ 소스 %s" % (loaded, langs))
    for lang in langs:
        if lang == "ko":
            continue
        miss = call("i18n.missing", lang=lang) or {}
        print("원격 i18n.missing lang=%s: count=%s" % (lang, miss.get("count")))
        if miss.get("count") != 0:
            problems.append("원격 i18n.missing lang=%s count=%s 예 %s" % (lang, miss.get("count"), (miss.get("keys") or [])[:5]))


def main(argv):
    p = argparse.ArgumentParser(description="다국어 정적 검사(Q17)")
    p.add_argument("--root", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    p.add_argument("--report-only", action="store_true", help="② 하드코딩 한글은 보고만(실패로 치지 않음)")
    p.add_argument("--json", default=None)
    p.add_argument("--remote", action="store_true",
                   help="실행 중 앱(진단 빌드)에 lang.get·i18n.missing 을 물어 사전이 실제로 로드됐는지 대조(PD_REMOTE_INFO 사용)")
    a = p.parse_args(argv)
    root = os.path.abspath(a.root)
    problems, warns, hard, used, tpl_hits = [], [], [], [], []
    dicts = load_dicts(root)
    keys = check_dicts(dicts, problems, warns)
    check_host_copies(root, dicts, problems)
    if a.remote:
        check_remote(dicts, keys, problems)
    for sub in ("src", "testbed"):
        for f in walk(os.path.join(root, sub), {".axaml"}):
            scan_axaml(f, hard, used, tpl_hits)
    judge_item_templates(root, tpl_hits, problems, warns)
    for sub in ("src", "testbed"):
        for f in walk(os.path.join(root, sub), {".cs"}):
            scan_cs(f, hard, used)
    scan_hosts(root, hard)
    judge_unknown_keys(root, used, keys, problems)
    by_file = group_by_file(root, hard)
    fail = bool(problems) or (bool(hard) and not a.report_only)
    print_report(keys, used, hard, by_file, warns, problems)
    if a.json:
        write_json(a.json, keys, used, problems, warns, by_file, a.report_only, hard, fail)
    print("결과:", "실패" if fail else "통과")
    return 1 if fail else 0


# ── main 이 조립하는 단위: 측정(scan_* — check_i18n_scan) / 판정(judge_*) / 기록(print_report·write_json) ──

def judge_item_templates(root, tpl_hits, problems, warns):
    """판정 ④: ItemTemplate 없는 표시 경로는 허용 목록 밖이면 실패(lead 02:0x — 새로 생기는 경고는 계속 실패)."""
    for f, n, tag, src in tpl_hits:
        rel = os.path.relpath(f, root).replace(os.sep, "/")
        why = ITEMTPL_ALLOW.get((rel, src))
        line = "④ 표시 경로: %s:%d <%s ItemsSource=%s> ItemTemplate 없음 — 항목 ToString 이 지역화 문자열이면 언어 전환 미갱신" % (rel, n, tag, src)
        if why:
            warns.append(line + " [허용: %s]" % why)
        else:
            problems.append(line)


def judge_unknown_keys(root, used, keys, problems):
    """판정 ③: 사전에 없는 키. 점으로 끝나는 키는 동적 접두(예 "notify.cat." + 분류) — 그 접두로 시작하는 키가 하나라도 있으면 통과."""
    unknown = [(f, n, k) for f, n, k in used
               if k not in keys and not (k.endswith(".") and any(x.startswith(k) for x in keys))]
    problems += ["③ 사전에 없는 키 %s (%s:%d)" % (k, os.path.relpath(f, root), n) for f, n, k in unknown]


def group_by_file(root, hard):
    """하드코딩 한글을 파일별로 묶는다."""
    by_file = {}
    for f, n, t in hard:
        by_file.setdefault(os.path.relpath(f, root), []).append((n, t))
    return by_file


def print_report(keys, used, hard, by_file, warns, problems):
    """기록: 콘솔 보고(결과 줄은 main 이 JSON 뒤에 찍는다)."""
    print("사전 키 %d · 사용 %d · 하드코딩 한글 %d건(%d파일)" % (len(keys), len(used), len(hard), len(by_file)))
    for f, items in sorted(by_file.items(), key=lambda x: -len(x[1])):
        print("  ② %-60s %3d건  예: %s:%s" % (f, len(items), items[0][0], items[0][1]))
    for w in warns:
        print("  경고 " + w)
    for pr in problems:
        print("  실패 " + pr)


def write_json(path, keys, used, problems, warns, by_file, report_only, hard, fail):
    """기록: 결과 JSON."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"keys": len(keys), "used": len(used), "problems": problems, "warnings": warns,
                   "hardcoded": [{"file": k, "items": v} for k, v in by_file.items()],
                   # gate 근거용(lead 02:4x): 실행 조건·종료 코드를 결과에 같이 남긴다
                   "reportOnly": report_only, "hardcodedCount": len(hard), "rc": 1 if fail else 0,
                   "result": "실패" if fail else "통과"}, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
