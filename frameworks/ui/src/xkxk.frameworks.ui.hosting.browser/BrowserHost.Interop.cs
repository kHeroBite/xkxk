// 브라우저 호스트의 JS 상호운용 — 미디어 쿼리·기기 정보·렌더러 판정·임베드 글꼴 경로·앱 빌더 기본 구성
using System.Runtime.InteropServices.JavaScript;
using Avalonia;
using Avalonia.Media;

namespace xkxk.frameworks.ui.hosting.browser;

public static partial class BrowserHost
{
    /// <summary>UI 설정 localStorage 키(테마·글자·언어·시스템 메뉴 설정).</summary>
    private const string SettingsKey = "pd-poc-settings";

    /// <summary>시험 강제 인자(on|off, 값 생략 시 on). 사용자 OS 설정은 바꾸지 않는다.</summary>
    private const string ReducedMotionArg = "--reduced-motion";

    [JSImport("globalThis.location.reload")]
    private static partial void Reload();

    [JSImport("globalThis.matchMedia")]
    private static partial JSObject MatchMedia(string query);

    /// <summary>주 포인터가 거친 포인터(터치)인지 — CSS 미디어 기능 pointer: coarse(MDN). 질의 실패·matches 가 불리언이 아니면(undefined 등) null.</summary>
    private static bool? IsCoarsePointer()
    {
        try
        {
            using var mql = MatchMedia("(pointer: coarse)");
            return mql is not null && mql.GetTypeOfProperty("matches") == "boolean" ? mql.GetPropertyAsBoolean("matches") : null;
        }
        catch (JSException)
        {
            return null;
        }
    }

    /// <summary>미디어 쿼리 결과(matches). 질의 실패·불리언이 아니면 null.</summary>
    private static bool? QueryMatches(string query)
    {
        try
        {
            using var mql = MatchMedia(query);
            return mql is not null && mql.GetTypeOfProperty("matches") == "boolean" ? mql.GetPropertyAsBoolean("matches") : null;
        }
        catch (JSException)
        {
            return null;
        }
    }

    /// <summary>
    /// 브라우저가 알려 주는 기기 정보를 DeviceTraits 로 모은다. 근거 MDN pointer·any-pointer·hover 미디어 쿼리
    /// (https://developer.mozilla.org/docs/Web/CSS/@media/any-pointer). 모르는 값은 null 로 둔다.
    /// </summary>
    private static xkxk.frameworks.ui.shell.Platform.DeviceTraits CollectTraits(bool? primaryCoarse)
    {
        // HasTouch: 기존 판정(주 포인터 coarse)이 참이면 터치. 아니면 any-pointer: coarse, 마지막 보조로 maxTouchPoints.
        bool? hasTouch = primaryCoarse;
        if (hasTouch != true)
        {
            var anyCoarse = QueryMatches("(any-pointer: coarse)");
            var touchPoints = ReadDouble(JSHost.GlobalThis.GetPropertyAsJSObject("navigator"), "maxTouchPoints");
            hasTouch = anyCoarse == true || touchPoints > 0 ? true : (primaryCoarse ?? anyCoarse ?? (touchPoints is null ? null : false));
        }

        double? smallest = null;
        try
        {
            using var screen = JSHost.GlobalThis.GetPropertyAsJSObject("screen");
            var w = ReadDouble(screen, "width");
            var h = ReadDouble(screen, "height");
            if (w is > 0 && h is > 0)
            {
                smallest = Math.Min(w.Value, h.Value); // CSS px 로 dp 근사(Android smallestScreenWidthDp 와 같은 단위 관례)
            }
        }
        catch (JSException)
        {
        }

        var inner = ReadDouble(JSHost.GlobalThis, "innerWidth");
        return new xkxk.frameworks.ui.shell.Platform.DeviceTraits(
            xkxk.frameworks.ui.shell.Platform.PlatformKind.Browser,
            HasTouch: hasTouch,
            PrecisePointer: QueryMatches("(any-pointer: fine)"),
            HoverCapable: QueryMatches("(hover: hover)"),
            SmallestWidthDp: smallest,
            WindowWidthDp: inner is > 0 ? inner : null);
    }

    /// <summary>JS 객체의 숫자 속성. 없거나 숫자가 아니면 null.</summary>
    private static double? ReadDouble(JSObject? obj, string name)
    {
        try
        {
            return obj is not null && obj.GetTypeOfProperty(name) == "number" ? obj.GetPropertyAsDouble(name) : null;
        }
        catch (JSException)
        {
            return null;
        }
    }

    /// <summary>CSS 미디어 기능 prefers-reduced-motion: reduce 가 참인지(MDN https://developer.mozilla.org/docs/Web/CSS/@media/prefers-reduced-motion). 질의 실패면 false.</summary>
    private static bool IsReducedMotion()
    {
        try
        {
            using var mql = MatchMedia("(prefers-reduced-motion: reduce)");
            return mql is not null && mql.GetTypeOfProperty("matches") == "boolean" && mql.GetPropertyAsBoolean("matches");
        }
        catch (JSException)
        {
            return false;
        }
    }

    /// <summary>main.js __pdRenderer: 캔버스가 쓰는 컨텍스트 "webgl2"|"webgl1"|"2d"|"none".</summary>
    [JSImport("globalThis.__pdRenderer")]
    private static partial string GetRenderer();

