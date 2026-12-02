// 첫 프레임 전 지역 시각 공급자(UTODO-0097) — 호스트가 넘긴 지역 오프셋으로 시간대 DB 를 건드리지 않고 지역 시각을 만든다(data 층, BCL 만 참조)
using System;

namespace xkxk.frameworks.ui.data.Logging;

/// <summary>
/// 지역 시각 조회. 호스트가 <see cref="AppContext"/> 데이터 <see cref="Key"/> 에 지역 오프셋 공급자(<c>Func&lt;double&gt;</c>, UTC 대비 분)를 걸어 두면
/// <c>DateTime.UtcNow + 오프셋</c> 으로 값을 만들어 .NET 시간대 초기화(WASM 첫 <c>DateTime.Now</c> 약 24ms)를 피한다.
/// 공급자가 없거나 실패하면(분 단위 아님·±14시간 초과·예외) 지금과 같은 <c>DateTimeOffset.Now</c>·<c>DateTime.Now</c> 다.
/// 웹 호스트만 첫 프레임 전에 걸고 첫 프레임 직후 지운다. 데스크톱·Android 는 걸지 않아 동작이 같다.
/// 같은 키를 읽는 셸 쪽 사본은 <c>xkxk.frameworks.ui.shell.Framework.PreFrameClock</c> 이다(InternalsVisibleTo 0 유지).
/// </summary>
internal static class PreFrameClock
{
    /// <summary>공급자 키. 셸 사본·웹 호스트의 상수와 같은 문자열이어야 한다.</summary>
    internal const string Key = "xkxk.ui.preframe.localOffsetMinutes";

    /// <summary>시험 전용: 브라우저가 아닌 곳에서도 공급자 키를 읽게 한다(단위 시험이 원본을 Compile Link 로 넣어 켠다). 제품은 늘 false 다(D-135).</summary>
    internal static bool TestForce { get; set; }

    /// <summary><see cref="DateTimeOffset.Now"/> 와 같은 값(같은 UTC 순간·Offset).</summary>
    internal static DateTimeOffset LocalNowOffset() =>
        TryOffset(out var utc, out var offset) ? new DateTimeOffset(utc.Ticks + offset.Ticks, offset) : DateTimeOffset.Now;

    /// <summary><see cref="DateTime.Now"/> 와 같은 값(지역 틱, Kind=Local).</summary>
    internal static DateTime LocalNow() =>
        TryOffset(out var utc, out var offset) ? new DateTime(utc.Ticks + offset.Ticks, DateTimeKind.Local) : DateTime.Now;

    private static bool TryOffset(out DateTime utc, out TimeSpan offset)
    {
        utc = default;
        offset = default;
        if (!OperatingSystem.IsBrowser() && !TestForce)
        {
            return false; // 공급자는 웹 호스트만 건다 — 데스크톱·Android 는 키 조회 없이 기존 경로(D-135)
        }

        try
        {
            if (AppContext.GetData(Key) is not Func<double> provider)
            {
                return false;
            }

            var minutes = provider();
            if (double.IsNaN(minutes) || double.IsInfinity(minutes) || minutes != Math.Floor(minutes) || Math.Abs(minutes) > 14 * 60)
            {
                return false; // DateTimeOffset 이 받는 범위(분 단위·±14시간) 밖은 쓰지 않는다
            }

            offset = TimeSpan.FromMinutes(minutes);
            utc = DateTime.UtcNow;
            return true;
        }
        catch (Exception)
        {
            return false; // 공급자 예외(JS 실패 등)는 지금과 같은 경로로 폴백
        }
    }
}
