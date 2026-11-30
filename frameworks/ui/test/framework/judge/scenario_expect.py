# B15 시나리오 expect 문법(D8·D9) 해석기 — select 경로·op 평가·--check 형식 검사·느슨한 JSON 읽기(앱 없이 동작, scenario_judge.py 가 import)
"""
형식 정본: plan/05_아키텍처/02_별별UI_프레임워크화_계획_부록/a14_시험대_설정패널_시나리오.md (D2·D8·D9).
expect: {id, desc, source:registry(registry.dump)|scenario(scenario.dump)|ext(ext.info)|remote(cmd — 읽기 전용 허용 목록, menu.open 은 close=true 강제), cmd?, args?, select, op, value?}
select: 점 구분 조각 = 이름 + 괄호 0개 이상 — `[키=값]`(배열 첫 일치, bool 은 true/false) `[n]`(음수 허용) `{리터럴 키}`(점 든 키), 빈 문자열 = 전체.
  예: menus[id=xkxk.file].hidden · strings.probe{testbed.sc.key}. op 는 OPS(delta 는 적용 전 대비 수치 차, 배열·사전은 길이).
"""
import json, re  # noqa: E401

SCHEMA = "xkxk.testbed.scenario/1"
SOURCES = ("registry", "scenario", "ext", "remote")
IMPLICIT = {"registry": "registry.dump", "scenario": "scenario.dump", "ext": "ext.info"}  # 원천별 원격 명령(cmd 를 적으면 이 값과 같아야 한다)
REMOTE_ALLOWED = ("menu.open", "menu.icons", "ui.find", "lang.get", "status", "docs.list", "registry.dump", "ext.info", "scenario.dump")
NUM_OPS = ("count", "gte", "lte", "delta")
NEED_VALUE = ("equals", "notEquals", "contains", "notContains") + NUM_OPS
OPS = NEED_VALUE + ("exists", "absent", "unchanged", "changed")
NEED_BEFORE = ("delta", "unchanged", "changed")
SECTIONS = ("menus", "commands", "windows", "icons", "theme", "fonts", "strings", "docks")
ID_KEYS = {"icons": "key", "commands": "id", "windows": "id", "menus": "id", "docks": "id"}
MENU_OPS = ("add", "hide", "remove")
DUP_EXEMPT = ("invalid",)  # invalid 는 같은 ID 두 번(중복 거부 확인)이 목적이라 섹션 안 중복 검사를 건너뛴다(D10)
SEG_RE = re.compile(r"([^.\[\]{}]*)((?:\[[^\]]*\]|\{[^}]*\})*)")
BRACKET_RE = re.compile(r"\[[^\]]*\]|\{[^}]*\}")
text_of = lambda x: "true" if x is True else "false" if x is False else "null" if x is None else str(x)  # noqa: E731
canon = lambda v: json.dumps(v, ensure_ascii=False, sort_keys=True)  # noqa: E731
sections_of = lambda d: {k for k in SECTIONS if isinstance(d, dict) and d.get(k)}  # noqa: E731


def loads_lenient(text):
    """// · /* */ 주석과 끝 쉼표를 허용해 읽는다(앱 ScenarioJsonContext 의 ReadCommentHandling=Skip·AllowTrailingCommas 와 같은 범위). BOM 무시."""
    text, out, i = text.lstrip("\ufeff"), [], 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                raise ValueError("닫히지 않은 /* 주석")
            i = j + 2
        else:
            if c in "]}":  # 끝 쉼표 제거(문자열 조각은 '"' 로 시작하므로 ',' 와 같을 수 없다)
                k = next((k for k in range(len(out) - 1, -1, -1) if not out[k].isspace()), -1)
                if k >= 0 and out[k] == ",":
                    del out[k]
            out.append(c)
            i += 1
    return json.loads("".join(out))


def parse_select(path):
    """select 문자열 → 단계 목록 [("key",이름)|("idx",n)|("match",키,값)]. 문법 오류는 ValueError."""
    if not isinstance(path, str):
        raise ValueError("select 는 문자열이어야 한다: %r" % (path,))
    if path == "":
        return []
    parts, buf, close = [], "", None
    for ch in path:
        if close:
            buf += ch
            close = None if ch == close else close
        elif ch == ".":
            parts.append(buf)
            buf = ""
        else:
            close = {"[": "]", "{": "}"}.get(ch)
            buf += ch
    if close:
        raise ValueError("괄호가 닫히지 않음: %r" % path)
    parts.append(buf)
    steps = []
    for p in parts:
        m = SEG_RE.fullmatch(p)
        if not p or not m:
            raise ValueError("잘못된 select 조각 %r (경로 %r)" % (p, path))
        if m.group(1):
            steps.append(("key", m.group(1)))
        for b in BRACKET_RE.findall(m.group(2)):
            body = b[1:-1]
            if not body:
                raise ValueError("빈 괄호 %r (경로 %r)" % (b, path))
            if b[0] == "{":
                steps.append(("key", body))
            elif re.fullmatch(r"-?\d+", body):
                steps.append(("idx", int(body)))
            elif "=" in body and body.split("=", 1)[0]:
                steps.append(("match",) + tuple(body.split("=", 1)))
            else:
                raise ValueError("괄호 안은 숫자 또는 키=값: %r (경로 %r)" % (b, path))
    return steps


