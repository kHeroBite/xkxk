// 별별UI 매니페스트 증분 소스 생성기 진입점 — AdditionalFiles 의 *.xkxkui.json 을 모아 XkxkUiManifest.Register 를 만든다(부록 a20 §4.1)
using System;
using System.Collections.Generic;
using System.Collections.Immutable;
using System.Linq;
using System.Resources;
using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Text;

namespace xkxk.frameworks.ui.generators
{
    /// <summary>
    /// 매니페스트 생성기. <c>XkxkUiManifestMode</c> 가 <c>true</c> 일 때만 <c>&lt;RootNamespace&gt;.XkxkUiManifest</c> 를 만들고 진단을 낸다.
    /// 그 밖에는 매니페스트 파일이 있어도 아무것도 하지 않는다(손 코드 모드 영향 0, a20 §4.2).
    /// </summary>
    [Generator(LanguageNames.CSharp)]
    public sealed class XkxkUiGenerator : IIncrementalGenerator
    {
        private const string Category = "XkxkUi.Manifest";

        // 진단 문구 리소스(a20 §4.3) — 중립 Resources.resx 는 영어, Resources.ko.resx 는 한국어 위성 어셈블리
        private static readonly ResourceManager s_resources =
            new("xkxk.frameworks.ui.generators.Resources", typeof(XkxkUiGenerator).Assembly);

        private static LocalizableResourceString R(string key) => new(key, s_resources, typeof(XkxkUiGenerator));

        private const string Extension = ".xkxkui.json";

        // 진단 목록(a20 §4.3). 출시 추적은 같은 폴더 AnalyzerReleases.Shipped.md·Unshipped.md 가 맡는다(RS2008)
        internal static readonly DiagnosticDescriptor Xkuigen001 = new(
            "XKUIGEN001", R("XKUIGEN001_Title"), R("XKUIGEN001_Message"), Category, DiagnosticSeverity.Error, isEnabledByDefault: true);

        internal static readonly DiagnosticDescriptor Xkuigen002 = new(
            "XKUIGEN002", R("XKUIGEN002_Title"), R("XKUIGEN002_Message"), Category, DiagnosticSeverity.Warning, isEnabledByDefault: true);

        internal static readonly DiagnosticDescriptor Xkuigen003 = new(
            "XKUIGEN003", R("XKUIGEN003_Title"), R("XKUIGEN003_Message"), Category, DiagnosticSeverity.Warning, isEnabledByDefault: true);

        internal static readonly DiagnosticDescriptor Xkuigen004 = new(
            "XKUIGEN004", R("XKUIGEN004_Title"), R("XKUIGEN004_Message"), Category, DiagnosticSeverity.Error, isEnabledByDefault: true);

        internal static readonly DiagnosticDescriptor Xkuigen005 = new(
            "XKUIGEN005", R("XKUIGEN005_Title"), R("XKUIGEN005_Message"), Category, DiagnosticSeverity.Error, isEnabledByDefault: true);

        internal static readonly DiagnosticDescriptor Xkuigen006 = new(
            "XKUIGEN006", R("XKUIGEN006_Title"), R("XKUIGEN006_Message"), Category, DiagnosticSeverity.Error, isEnabledByDefault: true);

        private static readonly ImmutableDictionary<string, DiagnosticDescriptor> s_descriptors = new[]
        {
            Xkuigen001, Xkuigen002, Xkuigen003, Xkuigen004, Xkuigen005, Xkuigen006,
        }.ToImmutableDictionary(d => d.Id, StringComparer.Ordinal);

