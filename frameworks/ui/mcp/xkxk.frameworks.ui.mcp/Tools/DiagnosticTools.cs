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

    // 소비자가 별별UI 앱을 만들 때 먼저 만나는 외부 진단(블라인드 소비 시험 M-2). 근거: B24-2 HTTP 피드 실측(NU1302)·문서 08 5절(CS0103)
    private static readonly Dictionary<string, (string Title, string Fix, string Doc, string Source)> s_external = new(StringComparer.OrdinalIgnoreCase)
    {
        ["NU1302"] = ("HTTP 패키지 소스가 막힘(restore·tool 이 http:// 원본을 거부)",
            "사내 피드는 사내망 HTTP 다. nuget.config 의 사내 소스(xkxk-feed) 항목에만 allowInsecureConnections=\"true\" 를 넣는다(nuget.org 등 다른 소스에는 넣지 않는다). 견본은 new_project_guide 의 nuget_config 다. dotnet new install 은 이 속성과 무관하게 막히므로 --force 를 붙인다.",
            "README.md", "NuGet 진단(B24-2 HTTP 피드 실측: restore rc 1 NU1302 → 속성 추가 뒤 rc 0)"),
        ["NU1301"] = ("패키지 소스에 접속하지 못함(서비스 색인을 읽지 못함)",
            "피드 주소(<XKXK_FEED_URL>)·내부망 연결·읽기 자격증명을 확인한다. 토큰은 환경변수 XKXK_FEED_READ_TOKEN 으로 설정하고 nuget.config 에서는 %XKXK_FEED_READ_TOKEN% 로만 참조한다(정의되지 않으면 글자 그대로 남아 인증이 실패한다).",
            "README.md", "NuGet 진단(사내 피드 안내 — new_project_guide feed.notes)"),
        ["NU1101"] = ("패키지를 찾지 못함",
            "패키지 이름·판을 확인한다(별별UI 패키지는 모두 같은 판, get_version_info). nuget.config 에 사내 소스 xkxk-feed 가 있고 packageSourceMapping 이 xkxk.frameworks.ui* 를 그 소스로 보내는지 확인한다.",
            "README.md", "NuGet 진단(사내 피드 안내 — new_project_guide nuget_config)"),
        ["CS0103"] = ("현재 컨텍스트에 이름이 없음",
            "매니페스트의 @ 참조(예 \"execute\": \"@AppModule.SayHello\")가 가리키는 형식·멤버 이름의 오타·네임스페이스·접근 수준을 확인한다. 생성기는 @ 뒤 문법만 보고, 이름이 실제로 있는지는 C# 컴파일러가 이 오류로 알린다.",
            "08_매니페스트로_등록하기.md", "C# 컴파일러(문서 08 5절: 오타나 접근 수준 문제는 CS0103 등으로 드러난다)"),
    };

    private static readonly ResourceManager s_generatorResources =
        new("xkxk.frameworks.ui.generators.Resources", typeof(XkxkUiGenerator).Assembly);

    /// <summary>진단 설명 도구.</summary>
    [McpServerTool(Name = "explain_diagnostic", ReadOnly = true, Idempotent = true, OpenWorld = false)]
    [Description("별별UI 진단 코드를 설명한다. 매니페스트 생성기 XKUIGEN…, 실행 중 진단 XKUI…, 공개 API 분석기 RS0016·RS0017, 소비자가 먼저 만나는 NuGet·C# 진단(NU1302·NU1301·NU1101·CS0103) 등. 결과는 {code, found, severity, title, fix, doc, source, mentions[]} JSON 이다.")]
    public static string ExplainDiagnostic(
        [Description("진단 코드. 예: XKUIGEN006, XKUI0302, RS0016, NU1302, CS0103")] string code)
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
                // 문서 08 7절 진단 표의 '고치는 법' 칸을 그대로 싣는다(블라인드 소비 시험 M-2)
                var docFix = DocTableFix(id);
                var fix = (docFix is null ? string.Empty : docFix + ". ") + "원인: " + row.Value.Notes
                          + ". 위치는 진단의 file·line·column 과 메시지의 JSON 경로(예 menus[1].commandId)로 찾고, 고친 뒤 validate_manifest 로 다시 확인한다.";
                var doc = mentions.FirstOrDefault(m => m.Doc.StartsWith("08_", StringComparison.Ordinal))?.Doc
                          ?? (firstDoc.Length > 0 ? firstDoc : "08_매니페스트로_등록하기.md");
                return new DiagnosticInfo(id, true, row.Value.Severity, title, fix, doc,
                    "xkxk.frameworks.ui.generators AnalyzerReleases(" + row.Value.File + ")", mentions);
            }
        }

        if (s_external.TryGetValue(id, out var ext))
        {
            return new DiagnosticInfo(id, true, "Error", ext.Title, ext.Fix, ext.Doc, ext.Source, mentions);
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

    /// <summary>문서 표 줄 <c>| 코드 | … | 고치는 법 |</c> 의 마지막 칸(문서 08 7절 생성기 진단 표 등). 없으면 null.</summary>
    private static string? DocTableFix(string id)
    {
        foreach (var doc in EmbeddedDocs.Docs)
        {
            foreach (var line in doc.Lines)
            {
                var cells = line.Split('|').Select(c => c.Trim()).Where(c => c.Length > 0).ToArray();
                if (cells.Length >= 3 && string.Equals(cells[0].Trim('`'), id, StringComparison.Ordinal))
                {
                    return cells[^1];
                }
            }
        }
        return null;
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
