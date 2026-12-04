// MCP 도구 explain_diagnostic — 진단 코드(XKUIGEN·XKUI·RS)의 심각도·제목·고치는 법·문서 위치를 돌려준다(부록 a21 §6.4)
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Globalization;
using System.Linq;
using System.Resources;
using ModelContextProtocol.Server;
using xkxk.frameworks.ui.generators;
using xkxk.frameworks.ui.mcp.Data;

namespace xkxk.frameworks.ui.mcp.Tools;

/// <summary>explain_diagnostic 결과. <see cref="Mentions"/> 는 문서 안 언급 위치다.</summary>
internal sealed record DiagnosticInfo(
    string Code,
    bool Found,
    string Severity,
    string Title,
    string Fix,
    string Doc,
    string Source,
    IReadOnlyList<DocHit> Mentions);

[McpServerToolType]
public static class DiagnosticTools
{
    // 공개 API 분석기(Microsoft.CodeAnalysis.PublicApiAnalyzers)·분석기 출시 추적 진단. 별별UI 빌드가 오류로 올린다(docs/README 호환 절)
    private static readonly Dictionary<string, (string Title, string Fix)> s_roslyn = new(StringComparer.OrdinalIgnoreCase)
    {
        ["RS0016"] = ("공개 형식·멤버가 선언된 API 목록에 없음", "새 공개 표면이면 PublicAPI.Unshipped.txt 에 줄을 더한다. 별별UI 라이브러리를 소비하는 쪽은 이 진단을 받지 않는다(프레임워크 저장소 안 규칙)."),
        ["RS0017"] = ("선언된 API 목록의 형식·멤버가 코드에서 사라짐", "공개 API 는 지우지 않는다(추가만, UADR-0009). 의도한 변경이면 호환 원칙 문서를 먼저 고친다."),
        ["RS0026"] = ("선택 인자를 가진 공개 오버로드가 여러 개", "기본값 인자를 더하지 말고 옵션 객체·새 오버로드로 연다(바이너리 호환)."),
        ["RS0027"] = ("선택 인자를 가진 공개 오버로드가 인자 수가 가장 많지 않음", "선택 인자를 가진 오버로드가 인자를 가장 많이 받도록 서명을 맞춘다."),
        ["RS2008"] = ("분석기 출시 추적 파일이 없음", "분석기 프로젝트에 AnalyzerReleases.Shipped.md·Unshipped.md 를 두고 진단을 등재한다."),
    };

    private static readonly ResourceManager s_generatorResources =
        new("xkxk.frameworks.ui.generators.Resources", typeof(XkxkUiGenerator).Assembly);

    /// <summary>진단 설명 도구.</summary>
    [McpServerTool(Name = "explain_diagnostic", ReadOnly = true, Idempotent = true, OpenWorld = false)]
    [Description("별별UI 진단 코드를 설명한다. 매니페스트 생성기 XKUIGEN…, 실행 중 진단 XKUI…, 공개 API 분석기 RS0016·RS0017 등. 결과는 {code, found, severity, title, fix, doc, source, mentions[]} JSON 이다.")]
    public static string ExplainDiagnostic(
        [Description("진단 코드. 예: XKUIGEN006, XKUI0302, RS0016")] string code)
        => ToolJson.Serialize(Explain(code));

    /// <summary>설명 본체(자체 확인에서도 쓴다).</summary>
    internal static DiagnosticInfo Explain(string code)
    {
        var id = (code ?? string.Empty).Trim().ToUpperInvariant();
        var mentions = Mentions(id);
        var firstDoc = mentions.Count > 0 ? mentions[0].Doc : string.Empty;

        if (id.StartsWith("XKUIGEN", StringComparison.Ordinal))
        {
            var row = GeneratorRow(id);
            if (row is not null)
            {
                var title = GeneratorTitle(id) ?? row.Value.Notes;
                var fix = "매니페스트(*.xkxkui.json) 문제: " + row.Value.Notes + ". 진단 위치(파일·줄)를 고친 뒤 validate_manifest 로 다시 확인한다.";
                var doc = mentions.FirstOrDefault(m => m.Doc.StartsWith("08_", StringComparison.Ordinal))?.Doc
                          ?? (firstDoc.Length > 0 ? firstDoc : "08_매니페스트로_등록하기.md");
                return new DiagnosticInfo(id, true, row.Value.Severity, title, fix, doc,
                    "xkxk.frameworks.ui.generators AnalyzerReleases(" + row.Value.File + ")", mentions);
            }
        }

        if (s_roslyn.TryGetValue(id, out var rs))
        {
            return new DiagnosticInfo(id, true, "Error", rs.Title, rs.Fix,
                firstDoc.Length > 0 ? firstDoc : "README.md", "Roslyn 분석기(빌드에서 오류로 올림)", mentions);
        }

        if (id.StartsWith("XKUI", StringComparison.Ordinal))
        {
            var table = RuntimeRow(id);
            if (table is not null)
            {
                return new DiagnosticInfo(id, true, table.Value.Severity, table.Value.Name, table.Value.Description,
                    "api/06_진단_공통.md", "UiDiagnosticCodes 진단 코드 표(docs/api/06_진단_공통.md)", mentions);
            }
            if (mentions.Count > 0)
            {
                return new DiagnosticInfo(id, true, SeverityFromText(mentions[0].Snippet, id), mentions[0].Heading,
                    mentions[0].Snippet, firstDoc, "문서 언급", mentions);
            }
        }

        return new DiagnosticInfo(id, false, "unknown", string.Empty,
            "알 수 없는 코드다. search_docs 로 낱말을 찾아본다.", firstDoc, string.Empty, mentions);
    }

