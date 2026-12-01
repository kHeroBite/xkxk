# snap_assist_fg --offscreen 모드 — 화면 밖(--bg-pos auto) 기동·L0 원격 명령(tour.key·ui.pointerDrag)만으로 F1·H16 을 재고 실입력 호출 수를 센다(D-54)
"""snap_assist_fg.py --offscreen 이 부른다(직접 실행하지 않는다).
- 기동: rr.Rig 를 그대로 쓰되 앱 인자에 --bg-pos auto(VirtualScreen 밖 자동 계산)·--offscreen-guard on 을 더하고, 창을 모니터로 옮기는 move·전경 획득은 하지 않는다.
  고정 음수 좌표는 쓰지 않는다(보조 모니터가 음수 영역일 수 있다). 창 최소화도 하지 않는다. 기동 뒤 창 사각형과 모든 모니터 영역의 교집합 면적을 다시 잰다.
- 조작: F1 은 tour.key key=Tab [shift=true](앱 TopLevel 키 이벤트, OS 입력 아님), H16 은 ui.pointerDrag x·y(앱 내부 포인터, grab 30% 지점)로 MDI 제목을 MDI 영역 왼쪽 가장자리까지 끈다(창 폭 그대로).
- 실입력(safe_click·safe_key = SendInput·SetCursorPos 계열)은 부르지 않는다. 부르려 하면 실행하지 않고 세어 InputRefused 로 막는다 → 결과 real_input_calls.
- user_returned.flag·pc_away 검사는 하지 않는다(화면 밖·실입력 0 이라 사용자 입력과 겹치지 않는다).
"""
import json
import os
import time

import retest_real_input as rr

BG_ARGS = ("--bg-pos", "auto", "--offscreen-guard", "on")
# A27 1차(12-01): PART_Grid 가운데는 기능 버튼 Path 가 가려 거부, PART_Header 가운데(420폭 창 210 DIP)는 grab(60..110) 밖 버튼 자리라
# MdiSnapDrag.OnPressed 의 PanelJoinTargets.IsTitlePress 가 거부(mdi-snap 0건). B19(UTODO-0089): 창을 넓히지 않고 ui.pointerDrag x·y 로
# 실입력판 title_point 와 같은 grab 30% 지점을 누른다(420 폭 그대로 — 실입력판 H16 과 같은 조건)
DRAG_TARGETS = ("PART_Header", "PART_Grid")
GRAB_FX = 0.3  # snap_assist_fg.Ctx.title_point(doc, 0.3) 과 같은 grab 구간 내 비율
DRAG_STEPS = 24
EDGE_DIP = 4  # 실입력 모드 item_h16 과 같은 끝점(MDI 영역 안쪽 4 DIP, 세로 가운데)


def overlap(a, b):
    """두 사각형 {l,t,r,b} 의 교집합 면적(px). 맞닿기만 하면 0."""
    w = min(a["r"], b["r"]) - max(a["l"], b["l"])
    h = min(a["b"], b["b"]) - max(a["t"], b["t"])
    return w * h if w > 0 and h > 0 else 0


def intersection_area(rect, monitors):
    return sum(overlap(rect, m["bounds"]) for m in monitors)


def vs_rect(vs):
    x, y, w, h = vs
    return {"l": x, "t": y, "r": x + w, "b": y + h}


