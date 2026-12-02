// 별별UI 빌더의 마지막 Build 1회분 모듈별 구성 시간을 보관하는 내부 기록기(UADR 공개 멤버 없음)
using System.Collections.Generic;
using System.Diagnostics;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// <see cref="XkxkUiBuilder.Build"/> 의 모듈별 Configure 시간과 Build 전체 시간을 기록한다.
/// </summary>
/// <remarks>
/// 마지막 Build 1회분만 보관한다(Begin 이 이전 기록을 지운다). 제품판에서도 기록하며 비용은 모듈당 타임스탬프 2회다.
/// 한계: 기록은 프로세스 전역 1벌이라 여러 빌더가 동시에(병렬로) Build 하면 모듈 기록이 섞일 수 있다.
/// </remarks>
internal static class UiModuleTimings
{
    private static readonly object Gate = new();
    private static readonly List<(int Order, string Id, double ConfigureMs, bool Ok)> Entries = new();
    private static bool _recorded;
    private static double? _buildMs;
    private static double? _frameworkInitMs;

    /// <summary>
    /// 마지막 Build 의 프레임워크 선행 초기화 시간(ms, D-85·D-90). 모듈 구성 시간에는 들어가지 않고 Build 전체 시간에는 포함된다.
    /// Build 전이거나 모듈이 0개라 선행 초기화를 하지 않았으면 null 이다.
    /// </summary>
    internal static double? FrameworkInitMs
    {
        get
        {
            lock (Gate)
            {
                return _frameworkInitMs;
            }
        }
    }

    /// <summary>새 Build 기록을 시작한다. 이전 기록을 지우고 Complete 전까지 Recorded=false 다.</summary>
    internal static void Begin()
    {
        lock (Gate)
        {
            Entries.Clear();
            _recorded = false;
            _buildMs = null;
            _frameworkInitMs = null;
#if PD_DIAGNOSTICS
            _stageCount = 0;
            _stagesOpen = true;
            _lastMark = Stopwatch.GetTimestamp();
#endif
        }
    }

    /// <summary>
    /// 진단판 전용 하위 구간 기록(D-102·D-113). 직전 표시(Begin 또는 앞 Mark) 뒤 흐른 ms 를 이름과 함께 더한다.
    /// Begin~Complete 사이(Build 1회분)만 기록하고, 미리 잡은 고정 배열(용량 32)에 넣는다 — 할당·제네릭 인스턴스화·문자열 연결 없음(M1).
    /// 이름은 호출부의 고정 문자열이다. 제품판(PD_DIAGNOSTICS 없음)에서는 [Conditional] 로 호출 자체가 빠진다.
    /// </summary>
    [Conditional("PD_DIAGNOSTICS")]
    internal static void Mark(string name)
    {
#if PD_DIAGNOSTICS
        lock (Gate)
        {
            if (!_stagesOpen || _stageCount >= StageCapacity)
            {
                return;
            }

            var now = Stopwatch.GetTimestamp();
            StageNames[_stageCount] = name;
            StageMs[_stageCount++] = Stopwatch.GetElapsedTime(_lastMark, now).TotalMilliseconds;
            _lastMark = now;
        }
#endif
    }

#if PD_DIAGNOSTICS
    private const int StageCapacity = 32;
    private static readonly string[] StageNames = new string[StageCapacity];
    private static readonly double[] StageMs = new double[StageCapacity];
    private static int _stageCount;
    private static bool _stagesOpen;
    private static long _lastMark;

    /// <summary>진단판 전용: 마지막 Build 의 하위 구간 사본(기록 순서). perf.modules 의 stages 용(사본은 Build 밖에서 만든다).</summary>
    internal static IReadOnlyList<(string Name, double Ms)> StageSnapshot()
    {
        lock (Gate)
        {
            var copy = new (string Name, double Ms)[_stageCount];
            for (var i = 0; i < _stageCount; i++)
            {
                copy[i] = (StageNames[i], StageMs[i]);
            }

            return copy;
        }
    }
#endif

    /// <summary>프레임워크 선행 초기화 시간을 기록한다(Begin 뒤, 모듈 구성 전 1회).</summary>
    internal static void SetFrameworkInit(double ms)
    {
        lock (Gate)
        {
            _frameworkInitMs = ms;
        }
    }

    /// <summary>모듈 1건의 구성 시간을 더한다. 순번은 Begin 뒤 1부터 매기며 실패(ok=false)도 포함한다.</summary>
    internal static void Add(string id, double configureMs, bool ok)
    {
        lock (Gate)
        {
            Entries.Add((Entries.Count + 1, id ?? string.Empty, configureMs, ok));
        }
    }

    /// <summary>Build 전체 시간을 기록하고 Recorded=true 로 만든다.</summary>
    internal static void Complete(double buildMs)
    {
        lock (Gate)
        {
            _buildMs = buildMs;
            _recorded = true;
#if PD_DIAGNOSTICS
            _stagesOpen = false; // Build 뒤(실행 중 등록)의 Mark 는 기록하지 않는다
#endif
        }
    }

    /// <summary>마지막 Build 기록의 사본을 돌려준다. Build 전이면 Recorded=false, BuildMs=null 이다.</summary>
    internal static (bool Recorded, double? BuildMs, IReadOnlyList<(int Order, string Id, double ConfigureMs, bool Ok)> Modules) Snapshot()
    {
        lock (Gate)
        {
            return (_recorded, _buildMs, Entries.ToArray());
        }
    }
}
