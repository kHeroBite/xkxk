// 문구 원천 선언을 IUiLocalizationRegistry 의 AddJson·AddDictionary·AddLanguage·Override 호출로 방출한다(부록 a20 §9.4·§9.5)
using System.Collections.Generic;
using System.Text;

namespace xkxk.frameworks.ui.generators;

/// <summary>문구 등록 코드 방출기. 병합은 먼저 등록한 키가 이기므로 배열 순서를 그대로 지킨다(a13).</summary>
internal static class StringEmitter
{
    /// <summary><c>Register</c> 본문에 문구 원천을 선언 순서대로 덧붙인다.</summary>
    public static void Emit(StringBuilder sb, List<ManifestString> strings)
    {
        if (strings.Count == 0)
        {
            return;
        }
        sb.Append("            var localization = context.Localization;\n");
        foreach (var item in strings)
        {
            if (item.When is not null)
            {
                sb.Append("#if ").Append(item.When).Append('\n');
            }
            sb.Append("            localization.");
            switch (item.Kind)
            {
                case "json":
                    sb.Append("AddJson(").Append(MenuCommandEmitter.Expr(item.Pattern!)).Append(");\n");
                    break;
                case "dictionary":
                    sb.Append("AddDictionary(").Append(MenuCommandEmitter.Expr(item.Language!))
                      .Append(", new global::System.Collections.Generic.Dictionary<string, string>\n            {\n");
                    foreach (var entry in item.Entries)
                    {
                        MenuCommandEmitter.Line(sb, "{ " + MenuCommandEmitter.Expr(entry.Key) + ", "
                            + MenuCommandEmitter.Expr(entry.Value) + " },");
                    }
                    sb.Append("            });\n");
                    break;
                case "language":
                    sb.Append("AddLanguage(new ").Append(MenuCommandEmitter.Framework).Append("UiLanguage(")
                      .Append(MenuCommandEmitter.Expr(item.Language!)).Append(", ").Append(MenuCommandEmitter.Expr(item.Value!))
                      .Append("));\n");
                    break;
                default:
                    sb.Append("Override(").Append(MenuCommandEmitter.Expr(item.Language!)).Append(", ")
                      .Append(MenuCommandEmitter.Expr(item.Key!)).Append(", ").Append(MenuCommandEmitter.Expr(item.Value!))
                      .Append(");\n");
                    break;
            }
            if (item.When is not null)
            {
                sb.Append("#endif\n");
            }
        }
    }
}
