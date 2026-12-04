// MCP 도구 search_docs — 패키지 안 임베디드 소비자 문서(docs/**/*.md)를 낱말로 찾는다(부록 a21 §6.4)
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Linq;
using System.Text.Encodings.Web;
using System.Text.Json;
using ModelContextProtocol.Server;
using xkxk.frameworks.ui.mcp.Data;

namespace xkxk.frameworks.ui.mcp.Tools;

/// <summary>도구 결과 JSON 직렬화 설정(한글을 이스케이프하지 않는다). 모든 도구가 같은 설정을 쓴다.</summary>
internal static class ToolJson
{
    public static readonly JsonSerializerOptions Options = new()
    {
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        WriteIndented = false,
    };

    public static string Serialize(object value) => JsonSerializer.Serialize(value, Options);
}

/// <summary>검색 결과 한 건. <see cref="Line"/> 은 1부터 센다.</summary>
internal sealed record DocHit(string Doc, string Heading, int Line, string Snippet);

[McpServerToolType]
public static class DocsTools
{
    /// <summary>문서 검색 도구. 결과는 <c>[{doc, heading, line, snippet}]</c> JSON 배열이다.</summary>
    [McpServerTool(Name = "search_docs", ReadOnly = true, Idempotent = true, OpenWorld = false)]
    [Description("별별UI(xkxk.frameworks.ui) 소비자 문서(패키지 안 docs/**/*.md, 공개 API 명세 docs/api 포함)를 낱말로 검색한다. 결과는 [{doc, heading, line, snippet}] JSON 배열이며 많이 맞는 줄이 앞에 온다.")]
    public static string SearchDocs(
        [Description("찾을 낱말. 공백으로 나누면 각 낱말이 많이 들어간 줄이 앞에 온다(대소문자 무시). 예: \"매니페스트 메뉴\", \"IUiCommandRegistry\"")] string query,
        [Description("최대 결과 수(기본 10, 1~50)")] int limit = 10)
        => ToolJson.Serialize(Search(query, limit));

    /// <summary>검색 본체(자체 확인에서도 쓴다).</summary>
    internal static IReadOnlyList<DocHit> Search(string query, int limit)
    {
        var terms = (query ?? string.Empty)
            .Split(new[] { ' ', '\t', '\n', '\r' }, StringSplitOptions.RemoveEmptyEntries)
            .Select(t => t.Trim())
            .Where(t => t.Length > 0)
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToArray();
        if (terms.Length == 0)
        {
            return Array.Empty<DocHit>();
        }
        limit = Math.Clamp(limit <= 0 ? 10 : limit, 1, 50);

        var scored = new List<(int Score, int Order, DocHit Hit)>();
        var order = 0;
        foreach (var doc in EmbeddedDocs.Docs)
        {
            var heading = string.Empty;
            var inFence = false;
            for (var i = 0; i < doc.Lines.Length; i++)
            {
                var line = doc.Lines[i];
                if (line.TrimStart().StartsWith("```", StringComparison.Ordinal))
                {
                    inFence = !inFence;
                }
                else if (!inFence && line.StartsWith("#", StringComparison.Ordinal))
                {
                    heading = line.TrimStart('#').Trim();
                }
                if (line.Trim().Length == 0 || line.StartsWith("<!--", StringComparison.Ordinal))
                {
                    continue;
                }
                var score = 0;
                foreach (var term in terms)
                {
                    if (line.Contains(term, StringComparison.OrdinalIgnoreCase))
                    {
                        score += 2;
                    }
                    else if (heading.Contains(term, StringComparison.OrdinalIgnoreCase))
                    {
                        score += 1;
                    }
                }
                // 줄 자체에 낱말이 하나도 없으면 제목만 맞은 것이라 넣지 않는다
                if (score < 2)
                {
                    continue;
                }
                var key = doc.Key.Substring("docs/".Length);
                scored.Add((score, order++, new DocHit(key, heading, i + 1, EmbeddedDocs.Snippet(line))));
            }
        }
        return scored
            .OrderByDescending(s => s.Score)
            .ThenBy(s => s.Order)
            .Take(limit)
            .Select(s => s.Hit)
            .ToList();
    }
}
