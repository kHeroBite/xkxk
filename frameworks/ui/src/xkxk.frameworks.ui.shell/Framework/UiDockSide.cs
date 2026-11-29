// 확장 독 패널의 기본 위치 — 값은 끝에만 추가한다(UADR-0009 원칙 4, B14 D5)
namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// 확장 독 패널을 넣을 기존 패널 영역이다. <see cref="UiDockPanelOptions.Side"/> 에 넣는다.
/// </summary>
/// <remarks>
/// <para>패널은 해당 영역의 탭 끝에 붙는다. 새 패널 영역을 만들지 않는다.</para>
/// <para>확장 규칙: 새 값은 끝에만 더하고 기존 값의 번호·의미는 바꾸지 않는다. 정의 밖 값은 <see cref="System.ArgumentOutOfRangeException"/> 이다.</para>
/// </remarks>
public enum UiDockSide
{
    /// <summary>왼쪽 패널 영역(탐색기 영역). 기본값이다.</summary>
    Left = 0,

    /// <summary>아래쪽 패널 영역(로그 영역).</summary>
    Bottom = 1,

    /// <summary>오른쪽 패널 영역(알림 영역).</summary>
    Right = 2,

    /// <summary>위쪽 패널 영역(추가 영역).</summary>
    Top = 3,
}

/// <summary><see cref="UiDockSide"/> 값 검사 도우미(프레임워크 전용).</summary>
internal static class UiDockSides
{
    /// <summary>정의된 값이면 true 다.</summary>
    /// <param name="side">검사할 값.</param>
    internal static bool IsDefined(UiDockSide side) => side is >= UiDockSide.Left and <= UiDockSide.Top;
}
