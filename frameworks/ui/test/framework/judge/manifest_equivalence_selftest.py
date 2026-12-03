# 매니페스트 동등성 판정기 자기시험 — 앱 없이 합성 스냅샷으로 같음 PASS·한 곳만 바꾼 변형 FAIL·증거 형식(AC-1210·AC-1310)을 확인한다
"""사용: python3 -B test/framework/judge/manifest_equivalence_selftest.py  (또는 manifest_equivalence.py --self-test)
rc: 0=전 사례 PASS 1=하나라도 FAIL"""
import json, os, sys, tempfile  # noqa: E401

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import manifest_equivalence as me  # noqa: E402


def base(marker):
    cmds = [{"id": "xkxk.demo.open", "titleKey": "menu.file.openGrid", "title": "그리드", "icon": "PdIconGrid", "iconFound": True, "gesture": None,
             "category": "file", "owner": "xkxk.testbed", "canExecute": False},
            {"id": "xkxk.shell.exit", "titleKey": "menu.file.exit", "title": "끝내기", "icon": None, "iconFound": None, "gesture": "Alt+F4",
             "category": "file", "owner": "xkxk.shell", "canExecute": True}]
    menus = [{"id": "xkxk.file", "parent": None, "kind": "Submenu", "command": None, "automationId": "shell.mnuFile", "owner": "xkxk.shell",
              "hidden": False, "visible": True, "enabled": True, "section": None},
             {"id": "xkxk.file.openGrid", "parent": "xkxk.file", "kind": "Command", "command": "xkxk.demo.open", "automationId": "shell.mnuOpenGrid",
              "owner": "xkxk.testbed", "hidden": False, "visible": True, "enabled": True, "section": None},
             {"id": "xkxk.file.sep1", "parent": "xkxk.file", "kind": "Separator", "command": None, "automationId": None, "owner": "xkxk.shell",
              "hidden": False, "visible": True, "enabled": True, "section": None}]
    tree = {"id": "shell.mnuFile", "count": 1, "items": [{"id": "shell.mnuOpenGrid", "header": "그리드", "enabled": True, "visible": True, "depth": 1,
                                                          "parent": "shell.mnuFile", "gesture": None, "canExecute": True, "hasChildren": False},
                                                         {"separator": True, "depth": 1, "parent": "shell.mnuFile"}]}
    icons = {"menus": [{"id": "shell.mnuFile", "items": [{"id": "shell.mnuOpenGrid", "iconKind": "doc", "iconKey": "PdIconGrid"}]}]}
    nav = {"tabs": ["home"], "drawer": [{"id": "xkxk.file.openGrid", "group": False, "enabled": True, "reason": None, "desktopIds": ["shell.mnuOpenGrid"]}]}
    wins = [{"id": "xkxk.demo.grid", "owner": "xkxk.testbed", "aliases": [], "placement": "Default", "allowDuplicate": False, "hasContent": True, "prewarm": "KeepReady"},
            {"id": "xkxk.testbed.typed", "owner": "xkxk.testbed", "aliases": [], "placement": "Default", "allowDuplicate": False, "hasContent": True, "prewarm": "None"}]
    extra = {"windows": [{"id": "xkxk.testbed.typed", "titleKey": "testbed.typed.title", "title": None, "descriptionKey": None, "icon": None, "category": None},
                         {"id": "xkxk.demo.grid", "titleKey": "shell.kind.grid", "title": None, "descriptionKey": "chrome.help.grid", "icon": "PdIconGrid", "category": None}],
             "icons": [{"key": "testbed.equiv.sample", "kind": "PathData", "pathData": "M4 4h16v16H4z", "resourceKey": None, "description": "s", "owner": "xkxk.testbed"}],
             "strings": {"sources": ["json:avares://shell/{lang}.json", "json:avares://testbed/{lang}.json"]}}
    regr = {"commands": cmds, "menus": menus, "runtime_errors": 0, "windows": wins, "icons": {"count": 9, "explicit": ["testbed.equiv.sample"], "providers": []}}
    return {"registry": {"ok": True, "result": regr}, "tree": tree, "icons": icons, "nav": nav, "marker": marker, "extra": extra}


