// 설정 페이지 등록 옵션 객체 — 새 입력은 기본값 있는 속성 추가로만 넓힌다(UADR-0009, D4)
using System;
using Avalonia.Controls;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// <see cref="IUiSettingsRegistry.AddPage(string, Action{UiSettingsPageOptions})"/> 의 구성 대리자가 채우는 설정 페이지 옵션이다.
/// </summary>
/// <remarks>
/// <para>기본값은 문자열·대리자가 null, <see cref="Order"/> 가 <see cref="DefaultOrder"/>(1000)이다.
/// 대리자가 끝난 시점의 값을 레지스트리가 <see cref="UiSettingsPageDefinition"/> 로 복사해 두므로, 등록 뒤에 이 객체를 고쳐도 등록된 페이지는 바뀌지 않는다.</para>
/// <para>확장 규칙(UADR-0009): 새 기능은 기본값이 있는 속성을 추가하는 방식으로만 연다. 기존 속성의 의미·기본값은 바꾸지 않는다.</para>
/// </remarks>
public sealed class UiSettingsPageOptions
{
    /// <summary>등록 페이지의 기본 정렬 순서(1000). 내장 5범주는 100·200·300·400·500 이라 기본값이면 내장 범주 뒤에 붙는다.</summary>
    public const int DefaultOrder = 1000;

    /// <summary>기본값으로 옵션을 만든다.</summary>
    public UiSettingsPageOptions()
    {
    }

    /// <summary>범주 제목 문구 키. 기본값 null. 있으면 <see cref="Title"/> 보다 먼저 쓴다.</summary>
    public string? TitleKey { get; set; }

    /// <summary>범주 제목. 기본값 null. 문구 키가 없을 때 그대로 표시한다. 둘 다 없으면 페이지 ID 를 표시한다.</summary>
    public string? Title { get; set; }

    /// <summary>범주 목록 정렬 순서. 기본값 <see cref="DefaultOrder"/>. 작을수록 위에 오고, 같으면 내장 범주·등록 순서를 따른다.</summary>
    public int Order { get; set; } = DefaultOrder;

    /// <summary>페이지 내용을 만드는 함수. 기본값 null. 설정 창을 열 때마다 불러 새 내용을 만든다.</summary>
    /// <remarks><see cref="IUiSettingsRegistry.AddPage{TPage}(string, Action{UiSettingsPageOptions})"/> 는 구성 대리자를 부르기 전에
    /// 이 값을 <c>new TPage()</c> 로 채워 두며, 대리자가 다시 바꾸면 바꾼 값을 쓴다.</remarks>
    public Func<UiSettingsPageContext, Control>? CreateContent { get; set; }

    /// <summary>범주 되돌리기 동작. 기본값 null. 있으면 설정 창에서 이 범주를 되돌릴 수 있고, 없으면 되돌리기 대상이 아니다.</summary>
    public Action? Reset { get; set; }
}
