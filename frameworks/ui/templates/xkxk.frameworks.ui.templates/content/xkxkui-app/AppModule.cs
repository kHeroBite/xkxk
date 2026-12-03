// 별별UI 앱 모듈 견본 — 매니페스트의 명령·메뉴·문구를 등록하고 명령 처리기를 가진다
using xkxk.frameworks.ui.shell.Framework;

namespace XkxkUiApp;

internal sealed class AppModule : UiModule
{
    // 모듈 ID. 매니페스트의 명령·메뉴 ID 는 이 값을 접두어로 쓴다
    public override string Id => "xkxkuiapp";

    // 명령·메뉴·문구는 Manifest/app.xkxkui.json 에 선언한다. XkxkUiManifest 는 빌드 때 생성된다
    public override void Configure(IUiModuleContext ui) => XkxkUiManifest.Register(ui);

    // 매니페스트의 "@AppModule.SayHello" 가 가리키는 처리기. 생성 코드가 부르므로 internal static 이다
    internal static void SayHello(UiCommandContext context)
    {
    }
}
