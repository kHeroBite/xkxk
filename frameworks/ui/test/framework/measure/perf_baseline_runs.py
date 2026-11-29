# 데스크톱 교대 측정의 실행 위치 대칭화 — 기준판·현재판 출력 폴더를 측정 직전 같은 회차 폴더 아래 app_base·app_target 로 새로 복사해 같은 위치에서 기동한다(D-19)
"""
배경: 기준판은 %TEMP% 캐시 복사본, 현재판은 저장소 bin\\Work 에서 기동해 실행 위치가 판마다 달랐다(측정 대상이 아닌 변수).
같은 빌드라도 위치만 바뀌면 결과가 크게 달랐다(r5 정식 +12.33% ↔ 현재판도 %TEMP% 복사본 +1.2%).
두 판을 모두 같은 부모(회차 폴더)·같은 복사 시각으로 맞춘다. 복사본은 회차 폴더와 함께 perf_baseline 의 finally 가 지운다.
--no-stage 는 옛 방식(원래 위치에서 기동) 대조용이다. 어느 쪽이든 결과 JSON run_locations 에 원본·실행 위치를 남긴다.
"""
import os
import shutil
import time


def stage_apps(runs, base_exe, target_dir, target_exe, stage=True, copy=shutil.copytree):
    """(실행 파일 경로 {base, target}, run_locations) 를 돌려준다. stage=True 면 두 출력 폴더를 runs/app_base·runs/app_target 로 복사한다."""
    src = {"base": base_exe, "target": os.path.join(target_dir, target_exe)}
    loc = {"base_source": os.path.dirname(base_exe), "target_source": target_dir, "staged": bool(stage)}
    if not stage:
        loc.update(base=src["base"], target=src["target"])
        return src, loc
    exes = {}
    for ver in ("base", "target"):
        dst = os.path.join(runs, "app_" + ver)
        t0 = time.time()
        copy(os.path.dirname(src[ver]), dst)
        loc[ver + "_copy_s"] = round(time.time() - t0, 1)
        exes[ver] = os.path.join(dst, os.path.basename(src[ver]))
        if not os.path.isfile(exes[ver]):
            raise RuntimeError("복사본에 실행 파일 없음: %s" % exes[ver])
    loc.update(base=exes["base"], target=exes["target"])
    return exes, loc


def self_test_cases(case, td):
    """perf_baseline_selftest 가 부른다. 실제 폴더로 복사·경로·옛 방식·실행 파일 누락 거부를 확인한다."""
    def make(d, name):
        os.makedirs(d)
        open(os.path.join(d, name), "w").write("x")
        open(os.path.join(d, "dep.dll"), "w").write("y")
        return os.path.join(d, name)

    b = make(os.path.join(td, "s_cache", "app"), "base.exe")
    t = os.path.dirname(make(os.path.join(td, "s_repo", "bin", "Work", "net11.0"), "cur.exe"))
    runs = os.path.join(td, "s_runs")
    os.makedirs(runs)
    exes, loc = stage_apps(runs, b, t, "cur.exe")
    case("stage_both_under_runs", exes == {"base": os.path.join(runs, "app_base", "base.exe"), "target": os.path.join(runs, "app_target", "cur.exe")}
         and all(os.path.isfile(p) for p in exes.values()) and os.path.isfile(os.path.join(runs, "app_target", "dep.dll"))
         and loc["staged"] is True and loc["base_source"] == os.path.dirname(b) and loc["target_source"] == t and "target_copy_s" in loc)
    exes, loc = stage_apps(runs, b, t, "cur.exe", stage=False)
    case("no_stage_original_paths", exes == {"base": b, "target": os.path.join(t, "cur.exe")} and loc["staged"] is False
         and loc["target"] == os.path.join(t, "cur.exe"))
    try:
        stage_apps(os.path.join(td, "s_runs2"), b, t, "missing.exe", copy=lambda s, d: os.makedirs(d))
        rejected = False
    except RuntimeError:
        rejected = True
    case("stage_missing_exe_rejected", rejected)
