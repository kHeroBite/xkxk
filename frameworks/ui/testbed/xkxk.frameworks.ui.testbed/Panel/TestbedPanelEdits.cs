// 시험대 설정 패널의 빠른 바꾸기 처리기 9개 — 입력값으로 작은 시나리오를 만들어 ScenarioApplier 로 적용(B15 D12·D13)
using System;
using System.Collections.Generic;
using System.Globalization;
using Avalonia.Controls;
using Avalonia.Interactivity;
using xkxk.frameworks.ui.shell.Framework;
using xkxk.frameworks.ui.testbed.Scenarios;

namespace xkxk.frameworks.ui.testbed.Panel;

/// <summary>
/// 설정 패널의 빠른 바꾸기 구역(메뉴·명령·창·아이콘·독·테마·글꼴·문구)이다.
/// </summary>
/// <remarks>
/// <para>모든 바꾸기는 입력값으로 작은 <see cref="TestbedScenario"/> 를 만들어 <see cref="ScenarioApplier.Apply"/> 로 보낸다(단일 경로).
/// 되돌리기는 시나리오와 같은 <see cref="ScenarioUndo"/> 스택이라 패널의 되돌리기 버튼이 함께 되돌린다.</para>
/// <para>화면 문구는 사전 키만 쓴다. 입력 누락·숫자 오류는 적용하지 않고 결과 칸에 사전 문구만 보인다.</para>
/// </remarks>
public partial class TestbedPanelView
{
    private const string MissingKey = "testbed.panel.quick.missing";
    private const string NumberKey = "testbed.panel.quick.number";
    private const string ThemeKey = "testbed.panel.quick.theme";
    private const string DefaultMenuParent = "xkxk.file";

    /// <summary>메뉴 항목을 더한다. 부모가 비면 파일 메뉴 아래, 명령이 비면 하위 메뉴로 더한다.</summary>
    private void OnAddMenu(object? sender, RoutedEventArgs e)
    {
        var id = Input(MenuIdBox);
        if (id is null) { ShowQuickError(MissingKey); return; }

        var scenario = new TestbedScenario();
        scenario.Menus.Add(new ScenarioMenu
        {
            Id = id,
            Op = "add",
            Parent = Input(MenuParentBox) ?? DefaultMenuParent,
            Command = Input(MenuCommandBox),
        });
        ApplyQuick(scenario);
    }

    /// <summary>메뉴 항목을 제거한다(셸 기본 항목은 레지스트리가 거부해 오류로 보인다).</summary>
    private void OnRemoveMenu(object? sender, RoutedEventArgs e)
    {
        var id = Input(MenuIdBox);
        if (id is null) { ShowQuickError(MissingKey); return; }

        var scenario = new TestbedScenario();
        scenario.Menus.Add(new ScenarioMenu { Id = id, Op = "remove" });
        ApplyQuick(scenario);
    }

    /// <summary>실행 횟수만 세는 명령을 등록한다.</summary>
    private void OnAddCommand(object? sender, RoutedEventArgs e)
    {
        var id = Input(CommandIdBox);
        if (id is null) { ShowQuickError(MissingKey); return; }

        var scenario = new TestbedScenario();
        scenario.Commands.Add(new ScenarioCommand { Id = id, Action = "count" });
        ApplyQuick(scenario);
    }

    /// <summary>창을 등록하고 바로 연다. 내용은 창 ID 를 보이는 TextBlock 이다.</summary>
    private void OnAddWindow(object? sender, RoutedEventArgs e)
    {
        var id = Input(WindowIdBox);
        if (id is null) { ShowQuickError(MissingKey); return; }

        var scenario = new TestbedScenario();
        scenario.Windows.Add(new ScenarioWindow { Id = id, Text = id });
        scenario.Open.Add(id);
        ApplyQuick(scenario);
    }

    /// <summary>아이콘을 명시 등록한다. 경로가 M·m 으로 시작하면 경로 데이터, 아니면 리소스 키다.</summary>
    private void OnAddIcon(object? sender, RoutedEventArgs e)
    {
        var key = Input(IconKeyBox);
        var path = Input(IconPathBox);
        if (key is null || path is null) { ShowQuickError(MissingKey); return; }

        var scenario = new TestbedScenario();
        scenario.Icons.Add(new ScenarioIcon { Key = key, Path = path });
        ApplyQuick(scenario);
    }

