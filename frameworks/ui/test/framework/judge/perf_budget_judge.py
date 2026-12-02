# 성능 예산 종합 판정기 — 측정 도구 원본 결과 JSON 을 직접 읽어 판정 id 16개를 다시 계산하고 logs/b20/perf_budget.json 을 쓴다(D-79·D-81~D-86)
"""
사용: python3 -B perf_budget_judge.py [--ac-dir logs/b20] [--raw <원본 json>]... [--build-compare-desktop|-web <d90_compare 결과 json>]...
  [--out logs/b20/perf_budget.json] | --self-test(perf_budget_judge_selftest.py). MODULES = total_configure ≤20 그리고 build_ms 비증가(D-112)
입력(D-82): --raw + AC-1010~1015 evidence 에 적힌 원본 .json(perf_fold5_budget 는 relative.source 도 따라 읽음). otest 요약으로는 PASS 를 내지 않고,
  도구 보고값·AC 요약이 재계산과 TOL 넘게 다르면 FAIL. 같은 id 원본이 여럿이면 가장 늦은 회차를 판정하고 나머지는 superseded 에 남긴다(D-75).
판정: null 표본은 실패 회차로 빼고 세며 NaN·inf·표본 부족·부재·도구 상태 INVALID/ERROR/WAIT·pc_away_required≠false·기준 커밋 불일치는 MISSING. median=statistics.median,
  p95=nearest-rank, 한도와 같으면 PASS. 하위 칸 PERF-01-Work{vs_b06954b,vs_25c31b6}(D-81)·PERF-05{abs_first_frame,abs_tpaint ≤5000, rel +5%}(D-83·D-84)·
  PERF-09-open·cover{total_time,displayed ≤2000}(D-86). 행 결과 FAIL > MISSING > PASS, all_pass = 16개 전부 PASS·missing 0(rc 0, 아니면 1).
출력 {generated, all_pass, missing, metrics:[{id, host, value, limit, unit, result, source, source_sha256, n, reason, detail, sub?, superseded?, ac_check?}], inputs}
"""
import argparse
import datetime
import hashlib
import json
import math
import os
import statistics
import sys

import perf_budget_judge_modules as M

UI = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
IDS = ["PERF-01-Work", "PERF-01-R2R", "PERF-05", "WEB-BUNDLE", "PERF-09-open", "PERF-09-cover", "PERF-09-rel", "PERF-11",
       "PERF-12-rel-desktop", "PERF-12-rel-web", "PERF-12-effect-desktop", "PERF-12-effect-web", "MENU-desktop", "MENU-web",
       "MODULES-desktop", "MODULES-web"]
HOST = {"PERF-01-Work": "desktop", "PERF-01-R2R": "desktop", "PERF-05": "web", "WEB-BUNDLE": "web", "PERF-09-open": "fold5",
        "PERF-09-cover": "fold5", "PERF-09-rel": "fold5", "PERF-11": "desktop"}
SUBS = {"PERF-01-Work": ["vs_b06954b", "vs_25c31b6"], "PERF-05": ["abs_first_frame", "abs_tpaint", "rel"],
        "PERF-09-open": ["total_time", "displayed"], "PERF-09-cover": ["total_time", "displayed"]}
