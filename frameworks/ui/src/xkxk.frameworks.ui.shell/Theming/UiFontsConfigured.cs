// 소비 제품이 구성한 글꼴·기본 글자 크기를 Build 때 적용하는 내부 도우미(a12, UADR-0019)
using System;
using System.Collections.Generic;
using System.Linq;
using Avalonia.Media;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.shell.Theming;

/// <summary>
/// <see cref="UiFontOptions"/> 를 적용한다. 글꼴은 FontNames 앞단 합성과 FontResolver 감싸기로, 크기는 사용자 저장값이 없을 때의 기본값으로 쓰인다.
/// </summary>
/// <remarks>
/// 기본(글꼴 0, 크기 지정 없음)이면 아무것도 바꾸지 않는다. 다시 적용해도 리졸버는 한 번만 감싼다(중복 래핑 금지).
/// </remarks>
internal static class UiFontsConfigured
{
    private static readonly object s_gate = new();
    private static Dictionary<string, string> s_families = new(StringComparer.Ordinal);
    private static Func<string, FontFamily>? s_host;
    private static Func<string, FontFamily>? s_wrapper;

    /// <summary>구성한 셸 기본 크기(범위 안으로 맞춘 값). 지정 없으면 null.</summary>
    internal static double? ShellSize { get; private set; }

    /// <summary>구성한 문서 기본 크기(범위 안으로 맞춘 값). 지정 없으면 null.</summary>
    internal static double? DocumentSize { get; private set; }

    /// <summary>저장본에서 사용자가 정한 문서 기본 크기. 새 형식은 *User 값, 옛 저장본은 내장 기본값과 다를 때만 그 값으로 이행한다.</summary>
    internal static double? UserDocument(UiSettingsDto dto) => dto.FontSizeUserTracked
        ? dto.DocumentFontSizeUser
        : dto.DocumentDefaultFontSize != UiSettings.DefaultFontSize ? dto.DocumentDefaultFontSize : null;

    /// <summary>저장본에서 사용자가 정한 셸 기본 크기(문서와 같은 규칙).</summary>
    internal static double? UserShell(UiSettingsDto dto) => dto.FontSizeUserTracked
        ? dto.ShellFontSizeUser
        : dto.ShellFontSize is { } s && s != UiSettings.DefaultFontSize ? s : null;

    /// <summary>구성한 글꼴 이름(등록 순서, 앞단 합성용).</summary>
    internal static IReadOnlyList<string> Names { get; private set; } = Array.Empty<string>();

    /// <summary>옵션을 적용한다. options 가 null 이면 구성 없음으로 되돌린다.</summary>
    internal static void Apply(UiFontOptions? options, UiDiagnostics? sink)
    {
        var next = new Dictionary<string, string>(StringComparer.Ordinal);
        var order = new List<string>();
        foreach (var pair in options?.Families ?? Array.Empty<KeyValuePair<string, string>>())
        {
            if (string.IsNullOrWhiteSpace(pair.Key))
            {
                sink?.Report(new UiDiagnostic(UiDiagnosticIds.FontFamilyInvalid, UiDiagnosticSeverity.Error, "글꼴 이름이 비어 있어 등록하지 않는다.")); // i18n-ok 개발자 진단
                continue;
            }

            if (next.ContainsKey(pair.Key))
            {
                sink?.Report(new UiDiagnostic(UiDiagnosticIds.FontFamilyInvalid, UiDiagnosticSeverity.Warning, $"글꼴 '{pair.Key}' 가 중복돼 뒤에 준 소스를 쓴다.")); // i18n-ok 개발자 진단
            }
            else
            {
                order.Add(pair.Key);
            }

            next[pair.Key] = pair.Value;
        }

        ShellSize = Clamp(options?.ShellSize, "shell", sink);
        DocumentSize = Clamp(options?.DocumentSize, "document", sink);
        Names = order;
        lock (s_gate)
        {
            s_families = next;
            Wrap();
        }
    }

    private static double? Clamp(double? size, string what, UiDiagnostics? sink)
    {
        if (size is not { } v)
        {
            return null;
        }

        if (double.IsFinite(v) && v >= UiFontOptions.MinSize && v <= UiFontOptions.MaxSize)
        {
            return v;
        }

        var fixedValue = double.IsFinite(v) ? Math.Clamp(v, UiFontOptions.MinSize, UiFontOptions.MaxSize) : UiSettings.DefaultFontSize;
        sink?.Report(new UiDiagnostic(UiDiagnosticIds.FontSizeOutOfRange, UiDiagnosticSeverity.Warning, $"{what} 글자 크기 {v} 가 허용 범위 밖이라 {fixedValue} 로 맞춘다.")); // i18n-ok 개발자 진단
        return fixedValue;
    }

    /// <summary>호스트 리졸버 뒤에 한 번만 감싼다. 이미 감싼 상태면 사본만 갱신된 사전을 쓴다.</summary>
    private static void Wrap()
    {
        if (ReferenceEquals(UiSettings.FontResolver, s_wrapper) && s_wrapper is not null)
        {
            return;
        }

        if (s_families.Count == 0)
        {
            return;
        }

        s_host = UiSettings.FontResolver;
        s_wrapper = name =>
        {
            Dictionary<string, string> map;
            lock (s_gate)
            {
                map = s_families;
            }

            return map.TryGetValue(name, out var source) && source.Length > 0
                ? new FontFamily($"{source}#{name}")
                : s_host!(name);
        };
        UiSettings.FontResolver = s_wrapper;
    }
}
