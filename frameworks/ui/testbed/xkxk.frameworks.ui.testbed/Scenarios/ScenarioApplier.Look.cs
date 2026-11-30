// 시나리오의 문구(언어·사전 추가·덮어쓰기)·테마·글꼴을 공개 API 로 적용하고 되돌리기를 쌓는 적용기 짝 파일(B15 D5)
using System;
using System.Collections.Generic;
using xkxk.frameworks.ui.shell.Framework;
using xkxk.frameworks.ui.shell.Theming;

namespace xkxk.frameworks.ui.testbed.Scenarios;

/// <summary>적용기의 문구·테마·글꼴 부분이다. 호출 순서는 <see cref="Apply"/> 가 정한다.</summary>
public static partial class ScenarioApplier
{
    /// <summary>
    /// 문구를 적용한다. 순서는 language → add → override 다(바꾼 언어가 override 되돌림 판단의 현재 언어가 된다).
    /// </summary>
    /// <remarks>
    /// <para>add 는 공개 제거 수단이 없어 되돌리지 않는다(a14 한계 — 키가 남을 뿐 화면 영향 없음).</para>
    /// <para>override 는 그 언어가 지금 언어이고 키가 이미 있을 때만 적용 전 값으로 되돌리고, 아니면 undoUnavailable 에 남긴다.</para>
    /// </remarks>
    private static void ApplyStrings(ScenarioStrings strings, ScenarioApplyResult result)
    {
        var app = XkxkUi.Current;
        var language0 = strings.Language?.Trim();
        if (!string.IsNullOrEmpty(language0))
        {
            Guard(result, "strings", "language", () => ApplyLanguage(app, language0, result));
        }

        foreach (var (language, entries) in strings.Add ?? new Dictionary<string, Dictionary<string, string>>())
        {
            Guard(result, "strings", "add:" + language, () =>
            {
                if (entries is null || entries.Count == 0)
                {
                    result.AddError("strings", "add:" + language, "empty dictionary");
                    return;
                }

                app.LocalizationRegistry.AddDictionary(language, entries);
                result.Count("strings");
            });
        }

        foreach (var (language, entries) in strings.Override ?? new Dictionary<string, Dictionary<string, string>>())
        {
            if (entries is null)
            {
                continue;
            }

            foreach (var (key, value) in entries)
            {
                Guard(result, "strings", "override:" + language + ":" + key, () => ApplyOverride(app, language, key, value, result));
            }
        }
    }

    /// <summary>현재 언어를 바꾼다. 사전이 없어 다른 언어로 떨어지면 오류로 남긴다(바뀐 값은 되돌리기에 쌓는다).</summary>
    private static void ApplyLanguage(IUiAppContext app, string language, ScenarioApplyResult result)
    {
        var loc = app.Localization;
        var previous = loc.Language;
        app.Settings.Language = language;
        var now = loc.Language;
        if (!string.Equals(previous, now, StringComparison.OrdinalIgnoreCase))
        {
            ScenarioUndo.Push("strings", "language", () => app.Settings.Language = previous);
        }

        if (string.Equals(now, language, StringComparison.OrdinalIgnoreCase))
        {
            result.Count("strings");
        }
        else
        {
            result.AddError("strings", "language", "language not available: " + language + " (now " + now + ")");
        }
    }

    /// <summary>문구 하나를 덮어쓴다. 지금 언어의 기존 키면 적용 전 값으로 되돌리기를 쌓는다.</summary>
    private static void ApplyOverride(IUiAppContext app, string language, string key, string? value, ScenarioApplyResult result)
    {
        if (string.IsNullOrWhiteSpace(key) || value is null)
        {
            result.AddError("strings", "override:" + language + ":" + key, "missing key or value");
            return;
        }

        var loc = app.Localization;
        var isCurrent = string.Equals(language, loc.Language, StringComparison.OrdinalIgnoreCase);
        string? previous = isCurrent && loc.HasKey(key) ? loc.Get(key) : null;
        app.LocalizationRegistry.Override(language, key, value);
        if (previous is not null)
        {
            ScenarioUndo.Push("strings", "override:" + key, () => app.LocalizationRegistry.Override(language, key, previous));
        }
        else
        {
            result.UndoUnavailable.Add("strings.override:" + language + ":" + key);
        }

        result.Count("strings");
    }

    /// <summary>테마를 고른다(ThemeCatalog.Select). 없는 테마는 오류다. 되돌리면 적용 전 테마 ID·모드로 돌아간다.</summary>
    private static void ApplyTheme(ScenarioTheme theme, ScenarioApplyResult result)
    {
        var id = theme.ThemeId?.Trim();
        if (string.IsNullOrEmpty(id))
        {
            result.AddError("theme", null, "missing themeId");
            return;
        }

        var app = XkxkUi.Current;
        if (app.Themes.Find(id) is null)
        {
            result.AddError("theme", id, "theme not found: " + id);
            return;
        }

        var settings = app.Settings;
        var previousId = settings.ThemeId;
        var previousMode = settings.Theme;
        if (!app.Themes.Select(id))
        {
            result.AddError("theme", id, "themes.select returned false");
            return;
        }

        ScenarioUndo.Push("theme", id, () =>
        {
            settings.ThemeId = previousId;
            settings.Theme = previousMode;
            settings.Apply();
        });
        result.Count("theme");
    }

    /// <summary>문서 글꼴 이름·기본 크기를 바꾼다(UiSettings). 바꾼 값마다 적용 전 값으로 되돌리기를 쌓는다.</summary>
    private static void ApplyFonts(ScenarioFonts fonts, ScenarioApplyResult result)
    {
        var settings = XkxkUi.Current.Settings;
        var fontName = fonts.FontName?.Trim();
        if (!string.IsNullOrEmpty(fontName))
        {
            Guard(result, "fonts", "fontName", () =>
            {
                var previous = settings.FontName;
                settings.FontName = fontName;
                ScenarioUndo.Push("fonts", "fontName", () => settings.FontName = previous);
                result.Count("fonts");
            });
        }

        if (fonts.BaseFontSize is { } size)
        {
            Guard(result, "fonts", "baseFontSize", () =>
            {
                if (double.IsNaN(size) || double.IsInfinity(size) || size <= 0)
                {
                    result.AddError("fonts", "baseFontSize", "invalid size: " + size);
                    return;
                }

                var previous = settings.BaseFontSize;
                settings.BaseFontSize = size;
                ScenarioUndo.Push("fonts", "baseFontSize", () => settings.BaseFontSize = previous);
                result.Count("fonts");
            });
        }
    }

    /// <summary>항목 하나를 예외 보호 아래 실행한다. 예외는 그 항목의 오류로 남기고 다음 항목을 계속한다.</summary>
    private static void Guard(ScenarioApplyResult result, string section, string id, Action action)
    {
        try
        {
            action();
        }
        catch (Exception ex)
        {
            result.AddError(section, id, ex.Message);
        }
    }
}
