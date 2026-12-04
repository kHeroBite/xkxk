// 실제 매니페스트 생성기(XkxkUiGenerator)를 CSharpGeneratorDriver 로 돌려 빌드와 같은 규칙으로 진단을 얻는 검증기(부록 a21 §6.4)
using System;
using System.Collections.Generic;
using System.Collections.Immutable;
using System.Globalization;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Threading;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Diagnostics;
using Microsoft.CodeAnalysis.Text;
using xkxk.frameworks.ui.generators;

namespace xkxk.frameworks.ui.mcp.Data;

/// <summary>검증 대상 매니페스트 한 건(경로는 진단 위치 표시용).</summary>
internal sealed record ManifestInput(string Path, string Text);

/// <summary>진단 한 건. 줄·열은 1부터 센다. <see cref="Path"/> 는 메시지에서 찾은 JSON 경로(예 menus[1].commandId, 없으면 null).</summary>
internal sealed record ManifestCheckDiagnostic(string Id, string Severity, string Message, string File, int Line, int Column, string? Path = null);

/// <summary>검증 결과. <see cref="Ok"/> 는 Error 진단이 0건일 때 참이다.</summary>
internal sealed record ManifestCheckResult(bool Ok, bool Generated, IReadOnlyList<ManifestCheckDiagnostic> Diagnostics);

/// <summary>
/// 생성기 규칙을 다시 구현하지 않고 생성기 어셈블리를 그대로 실행한다.
/// 빌드와 같게 <c>build_property.XkxkUiManifestMode=true</c>·<c>build_property.RootNamespace</c> 를 넘기고,
/// 매니페스트는 AdditionalFiles 로 준다. 생성된 C# 의 컴파일 오류는 보지 않는다(소비자 코드 참조가 없으므로).
/// </summary>
internal static class ManifestValidator
{
    /// <summary>파일 확장자(생성기와 같다).</summary>
    public const string Extension = ".xkxkui.json";

    /// <summary>매니페스트들을 한 번에 검증한다. 메뉴가 다른 파일의 명령을 참조할 수 있으므로 함께 넘겨야 한다.</summary>
    public static ManifestCheckResult Validate(IReadOnlyList<ManifestInput> inputs, string rootNamespace, string culture)
    {
        var texts = inputs
            .Select(i => (AdditionalText)new InMemoryAdditionalText(i.Path, i.Text))
            .ToImmutableArray();
        var options = new GlobalOptionsProvider(new Dictionary<string, string>(StringComparer.Ordinal)
        {
            ["build_property.XkxkUiManifestMode"] = "true",
            ["build_property.RootNamespace"] = string.IsNullOrWhiteSpace(rootNamespace) ? "XkxkUiApp" : rootNamespace,
        });
        var compilation = CSharpCompilation.Create(
            "XkxkUiManifestCheck",
            syntaxTrees: Array.Empty<SyntaxTree>(),
            references: Array.Empty<MetadataReference>(),
            options: new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary));

        GeneratorDriver driver = CSharpGeneratorDriver.Create(
            generators: new[] { new XkxkUiGenerator().AsSourceGenerator() },
            additionalTexts: texts,
            parseOptions: CSharpParseOptions.Default,
            optionsProvider: options);
        driver = driver.RunGenerators(compilation, CancellationToken.None);
        var run = driver.GetRunResult();

