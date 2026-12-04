// MCP 도구 validate_manifest — 매니페스트 본문이나 파일·폴더를 실제 생성기로 검증해 {ok, diagnostics[]} 를 돌려준다(부록 a21 §6.4)
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.IO;
using System.Linq;
using ModelContextProtocol.Server;
using xkxk.frameworks.ui.mcp.Data;

namespace xkxk.frameworks.ui.mcp.Tools;

/// <summary>validate_manifest 결과. <see cref="Files"/> 는 검증한 매니페스트 경로 목록이다.</summary>
internal sealed record ManifestToolResult(
    bool Ok,
    bool Generated,
    IReadOnlyList<string> Files,
    IReadOnlyList<ManifestCheckDiagnostic> Diagnostics,
    string? Error);

[McpServerToolType]
public static class ManifestTools
{
    private const string InlineName = "inline.xkxkui.json";
    private const int MaxFiles = 200;

    /// <summary>매니페스트 검증 도구.</summary>
    [McpServerTool(Name = "validate_manifest", ReadOnly = true, Idempotent = true, OpenWorld = false)]
    [Description("별별UI 매니페스트(*.xkxkui.json)를 실제 소스 생성기(xkxk.frameworks.ui.generators)로 돌려 빌드와 같은 규칙으로 검증한다. json(본문) 또는 path(파일이나 폴더) 중 하나를 준다. 폴더면 아래 *.xkxkui.json 전부(bin·obj 제외)를 함께 검증한다(메뉴가 다른 파일의 명령을 참조하므로). 결과는 {ok, generated, files[], diagnostics[{id, severity, message, file, line, column}], error} JSON 이고 ok 는 Error 진단 0건이다.")]
    public static string ValidateManifest(
        [Description("매니페스트 JSON 본문. path 와 함께 주면 json 을 쓴다")] string? json = null,
        [Description("매니페스트 파일 또는 폴더 경로(절대 경로 또는 현재 폴더 기준)")] string? path = null,
        [Description("생성 코드 네임스페이스(빌드의 RootNamespace). 기본 XkxkUiApp")] string? rootNamespace = null,
        [Description("진단 문구 언어(ko·en 등). 기본 ko")] string? culture = null)
        => ToolJson.Serialize(Run(json, path, rootNamespace, culture));

    /// <summary>검증 본체(자체 확인에서도 쓴다).</summary>
    internal static ManifestToolResult Run(string? json, string? path, string? rootNamespace, string? culture)
    {
        var none = Array.Empty<ManifestCheckDiagnostic>();
        List<ManifestInput> inputs;
        if (!string.IsNullOrEmpty(json))
        {
            inputs = new List<ManifestInput> { new(InlineName, json!) };
        }
        else if (!string.IsNullOrWhiteSpace(path))
        {
            var error = Collect(path!, out inputs);
            if (error is not null)
            {
                return new ManifestToolResult(false, false, Array.Empty<string>(), none, error);
            }
        }
        else
        {
            return new ManifestToolResult(false, false, Array.Empty<string>(), none, "json 또는 path 중 하나를 주어야 한다.");
        }

        var result = ManifestValidator.Validate(inputs, rootNamespace ?? string.Empty, culture ?? "ko");
        return new ManifestToolResult(result.Ok, result.Generated, inputs.Select(i => i.Path).ToList(), result.Diagnostics, null);
    }

    /// <summary>경로에서 매니페스트를 모은다. 오류면 문구를, 성공이면 null 을 돌려준다.</summary>
    private static string? Collect(string path, out List<ManifestInput> inputs)
    {
        inputs = new List<ManifestInput>();
        string full;
        try
        {
            full = Path.GetFullPath(path);
        }
        catch (Exception ex) when (ex is ArgumentException or NotSupportedException or PathTooLongException)
        {
            return "경로가 올바르지 않다: " + ex.Message;
        }

        IEnumerable<string> files;
        if (File.Exists(full))
        {
            files = new[] { full };
        }
        else if (Directory.Exists(full))
        {
            files = Directory.EnumerateFiles(full, "*" + ManifestValidator.Extension, SearchOption.AllDirectories)
                .Where(f => !IsBuildOutput(full, f))
                .OrderBy(f => f, StringComparer.Ordinal)
                .Take(MaxFiles + 1)
                .ToList();
        }
        else
        {
            return "경로가 없다: " + full;
        }

        foreach (var file in files)
        {
            if (inputs.Count >= MaxFiles)
            {
                return "매니페스트가 너무 많다(최대 " + MaxFiles + "개).";
            }
            try
            {
                inputs.Add(new ManifestInput(file, File.ReadAllText(file)));
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                return "읽기 실패: " + file + " — " + ex.Message;
            }
        }
        return inputs.Count == 0 ? "폴더 안에 *" + ManifestValidator.Extension + " 파일이 없다: " + full : null;
    }

    /// <summary>bin·obj 아래 사본은 뺀다(생성기 소비자 props 와 같은 규칙).</summary>
    private static bool IsBuildOutput(string root, string file)
    {
        var relative = Path.GetRelativePath(root, file).Replace('\\', '/');
        return relative.Split('/').Any(s => string.Equals(s, "bin", StringComparison.OrdinalIgnoreCase)
                                            || string.Equals(s, "obj", StringComparison.OrdinalIgnoreCase));
    }
}
