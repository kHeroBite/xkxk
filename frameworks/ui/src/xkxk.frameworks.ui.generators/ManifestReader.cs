// 매니페스트 파일 하나를 System.Text.Json 으로 읽어 값 동등 모델과 진단으로 바꾼다(부록 a20 §3·§4.3)
using System;
using System.Collections.Generic;
using System.Collections.Immutable;
using System.Text.Json;
using Microsoft.CodeAnalysis.CSharp;

namespace xkxk.frameworks.ui.generators;

/// <summary>
/// <c>*.xkxkui.json</c> 한 파일의 구문·형식 검사기. 파일 사이 검사(id 중복·참조)는 <see cref="MenuCommandEmitter"/> 가 맡는다.
/// 오류가 난 항목은 모델에 넣지 않고 진단만 남긴다(조용히 빼지 않는다, a20 §2).
/// </summary>
internal sealed partial class ManifestReader
{
    public const string SchemaValue = "xkxkui-manifest/1";

    private static readonly JsonDocumentOptions s_options = new()
    {
        AllowTrailingCommas = true,
        CommentHandling = JsonCommentHandling.Skip,
    };

    private readonly string _path;
    private readonly ImmutableArray<ManifestDiagnostic>.Builder _diagnostics = ImmutableArray.CreateBuilder<ManifestDiagnostic>();
    private readonly ImmutableArray<ManifestWindow>.Builder _windows = ImmutableArray.CreateBuilder<ManifestWindow>();
    private readonly ImmutableArray<ManifestIcon>.Builder _icons = ImmutableArray.CreateBuilder<ManifestIcon>();
    private readonly ImmutableArray<ManifestString>.Builder _strings = ImmutableArray.CreateBuilder<ManifestString>();
    private bool _itemFailed;

    private ManifestReader(string path) => _path = path;

    /// <summary>파일 경로와 본문으로 모델을 만든다. 본문이 null 이면 읽기 실패 진단을 낸다.</summary>
    public static ManifestFile Read(string path, string? text)
    {
        var reader = new ManifestReader(path);
        var commands = ImmutableArray.CreateBuilder<ManifestCommand>();
        var menus = ImmutableArray.CreateBuilder<ManifestMenu>();
        reader.ReadRoot(text, commands, menus);
        return new ManifestFile(path,
            new EquatableArray<ManifestCommand>(commands.ToImmutable()),
            new EquatableArray<ManifestMenu>(menus.ToImmutable()),
            new EquatableArray<ManifestWindow>(reader._windows.ToImmutable()),
            new EquatableArray<ManifestIcon>(reader._icons.ToImmutable()),
            new EquatableArray<ManifestString>(reader._strings.ToImmutable()),
            new EquatableArray<ManifestDiagnostic>(reader._diagnostics.ToImmutable()));
    }

    private void ReadRoot(string? text, ImmutableArray<ManifestCommand>.Builder commands, ImmutableArray<ManifestMenu>.Builder menus)
    {
        if (text is null)
        {
            Report("XKUIGEN001", "ReadFailed");
            return;
        }

        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(text, s_options);
        }
        catch (JsonException ex)
        {
            ReportAt("XKUIGEN001", (int)(ex.LineNumber ?? 0), (int)(ex.BytePositionInLine ?? 0), "JsonSyntax", ex.Message);
            return;
        }

        using (document)
        {
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object)
            {
                Report("XKUIGEN001", "RootNotObject");
                return;
            }

            if (!root.TryGetProperty("schema", out var schema))
            {
                Report("XKUIGEN004", "MissingKey", "schema");
                return;
            }
            if (schema.ValueKind != JsonValueKind.String || schema.GetString() != SchemaValue)
            {
                Report("XKUIGEN001", "SchemaMismatch", SchemaValue);
                return;
            }

