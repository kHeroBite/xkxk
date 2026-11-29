// 등록된 설정 페이지 1건의 읽기 전용 정의 — 프레임워크만 만든다(D4, UADR-0009 원칙 1·5)
using System;
using Avalonia.Controls;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// <see cref="IUiSettingsRegistry"/> 에 등록된 설정 페이지 1건의 정의다. 등록 시점 옵션의 사본이며 바뀌지 않는다.
/// </summary>
/// <remarks>
/// 공개 생성자가 없다. 프레임워크(레지스트리)만 만든다.
/// 확장 규칙: 새 정보는 읽기 전용 속성 추가로만 넓힌다. 기존 속성의 의미는 바꾸지 않는다.
/// </remarks>
public sealed class UiSettingsPageDefinition
{
    /// <summary>등록 옵션 값으로 정의를 만든다(레지스트리 전용).</summary>
    /// <param name="id">페이지 ID. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <param name="owner">등록 주체(앱이면 <see cref="UiRegistryOwners.App"/>, 모듈이면 모듈 ID). null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <param name="titleKey">제목 문구 키. 없으면 null.</param>
    /// <param name="title">제목(문구 키가 없을 때 표시). 없으면 null.</param>
    /// <param name="order">표시 순서.</param>
    /// <param name="createContent">페이지 내용 생성 함수. 없으면 null.</param>
    /// <param name="reset">범주 되돌리기 동작. 없으면 null.</param>
    internal UiSettingsPageDefinition(string id, string owner, string? titleKey, string? title, int order, Func<UiSettingsPageContext, Control>? createContent, Action? reset)
    {
        ArgumentNullException.ThrowIfNull(id);
        ArgumentNullException.ThrowIfNull(owner);
        Id = id;
        Owner = owner;
        TitleKey = titleKey;
        Title = title;
        Order = order;
        CreateContent = createContent;
        Reset = reset;
    }

    /// <summary>페이지 ID(대소문자 구분). 설정 창 범주 목록의 항목 키가 된다.</summary>
    public string Id { get; }

    /// <summary>등록 주체. 앱 수준 등록은 <see cref="UiRegistryOwners.App"/>("app"), 모듈 구성에서 등록하면 그 모듈 ID 다.</summary>
    public string Owner { get; }

    /// <summary>제목 문구 키. 없으면 null.</summary>
    public string? TitleKey { get; }

    /// <summary>제목(문구 키가 없을 때 그대로 표시). 없으면 null.</summary>
    public string? Title { get; }

    /// <summary>표시 순서. 작을수록 앞이다. 내장 범주는 100·200·300·400·500 이다.</summary>
    public int Order { get; }

    /// <summary>페이지 내용 생성 함수(<see cref="UiSettingsPageOptions.CreateContent"/>). 없으면 null.</summary>
    public Func<UiSettingsPageContext, Control>? CreateContent { get; }

    /// <summary>범주 되돌리기 동작(<see cref="UiSettingsPageOptions.Reset"/>). 없으면 null.</summary>
    public Action? Reset { get; }

    /// <summary><see cref="Reset"/> 이 있어 범주 되돌리기를 할 수 있으면 true.</summary>
    public bool CanReset => Reset is not null;
}
