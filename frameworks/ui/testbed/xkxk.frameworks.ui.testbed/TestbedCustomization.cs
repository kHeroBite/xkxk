// 시험대 사용자화(테마 토큰·글꼴·셸 기능 끔) 적용기 — --testbed-customize 인자가 있을 때만 켠다(B13, UADR-0019)
using System;
using System.Diagnostics.CodeAnalysis;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.testbed;

/// <summary>시험대 호스트가 빌더에 사용자화 확장점을 적용하는 확장 메서드.</summary>
public static class TestbedCustomization
{
    /// <summary>사용자화 켬 인자.</summary>
    public const string Flag = "--testbed-customize";

    /// <summary>토큰 사전 리소스 URI.</summary>
    public const string TokensUri = "avares://xkxk.frameworks.ui.testbed/Samples/TestbedTokens.axaml";

    /// <summary>시험 글꼴 이름(이미 번들된 글꼴).</summary>
    public const string FontName = "Noto Sans KR";

    /// <summary>시험 글꼴 소스.</summary>
    public const string FontSource = "avares://xkxk.frameworks.ui.fonts/Assets/Fonts#Noto Sans KR";

    /// <summary>셸 글자 크기.</summary>
    public const double ShellSize = 15;

    /// <summary>문서 글자 크기.</summary>
    public const double DocumentSize = 17;

    /// <summary>
    /// args 에 <see cref="Flag"/> 가 있을 때만 토큰·글꼴·기능 끔을 적용한다. 없으면 빌더를 그대로 돌려준다(기본값 불변).
    /// </summary>
    /// <param name="b">빌더.</param>
    /// <param name="args">명령줄 인자.</param>
    /// <returns>체이닝용 빌더.</returns>
    /// <remarks>
    /// 토큰 사전은 avares 문자열 URI 로만 읽혀, 웹 Release(TrimMode=full)가 Avalonia 런타임 로더(이름으로 찾는 CompiledAvaloniaXaml.!XamlLoader)를 지운다.
    /// 그러면 사전을 못 읽어 토큰이 적용되지 않으므로(B13 AC-202 실측) 이 어셈블리의 로더를 트리밍에서 보존한다.
    /// </remarks>
    [DynamicDependency(DynamicallyAccessedMemberTypes.PublicMethods | DynamicallyAccessedMemberTypes.NonPublicMethods, "CompiledAvaloniaXaml.!XamlLoader", "xkxk.frameworks.ui.testbed")]
    public static XkxkUiBuilder ApplyTestbedCustomization(this XkxkUiBuilder b, string[] args)
    {
        if (args is null || Array.IndexOf(args, Flag) < 0)
        {
            return b;
        }

        return b
            .ConfigureTheme(t => t.AddTokens(TokensUri))
            .ConfigureFonts(f => f.AddFamily(FontName, FontSource).Shell(ShellSize).Document(DocumentSize))
            .ConfigureShell(s => s.Features.Disable(ShellFeature.Tour).Disable(ShellFeature.Tray));
    }
}