    /// <summary>첫 프레임 전 지역 시각 공급자 키(UTODO-0097). data·shell 의 PreFrameClock.Key 와 같은 문자열이어야 한다.</summary>
    private const string PreFrameClockKey = "xkxk.ui.preframe.localOffsetMinutes";

    /// <summary>host_bridge.js __pdLocalOffsetMinutes: 지금 순간의 지역 오프셋(UTC 대비 분, 동쪽 +). 호출마다 다시 계산해 일광절약 전환도 따른다.</summary>
    [JSImport("globalThis.__pdLocalOffsetMinutes")]
    private static partial double LocalOffsetMinutes();

    /// <summary>
    /// 첫 프레임 전 지역 시각 공급자를 건다(UTODO-0097). 그동안 Loc.Warn·알림 seed·셸 로그·PdLog 가 .NET 시간대 초기화(WASM 약 24ms) 없이 같은 지역 시각을 만든다.
    /// JS 함수가 없거나(다른 진입 페이지) 시험 호출이 실패하면 걸지 않는다 — 지금과 같은 DateTime.Now 경로다.
    /// </summary>
    private static void InstallPreFrameClock()
    {
        try
        {
            _ = LocalOffsetMinutes();
            AppContext.SetData(PreFrameClockKey, (Func<double>)LocalOffsetMinutes);
        }
        catch (JSException)
        {
            // 공급자 없음 — 기본 경로
        }
    }

    /// <summary>첫 프레임 뒤: 공급자를 지워 이후는 원래 DateTime.Now 로 돌리고, 문화권 날짜 형식 적재(D-133)·시간대 초기화(D-132)를 Background 우선순위로 1회 미리 한다.</summary>
    internal static void ReleasePreFrameClock()
    {
        if (AppContext.GetData(PreFrameClockKey) is not Func<double> provider)
        {
            return;
        }

        AppContext.SetData(PreFrameClockKey, null);
        Avalonia.Threading.Dispatcher.UIThread.Post(() => WarmTimeZone(provider), Avalonia.Threading.DispatcherPriority.Background);
    }

    private static void WarmTimeZone(Func<double> provider)
    {
#if PD_DIAGNOSTICS
        // D-133 진단: ① 문화권 날짜 형식(DTFI·ICU) 첫 적재 ② 시간대 첫 초기화 ③ 시간대만 다시 만든 비용(문화권 적재 뒤 순수 시간대 비용)을 따로 잰다
        StartupTiming.TryMark("tz-warm-start");
        var start = System.Diagnostics.Stopwatch.GetTimestamp();
        _ = System.Globalization.CultureInfo.CurrentCulture.DateTimeFormat.TimeSeparator;
        var dtfiMs = System.Diagnostics.Stopwatch.GetElapsedTime(start).TotalMilliseconds;
        start = System.Diagnostics.Stopwatch.GetTimestamp();
        var now = DateTimeOffset.Now; // 첫 실제 시간대 초기화 — 첫 프레임 뒤로 옮겨졌는지 진단판에서 비용을 남긴다
        var ms = System.Diagnostics.Stopwatch.GetElapsedTime(start).TotalMilliseconds;
        StartupTiming.TryMark("tz-warm-end");
        TimeZoneInfo.ClearCachedData();
        start = System.Diagnostics.Stopwatch.GetTimestamp();
        _ = TimeZoneInfo.Local.BaseUtcOffset;
        var reinitMs = System.Diagnostics.Stopwatch.GetElapsedTime(start).TotalMilliseconds;
        double js;
        try { js = provider(); }
        catch (JSException) { js = double.NaN; }
        var net = now.Offset.TotalMinutes;
        Console.WriteLine(FormattableString.Invariant($"[host] tz.warm ms={ms:F2} dtfi.ms={dtfiMs:F2} tz.reinit.ms={reinitMs:F2} offset.provider={js} offset.net={net} match={js == net}"));
        if (js != net)
        {
            xkxk.frameworks.ui.shell.Localization.Loc.Warn(FormattableString.Invariant($"첫 프레임 전 지역 시각 공급자 오프셋 불일치 provider={js} net={net}(분) — 첫 프레임 전 시각이 .NET 지역 시각과 다를 수 있다"));
        }
#else
        _ = provider;
        _ = System.Globalization.CultureInfo.CurrentCulture.DateTimeFormat.TimeSeparator; // 첫 프레임 전에 미룬 문화권 날짜 형식 적재(D-133)
        _ = DateTime.Now; // 첫 실제 시간대 초기화를 첫 프레임 뒤 한가한 때로 옮긴다
#endif
    }

    // 임베드 한글 폰트(NotoSansKR-Regular-subset.ttf, 패밀리명 "Noto Sans KR"). 기본은 글꼴 전용 어셈블리 xkxk.frameworks.ui.fonts(-p:PdFontAssembly=false 면 실행 어셈블리 xkxk.frameworks.ui.browser, B11-3 에서 이름 전환)
#if PD_FONT_ASSEMBLY
    private const string KoreanFont = "avares://xkxk.frameworks.ui.fonts/Assets/Fonts#Noto Sans KR";
#else
    private const string KoreanFont = "avares://xkxk.frameworks.ui.browser/Assets/Fonts#Noto Sans KR";
#endif

    private static AppBuilder BuildAvaloniaApp() =>
        AppBuilder.Configure<xkxk.frameworks.ui.views.PdApp>()
            .With(new FontManagerOptions
            {
                DefaultFamilyName = KoreanFont,
                FontFallbacks = [new FontFallback { FontFamily = new FontFamily(KoreanFont) }],
            });
}
