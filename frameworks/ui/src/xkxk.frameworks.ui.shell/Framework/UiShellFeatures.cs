// 셸 기능 켬·끔 집합 — 기본 전부 켬, 체이닝 Enable/Disable, 정의 밖 값 거부(B13)
using System;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// <see cref="ShellFeature"/> 별 켬·끔 상태이다. 기본값은 전부 켬이다.
/// </summary>
/// <remarks>
/// <see cref="UiShellOptions.Features"/> 로 얻어 구성한다. Build 시점에 고정 사본이 만들어져 이후 바꿔도 실행 중 앱에는 영향이 없다.
/// </remarks>
public sealed class UiShellFeatures
{
    private const int MaxDefined = (int)ShellFeature.AutoSave;

    private bool[] _enabled;

    /// <summary>모든 기능을 켠 상태로 만든다.</summary>
    public UiShellFeatures()
    {
        _enabled = new bool[MaxDefined + 1];
        Array.Fill(_enabled, true);
    }

    /// <summary>기능을 켠다.</summary>
    /// <param name="feature">대상 기능.</param>
    /// <returns>체이닝용 자기 자신.</returns>
    /// <exception cref="ArgumentOutOfRangeException">정의 밖 값일 때.</exception>
    public UiShellFeatures Enable(ShellFeature feature)
    {
        Check(feature);
        _enabled[(int)feature] = true;
        return this;
    }

    /// <summary>기능을 끈다. 실효만 끄고 사용자 설정 저장값은 바꾸지 않는다.</summary>
    /// <param name="feature">대상 기능.</param>
    /// <returns>체이닝용 자기 자신.</returns>
    /// <exception cref="ArgumentOutOfRangeException">정의 밖 값일 때.</exception>
    public UiShellFeatures Disable(ShellFeature feature)
    {
        Check(feature);
        _enabled[(int)feature] = false;
        return this;
    }

    /// <summary>기능이 켜져 있는지 돌려준다.</summary>
    /// <param name="feature">대상 기능.</param>
    /// <returns>켜져 있으면 true. 정의 밖 값이면 false.</returns>
    public bool IsEnabled(ShellFeature feature)
    {
        var index = (int)feature;
        return index >= 0 && index <= MaxDefined && _enabled[index];
    }

    /// <summary>현재 상태의 고정 사본을 만든다(Build 시점 스냅숏).</summary>
    internal UiShellFeatures Clone()
    {
        var copy = new UiShellFeatures();
        Array.Copy(_enabled, copy._enabled, _enabled.Length);
        return copy;
    }

    private static void Check(ShellFeature feature)
    {
        var index = (int)feature;
        if (index < 0 || index > MaxDefined)
        {
            throw new ArgumentOutOfRangeException(nameof(feature), feature, "정의되지 않은 셸 기능 값이다.");
        }
    }
}