class OffscreenRig(rr.Rig):
    """화면 밖 rig — 실입력·전경 획득·화면 안 이동을 하지 않는다."""

    def __init__(self, args, work, monitors=None):
        self.args, self.work = args, os.path.abspath(work)
        self.pid = self.main = self.r = self.data = None
        self.gates, self.leaks, self.dry_points = [], [], []
        self.real_input_calls, self.blocked = 0, []
        self.monitors = monitors if monitors is not None else rr.base.wp(0, ["monitors"])[0]["monitors"]
        # 모니터 이름은 쓰지 않는다(화면 밖). 부모 start 가 work 영역을 읽으므로 첫 모니터를 자리로 둔다
        self.monitor = next((m for m in self.monitors if args.monitor in m["device"]), self.monitors[0] if self.monitors else {"work": {"r": 0, "t": 0}})

    def start(self, extra=(), reuse=False):
        orig = rr.base.wp

        def no_move(pid, ops):  # 부모 start 의 'move:'(모니터 안으로 옮기기)만 뺀다. 읽기(list 등)는 그대로
            keep = [o for o in ops if not str(o).startswith("move:")]
            return orig(pid, keep) if keep else [{} for _ in ops]

        rr.base.wp = no_move
        try:
            rr.Rig.start(self, extra=BG_ARGS + tuple(extra), reuse=reuse)
        finally:
            rr.base.wp = orig

    def acquire(self, hwnd):
        return {"hwnd": 0, "pid": 0, "skipped": "offscreen — 전경 획득 안 함"}

    def _refuse(self, kind, detail):
        self.real_input_calls += 1
        self.blocked.append({"t": time.strftime("%H:%M:%S"), "kind": kind, "detail": str(detail)[:120]})
        raise rr.InputRefused("offscreen 모드는 실입력 금지: %s" % kind)

    def click(self, x, y, button="Left", hwnd=None, drag=None, no_click=False, expected=None):
        self._refuse("click", (x, y, drag))

    def key(self, name, hwnd=None):
        self._refuse("key", name)

    def gate(self, hwnd=None):
        self._refuse("gate", hwnd)


def xywh(r):
    return [r["l"], r["t"], r["r"] - r["l"], r["b"] - r["t"]]


def fg_read(c):  # 전경 창 조회(GetForegroundWindow — fg_info.ps1 읽기만, -Restore 없음). 실입력이 아니라 real_input_calls 에 세지 않는다
    return c.rig.foreground()


def fg_record(c, before):
    """조작 직후 전경을 다시 읽어 전후 기록. 시험 앱이 전경이 되면 target_became_foreground(Mars 규칙 — 그 회차 중단·FAIL)."""
    after = fg_read(c)
    return {"foreground_before": before, "foreground_after": after, "foreground_changed": after.get("hwnd") != before.get("hwnd"),
            "target_became_foreground": bool(c.rig.pid) and after.get("pid") == c.rig.pid}


def offscreen_check(rig, virtual_screen):
    """기동 뒤 메인 창 사각형과 VirtualScreen 을 다시 재 교집합 면적을 남긴다(판정기 A27 형식: [x,y,w,h] 숫자, intersection_area).
    intersection_area 는 VirtualScreen 과의 교집합 면적이다(모니터 사이 빈틈도 겹침으로 보는 엄격한 쪽). 모니터별 합도 함께 남긴다."""
    wins = rig.windows()
    main = next((w for w in wins if w["hwnd"] == rig.main), None) or {}
    rect = main.get("rect")
    vs = vs_rect(virtual_screen) if virtual_screen else None
    if not rect or not vs:
        return {"window_rect": xywh(rect) if rect else None, "virtual_screen": list(virtual_screen) if virtual_screen else None,
                "intersection_area": None, "why": "창 사각형 또는 VirtualScreen 을 읽지 못함"}
    return {"window_rect": xywh(rect), "virtual_screen": [int(v) for v in virtual_screen], "intersection_area": overlap(rect, vs),
            "monitors": [xywh(m["bounds"]) for m in rig.monitors], "monitors_area": intersection_area(rect, rig.monitors),
            "own_windows": len(wins), "own_windows_area": sum(intersection_area(w["rect"], rig.monitors) for w in wins if w.get("rect"))}


