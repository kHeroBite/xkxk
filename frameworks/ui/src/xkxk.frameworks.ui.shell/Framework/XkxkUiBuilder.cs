// 별별UI 빌더 — 모듈·서비스를 모아 Build 에서 등록 순서대로 1회 구성한다(생성자 internal)
using System;
using System.Collections.Generic;
using System.Diagnostics;
using xkxk.frameworks.ui.data.Logging;
using xkxk.frameworks.ui.shell.Theming;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// 별별UI 앱 구성 빌더. <see cref="XkxkUi.CreateBuilder()"/> 로만 만든다.
/// </summary>
/// <remarks>
/// 규칙 위반(빈 ID·중복 ID·구성 예외)은 진단으로 모은다. null 인자는 <see cref="ArgumentNullException"/> 이다.
/// 확장 규칙(UADR-0009): 새 기능은 메서드 추가로만 넓히고 기존 서명은 바꾸지 않는다.
/// </remarks>
public sealed class XkxkUiBuilder
{
    private readonly List<UiModule> _modules = new();
    private bool _built;

    /// <summary>프레임워크 내부 생성자. 소비자는 <see cref="XkxkUi"/> 를 쓴다.</summary>
    internal XkxkUiBuilder(XkxkUiBuilderOptions options)
    {
        ArgumentNullException.ThrowIfNull(options);
        Options = options;
        Diagnostics = new UiDiagnostics();
        Services = new UiServiceRegistry(Diagnostics);
    }

    /// <summary>빌더 옵션.</summary>
    public XkxkUiBuilderOptions Options { get; }

    /// <summary>서비스 등록부.</summary>
    public UiServiceRegistry Services { get; }

    /// <summary>진단 모음.</summary>
    public UiDiagnostics Diagnostics { get; }

    /// <summary>모듈을 등록한다. 구성은 <see cref="Build"/> 때 등록 순서대로 한다.</summary>
    /// <param name="module">모듈. null 이면 <see cref="ArgumentNullException"/>.</param>
    public XkxkUiBuilder AddModule(UiModule module)
    {
        ArgumentNullException.ThrowIfNull(module);
        ThrowIfBuilt();
        _modules.Add(module);
        return this;
    }

    /// <summary>모듈 형식으로 등록한다(매개변수 없는 생성자로 만든다).</summary>
    public XkxkUiBuilder AddModule<TModule>() where TModule : UiModule, new()
    {
        return AddModule(new TModule());
    }

    /// <summary>서비스 등록부를 구성한다.</summary>
    /// <param name="configure">구성 동작. null 이면 <see cref="ArgumentNullException"/>.</param>
    public XkxkUiBuilder ConfigureServices(Action<UiServiceRegistry> configure)
    {
        ArgumentNullException.ThrowIfNull(configure);
        ThrowIfBuilt();
        configure(Services);
        return this;
    }

    /// <summary>셸 옵션(기능 켬·끔)을 구성한다.</summary>
    /// <param name="configure">구성 동작. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <exception cref="InvalidOperationException">이미 Build 된 뒤일 때.</exception>
    public XkxkUiBuilder ConfigureShell(Action<UiShellOptions> configure)
    {
        ArgumentNullException.ThrowIfNull(configure);
        ThrowIfBuilt();
        configure(Options.Shell);
        return this;
    }

    /// <summary>테마 토큰 옵션을 구성한다.</summary>
    /// <param name="configure">구성 동작. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <exception cref="InvalidOperationException">이미 Build 된 뒤일 때.</exception>
    public XkxkUiBuilder ConfigureTheme(Action<UiThemeOptions> configure)
    {
        ArgumentNullException.ThrowIfNull(configure);
        ThrowIfBuilt();
        configure(Options.Theme);
        return this;
    }

    /// <summary>글꼴 옵션을 구성한다.</summary>
    /// <param name="configure">구성 동작. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <exception cref="InvalidOperationException">이미 Build 된 뒤일 때.</exception>
    public XkxkUiBuilder ConfigureFonts(Action<UiFontOptions> configure)
    {
        ArgumentNullException.ThrowIfNull(configure);
        ThrowIfBuilt();
        configure(Options.Fonts);
        return this;
    }

    /// <summary>저장소(레이아웃·UI 설정·개인 레이아웃)와 로그 싱크를 구성한다.</summary>
    /// <remarks>null 로 둔 저장소는 호스트 기본값을 그대로 쓴다. Build 가 비 null 값을 <see cref="XkxkUiBuilderOptions.Host"/> 위에 덮는다.</remarks>
    /// <param name="configure">구성 동작. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <exception cref="InvalidOperationException">이미 Build 된 뒤일 때.</exception>
    public XkxkUiBuilder ConfigureStorage(Action<UiStorageOptions> configure)
    {
        ArgumentNullException.ThrowIfNull(configure);
        ThrowIfBuilt();
        configure(Options.Storage);
        return this;
    }

