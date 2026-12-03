# 매니페스트 동등성 B23 확장 — 창·아이콘·문구 정규화와 대조(a20 §9.10, AC-1310). manifest_equivalence.py 가 불러 쓴다
"""원천:
  registry.dump            — windows[](id·owner·aliases·placement·allowDuplicate·hasContent·prewarm), icons.explicit(명시 키)
  testbed.registry_extra   — windows[](id·titleKey·title·descriptionKey·icon·category), icons[](명시 키 정의), strings.sources(순서)
                             시험대 진단 원격(PD_DIAGNOSTICS && XKXK_UI_EQUIV_SAMPLE). 판정기가 icons.explicit 을 keys 로 넘긴다
대조: 창은 두 원천 필드를 합쳐 id 정렬, 아이콘은 명시 키 정의를 키 정렬, 문구는 Sources 를 순서 그대로.
판정: 종류마다 손·생성 수 1 이상·같음·차이 0."""

EXTRA_CMD = "testbed.registry_extra"
WIN_FIELDS = ("id", "owner", "aliases", "placement", "allowDuplicate", "hasContent", "prewarm")
WIN_EXTRA = ("titleKey", "title", "descriptionKey", "icon", "category")
ICON_FIELDS = ("kind", "pathData", "resourceKey", "description", "owner", "missing")
NO_EXTRA = "<registry_extra 없음>"


def explicit_keys(reg):
    """registry.dump 결과 → 명시 아이콘 키 목록(registry_extra 의 keys 인자)."""
    icons = reg.get("icons") if isinstance(reg, dict) else None
    keys = icons.get("explicit") if isinstance(icons, dict) else None
    return [str(k) for k in keys] if isinstance(keys, list) else []


def normalize(reg, extra):
    """registry.dump 결과·registry_extra 결과 → {windows, icons, strings, extra}. extra 가 없으면 창 상세는 NO_EXTRA 로 채운다."""
    extra = extra if isinstance(extra, dict) else None
    ex = {str(w.get("id")): w for w in ((extra or {}).get("windows") or []) if isinstance(w, dict)}
    wins = []
    for w in reg.get("windows") or []:
        if not isinstance(w, dict):
            continue
        row = {k: w.get(k) for k in WIN_FIELDS}
        e = ex.get(str(w.get("id")))
        row.update({k: (e.get(k) if e is not None else NO_EXTRA) for k in WIN_EXTRA})
        wins.append(row)
    icons = []
    for i in (extra or {}).get("icons") or []:
        if isinstance(i, dict):
            r = {"id": i.get("key")}
            r.update({k: i.get(k) for k in ICON_FIELDS})
            icons.append(r)
    src = ((extra or {}).get("strings") or {}).get("sources")
    return {"windows": sorted(wins, key=lambda r: str(r["id"])), "icons": sorted(icons, key=lambda r: str(r["id"])),
            "icon_keys": sorted(explicit_keys(reg)), "strings": [str(s) for s in src] if isinstance(src, list) else [],
            "extra": extra is not None}


def compare(hand, gen, diff_rows, diff_seq, ck):
    """정규화된 B23 값 → kinds(windows·icons·strings). 판정은 ck(name, ok, detail) 로 더한다."""
    ck("registry_extra 응답 있음(손·생성, XkxkUiEquivalenceSample 빌드)", hand["extra"] and gen["extra"], "%s/%s" % (hand["extra"], gen["extra"]))
    wd = diff_rows(hand["windows"], gen["windows"])
    nw, gw = len(hand["windows"]), len(gen["windows"])
    ck("창 수 1 이상·같음(%d/%d)" % (nw, gw), nw >= 1 and nw == gw, "%d/%d" % (nw, gw))
    ck("창 필드 차이 0(%s)" % "·".join(WIN_FIELDS + WIN_EXTRA), not wd, wd[:5])
    kd = diff_seq(hand["icon_keys"], gen["icon_keys"], "registry.dump icons.explicit")
    xd = diff_rows(hand["icons"], gen["icons"])
    missing = [r["id"] for r in hand["icons"] + gen["icons"] if r.get("missing")]
    ni, gi = len(hand["icons"]), len(gen["icons"])
    ck("명시 아이콘 수 1 이상·같음(%d/%d)" % (ni, gi), ni >= 1 and ni == gi and len(hand["icon_keys"]) == ni and len(gen["icon_keys"]) == gi,
       "%d/%d keys %d/%d" % (ni, gi, len(hand["icon_keys"]), len(gen["icon_keys"])))
    ck("명시 아이콘 키·정의 차이 0(%s)" % "·".join(ICON_FIELDS[:-1]), not kd and not xd and not missing, (kd + xd)[:5] or missing)
    sd = diff_seq(hand["strings"], gen["strings"], "strings.sources")
    ns, gs = len(hand["strings"]), len(gen["strings"])
    ck("문구 원본 수 1 이상·같음(%d/%d)" % (ns, gs), ns >= 1 and ns == gs, "%d/%d" % (ns, gs))
    ck("문구 원본 순서·값 같음(Sources)", not sd, sd)
    return {"windows": {"hand": nw, "generated": gw, "diff": len(wd), "fields": list(WIN_FIELDS + WIN_EXTRA), "diffs": wd[:20]},
            "icons": {"hand": ni, "generated": gi, "diff": len(kd) + len(xd) + len(missing), "fields": ["key"] + list(ICON_FIELDS[:-1]),
                      "keys": hand["icon_keys"], "diffs": (kd + xd)[:20]},
            "strings": {"hand": ns, "generated": gs, "diff": len(sd), "sources": hand["strings"], "diffs": sd}}
