// 저장소·로그 싱크 교체 옵션 — XkxkUiBuilder.ConfigureStorage 의 대리자가 채운다(B14 D3)
using System;
using System.Collections.Generic;
using xkxk.frameworks.ui.data.Layout;
using xkxk.frameworks.ui.data.Logging;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>소비 제품이 레이아웃·UI 설정·개인 레이아웃 저장소를 바꾸고 로그 싱크를 더하는 저장소 구성 옵션.</summary>
/// <remarks>
/// <para>모든 저장소 속성의 기본값은 null 이며, null 은 "호스트가 준 기본 저장소를 그대로 씀"을 뜻한다. 그대로면 Build 는 지금과 똑같이 동작한다(기본값 불변).</para>
/// <para>Build 는 비 null 값만 <see cref="XkxkUiBuilderOptions.Host"/> 의 같은 이름 속성 위에 덮고 XKUI1001 을 남긴다.</para>
/// <para>이 형식은 입력을 있는 그대로 모아 둔다. 같은 로그 싱크 중복(XKUI1002)은 Build 가 판정하고 보고하며, 로그 싱크는 같은 인스턴스를 1회만 등록한다.</para>
/// </remarks>
public sealed class UiStorageOptions
{
    private readonly List<ILogSink> _logSinks = new();

    /// <summary>빈 옵션(모든 저장소 null, 로그 싱크 0개)을 만든다.</summary>
    public UiStorageOptions()
    {
    }

    /// <summary>레이아웃 저장소. null 이면 호스트 값(<see cref="UiHostOptions.LayoutStore"/>)을 그대로 쓴다.</summary>
    public ILayoutStore? LayoutStore { get; set; }

    /// <summary>UI 설정(테마·글자 크기·폰트) 저장소. null 이면 호스트 값(<see cref="UiHostOptions.SettingsStore"/>)을 그대로 쓴다.</summary>
    public ILayoutStore? SettingsStore { get; set; }

    /// <summary>개인 레이아웃 저장소. null 이면 호스트 값(<see cref="UiHostOptions.LayoutLibraryStore"/>)을 그대로 쓴다.</summary>
    public IKeyValueStore? LayoutLibraryStore { get; set; }

    /// <summary>로그 싱크를 더한다. Build 가 같은 인스턴스를 1회만 등록한다.</summary>
    /// <param name="sink">더할 로그 싱크.</param>
    /// <returns>체이닝용 자기 자신.</returns>
    /// <exception cref="ArgumentNullException"><paramref name="sink"/> 가 null.</exception>
    public UiStorageOptions AddLogSink(ILogSink sink)
    {
        if (sink is null)
        {
            throw new ArgumentNullException(nameof(sink));
        }

        _logSinks.Add(sink);
        return this;
    }

    /// <summary>더한 순서대로의 로그 싱크. 중복도 걸러지지 않은 원본이다.</summary>
    public IReadOnlyList<ILogSink> LogSinks => _logSinks;
}
