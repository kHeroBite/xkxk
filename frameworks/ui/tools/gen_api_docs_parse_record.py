# record 컴파일러 생성 멤버(연산자 ==/!=·<Clone>$)를 PublicAPI txt 줄에서 분류하는 gen_api_docs_parse 보조 모듈
"""classify_member(base, mods, short, full, sig) -> (name, member_kind, returns, const_value) 또는 None.

- `operator ==(...) -> bool` 등 연산자 멤버 = member_kind 'operator', 이름 'operator ==' (사용자가 직접 정의한 연산자도 같다).
- `<Clone>$() -> T!` 처럼 이름이 `<...>$` 인 컴파일러 생성 멤버 = member_kind 'generated'(렌더러가 명세에서 뺀다).
- 그 밖의 줄은 base(gen_api_docs_parse 의 기존 분류기)에 그대로 맡긴다 — 기존 출력은 바뀌지 않는다.
- `~` 접두(nullable-oblivious 표지)는 gen_api_docs_parse._strip_mods 가 벗긴다.
"""
import re

_OPERATOR = re.compile(r"operator\s*([^\s(]+)\s*\(")
_GENERATED = re.compile(r"<[^<>()]+>\$")


def classify_member(base, mods, short, full, sig):
    body, _, returns = sig.rpartition(" -> ")
    if body:
        m = _OPERATOR.match(body)
        if m:
            return "operator " + m.group(1), "operator", returns, None
        m = _GENERATED.match(body)
        if m:
            return m.group(0), "generated", returns, None
    return base(mods, short, full, sig)