        var cultureInfo = ResolveCulture(culture);
        var list = new List<ManifestCheckDiagnostic>();
        var sources = inputs.GroupBy(i => i.Path, StringComparer.Ordinal).ToDictionary(g => g.Key, g => g.First().Text, StringComparer.Ordinal);
        foreach (var d in run.Diagnostics)
        {
            list.Add(Locate(Convert(d, cultureInfo), sources));
        }
        var generated = false;
        foreach (var result in run.Results)
        {
            generated |= result.GeneratedSources.Length > 0;
            if (result.Exception is not null)
            {
                list.Add(new ManifestCheckDiagnostic("XKUIMCP001", "Error",
                    "생성기 실행 중 예외: " + result.Exception.GetType().Name + ": " + result.Exception.Message,
                    string.Empty, 0, 0));
            }
        }
        list.Sort((a, b) =>
        {
            var c = string.CompareOrdinal(a.File, b.File);
            return c != 0 ? c : a.Line != b.Line ? a.Line.CompareTo(b.Line) : string.CompareOrdinal(a.Id, b.Id);
        });
        var ok = list.All(d => d.Severity != "Error");
        return new ManifestCheckResult(ok, generated, list);
    }

    private static ManifestCheckDiagnostic Convert(Diagnostic d, CultureInfo culture)
    {
        var span = d.Location.GetLineSpan();
        var file = span.Path ?? string.Empty;
        var line = span.IsValid ? span.StartLinePosition.Line + 1 : 0;
        var column = span.IsValid ? span.StartLinePosition.Character + 1 : 0;
        return new ManifestCheckDiagnostic(d.Id, d.Severity.ToString(), d.GetMessage(culture), file, line, column);
    }

    /// <summary>
    /// 생성기는 항목 위치 없이 (1,1)을 낸다(빌드 로그도 같다). 소비자가 고칠 곳을 바로 찾게 MCP 가 위치를 다시 계산한다(블라인드 소비 시험 M-3):
    /// JSON 문법 오류는 파서가 멈춘 줄·열, 그 밖은 메시지의 JSON 경로가 가리키는 키·항목의 줄·열. 진단 id·심각도·메시지는 바꾸지 않는다.
    /// </summary>
    private static ManifestCheckDiagnostic Locate(ManifestCheckDiagnostic d, IReadOnlyDictionary<string, string> texts)
    {
        var path = s_path.Match(d.Message) is { Success: true } m ? m.Value : null;
        d = d with { Path = path };
        if (d.Line > 1 || d.Column > 1 || !texts.TryGetValue(d.File, out var text))
        {
            return d;
        }
        var at = JsonLocator.SyntaxError(text) ?? (path is null ? null : JsonLocator.Find(text, path));
        return at is { } p ? d with { Line = p.Line, Column = p.Column } : d;
    }

    // 생성기 메시지 안 JSON 경로: 이름[번호] 뒤에 .이름·[번호] 가 이어진다(예 menus[1].commandId, strings[0].entries)
    private static readonly Regex s_path = new(@"[A-Za-z_]\w*\[\d+\](?:\.[A-Za-z_]\w*|\[\d+\])*", RegexOptions.CultureInvariant);

    private static CultureInfo ResolveCulture(string culture)
    {
        try
        {
            return string.IsNullOrWhiteSpace(culture) ? CultureInfo.GetCultureInfo("ko") : CultureInfo.GetCultureInfo(culture);
        }
        catch (CultureNotFoundException)
        {
            return CultureInfo.InvariantCulture;
        }
    }

    /// <summary>메모리 문자열을 AdditionalFiles 항목으로 준다.</summary>
    private sealed class InMemoryAdditionalText : AdditionalText
    {
        private readonly SourceText _text;

        public InMemoryAdditionalText(string path, string text)
        {
            Path = path;
            _text = SourceText.From(text, Encoding.UTF8);
        }

        public override string Path { get; }

        public override SourceText GetText(CancellationToken cancellationToken = default) => _text;
    }

    /// <summary>전역 분석기 설정(build_property.*)만 내주는 공급자.</summary>
    private sealed class GlobalOptionsProvider : AnalyzerConfigOptionsProvider
    {
        private readonly DictionaryOptions _global;
        private static readonly DictionaryOptions s_empty = new(new Dictionary<string, string>());

        public GlobalOptionsProvider(Dictionary<string, string> values) => _global = new DictionaryOptions(values);

        public override AnalyzerConfigOptions GlobalOptions => _global;

        public override AnalyzerConfigOptions GetOptions(SyntaxTree tree) => s_empty;

        public override AnalyzerConfigOptions GetOptions(AdditionalText textFile) => s_empty;
    }

    private sealed class DictionaryOptions : AnalyzerConfigOptions
    {
        private readonly Dictionary<string, string> _values;

        public DictionaryOptions(Dictionary<string, string> values) => _values = values;

        public override bool TryGetValue(string key, out string value)
        {
            if (_values.TryGetValue(key, out var v))
            {
                value = v;
                return true;
            }
            value = string.Empty;
            return false;
        }

        public override IEnumerable<string> Keys => _values.Keys;
    }
}

