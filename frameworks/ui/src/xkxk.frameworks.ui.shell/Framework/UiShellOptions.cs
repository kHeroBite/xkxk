// 셸 옵션 객체 — 확장은 기본값 있는 속성 추가로만 한다(UADR-0009, B13)
namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// <c>XkxkUiBuilder.ConfigureShell</c> 의 구성 대리자가 채우는 셸 옵션이다.
/// </summary>
/// <remarks>
/// 확장 규칙(UADR-0009): 새 셸 옵션은 기본값이 있는 속성을 추가하는 방식으로만 연다. 기존 속성의 의미·기본값은 바꾸지 않는다.
/// </remarks>
public sealed class UiShellOptions
{
    /// <summary>기본값으로 옵션을 만든다.</summary>
    public UiShellOptions()
    {
    }

    /// <summary>셸 기능 켬·끔. 기본값은 전부 켬이다.</summary>
    public UiShellFeatures Features { get; } = new UiShellFeatures();
}
