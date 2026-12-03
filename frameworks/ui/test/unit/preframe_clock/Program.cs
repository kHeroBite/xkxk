// 첫 프레임 전 지역 시각 공급자(UTODO-0097) 자기시험 — 공급자 없음·있음·예외·범위 밖에서 data·shell PreFrameClock 의 값·Kind·Offset 이 DateTime.Now 와 같은지 본다
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Reflection;
using System.Text;
using DataClock = xkxk.frameworks.ui.data.Logging.PreFrameClock;
using ShellClock = xkxk.frameworks.ui.shell.Framework.PreFrameClock;

namespace xkxk.frameworks.ui.test.unit.preframe_clock;

/// <summary>
/// 사용: dotnet run -c Release
/// 사례
///   none        공급자 없음 → DateTime.Now·DateTimeOffset.Now 와 같은 값(Kind=Local, Offset 같음)
///   real        공급자 = 실제 지역 오프셋 → 같은 값·Kind·Offset, UTC 순간 같음
///   forced      공급자 = 지역과 다른 오프셋(+90분) → 그 오프셋이 실제로 쓰임(공급자 경로 확인)
///   throws      공급자가 예외 → 폴백(none 과 같음)
///   invalid     NaN·무한대·소수 분·±14시간 초과 → 폴백
///   cleared     공급자를 건 뒤 null 로 지움 → 폴백
/// rc 0 = 전부 PASS, 1 = 그 밖.
/// </summary>
internal static class Program
{
    private static readonly TimeSpan Tolerance = TimeSpan.FromSeconds(2);
    private static readonly List<string> Failures = new();
    private static int _checks;

    private static int Main()
    {
        Console.OutputEncoding = Encoding.UTF8;
        DataClock.TestForce = true; // 데스크톱 .NET 에서도 공급자 경로를 시험한다(D-135 — 제품은 브라우저에서만 켜짐)
        ShellClock.TestForce = true;
        var key = DataClock.Key;
        Check("key.same", key == ShellClock.Key, $"data={DataClock.Key} shell={ShellClock.Key}");

        AppContext.SetData(key, null);
        ExpectFallback("none");

        var localMinutes = DateTimeOffset.Now.Offset.TotalMinutes;
        AppContext.SetData(key, (Func<double>)(() => localMinutes));
        ExpectSameAsNow("real");

        var forced = localMinutes + 90 <= 14 * 60 ? localMinutes + 90 : localMinutes - 90;
        AppContext.SetData(key, (Func<double>)(() => forced));
        ExpectForced("forced", TimeSpan.FromMinutes(forced));

        AppContext.SetData(key, (Func<double>)(() => throw new InvalidOperationException("JS 실패 흉내")));
        ExpectFallback("throws");

        foreach (var bad in new[] { double.NaN, double.PositiveInfinity, 30.5, 14 * 60 + 1, -(14 * 60 + 1) })
        {
            AppContext.SetData(key, (Func<double>)(() => bad));
            ExpectFallback("invalid(" + bad.ToString(System.Globalization.CultureInfo.InvariantCulture) + ")");
        }

        AppContext.SetData(key, (Func<double>)(() => localMinutes));
        AppContext.SetData(key, null);
        ExpectFallback("cleared");

        CheckFormatSame(key, localMinutes);
        CheckFastFormat();
        CheckNoTimeZoneInit(key, localMinutes);

        Console.WriteLine($"checks={_checks} failures={Failures.Count}");
        foreach (var f in Failures)
        {
            Console.WriteLine("FAIL " + f);
        }

        Console.WriteLine(Failures.Count == 0 ? "PASS" : "FAIL");
        return Failures.Count == 0 ? 0 : 1;
    }

    /// <summary>폴백: DateTime.Now·DateTimeOffset.Now 와 같다.</summary>
    private static void ExpectFallback(string name) => ExpectSameAsNow(name);

    private static void ExpectSameAsNow(string name)
    {
        var now = DateTime.Now;
        var nowOffset = DateTimeOffset.Now;
        var d = DataClock.LocalNow();
        var s = ShellClock.LocalNow();
        var o = DataClock.LocalNowOffset();
        Check(name + ".data.kind", d.Kind == DateTimeKind.Local, d.Kind.ToString());
        Check(name + ".shell.kind", s.Kind == DateTimeKind.Local, s.Kind.ToString());
        Check(name + ".data.value", Near(d, now), $"{d:O} vs {now:O}");
        Check(name + ".shell.value", Near(s, now), $"{s:O} vs {now:O}");
        Check(name + ".offset.same", o.Offset == nowOffset.Offset, $"{o.Offset} vs {nowOffset.Offset}");
        Check(name + ".offset.utc", Near(o.UtcDateTime, nowOffset.UtcDateTime), $"{o.UtcDateTime:O} vs {nowOffset.UtcDateTime:O}");
        Check(name + ".offset.local", Near(o.DateTime, now), $"{o.DateTime:O} vs {now:O}");
    }