LEAD_UNIT = {"PERF-01-Work": "%", "PERF-05": "ms", "PERF-09-open": "ms", "PERF-09-cover": "ms"}  # 행 value 는 이 단위 하위 칸 중 최댓값
BAD_STATUS = ("INVALID", "ERROR", "WAIT", "REJECTED", "REJECT", "RUNNING")
TOL = 0.02  # 도구·AC 가 반올림해 적은 값과의 대조 허용치(ms 또는 %p)
KEYS = ("value", "limit", "unit", "result", "source", "source_sha256", "n", "reason", "detail")
MED = statistics.median
# (AC, evidence 경로) → (판정 id, 하위 칸|None, detail 키) — b20_gate 가 읽는 요약 키. web.target_median_ms 는 D-84 로 뜻이 갈려 대조하지 않는다
AC_MAP = {("AC-1010", "desktop_relative_Work.delta_pct"): ("PERF-01-Work", "vs_b06954b", "delta_pct"),
          ("AC-1010", "desktop_absolute_R2R.median_ms"): ("PERF-01-R2R", None, "median_ms"),
          ("AC-1011", "web.delta_pct"): ("PERF-05", "rel", "delta_pct"), ("AC-1011", "bundle.delta_pct"): ("WEB-BUNDLE", None, "delta_pct"),
          ("AC-1012", "open.median_ms"): ("PERF-09-open", "total_time", "median_ms"),
          ("AC-1012", "cover.median_ms"): ("PERF-09-cover", "total_time", "median_ms"),
          ("AC-1012", "relative.delta_pct"): ("PERF-09-rel", None, "delta_pct"), ("AC-1013", "p95_ms"): ("PERF-11", None, "p95_ms")}
for _h in ("desktop", "web"):
    for _k, _v in (("open_rel.target_p95_ms", "rel"), ("open_rel.base_p95_ms", "rel"), ("effect.on_p95_ms", "effect"), ("effect.off_p95_ms", "effect")):
        AC_MAP[("AC-1014", "%s.%s" % (_h, _k))] = ("PERF-12-%s-%s" % (_v, _h), None, _k.split(".")[1])
    AC_MAP.update({("AC-1015", _h + ".p95_ms"): ("MENU-" + _h, None, "p95_ms"), ("AC-1015", _h + ".modules.total_configure_ms"): ("MODULES-" + _h, None, "total_configure_ms")})

class Miss(Exception): pass  # noqa: E701 — 값 부재·비유한·표본 부족 → MISSING

fin = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)  # noqa: E731
le = lambda a, b: a <= b + 1e-9 * max(1.0, abs(b))  # noqa: E731 — 한도와 같으면 PASS(부동소수 곱 100×1.15=114.999… 오차만 흡수)
p95 = lambda v: sorted(v)[max(1, math.ceil(round(0.95 * len(v), 9))) - 1]  # noqa: E731 — nearest-rank(D-87, 부동소수 오차 차단)

def vals(x, k, need):  # 표본 목록 — null 은 실패 회차로 빼고, NaN·inf·숫자 아님·부재·n 부족은 MISSING
    v = x.get(k) if isinstance(x, dict) else None
    if not isinstance(v, list):
        raise Miss("%s 없음" % k)
    v = [e for e in v if e is not None]
    if not all(fin(e) for e in v):
        raise Miss("%s 에 NaN·inf·숫자 아님" % k)
    if len(v) < need:
        raise Miss("%s n=%d<%d" % (k, len(v), need))
    return [float(e) for e in v]

def same(reported, computed, what):
    """도구가 적은 값이 있으면 재계산 값과 같아야 한다(다르면 FAIL). 비유한 보고값은 MISSING."""
    if reported is not None and not fin(reported):
        raise Miss("%s 보고값 비유한(%r)" % (what, reported))
    if reported is not None and abs(reported - computed) > TOL:
        raise ValueError("%s 보고값 %.3f ≠ 재계산 %.3f" % (what, reported, computed))

def commit_ok(d, want):
    c = [str(d.get("base_commit") or ""), str((d.get("cache_key") or {}).get("commit") or "")]
    return any(x and (x.startswith(want) or want.startswith(x)) for x in c)

def absj(x, vk, need, limit, f, rk):
    """절대 한도 — 표본 vk 의 f(중앙값·p95) ≤ limit. → (value, limit, unit, result, n, detail)."""
    v = vals(x, vk, need)
    same(x.get(rk), f(v), rk)
    return f(v), limit, "ms", "PASS" if le(f(v), limit) else "FAIL", len(v), {rk: f(v)}

