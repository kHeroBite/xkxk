# 매니페스트 동등성 판정기 — 시험대 손 코드 모드 판과 매니페스트 모드(XkxkUiManifestMode=true) 판의 메뉴·명령(B22, AC-1210)·창·아이콘·문구(B23, AC-1310) 레지스트리가 같은지 대조한다(a20 §8·§9.10)
"""사용:
  python3 -B test/framework/judge/manifest_equivalence.py --self-test                  (앱 없음 — 대조 로직만, 자기시험은 manifest_equivalence_selftest.py)
  python3 -B test/framework/judge/manifest_equivalence.py --build [--hand-conf MeHand --manifest-conf MeManifest] [--props "-p:PdBench=true"]
        → 두 판을 tools/build_desktop.sh Work(PD_OUT_NAME=<conf>)로 차례로 빌드한다(빌드 잠금 직렬, 수 분 — 분리 실행 권장)
          두 판 모두 -p:XkxkUiEquivalenceSample=true 를 더한다(아이콘 표본·testbed.registry_extra, a20 §9.9 D-176)
  python3 -B test/framework/judge/manifest_equivalence.py --host desktop [--hand-conf MeHand --manifest-conf MeManifest] [--save-dir <폴더>] [--out <결과.json>] [--ac AC-1210]
        → 두 판을 차례로 화면 밖·임시 --data-dir 로 기동해 원격 읽기 명령 결과를 받아 대조한다(자기 PID 만 정리, customization_smoke 기동기 재사용)
  python3 -B test/framework/judge/manifest_equivalence.py --hand <손.json> --manifest <매니페스트.json> [--out …] [--ac …]   (저장한 두 스냅샷만 대조)
  --b22-only 면 창·아이콘·문구(B23) 대조를 빼고 메뉴·명령만 본다(B22 판 스냅샷 재판정용)
읽는 원격 명령(읽기 전용): registry.dump · menu.list id=shell.mnuFile · menu.icons id=shell.mnuFile · nav.menu · testbed.registry_extra keys=<명시 아이콘>
대조(종류마다 id 로 정렬한 두 목록이 같아야 한다):
  commands — id·titleKey·icon·gesture·category·owner·canExecute (registry.dump)
  menus    — id·parent·kind·command·automationId·owner·hidden·visible·enabled·section (registry.dump)
             + 레지스트리 순서(id 열) + 파일 메뉴 트리(menu.list: 구분선·header·depth·parent·visible·enabled·canExecute·gesture·hasChildren)
             + 파일 메뉴 아이콘 키(menu.icons) + 모바일 서랍 순서·값(nav.menu: group·enabled·reason·desktopIds)·하단 탭
  windows·icons·strings — manifest_equivalence_b23.py(창 두 원천 합침 id 정렬, 명시 아이콘 키·정의, 문구 Sources 순서 그대로)
판 확인: 매니페스트 판 시험대 DLL 에는 생성 형식 이름 XkxkUiManifest 가 있고 손 판 DLL 에는 없어야 한다(같은 판 두 번 비교 방지).
판정: 종류마다 손·생성 수 1 이상, 수 같음, 차이 0, 판 확인 통과, 런타임 오류 0 → rc 0(PASS). --ac 면 logs/b21/<AC>.json 증거를 쓴다.
rc: 0=PASS 1=FAIL 2=기동·빌드 실패 3=WAIT(사용자 파일 가드 rc=9) 4=금지 포트"""
import argparse, datetime, json, os, subprocess, sys  # noqa: E401

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import manifest_equivalence_b23 as B23  # noqa: E402

UI = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
CMD_FIELDS = ("id", "titleKey", "icon", "gesture", "category", "owner", "canExecute")
MENU_FIELDS = ("id", "parent", "kind", "command", "automationId", "owner", "hidden", "visible", "enabled", "section")
TREE_FIELDS = ("id", "separator", "header", "depth", "parent", "visible", "enabled", "canExecute", "gesture", "hasChildren")
FILE_MENU = "shell.mnuFile"
MARKER = b"XkxkUiManifest"  # 생성 형식 이름(a20 §4.2) — 메타데이터 문자열 힙에 UTF-8 로 들어간다
READS = (("registry", "registry.dump", {}), ("tree", "menu.list", {"id": FILE_MENU}), ("icons", "menu.icons", {"id": FILE_MENU}), ("nav", "nav.menu", {}))


def res(x):
    """원격 응답({ok,result}) 또는 이미 벗긴 결과 → 결과 값."""
    return (x.get("result") if isinstance(x, dict) and "ok" in x and "result" in x else x) or {}


