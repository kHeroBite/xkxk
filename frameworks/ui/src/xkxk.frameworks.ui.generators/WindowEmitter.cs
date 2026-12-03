// 창 선언을 IUiWindowRegistry.Add 또는 강타입 UiWindowViewRegistration.Register 호출로 방출한다(부록 a20 §9.2·§9.5)
using System.Collections.Generic;
using System.Collections.Immutable;
using System.Text;

namespace xkxk.frameworks.ui.generators;

/// <summary>
/// 창 등록 코드 방출기. 적은 옵션만 대입하고(기본값 대입 생략과 같다), <c>view</c> 항목은 확장 메서드를
/// 정적 호출 꼴로 내 생성 파일 using 을 늘리지 않는다(a20 §9.2). 리플렉션은 쓰지 않는다(a20 §9.8).
/// </summary>
internal static class WindowEmitter
{
    private const string ViewRegistration = "global::xkxk.frameworks.ui.views.Windows.UiWindowViewRegistration.Register";

    /// <summary>창 id 중복을 검사하고 <c>Register</c> 본문에 선언 순서대로 덧붙인다.</summary>
    public static void Emit(StringBuilder sb, List<ManifestWindow> windows, ImmutableArray<ManifestDiagnostic>.Builder diagnostics)
    {
        MenuCommandEmitter.CheckDuplicates(windows, w => w.Id, w => w.File, w => "windows[" + w.Index + "]", diagnostics);
        if (windows.Count == 0)
        {
            return;
        }
        sb.Append("            var windows = context.Windows;\n");
        foreach (var window in windows)
        {
            Append(sb, window);
        }
    }

    private static void Append(StringBuilder sb, ManifestWindow w)
    {
        if (w.When is not null)
        {
            sb.Append("#if ").Append(w.When).Append('\n');
        }
        var id = MenuCommandEmitter.Expr(w.Id);
        if (w.View is null)
        {
            sb.Append("            windows.Add(").Append(id).Append(", o =>\n            {\n");
        }
        else
        {
            var typeArgs = w.ViewModel + ", " + w.View + (w.Args is null ? string.Empty : ", " + w.Args);
            sb.Append("            ").Append(ViewRegistration).Append('<').Append(typeArgs).Append(">(windows, ")
              .Append(id).Append(", o =>\n            {\n");
        }

        MenuCommandEmitter.Set(sb, "TitleKey", w.TitleKey);
        MenuCommandEmitter.Set(sb, "Title", w.Title);
        MenuCommandEmitter.Set(sb, "DescriptionKey", w.DescriptionKey);
        MenuCommandEmitter.Set(sb, "Icon", w.IconKey);
        MenuCommandEmitter.Set(sb, "Category", w.Category);
        if (w.Placement is not null)
        {
            MenuCommandEmitter.Line(sb, "o.Placement = " + MenuCommandEmitter.Framework + "UiWindowPlacement." + w.Placement + ";");
        }
        Bool(sb, "AllowDuplicate", w.AllowDuplicate);
        if (w.Prewarm is not null)
        {
            MenuCommandEmitter.Line(sb, "o.Prewarm = " + MenuCommandEmitter.Framework + "UiWindowPrewarm." + w.Prewarm + ";");
        }
        foreach (var alias in w.Aliases)
        {
            MenuCommandEmitter.Line(sb, "o.Aliases.Add(" + MenuCommandEmitter.Expr(alias) + ");");
        }
        Bool(sb, "Replace", w.Replace);
        // 강타입 등록은 CreateContent 를 등록 쪽이 채운다(a11)
        if (w.Content is not null)
        {
            MenuCommandEmitter.Line(sb, "o.CreateContent = _ => new " + w.Content + "();");
        }
        else if (w.CreateContent is not null)
        {
            MenuCommandEmitter.Line(sb, "o.CreateContent = " + w.CreateContent + ";");
        }

        sb.Append("            }");
        if (w.CreateViewModel is not null)
        {
            sb.Append(", ").Append(w.CreateViewModel);
        }
        sb.Append(");\n");
        if (w.When is not null)
        {
            sb.Append("#endif\n");
        }
    }

    private static void Bool(StringBuilder sb, string property, bool? value)
    {
        if (value is { } v)
        {
            MenuCommandEmitter.Line(sb, "o." + property + " = " + (v ? "true" : "false") + ";");
        }
    }
}
