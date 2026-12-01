# pack_consume.sh 결과 기록기 — 회차 사본(최근 10개)과 고정 경로 단계 병합을 남긴다(UTODO-0083, B18 D4·design_contract I3)
# 사용: pack_consume_runs.py write --tsv <단계 tsv> --result <pack_consume.json> --runs <회차 폴더> --ts <시각> --steps <요청 단계>
#        --version V --feed local|server [--exe E --pid P --alive N --win true|false] [--residual N] [--wait 'WAIT_USER_ACTION …']
#       pack_consume_runs.py own-tree --roots <PID,…>  (표준입력 'PID 부모PID' 줄 → 그 PID 와 자손만 출력, 정리 때 자기 프로세스만 끄는 용도)
#       pack_consume_runs.py --self-test
# rc: 이번 회차 결과 — 0 전부 PASS, 1 단계 실패, 3 WAIT_USER_ACTION(설정 없음 — 단계 없음, 병합 안 함), 2 입력 오류
import argparse
import json
import os
import sys
import tempfile

KEEP_RUNS = 10


def read_steps(tsv, feed, ts):
    steps = []
    with open(tsv, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            n, rc, log = line.rstrip("\n").split("\t")
            steps.append({"name": n, "feed": feed, "rc": int(rc), "log": log, "run": ts})
    return steps


def write(a):
    steps = read_steps(a.tsv, a.feed, a.ts)
    rc = 3 if a.wait else (0 if steps and all(s["rc"] == 0 for s in steps) else 1)
    cons = None
    if a.exe:
        cons = {"exe": a.exe, "pid": int(a.pid) if str(a.pid).isdigit() else None,
                "alive_sec": int(a.alive), "main_window": a.win == "true"}
    run = {"version": a.version, "feed": a.feed, "rc": rc, "run": a.ts, "steps_requested": a.steps,
           "residual": int(a.residual), "wait": a.wait or None, "steps": steps, "consumer": cons}
    os.makedirs(a.runs, exist_ok=True)
    name = f"{a.ts}_{a.feed}_{a.steps.replace(',', '+')}.json"
    path = os.path.join(a.runs, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(run, f, ensure_ascii=False, indent=1)
    olds = sorted(x for x in os.listdir(a.runs) if x.endswith(".json"))
    for x in olds[:-KEEP_RUNS]:  # 오래된 회차부터 지운다(이름이 시각으로 시작)
        os.remove(os.path.join(a.runs, x))
    if not a.wait:  # 설정 없음 회차는 단계가 없어 병합하지 않는다(회차 사본에만 남는다)
        try:
            with open(a.result, encoding="utf-8") as f:
                merged = json.load(f)
            if not isinstance(merged.get("steps"), list):
                raise ValueError("steps")
        except (OSError, ValueError):
            merged = {"steps": []}
        new = {(a.feed, s["name"]) for s in steps}
        # 옛 형식(B17, feed 필드 없음) 단계는 그 파일의 feed 로 본다
        old = [dict(s, feed=s.get("feed") or merged.get("feed")) for s in merged["steps"] if isinstance(s, dict)]
        merged["steps"] = [s for s in old if (s.get("feed"), s.get("name")) not in new] + steps
        merged.update(version=a.version, feed=a.feed, residual=int(a.residual), last_run=a.ts)
        if cons:
            merged["consumer"] = cons
        merged["rc"] = 0 if merged["steps"] and all(s.get("rc") == 0 for s in merged["steps"]) else 1
        with open(a.result, "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=1)
    failed = sum(s["rc"] != 0 for s in steps)
    word = "WAIT" if a.wait else ("PASS" if rc == 0 else "FAIL")
    print(f"pack_consume version={a.version} feed={a.feed} steps={len(steps)} failed={failed} "
          f"residual={a.residual} run={path} result={word} rc={rc}")
    return rc


def own_tree(rows, roots):
    # rows: (pid, ppid) 목록, roots: 이 도구가 기록한 PID. 뿌리와 그 자손만 돌려준다(남의 PID 는 끼지 않는다)
    kids = {}
    for pid, ppid in rows:
        kids.setdefault(ppid, []).append(pid)
    alive = {pid for pid, _ in rows}
    out, todo = [], [r for r in roots if r in alive]
    while todo:
        p = todo.pop()
        if p in out:
            continue
        out.append(p)
        todo.extend(c for c in kids.get(p, []) if c != p)
    return out


def own_tree_cmd(roots_arg):
    roots = [int(x) for x in roots_arg.split(",") if x.strip().isdigit()]
    rows = []
    for line in sys.stdin:
        f = line.split()
        if len(f) >= 2 and f[0].isdigit() and f[1].isdigit():
            rows.append((int(f[0]), int(f[1])))
    for p in own_tree(rows, roots):
        print(p)
    return 0


def parser():
    p = argparse.ArgumentParser(add_help=True)
    p.add_argument("cmd", nargs="?", choices=["write", "own-tree"])
    p.add_argument("--roots", default="")
    p.add_argument("--self-test", action="store_true")
    for k in ("tsv", "result", "runs", "ts", "steps", "version", "feed"):
        p.add_argument("--" + k)
    p.add_argument("--exe", default="")
    p.add_argument("--pid", default="")
    p.add_argument("--alive", default="0")
    p.add_argument("--win", default="false")
    p.add_argument("--residual", default="0")
    p.add_argument("--wait", default="")
    return p


def run_case(d, ts, steps, lines, wait="", exe=""):
    tsv = os.path.join(d, "s.tsv")
    with open(tsv, "w", encoding="utf-8") as f:
        f.write("".join(lines))
    a = parser().parse_args(["write", "--tsv", tsv, "--result", os.path.join(d, "pc.json"), "--runs",
                             os.path.join(d, "runs"), "--ts", ts, "--steps", steps, "--version", "9.9.9",
                             "--feed", "local", "--wait", wait, "--exe", exe, "--pid", "12", "--alive", "15",
                             "--win", "true"])
    return write(a)


def self_test():
    bad = []
    with tempfile.TemporaryDirectory() as d:
        res = os.path.join(d, "pc.json")
        ok = lambda c, m: c or bad.append(m)  # noqa: E731
        ok(run_case(d, "20261201_000001", "pack,check", ["pack\t0\ta\n", "check\t0\tb\n"]) == 0, "1 전체 PASS rc0")
        ok(run_case(d, "20261201_000002", "check", ["check\t1\tc\n"]) == 1, "2 일부 실패 rc1")
        m = json.load(open(res, encoding="utf-8"))
        names = {s["name"]: s for s in m["steps"]}
        ok(set(names) == {"pack", "check"}, "3 일부 재실행이 앞 단계를 지우지 않음")
        ok(names["pack"]["run"] == "20261201_000001" and names["check"]["run"] == "20261201_000002", "4 단계별 run 시각")
        ok(m["rc"] == 1, "5 병합 rc 는 전체 단계 기준")
        ok(run_case(d, "20261201_000003", "consumer", [], wait="WAIT_USER_ACTION XKXK_FEED_URL") == 3, "6 WAIT rc3")
        m2 = json.load(open(res, encoding="utf-8"))
        ok(m2.get("last_run") == "20261201_000002", "7 WAIT 회차는 병합하지 않음")
        ok(run_case(d, "20261201_000004", "smoke", ["smoke\t0\ts\n"], exe="x.exe") == 0, "8 consumer 정보 갱신")
        ok(json.load(open(res, encoding="utf-8")).get("consumer", {}).get("alive_sec") == 15, "8b consumer 기록")
        for i in range(5, 17):
            run_case(d, f"20261201_{i:06d}", "check", ["check\t0\tc\n"])
        runs = sorted(os.listdir(os.path.join(d, "runs")))
        ok(len(runs) == KEEP_RUNS and runs[0].startswith("20261201_000007"), "9 회차 사본 최근 10개")
        ok(run_case(d, "20261201_000020", "pack", []) == 1, "10 단계 0개는 PASS 아님")
        with open(res, "w", encoding="utf-8") as f:
            f.write("{깨짐")
        ok(run_case(d, "20261201_000021", "pack", ["pack\t0\ta\n"]) == 0, "11 깨진 병합 파일은 새로 시작")
    # 종료 대상: 자기 PID 와 그 자식만. 남의 PID(같은 이름의 dotnet 등)·부모·형제는 끼지 않는다
    rows = [(100, 1), (101, 100), (102, 101), (200, 1), (201, 200), (300, 100), (1, 0)]
    ok(sorted(own_tree(rows, [100])) == [100, 101, 102, 300], "12 자기 PID 와 자손만")
    ok(200 not in own_tree(rows, [100]) and 201 not in own_tree(rows, [100]), "13 남의 PID 는 종료 대상 아님")
    ok(1 not in own_tree(rows, [101]) and 100 not in own_tree(rows, [101]), "14 부모는 종료 대상 아님")
    ok(own_tree(rows, [999]) == [] and own_tree(rows, []) == [], "15 기록 PID 가 없거나 이미 끝났으면 0개")
    ok(own_tree([(5, 5)], [5]) == [5], "16 자기 자신이 부모인 행에서 멈춤")
    for b in bad:
        print("FAIL " + b)
    print(f"pack_consume_runs self-test cases=17 failed={len(bad)} rc={1 if bad else 0}")
    return 1 if bad else 0


def main():
    a = parser().parse_args()
    if a.self_test:
        return self_test()
    if a.cmd == "own-tree":
        return own_tree_cmd(a.roots)
    if a.cmd != "write" or not all([a.tsv, a.result, a.runs, a.ts, a.steps, a.version, a.feed]):
        print("write 에는 --tsv --result --runs --ts --steps --version --feed 가 필요하다", file=sys.stderr)
        return 2
    return write(a)


if __name__ == "__main__":
    sys.exit(main())
