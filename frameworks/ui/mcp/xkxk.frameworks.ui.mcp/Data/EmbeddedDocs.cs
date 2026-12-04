// 패키지 안에 임베디드된 문서·공개 API 목록·생성기 출시 진단 목록을 한 번 읽어 두는 저장소(부록 a21 §6.5)
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;

namespace xkxk.frameworks.ui.mcp.Data;

/// <summary>임베디드 텍스트 한 건. <see cref="Key"/> 는 접두어를 뺀 상대 경로(구분자 /)다.</summary>
internal sealed record EmbeddedText(string Key, string[] Lines);

/// <summary>
/// 빌드 때 EmbeddedResource 로 넣은 텍스트를 종류별로 모은다. 접두어는 csproj 의 LogicalName 이 정한다.
/// docs/ = 영역 docs/**/*.md, publicapi/ = src/**/PublicAPI.Shipped.txt, generator/ = AnalyzerReleases.*.md.
/// </summary>
internal static class EmbeddedDocs
{
    private static readonly Lazy<IReadOnlyList<EmbeddedText>> s_all = new(Load);

    /// <summary>임베디드 텍스트 전체(키 순).</summary>
    public static IReadOnlyList<EmbeddedText> All => s_all.Value;

    /// <summary>소비자 문서(docs/**/*.md). 키는 <c>docs/…</c> 형태다.</summary>
    public static IEnumerable<EmbeddedText> Docs => All.Where(t => t.Key.StartsWith("docs/", StringComparison.Ordinal));

    /// <summary>공개 API 명세 생성물(docs/api/*.md).</summary>
    public static IEnumerable<EmbeddedText> ApiDocs => All.Where(t => t.Key.StartsWith("docs/api/", StringComparison.Ordinal));

    /// <summary>라이브러리별 PublicAPI.Shipped.txt. 키는 <c>publicapi/&lt;프로젝트&gt;/PublicAPI.Shipped.txt</c> 다.</summary>
    public static IEnumerable<EmbeddedText> PublicApi => All.Where(t => t.Key.StartsWith("publicapi/", StringComparison.Ordinal));

    /// <summary>생성기 AnalyzerReleases.Shipped.md·Unshipped.md.</summary>
    public static IEnumerable<EmbeddedText> AnalyzerReleases => All.Where(t => t.Key.StartsWith("generator/", StringComparison.Ordinal));

    /// <summary>키로 한 건을 찾는다. 없으면 null.</summary>
    public static EmbeddedText? Find(string key) =>
        All.FirstOrDefault(t => string.Equals(t.Key, key, StringComparison.OrdinalIgnoreCase));

    /// <summary>MCP 도구 패키지 판(빌드 때 AssemblyMetadata XkxkUiPackageVersion 로 넣는다).</summary>
    public static string PackageVersion { get; } = ReadPackageVersion();

    private static IReadOnlyList<EmbeddedText> Load()
    {
        var assembly = typeof(EmbeddedDocs).Assembly;
        var list = new List<EmbeddedText>();
        foreach (var name in assembly.GetManifestResourceNames())
        {
            // LogicalName 의 RecursiveDir 는 빌드 OS 구분자를 쓰므로 / 로 맞춘다
            var key = name.Replace('\\', '/');
            if (!(key.StartsWith("docs/", StringComparison.Ordinal)
                  || key.StartsWith("publicapi/", StringComparison.Ordinal)
                  || key.StartsWith("generator/", StringComparison.Ordinal)))
            {
                continue;
            }
            using var stream = assembly.GetManifestResourceStream(name);
            if (stream is null)
            {
                continue;
            }
            using var reader = new StreamReader(stream, Encoding.UTF8, detectEncodingFromByteOrderMarks: true);
            var text = reader.ReadToEnd().Replace("\r\n", "\n");
            list.Add(new EmbeddedText(key, text.Split('\n')));
        }
        list.Sort((a, b) => string.CompareOrdinal(a.Key, b.Key));
        return list;
    }

    private static string ReadPackageVersion()
    {
        var value = typeof(EmbeddedDocs).Assembly
            .GetCustomAttributes<AssemblyMetadataAttribute>()
            .FirstOrDefault(a => a.Key == "XkxkUiPackageVersion")?.Value;
        return string.IsNullOrWhiteSpace(value) ? "0.0.0" : value!;
    }

    /// <summary>
    /// 문서 줄 배열에서 <paramref name="index"/> 줄이 속한 가장 가까운 제목(# 로 시작하는 줄)을 돌려준다.
    /// 코드 울타리(```) 안의 # 줄은 제목으로 보지 않는다.
    /// </summary>
    public static string HeadingOf(string[] lines, int index)
    {
        var heading = string.Empty;
        var inFence = false;
        for (var i = 0; i <= index && i < lines.Length; i++)
        {
            var line = lines[i];
            if (line.TrimStart().StartsWith("```", StringComparison.Ordinal))
            {
                inFence = !inFence;
                continue;
            }
            if (!inFence && line.StartsWith("#", StringComparison.Ordinal))
            {
                heading = line.TrimStart('#').Trim();
            }
        }
        return heading;
    }

    /// <summary>한 줄을 결과용 조각으로 줄인다(앞뒤 공백 제거, 최대 <paramref name="max"/> 글자).</summary>
    public static string Snippet(string line, int max = 240)
    {
        var s = line.Trim();
        return s.Length <= max ? s : s.Substring(0, max) + "…";
    }
}