def select(obj, path):
    """obj 에서 path 를 따라간다 → (found, value). 중간에 없으면 (False, None)."""
    cur = obj
    for st in parse_select(path):
        if st[0] == "key":
            if not isinstance(cur, dict) or st[1] not in cur:
                return False, None
            cur = cur[st[1]]
        elif st[0] == "idx":
            if not isinstance(cur, list) or not -len(cur) <= st[1] < len(cur):
                return False, None
            cur = cur[st[1]]
        else:
            hit = [x for x in cur if isinstance(x, dict) and st[1] in x and text_of(x[st[1]]) == st[2]] if isinstance(cur, list) else []
            if not hit:
                return False, None
            cur = hit[0]
    return True, cur


def num(v):
    """수치 해석: 수 → float, 숫자 문자열 → float, 배열·사전 → 길이, 그 밖(bool·None 포함) → None."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, (list, dict)):
        return float(len(v))
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def eq(a, b):
    """같음: bool 은 bool 끼리만, 기대값이 수면 수치 비교(숫자 문자열 허용), 아니면 그대로 비교."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(b, (int, float)) and not isinstance(b, bool) and not isinstance(a, (bool, list, dict)):
        n = num(a)
        return n is not None and abs(n - float(b)) < 1e-9
    return a == b


def contains(v, want):
    if isinstance(v, str):
        return isinstance(want, str) and want in v
    if isinstance(v, list):
        if any(eq(x, want) for x in v):
            return True
        return isinstance(want, dict) and any(isinstance(x, dict) and all(k in x and eq(x[k], w) for k, w in want.items()) for x in v)
    if isinstance(v, dict):
        return isinstance(want, str) and want in v
    return False


def short(v, n=160):
    s = v if isinstance(v, str) else canon(v)
    return s if len(s) <= n else s[:n] + "…"


def evaluate(exp, cur, before=None):
    """exp=expect 항목, cur=(found,value), before=적용 전 (found,value) 또는 None → (통과, 설명)."""
    op, want = exp.get("op"), exp.get("value")
    found, v = cur
    n, b = (num(v) if found else None), (num(before[1]) if before and before[0] else None)
    same = before is not None and before[0] == found and (not found or canon(before[1]) == canon(v))
    rules = {"exists": lambda: found and v is not None, "absent": lambda: not found or v is None,
             "equals": lambda: found and eq(v, want), "notEquals": lambda: not (found and eq(v, want)),
             "contains": lambda: found and contains(v, want), "notContains": lambda: not (found and contains(v, want)),
             "count": lambda: found and isinstance(v, (list, dict, str)) and len(v) == want,
             "gte": lambda: n is not None and n >= want, "lte": lambda: n is not None and n <= want,
             "delta": lambda: n is not None and b is not None and abs((n - b) - want) < 1e-9,
             "unchanged": lambda: same, "changed": lambda: before is not None and not same}
    if op not in rules:
        return False, "알 수 없는 op %r" % op
    detail = "got=%s" % (short(v) if found else "<없음>")
    if op in NEED_VALUE:
        detail += " want=%s" % short(want)
    if op in NEED_BEFORE:
        detail += " before=%s" % ("<읽지 않음>" if before is None else short(before[1]) if before[0] else "<없음>")
    return bool(rules[op]()), detail


