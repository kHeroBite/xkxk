// 등록된 확장 독 패널 1건의 읽기 전용 정의 — 프레임워크만 만든다(UADR-0009 원칙 1·5, B14 D5)
using System;
using Avalonia.Controls;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// <see cref="IUiDockRegistry"/> 에 등록된 확장 독 패널 1건의 정의다. 등록 시점 옵션의 사본이며 바뀌지 않는다.
/// </summary>
/// <remarks>
/// 공개 생성자가 없다. 프레임워크(레지스트리)만 만든다.
/// 확장 규칙: 새 정보는 읽기 전용 속성 추가로만 넓힌다. 기존 속성의 의미는 바꾸지 않는다.
/// </remarks>
public sealed class UiDockPanelDefinition
{
    /// <summary>등록 옵션으로 정의를 만든다(레지스트리 전용).</summary>
    /// <param name="id">패널 ID. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <param name="owner">등록 주체(<see cref="UiRegistryOwners"/> 상수 또는 모듈 ID). null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <param name="options">구성 대리자가 채운 옵션. null 이면 <see cref="ArgumentNullException"/>.</param>
    internal UiDockPanelDefinition(string id, string owner, UiDockPanelOptions options)
    {
        ArgumentNullException.ThrowIfNull(id);
        ArgumentNullException.ThrowIfNull(owner);
        ArgumentNullException.ThrowIfNull(options);
        Id = id;
        Owner = owner;
        TitleKey = options.TitleKey;
        Title = options.Title;
        Icon = options.Icon;
        Side = options.Side;
        CreateContent = options.CreateContent;
    }

    /// <summary>패널 ID(대소문자 구분). 독 도구 ID 로도 쓰여 레이아웃 저장본에 남는다.</summary>
    public string Id { get; }

    /// <summary>제목 문구 키. 있으면 언어 전환 때 제목이 다시 채워진다. 없으면 null.</summary>
    public string? TitleKey { get; }

    /// <summary>제목(문구 키가 없을 때 그대로 표시). 없으면 null.</summary>
    public string? Title { get; }

    /// <summary>아이콘 키(<see cref="IUiIconRegistry"/> 의 키). 없으면 null.</summary>
    public string? Icon { get; }

    /// <summary>패널을 넣을 기존 패널 영역. 기본값 <see cref="UiDockSide.Left"/>.</summary>
    public UiDockSide Side { get; }

    /// <summary>패널 내용 생성 함수(<see cref="UiDockPanelOptions.CreateContent"/>). 없으면 null(빈 패널).</summary>
    /// <remarks>예외가 나면 빈 패널을 두고 XKUI0903 오류를 남긴다(기동 계속).</remarks>
    public Func<UiDockPanelContext, Control>? CreateContent { get; }

    /// <summary>등록 주체. 모듈이 등록하면 모듈 ID, 실행 중 앱이 등록하면 <see cref="UiRegistryOwners.App"/>.</summary>
    public string Owner { get; }
}
