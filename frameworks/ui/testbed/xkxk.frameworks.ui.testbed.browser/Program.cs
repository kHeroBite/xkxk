// 시험대 브라우저(WASM) 실행 진입점 — 호스트 본문은 라이브러리 BrowserHost 에 있고, 시험대 모듈(TestbedModule)만 등록해 넘긴다
using System.Runtime.Versioning;
using xkxk.frameworks.ui.hosting.browser;
using xkxk.frameworks.ui.testbed;
using xkxk.frameworks.ui.testbed.Panel;

[assembly: SupportedOSPlatform("browser")]

namespace xkxk.frameworks.ui.testbed.browser;

internal static class Program
{
    private static Task Main(string[] args) =>
        BrowserHost.RunAsync(args, new BrowserHostOptions { ConfigureUi = b => b.AddModule<TestbedModule>().ApplyTestbedCustomization(args).ApplyTestbedExtensions(args).ApplyTestbedPanel(args) }); // URL 쿼리 인자(--testbed-customize)가 있을 때만 커스터마이즈(B13), (--testbed-extend)가 있을 때만 확장점(B14) 적용. 시험대 모듈(B10): 데모 창·명령·벤치는 셸이 아니라 시험대가 등록한다
}
