// 첫 프레임 전 지역 시각 공급자의 셸 사본(UTODO-0097) — data 층 PreFrameClock 과 같은 키를 읽는다(BCL 만 참조, InternalsVisibleTo 없이)
using System;
using System.Globalization;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// 지역 시각 조회. 웹 호스트가 첫 프레임 전에 <see cref="AppContext"/> 데이터 <see cref="Key"/> 에 지역 오프셋 공급자(<c>Func&lt;double&gt;</c>, UTC 대비 분)를 걸면
/// <c>DateTime.UtcNow + 오프셋</c> 으로 만들어 .NET 시간대 초기화를 피한다. 공급자가 없거나 실패하면 <see cref="DateTime.Now"/> 다.
/// 규칙은 <c>xkxk.frameworks.ui.data.Logging.PreFrameClock</c> 과 같다(두 곳을 함께 고친다).
/// </summary>
internal static class PreFrameClock
{
    /// <summary>공급자 키. data 사본·웹 호스트의 상수와 같은 문자열이어야 한다.</summary>
    internal const string Key = "xkxk.ui.preframe.localOffsetMinutes";

    /// <summary>시험 전용: 브라우저가 아닌 곳에서도 공급자 키를 읽게 한다(단위 시험이 원본을 Compile Link 로 넣어 켠다). 제품은 늘 false 다(D-135).</summary>
    internal static bool TestForce { get; set; }

    /// <summary>공급자를 볼 플랫폼인가. 공급자는 웹 호스트만 건다 — 데스크톱·Android 는 키 조회 없이 기존 경로(D-135).</summary>
    private static bool Enabled => OperatingSystem.IsBrowser() || TestForce;

    /// <summary><see cref="DateTime.Now"/> 와 같은 값(지역 틱, Kind=Local).</summary>
    internal static DateTime LocalNow()
    {
        if (!Enabled)
        {
            return DateTime.Now;
        }

        try
        {
            if (AppContext.GetData(Key) is Func<double> provider)
            {
                var minutes = provider();
                if (!double.IsNaN(minutes) && !double.IsInfinity(minutes) && minutes == Math.Floor(minutes) && Math.Abs(minutes) <= 14 * 60)
                {
                    return new DateTime(DateTime.UtcNow.Ticks + TimeSpan.FromMinutes(minutes).Ticks, DateTimeKind.Local);
                }
            }
        }
        catch (Exception)
        {
            // 공급자 예외(JS 실패 등)는 아래 기본 경로로 폴백
        }

        return DateTime.Now;
    }

    /// <summary>
    /// <c>value.ToString(format, CultureInfo.CurrentCulture)</c> 와 같은 글자. 첫 프레임 전(공급자 있음)이고 현재 문화권이 별별UI 내장 4개
    /// (ko-KR·en-US·zh-CN·ja-JP — 그레고리력·시간 구분자 ':')이면 불변 문화권으로 포맷해, 문화권 날짜 형식 정보(DateTimeFormatInfo, ICU 자료) 첫 적재를
    /// 첫 프레임 뒤로 미룬다(D-133). 숫자 지정자(yyyy·MM·dd·HH·mm·ss·fff)와 ':' 만 쓰는 형식 전용이다 — 이름·AM/PM·z/K 지정자는 쓰지 않는다.
    /// </summary>
    internal static string Format(DateTime value, string format)
    {
        var culture = CultureInfo.CurrentCulture;
        return Enabled && AppContext.GetData(Key) is Func<double> && IsColonGregorian(culture.Name)
            ? value.ToString(format, CultureInfo.InvariantCulture)
            : value.ToString(format, culture);
    }

    /// <summary>날짜·시각 숫자 형식이 불변 문화권과 같은 글자가 되는 문화권(기본 달력 그레고리력, 시간 구분자 ':'). 단위 시험이 같음을 확인한다.</summary>
    internal static bool IsColonGregorian(string cultureName) => cultureName is "ko-KR" or "en-US" or "zh-CN" or "ja-JP";
}