# F1 — Snap Assist 안 Tab·Shift+Tab 순환(tour.key, OS 입력 아님) ------------------------------
def item_f1(c):
    ids = c.open_mdi(4)
    fg0 = fg_read(c)
    f = c.flyout_pick(ids[0], "quad", 0)
    s0 = c.wait_assist(True)
    out = {"flyout": f, "start": s0.get("state"), "via": "tour.key"}
    if not s0.get("isActive"):
        return "FAIL", dict(out, why="세션이 뜨지 않음")
    n = s0["parsed"].get("candidates", 0)
    seq, keys = [("start", s0["parsed"].get("focus"))], []
    for name in ("Tab", "Tab", "Shift+Tab", "Shift+Tab"):
        r = c.call("tour.key", key="Tab", shift=True) if name == "Shift+Tab" else c.call("tour.key", key="Tab")
        keys.append({"key": name, "handled": (r or {}).get("handled"), "ok": r is not None})
        time.sleep(0.3)
        s = c.assist()
        seq.append((name, s["parsed"].get("focus"), s.get("isActive")))
    fg = fg_record(c, fg0)
    out.update(candidates=n, seq=seq, keys=keys, **fg)
    c.call("snapassist.cancel")
    time.sleep(0.3)
    if fg["target_became_foreground"]:
        return "FAIL", dict(out, why="시험 앱이 전경이 됨 — 중단(Mars 규칙)")
    start, t1, t2, s1, s2 = [x[1] for x in seq]
    ok = n >= 2 and all(k["ok"] for k in keys) and t1 != start and s1 != t2 and s2 == start and s1 == t1
    out["expect"] = "Tab,Tab 으로 앞으로 두 칸 → Shift+Tab 으로 한 칸씩 되돌아 start 복귀(실입력 모드와 같은 판정)"
    return ("PASS" if ok else "FAIL"), out


# H16 — ui.pointerDrag 로 MDI 제목을 왼쪽 가장자리까지 끌기 → 후보 카드 표시 시간 ----------------------
def area_origin(area, client, dpi):
    """MDI 영역 왼쪽 위의 창 DIP 좌표. area 는 화면 px(x,y), client 는 창 클라이언트 화면 px."""
    s = dpi / 96.0
    return (area["x"] - client["l"]) / s, (area["y"] - client["t"]) / s


def grab_point(area, d):
    """실입력판 title_point(doc, 0.3) 와 같은 점(MDI 영역 DIP) → (x, y, lo, hi). 끌 수 있는 구간이 4 DIP 미만이면 None."""
    b, g = d["bounds"], d.get("grab") or {"left": 60, "rightInset": 310, "titleBottom": 33}
    lo = max(b["x"] + g.get("left", 60), 0)
    hi = min(b["x"] + b["w"] - g.get("rightInset", 310), area["dipW"])
    if hi - lo < 4:
        return None
    return round(lo + (hi - lo) * GRAB_FX, 1), round(b["y"] + min(16, g.get("titleBottom", 33) / 2), 1), lo, hi


def plan_drag(area, origin, start):
    """끌 거리(DIP) — 누른 점(창 DIP)에서 MDI 영역 안쪽 EDGE_DIP·세로 가운데 끝점까지."""
    return round(origin[0] + EDGE_DIP - start[0], 1), round(origin[1] + area["dipH"] / 2 - start[1], 1)


def doc_state(c, doc):
    st = c.call("placement.state") or {}
    return st.get("area"), next((d for d in st.get("docs") or [] if d.get("id") == doc), None)