def rel(x, bk, tk, need, ratio, f, names, pct=False):
    """상대 한도 — f(대상) ≤ f(기준) × ratio. names=(기준 보고 키, 대상 보고 키). pct 면 value=delta_pct·limit=(ratio−1)×100(%)."""
    b, t = vals(x, bk, need), vals(x, tk, need)
    bm, tm = f(b), f(t)
    if bm <= 0:
        raise Miss("기준값 0 이하")
    det = {names[0]: bm, names[1]: tm, "delta_pct": round((tm - bm) / bm * 100.0, 3)}
    for k in names:
        same(x.get(k), det[k], k)
    res, n = "PASS" if le(tm, bm * ratio) else "FAIL", min(len(b), len(t))
    return (det["delta_pct"], round((ratio - 1) * 100, 3), "%", res, n, det) if pct else (tm, round(bm * ratio, 3), "ms", res, n, det)

def j_p12(x, kind):
    """PERF-12 — open_rel(대상 p95 ≤ 25c31b6 기준 p95×1.05)·effect(켬 p95 ≤ 끔 p95×1.15). 한쪽 표본이라도 없으면 MISSING(F-2)."""
    if kind == "effect":
        return rel(x or {}, "samples_off", "samples_on", 20, 1.15, p95, ("off_p95_ms", "on_p95_ms"))
    if not commit_ok(x or {}, "25c31b6"):
        raise Miss("open_rel 없음 또는 base_commit 25c31b6 아님")
    return rel(x, "samples_base", "samples_target", 20, 1.05, p95, ("base_p95_ms", "target_p95_ms"))

def j_rel(d, metric, need, conf=None):
    """perf_baseline·perf_alt_hosts 교대 측정 원본 — samples[version].(metrics[metric]|value) 중앙값 +5% 재계산."""
    if conf and ((d.get("profiles") or {}).get("target") or {}).get("conf") != conf:
        raise Miss("대상 구성 %s 아님" % conf)
    s = {"base": [], "target": []}
    for e in d.get("samples") or []:
        if isinstance(e, dict) and e.get("version") in s:
            s[e["version"]].append((e.get("metrics") or {}).get(metric, e.get("value")))  # perf_alt_hosts 는 value 칸
    r = rel(s, "base", "target", need, 1.05, MED, ("base_median_ms", "target_median_ms"), pct=True)
    same(((d.get("metrics") or {}).get(metric) or {}).get("delta_pct"), r[0], "metrics.delta_pct")
    r[5]["base_commit"] = d.get("base_commit")
    return r

def j_fold5(x, sub):
    """PERF-09 open·cover(D-86) — total_time=samples[].value, displayed=유효 회차(value 숫자)의 displayed_ms. displayed 하나라도 없으면 MISSING."""
    ss = [s for s in (x or {}).get("samples") or [] if isinstance(s, dict) and fin(s.get("value"))]
    if sub == "total_time":
        return absj({"v": [s["value"] for s in ss], "median_ms": (x or {}).get("median_ms")}, "v", 5, 2000.0, MED, "median_ms")
    if any(not fin(s.get("displayed_ms")) for s in ss):
        raise Miss("displayed_ms 빠진 회차 있음")
    return absj({"v": [s["displayed_ms"] for s in ss]}, "v", 5, 2000.0, MED, "displayed_median_ms")

def j_bundle(d):
    b = d.get("bundle") or {}
    bb, tb = b.get("base_bytes"), b.get("target_bytes")
    if b.get("config") != "product" or not commit_ok(b, "25c31b6") or not (fin(bb) and fin(tb) and bb > 0 and tb > 0):
        raise Miss("제품판·25c31b6 기준·base_bytes·target_bytes 아님")
    dp = round((tb - bb) / bb * 100.0, 3)
    same(b.get("delta_pct"), dp, "delta_pct")
    return dp, 3.0, "%", "PASS" if le(tb, bb * 1.03) else "FAIL", 1, {"base_bytes": bb, "target_bytes": tb, "delta_pct": dp}

