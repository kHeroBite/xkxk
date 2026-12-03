// 아이콘 명시 선언을 IUiIconRegistry.Add 호출로 방출한다(부록 a20 §9.3·§9.5)
using System.Collections.Generic;
using System.Collections.Immutable;
using System.Text;

namespace xkxk.frameworks.ui.generators;

/// <summary>아이콘 등록 코드 방출기. 그림 원천(pathData·resourceKey) 하나는 리더가 이미 검사했다(XKUIGEN007).</summary>
internal static class IconEmitter
{
    /// <summary>아이콘 키 중복을 검사하고 <c>Register</c> 본문에 선언 순서대로 덧붙인다.</summary>
    public static void Emit(StringBuilder sb, List<ManifestIcon> icons, ImmutableArray<ManifestDiagnostic>.Builder diagnostics)
    {
        MenuCommandEmitter.CheckDuplicates(icons, i => i.Key, i => i.File, i => "icons[" + i.Index + "]", diagnostics);
        if (icons.Count == 0)
        {
            return;
        }
        sb.Append("            var icons = context.Icons;\n");
        foreach (var icon in icons)
        {
            MenuCommandEmitter.Open(sb, icon.When, "icons", icon.Key);
            MenuCommandEmitter.Set(sb, "PathData", icon.PathData);
            MenuCommandEmitter.Set(sb, "ResourceKey", icon.ResourceKey);
            MenuCommandEmitter.Set(sb, "Description", icon.Description);
            if (icon.Replace is { } replace)
            {
                MenuCommandEmitter.Line(sb, "o.Replace = " + (replace ? "true" : "false") + ";");
            }
            MenuCommandEmitter.Close(sb, icon.When);
        }
    }
}
