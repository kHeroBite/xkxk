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
    [Description("별별UI(xkxk.frameworks.ui) 소비자 문서(패키지 안 docs/**/*.md, 공개 API 명세 docs/api 포함)를 낱말로 검색한다. 결과는 [{doc, heading, line, snippet}] JSON 배열이다. 절(문서·제목)마다 가장 잘 맞는 줄 1건을 내고, 절 제목 일치·간단한 동의어(화면→창 등)를 반영해 순위를 매긴다.")]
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

        // 절(문서·제목)마다 가장 잘 맞는 줄 하나만 남긴다 — 한 절이 결과를 독차지하지 않게 한다
        var best = new Dictionary<(string Doc, string Heading), (int Score, int Order, DocHit Hit)>();
        var order = 0;
        foreach (var doc in EmbeddedDocs.Docs)
        {
            var key = doc.Key.Substring("docs/".Length);
            var api = key.StartsWith("api/", StringComparison.Ordinal);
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
                var score = Score(terms, line, heading, api, out var lineHit);
                // 줄 자체에 낱말(또는 동의어)이 하나도 없으면 제목만 맞은 것이라 넣지 않는다
                if (!lineHit)
                {
                    continue;
                }
                order++;
                var id = (key, heading);
                if (!best.TryGetValue(id, out var cur) || score > cur.Score)
                {
                    best[id] = (score, order, new DocHit(key, heading, i + 1, EmbeddedDocs.Snippet(line)));
                }
            }
        }
        var scored = best.Values;
        return scored
            .OrderByDescending(s => s.Score)
            .ThenBy(s => s.Order)
            .Take(limit)
            .Select(s => s.Hit)
            .ToList();
    }

    // 소비자 질의 낱말 → 문서가 쓰는 낱말(블라인드 소비 시험 M-1: "화면"은 문서에서 "창"·"뷰", "추가"는 "등록")
    private static readonly Dictionary<string, string[]> s_synonyms = new(StringComparer.OrdinalIgnoreCase)
    {
        ["화면"] = new[] { "창", "뷰" },
        ["추가"] = new[] { "등록", "더하", "더한" },
        ["열기"] = new[] { "열고", "연다", "open" },
        ["만들기"] = new[] { "생성", "만든" },
        ["삭제"] = new[] { "제거" },
        ["제거"] = new[] { "삭제" },
    };

    // 사용법 질의에 답이 아닌 절(앞으로의 계획·변경 기록·한계·문서 갱신 방법)은 낮춘다
    private static readonly string[] s_lowHeadings = { "예정", "변경 기록", "변경기록", "갱신 방법", "한계" };

    /// <summary>
    /// 한 줄의 점수. 낱말이 줄에 있으면 2(동의어 1), 절 제목에 있으면 3(동의어 2), 모든 낱말이 줄·제목에 걸치면 3 을 더한다.
    /// 예정·변경 기록·한계 절은 4 를 빼고, 공개 API 명세(api/)는 제목이 맞지 않으면 3 을 뺀다(수기 안내 문서 우선).
    /// </summary>
    private static int Score(string[] terms, string line, string heading, bool api, out bool lineHit)
    {
        int score = 0, covered = 0;
        bool headHit = false;
        lineHit = false;
        foreach (var term in terms)
        {
            var syn = s_synonyms.TryGetValue(term, out var list) ? list : Array.Empty<string>();
            bool inLine = Has(line, term), synLine = !inLine && syn.Any(x => Has(line, x));
            bool inHead = Has(heading, term), synHead = !inHead && syn.Any(x => Has(heading, x));
            score += inLine ? 2 : synLine ? 1 : 0;
            score += inHead ? 3 : synHead ? 2 : 0;
            lineHit |= inLine || synLine;
            headHit |= inHead || synHead;
            covered += inLine || synLine || inHead || synHead ? 1 : 0;
        }
        if (terms.Length > 1 && covered == terms.Length)
        {
            score += 3;
        }
        if (s_lowHeadings.Any(w => heading.Contains(w, StringComparison.Ordinal)))
        {
            score -= 4;
        }
        if (api && !headHit)
        {
            score -= 3;
        }
        return score;
    }

    private static bool Has(string text, string word) => text.Contains(word, StringComparison.OrdinalIgnoreCase);
}