    /// <summary>AnalyzerReleases 표 줄 <c>XKUIGEN001 | 분류 | 심각도 | 메모</c> 를 찾는다(출시·미출시 모두).</summary>
    private static (string Severity, string Notes, string File)? GeneratorRow(string id)
    {
        foreach (var file in EmbeddedDocs.AnalyzerReleases)
        {
            foreach (var line in file.Lines)
            {
                var cells = line.Split('|').Select(c => c.Trim()).ToArray();
                if (cells.Length >= 4 && string.Equals(cells[0], id, StringComparison.Ordinal))
                {
                    return (cells[2], cells.Length >= 4 ? cells[3] : string.Empty, file.Key.Substring("generator/".Length));
                }
            }
        }
        return null;
    }

    /// <summary>생성기 어셈블리의 한국어 문구 리소스에서 제목을 읽는다(위성 어셈블리가 없으면 영어 중립 문구).</summary>
    private static string? GeneratorTitle(string id)
    {
        try
        {
            return s_generatorResources.GetString(id + "_Title", CultureInfo.GetCultureInfo("ko"));
        }
        catch (MissingManifestResourceException)
        {
            return null;
        }
    }

    /// <summary>진단 코드 표 줄 <c>| `Name` | `XKUI0302` | 설명(Error, …) |</c> 를 찾는다.</summary>
    private static (string Name, string Severity, string Description)? RuntimeRow(string id)
    {
        var doc = EmbeddedDocs.Find("docs/api/06_진단_공통.md");
        if (doc is null)
        {
            return null;
        }
        foreach (var line in doc.Lines)
        {
            if (!line.Contains("`" + id + "`", StringComparison.Ordinal))
            {
                continue;
            }
            var cells = line.Split('|').Select(c => c.Trim()).Where(c => c.Length > 0).ToArray();
            if (cells.Length >= 3)
            {
                var description = cells[2];
                return (cells[0].Trim('`'), SeverityFromText(description, id), description);
            }
        }
        return null;
    }

    /// <summary>설명 글의 "(Error" "(Warning" "(Info" 표기로 심각도를 고른다. 없으면 unknown.</summary>
    private static string SeverityFromText(string text, string id)
    {
        var index = text.IndexOf(id, StringComparison.Ordinal);
        var tail = index >= 0 ? text.Substring(index) : text;
        foreach (var level in new[] { "Error", "Warning", "Info" })
        {
            if (tail.Contains("(" + level, StringComparison.Ordinal) || tail.StartsWith(level, StringComparison.Ordinal))
            {
                return level;
            }
        }
        foreach (var level in new[] { "Error", "Warning", "Info" })
        {
            if (text.Contains("(" + level, StringComparison.Ordinal))
            {
                return level;
            }
        }
        return "unknown";
    }

    /// <summary>문서에서 코드가 낱말로 나오는 줄(최대 5).</summary>
    private static IReadOnlyList<DocHit> Mentions(string id)
    {
        if (id.Length < 4)
        {
            return Array.Empty<DocHit>();
        }
        var hits = new List<DocHit>();
        foreach (var doc in EmbeddedDocs.Docs)
        {
            for (var i = 0; i < doc.Lines.Length && hits.Count < 5; i++)
            {
                var line = doc.Lines[i];
                var at = line.IndexOf(id, StringComparison.Ordinal);
                // XKUI030 이 XKUI0302 에 맞지 않도록 뒤 글자가 숫자면 건너뛴다
                if (at < 0 || (at + id.Length < line.Length && char.IsDigit(line[at + id.Length])))
                {
                    continue;
                }
                hits.Add(new DocHit(doc.Key.Substring("docs/".Length), EmbeddedDocs.HeadingOf(doc.Lines, i), i + 1,
                    EmbeddedDocs.Snippet(line)));
            }
        }
        return hits;
    }
}
