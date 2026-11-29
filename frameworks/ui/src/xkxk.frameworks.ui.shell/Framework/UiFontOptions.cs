// 글꼴 구성 옵션 — XkxkUiBuilder.ConfigureFonts 의 대리자가 채운다(a12, UADR-0019)
using System.Collections.Generic;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>소비 제품이 글꼴 가족을 더하고 셸·문서 기본 글자 크기를 정하는 글꼴 구성 옵션.</summary>
/// <remarks>
/// <para>기본은 글꼴 추가 0, 크기 지정 없음이며 그대로면 Build 는 지금과 똑같이 동작한다(기본값 불변).</para>
/// <para>이 형식은 입력을 있는 그대로 모아 둔다. 빈 이름·중복(XKUI0603)과 범위 밖 크기(XKUI0604)는 Build 가 판정하고 보고한다.</para>
/// <para>크기는 사용자 저장값이 없을 때만 기본값으로 쓰인다.</para>
/// </remarks>
public sealed class UiFontOptions
{
    /// <summary>허용하는 글자 크기의 하한(포함). 범위 밖은 Build 가 범위 안으로 맞추고 XKUI0604 를 남긴다.</summary>
    public const double MinSize = 10;

    /// <summary>허용하는 글자 크기의 상한(포함).</summary>
    public const double MaxSize = 24;

    private readonly List<KeyValuePair<string, string>> _families = new();

    /// <summary>빈 옵션을 만든다.</summary>
    public UiFontOptions()
    {
    }

    /// <summary>글꼴 가족을 더한다. 더한 글꼴이 기존 글꼴 이름 목록 앞에 놓인다.</summary>
    /// <param name="name">글꼴 이름. 빈 값은 Build 가 XKUI0603 으로 보고하고 등록하지 않는다(원본 보존).</param>
    /// <param name="source">글꼴 소스 URI(예 avares://…).</param>
    /// <returns>체이닝용 자기 자신.</returns>
    public UiFontOptions AddFamily(string name, string source)
    {
        _families.Add(new KeyValuePair<string, string>(name, source ?? string.Empty));
        return this;
    }

    /// <summary>셸(메뉴·툴바·독 등 시스템 글자) 기본 크기를 정한다.</summary>
    /// <param name="size">글자 크기. 범위(<see cref="MinSize"/>~<see cref="MaxSize"/>) 밖이어도 원본을 보존한다.</param>
    /// <returns>체이닝용 자기 자신.</returns>
    public UiFontOptions Shell(double size)
    {
        ShellSize = size;
        return this;
    }

    /// <summary>문서 창 안 기본 크기를 정한다.</summary>
    /// <param name="size">글자 크기. 범위(<see cref="MinSize"/>~<see cref="MaxSize"/>) 밖이어도 원본을 보존한다.</param>
    /// <returns>체이닝용 자기 자신.</returns>
    public UiFontOptions Document(double size)
    {
        DocumentSize = size;
        return this;
    }

    /// <summary>더한 순서대로의 글꼴 가족(이름, 소스). 빈 이름·중복도 걸러지지 않은 원본이다.</summary>
    public IReadOnlyList<KeyValuePair<string, string>> Families => _families;

    /// <summary>정한 셸 기본 크기. 지정하지 않았으면 null.</summary>
    public double? ShellSize { get; private set; }

    /// <summary>정한 문서 기본 크기. 지정하지 않았으면 null.</summary>
    public double? DocumentSize { get; private set; }
}