def drag_title(c, doc):
    """창 폭을 바꾸지 않고 grab 30% 지점을 대상 컨트롤 좌표 x·y 로 넘겨 누른다(UTODO-0089). 앱이 x·y 를 지켰는지 응답 point 로 확인한다."""
    area, d = doc_state(c, doc)
    w = c.rig.win(c.rig.main)
    org = area_origin(area, w["client"], w["dpi"])
    gp = grab_point(area, d) if d else None
    if gp is None:
        return None, None, [{"ok": False, "error": "끌 수 있는 구간 없음"}]
    gx, gy, lo, hi = gp
    tries = []
    for tid in DRAG_TARGETS:
        b = c.rig.find(tid, doc=doc)
        if not b or not b.get("bounds"):
            tries.append({"id": tid, "ok": False, "error": "ui.find 없음"})
            continue
        tb = b["bounds"]
        lx, ly = round(org[0] + gx - tb["x"], 1), round(org[1] + gy - tb["y"], 1)
        if not (0 <= lx <= tb["w"] and 0 <= ly <= tb["h"]):  # grab 점이 이 컨트롤 밖 — 보내지 않고 다음 대상
            tries.append({"id": tid, "ok": False, "error": "grab 점이 대상 밖", "x": lx, "y": ly, "grab": [lo, hi]})
            continue
        dx, dy = plan_drag(area, org, (tb["x"] + lx, tb["y"] + ly))
        t0 = time.perf_counter()
        out = c.call("ui.pointerDrag", id=tid, doc=doc, x=lx, y=ly, dx=dx, dy=dy, steps=DRAG_STEPS)
        t_ret = time.perf_counter()
        pt = (out or {}).get("point") or {}
        honored = all(isinstance(pt.get(k), (int, float)) and abs(pt[k] - v) < 0.05 for k, v in (("x", lx), ("y", ly)))  # 옛 빌드(x·y 모름)는 point 를 돌려주지 않는다 — 가운데 누름을 성공으로 세지 않는다
        tries.append({"id": tid, "x": lx, "y": ly, "dx": dx, "dy": dy, "grab": [lo, hi], "ok": out is not None, "point_honored": honored, "resp": out})
        if out is not None:
            return (t0, t_ret, tries) if honored else (None, None, tries)
    return None, None, tries


def snapshot(c, doc):
    """회차 전후 기록: MdiSnapDrag 진단(snapcell.lastdrag)·문서 bounds·메인 창 사각형."""
    ld = c.call("snapcell.lastdrag") or {}
    _, d = doc_state(c, doc)
    w = c.rig.win(c.rig.main) or {}
    return {"lastDrag": ld.get("lastDrag"), "lastOutcome": ld.get("lastOutcome"), "doc_bounds": (d or {}).get("bounds"), "main_rect": w.get("rect")}


