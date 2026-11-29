// 등록(확장) 설정 페이지 뷰모델 — 소비 제품이 만든 내용 컨트롤을 들고 범주 되돌리기를 등록 동작에 맡긴다(D4)
using System;
using Avalonia.Controls;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.shell.ViewModels.Settings;

/// <summary>
/// <see cref="IUiSettingsRegistry"/> 로 등록한 설정 페이지 1건. views 의 SettingsView 가 이 형식을 ContentControl 로 <see cref="Content"/> 를 보인다.
/// </summary>
public sealed class ExtensionSettingsPageViewModel : SettingsPageViewModel
{
    private readonly Action? _reset;

    internal ExtensionSettingsPageViewModel(MainViewModel main, UiSettingsPageDefinition definition, UiSettingsPageContext context)
        : base(main)
    {
        ArgumentNullException.ThrowIfNull(definition);
        PageId = definition.Id;
        _reset = definition.Reset;
        Content = definition.CreateContent?.Invoke(context); // 창을 열 때마다 새로 만든다
    }

    /// <summary>등록 페이지 ID.</summary>
    public string PageId { get; }

    /// <summary>페이지 내용. 등록 시 내용 생성 함수가 없었으면 null.</summary>
    public Control? Content { get; }

    /// <summary>등록한 되돌리기 동작을 부른다. 없으면 아무것도 하지 않는다(항목 CanReset 도 false).</summary>
    public override void ResetToDefaults() => _reset?.Invoke();
}