def _pick(row, fields):
    return {k: row.get(k) for k in fields} if isinstance(row, dict) else {"_raw": row}


def _rows(v, *keys):
    """결과 안 목록을 keys 순서로 찾아 돌려준다(형식이 달라도 목록이면 받는다)."""
    for k in keys:
        if isinstance(v, dict) and isinstance(v.get(k), list):
            return v[k]
    return v if isinstance(v, list) else []


def normalize(snap):
    """스냅샷 {registry, tree, icons, nav, marker} → 비교용 값. registry 형식이 틀리면 ValueError."""
    reg = res(snap.get("registry"))
    if not isinstance(reg.get("menus"), list) or not isinstance(reg.get("commands"), list):
        raise ValueError("registry.dump 결과(menus·commands)가 없음")
    tree = [_pick(r, TREE_FIELDS) for r in _rows(res(snap.get("tree")), "items", "children")]
    icons = []
    for m in _rows(res(snap.get("icons")), "menus"):
        for it in _rows(m, "items"):
            icons.append({"id": it.get("id"), "iconKey": it.get("iconKey"), "iconKind": it.get("iconKind")})
    nav = res(snap.get("nav"))
    drawer = [_pick(d, ("id", "group", "enabled", "reason", "desktopIds")) for d in _rows(nav, "drawer")]
    return {"commands": sorted((_pick(c, CMD_FIELDS) for c in reg["commands"]), key=lambda r: str(r["id"])),
            "menus": sorted((_pick(m, MENU_FIELDS) for m in reg["menus"]), key=lambda r: str(r["id"])),
            "order": [str(m.get("id")) for m in reg["menus"] if isinstance(m, dict)],
            "tree": tree, "file_icons": icons, "drawer": drawer,
            "tabs": [str(t) for t in _rows(nav, "tabs")], "runtime_errors": reg.get("runtime_errors"),
            "marker": snap.get("marker"), "b23": B23.normalize(reg, res(snap["extra"]) if snap.get("extra") is not None else None)}


def diff_rows(a, b):
    """id 로 정렬한 두 행 목록의 차이 → [{id, field, hand, generated}] (빠진 행·남는 행 포함)."""
    ia, ib = {str(r.get("id")): r for r in a}, {str(r.get("id")): r for r in b}
    out = []
    for k in sorted(set(ia) | set(ib)):
        x, y = ia.get(k), ib.get(k)
        if x is None or y is None:
            out.append({"id": k, "field": "*", "hand": x is not None, "generated": y is not None})
            continue
        out.extend({"id": k, "field": f, "hand": x.get(f), "generated": y.get(f)} for f in sorted(set(x) | set(y)) if x.get(f) != y.get(f))
    return out


