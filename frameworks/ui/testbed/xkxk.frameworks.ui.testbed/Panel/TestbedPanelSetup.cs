// 시험대 설정 패널 적용기 — --testbed-panel 인자(웹 ?testbed-panel)가 있을 때만 패널 사전·창·명령·메뉴를 등록한다(B15 D12)
using System;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.testbed.Panel;

/// <summary>시험대 호스트가 빌더에 설정 패널 모듈을 더하는 확장 메서드(B15 D12, a14 §8).</summary>
/// <remarks>
/// <para>인자가 없으면 아무것도 등록하지 않는다(사전 AddJson 포함 — D14 기본값 불변).</para>
/// <para>웹 진단판은 URL 쿼리 키를 <c>--키</c> 인자로 넘기므로 <c>?testbed-panel</c> 로 켠다.</para>
/// </remarks>
public static class TestbedPanelSetup
{
    /// <summary>패널 켬 인자.</summary>
    public const string Flag = "--testbed-panel";

    /// <summary>패널 전용 사전 패턴(<c>{lang}</c> 자리에 언어 코드가 들어간다).</summary>
    public const string DictionaryPattern = "avares://xkxk.frameworks.ui.testbed/Localization/testbed.panel.{lang}.json";

    /// <summary>패널 모듈 ID.</summary>
    public const string ModuleId = TestbedIds.ModuleId + ".panel";

    /// <summary>패널 창 ID.</summary>
    public const string WindowId = "testbed.panel";

    /// <summary>패널 창 제목 문구 키.</summary>
    public const string TitleKey = "testbed.panel.title";

    /// <summary>패널 열기 명령 ID.</summary>
    public const string CommandId = "testbed.panel.open";

    /// <summary>패널 열기 명령·메뉴 제목 문구 키.</summary>
    public const string OpenTitleKey = "testbed.panel.open";

    /// <summary>패널 열기 메뉴 ID(보기 메뉴 끝).</summary>
    public const string MenuId = "testbed.panel.menu";

    /// <summary>패널 열기 명령 범주.</summary>
    private const string ViewCategory = "view";

    /// <summary>
    /// args 에 <see cref="Flag"/> 가 있을 때만 패널 모듈을 더한다. 없으면 빌더를 그대로 돌려준다(기본값 불변).
    /// </summary>
    /// <param name="b">빌더.</param>
    /// <param name="args">명령줄 인자(웹은 쿼리에서 바꾼 인자).</param>
    /// <returns>체이닝용 빌더.</returns>
    public static XkxkUiBuilder ApplyTestbedPanel(this XkxkUiBuilder b, string[] args)
    {
        ArgumentNullException.ThrowIfNull(b);
        if (!IsEnabled(args))
        {
            return b;
        }

        return b.AddModule(new TestbedPanelModule());
    }

    /// <summary>인자에 <see cref="Flag"/> 가 있는지(대소문자 구분 없음).</summary>
    /// <param name="args">명령줄 인자. null 이면 false.</param>
    /// <returns>패널을 켜야 하면 true.</returns>
    public static bool IsEnabled(string[]? args)
    {
        if (args is null)
        {
            return false;
        }

        foreach (var a in args)
        {
            if (string.Equals(a, Flag, StringComparison.OrdinalIgnoreCase))
            {
                return true;
            }
        }

        return false;
    }

    /// <summary>패널 모드에서만 추가되는 모듈 — 패널 사전·창·열기 명령·보기 메뉴 항목을 등록한다.</summary>
    private sealed class TestbedPanelModule : UiModule
    {
        /// <inheritdoc />
        public override string Id => ModuleId;

        /// <inheritdoc />
        public override void Configure(IUiModuleContext context)
        {
            ArgumentNullException.ThrowIfNull(context);
            context.Localization.AddJson(DictionaryPattern);

            context.Windows.Add(WindowId, o =>
            {
                o.TitleKey = TitleKey;
                o.AllowDuplicate = false;
                o.CreateContent = _ => new TestbedPanelView();
            });

            context.Commands.Add(CommandId, o =>
            {
                o.TitleKey = OpenTitleKey;
                o.Category = ViewCategory;
                o.Execute = c => c.Windows.Open(WindowId);
                o.CanExecute = c => c.App.Shell is not null;
            });

            // 보기 메뉴 맨 뒤(InsertAfter·InsertBefore 없음). 명령이 있을 때만 보인다.
            context.Menus.Add(MenuId, o =>
            {
                o.Parent = ShellMenuIds.View;
                o.Kind = UiMenuItemKind.Command;
                o.CommandId = CommandId;
                o.TitleKey = OpenTitleKey;
                o.AutomationId = MenuId;
                o.IsVisible = c => c.App.Commands.Contains(CommandId);
            });
        }
    }
}
