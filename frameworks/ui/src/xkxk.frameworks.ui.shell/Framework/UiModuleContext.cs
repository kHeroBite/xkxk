// 모듈 구성 컨텍스트 내부 구현 — 빌더의 옵션·서비스·진단 인스턴스와 앱 레지스트리의 모듈용 보기를 노출한다
namespace xkxk.frameworks.ui.shell.Framework;

/// <summary><see cref="IUiModuleContext"/> 의 프레임워크 내부 구현.</summary>
internal sealed class UiModuleContext : IUiModuleContext
{
    private readonly UiBuildSession _session;
    private IUiIconRegistry? _icons;
    private IUiCommandRegistry? _commands;
    private IUiMenuRegistry? _menus;
    private IUiWindowRegistry? _windows;
    private bool _localizationMarked;

    internal UiModuleContext(string moduleId, XkxkUiBuilderOptions options, UiServiceRegistry services, UiDiagnostics diagnostics, UiBuildSession session)
    {
        ModuleId = moduleId;
        Options = options;
        Services = services;
        Diagnostics = diagnostics;
        _session = session;
    }

    public string ModuleId { get; }

    public XkxkUiBuilderOptions Options { get; }

    public UiServiceRegistry Services { get; }

    public UiDiagnostics Diagnostics { get; }

    // 처음 쓸 때 1회 만들어 보관한다. 등록 주체는 모듈 ID, 진단은 Build 중 빌더·Build 뒤 앱(T-POLICY P4).
    // 진단판 Mark(D-113 W-M0): 보기를 만들기 직전에 "module.to_<보기>" 를 찍어 첫 접근 직전까지의 모듈 구간을 끊는다(Build 중만 기록). 제품판은 Mark 호출이 빠져 예전 ??= 와 같다.
    public IUiIconRegistry Icons
    {
        get
        {
            if (_icons is null)
            {
                UiModuleTimings.Mark("module.to_icons");
                _icons = UiAppContext.Instance.IconStore.ViewFor(ModuleId, Diagnostics, _session);
            }

            return _icons;
        }
    }

    public IUiCommandRegistry Commands
    {
        get
        {
            if (_commands is null)
            {
                UiModuleTimings.Mark("module.to_commands");
                _commands = UiAppContext.Instance.CommandStore.ViewFor(ModuleId, Diagnostics, _session);
            }

            return _commands;
        }
    }

    public IUiMenuRegistry Menus
    {
        get
        {
            if (_menus is null)
            {
                UiModuleTimings.Mark("module.to_menus");
                _menus = UiAppContext.Instance.MenuStore.ViewFor(ModuleId, Diagnostics, _session);
            }

            return _menus;
        }
    }

    public IUiWindowRegistry Windows
    {
        get
        {
            if (_windows is null)
            {
                UiModuleTimings.Mark("module.to_windows");
                _windows = UiAppContext.Instance.WindowStore.ViewFor(ModuleId, Diagnostics, _session);
            }

            return _windows;
        }
    }

    // 문구 레지스트리 보기는 상태를 공유하는 얇은 객체라 접근마다 만든다. 진단은 Build 중 빌더·Build 뒤 앱으로 간다(T-POLICY P4), 출처는 모듈 ID.
    public IUiLocalizationRegistry Localization
    {
        get
        {
            if (!_localizationMarked)
            {
                _localizationMarked = true;
                UiModuleTimings.Mark("module.to_localization");
            }

            return UiAppContext.Instance.LocalizationStore.ViewFor(_session.IsCompleted ? UiAppContext.Instance.Diagnostics : Diagnostics, ModuleId);
        }
    }

    // 설정 페이지·독 패널 보기도 상태를 공유하는 얇은 객체라 접근마다 만든다. 진단 경로·등록 주체는 문구 레지스트리와 같다(B14).
    public IUiSettingsRegistry Settings =>
        UiAppContext.Instance.SettingsPageStore.ViewFor(_session.IsCompleted ? UiAppContext.Instance.Diagnostics : Diagnostics, ModuleId);

    public IUiDockRegistry Docks =>
        UiAppContext.Instance.DockPanelStore.ViewFor(_session.IsCompleted ? UiAppContext.Instance.Diagnostics : Diagnostics, ModuleId);
}