/// <summary>매니페스트 JSON 안 위치 계산(주석·끝 쉼표 허용 — 생성기 읽기 규칙과 같은 완화).</summary>
internal static class JsonLocator
{
    private static readonly JsonDocumentOptions s_docOptions = new() { CommentHandling = JsonCommentHandling.Skip, AllowTrailingCommas = true };
    private static readonly JsonReaderOptions s_readerOptions = new() { CommentHandling = JsonCommentHandling.Skip, AllowTrailingCommas = true };

    /// <summary>문법 오류면 파서가 멈춘 위치(1부터), 올바른 JSON 이면 null.</summary>
    public static (int Line, int Column)? SyntaxError(string text)
    {
        try
        {
            using var _ = JsonDocument.Parse(text, s_docOptions);
            return null;
        }
        catch (JsonException e) when (e.LineNumber is not null)
        {
            return ((int)e.LineNumber.Value + 1, (int)(e.BytePositionInLine ?? 0) + 1);
        }
    }

    /// <summary>JSON 경로(예 menus[1].commandId)가 가리키는 키 이름·배열 항목의 시작 위치. 정확히 없으면 가장 깊이 맞는 조상 위치.</summary>
    public static (int Line, int Column)? Find(string text, string path)
    {
        var bytes = Encoding.UTF8.GetBytes(text);
        var reader = new Utf8JsonReader(bytes, s_readerOptions);
        var frames = new List<Frame>();
        long best = -1;
        var bestLength = -1;
        void Consider(string here, long index)
        {
            var exact = here == path;
            var prefix = path.StartsWith(here, StringComparison.Ordinal) && here.Length < path.Length && (path[here.Length] == '.' || path[here.Length] == '[');
            if ((exact || prefix) && here.Length > bestLength)
            {
                best = index;
                bestLength = here.Length;
            }
        }
        try
        {
            while (reader.Read() && bestLength < path.Length)
            {
                var token = reader.TokenType;
                if (token == JsonTokenType.PropertyName)
                {
                    var f = frames[^1];
                    f.Property = reader.GetString() ?? string.Empty;
                    Consider(Join(f.Path, f.Property), reader.TokenStartIndex);
                    continue;
                }
                if (token is JsonTokenType.EndObject or JsonTokenType.EndArray)
                {
                    frames.RemoveAt(frames.Count - 1);
                    continue;
                }
                var here = string.Empty;
                if (frames.Count > 0)
                {
                    var parent = frames[^1];
                    here = parent.IsArray ? parent.Path + "[" + parent.Index++ + "]" : Join(parent.Path, parent.Property);
                    if (parent.IsArray)
                    {
                        Consider(here, reader.TokenStartIndex);
                    }
                }
                if (token is JsonTokenType.StartObject or JsonTokenType.StartArray)
                {
                    frames.Add(new Frame(here, token == JsonTokenType.StartArray));
                }
            }
        }
        catch (JsonException)
        {
            // 문법 오류 뒤쪽은 읽지 못한다 — 그때까지 찾은 위치를 쓴다
        }
        return best < 0 ? null : ToLineColumn(bytes, best);
    }

    private static string Join(string parent, string name) => parent.Length == 0 ? name : parent + "." + name;

    private static (int Line, int Column) ToLineColumn(byte[] bytes, long index)
    {
        var lineStart = 0;
        var line = 1;
        for (var i = 0; i < index; i++)
        {
            if (bytes[i] == (byte)'\n')
            {
                line++;
                lineStart = i + 1;
            }
        }
        return (line, Encoding.UTF8.GetCharCount(bytes, lineStart, (int)index - lineStart) + 1);
    }

    private sealed class Frame
    {
        public Frame(string path, bool isArray)
        {
            Path = path;
            IsArray = isArray;
        }

        public string Path { get; }

        public bool IsArray { get; }

        public int Index { get; set; }

        public string Property { get; set; } = string.Empty;
    }
}
