# 성능 예산 판정기의 MODULES 판정 — total_configure ≤20ms 그리고 build_ms(·데스크톱 host_main_created_ms)가 62e9bcd 대비 늘지 않을 때만 PASS(a18 §4.2, D-90·D-112·D-114·D-115)
"""
perf_budget_judge.py 가 불러 쓴다(300줄 상한 분리). 본체가 import 뒤 `M.J = <본체 모듈>` 로 Miss·same·fin·le·TOL 을 넘겨준다.
build_ms 비교 원본: test/framework/measure/d90_compare.py 의 결과 JSON(otest-1 임시본 산출 JSON 도 같은 키라 읽힌다).
  호스트마다 본체 인자 --build-compare-desktop / --build-compare-web 로 받고(여러 개면 가장 늦은 회차를 판정, 나머지는 superseded — D-75 2배 재측정),
  판정기는 원본 samples 로 build_ms·host_main_created_ms 중앙값을 각각 다시 계산한다(D-82·D-114). 예열(warmup=true)·오류 표본은 뺀다.
  지표마다 판마다 n ≥ 5 가 아니면 그 지표는 MISSING. 웹은 host_main_created_ms 를 기록하지 않아(데스크톱 호스트 전용 표식) 판정에서 빼고
  sub 에 N/A('웹 호스트 미기록(D-115)')로만 남긴다(PASS 로 세지 않음).
결과: 비교 원본이 없거나 값이 없으면 MISSING(부재는 통과가 아니다). total_configure 가 20ms 를 넘으면 비교 원본 유무와 무관하게 FAIL.
"""
import json
import os
import statistics

J = None  # perf_budget_judge 모듈(본체가 넣는다)
BASE_COMMIT = "62e9bcd"
MIN_N = 5  # §4.2 '데스크톱·웹 각 5회'
CMP = {}  # host → [경로...]
BAD = ("INVALID", "ERROR", "WAIT", "REJECTED", "REJECT", "RUNNING", "MISSING")


def set_compare(by_host):
    """{host: [경로...]} 를 등록한다(본체 main·자기시험)."""
    CMP.clear()
    CMP.update({h: [os.path.abspath(p) for p in (ps or [])] for h, ps in (by_host or {}).items()})


def _stamp(d):
    return str(d.get("finished") or d.get("generated") or d.get("started") or "")


def _pick(host):
    """호스트의 비교 원본 가운데 가장 늦은 회차 → (경로, dict, superseded 목록). 읽을 수 없는 파일은 superseded 에 오류로 남긴다."""
    got, bad = [], []
    for p in CMP.get(host) or []:
        try:
            got.append((_stamp(d := json.load(open(p, encoding="utf-8-sig"))), p, d))
        except (OSError, ValueError) as e:
            bad.append({"source": p, "error": str(e)})
    if not got:
        return None, None, bad
    got.sort(key=lambda t: t[0])
    return got[-1][1], got[-1][2], bad + [{"source": p, "stamp": s} for s, p, _ in got[:-1]]


def _side(samples, which, key):
    v = [s.get(key) for s in samples if isinstance(s, dict) and s.get("which") == which and not s.get("warmup") and not s.get("error")]
    v = [x for x in v if x is not None]
    if not all(J.fin(x) for x in v):
        raise J.Miss("%s %s 에 NaN·inf·숫자 아님" % (which, key))
    if any(x <= 0 for x in v):
        raise J.Miss("%s %s 에 0 이하 값" % (which, key))
    if len(v) < MIN_N:
        raise J.Miss("%s %s n=%d<%d" % (which, key, len(v), MIN_N))
    return [float(x) for x in v]