            foreach (var property in root.EnumerateObject())
            {
                switch (property.Name)
                {
                    case "schema":
                        break;
                    case "commands":
                        ReadArray(property.Value, "commands", (e, p, i) => ReadCommand(e, p, i, commands));
                        break;
                    case "menus":
                        ReadArray(property.Value, "menus", (e, p, i) => ReadMenu(e, p, i, menus));
                        break;
                    case "windows":
                        ReadArray(property.Value, "windows", ReadWindow);
                        break;
                    case "icons":
                        ReadArray(property.Value, "icons", ReadIcon);
                        break;
                    case "strings":
                        ReadArray(property.Value, "strings", ReadString);
                        break;
                    default:
                        UnknownKey(property.Name);
                        break;
                }
            }
        }
    }

    private void ReadArray(JsonElement value, string path, Action<JsonElement, string, int> readItem)
    {
        if (value.ValueKind != JsonValueKind.Array)
        {
            Report("XKUIGEN004", "NotArray", path);
            return;
        }
        var index = 0;
        foreach (var item in value.EnumerateArray())
        {
            var itemPath = path + "[" + index + "]";
            if (item.ValueKind != JsonValueKind.Object)
            {
                Report("XKUIGEN004", "NotObject", itemPath);
            }
            else
            {
                readItem(item, itemPath, index);
            }
            index++;
        }
    }

    private ManifestValue? Text(JsonElement e, string path, string key, bool required = false)
    {
        if (!e.TryGetProperty(key, out var value) || value.ValueKind == JsonValueKind.Null)
        {
            if (required)
            {
                Fail("MissingKey", path + "." + key);
            }
            return null;
        }
        var result = ToValue(value, path + "." + key);
        if (result is { IsSymbol: false, Text.Length: 0 } && required)
        {
            Fail("EmptyString", path + "." + key);
        }
        return result;
    }

    private ManifestValue? ToValue(JsonElement value, string path)
    {
        if (value.ValueKind != JsonValueKind.String)
        {
            Fail("NotString", path);
            return null;
        }
        var text = value.GetString() ?? string.Empty;
        if (!text.StartsWith("@", StringComparison.Ordinal))
        {
            return new ManifestValue(text, false);
        }
        var symbol = text.Substring(1);
        if (!IsSymbol(symbol))
        {
            Fail("InvalidSymbol", path, text);
            return null;
        }
        return new ManifestValue(symbol, true);
    }

    private string? Method(JsonElement e, string path, string key, bool required = false)
    {
        var value = Text(e, path, key, required);
        if (value is { IsSymbol: false })
        {
            Fail("NotMethodRef", path + "." + key);
            return null;
        }
        return value?.Text;
    }

    private bool? Bool(JsonElement e, string path, string key)
    {
        if (!e.TryGetProperty(key, out var value))
        {
            return null;
        }
        if (value.ValueKind is JsonValueKind.True or JsonValueKind.False)
        {
            return value.GetBoolean();
        }
        Fail("NotBool", path + "." + key);
        return null;
    }

    private string? When(JsonElement e, string path)
    {
        var value = Text(e, path, "when");
        if (value is null)
        {
            return null;
        }
        if (value.IsSymbol || value.Text.Trim().Length == 0)
        {
            Fail("WhenEmpty", path + ".when");
            return null;
        }
        foreach (var ch in value.Text)
        {
            if (!(char.IsLetterOrDigit(ch) || ch is '_' or ' ' or '&' or '|' or '!' or '(' or ')'))
            {
                Fail("WhenChars", path + ".when");
                return null;
            }
        }
        return value.Text.Trim();
    }

    /// <summary>
    /// 점으로 이은 C# 식별자인지 본다. 기호를 해석하지는 않는다(a20 §3.4).
    /// 한 마디짜리 기본 제공 형식 키워드(예 <c>string</c>)는 형식 참조(<c>args: "@string"</c>, a20 §9.9)로 허용한다.
    /// </summary>
    internal static bool IsSymbol(string text)
    {
        if (text.Length == 0)
        {
            return false;
        }
        if (SyntaxFacts.IsPredefinedType(SyntaxFacts.GetKeywordKind(text)))
        {
            return true;
        }
        foreach (var part in text.Split('.'))
        {
            if (!SyntaxFacts.IsValidIdentifier(part) || SyntaxFacts.GetKeywordKind(part) != SyntaxKind.None)
            {
                return false;
            }
        }
        return true;
    }

    private void CheckKeys(JsonElement e, string path, HashSet<string> known)
    {
        foreach (var property in e.EnumerateObject())
        {
            if (!known.Contains(property.Name))
            {
                UnknownKey(path + "." + property.Name);
            }
        }
    }

    private void UnknownKey(string path) => Report("XKUIGEN002", "UnknownKey", path);

    private void Fail(string key, params string[] args) => FailWith("XKUIGEN004", key, args);

    /// <summary>항목을 실패로 표시하고 진단을 남긴다(실패 항목은 모델에 넣지 않는다).</summary>
    private void FailWith(string id, string key, params string[] args)
    {
        _itemFailed = true;
        Report(id, key, args);
    }

    private void Report(string id, string key, params string[] args) => ReportAt(id, 0, 0, key, args);

    /// <summary>진단을 남긴다. 문구는 리소스 키와 인자로만 담고 출력 때 문화권에 맞게 만든다(a20 §4.3).</summary>
    private void ReportAt(string id, int line, int column, string key, params string[] args)
    {
        _diagnostics.Add(new ManifestDiagnostic(id, _path, line, column, key,
            new EquatableArray<string>(ImmutableArray.Create(args))));
    }
}
