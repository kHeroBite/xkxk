// 실제 매니페스트 생성기(XkxkUiGenerator)를 CSharpGeneratorDriver 로 돌려 빌드와 같은 규칙으로 진단을 얻는 검증기(부록 a21 §6.4)
using System;
using System.Collections.Generic;
using System.Collections.Immutable;
using System.Globalization;
using System.Linq;
using System.Text;
using System.Threading;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Diagnostics;
using Microsoft.CodeAnalysis.Text;
using xkxk.frameworks.ui.generators;

namespace xkxk.frameworks.ui.mcp.Data;

/// <summary>검증 대상 매니페스트 한 건(경로는 진단 위치 표시용).</summary>
internal sealed record ManifestInput(string Path, string Text);

/// <summary>진단 한 건. 줄·열은 1부터 센다.</summary>
internal sealed record ManifestCheckDiagnostic(string Id, string Severity, string Message, string File, int Line, int Column);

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
        foreach (var d in run.Diagnostics)
        {
            list.Add(Convert(d, cultureInfo));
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