def mod(f, marker=True):
    d = json.loads(json.dumps(base(marker)))
    f(d)
    return d


def fails(gen, hand=None, b23=True):
    """손(기본 base(False))·생성 스냅샷 대조 → 실패한 판정 이름 목록."""
    _, checks = me.compare(me.normalize(hand or base(False)), me.normalize(gen), b23)
    return [c["name"] for c in checks if not c["pass"]]


def kinds(gen):
    return me.compare(me.normalize(base(False)), me.normalize(gen))[0]


def gate_ok(ev, names=("menus", "commands")):
    """b21_gate equiv() 와 같은 판정식 — EV_NEED 문자열 + 종류마다 hand·generated ≥1·같음·diff 0(A19 menus·commands, A20 windows·icons·strings)."""
    blob = json.dumps(ev.get("evidence"), ensure_ascii=False)
    if ev.get("result") != "PASS" or not all(k in blob for k in ("rc", "manifest_equivalence") + tuple(names)):
        return False
    k = ev["evidence"].get("kinds") or {}
    return all((k.get(n) or {}).get("hand", 0) >= 1 and (k.get(n) or {}).get("generated", 0) >= 1 and (k.get(n) or {}).get("diff") == 0
               and k[n]["hand"] == k[n]["generated"] for n in names)


def reg(d):
    return d["registry"]["result"]


def ex(d):
    return d["extra"]


def has(names, word):
    return any(word in n for n in names)