    /// <summary>
    /// 모듈을 등록 순서대로 1회씩 구성하고 앱을 만든다. 두 번째 호출은 <see cref="InvalidOperationException"/>.
    /// </summary>
    /// <exception cref="UiConfigurationException">Error 진단이 있고 정책이 <see cref="UiErrorPolicy.Throw"/> 일 때.</exception>
    public XkxkUiApplication Build()
    {
        ThrowIfBuilt();
        _built = true;

        // 모듈별 구성 시간 기록(D3). 마지막 Build 1회분만 남는다.
        var buildStart = Stopwatch.GetTimestamp();
        UiModuleTimings.Begin();
        var localization = PrepareFramework(); // 모듈 구성 시간과 따로 framework_init_ms 로 남긴다(D-85·D-90). build_ms 에는 포함

        var configured = new List<string>();
        var seen = new HashSet<string>(StringComparer.Ordinal);
        var session = new UiBuildSession();
        localization?.SetBuildActive(true); // D-102: 모듈 구성 중 avares:// 사전은 열지 않고 보류(플랫폼 준비 콜백 FlushDeferred 가 적재)
        foreach (var module in _modules)
        {
            ConfigureModule(module, configured, seen, session);
            UiModuleTimings.Mark("module"); // 진단판 전용(제품판은 호출 자체가 빠짐). 모듈 ID 는 modules[] 순서로 대응(문자열 연결 없음, M1)
        }

        localization?.SetBuildActive(false);

        // 모듈 순서와 무관하게 메뉴의 명령(XKUI0405)과 명령 아이콘을 Build 끝에 검사한다. 이 뒤의 모듈 레지스트리 등록은 실행 중 등록이다(ErrorPolicy 미적용).
        if (UiAppContext.Instance.MenuStoreCreated)
        {
            UiAppContext.Instance.MenuStore.CompleteBuild(session, Diagnostics);
        }

        session.Complete(UiAppContext.Instance.IconStore, Diagnostics);
        UiModuleTimings.Mark("build.complete");

        // B13: 기능 켬·끔 고정 사본 전달, 토큰·글꼴 구성 적용(Build 마다 재적용, 기본 구성이면 무변화).
        UiAppContext.Instance.SetFeatures(Options.Shell.Features.Clone());
        ThemeCatalog.ApplyConfigured(Options.Theme, Diagnostics);
        UiFontsConfigured.Apply(Options.Fonts, Diagnostics);
        UiModuleTimings.Mark("build.features_theme_fonts");

        // B14: 저장소 교체(비 null 만 Host 위에 덮음)와 로그 싱크 1회 등록. 아무것도 구성하지 않으면 무변화.
        ApplyStorage();
        UiModuleTimings.Mark("build.storage");

        // return 과 Throw 양쪽 모두 기록이 끝나도록 분기 앞에서 Complete 한다.
        UiModuleTimings.Complete(Stopwatch.GetElapsedTime(buildStart).TotalMilliseconds);

        if (Diagnostics.HasErrors && Options.ErrorPolicy == UiErrorPolicy.Throw)
        {
            throw new UiConfigurationException("별별UI 구성 오류가 있습니다.", Diagnostics.Entries);
        }

        return new XkxkUiApplication(Options, Services, Diagnostics, configured.AsReadOnly());
    }

    /// <summary>
    /// 프레임워크 저장소(문구·아이콘·명령·메뉴·창·문구 레지스트리)를 첫 모듈 Configure 전에 만든다(B20 D-85).
    /// </summary>
    /// <remarks>
    /// 이 저장소들은 처음 쓸 때 셸 기본 사전 26개 적재·문화권 적용·생성 아이콘 공급자·셸 기본 명령·메뉴 등록을 한다.
    /// 지금까지는 첫 모듈이 처음 접근할 때 그 모듈의 Configure 시간에 들어가 모듈 구성 시간이 부풀었다.
    /// 셸이 기동 때 어차피 만드는 것들이라 하는 일의 양은 같고, 시간만 모듈 구성 시간과 따로 남는다(Build 전체 시간에는 포함).
    /// 실패하면 여기서는 삼킨다. Lazy 가 예외를 보관하므로 모듈이 접근할 때 같은 예외가 나서 예전처럼 XKUI 모듈 구성 진단으로 보고된다.
    /// 모듈이 없으면 아무것도 하지 않고 null(예전 동작 유지). 저장소별 시간은 진단판에서만 Mark 로 남는다(D-102).
    /// </remarks>
    /// <returns>Build 구간 보류(D-102)에 쓸 문구 레지스트리. 모듈이 없거나 선행 생성이 실패하면 null(예전처럼 바로 연다).</returns>
    private UiLocalizationRegistry? PrepareFramework()
    {
        if (_modules.Count == 0)
        {
            return null;
        }

        var start = Stopwatch.GetTimestamp();
        var app = UiAppContext.Instance;
        UiLocalizationRegistry? localization = null;
        try
        {
            _ = app.CoreLoc; UiModuleTimings.Mark("framework.loc");
            _ = app.IconStore; UiModuleTimings.Mark("framework.icons");
            _ = app.CommandStore; UiModuleTimings.Mark("framework.commands");
            _ = app.MenuStore; UiModuleTimings.Mark("framework.menus");
            _ = app.WindowStore; UiModuleTimings.Mark("framework.windows");
            localization = app.LocalizationStore; UiModuleTimings.Mark("framework.localization");
        }
        catch (Exception)
        {
            // 의도적으로 삼킨다. 같은 예외는 모듈 접근 때 다시 나서 모듈 구성 진단으로 남는다(위 remarks).
        }

        UiModuleTimings.SetFrameworkInit(Stopwatch.GetElapsedTime(start).TotalMilliseconds);
        return localization;
    }