        /// <inheritdoc/>
        public void Initialize(IncrementalGeneratorInitializationContext context)
        {
            // ① 확장자로 거른다 ② 파일마다 값 동등 모델로 읽는다
            var files = context.AdditionalTextsProvider
                .Where(static t => t.Path.EndsWith(Extension, StringComparison.OrdinalIgnoreCase))
                .Select(static (t, ct) => ManifestReader.Read(t.Path, t.GetText(ct)?.ToString()));

            // ③ 모아서 경로 순으로 정렬하고 같은 경로 중복 등록은 한 번만 쓴다
            var collected = files.Collect().Select(static (all, _) =>
                new EquatableArray<ManifestFile>(all
                    .GroupBy(f => f.Path, StringComparer.OrdinalIgnoreCase)
                    .Select(g => g.First())
                    .OrderBy(f => f.Path, StringComparer.Ordinal)
                    .ToImmutableArray()));

            // ④ RootNamespace·XkxkUiManifestMode (RootNamespace 가 비면 어셈블리 이름)
            var assemblyName = context.CompilationProvider.Select(static (c, _) => c.AssemblyName ?? string.Empty);
            var settings = context.AnalyzerConfigOptionsProvider.Combine(assemblyName).Select(static (pair, _) =>
            {
                var options = pair.Left.GlobalOptions;
                options.TryGetValue("build_property.XkxkUiManifestMode", out var mode);
                options.TryGetValue("build_property.RootNamespace", out var rootNamespace);
                var ns = string.IsNullOrWhiteSpace(rootNamespace) ? pair.Right : rootNamespace!;
                return new GeneratorSettings(SanitizeNamespace(ns),
                    string.Equals(mode?.Trim(), "true", StringComparison.OrdinalIgnoreCase));
            });

            // ⑤ 소스 하나를 낸다
            context.RegisterSourceOutput(collected.Combine(settings), static (spc, pair) => Execute(spc, pair.Left, pair.Right));
        }

        private static void Execute(SourceProductionContext context, EquatableArray<ManifestFile> files, GeneratorSettings settings)
        {
            if (!settings.Enabled)
            {
                return;
            }
            foreach (var file in files)
            {
                foreach (var diagnostic in file.Diagnostics)
                {
                    context.ReportDiagnostic(ToDiagnostic(diagnostic));
                }
            }
            var result = MenuCommandEmitter.Emit(settings.Namespace, files.Items);
            foreach (var diagnostic in result.Diagnostics)
            {
                context.ReportDiagnostic(ToDiagnostic(diagnostic));
            }
            context.AddSource(MenuCommandEmitter.HintName, SourceText.From(result.Source, Encoding.UTF8));
        }

        private static Diagnostic ToDiagnostic(ManifestDiagnostic d)
        {
            var position = new LinePosition(Math.Max(0, d.Line), Math.Max(0, d.Column));
            var location = Location.Create(d.File, default, new LinePositionSpan(position, position));
            // 세부 문구도 지역화 문자열로 넘긴다 — 컴파일러가 출력 문화권으로 형식화한다(IFormattable)
            var detail = new LocalizableResourceString(d.MessageKey, s_resources, typeof(XkxkUiGenerator), d.Args.Items.ToArray());
            return Diagnostic.Create(s_descriptors[d.Id], location, detail);
        }

        /// <summary>점으로 나눈 각 부분을 올바른 C# 식별자로 고친다(잘못된 글자는 _, 숫자 시작은 _ 접두, 키워드는 @ 접두).</summary>
        internal static string SanitizeNamespace(string value)
        {
            var parts = new List<string>();
            foreach (var raw in value.Trim().Split('.'))
            {
                var sb = new StringBuilder();
                foreach (var ch in raw)
                {
                    sb.Append(char.IsLetterOrDigit(ch) || ch == '_' ? ch : '_');
                }
                var part = sb.ToString();
                if (part.Length == 0 || char.IsDigit(part[0]))
                {
                    part = "_" + part;
                }
                if (SyntaxFacts.GetKeywordKind(part) != SyntaxKind.None)
                {
                    part = "@" + part;
                }
                parts.Add(part);
            }
            return string.Join(".", parts);
        }
    }
}

namespace System.Runtime.CompilerServices
{
    /// <summary>netstandard2.0 에서 레코드·init 접근자를 쓰기 위한 컴파일러 표식.</summary>
    internal static class IsExternalInit
    {
    }
}
