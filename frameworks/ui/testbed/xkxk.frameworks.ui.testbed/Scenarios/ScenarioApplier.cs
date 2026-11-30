// 시나리오를 공개 레지스트리에 정해진 순서로 적용하고 섹션별 오류·진단·되돌리기를 남기는 적용기(B15 D5)
using System;
using System.Collections.Generic;
using System.Diagnostics;
using Avalonia.Automation;
using Avalonia.Controls;
using xkxk.frameworks.ui.shell.Docking;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.testbed.Scenarios;

/// <summary>
/// 시나리오 적용기다. UI 스레드에서 부른다. 순서는 strings → icons → commands → windows → menus → docks → theme → fonts → run → open 이다.
/// </summary>
/// <remarks>
/// <para>항목 하나가 실패(레지스트리 Add false·예외·없는 테마)하면 errors 에 남기고 다음 항목을 계속한다.</para>
/// <para>문구·테마·글꼴은 partial 짝 파일(ScenarioApplier.Look.cs)이 맡는다.</para>
/// </remarks>
public static partial class ScenarioApplier
{
    /// <summary>시나리오 하나를 적용한다.</summary>
    /// <param name="scenario">적용할 시나리오. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <param name="name">기록할 이름(없으면 시나리오의 name).</param>
    /// <param name="sha256">원본 바이트 sha256(없으면 null).</param>
    public static ScenarioApplyResult Apply(TestbedScenario scenario, string? name, string? sha256)
    {
        ArgumentNullException.ThrowIfNull(scenario);
        var app = XkxkUi.Current;
        var watch = Stopwatch.StartNew();
        var result = new ScenarioApplyResult(name ?? scenario.Name, sha256);
        var diagBefore = app.Diagnostics.Entries.Count;

        Section(result, "strings", scenario.Strings, s => ApplyStrings(s, result));
        Each(result, "icons", scenario.Icons, i => i.Key, i => AddIcon(app, i));
        Each(result, "commands", scenario.Commands, c => c.Id, c => AddCommand(app, c));
        Each(result, "windows", scenario.Windows, w => w.Id, w => AddWindow(app, w));
        Each(result, "menus", scenario.Menus, m => m.Id, m => ApplyMenu(app, m, result));
        Each(result, "docks", scenario.Docks, d => d.Id, d => AddDock(app, d));
        Section(result, "theme", scenario.Theme, t => ApplyTheme(t, result));
        Section(result, "fonts", scenario.Fonts, f => ApplyFonts(f, result));
        Each(result, "run", scenario.Run, id => id, id => Run(app, id));
        Each(result, "open", scenario.Open, id => id, id => Open(app, id));

        var entries = app.Diagnostics.Entries;
        for (var i = diagBefore; i < entries.Count; i++)
        {
            result.DiagnosticList.Add(entries[i]);
        }

        result.Ms = watch.Elapsed.TotalMilliseconds;
        ScenarioUndo.RecordApply(result.Name, scenario, result);
        return result;
    }

    /// <summary>단일 섹션(strings·theme·fonts)을 예외 보호 아래 적용한다. null 이면 건너뛴다.</summary>
    private static void Section<T>(ScenarioApplyResult result, string section, T? value, Action<T> apply)
        where T : class
    {
        if (value is null) { return; }

        try
        {
            apply(value);
        }
        catch (Exception ex)
        {
            result.AddError(section, null, ex.Message);
        }
    }

    /// <summary>목록 섹션의 항목마다 적용한다. 처리기가 null 을 돌려주면 성공으로 세고, 문자열이면 그 내용으로 오류를 남긴다.</summary>
    private static void Each<T>(ScenarioApplyResult result, string section, List<T>? items,
        Func<T, string?> idOf, Func<T, string?> apply)
    {
        if (items is null) { return; }

        foreach (var item in items)
        {
            var id = item is null ? null : idOf(item);
            try
            {
                var error = item is null ? "null item" : string.IsNullOrWhiteSpace(id) ? "missing id" : apply(item);
                if (error is null) { result.Count(section); }
                else { result.AddError(section, id, error); }
            }
            catch (Exception ex)
            {
                result.AddError(section, id, ex.Message);
            }
        }
    }

