// MCP 도구 get_api — 형식·멤버 이름으로 공개 API 명세 절(docs/api 생성물)과 출시(Shipped) 여부를 돌려준다(부록 a21 §6.4)
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Linq;
using System.Text.RegularExpressions;
using ModelContextProtocol.Server;
using xkxk.frameworks.ui.mcp.Data;

namespace xkxk.frameworks.ui.mcp.Tools;

/// <summary>get_api 결과.</summary>
internal sealed record ApiLookup(
    string Name,
    bool Found,
    string? Doc,
    string? Heading,
    string? Section,
    IReadOnlyList<string> MemberRows,
    bool Shipped,
    IReadOnlyList<string> ShippedLines,
    IReadOnlyList<string> Packages,
    IReadOnlyList<string> Candidates);

[McpServerToolType]
public static class ApiTools
{
    private const int MaxShippedLines = 20;

    /// <summary>공개 API 명세 조회 도구.</summary>
    [McpServerTool(Name = "get_api", ReadOnly = true, Idempotent = true, OpenWorld = false)]
    [Description("별별UI 공개 API 명세에서 형식 또는 멤버를 찾는다. 이름은 형식(예 IUiCommandRegistry), 전체 이름(xkxk.frameworks.ui.shell.Framework.UiCommandOptions), 형식.멤버(UiCommandOptions.Title) 중 하나다. 결과는 {name, found, doc, heading, section, member_rows, shipped, shipped_lines, packages, candidates} JSON 이다.")]
    public static string GetApi(
        [Description("형식·멤버 이름. 예: IUiCommandRegistry, UiCommandOptions.Title")] string name)
        => ToolJson.Serialize(Lookup(name));

    /// <summary>조회 본체(자체 확인에서도 쓴다).</summary>
    internal static ApiLookup Lookup(string name)
    {
        var query = (name ?? string.Empty).Trim().Replace("global::", string.Empty, StringComparison.Ordinal);
        var empty = Array.Empty<string>();
        if (query.Length == 0)
        {
            return new ApiLookup(query, false, null, null, null, empty, false, empty, empty, empty);
        }

        // 형식 이름과 멤버 이름을 가른다: 마지막 조각이 형식 절 제목이면 형식, 아니면 끝에서 둘째 조각을 형식으로 본다
        var parts = query.Split('.');
        var typeName = parts[^1];
        string? member = null;
        var section = FindSection(typeName);
        if (section is null && parts.Length >= 2)
        {
            typeName = parts[^2];
            member = parts[^1];
            section = FindSection(typeName);
        }

        var shippedLines = FindShipped(typeName, member, out var packages);
        if (section is null)
        {
            return new ApiLookup(query, false, null, null, null, empty, shippedLines.Count > 0,
                shippedLines, packages, Candidates(query));
        }

        var (doc, heading, body) = section.Value;
        var rows = member is null
            ? (IReadOnlyList<string>)empty
            : body.Split('\n')
                .Where(l => l.StartsWith("| `" + member + "`", StringComparison.Ordinal))
                .ToList();
        var found = member is null || rows.Count > 0;
        return new ApiLookup(query, found, doc, heading, body, rows, shippedLines.Count > 0,
            shippedLines, packages, found ? empty : Candidates(member ?? typeName));
    }

    /// <summary><c>## 형식</c> 절을 찾는다. 제목의 제네릭 표기(\&lt;T\&gt;)는 떼고 비교한다.</summary>
    private static (string Doc, string Heading, string Body)? FindSection(string typeName)
    {
        foreach (var doc in EmbeddedDocs.ApiDocs)
        {
            for (var i = 0; i < doc.Lines.Length; i++)
            {
                var line = doc.Lines[i];
                if (!line.StartsWith("## ", StringComparison.Ordinal))
                {
                    continue;
                }
                var heading = line.Substring(3).Trim();
                if (!string.Equals(StripGeneric(heading), StripGeneric(typeName), StringComparison.Ordinal))
                {
                    continue;
                }
                var end = i + 1;
                while (end < doc.Lines.Length && !doc.Lines[end].StartsWith("## ", StringComparison.Ordinal))
                {
                    end++;
                }
                var body = string.Join("\n", doc.Lines.Skip(i).Take(end - i)).TrimEnd();
                return (doc.Key.Substring("docs/".Length), heading, body);
            }
        }
        return null;
    }

    private static string StripGeneric(string value)
    {
        var s = value.Replace("\\", string.Empty, StringComparison.Ordinal);
        var lt = s.IndexOfAny(new[] { '<', '`' });
        return lt >= 0 ? s.Substring(0, lt) : s;
    }

    /// <summary>PublicAPI.Shipped.txt 에서 형식(·멤버) 이름이 낱말로 들어간 줄을 모은다.</summary>
    private static IReadOnlyList<string> FindShipped(string typeName, string? member, out IReadOnlyList<string> packages)
    {
        var bare = Regex.Escape(StripGeneric(typeName));
        var pattern = member is null
            ? new Regex(@"(^|[\s.])" + bare + @"([.\s(<`\[]|$)", RegexOptions.CultureInvariant)
            : new Regex(@"(^|[\s.])" + bare + @"(<[^>]*>)?\." + Regex.Escape(member) + @"([.\s(<`\[]|$)", RegexOptions.CultureInvariant);
        var lines = new List<string>();
        var pkgs = new SortedSet<string>(StringComparer.Ordinal);
        foreach (var file in EmbeddedDocs.PublicApi)
        {
            foreach (var line in file.Lines)
            {
                if (line.StartsWith("#", StringComparison.Ordinal) || !pattern.IsMatch(line))
                {
                    continue;
                }
                // 키 = publicapi/<프로젝트>/PublicAPI.Shipped.txt
                var segs = file.Key.Split('/');
                if (segs.Length >= 3)
                {
                    pkgs.Add(segs[1]);
                }
                if (lines.Count < MaxShippedLines)
                {
                    lines.Add(line.Trim());
                }
            }
        }
        packages = pkgs.ToList();
        return lines;
    }

    /// <summary>찾지 못했을 때 제목에 이름 일부가 들어간 절을 후보로 준다(최대 10).</summary>
    private static IReadOnlyList<string> Candidates(string query)
    {
        var key = StripGeneric(query.Split('.')[^1]);
        if (key.Length == 0)
        {
            return Array.Empty<string>();
        }
        return EmbeddedDocs.ApiDocs
            .SelectMany(d => d.Lines.Where(l => l.StartsWith("## ", StringComparison.Ordinal)).Select(l => l.Substring(3).Trim()))
            .Where(h => h.Contains(key, StringComparison.OrdinalIgnoreCase)
                        || key.Contains(StripGeneric(h), StringComparison.OrdinalIgnoreCase) && StripGeneric(h).Length >= 4)
            .Distinct(StringComparer.Ordinal)
            .Take(10)
            .ToList();
    }
}
