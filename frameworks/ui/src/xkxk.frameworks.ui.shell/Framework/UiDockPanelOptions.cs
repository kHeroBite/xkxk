// 독 패널 등록 옵션 객체 — 제목·아이콘·기본 위치·내용 생성, 새 입력은 기본값 있는 속성 추가로만 넓힌다(D5, UADR-0009)
using System;
using Avalonia.Controls;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// <see cref="IUiDockRegistry.AddPanel(string, Action{UiDockPanelOptions})"/> 의 구성 대리자가 채우는 독 패널 옵션이다.
/// </summary>
/// <remarks>
/// <para>기본값은 문자열·대리자가 null, <see cref="Side"/> 가 <see cref="UiDockSide.Left"/> 다.
/// 대리자가 끝난 시점의 값을 레지스트리가 정의(<see cref="UiDockPanelDefinition"/>)로 복사해 두므로,
/// 등록 뒤에 이 객체를 고쳐도 등록된 패널은 바뀌지 않는다.</para>
/// <para>확장 규칙(UADR-0009): 새 기능은 기본값이 있는 속성을 추가하는 방식으로만 연다. 기존 속성의 의미·기본값은 바꾸지 않는다.</para>
/// </remarks>
public sealed class UiDockPanelOptions
{
    private UiDockSide _side = UiDockSide.Left;

    /// <summary>기본값으로 옵션을 만든다.</summary>
    public UiDockPanelOptions()
    {
    }

    /// <summary>탭 제목 문구 키. 기본값 null. 있으면 <see cref="Title"/> 보다 먼저 쓰고 언어를 바꾸면 제목도 다시 채운다.</summary>
    public string? TitleKey { get; set; }

    /// <summary>탭 제목. 기본값 null. 문구 키가 없을 때 그대로(고정) 표시한다. 둘 다 없으면 패널 ID 를 표시한다.</summary>
    public string? Title { get; set; }

    /// <summary>아이콘 키(<see cref="IUiIconRegistry"/> 의 키). 기본값 null.</summary>
    public string? Icon { get; set; }

    /// <summary>
    /// 패널을 넣을 기본 위치. 기본값 <see cref="UiDockSide.Left"/>.
    /// 그 위치의 기존 패널 영역(Left=탐색기·Bottom=로그·Right=알림·Top=추가 영역) 탭 끝에 들어간다.
    /// </summary>
    /// <exception cref="ArgumentOutOfRangeException">정의되지 않은 <see cref="UiDockSide"/> 값을 넣을 때.</exception>
    public UiDockSide Side
    {
        get => _side;
        set
        {
            if (!UiDockSides.IsDefined(value))
            {
                throw new ArgumentOutOfRangeException(nameof(value), value, null);
            }

            _side = value;
        }
    }

    /// <summary>
    /// 패널 내용을 만드는 대리자. 기본값 null(빈 패널).
    /// 대리자가 예외를 던지면 빈 패널로 대신 표시하고 XKUI0903 을 남기며 기동을 계속한다.
    /// </summary>
    public Func<UiDockPanelContext, Control>? CreateContent { get; set; }
}
