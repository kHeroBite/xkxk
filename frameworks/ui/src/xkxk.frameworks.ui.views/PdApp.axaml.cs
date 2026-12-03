// 앱 진입점 — 전역 스타일·DataTemplate(PdApp.axaml)을 싣고 셸에 화면 층을 등록한다. 시작 절차는 기반 클래스 App 이 맡는다
using Avalonia.Markup.Xaml;
using xkxk.frameworks.ui.shell;
using xkxk.frameworks.ui.shell.Diagnostics.Remote;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.views;

/// <summary>호스트가 시작하는 Application. 셸의 App 을 상속한다.</summary>
public partial class PdApp : App
{
    public PdApp()
    {
#if PD_DIAGNOSTICS // C 구간 분해(B12): Application 인스턴스 생성 시작, 프로세스 시작 기준 누적 ms — 제품판에는 없다
        xkxk.frameworks.ui.shell.Diagnostics.PerfProbe.Current.SetMetric("app_ctor_ms", xkxk.frameworks.ui.shell.Diagnostics.PerfProbe.Current.NowMs);
#endif
        XkxkUi.Current.RegisterViews(new PdViewRegistry()); // B04 앱 컨텍스트 등록(뷰 등록 경로는 이것 하나다, B21 에서 옛 정적 대입 제거)
        XkxkUi.Current.Views.RegisterRemote(RemoteCommandRouter.Default); // 라우터는 호스트 Main 이 Application 보다 먼저 만든다. 화면 층 진단 명령은 여기서 더한다
    }

    public override void Initialize()
    {
        AvaloniaXamlLoader.Load(this);
#if PD_DIAGNOSTICS // C 구간 분해(B12): 전역 스타일·Fluent 테마·리소스(PdApp.axaml) 로드 끝
        xkxk.frameworks.ui.shell.Diagnostics.PerfProbe.Current.SetMetric("app_xaml_ms", xkxk.frameworks.ui.shell.Diagnostics.PerfProbe.Current.NowMs);
#endif
    }
}