def item_h16(c, runs):
    rows = []
    for i in range(runs):
        ids = c.open_mdi(4)
        before = snapshot(c, ids[0])
        fg0 = fg_read(c)
        t0, t_ret, tries = drag_title(c, ids[0])
        t_act = t_card = None
        s = {}
        if t_ret:
            for _ in range(60):
                s = c.assist()
                if s.get("isActive"):
                    t_act = time.perf_counter()
                    break
                time.sleep(0.02)
        if t_act:
            for _ in range(40):
                card = c.rig.find("snap.assist.card.0.thumb") or c.rig.find("snap.assist.card.0")
                if card and card.get("effectivelyVisible"):
                    t_card = time.perf_counter()
                    break
                time.sleep(0.02)
        ms = lambda t: round((t - t_ret) * 1000) if t and t_ret else None  # noqa: E731
        row = {"run": i, "via": "ui.pointerDrag", "tries": tries, "drag_total_ms": round((t_ret - t0) * 1000) if t_ret else None,
               "ret_to_active_ms": ms(t_act), "ret_to_card_ms": ms(t_card), "state": s.get("state"), "skip": s.get("lastSkipReason"),
               "before": before, "after": snapshot(c, ids[0])}
        row["window_resized_for_grab"] = False  # B19: 창 폭을 바꾸지 않는다(실입력판 420 폭과 같은 조건)
        row["point_honored"] = any(t.get("point_honored") for t in tries)
        row.update(fg_record(c, fg0))
        rows.append(row)
        print("  H16(offscreen) run%d %s" % (i, json.dumps(row, ensure_ascii=False, default=str)), flush=True)
        c.call("snapassist.cancel")
        time.sleep(0.5)
        if row["target_became_foreground"]:
            row["aborted"] = "시험 앱이 전경이 됨 — 중단(Mars 규칙)"
            break
    vals = [r["ret_to_card_ms"] for r in rows if r["ret_to_card_ms"] is not None]
    summary = {"n": len(vals), "ms": vals, "min": min(vals) if vals else None, "max": max(vals) if vals else None,
               "median": sorted(vals)[len(vals) // 2] if vals else None}
    ok = len(vals) >= runs and not any(r.get("aborted") for r in rows) and all(r["point_honored"] for r in rows)
    return ("PASS" if ok else "FAIL"), {"rows": rows, "summary": summary, "window_resized_for_grab": False,
                                        "foreground_changed_runs": sum(1 for r in rows if r["foreground_changed"]),
                                        "note": "ui.pointerDrag x·y 로 grab 30% 지점을 눌렀다(창 폭 그대로, point_honored=앱이 x·y 를 지킴). ms 는 ui.pointerDrag 반환(앱 내부 포인터 뗌 직후)~원격 폴링으로 본 표시까지. 폴링 간격·원격 왕복이 포함된 상한값"}


ITEMS = {"F1": lambda c, runs: item_f1(c), "H16": item_h16}


def run(a, ctx_cls, rig_cls=OffscreenRig, resolve=None, virtual_screen=None, out_name="snap_assist_fg.json"):
    """--offscreen 본체. 복귀 플래그·pc_away 를 보지 않는다. 반환 rc: 0=전 항목 PASS, 1=FAIL·화면 노출, 2=기동 실패."""
    from types import SimpleNamespace
    args = SimpleNamespace(run_dir=a.run_dir, monitor=a.monitor, user_pid=a.user_pid, dry_run_endpoints=False, allow_outside_main=False)
    os.makedirs(a.work, exist_ok=True)
    if not (resolve or rr.resolve_user_pid)(args):
        return 2
    if virtual_screen is None:
        virtual_screen = rr.app.virtual_screen
    out_path = os.path.join(a.work, out_name)
    results = {"started": rr.now_iso(), "run_dir": a.run_dir, "offscreen": True, "bg_pos": " ".join(BG_ARGS),
               "real_input_calls": 0, "items": {}, "offscreen_checks": []}
    code = 0
    for name in [x.strip() for x in a.items.split(",") if x.strip()]:
        rig = rig_cls(args, os.path.join(a.work, name))
        os.makedirs(rig.work, exist_ok=True)
        status, detail, chk = "중단", {}, None
        try:
            if name not in ITEMS:
                raise rr.InputRefused("offscreen 모드 미지원 항목(F1·H16 만): %s" % name)
            rig.start()
            chk = offscreen_check(rig, virtual_screen())
            results["offscreen_checks"].append(dict(chk, item=name))
            if chk["intersection_area"] != 0 or chk.get("monitors_area"):
                status, detail = "FAIL", {"why": "창이 VirtualScreen(모니터 영역)과 겹치거나 사각형을 못 읽음 — 측정하지 않고 멈춤", "check": chk}
            else:
                status, detail = ITEMS[name](ctx_cls(rig, rig.work), a.runs)
        except rr.InputRefused as e:
            status, detail = "FAIL", {"refused": str(e)}
        except SystemExit as e:
            status, detail, code = "기동실패", {"error": str(e)}, code or 2
        finally:
            rig.stop()
        results["real_input_calls"] += rig.real_input_calls
        results["items"][name] = {"status": status, "detail": detail, "offscreen_check": chk, "real_input_calls": rig.real_input_calls, "blocked": rig.blocked}
        results["offscreen_check"] = chk or results.get("offscreen_check")
        print("%s(offscreen) → %s" % (name, status), flush=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=1, default=str)
        if status != "PASS":
            code = code or 1
    return code
