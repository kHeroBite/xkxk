// 설정 페이지 내용 생성 문맥 — 내용 생성 대리자에 넘기는 읽기 전용 값(D4, UADR-0009 원칙 1)
using System;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// <see cref="UiSettingsPageOptions.CreateContent"/> 대리자가 받는 내용 생성 문맥이다.
/// </summary>
/// <remarks>
/// 공개 생성자가 없다. 프레임워크가 설정 창을 열어 페이지 내용을 만들 때마다 만든다.
/// 확장 규칙: 새 정보는 읽기 전용 속성 추가로만 넓힌다.
/// </remarks>
public sealed class UiSettingsPageContext
{
    /// <summary>내용 생성 문맥을 만든다(프레임워크 전용).</summary>
    /// <param name="pageId">페이지 ID. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <param name="app">앱 컨텍스트. 없으면 null.</param>
    internal UiSettingsPageContext(string pageId, IUiAppContext? app)
    {
        ArgumentNullException.ThrowIfNull(pageId);
        PageId = pageId;
        App = app;
    }

    /// <summary>페이지 ID(<see cref="UiSettingsPageDefinition.Id"/>).</summary>
    public string PageId { get; }

    /// <summary>앱 컨텍스트. 앱 컨텍스트 없이 설정 창을 연 경우에는 null 이다.</summary>
    public IUiAppContext? App { get; }
}