def run():
    same = mod(lambda d: None)
    k0 = kinds(same)
    ev_pass = me.evidence(k0, me.compare(me.normalize(base(False)), me.normalize(same))[1], 0, {"ac": "AC-1210"})
    k_bad = kinds(mod(lambda d: reg(d)["menus"][1].update(parent="xkxk.view")))
    ev_fail = me.evidence(k_bad, [], 1, {"ac": "AC-1210"})
    ev23 = me.evidence(k0, [], 0, {"ac": "AC-1310"})
    k_ibad = kinds(mod(lambda d: ex(d)["icons"][0].update(pathData="M0 0")))
    ev23_bad = me.evidence(k_ibad, [], 0, {"ac": "AC-1310"})
    no_extra = mod(lambda d: d.pop("extra"))

    def no_icon(d):
        ex(d).update(icons=[])
        reg(d)["icons"].update(explicit=[])
    cases = [
        ("같은 레지스트리 PASS(실패 0)", fails(same) == []),
        ("응답 래핑 없이 결과만 있어도 읽음", fails(mod(lambda d: d.update(registry=reg(d)))) == []),
        ("명령 행 순서만 달라도 PASS(id 정렬)", fails(mod(lambda d: reg(d)["commands"].reverse())) == []),
        ("title·iconFound 처럼 대조 밖 필드 차이는 무시", fails(mod(lambda d: reg(d)["commands"][0].update(title="x", iconFound=False))) == []),
        ("명령 문구 키 다름 FAIL", any("명령 필드" in n for n in fails(mod(lambda d: reg(d)["commands"][0].update(titleKey="x"))))),
        ("명령 아이콘 다름 FAIL", any("명령 필드" in n for n in fails(mod(lambda d: reg(d)["commands"][0].update(icon="x"))))),
        ("명령 단축키 다름 FAIL", any("명령 필드" in n for n in fails(mod(lambda d: reg(d)["commands"][1].update(gesture="Ctrl+Q"))))),
        ("명령 canExecute 다름 FAIL", any("명령 필드" in n for n in fails(mod(lambda d: reg(d)["commands"][0].update(canExecute=True))))),
        ("명령 1개 빠짐 FAIL(수·필드)", len([n for n in fails(mod(lambda d: reg(d)["commands"].pop())) if "명령" in n]) == 2),
        ("메뉴 부모 다름 FAIL", any("메뉴 필드" in n for n in fails(mod(lambda d: reg(d)["menus"][1].update(parent="xkxk.view"))))),
        ("메뉴 명령 연결 다름 FAIL", any("메뉴 필드" in n for n in fails(mod(lambda d: reg(d)["menus"][1].update(command="x"))))),
        ("메뉴 가시성 다름 FAIL", any("메뉴 필드" in n for n in fails(mod(lambda d: reg(d)["menus"][1].update(visible=False))))),
        ("메뉴 owner 다름 FAIL", any("메뉴 필드" in n for n in fails(mod(lambda d: reg(d)["menus"][1].update(owner="x"))))),
        ("메뉴 순서 다름 FAIL", any("순서" in n for n in fails(mod(lambda d: reg(d)["menus"].reverse())))),
        ("메뉴 1개 추가 FAIL", any("메뉴 수" in n for n in fails(mod(lambda d: reg(d)["menus"].append(dict(reg(d)["menus"][1], id="x")))))),
        ("파일 메뉴 트리 자리 다름 FAIL", any("트리" in n for n in fails(mod(lambda d: d["tree"]["items"].reverse())))),
        ("파일 메뉴 아이콘 키 다름 FAIL", any("아이콘 키" in n for n in fails(mod(lambda d: d["icons"]["menus"][0]["items"][0].update(iconKey="x"))))),
        ("모바일 서랍 사용 가능 다름 FAIL", any("모바일" in n for n in fails(mod(lambda d: d["nav"]["drawer"][0].update(enabled=False))))),
        ("모바일 덮는 ID 다름 FAIL", any("모바일" in n for n in fails(mod(lambda d: d["nav"]["drawer"][0].update(desktopIds=[]))))),
        ("판 확인: 매니페스트 판 표식 없음 FAIL(같은 판 두 번)", any("매니페스트 판 DLL" in n for n in fails(base(False)))),
        ("판 확인: 손 판에 표식 있음 FAIL", any("손 판 DLL" in n for n in fails(same, hand=base(True)))),
        ("판 확인: DLL 없음(None) FAIL", any("매니페스트 판 DLL" in n for n in fails(base(None)))),
        ("런타임 오류 FAIL", any("런타임" in n for n in fails(mod(lambda d: reg(d).update(runtime_errors=1))))),
        ("빈 명령 목록 FAIL(1개 이상)", any("명령 수" in n for n in fails(mod(lambda d: reg(d).update(commands=[])), hand=mod(lambda d: reg(d).update(commands=[]), False)))),
        ("빈 파일 메뉴 트리 FAIL", any("트리" in n for n in fails(mod(lambda d: d["tree"].update(items=[])), hand=mod(lambda d: d["tree"].update(items=[]), False)))),
        ("registry 없음은 ValueError", _raises(lambda: me.normalize({"tree": {}}))),
        ("kinds 수: menus 3/3·commands 2/2·diff 0", k0["menus"]["hand"] == 3 and k0["menus"]["generated"] == 3 and k0["menus"]["diff"] == 0
         and k0["commands"]["hand"] == 2 and k0["commands"]["diff"] == 0),
        ("PASS 증거가 b21_gate A19 판정식 통과", gate_ok(ev_pass)),
        ("메뉴 차이 증거는 b21_gate 판정식 불통과", not gate_ok(ev_fail) and k_bad["menus"]["diff"] >= 1),
        ("DLL 표식 탐지(바이트 포함/미포함)", _marker_bytes()),
        ("B23 창 행 순서만 달라도 PASS(id 정렬)", fails(mod(lambda d: (reg(d)["windows"].reverse(), ex(d)["windows"].reverse()))) == []),
        ("B23 창 문구 키 다름 FAIL(registry_extra)", has(fails(mod(lambda d: ex(d)["windows"][0].update(titleKey="x"))), "창 필드")),
        ("B23 창 설명 키 다름 FAIL", has(fails(mod(lambda d: ex(d)["windows"][1].update(descriptionKey=None))), "창 필드")),
        ("B23 창 prewarm 다름 FAIL(registry.dump)", has(fails(mod(lambda d: reg(d)["windows"][0].update(prewarm="Warm"))), "창 필드")),
        ("B23 창 내용 유무 다름 FAIL", has(fails(mod(lambda d: reg(d)["windows"][1].update(hasContent=False))), "창 필드")),
        ("B23 창 1개 빠짐 FAIL(수)", has(fails(mod(lambda d: reg(d)["windows"].pop())), "창 수")),
        ("B23 창 상세 행 없음 FAIL", has(fails(mod(lambda d: ex(d)["windows"].pop())), "창 필드")),
        ("B23 아이콘 그림 다름 FAIL", has(fails(mod(lambda d: ex(d)["icons"][0].update(pathData="M0 0"))), "명시 아이콘 키")),
        ("B23 아이콘 owner 다름 FAIL", has(fails(mod(lambda d: ex(d)["icons"][0].update(owner="x"))), "명시 아이콘 키")),
        ("B23 아이콘 정의 없음(missing) FAIL", has(fails(mod(lambda d: ex(d)["icons"][0].update(missing=True))), "명시 아이콘 키")),
        ("B23 명시 아이콘 키 다름 FAIL", has(fails(mod(lambda d: reg(d)["icons"].update(explicit=["y"]))), "명시 아이콘")),
        ("B23 명시 아이콘 0건 FAIL(1개 이상)", has(fails(mod(no_icon), hand=mod(no_icon, False)), "명시 아이콘 수")),
        ("B23 문구 원본 순서 다름 FAIL", has(fails(mod(lambda d: ex(d)["strings"]["sources"].reverse())), "문구 원본 순서")),
        ("B23 문구 원본 하나 더 FAIL", has(fails(mod(lambda d: ex(d)["strings"]["sources"].append("override:ko:k"))), "문구 원본 수")),
        ("B23 registry_extra 없음 FAIL", has(fails(no_extra), "registry_extra")),
        ("--b22-only 는 registry_extra 없어도 PASS", fails(no_extra, b23=False) == []),
        ("kinds 수: windows 2/2·icons 1/1·strings 2/2·diff 0", [(k0[n]["hand"], k0[n]["generated"], k0[n]["diff"]) for n in ("windows", "icons", "strings")]
         == [(2, 2, 0), (1, 1, 0), (2, 2, 0)]),
        ("PASS 증거가 b21_gate A20 판정식 통과", gate_ok(ev23, ("windows", "icons", "strings"))),
        ("아이콘 차이 증거는 A20 판정식 불통과", not gate_ok(ev23_bad, ("windows", "icons", "strings")) and k_ibad["icons"]["diff"] >= 1),
    ]
    print("\n".join(("PASS " if ok else "FAIL ") + n for n, ok in cases))
    print("self-test %d/%d" % (sum(o for _, o in cases), len(cases)))
    return 0 if all(o for _, o in cases) else 1


def _raises(f):
    try:
        f()
    except ValueError:
        return True
    return False


def _marker_bytes():
    # dll_marker 와 같은 바이트 검색 규칙(MARKER in 파일 바이트)을 임시 파일로 확인한다
    with tempfile.TemporaryDirectory() as t:
        p, q = os.path.join(t, "a.dll"), os.path.join(t, "b.dll")
        with open(p, "wb") as f:
            f.write(b"MZ\x00..xkxk.frameworks.ui.testbed\x00" + me.MARKER + b"\x00Register\x00")
        with open(q, "wb") as f:
            f.write(b"MZ\x00..xkxk.frameworks.ui.testbed\x00TestbedMenus\x00Register\x00")
        return (me.MARKER in open(p, "rb").read()) and (me.MARKER not in open(q, "rb").read())


if __name__ == "__main__":
    sys.exit(run())