def build_compare(host):
    """build_ms 비증가 — (PASS|FAIL, detail). 원본·값 부재는 Miss."""
    path, d, sup = _pick(host)
    if d is None:
        raise J.Miss("build_ms 비교 원본 없음(--build-compare-%s)" % host)
    if str(d.get("status") or "").upper() in BAD:
        raise J.Miss("비교 원본 상태 %s" % d.get("status"))
    if d.get("host") != host:
        raise J.Miss("비교 원본 host=%r ≠ %s" % (d.get("host"), host))
    if not str(d.get("before_commit") or "").startswith(BASE_COMMIT):
        raise J.Miss("비교 원본 before_commit 이 %s 아님" % BASE_COMMIT)
    if d.get("pc_away_required") is not False:
        raise J.Miss("비교 원본 pc_away_required=false 기록 없음(D-58)")
    sm = d.get("samples")
    if not isinstance(sm, list):
        raise J.Miss("비교 원본 samples 없음")
    det, res = {"build_compare_source": path, "build_compare_sha256": J.sha(path), "build_compare_superseded": sup}, {}
    for key, pre in keys_for(host):  # 지표마다 따로 판정 — 값 부재는 그 지표만 MISSING(사유 기록), 판정은 judge 가 FAIL > MISSING 으로 묶는다
        try:
            b, t = _side(sm, "base", key), _side(sm, "target", key)
        except J.Miss as e:
            res[key] = ("MISSING", str(e))
            continue
        bm, tm = statistics.median(b), statistics.median(t)
        rep = (d.get("summary") or {}).get(key) or {}
        J.same(rep.get("before_median"), bm, "summary.%s.before_median" % key)
        J.same(rep.get("after_median"), tm, "summary.%s.after_median" % key)
        det.update({pre + "_before_median_ms": bm, pre + "_after_median_ms": tm, pre + "_delta_pct": round((tm - bm) / bm * 100.0, 3),
                    pre + "_n_before": len(b), pre + "_n_after": len(t)})
        res[key] = ("PASS" if J.le(tm, bm) else "FAIL", "")
    return res, det


KEYS = (("build_ms", "build"), ("host_main_created_ms", "hmc"))  # a18 §4.2 판정 ① 두 값(D-114, 정본 우선·더 엄격한 쪽)
# D-115: 웹 호스트는 host_main_created_ms 를 기록하지 않고(DesktopHost.cs:211 전용), 같은 구간의 대응 지표도 rt1b 원자료에 없다 → 웹은 build_ms 만
HOST_NA = {"web": {"host_main_created_ms": "웹 호스트 미기록(D-115)"}}
keys_for = lambda host: tuple(kp for kp in KEYS if kp[0] not in HOST_NA.get(host, {}))  # noqa: E731


def judge(d):
    """MODULES-<host> → (value, limit, unit, result, n, detail). detail._info 는 본체가 sub 칸으로 옮긴다."""
    md, host = d.get("modules") or {}, d.get("host")
    c, tc = md.get("count"), md.get("total_configure_ms")
    if md.get("recorded") is not True or not (J.fin(c) and c >= 1) or not J.fin(tc):
        raise J.Miss("모듈 기록 없음(recorded·count·total_configure_ms)")
    cfg = "PASS" if J.le(tc, 20.0) else "FAIL"
    info = {k: {"value": md.get(k) if J.fin(md.get(k)) else None, "unit": "ms", "result": "INFO"} for k in ("framework_init_ms", "build_ms")}
    info["total_configure"] = {"value": float(tc), "limit": 20.0, "unit": "ms", "result": cfg}
    det = {"total_configure_ms": float(tc)}
    try:
        cres, cdet = build_compare(host)
    except J.Miss as e:  # 비교 원본 자체가 없거나 조건 미달
        cres, cdet = {k: ("MISSING", str(e)) for k, _ in keys_for(host)}, {}
    det.update(cdet)
    note = [] if info["framework_init_ms"]["value"] is not None else ["framework_init_ms 미기록"]
    note += [] if cfg == "PASS" else ["total_configure 초과"]
    for key, why in HOST_NA.get(host, {}).items():  # 해당 없음 — PASS 로 세지 않고 칸만 남긴다
        info[key + "_no_increase"] = {"value": None, "unit": "ms", "result": "N/A", "reason": why}
    for key, pre in keys_for(host):
        r, why = cres[key]
        info[key + "_no_increase"] = {"value": cdet.get(pre + "_after_median_ms"), "limit": cdet.get(pre + "_before_median_ms"),
                                                         "unit": "ms", "result": r, **({"reason": why} if why else {})}
        if r == "FAIL":
            note.append("%s 증가 %.3f→%.3f" % (key, cdet[pre + "_before_median_ms"], cdet[pre + "_after_median_ms"]))
        elif r == "MISSING":
            note.append("%s 비교: %s" % (key, why))
    rs = [cfg] + [cres[k][0] for k, _ in keys_for(host)]
    if "FAIL" not in rs and "MISSING" in rs:  # FAIL > MISSING — 비교 원본·값 부재는 통과가 아니다
        raise J.Miss("; ".join(note))
    return float(tc), 20.0, "ms", "FAIL" if "FAIL" in rs else "PASS", int(c), dict(det, _info=info, _note="; ".join(note))
