// 독 패널 내용 생성 문맥 — 내용 생성 대리자에 넘기는 읽기 전용 값(UADR-0009 원칙 1, B14 D5)
using System;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// <see cref="UiDockPanelOptions.CreateContent"/> 대리자가 받는 내용 생성 문맥이다.
/// </summary>
/// <remarks>
/// 공개 생성자가 없다. 프레임워크가 패널 내용을 만들 때마다 만든다.
/// 확장 규칙: 새 정보는 읽기 전용 속성 추가로만 넓힌다.
/// </remarks>
public sealed class UiDockPanelContext
{
    /// <summary>내용 생성 문맥을 만든다(프레임워크 전용).</summary>
    /// <param name="panelId">패널 ID. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <param name="side">패널이 들어간 영역.</param>
    internal UiDockPanelContext(string panelId, UiDockSide side)
    {
        ArgumentNullException.ThrowIfNull(panelId);
        PanelId = panelId;
        Side = side;
    }

    /// <summary>패널 ID(<see cref="UiDockPanelDefinition.Id"/>).</summary>
    public string PanelId { get; }

    /// <summary>패널이 들어간 영역(<see cref="UiDockPanelDefinition.Side"/>).</summary>
    public UiDockSide Side { get; }
}
