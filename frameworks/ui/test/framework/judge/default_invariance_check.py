# 기본값 불변 대조 도구 — 인자 없는 기동의 메뉴·명령·창·아이콘 id 와 ko 문구 키(수·sha256)·설정 범주·독 도구를 기준 스냅샷과 대조한다(UTODO-0070, B15 AC-523 1회성 스크립트의 정식화)
"""사용:
  python3 -B test/framework/judge/default_invariance_check.py --before <기준.json> --host desktop [--conf Work] [--by <슬롯 소유자>] [--out <결과.json>] [--save <현재.json>]
  python3 -B test/framework/judge/default_invariance_check.py --before <기준.json> --host web --bundle <진단판 wwwroot> [--port 5840] [--out <결과.json>] [--save <현재.json>]
  python3 -B test/framework/judge/default_invariance_check.py --before <기준.json> --current <현재.json>      (앱 기동 없음 — 두 스냅샷만 대조)
  python3 -B test/framework/judge/default_invariance_check.py --host desktop --save <기준.json> [--commit e9fc01b]   (수정 전 기준 스냅샷만 뜬다)
  python3 -B test/framework/judge/default_invariance_check.py --self-test                                  (앱 없음 — 대조 로직만)
기동: 인자 없음(원격 제어만) — customization_smoke 의 기동기를 그대로 쓴다(수정 금지). 읽는 원격 명령: registry.dump·ext.info keys=1.
스냅샷 형식(B15 default_before.json 호환): {commit, host, registry(registry.dump 결과), ext(ext.info 결과)}. 기준에 registry/ext 대신 registry_raw/ext_raw 만 있어도 읽는다.
대조 항목: 메뉴·명령·창 id 집합과 수, 아이콘 수·explicit, ko 키 수·정렬 키 sha256(받은 키로 직접 계산)·집합, 설정 범주 id, 독 도구 id, 런타임 오류 0. 키·포트 금지 5180·5220·5242·5791(기본 5840).
rc: 0=PASS 1=FAIL(불일치·기준 형식 오류) 2=기동 실패 3=WAIT(가드 rc=9) 4=금지 포트"""
import argparse, datetime, hashlib, json, os, sys  # noqa: E401

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(UI, "test", "framework", "measure"))
import scenario_judge as sj  # noqa: E402 — reg_ids·reg_diff·기동기(customization_smoke) 재사용(수정 금지)

cs = sj.cs
REJECT = cs.REJECT
key_sha = lambda keys: hashlib.sha256("\n".join(sorted(keys)).encode("utf-8")).hexdigest()  # noqa: E731 — extension_smoke.key_sha 와 같은 값


def _res(x):
    """원격 응답({ok,result}) 또는 이미 벗긴 결과 → 결과 dict."""
    return (x.get("result") if isinstance(x, dict) and "result" in x and "ok" in x else x) or {}


def normalize(snap):
    """스냅샷(B15 형식 호환) → 비교용 값. 형식이 틀리면 ValueError."""
    if not isinstance(snap, dict):
        raise ValueError("스냅샷이 객체가 아님")
    reg = _res(snap.get("registry") if snap.get("registry") is not None else snap.get("registry_raw"))
    ext = _res(snap.get("ext") if snap.get("ext") is not None else snap.get("ext_raw"))
    if not isinstance(reg.get("menus"), list) or not isinstance(reg.get("commands"), list):
        raise ValueError("registry.dump 결과(menus·commands)가 없음")
    loc, st, dk = ext.get("loc") or {}, ext.get("settings") or {}, ext.get("dock") or {}
    keys = loc.get("koKeys")
    if not isinstance(keys, list):
        raise ValueError("ext.info keys=1 의 koKeys 목록이 없음")
    ids = sj.reg_ids({"ok": True, "result": reg})
    return {"ids": ids, "icon_count": (reg.get("icons") or {}).get("count"), "runtime_errors": reg.get("runtime_errors"),
            "keys": sorted(set(keys)), "key_count": loc.get("koKeyCount"), "sha": key_sha(keys), "categories": st.get("categoryIds"),
            "tools": sorted(str(t.get("id")) for t in dk.get("tools") or [] if isinstance(t, dict))}