    /// <summary>공급자 경로: 주어진 오프셋으로 UTC 에서 만든 값이다.</summary>
    private static void ExpectForced(string name, TimeSpan offset)
    {
        var utc = DateTime.UtcNow;
        var d = DataClock.LocalNow();
        var s = ShellClock.LocalNow();
        var o = DataClock.LocalNowOffset();
        var expected = utc + offset;
        Check(name + ".data.kind", d.Kind == DateTimeKind.Local, d.Kind.ToString());
        Check(name + ".shell.kind", s.Kind == DateTimeKind.Local, s.Kind.ToString());
        Check(name + ".data.value", Near(DateTime.SpecifyKind(d, DateTimeKind.Unspecified), expected), $"{d:O} vs {expected:O}");
        Check(name + ".shell.value", Near(DateTime.SpecifyKind(s, DateTimeKind.Unspecified), expected), $"{s:O} vs {expected:O}");
        Check(name + ".offset.value", o.Offset == offset, $"{o.Offset} vs {offset}");
        Check(name + ".offset.utc", Near(o.UtcDateTime, utc), $"{o.UtcDateTime:O} vs {utc:O}");
    }

    /// <summary>
    /// D-133: Format 은 공급자 유무와 무관하게 현재 문화권 ToString 과 같은 글자다. 내장 4개 문화권은 불변 문화권 글자와도 같아야 한다(그래야 첫 프레임 전 불변 포맷이 뜻을 바꾸지 않는다).
    /// 4개 밖 문화권(fi-FI — 시간 구분자 '.')은 공급자가 있어도 문화권 포맷을 쓴다.
    /// </summary>
    private static void CheckFormatSame(string key, double localMinutes)
    {
        var saved = CultureInfo.CurrentCulture;
        var samples = new[] { new DateTime(2026, 12, 2, 0, 0, 0, 5, DateTimeKind.Local), new DateTime(2026, 1, 9, 9, 7, 3, 120, DateTimeKind.Local), new DateTime(2026, 7, 31, 23, 59, 59, 999, DateTimeKind.Local) };
        var formats = new[] { "yyyy-MM-dd HH:mm:ss.fff", "HH:mm:ss", "HH:mm" }; // HH:mm = 알림 TimeText(D-134)
        try
        {
            foreach (var name in new[] { "ko-KR", "en-US", "zh-CN", "ja-JP", "fi-FI" })
            {
                CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo(name);
                foreach (var withProvider in new[] { false, true })
                {
                    AppContext.SetData(key, withProvider ? (Func<double>)(() => localMinutes) : null);
                    foreach (var f in formats)
                    {
                        foreach (var t in samples)
                        {
                            var expected = t.ToString(f, CultureInfo.CurrentCulture);
                            var got = ShellClock.Format(t, f);
                            Check($"format.{name}.{(withProvider ? "provider" : "none")}.{f}", got == expected, $"{got} vs {expected}");
                            if (ShellClock.IsColonGregorian(name))
                            {
                                var inv = t.ToString(f, CultureInfo.InvariantCulture);
                                Check($"format.invariant_same.{name}.{f}", inv == expected, $"{inv} vs {expected}");
                            }
                        }
                    }
                }
            }
        }
        finally
        {
            CultureInfo.CurrentCulture = saved;
            AppContext.SetData(key, null);
        }
    }