    /// <summary>아이콘을 명시 등록한다. path 가 M·m 으로 시작하면 SVG 경로 데이터, 아니면 리소스 키로 본다.</summary>
    private static string? AddIcon(IUiAppContext app, ScenarioIcon icon)
    {
        var key = icon.Key!;
        var path = icon.Path?.Trim();
        if (string.IsNullOrEmpty(path)) { return "missing path"; }

        var isPathData = path[0] == 'M' || path[0] == 'm';
        if (!app.Icons.Add(key, o =>
            {
                if (isPathData) { o.PathData = path; } else { o.ResourceKey = path; }
            }))
        {
            return "icons.add returned false";
        }

        ScenarioUndo.Push("icons", key, () => app.Icons.Remove(key));
        return null;
    }

    /// <summary>명령을 등록한다. action 생략·count 는 실행 횟수만 세고 open:&lt;창 ID&gt; 는 그 창을 연다.</summary>
    private static string? AddCommand(IUiAppContext app, ScenarioCommand command)
    {
        var id = command.Id!;
        var action = command.Action?.Trim();
        string? openId = null;
        if (!string.IsNullOrEmpty(action) && action != "count")
        {
            if (!action.StartsWith("open:", StringComparison.Ordinal) || action.Length <= 5) { return "unknown action: " + action; }

            openId = action.Substring(5);
        }

        var added = app.Commands.Add(id, o =>
        {
            o.TitleKey = command.TitleKey;
            o.Title = command.Title ?? (command.TitleKey is null ? id : null);
            o.Icon = command.Icon;
            o.Gesture = command.Gesture;
            o.Execute = ctx =>
            {
                ScenarioUndo.CountRun(id);
                if (openId is not null) { Open(XkxkUi.Current, openId); }
            };
        });
        if (!added) { return "commands.add returned false"; }

        ScenarioUndo.Push("commands", id, () => app.Commands.Remove(id));
        return null;
    }

    /// <summary>창을 등록한다. 내용은 textKey(있으면 사전 값) 아니면 text 를 보이는 TextBlock 이다.</summary>
    private static string? AddWindow(IUiAppContext app, ScenarioWindow window)
    {
        var id = window.Id!;
        var added = app.Windows.Add(id, o =>
        {
            o.TitleKey = window.TitleKey;
            o.Title = window.Title ?? (window.TitleKey is null ? id : null);
            o.Icon = window.Icon;
            o.AllowDuplicate = window.AllowDuplicate ?? false;
            o.CreateContent = _ => CreateText("scenario.window." + id, window.TextKey, window.Text);
        });
        if (!added) { return "windows.add returned false"; }

        ScenarioUndo.Push("windows", id, () => app.Windows.Remove(id));
        return null;
    }

