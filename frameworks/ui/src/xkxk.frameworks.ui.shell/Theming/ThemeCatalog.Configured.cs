// 소비 제품이 구성한 테마 토큰(a12 ConfigureTheme)을 보관하고 적용 때마다 덮어쓰게 하는 ThemeCatalog 부분 클래스
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using Avalonia.Controls;
using Avalonia.Markup.Xaml.Styling;
using Avalonia.Media;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.shell.Theming;

public sealed partial class ThemeCatalog
{
    private static Dictionary<string, Color> s_configured = new(StringComparer.Ordinal); // 색 토큰(브러시로 적용)
    private static Dictionary<string, object> s_configuredObjects = new(StringComparer.Ordinal); // 색이 아닌 토큰(숫자·문자열·사전 객체)

    // 사전 URI 는 Avalonia 자산 로더가 있어야 읽힌다. Build 는 호스트가 AppBuilder 를 준비하기 전에 불리므로(BrowserHost·DesktopHost),
    // 앱이 없으면 구성을 보관했다가 첫 사용(ThemeApplier 적용) 때 읽는다. 구성이 없거나 사전 URI 가 없으면 즉시 확정한다(기본 동작 불변).
    private static (List<string?> Sources, List<KeyValuePair<string, string>> Tokens, UiDiagnostics? Sink)? s_pending;

    /// <summary>구성된 색 토큰(키 → 색). 구성이 없으면 비어 있다. ThemeApplier 가 적용 끝에 읽어 브러시로 덮어쓴다.</summary>
    internal static IReadOnlyDictionary<string, Color> ConfiguredTokens
    {
        get
        {
            ResolvePending();
            return s_configured;
        }
    }

    /// <summary>색이든 아니든 구성된 키인가.</summary>
    internal static bool IsConfiguredKey(string key)
    {
        ResolvePending();
        return s_configured.ContainsKey(key) || s_configuredObjects.ContainsKey(key);
    }

    /// <summary>색이 아닌 구성 토큰을 리소스에 넣는다(같은 값이면 알림을 내지 않도록 건너뜀). ThemeApplier 가 적용 끝에 부른다.</summary>
    internal static void ApplyConfiguredObjects(IResourceDictionary res)
    {
        ResolvePending();
        foreach (var (key, value) in s_configuredObjects)
        {
            if (!res.TryGetValue(key, out var old) || !Equals(old, value))
            {
                res[key] = value;
            }
        }
    }

    /// <summary>
    /// 구성 토큰을 저장하고 지금 적용 중인 테마에 다시 입힌다. 순서는 TokenSources(등록 순) → 직접 키이며 같은 키는 뒤가 이긴다(XKUI0602).
    /// Build 를 다시 불러도 직전 구성은 먼저 지워 중복이 없다. 빈 키는 XKUI0601(등록 안 함). 못 읽는 사전 URI 는 XKUI0601 코드에 메시지로 구분해 알리고 계속한다.
    /// </summary>
    internal static void ApplyConfigured(UiThemeOptions? options, UiDiagnostics? sink)
    {
        var previous = s_configured.Keys.Concat(s_configuredObjects.Keys).ToList();
        s_pending = null;
        var sources = new List<string?>(options?.TokenSources ?? Array.Empty<string>()); // 사본(이후 옵션 변경과 분리)
        var tokens = new List<KeyValuePair<string, string>>(options?.Tokens ?? Array.Empty<KeyValuePair<string, string>>());
        if (sources.Count > 0 && Avalonia.Application.Current is null)
        {
            // 앱 준비 전(자산 로더 없음): 구성을 보관만 한다. 첫 ThemeApplier 적용이 ResolvePending 으로 읽는다.
            s_configured = new Dictionary<string, Color>(StringComparer.Ordinal);
            s_configuredObjects = new Dictionary<string, object>(StringComparer.Ordinal);
            s_pending = (sources, tokens, sink);
            return;
        }

        Resolve(sources, tokens, sink);
        ThemeApplier.ReapplyConfigured(previous);
    }

    // 보관한 구성을 앱이 준비된 뒤 한 번 확정한다(앱이 아직 없으면 다음 사용 때 다시 시도).
    private static void ResolvePending()
    {
        if (s_pending is not { } p || Avalonia.Application.Current is null)
        {
            return;
        }

        s_pending = null;
        Resolve(p.Sources, p.Tokens, p.Sink);
    }

