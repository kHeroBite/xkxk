// 테마 토큰 구성 옵션 — XkxkUiBuilder.ConfigureTheme 의 대리자가 채운다(a12, UADR-0019)
using System.Collections.Generic;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>소비 제품이 토큰(색·간격 등)을 덮어쓰거나 더하는 테마 구성 옵션.</summary>
/// <remarks>
/// <para>기본은 비어 있으며 비어 있으면 Build 는 지금과 똑같이 동작한다(기본값 불변).</para>
/// <para>이 형식은 입력을 있는 그대로 모아 두기만 한다. 빈 키·중복 키 판정(XKUI0601·XKUI0602)은 Build 가 하므로 원본을 보존한다.</para>
/// <para>같은 메서드를 여러 번 부르면 누적되고, 같은 키는 뒤에 준 값이 이긴다.</para>
/// </remarks>
public sealed class UiThemeOptions
{
    private readonly List<KeyValuePair<string, string>> _tokens = new();
    private readonly List<string> _tokenSources = new();

    /// <summary>빈 옵션을 만든다.</summary>
    public UiThemeOptions()
    {
    }

    /// <summary>
    /// 토큰 사전 리소스를 더한다. 사전은 토큰 이름과 값을 가진 리소스이며 Build 가 읽어 토큰으로 등록한다.
    /// </summary>
    /// <param name="resourceUri">토큰 사전 리소스 URI(예 avares://…). null·빈 값은 그대로 보존한다.</param>
    /// <returns>체이닝용 자기 자신.</returns>
    public UiThemeOptions AddTokens(string resourceUri)
    {
        _tokenSources.Add(resourceUri);
        return this;
    }

    /// <summary>토큰 하나를 더한다. 값은 문자열 또는 리소스 URI 다.</summary>
    /// <param name="key">토큰 이름. 빈 키는 Build 가 XKUI0601 로 보고하고 등록하지 않는다(원본 보존).</param>
    /// <param name="value">토큰 값. null 은 빈 문자열로 보존한다.</param>
    /// <returns>체이닝용 자기 자신.</returns>
    public UiThemeOptions AddToken(string key, string value)
    {
        _tokens.Add(new KeyValuePair<string, string>(key, value ?? string.Empty));
        return this;
    }

    /// <summary>더한 순서대로의 토큰(키, 값). 빈 키·중복 키도 걸러지지 않은 원본이다.</summary>
    public IReadOnlyList<KeyValuePair<string, string>> Tokens => _tokens;

    /// <summary>더한 순서대로의 토큰 사전 리소스 URI 목록.</summary>
    public IReadOnlyList<string> TokenSources => _tokenSources;
}