def check_expect(e, where):
    """expect 항목 하나의 문법 오류 목록."""
    if not isinstance(e, dict):
        return ["%s: 항목이 객체가 아님" % where]
    w, op, src, val = "%s[%s]" % (where, e.get("id")), e.get("op"), e.get("source"), e.get("value")
    try:
        parse_select(e.get("select"))
        sel_err = None
    except ValueError as x:
        sel_err = str(x)
    rules = [(not isinstance(e.get("id"), str) or not e.get("id"), "id 없음"), (src not in SOURCES, "source %r ∉ %s" % (src, SOURCES)),
             (op not in OPS, "op %r ∉ %s" % (op, OPS)), (sel_err, sel_err), (op in NEED_VALUE and "value" not in e, "op %s 에 value 필요" % op),
             (op in NUM_OPS and (isinstance(val, bool) or not isinstance(val, (int, float))), "op %s 의 value 는 수" % op),
             (src == "remote" and e.get("cmd") not in REMOTE_ALLOWED, "remote cmd %r ∉ 허용 목록 %s" % (e.get("cmd"), REMOTE_ALLOWED)),
             (src != "remote" and "cmd" in e and e.get("cmd") != IMPLICIT.get(src), "source=%s 의 cmd 는 생략 또는 %s" % (src, IMPLICIT.get(src))), ("args" in e and not isinstance(e.get("args"), dict), "args 는 객체")]
    return ["%s: %s" % (w, m) for bad, m in rules if bad]


def check_scenario(d, stem):
    """시나리오 하나(파싱된 dict)의 형식 오류 목록. stem=파일 이름(확장자 없음)."""
    if not isinstance(d, dict):
        return ["%s: 최상위가 객체가 아님" % stem]
    errs = []
    E = errs.append
    if d.get("schema") != SCHEMA:
        E("%s: schema %r ≠ %s" % (stem, d.get("schema"), SCHEMA))
    if d.get("name") != stem:
        E("%s: name %r ≠ 파일 이름" % (stem, d.get("name")))
    for sec, key in ID_KEYS.items():
        items = d.get(sec, [])
        if not isinstance(items, list):
            E("%s: %s 가 배열이 아님" % (stem, sec))
            continue
        ids = [x.get(key) if isinstance(x, dict) else None for x in items]
        if any(not isinstance(i, str) or not i for i in ids):
            E("%s: %s 항목에 %s 없음" % (stem, sec, key))
        dup = sorted({i for i in ids if isinstance(i, str) and ids.count(i) > 1})
        if dup and stem not in DUP_EXEMPT:
            E("%s: %s 안 ID 중복 %s" % (stem, sec, dup))
    errs += ["%s: menus[%s].op %r ∉ %s" % (stem, m.get("id"), m.get("op"), MENU_OPS) for m in d.get("menus") or [] if isinstance(m, dict) and m.get("op", "add") not in MENU_OPS]
    bad = [s for s in ("theme", "fonts", "strings") if s in d and not isinstance(d[s], dict)] + \
        [s for s in ("run", "open") if not isinstance(d.get(s, []), list) or any(not isinstance(x, str) for x in d.get(s, []))]
    if bad:
        E("%s: 형식이 틀린 섹션 %s(theme·fonts·strings 는 객체, run·open 은 문자열 배열)" % (stem, bad))
    for sec in ("expect", "expectAfterReset"):
        lst = d.get(sec)
        if not isinstance(lst, list) or not lst:
            E("%s: %s 가 비었거나 배열이 아님" % (stem, sec))
            continue
        ids = [e.get("id") for e in lst if isinstance(e, dict)]
        if len(set(ids)) != len(ids):
            E("%s: %s 안 id 중복" % (stem, sec))
        for e in lst:
            errs += check_expect(e, "%s.%s" % (stem, sec))
    if stem != "invalid" and not any(isinstance(e, dict) and e.get("source") == "remote" for e in d.get("expect") or []):
        E("%s: D9 — expect 에 remote 원천(화면 상태) 항목이 1개 이상 필요" % stem)
    return errs


def _rejects(path):
    try:
        parse_select(path)
        return False
    except ValueError:
        return True