    private void ConfigureModule(UiModule module, List<string> configured, HashSet<string> seen, UiBuildSession session)
    {
        var id = module.Id;
        if (string.IsNullOrWhiteSpace(id))
        {
            Diagnostics.Report(new UiDiagnostic(
                UiDiagnosticIds.ModuleIdEmpty,
                UiDiagnosticSeverity.Error,
                $"모듈 ID 가 비어 있어 건너뜁니다: {module.GetType().FullName}")); // i18n-ok 개발자 진단
            return;
        }

        if (!seen.Add(id))
        {
            Diagnostics.Report(new UiDiagnostic(
                UiDiagnosticIds.ModuleDuplicate,
                UiDiagnosticSeverity.Error,
                $"같은 모듈 ID 가 이미 등록되어 뒤 모듈을 건너뜁니다: {id}", // i18n-ok 개발자 진단
                id));
            return;
        }

        var configureStart = Stopwatch.GetTimestamp();
        try
        {
            module.Configure(new UiModuleContext(id, Options, Services, Diagnostics, session));
            UiModuleTimings.Add(id, Stopwatch.GetElapsedTime(configureStart).TotalMilliseconds, true);
            configured.Add(id);
        }
        catch (Exception ex)
        {
            UiModuleTimings.Add(id, Stopwatch.GetElapsedTime(configureStart).TotalMilliseconds, false);
            Diagnostics.Report(new UiDiagnostic(
                UiDiagnosticIds.ModuleConfigureFailed,
                UiDiagnosticSeverity.Error,
                $"모듈 구성 중 예외: {ex.GetType().FullName}: {ex.Message}", // i18n-ok 개발자 진단
                id));
        }
    }

    private void ApplyStorage()
    {
        var storage = Options.Storage;
        var host = Options.Host;
        if (storage.LayoutStore is { } layout)
        {
            host.LayoutStore = layout;
            ReportStorageReplaced(nameof(UiHostOptions.LayoutStore), layout);
        }

        if (storage.SettingsStore is { } settings)
        {
            host.SettingsStore = settings;
            ReportStorageReplaced(nameof(UiHostOptions.SettingsStore), settings);
        }

        if (storage.LayoutLibraryStore is { } library)
        {
            host.LayoutLibraryStore = library;
            ReportStorageReplaced(nameof(UiHostOptions.LayoutLibraryStore), library);
        }

        // 이 빌더 안의 같은 인스턴스 중복만 XKUI1002 로 판정한다. 프로세스 전체 1회 등록은 PdLog.AddSink 자체의 참조 중복 제거가 보장한다(정적 상태 없음).
        var attached = new HashSet<ILogSink>(ReferenceEqualityComparer.Instance);
        foreach (var sink in storage.LogSinks)
        {
            if (attached.Add(sink))
            {
                PdLog.AddSink(sink);
                continue;
            }

            Diagnostics.Report(new UiDiagnostic(
                UiDiagnosticIds.LogSinkDuplicate,
                UiDiagnosticSeverity.Warning,
                $"같은 로그 싱크가 이미 등록되어 다시 붙이지 않습니다: {sink.GetType().FullName}")); // i18n-ok 개발자 진단
        }
    }

    private void ReportStorageReplaced(string name, object store)
    {
        Diagnostics.Report(new UiDiagnostic(
            UiDiagnosticIds.StorageReplaced,
            UiDiagnosticSeverity.Info,
            $"호스트 기본 저장소를 교체합니다: {name} = {store.GetType().FullName}")); // i18n-ok 개발자 진단
    }

    private void ThrowIfBuilt()
    {
        if (_built)
        {
            throw new InvalidOperationException("이 빌더는 이미 Build 되었습니다.");
        }
    }
}