    /// <summary>메뉴 항목을 더하거나(add) 숨기거나(hide) 제거한다(remove).</summary>
    private static string? ApplyMenu(IUiAppContext app, ScenarioMenu menu, ScenarioApplyResult result)
    {
        var id = menu.Id!;
        var menus = app.Menus;
        switch (menu.Op ?? "add")
        {
            case "add":
                if (!menus.Add(id, o =>
                    {
                        o.Parent = menu.Parent;
                        o.Kind = menu.Command is null ? UiMenuItemKind.Submenu : UiMenuItemKind.Command;
                        o.CommandId = menu.Command;
                        o.TitleKey = menu.TitleKey;
                        o.Title = menu.Title ?? (menu.TitleKey is null ? id : null);
                        o.Icon = menu.Icon;
                        o.InsertAfter = menu.InsertAfter;
                        o.InsertBefore = menu.InsertBefore;
                    }))
                {
                    return "menus.add returned false";
                }

                ScenarioUndo.Push("menus", id, () => menus.Remove(id));
                return null;
            case "hide":
                var wasHidden = menus.TryGet(id, out var shown) && shown.IsHidden;
                if (!menus.SetHidden(id, true)) { return "menus.setHidden returned false"; }

                if (!wasHidden) { ScenarioUndo.Push("menus", id, () => menus.SetHidden(id, false)); }

                return null;
            case "remove":
                if (!menus.TryGet(id, out var def)) { return "menu not found"; }

                var hasChildren = menus.GetChildren(id).Count > 0;
                if (!menus.Remove(id)) { return "menus.remove returned false"; }

                if (hasChildren) { result.UndoUnavailable.Add("menus.remove:" + id); }
                else
                {
                    UiMenuItemDefinition d = def;
                    ScenarioUndo.Push("menus", id, () => menus.Add(id, o =>
                    {
                        o.Parent = d.Parent;
                        o.Kind = d.Kind;
                        o.CommandId = d.CommandId;
                        o.CommandParameter = d.CommandParameter;
                        o.TitleKey = d.TitleKey;
                        o.Title = d.Title;
                        o.Icon = d.Icon;
                        o.Section = d.Section;
                    }));
                }

                return null;
            default:
                return "unknown op: " + menu.Op;
        }
    }

    /// <summary>독 패널을 등록한다(레이아웃 생성 뒤면 다음 초기화에 반영 — XKUI0904).</summary>
    private static string? AddDock(IUiAppContext app, ScenarioDock dock)
    {
        var id = dock.Id!;
        var side = UiDockSide.Left;
        if (!string.IsNullOrEmpty(dock.Side) && !Enum.TryParse(dock.Side, true, out side)) { return "unknown side: " + dock.Side; }

        var added = app.DockPanels.AddPanel(id, o =>
        {
            o.TitleKey = dock.TitleKey;
            o.Title = dock.Title ?? (dock.TitleKey is null ? id : null);
            o.Side = side;
            o.CreateContent = _ => CreateText("scenario.dock." + id, dock.TextKey, dock.Text);
        });
        if (!added) { return "dockPanels.addPanel returned false"; }

        ScenarioUndo.Push("docks", id, () => app.DockPanels.Remove(id));
        return null;
    }

    /// <summary>명령을 실행한다.</summary>
    private static string? Run(IUiAppContext app, string id) =>
        app.Commands.Execute(id) ? null : "commands.execute returned false";

    /// <summary>창을 연다(open 섹션·action open: 공통). 새로 생긴 문서만 되돌리기(닫기)에 쌓는다 — 이미 열려 있던 문서는 닫지 않는다.</summary>
    private static string? Open(IUiAppContext app, string id)
    {
        var maybeShell = app.Shell;
        var before = maybeShell is null ? Array.Empty<PocDocument>() : new List<PocDocument>(maybeShell.Documents).ToArray();
        if (!app.Windows.Open(id)) { return "windows.open returned false"; }

        if (maybeShell is null) { return null; }

        IShellCommands shell = maybeShell;

        foreach (var doc in shell.Documents)
        {
            if (ScenarioUndo.Contains(before, doc)) { continue; }

            ScenarioUndo.TrackOpened(doc);
            var opened = doc;
            ScenarioUndo.Push("open", id, () =>
            {
                if (ScenarioUndo.Contains(shell.Documents, opened)) { shell.CloseDocument(opened); }
            });
        }

        return null;
    }

    /// <summary>AutomationId 를 단 TextBlock 을 만든다. textKey 가 있으면 사전 값, 아니면 text 다.</summary>
    private static Control CreateText(string automationId, string? textKey, string? text)
    {
        var block = new TextBlock
        {
            Text = textKey is null ? text ?? string.Empty : XkxkUi.Current.Localization.Get(textKey),
        };
        AutomationProperties.SetAutomationId(block, automationId);
        return block;
    }
}