def compare(before, now):
    """두 정규화 값 → 판정 목록 [{name, pass, detail}]."""
    out = []

    def ck(name, ok, detail=""):
        out.append({"name": name, "pass": bool(ok), "detail": str(detail)[:300]})
    for k, label in (("menus", "메뉴"), ("commands", "명령"), ("windows", "창")):
        a, b = before["ids"][k], now["ids"][k]
        ck("%s id 집합 같음(%d/%d)" % (label, len(a), len(b)), a == b, sj.reg_diff({k: a}, {k: b}))
    a, b = before["ids"]["icons"], now["ids"]["icons"]
    ck("아이콘 explicit 같음(%d/%d)" % (len(a), len(b)), a == b, sj.reg_diff({"icons": a}, {"icons": b}))
    ck("아이콘 수 같음(%s/%s)" % (before["icon_count"], now["icon_count"]), before["icon_count"] == now["icon_count"], "%s/%s" % (before["icon_count"], now["icon_count"]))
    bk, nk = set(before["keys"]), set(now["keys"])
    ck("ko 키 수 같음(%d/%d)" % (len(bk), len(nk)), len(bk) == len(nk) and now["key_count"] in (None, len(nk)), "앱 koKeyCount=%s" % now["key_count"])
    ck("ko 키 sha256 같음", before["sha"] == now["sha"], "%s/%s" % (before["sha"], now["sha"]))
    ck("ko 키 집합 같음", bk == nk, "+%s -%s" % (sorted(nk - bk)[:5], sorted(bk - nk)[:5]))
    ck("설정 범주 id 같음(%s)" % (now["categories"],), before["categories"] == now["categories"], "%s/%s" % (before["categories"], now["categories"]))
    ck("독 패널 도구 id 같음(%s)" % ",".join(now["tools"]), before["tools"] == now["tools"], "%s/%s" % (before["tools"], now["tools"]))
    ck("런타임 오류 0", not now["runtime_errors"], now["runtime_errors"])
    return out


def collect(call):
    """인자 없이 기동한 앱에서 스냅샷 값을 읽는다."""
    reg, ext = call("registry.dump"), call("ext.info", keys=True)
    return {"registry": _res(reg) if reg.get("ok") else None, "ext": _res(ext) if ext.get("ok") else None}


def snapshot_run(a, log):
    """호스트를 인자 없이 기동해 스냅샷 + 호스트 메타를 돌려준다. 예외는 customization_smoke 의 Wait·Launch·Reject."""
    maker = {"web": cs.web_host, "desktop": cs.desktop_host}[a.host]
    with maker(a, log, False) as (call, meta):
        snap = collect(call)
    snap.update(commit=a.commit, host={"kind": a.host, "conf": a.conf if a.host == "desktop" else "web", "args": "인자 없음 기본값", "meta": meta})
    return snap


def self_test():
    reg = {"menus": [{"id": "m1"}, {"id": "m2"}], "commands": [{"id": "c1"}], "windows": [{"id": "w1"}], "icons": {"count": 3, "explicit": []}, "runtime_errors": 0}
    ext = {"loc": {"koKeys": ["b", "a"], "koKeyCount": 2}, "settings": {"categoryIds": ["s1"]}, "dock": {"tools": [{"id": "Log"}, {"id": "Explorer"}]}}
    base = {"registry": reg, "ext": ext}
    def mod(f):  # 깊은 복사 뒤 한 곳만 바꾼 변형
        d = json.loads(json.dumps(base))
        f(d)
        return d
    n0 = normalize(base)
    fails = lambda d: sum(not c["pass"] for c in compare(n0, normalize(d)))  # noqa: E731 — 실패한 판정 수
    loc = lambda **kw: mod(lambda d: d["ext"]["loc"].update(**kw))  # noqa: E731
    cases = [("같은 스냅샷 PASS", fails(base) == 0),
             ("B15 형식(registry_raw·ext_raw 래핑) 읽음", fails({"registry_raw": {"ok": True, "result": reg}, "ext_raw": {"ok": True, "result": ext}}) == 0),
             ("메뉴 1개 추가 FAIL", fails(mod(lambda d: d["registry"]["menus"].append({"id": "m3"}))) == 1),
             ("명령 1개 삭제 FAIL", fails(mod(lambda d: d["registry"]["commands"].pop())) == 1),
             ("창 이름 바뀜 FAIL", fails(mod(lambda d: d["registry"]["windows"][0].update(id="w2"))) == 1),
             ("아이콘 수 변경 FAIL", fails(mod(lambda d: d["registry"]["icons"].update(count=4))) == 1),
             ("ko 키 1개 추가는 수·sha·집합 3건 FAIL", fails(loc(koKeys=["a", "b", "c"], koKeyCount=3)) == 3),
             ("앱 koKeyCount 불일치 FAIL", fails(loc(koKeyCount=9)) == 1),
             ("설정 범주 변경 FAIL", fails(mod(lambda d: d["ext"]["settings"].update(categoryIds=["s1", "s2"]))) == 1),
             ("독 도구 추가 FAIL", fails(mod(lambda d: d["ext"]["dock"]["tools"].append({"id": "X"}))) == 1),
             ("런타임 오류 FAIL", fails(mod(lambda d: d["registry"].update(runtime_errors=1))) == 1),
             ("키 순서만 달라도 sha 같음", key_sha(["b", "a"]) == key_sha(["a", "b"])),
             ("형식 오류(ko 키 없음)는 ValueError", _raises(lambda: normalize(mod(lambda d: d["ext"]["loc"].pop("koKeys"))))),
             ("형식 오류(registry 없음)는 ValueError", _raises(lambda: normalize({"ext": ext})))]
    print("\n".join(("PASS " if ok else "FAIL ") + n for n, ok in cases))
    print("self-test %d/%d" % (sum(o for _, o in cases), len(cases)))
    return 0 if all(o for _, o in cases) else 1