    /// <summary>
    /// UTODO-0101 안 X: 내부 포맷터 3형식이 불변 문화권 ToString 과 글자가 같은지 경계 시각(자정·0 채움·999ms·틱 절사·연도 1·9999·월말·윤일)과
    /// 고정 씨앗 난수 시각 2000개로 본다. 3형식 밖 형식은 null 이어야 한다(호출자가 ToString 으로 간다).
    /// </summary>
    private static void CheckFastFormat()
    {
        var formats = new[] { "yyyy-MM-dd HH:mm:ss.fff", "HH:mm:ss", "HH:mm" };
        var samples = new List<DateTime>
        {
            new(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Local),
            new(2026, 12, 31, 23, 59, 59, 999, DateTimeKind.Local),
            new DateTime(2026, 12, 31, 23, 59, 59, 999, DateTimeKind.Local).AddTicks(9999),
            new(2024, 2, 29, 9, 5, 7, 8, DateTimeKind.Local),
            new(2026, 3, 4, 10, 20, 30, 40, DateTimeKind.Unspecified),
            new(2026, 3, 4, 10, 20, 30, 400, DateTimeKind.Utc),
            new(1, 1, 1, 0, 0, 0, 0, DateTimeKind.Local),
            new(999, 9, 9, 9, 9, 9, 9, DateTimeKind.Local),
            DateTime.MaxValue,
            DateTime.MinValue,
        };
        var rnd = new Random(20261203);
        for (var i = 0; i < 2000; i++)
        {
            samples.Add(new DateTime(rnd.NextInt64(DateTime.MinValue.Ticks, DateTime.MaxValue.Ticks), DateTimeKind.Local));
        }

        foreach (var f in formats)
        {
            var bad = 0;
            string? first = null;
            foreach (var t in samples)
            {
                var expected = t.ToString(f, CultureInfo.InvariantCulture);
                var got = ShellClock.FastFormat(t, f);
                if (got != expected)
                {
                    bad++;
                    first ??= $"{got} vs {expected} ticks={t.Ticks}";
                }
            }

            Check($"fastformat.{f}", bad == 0, $"불일치 {bad}/{samples.Count} 첫 사례 {first}");
        }

        foreach (var other in new[] { "yyyy-MM-dd", "HH:mm:ss.fff", "O", "hh:mm tt", "" })
        {
            Check($"fastformat.other.{other}", ShellClock.FastFormat(samples[0], other) is null, "3형식 밖인데 null 이 아님");
        }
    }

    /// <summary>
    /// 공급자 경로가 TimeZoneInfo.Local 을 만들지 않는지: 캐시를 비운 뒤 공급자 경로만 부르고 TimeZoneInfo 내부 캐시(_localTimeZone)가 비어 있는지 본다.
    /// 양성 대조로 DateTime.Now 뒤에는 차 있어야 한다(검사기가 살아 있음). 내부 필드를 못 찾으면 SKIP 으로 적고 실패로 센다(근거 없는 PASS 금지).
    /// 이 블록 안에서는 Kind=Local 값의 "O" 포맷처럼 시간대를 부르는 문자열을 만들지 않는다.
    /// </summary>
    private static void CheckNoTimeZoneInit(string key, double localMinutes)
    {
        var cacheField = typeof(TimeZoneInfo).GetField("s_cachedData", BindingFlags.NonPublic | BindingFlags.Static);
        object? LocalCache()
        {
            var cache = cacheField?.GetValue(null);
            return cache?.GetType().GetField("_localTimeZone", BindingFlags.NonPublic | BindingFlags.Instance)?.GetValue(cache);
        }

        if (cacheField is null || cacheField.GetValue(null)?.GetType().GetField("_localTimeZone", BindingFlags.NonPublic | BindingFlags.Instance) is null)
        {
            Check("tz.probe.available", false, "SKIP — TimeZoneInfo 내부 캐시 필드를 찾지 못함");
            return;
        }

        var saved = CultureInfo.CurrentCulture;
        try
        {
            CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo("ko-KR");
            AppContext.SetData(key, (Func<double>)(() => localMinutes));
            TimeZoneInfo.ClearCachedData();
            var d = DataClock.LocalNow();
            var o = DataClock.LocalNowOffset();
            var s = ShellClock.LocalNow();
            var line = ShellClock.Format(s, "yyyy-MM-dd HH:mm:ss.fff") + ShellClock.Format(d, "HH:mm:ss");
            Check("tz.not_initialized.provider_path", LocalCache() is null, "공급자 경로가 TimeZoneInfo.Local 을 만들었다 line=" + line + " offset=" + o.Offset);
            _ = DateTime.Now;
            Check("tz.initialized.positive_control", LocalCache() is not null, "DateTime.Now 뒤에도 캐시가 비어 있음 — 검사기 무효");
        }
        finally
        {
            CultureInfo.CurrentCulture = saved;
            AppContext.SetData(key, null);
        }
    }

    private static bool Near(DateTime a, DateTime b) => (a.Ticks > b.Ticks ? a.Ticks - b.Ticks : b.Ticks - a.Ticks) <= Tolerance.Ticks;

    private static void Check(string name, bool ok, string detail)
    {
        _checks++;
        if (!ok)
        {
            Failures.Add($"{name}: {detail}");
        }
    }
}
