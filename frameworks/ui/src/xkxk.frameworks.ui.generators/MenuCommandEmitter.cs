// 명령·메뉴를 검사(id 중복·메뉴 참조)하고 등록 코드를 방출한다 — 다른 방출기가 함께 쓰는 문장 도우미도 둔다(부록 a20 §4.2·§4.3·§9.5)
using System.Collections.Generic;
using System.Collections.Immutable;
using System.Text;
using Microsoft.CodeAnalysis.CSharp;

namespace xkxk.frameworks.ui.generators;

/// <summary>
/// 메뉴·명령 등록 코드 방출기. 생성 코드는 손 코드 등록 표면(<c>IUiCommandRegistry.Add</c>·<c>IUiMenuRegistry.Add</c>)만 부른다(a20 §2).
/// 프레임워크 형식 이름은 문자열로만 쓴다(생성기는 프레임워크를 참조하지 않는다, a20 §6).
/// </summary>
internal static class MenuCommandEmitter
{
    internal const string Framework = "global::xkxk.frameworks.ui.shell.Framework.";

    /// <summary>명령·메뉴를 검사(id 중복·메뉴 참조)하고 <c>Register</c> 본문에 명령 전부 → 메뉴 전부 순서로 덧붙인다.</summary>
    public static void Emit(StringBuilder sb, List<ManifestCommand> commands, List<ManifestMenu> menus,
        ImmutableArray<ManifestDiagnostic>.Builder diagnostics)
    {
        var commandIds = CheckDuplicates(commands, c => c.Id, c => c.File, c => "commands[" + c.Index + "]", diagnostics);
        var menuIds = CheckDuplicates(menus, m => m.Id, m => m.File, m => "menus[" + m.Index + "]", diagnostics);
        foreach (var menu in menus)
        {
            var path = "menus[" + menu.Index + "]";
            CheckReference(menu, menu.CommandId, commandIds, path + ".commandId", "MissingCommandRef", diagnostics);
            CheckReference(menu, menu.Parent, menuIds, path + ".parent", "MissingMenuRef", diagnostics);
            CheckReference(menu, menu.InsertBefore, menuIds, path + ".order.before", "MissingMenuRef", diagnostics);
            CheckReference(menu, menu.InsertAfter, menuIds, path + ".order.after", "MissingMenuRef", diagnostics);
        }

        if (commands.Count > 0)
        {
            sb.Append("            var commands = context.Commands;\n");
        }
        foreach (var command in commands)
        {
            AppendCommand(sb, command);
        }
        if (menus.Count > 0)
        {
            sb.Append("            var menus = context.Menus;\n");
        }
        foreach (var menu in menus)
        {
            AppendMenu(sb, menu);
        }
    }

    private static void AppendCommand(StringBuilder sb, ManifestCommand c)
    {
        Open(sb, c.When, "commands", c.Id);
        Set(sb, "TitleKey", c.TitleKey);
        Set(sb, "Icon", c.IconKey);
        Set(sb, "Gesture", c.Gesture);
        Set(sb, "Category", c.Category);
        Set(sb, "DescriptionKey", c.DescriptionKey);
        Line(sb, "o.Execute = " + c.Execute + ";");
        if (c.CanExecute is not null)
        {
            Line(sb, "o.CanExecute = " + c.CanExecute + ";");
        }
        Close(sb, c.When);
    }

    private static void AppendMenu(StringBuilder sb, ManifestMenu m)
    {
        Open(sb, m.When, "menus", m.Id);
        Set(sb, "Parent", m.Parent);
        Line(sb, "o.Kind = " + Framework + "UiMenuItemKind." + m.Kind + ";");
        Set(sb, "CommandId", m.CommandId);
        Set(sb, "CommandParameter", m.CommandParameter);
        Set(sb, "TitleKey", m.TitleKey);
        Set(sb, "Icon", m.IconKey);
        Set(sb, "AutomationId", m.AutomationId);
        Set(sb, "InsertBefore", m.InsertBefore);
        Set(sb, "InsertAfter", m.InsertAfter);
        if (m.Visibility == ManifestVisibility.CommandRegistered)
        {
            Line(sb, "o.IsVisible = c => c.App.Commands.Contains(" + Expr(m.VisibleCommandId ?? m.CommandId!) + ");");
        }
        else if (m.Visibility == ManifestVisibility.Method)
        {
            Line(sb, "o.IsVisible = " + m.VisibleMethod + ";");
        }
        if (m.Mobile is { } mobile)
        {
            if (mobile.InDrawer is { } inDrawer)
            {
                Line(sb, "o.Mobile.InDrawer = " + (inDrawer ? "true" : "false") + ";");
            }
            if (mobile.Available is { } available)
            {
                Line(sb, "o.Mobile.Available = " + (available ? "true" : "false") + ";");
            }
            Set(sb, "Mobile.UnavailableReasonKey", mobile.UnavailableReasonKey);
            foreach (var covered in mobile.CoveredAutomationIds)
            {
                Line(sb, "o.Mobile.CoveredAutomationIds.Add(" + Expr(covered) + ");");
            }
        }
        Close(sb, m.When);
    }

    internal static void Open(StringBuilder sb, string? when, string registry, ManifestValue id)
    {
        if (when is not null)
        {
            sb.Append("#if ").Append(when).Append('\n');
        }
        sb.Append("            ").Append(registry).Append(".Add(").Append(Expr(id)).Append(", o =>\n            {\n");
    }

    internal static void Close(StringBuilder sb, string? when)
    {
        sb.Append("            });\n");
        if (when is not null)
        {
            sb.Append("#endif\n");
        }
    }

    internal static void Set(StringBuilder sb, string property, ManifestValue? value)
    {
        if (value is not null)
        {
            Line(sb, "o." + property + " = " + Expr(value) + ";");
        }
    }

    internal static void Line(StringBuilder sb, string text) => sb.Append("                ").Append(text).Append('\n');

    /// <summary>기호 참조는 그대로, 리터럴은 이스케이프한 C# 문자열 리터럴로 쓴다.</summary>
    internal static string Expr(ManifestValue value) =>
        value.IsSymbol ? value.Text : SymbolDisplay.FormatLiteral(value.Text, quote: true);

    internal static HashSet<string> CheckDuplicates<T>(List<T> items, System.Func<T, ManifestValue> id, System.Func<T, string> file,
        System.Func<T, string> path, ImmutableArray<ManifestDiagnostic>.Builder diagnostics)
    {
        var seen = new Dictionary<string, T>();
        foreach (var item in items)
        {
            var key = id(item).Key;
            if (seen.TryGetValue(key, out var first))
            {
                diagnostics.Add(new ManifestDiagnostic("XKUIGEN005", file(item), 0, 0,
                    "DuplicateId", Args(path(item), key, file(first), path(first))));
            }
            else
            {
                seen.Add(key, item);
            }
        }
        return new HashSet<string>(seen.Keys);
    }

    internal static EquatableArray<string> Args(params string[] args) => new(ImmutableArray.Create(args));

    private static void CheckReference(ManifestMenu menu, ManifestValue? target, HashSet<string> known, string path, string key,
        ImmutableArray<ManifestDiagnostic>.Builder diagnostics)
    {
        if (target is null || target.IsSymbol || known.Contains(target.Key))
        {
            return;
        }
        diagnostics.Add(new ManifestDiagnostic("XKUIGEN006", menu.File, 0, 0,
            key, Args(path, target.Text)));
    }
}