def j_menu(d):
    menus = (d.get("conditions") or {}).get("menus") or list((d.get("menus") or {}).keys())
    if not menus:
        raise Miss("메뉴 목록 없음")
    pooled = sum((vals((d.get("menus") or {}).get(m) or {}, "samples", 20) for m in menus), [])  # 메뉴마다 n≥20
    return absj({"v": pooled, "p95_ms": (d.get("budget") or {}).get("p95_ms")}, "v", 20, 50.0, p95, "p95_ms")

j_modules = lambda d: M.judge(d)  # noqa: E731 — total_configure ≤20 그리고 build_ms 비증가(D-112, perf_budget_judge_modules.py)
M.J = sys.modules[__name__]  # 분할 파일이 Miss·same·fin·le·sha 를 쓴다

def j_perf05(x, kind):
    if (x or {}).get("config") != "product":
        raise Miss("web.perf05 없음 또는 config=product 아님(D-84 제품판)")
    return absj(x, "samples_" + kind, 5, 5000.0, MED, kind + "_median_ms")

def classify(d):  # 원본 1개 → [(판정 id, 하위 칸|None, 판정 함수)]
    got, conf, tool, w = [], ((d.get("profiles") or {}).get("target") or {}).get("conf"), d.get("tool"), d.get("web") or {}
    if tool == "perf_budget_desktop" or str(d.get("schema", "")).startswith("perf-budget-desktop/"):
        got += [(i, None, lambda k=k, fn=fn: fn(d[k] or {})) for k, i, fn in (
            ("perf11", "PERF-11", lambda x: absj(x, "samples", 20, 200.0, p95, "p95_ms")),
            ("open_rel", "PERF-12-rel-desktop", lambda x: j_p12(x, "rel")), ("effect", "PERF-12-effect-desktop", lambda x: j_p12(x, "effect"))) if k in d]
    if tool == "perf_budget_web":
        got += [("PERF-12-%s-web" % k.split("_")[-1], None, lambda k=k: j_p12(w.get(k), k)) for k in ("open_rel", "effect") if k in w]
        got += [("PERF-05", "abs_" + k, lambda k=k: j_perf05(w["perf05"], k)) for k in ("first_frame", "tpaint") if "perf05" in w]
    if tool == "perf_fold5_budget":
        if d.get("folded_physically") is not False:
            raise Miss("folded_physically=false 기록 없음")
        got += [("PERF-09-" + k, s, lambda k=k, s=s: j_fold5(d.get(k), s)) for k in ("open", "cover") for s in SUBS["PERF-09-open"]]
    if d.get("schema") == "perf-menu-open/1" and d.get("host") in ("desktop", "web"):
        got += [("MENU-" + d["host"], None, lambda: j_menu(d)), ("MODULES-" + d["host"], None, lambda: j_modules(d))]
    if tool == "web_bundle_size":
        got.append(("WEB-BUNDLE", None, lambda: j_bundle(d)))
    if d.get("mode") == "abs_only" and conf == "R2R":
        got.append(("PERF-01-R2R", None, lambda: absj(d, "values_ms", 5, 2000.0, MED, "median_ms")))
    if (d.get("cache_key") or {}).get("host") == "desktop" and d.get("mode") != "abs_only":
        got += [("PERF-01-Work", "vs_" + c, lambda: j_rel(d, "PERF-01", 10, "Work")) for c in ("b06954b", "25c31b6") if commit_ok(d, c)]
    if d.get("host") == "web" and d.get("metric") == "web_startup_ms" and commit_ok(d, "25c31b6"):
        got.append(("PERF-05", "rel", lambda: j_rel(d, "web_startup_ms", 5)))
    if d.get("host") == "fold5" and d.get("metric") == "fold5_total_time_ms" and commit_ok(d, "25c31b6"):
        got.append(("PERF-09-rel", None, lambda: j_rel(d, "fold5_total_time_ms", 5)))
    return got

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def run_one(fn, d, path):  # 판정 함수 하나 → 칸. 도구 상태·D-58 조건이 어긋나면 MISSING, 보고값 불일치는 FAIL
    cell = {"source": path, "source_sha256": sha(path), "value": None, "limit": None, "unit": None, "n": 0, "detail": {}, "reason": "",
            "stamp": str(d.get("finished") or d.get("generated") or d.get("started") or "")}
    try:
        if str(d.get("status") or "").upper() in BAD_STATUS:
            raise Miss("도구 상태 %s" % d.get("status"))
        if d.get("pc_away_required") is not False:
            raise Miss("pc_away_required=false 기록 없음(D-58)")
        cell["value"], cell["limit"], cell["unit"], cell["result"], cell["n"], cell["detail"] = fn()
        cell["reason"] = cell["detail"].pop("_note", "")
    except Miss as e:
        cell.update(result="MISSING", reason=str(e))
    except (ValueError, TypeError, KeyError, ZeroDivisionError, AttributeError) as e:
        cell.update(result="FAIL", reason="%s: %s" % (type(e).__name__, e))
    return cell

