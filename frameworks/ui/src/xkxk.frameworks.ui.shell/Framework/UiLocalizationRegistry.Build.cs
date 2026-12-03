// 문구 레지스트리 Build 구간 보류(D-102) — 빌더 Build 중 자산 로더가 없음을 예외 없이 확인하면 avares:// 사전을 열지 않고 바로 보류한다
using System;
using System.Reflection;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// Build 구간 부분. 지금까지 Build 중 avares:// 사전은 Open 이 자산 로더 없음 예외를 언어·패턴마다 던진 뒤 보류됐다(D-31).
/// 여기서는 같은 조건(로더 없음)을 리플렉션 조회로 예외 없이 먼저 확인하고, 없음이 확인될 때만 열지 않고 보류한다.
/// </summary>
/// <remarks>
/// <para>동작 불변(D-102 보완): 로더가 있으면(UseXkxkUi 없이 플랫폼을 먼저 띄운 소비자 포함) 예전처럼 바로 연다.
/// 조회가 실패하면(형식·메서드 없음, 트리밍 등) 판정 불가로 보고 예전처럼 Open 을 시도한다 — 결과는 예전과 같고 예외 비용만 남는다.</para>
/// <para>로케이터는 공개 안정 API 가 아니므로 상수 이름 리플렉션으로만 조회한다(RenderInfo.GraphicsTypeName 과 같은 방식). Application 형식은 건드리지 않는다.</para>
/// </remarks>
internal sealed partial class UiLocalizationRegistry
{
    /// <summary>빌더 Build 의 모듈 구성 구간 시작(true)·끝(false). 시작 때 로더 판정을 지우고 첫 avares:// 등록 때 1회 조회한다.</summary>
    internal void SetBuildActive(bool active)
    {
        lock (_state.Gate)
        {
            _state.BuildActive = active;
            _state.BuildLoaderMissing = null;
        }
    }

    /// <summary>Build 구간 + avares:// + 준비 전이고 자산 로더 없음이 확인되면 true. 그 밖은 false(예전처럼 연다).</summary>
    private bool DeferDuringBuild(string path)
    {
        if (!path.StartsWith("avares://", StringComparison.OrdinalIgnoreCase))
        {
            return false;
        }

        lock (_state.Gate)
        {
            if (!_state.BuildActive || _state.PlatformReady)
            {
                return false;
            }

            if (_state.BuildLoaderMissing is null)
            {
                UiModuleTimings.Mark("localization.pre_probe"); // 진단판 전용(D-113 W-M0) — 조회 앞까지의 구간
                _state.BuildLoaderMissing = AssetLoaderMissing();
                UiModuleTimings.Mark("localization.probe"); // 조회 1회 비용
            }

            return _state.BuildLoaderMissing == true;
        }
    }

    /// <summary>
    /// Avalonia 로케이터에 자산 로더(IAssetLoader)가 없으면 true, 있으면 false, 조회 자체가 안 되면 null.
    /// AssetLoader.Exists·Open 이 예외를 던지는 조건(로케이터에 로더 없음)과 같은 것을 예외 없이 본다.
    /// 리플렉션 대상(PropertyInfo·MethodInfo·형식)은 프로세스당 1회만 얻는다(<see cref="LocatorReflection"/>, M2). 로케이터 인스턴스는 바뀔 수 있어 매번 읽는다.
    /// </summary>
    internal static bool? AssetLoaderMissing()
    {
        try
        {
            var r = LocatorReflection.Instance;
            UiModuleTimings.Mark("probe.reflect"); // 진단판 전용(UTODO-0101 S0) — 리플렉션 대상 1회 확보(형식 초기화)까지, 나머지는 probe
            var current = r.Current?.GetValue(null);
            if (current is null || r.GetService is null || r.Loader is null)
            {
                return null;
            }

            return r.GetService.Invoke(current, [r.Loader]) is null;
        }
        catch (Exception)
        {
            return null; // 판정 불가 — 부른 쪽이 예전처럼 Open 을 시도한다
        }
    }

    /// <summary>
    /// 로케이터 리플렉션 대상 묶음(M2). 정적 읽기 전용으로 1회 만든다. 형식은 지역 변수에서만 다뤄 트리밍 분석이 상수 이름을 따라가게 한다
    /// (형식을 필드에 담고 거기서 GetProperty 를 부르면 분석이 끊겨 IL2080 이 난다). 실패하면 모든 칸이 null 이고 예외는 밖으로 나가지 않는다.
    /// </summary>
    private sealed class LocatorReflection
    {
        internal static readonly LocatorReflection Instance = Resolve();

        private LocatorReflection(PropertyInfo? current, MethodInfo? getService, Type? loader)
        {
            Current = current;
            GetService = getService;
            Loader = loader;
        }

        internal PropertyInfo? Current { get; }

        internal MethodInfo? GetService { get; }

        internal Type? Loader { get; }

        private static LocatorReflection Resolve()
        {
            try
            {
                var locator = Type.GetType("Avalonia.AvaloniaLocator, Avalonia.Base");
                var current = locator?.GetProperty("Current", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static);
                var get = locator?.GetMethod("GetService", [typeof(Type)]); // 상수 이름으로 얻은 형식이라 트리밍 분석이 메서드를 보존한다(RenderInfo 와 같음)
                return new LocatorReflection(current, get, Type.GetType("Avalonia.Platform.IAssetLoader, Avalonia.Base"));
            }
            catch (Exception)
            {
                return new LocatorReflection(null, null, null);
            }
        }
    }

    /// <summary>Build 구간 상태(Gate 잠금 안에서만 읽고 쓴다).</summary>
    private sealed partial class State
    {
        internal bool BuildActive { get; set; }

        internal bool? BuildLoaderMissing { get; set; }
    }
}