def diff_seq(a, b, label):
    """순서가 있는 목록 차이 — 같으면 []. 다르면 첫 차이 자리 1건."""
    if a == b:
        return []
    i = next((n for n, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return [{"id": label, "field": "index %d" % i, "hand": a[i] if i < len(a) else None, "generated": b[i] if i < len(b) else None}]


def compare(hand, gen, b23=True):
    """정규화된 손·생성 값 → (kinds, checks). kinds 는 AC-1210·AC-1310 증거 형식(종류별 hand·generated·diff). b23=False 면 메뉴·명령만."""
    checks = []

    def ck(name, ok, detail=""):
        checks.append({"name": name, "pass": bool(ok), "detail": json.dumps(detail, ensure_ascii=False)[:400] if not isinstance(detail, str) else detail[:400]})
    cd = diff_rows(hand["commands"], gen["commands"])
    md = diff_rows(hand["menus"], gen["menus"])
    od = diff_seq(hand["order"], gen["order"], "registry.menus 순서")
    td = diff_seq(hand["tree"], gen["tree"], "menu.list " + FILE_MENU)
    xd = diff_seq(hand["file_icons"], gen["file_icons"], "menu.icons " + FILE_MENU)
    nd = diff_seq(hand["drawer"], gen["drawer"], "nav.menu drawer") + diff_seq(hand["tabs"], gen["tabs"], "nav.menu tabs")
    nc, ng = len(hand["commands"]), len(gen["commands"])
    mc, mg = len(hand["menus"]), len(gen["menus"])
    ck("명령 수 1 이상·같음(%d/%d)" % (nc, ng), nc >= 1 and nc == ng, "%d/%d" % (nc, ng))
    ck("명령 필드 차이 0(%s)" % "·".join(CMD_FIELDS), not cd, cd[:5])
    ck("메뉴 수 1 이상·같음(%d/%d)" % (mc, mg), mc >= 1 and mc == mg, "%d/%d" % (mc, mg))
    ck("메뉴 필드 차이 0(%s)" % "·".join(MENU_FIELDS), not md, md[:5])
    ck("메뉴 레지스트리 순서 같음", not od, od)
    ck("파일 메뉴 트리 같음(%d항목)" % len(hand["tree"]), hand["tree"] and not td, td or "빈 트리")
    ck("파일 메뉴 아이콘 키 같음(%d항목)" % len(hand["file_icons"]), hand["file_icons"] and not xd, xd or "빈 목록")
    ck("모바일 서랍·탭 같음(%d항목)" % len(hand["drawer"]), hand["drawer"] and not nd, nd[:5] or "빈 서랍")
    ck("판 확인: 손 판 DLL 에 XkxkUiManifest 없음", hand["marker"] is False, "marker=%s" % hand["marker"])
    ck("판 확인: 매니페스트 판 DLL 에 XkxkUiManifest 있음", gen["marker"] is True, "marker=%s" % gen["marker"])
    ck("런타임 오류 0(손·생성)", not hand["runtime_errors"] and not gen["runtime_errors"], "%s/%s" % (hand["runtime_errors"], gen["runtime_errors"]))
    menu_diff = len(md) + len(od) + len(td) + len(xd) + len(nd)
    kinds = {"commands": {"hand": nc, "generated": ng, "diff": len(cd), "fields": list(CMD_FIELDS), "diffs": cd[:20]},
             "menus": {"hand": mc, "generated": mg, "diff": menu_diff, "fields": list(MENU_FIELDS),
                       "parts": {"registry": len(md), "order": len(od), "tree": len(td), "file_icons": len(xd), "mobile": len(nd)},
                       "diffs": (md + od + td + xd + nd)[:20]}}
    if b23:
        kinds.update(B23.compare(hand["b23"], gen["b23"], diff_rows, diff_seq, ck))
    return kinds, checks


def dll_marker(conf):
    """빌드 출력(<데스크톱 실행 프로젝트>/bin/<conf>/net11.0) 시험대 DLL 에 생성 형식 이름이 있는가 — 파일이 없으면 None."""
    # 데스크톱 실행 프로젝트 폴더는 host_identity(desktop.project_dir)가 정본이다
    pd = subprocess.run([sys.executable, "-B", os.path.join(UI, "tools", "host_identity.py"), "get", "desktop.project_dir"],
                        capture_output=True, text=True).stdout.strip()
    p = os.path.join(UI, pd, "bin", conf, "net11.0", "xkxk.frameworks.ui.testbed.dll")
    if not pd or not os.path.isfile(p):
        return None
    with open(p, "rb") as f:
        return MARKER in f.read()


def build(conf, manifest, props, log):
    """tools/build_desktop.sh Work 로 bin/<conf> 에 한 판을 빌드한다 → rc."""
    extra = (props + " -p:XkxkUiEquivalenceSample=true -p:XkxkUiManifestMode=%s" % ("true" if manifest else "false")).strip()
    pr = subprocess.run(["bash", os.path.join(UI, "tools", "build_desktop.sh"), "Work"], cwd=UI, capture_output=True, text=True,
                        env=dict(os.environ, PD_OUT_NAME=conf, PD_EXTRA_PROPS=extra), timeout=1800)
    log("build %s manifest=%s props=%s rc=%d %s" % (conf, manifest, extra, pr.returncode, (pr.stdout + pr.stderr).strip()[-300:]))
    return pr.returncode


def snapshot(conf, by, log):
    """bin/<conf> 판을 기동해 원격 읽기 결과와 DLL 판 표식을 모은다(customization_smoke 기동기 재사용)."""
    sys.path.insert(0, os.path.join(UI, "test", "framework", "measure"))
    import customization_smoke as cs  # noqa: E402 — 기동기·예외 재사용(수정 금지)
    a = argparse.Namespace(conf=conf, by=by)
    snap = {"conf": conf, "marker": dll_marker(conf)}
    with cs.desktop_host(a, log, False) as (call, meta):
        for key, cmd, args in READS:
            r = call(cmd, **args)
            snap[key] = res(r) if r.get("ok") else None
            log("%s %s ok=%s" % (conf, cmd, r.get("ok")))
        r = call(B23.EXTRA_CMD, keys=",".join(B23.explicit_keys(snap.get("registry") or {})))
        snap["extra"] = res(r) if r.get("ok") else None
        log("%s %s ok=%s %s" % (conf, B23.EXTRA_CMD, r.get("ok"), "" if r.get("ok") else str(r.get("error"))[:120]))
        snap["meta"] = meta
    return snap


def evidence(kinds, checks, rc, extra):
    return {"id": extra.get("ac"), "result": "PASS" if rc == 0 else "FAIL", "by": extra.get("by"), "when": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "conv_id": extra.get("conv_id"),
            "evidence": {"rc": rc, "tool": "manifest_equivalence", "judge": "test/framework/judge/manifest_equivalence.py",
                         "rule": "종류마다(menus·commands·windows·icons·strings) 정렬 목록 hand=generated·diff 0·각 1개 이상(문구는 순서 그대로), 판 표식(XkxkUiManifest) 손 판 없음·매니페스트 판 있음",
                         "kinds": kinds, "checks": checks, "hand": extra.get("hand"), "manifest": extra.get("manifest"), "props": extra.get("props")}}


def dump(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def load(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--host", choices=["desktop"])
    ap.add_argument("--hand")
    ap.add_argument("--manifest")
    ap.add_argument("--hand-conf", default="MeHand")
    ap.add_argument("--manifest-conf", default="MeManifest")
    ap.add_argument("--props", default="-p:PdBench=true")
    ap.add_argument("--by", default=os.environ.get("PD_SLOT_OWNER", "manifest_equivalence"))
    ap.add_argument("--save-dir")
    ap.add_argument("--out")
    ap.add_argument("--ac")
    ap.add_argument("--b22-only", action="store_true")
    ap.add_argument("--conv-id", default=os.environ.get("PD_CONV_ID"))
    a = ap.parse_args()
    if a.self_test:
        import manifest_equivalence_selftest as st  # noqa: E402
        return st.run()
    lines = []
    log = lambda m: (lines.append(m), print(m))  # noqa: E731
    if a.build:
        rcs = [build(a.hand_conf, False, a.props, log), build(a.manifest_conf, True, a.props, log)]
        print("RESULT build rc=%s" % rcs)
        return 0 if rcs == [0, 0] else 2
    if not (a.host or (a.hand and a.manifest)):
        ap.error("--host desktop 또는 --hand·--manifest 필요")
    rc, kinds, checks, reason = 1, {}, [], ""
    try:
        if a.host:
            sys.path.insert(0, os.path.join(UI, "test", "framework", "measure"))
            import customization_smoke as cs  # noqa: E402
            try:
                hs, gs = snapshot(a.hand_conf, a.by, log), snapshot(a.manifest_conf, a.by, log)
            except cs.Wait as e:
                print("RESULT rc=3 WAIT %s" % e)
                return 3
            except cs.Launch as e:
                print("RESULT rc=2 기동 실패 %s" % e)
                return 2
            except cs.Reject:
                return 4
            if a.save_dir:
                dump(os.path.join(a.save_dir, "hand_%s.json" % a.hand_conf), hs)
                dump(os.path.join(a.save_dir, "manifest_%s.json" % a.manifest_conf), gs)
        else:
            hs, gs = load(a.hand), load(a.manifest)
        kinds, checks = compare(normalize(hs), normalize(gs), not a.b22_only)
        rc = 0 if all(c["pass"] for c in checks) else 1
    except (OSError, ValueError) as e:
        reason = "스냅샷 읽기·형식 오류: %s" % e
    for c in checks:
        print(("PASS " if c["pass"] else "FAIL ") + c["name"] + ("" if c["pass"] else "  → " + c["detail"]))
    meta = {"ac": a.ac, "by": a.by, "conv_id": a.conv_id, "hand": a.hand or a.hand_conf, "manifest": a.manifest or a.manifest_conf, "props": a.props}
    ev = evidence(kinds, checks, rc, meta)
    if reason:
        ev["evidence"]["reason"] = reason
    ev["evidence"]["log"] = lines[-20:]
    if a.out:
        dump(a.out, ev)
    if a.ac:
        dump(os.path.join(UI, "logs", "b21", a.ac + ".json"), ev)
    print("RESULT rc=%d %s %s" % (rc, " ".join("%s=%s/%s diff=%s" % (n, v.get("hand"), v.get("generated"), v.get("diff")) for n, v in kinds.items()), reason))
    return rc


if __name__ == "__main__":
    sys.exit(main())