def _raises(f):
    try:
        f()
    except ValueError:
        return True
    return False


def load(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def dump(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name, kw in (("--before", {}), ("--current", {}), ("--host", {"choices": ["web", "desktop"]}), ("--bundle", {}), ("--port", {"type": int, "default": 5840}),
                     ("--conf", {"default": "Work"}), ("--by", {"default": os.environ.get("PD_SLOT_OWNER", "default_invariance_check")}), ("--out", {}), ("--save", {}),
                     ("--commit", {"default": "e9fc01b"}), ("--shots", {"default": os.path.join(UI, "logs", "b16", "shots")}), ("--self-test", {"action": "store_true"})):
        ap.add_argument(name, **kw)
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.port in REJECT:
        return 4
    if not a.current and not a.host:
        ap.error("--host 또는 --current 필요")
    if a.host == "web" and not a.current and not a.bundle:
        ap.error("--host web 은 --bundle 필요")
    if not a.before and not a.save:
        ap.error("--before(대조) 또는 --save(기준 스냅샷만 뜸) 필요")
    lines, report, rc = [], {"id": "default_invariance", "at": datetime.datetime.now().isoformat(timespec="seconds"), "host": a.host, "before": a.before, "commit": a.commit, "checks": [], "result": "FAIL"}, 1
    log = lambda m: (lines.append(m), print(m))  # noqa: E731
    try:
        snap = load(a.current) if a.current else snapshot_run(a, log)
        if a.save:
            dump(a.save, snap)
        if a.before:
            before, now = normalize(load(a.before)), normalize(snap)
            report["checks"] = compare(before, now)
            report["counts"] = {k: len(now["ids"][k]) for k in ("menus", "commands", "windows", "icons")}
            report.update(icon_count=now["icon_count"], key_count=len(now["keys"]), sha256=now["sha"], categories=now["categories"], tools=now["tools"])
            ok = all(c["pass"] for c in report["checks"])
            report["result"], rc = ("PASS" if ok else "FAIL"), (0 if ok else 1)
            report["evidence"] = "menus=%d commands=%d windows=%d icons count=%s explicit=%d keys=%d sha256=%s 설정 범주 %d 독 도구 %d pass=%d/%d" % (
                *(report["counts"][k] for k in ("menus", "commands", "windows")), now["icon_count"], report["counts"]["icons"], len(now["keys"]), now["sha"],
                len(now["categories"] or []), len(now["tools"]), sum(c["pass"] for c in report["checks"]), len(report["checks"]))
        else:
            report["result"], rc = "SAVED", 0
    except cs.Wait as e:
        report["result"], report["reason"], rc = "WAIT", str(e), 3
    except cs.Launch as e:
        report["result"], report["reason"], rc = "FAIL", str(e), 2
    except cs.Reject:
        report["result"], report["reason"], rc = "FAIL", "금지 포트(5180·5220·5242·5791)", 4
    except (OSError, ValueError) as e:
        report["result"], report["reason"], rc = "FAIL", "스냅샷 읽기·형식 오류: %s" % e, 1
    report["log"] = lines[-30:]
    if a.out:
        dump(a.out, report)
    for c in report["checks"]:
        print(("PASS " if c["pass"] else "FAIL ") + c["name"] + ("" if c["pass"] else "  → " + c["detail"]))
    print("RESULT rc=%d result=%s %s" % (rc, report["result"], report.get("evidence") or report.get("reason") or ""))
    return rc


if __name__ == "__main__":
    sys.exit(main())
