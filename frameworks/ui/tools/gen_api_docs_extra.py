# PublicAPI txt 밖이지만 소비자에게 공개하기로 한 형식(명시 허용 목록)을 소스 .cs 에서 읽어 공개 표면 dict 에 더하는 모듈
"""add_extra(root, surface) 하나만 공개한다. 허용 목록 EXTRA_TYPES 의 정적 클래스만 읽고, 목록 밖 형식은 끌어오지 않는다.

- 대상: 소비자가 호출하는 확장 메서드 클래스(예 views 의 UiWindowViewRegistration). 공개 정적 메서드(public static)만 싣는다.
- 설명은 선언 바로 위 /// 의 <summary>·<remarks>(gen_api_docs_parse.xml_to_text 재사용), 제네릭 제약(where ...)은 설명 끝에 붙인다.
- 형식 이름이 PublicAPI 형식과 겹치면 PublicAPI 쪽을 우선하고 더하지 않는다.
"""
import os
import re

from gen_api_docs_parse import xml_to_text

# (소스 상대 경로, 형식 이름) — 새 형식은 여기 넣어야 명세에 실린다(views 전체를 끌어오지 않는다).
EXTRA_TYPES = [
    ("src/xkxk.frameworks.ui.views/Windows/UiWindowViewRegistration.cs", "UiWindowViewRegistration"),
    ("src/xkxk.frameworks.ui.views/Windows/IWindowOpenTracking.cs", "IWindowOpenTracking"),
]

# B16 공개 API 확대(ui·views·shell 전 공개 형식) — 이름 목록(GROUPS)에 없는 형식을 이름공간 접두로 묶는 그룹.
# gen_api_docs_render.PREFIX_GROUPS 뒤에 붙고, 위에서부터 먼저 맞는 그룹에 들어간다(긴 접두를 위에 둔다).
EXTRA_PREFIX_GROUPS = [
    ("14_기본UI_컨트롤", "xkxk.frameworks.ui.Controls"),
    ("14_기본UI_컨트롤", "xkxk.frameworks.ui.Input"),
    ("14_기본UI_컨트롤", "xkxk.frameworks.ui.Text"),
    ("14_기본UI_컨트롤", "xkxk.frameworks.ui.Motion"),
    ("15_셸_도킹", "xkxk.frameworks.ui.shell.Docking"),
    ("16_셸_테마", "xkxk.frameworks.ui.shell.Theming"),
    ("17_셸_뷰모델", "xkxk.frameworks.ui.shell.ViewModels"),
    ("18_셸_공통", "xkxk.frameworks.ui.shell"),
    ("19_화면조립", "xkxk.frameworks.ui.views"),
]


def extend_prefix_groups(prefix_groups):
    """prefix_groups(리스트)에 EXTRA_PREFIX_GROUPS 중 아직 없는 항목을 순서대로 붙인다(여러 번 불러도 한 번만 붙는다)."""
    for item in EXTRA_PREFIX_GROUPS:
        if item not in prefix_groups:
            prefix_groups.append(item)
    return prefix_groups


_NAMESPACE = re.compile(r"^\s*namespace\s+([\w.]+)\s*;", re.M)
_METHOD = re.compile(
    r"((?:[ \t]*///[^\n]*\n)+)[ \t]*public\s+static\s+([\w.<>?,\[\] ]+?)\s+(\w+)(<[^()>]*>)?\(([^)]*)\)"
    r"((?:\s*where\s+[^\n]+)*)\s*(?==>|\{)")
_TYPE = re.compile(r"((?:[ \t]*///[^\n]*\n)+)[ \t]*public\s+((?:static\s+|sealed\s+|abstract\s+)*)(class|interface)\s+(\w+)")
# 인터페이스 멤버(접근 한정자 없는 메서드 선언)
_IMETHOD = re.compile(r"((?:[ \t]*///[^\n]*\n)+)[ \t]*([\w.<>?,\[\] ]+?)\s+(\w+)\(([^)]*)\)\s*;")


def _doc(block):
    joined = " ".join(line.strip()[3:] for line in block.splitlines())
    out = {}
    for tag in ("summary", "remarks"):
        m = re.search(r"<%s>(.*?)</%s>" % (tag, tag), joined, flags=re.S)
        out[tag] = xml_to_text(m.group(1)) if m else ""
    return out


def _params(text):
    return re.sub(r"\s+", " ", text).strip()


def add_extra(root, surface):
    """surface['types'] 에 허용 목록 형식을 더하고 surface['namespaces'] 를 갱신한다(없는 파일·형식은 건너뜀)."""
    types = surface["types"]
    for rel, name in EXTRA_TYPES:
        try:
            with open(os.path.join(root, rel), encoding="utf-8-sig") as f:
                text = f.read()
        except OSError:
            continue
        mt = next((m for m in _TYPE.finditer(text) if m.group(4) == name), None)
        mn = _NAMESPACE.search(text)
        if name in types or not mt or not mn:
            continue
        full = mn.group(1) + "." + name
        d = _doc(mt.group(1))
        members = []
        is_iface = mt.group(3) == "interface"
        if is_iface:
            for m in _IMETHOD.finditer(text, mt.end()):
                doc = _doc(m.group(1))
                sig = "%s(%s) -> %s" % (m.group(3), _params(m.group(4)), m.group(2).strip())
                members.append({"name": m.group(3), "raw": full + "." + sig, "member_kind": "method", "returns": m.group(2).strip(),
                                "const_value": None, "sig": None, "summary": doc["summary"]})
        for m in ([] if is_iface else _METHOD.finditer(text)):
            doc = _doc(m.group(1))
            where = re.sub(r"\s+", " ", m.group(6)).strip()
            summary = doc["summary"] + (" 제약: %s." % ", ".join("`%s`" % c.strip() for c in re.split(r"\bwhere\s+", where) if c.strip()) if where else "")
            sig = "%s%s(%s) -> %s" % (m.group(3), m.group(4) or "", _params(m.group(5)), m.group(2).strip())
            members.append({"name": m.group(3), "raw": full + "." + sig, "member_kind": "method", "returns": m.group(2).strip(),
                            "const_value": None, "sig": None, "summary": summary})
        kind = (mt.group(2) + mt.group(3)).strip().replace("  ", " ")
        types[name] = {"full": full, "kind": kind, "members": members, "summary": d["summary"], "remarks": d["remarks"],
                       "member_docs": {}}
    surface["namespaces"] = sorted({t["full"].rsplit(".", 1)[0] for t in types.values()})
    return surface