    private static void Resolve(List<string?> sources, List<KeyValuePair<string, string>> tokens, UiDiagnostics? sink)
    {
        var merged = new Dictionary<string, object>(StringComparer.Ordinal);
        foreach (var uri in sources)
        {
            LoadSource(uri, merged, sink);
        }

        foreach (var pair in tokens)
        {
            Put(merged, pair.Key, ParseDirect(pair.Value), sink);
        }

        var colors = new Dictionary<string, Color>(StringComparer.Ordinal);
        var objects = new Dictionary<string, object>(StringComparer.Ordinal);
        foreach (var (key, value) in merged)
        {
            if (value is Color c) { colors[key] = c; }
            else { objects[key] = value; }
        }

        s_configured = colors;
        s_configuredObjects = objects;
    }

    private static void Put(Dictionary<string, object> merged, string? key, object value, UiDiagnostics? sink)
    {
        if (string.IsNullOrWhiteSpace(key))
        {
            sink?.Report(new UiDiagnostic(UiDiagnosticIds.ThemeTokenKeyEmpty, UiDiagnosticSeverity.Error, "테마 토큰 키가 비어 있어 등록하지 않는다.")); // i18n-ok 개발자 진단
            return;
        }

        if (merged.ContainsKey(key))
        {
            sink?.Report(new UiDiagnostic(UiDiagnosticIds.ThemeTokenDuplicate, UiDiagnosticSeverity.Warning, $"테마 토큰 '{key}' 가 중복돼 뒤에 준 값을 쓴다.")); // i18n-ok 개발자 진단
        }

        merged[key] = value;
    }

    // 직접 값: 색 → Color, 숫자(불변 문화권) → double, 그 밖은 문자열 그대로
    private static object ParseDirect(string value)
    {
        if (Color.TryParse(value, out var color)) { return color; }
        if (double.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out var number)) { return number; }
        return value;
    }

    // AOT 억제(a15): 토큰 사전 URI 는 실행 중에만 알 수 있어 ResourceInclude(RUC) 외 수단이 없다. 실패해도 아래 catch 가 진단만 남긴다.
    [System.Diagnostics.CodeAnalysis.UnconditionalSuppressMessage("Trimming", "IL2026", Justification = "avares:// 로 컴파일된 사전은 그 어셈블리의 CompiledAvaloniaXaml.!XamlLoader 로 로드된다. 웹 Release(TrimMode=full)에서 소비자가 그 로더를 DynamicDependency 로 보존하면 토큰이 적용됨을 실측(B13 AC-202, 시험대). 보존하지 않거나 비컴파일 URI 면 로드 실패를 진단(XKUI0601)으로 남기고 기동은 계속(a15 한계)")] // i18n-ok 트리밍 억제 근거(개발자용)
    private static void LoadSource(string? uri, Dictionary<string, object> merged, UiDiagnostics? sink)
    {
        try
        {
            if (string.IsNullOrWhiteSpace(uri))
            {
                throw new ArgumentException("URI 가 비어 있다."); // i18n-ok 개발자 진단
            }

            var include = new ResourceInclude((Uri?)null) { Source = new Uri(uri) };
            if (include.Loaded is not IDictionary<object, object?> dictionary)
            {
                throw new InvalidOperationException("리소스 사전이 아니다."); // i18n-ok 개발자 진단
            }

            foreach (var pair in dictionary)
            {
                if (pair.Key is string key && pair.Value is { } value)
                {
                    Put(merged, key, value is ISolidColorBrush brush ? brush.Color : value, sink);
                }
            }
        }
        catch (Exception e)
        {
            // 못 읽어도 기동을 막지 않는다. 전용 ID 가 없어 XKUI0601 코드에 메시지로 '사전 URI' 임을 구분한다.
            sink?.Report(new UiDiagnostic(UiDiagnosticIds.ThemeTokenKeyEmpty, UiDiagnosticSeverity.Error, $"토큰 사전 URI '{uri}' 를 읽지 못해 건너뛴다: {e.Message}")); // i18n-ok 개발자 진단
        }
    }
}
