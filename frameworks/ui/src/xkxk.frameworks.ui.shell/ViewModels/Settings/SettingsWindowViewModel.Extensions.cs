// 설정 창 범주 합성 — 내장 5범주와 레지스트리 등록 페이지를 실효 순서로 엮고 숨긴 범주를 뺀다(D4-a ④⑥)
using System;
using System.Collections.Generic;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.shell.ViewModels.Settings;

public sealed partial class SettingsWindowViewModel
{
    /// <summary>이 창이 만든 확장 항목(숨긴 확장은 만들지 않는다). Dispose 대상이다.</summary>
    private readonly List<SettingsCategoryItem> _extensions = new();

    /// <summary>내장 범주 열거 값의 키(<see cref="ShellSettingsIds"/>). 확장 공통 값은 빈 문자열이다.</summary>
    internal static string BuiltInKey(SettingsCategoryId id) => id switch
    {
        SettingsCategoryId.Appearance => ShellSettingsIds.Appearance,
        SettingsCategoryId.Window => ShellSettingsIds.Window,
        SettingsCategoryId.Language => ShellSettingsIds.Language,
        SettingsCategoryId.Layout => ShellSettingsIds.Layout,
        SettingsCategoryId.System => ShellSettingsIds.System,
        _ => "",
    };

    /// <summary>
    /// 레지스트리 <see cref="IUiSettingsRegistry.CategoryIds"/> 순서대로 항목을 고른다. 내장은 미리 만든 항목을, 등록 페이지는 새 확장 항목을 쓴다.
    /// 숨긴 범주는 목록에서 빠진다(내장 페이지는 만들어 두고 Dispose 만 한다). 등록·숨김이 0 이면 내장 5개 그대로다.
    /// </summary>
    private IReadOnlyList<SettingsCategoryItem> ComposeCategories(MainViewModel main, IReadOnlyList<SettingsCategoryItem> builtIns)
    {
        var app = XkxkUi.Current;
        var registry = app.SettingsPages;
        var result = new List<SettingsCategoryItem>();
        foreach (var key in registry.CategoryIds)
        {
            var builtIn = FindBuiltIn(builtIns, key);
            if (builtIn is not null)
            {
                result.Add(builtIn);
                continue;
            }

            if (!registry.TryGet(key, out var definition))
            {
                continue; // 순서 조회와 정의 조회 사이에 제거된 페이지
            }

            var page = new ExtensionSettingsPageViewModel(main, definition, new UiSettingsPageContext(definition.Id, app));
            var item = new SettingsCategoryItem(definition.Id, definition.TitleKey, definition.Title, page, definition.CanReset);
            _extensions.Add(item);
            result.Add(item);
        }

        return result;
    }

    private static SettingsCategoryItem? FindBuiltIn(IReadOnlyList<SettingsCategoryItem> builtIns, string key)
    {
        foreach (var item in builtIns)
        {
            if (string.Equals(item.Key, key, StringComparison.Ordinal))
            {
                return item;
            }
        }

        return null;
    }
}