def self_test_cases():
    """select·op·형식 검사 사례 → [(이름, 통과)]. 앱 없이 돈다."""
    doc = {"menus": [{"id": "xkxk.file", "hidden": False}, {"id": "a.b", "hidden": True, "n": 3}],
           "probe": {"testbed.sc.k": "값"}, "items": 5, "list": ["x", "y"], "s": "Hello world", "f": "15"}
    sel = lambda p: select(doc, p)  # noqa: E731
    ev = lambda op, cur, value=None, before=None: evaluate({"op": op, "value": value}, cur, before)[0]  # noqa: E731
    bad_sel = [p for p in ("a..b", "a[", "a[]", "a[x]", "a{}", "a]b") if _rejects(p)]
    good = {"schema": SCHEMA, "name": "t", "menus": [{"id": "m1"}],
            "expect": [{"id": "e", "source": "remote", "cmd": "menu.open", "args": {"id": "xkxk.file"}, "select": "items", "op": "delta", "value": 1}],
            "expectAfterReset": [{"id": "r", "source": "registry", "select": "menus[id=m1]", "op": "absent"}]}
    noremote = json.loads(json.dumps(good))
    noremote["expect"][0] = {"id": "e", "source": "registry", "select": "menus[id=m1]", "op": "exists"}
    dup = json.loads(json.dumps(good))
    dup["menus"].append({"id": "m1"})
    badcmd = json.loads(json.dumps(good))
    badcmd["expect"][0]["cmd"] = "command.run"
    return [
        ("select 키·[키=값]·속성", sel("menus[id=a.b].n") == (True, 3)),
        ("select [키=값] bool 은 true/false 로 비교", sel("menus[hidden=true].id") == (True, "a.b")),
        ("select [n]·음수 인덱스", sel("menus[0].id") == (True, "xkxk.file") and sel("menus[-1].id") == (True, "a.b")),
        ("select {점 든 리터럴 키}", sel("probe{testbed.sc.k}") == (True, "값")),
        ("select 없는 키·범위 밖·불일치 → (False, None)", sel("nope") == sel("menus[9]") == sel("menus[id=zz]") == (False, None)),
        ("select 빈 문자열 = 전체", sel("") == (True, doc)),
        ("select 문법 오류 6종 거부", len(bad_sel) == 6),
        ("equals 수치(숫자 문자열 허용)", ev("equals", sel("f"), 15) and not ev("equals", sel("f"), 16)),
        ("equals bool 은 수와 섞지 않음", not ev("equals", (True, True), 1)),
        ("notEquals·없음은 notEquals 통과", ev("notEquals", sel("items"), 4) and ev("notEquals", (False, None), 4)),
        ("exists·absent(None 은 없음)", ev("exists", sel("items")) and ev("absent", (False, None)) and ev("absent", (True, None)) and not ev("exists", (True, None))),
        ("contains 문자열·배열·사전 키", ev("contains", sel("s"), "world") and ev("contains", sel("list"), "y") and ev("contains", sel("probe"), "testbed.sc.k")),
        ("contains 배열 안 부분 객체", ev("contains", sel("menus"), {"id": "a.b", "hidden": True})),
        ("notContains", ev("notContains", sel("list"), "z") and not ev("notContains", sel("list"), "x")),
        ("count 배열 길이", ev("count", sel("menus"), 2) and not ev("count", sel("menus"), 3)),
        ("gte·lte", ev("gte", sel("items"), 5) and ev("lte", sel("items"), 5) and not ev("gte", sel("items"), 6)),
        ("delta +1(배열 길이 포함)", ev("delta", (True, 6), 1, (True, 5)) and ev("delta", (True, [1, 2]), 1, (True, [1]))),
        ("delta 적용 전 없음 → FAIL", not ev("delta", (True, 6), 1, (False, None)) and not ev("delta", (True, 6), 1, None)),
        ("unchanged·changed", ev("unchanged", (True, {"a": 1}), None, (True, {"a": 1})) and ev("changed", (True, 2), None, (True, 1)) and not ev("unchanged", (False, None), None, (True, 1))),
        ("알 수 없는 op FAIL", not ev("bogus", (True, 1))),
        ("느슨한 JSON(주석·끝 쉼표·문자열 안 // 보존)", loads_lenient('﻿{ // c\n "a": "x//y,}", /* b */ "l": [1, 2,], }') == {"a": "x//y,}", "l": [1, 2]}),
        ("형식 검사 정상 0건", check_scenario(good, "t") == []),
        ("형식 검사 name≠파일 이름", any("name" in e for e in check_scenario(good, "u"))),
        ("D9 remote 없음 FAIL·invalid 는 면제", any("D9" in e for e in check_scenario(noremote, "t")) and not any("D9" in e for e in check_scenario(dict(noremote, name="invalid"), "invalid"))),
        ("섹션 안 ID 중복 FAIL·invalid 면제", any("중복" in e for e in check_scenario(dup, "t")) and not any("중복" in e for e in check_scenario(dict(dup, name="invalid"), "invalid"))),
        ("remote 허용 밖 cmd 거부", any("허용 목록" in e for e in check_scenario(badcmd, "t"))),
        ("원천과 같은 cmd 허용·다른 cmd 거부", check_expect({"id": "x", "source": "scenario", "cmd": "scenario.dump", "select": "a", "op": "exists"}, "t") == [] and check_expect({"id": "x", "source": "scenario", "cmd": "status", "select": "a", "op": "exists"}, "t") != []),
        ("수치 op 에 수 아닌 value 거부", check_expect({"id": "x", "source": "registry", "select": "a", "op": "count", "value": "2"}, "t") != []),
    ]