def load(paths, found, inputs):
    """원본을 읽어 칸을 모은다. perf_fold5_budget 의 relative.source(perf_alt_hosts fold5 원본)는 따라가 함께 읽는다."""
    seen, todo = set(), list(paths)
    while todo:
        p = os.path.abspath(todo.pop(0))
        if p in seen:
            continue
        seen.add(p)
        try:
            d = json.load(open(p, encoding="utf-8-sig"))
            got = classify(d) if isinstance(d, dict) else []
        except (OSError, ValueError, Miss) as e:  # Miss = 파일 전체가 조건 미달(물리 접기 기록 없음) — 담긴 id 는 원본 없음으로 MISSING
            inputs.append({"path": p, "error": str(e)})
            continue
        inputs.append({"path": p, "sha256": sha(p), "ids": sorted("%s%s" % (i, "/" + s if s else "") for i, s, _ in got)})
        for i, s, fn in got:
            found.setdefault((i, s), []).append(run_one(fn, d, p))
        src = (d.get("relative") or {}).get("source") if d.get("tool") == "perf_fold5_budget" and isinstance(d.get("relative"), dict) else None
        if isinstance(src, str) and os.path.isfile(src):
            todo.append(src)

def build(paths, ac):  # 원본 경로 목록 + AC 요약 → perf_budget 결과
    found, inputs, rows = {}, [], []
    load(paths, found, inputs)
    for i in IDS:
        row, cells = {"id": i, "host": HOST.get(i) or i.rsplit("-", 1)[1]}, {}
        for s in SUBS.get(i, [None]):
            got = sorted(found.get((i, s), []), key=lambda c: c["stamp"])
            cells[s] = got[-1] if got else dict(dict.fromkeys(KEYS), result="MISSING", reason="원본 없음", n=0, detail={})
            row.setdefault("superseded", []).extend({"sub": s, "source": c["source"], "result": c["result"], "stamp": c["stamp"]} for c in got[:-1])
        if not row["superseded"]: del row["superseded"]  # noqa: E701
        if i not in SUBS:
            row.update({k: cells[None].get(k) for k in KEYS})
            info = (row["detail"] or {}).pop("_info", None)  # MODULES — 두 조건 칸(total_configure·build_ms_no_increase)과 INFO 칸(D-90·D-112)
            if info: row["sub"] = info  # noqa: E701
        else:
            pool = [c for c in cells.values() if c["unit"] == LEAD_UNIT[i] and fin(c["value"])] or list(cells.values())[:1]
            lead = max(pool, key=lambda c: c["value"] if fin(c["value"]) else -1e18)
            rs, srcs = [c["result"] for c in cells.values()], sorted({c["source"] for c in cells.values() if c["source"]})
            row.update(value=lead["value"], limit=lead["limit"], unit=lead["unit"] or LEAD_UNIT[i], n=min(c["n"] for c in cells.values()),
                       result="FAIL" if "FAIL" in rs else "MISSING" if "MISSING" in rs else "PASS",
                       reason="; ".join("%s:%s" % (s, c["reason"]) for s, c in cells.items() if c.get("reason")),
                       detail={s: c["detail"] for s, c in cells.items()}, sub={s: {k: c.get(k) for k in KEYS} for s, c in cells.items()},
                       source=srcs[0] if len(srcs) == 1 else srcs, source_sha256=sha(srcs[0]) if len(srcs) == 1 else [sha(x) for x in srcs])
        rows.append(row)
    ac_check(rows, ac)
    miss = sum(1 for r in rows if r["result"] == "MISSING")
    return {"generated": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "tool": "perf_budget_judge",
            "all_pass": miss == 0 and all(r["result"] == "PASS" for r in rows), "missing": miss, "metrics": rows, "inputs": inputs}

