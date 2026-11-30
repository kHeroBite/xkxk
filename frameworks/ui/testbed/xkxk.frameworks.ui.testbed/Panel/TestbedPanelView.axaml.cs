// 시험대 설정 패널 코드 — 문구 채움·시나리오 목록·시나리오 적용/되돌리기 처리기와 빠른 바꾸기 공용 적용 도우미(B15 D12·D13)
using System;
using System.Linq;
using Avalonia.Controls;
using Avalonia.Interactivity;
using xkxk.frameworks.ui.shell.Framework;
using xkxk.frameworks.ui.testbed.Scenarios;

namespace xkxk.frameworks.ui.testbed.Panel;

/// <summary>
/// <c>--testbed-panel</c> 일 때 창 <c>testbed.panel</c> 의 내용으로 쓰는 시험대 설정 패널이다.
/// 시나리오 구역(목록·적용·되돌리기)은 이 파일이, 빠른 바꾸기 처리기 9개는 partial 짝 파일(TestbedPanelEdits.cs)이 맡는다.
/// </summary>
/// <remarks>
/// <para>모든 바꾸기는 <see cref="ScenarioApplier.Apply"/> 단일 경로로 보내고, 되돌리기는 <see cref="ScenarioUndo.ResetAll"/> 이다.</para>
/// <para>화면 문구는 <c>testbed.panel.*</c> 사전 키만 쓰며 언어가 바뀌면 다시 채운다. 인스턴스 가변 상태 외 정적 상태는 없다.</para>
/// </remarks>
public partial class TestbedPanelView : UserControl
{
    /// <summary>이름 없는 빠른 바꾸기 시나리오가 적용 기록에 남기는 이름이다.</summary>
    public const string PanelScenarioName = "panel";

    private const string KeyPrefix = "testbed.panel.";
    private const string ResultAppliedKey = KeyPrefix + "result.applied";
    private const string ResultResetKey = KeyPrefix + "result.reset";
    private const string ResultErrorKey = KeyPrefix + "result.error";
    private const string ResultSelectKey = KeyPrefix + "result.select";

    /// <summary>패널 화면을 만든다. 화면에 붙을 때 언어 전환을 구독하고 떨어질 때 해제한다.</summary>
    public TestbedPanelView()
    {
        InitializeComponent();
        RefreshTexts();
        RefreshScenarios();
        OnEditsInitialized();
        AttachedToVisualTree += (_, _) =>
        {
            XkxkUi.Current.Localization.LanguageChanged += RefreshTexts;
            RefreshTexts();
        };
        DetachedFromVisualTree += (_, _) => XkxkUi.Current.Localization.LanguageChanged -= RefreshTexts;
    }

    /// <summary>빠른 바꾸기 짝 파일의 초기화 훅(테마 목록 채우기). 구현이 없으면 아무 일도 하지 않는다.</summary>
    partial void OnEditsInitialized();

    /// <summary>
    /// 빠른 바꾸기가 만든 작은 시나리오를 적용하고 결과를 <c>testbed.panel.result</c> 에 보인다.
    /// 예외는 잡아 결과 칸에 보이고 null 을 돌려준다(앱 생존).
    /// </summary>
    private ScenarioApplyResult? ApplyPanelScenario(TestbedScenario scenario)
    {
        try
        {
            var result = ScenarioApplier.Apply(scenario, scenario.Name ?? PanelScenarioName, null);
            ShowResult(result);
            return result;
        }
        catch (Exception ex)
        {
            ShowError(ex.Message);
            return null;
        }
    }

    // 시나리오 구역: 목록에서 고른 시나리오를 읽어 적용한다.
    private void OnApplyScenario(object? sender, RoutedEventArgs e)
    {
        if (ScenarioList.SelectedItem is not string name || name.Length == 0)
        {
            ResultText.Text = XkxkUi.Current.Localization.Get(ResultSelectKey);
            return;
        }

        try
        {
            var (scenario, _, sha256) = ScenarioLoader.Load(name);
            ShowResult(ScenarioApplier.Apply(scenario, name, sha256));
        }
        catch (Exception ex)
        {
            ShowError(ex.Message);
        }
    }

    // 시나리오 구역: 시나리오·패널로 바꾼 것을 모두 되돌린다.
    private void OnResetScenario(object? sender, RoutedEventArgs e)
    {
        try
        {
            var result = ScenarioUndo.ResetAll();
            ResultText.Text = XkxkUi.Current.Localization.Format(ResultResetKey, result.Undone, result.Errors.Count);
        }
        catch (Exception ex)
        {
            ShowError(ex.Message);
        }
    }

    /// <summary>적용 결과(이름·적용 수·오류 수)를 결과 칸에 보인다. 빠른 바꾸기 짝 파일도 이 도우미를 쓴다.</summary>
    private void ShowResult(ScenarioApplyResult result)
    {
        var count = result.Applied.Values.Sum();
        ResultText.Text = XkxkUi.Current.Localization.Format(ResultAppliedKey, result.Name ?? string.Empty, count, result.Errors.Count);
    }

    private void ShowError(string message) =>
        ResultText.Text = XkxkUi.Current.Localization.Format(ResultErrorKey, message);

    // 리소스에 든 시나리오 이름을 목록에 채운다(ui.select text= 로 고를 수 있게 문자열 항목).
    private void RefreshScenarios()
    {
        try
        {
            ScenarioList.ItemsSource = ScenarioLoader.List().Select(s => s.Name).ToList();
        }
        catch (Exception ex)
        {
            ShowError(ex.Message);
        }
    }

    private void RefreshTexts()
    {
        var loc = XkxkUi.Current.Localization;
        string T(string key) => loc.Get(KeyPrefix + key);

        HeaderText.Text = T("header");
        DescText.Text = T("desc");

        ScenariosSectionText.Text = T("section.scenarios");
        MenuSectionText.Text = T("section.menu");
        CommandSectionText.Text = T("section.command");
        WindowSectionText.Text = T("section.window");
        IconSectionText.Text = T("section.icon");
        DockSectionText.Text = T("section.dock");
        ThemeSectionText.Text = T("section.theme");
        FontSectionText.Text = T("section.font");
        StringSectionText.Text = T("section.string");

        MenuIdBox.PlaceholderText = T("label.menu.id");
        MenuParentBox.PlaceholderText = T("label.menu.parent");
        MenuCommandBox.PlaceholderText = T("label.menu.command");
        CommandIdBox.PlaceholderText = T("label.command.id");
        WindowIdBox.PlaceholderText = T("label.window.id");
        IconKeyBox.PlaceholderText = T("label.icon.key");
        IconPathBox.PlaceholderText = T("label.icon.path");
        DockIdBox.PlaceholderText = T("label.dock.id");
        FontSizeBox.PlaceholderText = T("label.font.size");
        StringKeyBox.PlaceholderText = T("label.string.key");
        StringValueBox.PlaceholderText = T("label.string.value");

        ApplyButton.Content = T("button.apply");
        ResetButton.Content = T("button.reset");
        AddMenuButton.Content = T("button.menu.add");
        RemoveMenuButton.Content = T("button.menu.remove");
        AddCommandButton.Content = T("button.command.add");
        AddWindowButton.Content = T("button.window.add");
        AddIconButton.Content = T("button.icon.add");
        AddDockButton.Content = T("button.dock.add");
        ApplyThemeButton.Content = T("button.theme.apply");
        ApplyFontButton.Content = T("button.font.apply");
        ApplyStringButton.Content = T("button.string.apply");
    }
}
