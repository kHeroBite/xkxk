// 별별UI 데스크톱 앱 진입점 — 데스크톱 호스트에 이 앱의 모듈(AppModule)을 붙여 띄운다
using System;
using xkxk.frameworks.ui.hosting.desktop;

namespace XkxkUiApp;

internal static class Program
{
    [STAThread]
    public static int Main(string[] args) =>
        DesktopHost.Run(args, new DesktopHostOptions
        {
            ConfigureUi = b => b.AddModule<AppModule>(),
            // 앱 데이터 폴더와 단일 인스턴스 이름. 다른 별별UI 앱과 겹치지 않게 앱 이름을 쓴다
            DataFolderSegments = new[] { "XkxkUiApp" },
            InstanceName = "XkxkUiApp",
        });
}