    /// <summary>독 패널을 등록한다(레이아웃 생성 뒤라 다음 초기화에 반영 — XKUI0904).</summary>
    private void OnAddDock(object? sender, RoutedEventArgs e)
    {
        var id = Input(DockIdBox);
        if (id is null) { ShowQuickError(MissingKey); return; }

        var scenario = new TestbedScenario();
        scenario.Docks.Add(new ScenarioDock { Id = id, Text = id });
        ApplyQuick(scenario);
    }

    /// <summary>고른 테마를 적용한다.</summary>
    private void OnApplyTheme(object? sender, RoutedEventArgs e)
    {
        var themeId = SelectedThemeId();
        if (themeId is null) { ShowQuickError(ThemeKey); return; }

        var scenario = new TestbedScenario { Theme = new ScenarioTheme { ThemeId = themeId } };
        ApplyQuick(scenario);
    }

    /// <summary>기본 글꼴 크기를 바꾼다. 숫자가 아니면 적용하지 않는다(범위 보정은 설정의 기존 규칙 그대로).</summary>
    private void OnApplyFont(object? sender, RoutedEventArgs e)
    {
        var text = Input(FontSizeBox);
        if (text is null) { ShowQuickError(MissingKey); return; }

        if (!double.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out var size)
            || double.IsNaN(size) || double.IsInfinity(size))
        {
            ShowQuickError(NumberKey);
            return;
        }

        var scenario = new TestbedScenario { Fonts = new ScenarioFonts { BaseFontSize = size } };
        ApplyQuick(scenario);
    }

    /// <summary>현재 언어의 문구 하나를 덮어쓴다(값은 빈 문자열도 허용, 키는 필수).</summary>
    private void OnApplyString(object? sender, RoutedEventArgs e)
    {
        var key = Input(StringKeyBox);
        if (key is null) { ShowQuickError(MissingKey); return; }

        var value = StringValueBox.Text ?? string.Empty;
        var language = XkxkUi.Current.Localization.Language;
        var strings = new ScenarioStrings();
        strings.Override[language] = new Dictionary<string, string>(StringComparer.Ordinal) { [key] = value };
        var scenario = new TestbedScenario { Strings = strings };
        ApplyQuick(scenario);
    }

    /// <summary>테마 콤보를 등록된 테마 ID(문자열 항목 — ui.select text= 로 고를 수 있다)로 채우고 지금 테마를 고른다.</summary>
    partial void OnEditsInitialized()
    {
        var app = XkxkUi.Current;
        var ids = new List<string>();
        foreach (var theme in app.Themes.Themes)
        {
            if (!string.IsNullOrEmpty(theme.Id)) { ids.Add(theme.Id); }
        }

        ThemeCombo.ItemsSource = ids;
        var current = ids.IndexOf(app.Settings.ThemeId ?? string.Empty);
        if (current >= 0) { ThemeCombo.SelectedIndex = current; }
    }

    /// <summary>작은 시나리오에 형식 이름을 붙여 공용 도우미(ApplyPanelScenario — 결과 표시·예외 보호)로 적용한다.</summary>
    private void ApplyQuick(TestbedScenario scenario)
    {
        scenario.Schema = TestbedScenario.SchemaId;
        ApplyPanelScenario(scenario);
    }

    /// <summary>입력 누락·숫자 오류 같은 패널 쪽 오류를 사전 문구로 보인다.</summary>
    private void ShowQuickError(string key)
    {
        ResultText.Text = XkxkUi.Current.Localization.Get(key);
    }

    /// <summary>입력 칸 값을 앞뒤 공백을 지워 돌려준다. 비었으면 null 이다.</summary>
    private static string? Input(TextBox? box)
    {
        var text = box?.Text?.Trim();
        return string.IsNullOrEmpty(text) ? null : text;
    }

    /// <summary>테마 콤보에서 고른 테마 ID 다. 항목이 문자열이면 그대로, ComboBoxItem 이면 Tag 아니면 Content 문자열이다.</summary>
    private string? SelectedThemeId()
    {
        var selected = ThemeCombo.SelectedItem;
        var id = selected switch
        {
            string s => s,
            ComboBoxItem item => item.Tag as string ?? item.Content as string,
            _ => null,
        };
        id = id?.Trim();
        return string.IsNullOrEmpty(id) ? null : id;
    }
}
