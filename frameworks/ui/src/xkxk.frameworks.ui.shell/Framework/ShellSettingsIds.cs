// 셸 내장 설정 범주 ID 상수 5개 — 값은 바꾸지 않고 추가만 한다(D4, UADR-0009 원칙 5)
using System;
using System.Collections.Generic;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// 설정 창의 셸 내장 범주 ID 다. <see cref="IUiSettingsRegistry"/> 의 숨김·순서 조회에 쓴다.
/// </summary>
/// <remarks>
/// 모든 값은 프레임워크 예약 접두어 <see cref="UiRegistryOwners.ReservedPrefix"/>("xkxk.")로 시작한다.
/// 소비자는 이 ID 로 내장 범주를 숨길 수 있지만, 예약 접두어로 시작하는 새 페이지 ID 를 만들 수는 없다(XKUI0801).
/// 확장 규칙: 새 내장 범주는 상수를 추가하고 <see cref="All"/> 의 끝에 덧붙인다. 기존 상수의 이름·값·순서는 바꾸지 않는다.
/// </remarks>
public static class ShellSettingsIds
{
    /// <summary>모양(테마·글꼴) 범주.</summary>
    public const string Appearance = "xkxk.settings.appearance";

    /// <summary>창 범주.</summary>
    public const string Window = "xkxk.settings.window";

    /// <summary>언어 범주.</summary>
    public const string Language = "xkxk.settings.language";

    /// <summary>레이아웃 범주.</summary>
    public const string Layout = "xkxk.settings.layout";

    /// <summary>시스템 범주.</summary>
    public const string System = "xkxk.settings.system";

    private static readonly IReadOnlyList<string> AllIds = Array.AsReadOnly(new[]
    {
        Appearance,
        Window,
        Language,
        Layout,
        System,
    });

    /// <summary>내장 범주 ID 전체(지금 5개). 순서는 설정 창의 기본 표시 순서와 같다. 읽기 전용이다.</summary>
    /// <remarks>뒤 판에서 끝에 항목이 더해질 수 있다. 개수를 고정값으로 가정하지 않는다.</remarks>
    public static IReadOnlyList<string> All => AllIds;
}
