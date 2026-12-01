// 별별UI 최소 소비자 앱 진입점 — 패키지의 공개 형식만으로 자기 모듈 하나를 붙여 데스크톱 호스트를 띄운다(B17 D7)
using System;
using xkxk.frameworks.ui.hosting.desktop;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.testbed.consumer;

internal static class Program
{
    [STAThread]
    public static int Main(string[] args)
    {
        // --consumer-check: 창 없이 빌더만 구성해 패키지 형식·모듈 구성을 확인하고 Error 진단이 없으면 0 을 돌려준다
        if (Array.IndexOf(args, "--consumer-check") >= 0)
        {
            var app = XkxkUi.CreateBuilder(new XkxkUiBuilderOptions { Args = args, HostKind = UiHostKinds.Desktop })
                .AddModule<ConsumerModule>()
                .Build();
            Console.WriteLine($"consumer check modules={app.ModuleIds.Count} diagnostics={app.Diagnostics.Entries.Count}");
            return app.Diagnostics.HasErrors ? 1 : 0;
        }
        return DesktopHost.Run(args, new DesktopHostOptions
        {
            ConfigureUi = b => b.AddModule<ConsumerModule>(),
            DataFolderSegments = new[] { "xkxk", "frameworks", "ui", "consumer" }, // 시험대·기본값 폴더와 분리
            InstanceName = "xkxk.frameworks.ui.testbed.consumer",
        });
    }
}

// 소비 앱 자기 모듈 꼴 — 명령 하나만 등록한다(시험대 모듈은 붙이지 않는다)
internal sealed class ConsumerModule : UiModule
{
    public override string Id => "consumer.sample";

    public override void Configure(IUiModuleContext ui) =>
        ui.Commands.Add("consumer.sample.hello", o => { o.Title = "Consumer check"; o.Execute = _ => { }; });
}
