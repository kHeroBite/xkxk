// 별별UI 앱 모듈 견본 — 명령 하나와 그 명령을 여는 메뉴 항목을 등록한다
using xkxk.frameworks.ui.shell.Framework;

namespace XkxkUiApp;

internal sealed class AppModule : UiModule
{
    // 모듈 ID. 명령·메뉴 ID 는 이 값을 접두어로 쓴다
    public override string Id => "xkxkuiapp";

    public override void Configure(IUiModuleContext ui)
    {
        ui.Commands.Add("xkxkuiapp.hello", o =>
        {
            o.Title = "Hello";
            o.Execute = _ => { };
        });

        ui.Menus.Add("xkxkuiapp.menu", o =>
        {
            o.Kind = UiMenuItemKind.Submenu;
            o.Title = "XkxkUiApp";
        });
        ui.Menus.Add("xkxkuiapp.menu.hello", o =>
        {
            o.Parent = "xkxkuiapp.menu";
            o.CommandId = "xkxkuiapp.hello";
        });
    }
}