def ac_check(rows, ac):
    """AC 요약 값이 있으면 재계산 값과 대조한다(옮겨 적기 오류·임의 기재 차단). 없으면 대조하지 않는다."""
    by = {r["id"]: r for r in rows}
    for (acid, path), (i, s, key) in AC_MAP.items():
        v = (ac.get(acid) or {}).get("evidence")
        for k in path.split("."):
            v = v.get(k) if isinstance(v, dict) else None
        if v is None:
            continue
        r = by[i]; mine = ((r.get("detail") or {}).get(s) or {} if s else r.get("detail") or {}).get(key)
        good = fin(v) and fin(mine) and abs(float(v) - mine) <= TOL
        r.setdefault("ac_check", []).append({"ac": acid, "key": path, "ac_value": v, "computed": mine, "ok": good})
        if not good and r["result"] == "PASS":
            r.update(result="FAIL", reason="AC 요약 불일치 %s %s" % (acid, path))

def collect(ac_dir, raws):
    """AC-1010~1015 evidence 안의 원본 .json 경로 + --raw."""
    ac, paths = {}, [os.path.abspath(p) for p in raws]
    def walk(x):  # noqa: E306
        for v in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else []):
            walk(v)
        if isinstance(x, str) and x.endswith(".json"):
            p = x if os.path.isabs(x) else os.path.join(UI, x)
            if os.path.isfile(p) and not os.path.basename(p).startswith("AC-") and not p.endswith((".base.json", ".target.json")):
                paths.append(os.path.abspath(p))
    for n in range(1010, 1016):
        p = os.path.join(ac_dir or "", "AC-%d.json" % n)
        if ac_dir and os.path.isfile(p):
            ac["AC-%d" % n] = json.load(open(p, encoding="utf-8-sig"))
            walk(ac["AC-%d" % n].get("evidence"))
    return ac, list(dict.fromkeys(paths))

def main():
    ap = argparse.ArgumentParser(description="성능 예산 종합 판정(원본 직접 판정)")
    for name, kw in (("--ac-dir", {"default": os.path.join(UI, "logs", "b20")}), ("--raw", {"action": "append", "default": []}),
                     ("--out", {"default": os.path.join(UI, "logs", "b20", "perf_budget.json")}), ("--self-test", {"action": "store_true"}),
                     ("--build-compare-desktop", {"action": "append", "default": []}), ("--build-compare-web", {"action": "append", "default": []})):
        ap.add_argument(name, **kw)  # --build-compare-*: d90_compare.py 결과 JSON(MODULES build_ms 비증가, 없으면 MISSING)
    a = ap.parse_args()
    M.set_compare({"desktop": a.build_compare_desktop, "web": a.build_compare_web})
    if a.self_test:  # 경계 사례는 perf_budget_judge_selftest.py(300줄 상한 분리) — rc 를 그대로 돌려준다
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import perf_budget_judge_selftest as T
        return T.run(sys.modules[__name__])
    res = build(*reversed(collect(a.ac_dir, a.raw)))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    for r in res["metrics"]:
        print("%-24s %-7s value=%s limit=%s %s" % (r["id"], r["result"], r["value"], r["limit"], r.get("reason") or ""))
    print("all_pass=%s missing=%d → %s" % (res["all_pass"], res["missing"], a.out))
    return 0 if res["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
