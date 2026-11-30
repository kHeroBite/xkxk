// 시험대 리소스(avares Scenarios/)의 시나리오 JSON 을 나열·읽기·해석하는 로더(B15 D4)
using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Avalonia.Platform;

namespace xkxk.frameworks.ui.testbed.Scenarios;

/// <summary>
/// 시나리오를 <c>avares://xkxk.frameworks.ui.testbed/Scenarios/&lt;이름&gt;.json</c> 에서 읽는다(3호스트 공통, 파일 경로 의존 없음).
/// sha256 은 리소스 원본 바이트의 소문자 16진이다 — 판정기가 저장소 파일 바이트로 같은 값을 계산해 낡은 빌드를 잡는다.
/// </summary>
public static class ScenarioLoader
{
    /// <summary>시나리오 리소스 폴더 URI 다(끝 빗금 포함).</summary>
    public const string FolderUri = "avares://xkxk.frameworks.ui.testbed/Scenarios/";

    private const string Extension = ".json";

    /// <summary>JSON 본문을 시나리오로 해석한다. 형식 오류는 위치를 담은 <see cref="FormatException"/> 으로 던진다.</summary>
    public static TestbedScenario Parse(string json)
    {
        ArgumentNullException.ThrowIfNull(json);
        if (json.Length > 0 && json[0] == '﻿') { json = json.Substring(1); }

        TestbedScenario? scenario;
        try
        {
            scenario = JsonSerializer.Deserialize(json, ScenarioJsonContext.Default.TestbedScenario);
        }
        catch (JsonException ex)
        {
            throw new FormatException(
                "scenario json: line " + ((ex.LineNumber ?? 0) + 1) + ", byte " + ((ex.BytePositionInLine ?? 0) + 1)
                + " (path " + (ex.Path ?? "$") + "): " + ex.Message, ex);
        }

        if (scenario is null) { throw new FormatException("scenario json: root is null"); }
        if (scenario.Schema is not null && !string.Equals(scenario.Schema, TestbedScenario.SchemaId, StringComparison.Ordinal))
        {
            throw new FormatException("scenario json: unsupported schema '" + scenario.Schema + "' (expected " + TestbedScenario.SchemaId + ")");
        }

        Normalize(scenario);
        return scenario;
    }

    /// <summary>리소스에 든 시나리오를 이름 순으로 나열한다. 각 항목은 (이름, sha256) 이다.</summary>
    public static IReadOnlyList<(string Name, string Sha256)> List()
    {
        var names = new SortedSet<string>(StringComparer.Ordinal);
        foreach (var uri in AssetLoader.GetAssets(new Uri(FolderUri), null))
        {
            var file = System.IO.Path.GetFileName(Uri.UnescapeDataString(uri.AbsolutePath));
            if (file.EndsWith(Extension, StringComparison.OrdinalIgnoreCase))
            {
                names.Add(file.Substring(0, file.Length - Extension.Length));
            }
        }

        var list = new List<(string Name, string Sha256)>(names.Count);
        foreach (var name in names)
        {
            list.Add((name, Sha256Hex(ReadBytes(name))));
        }

        return list;
    }

    /// <summary>
    /// 이름으로 시나리오를 읽어 (모델, 본문, sha256) 을 돌려준다. 없으면 <see cref="FileNotFoundException"/>,
    /// 이름 형식이 틀리면 <see cref="ArgumentException"/>, 해석 오류는 <see cref="FormatException"/> 이다.
    /// 모델의 Name 이 비어 있으면 파일 이름으로 채운다.
    /// </summary>
    public static (TestbedScenario Scenario, string Text, string Sha256) Load(string name)
    {
        var bytes = ReadBytes(name);
        var text = new UTF8Encoding(false).GetString(bytes);
        var scenario = Parse(text);
        if (string.IsNullOrEmpty(scenario.Name)) { scenario.Name = name; }
        return (scenario, text, Sha256Hex(bytes));
    }

    /// <summary>바이트의 SHA-256 을 소문자 16진 문자열로 돌려준다(json= 본문은 UTF-8 바이트로 계산).</summary>
    public static string Sha256Hex(byte[] bytes)
    {
        ArgumentNullException.ThrowIfNull(bytes);
        return Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
    }

    /// <summary>이름이 영문 소문자·숫자·밑줄·하이픈만으로 된 시나리오 이름인지 본다(경로 탈출 차단).</summary>
    public static bool IsValidName(string? name)
    {
        if (string.IsNullOrEmpty(name) || name.Length > 64) { return false; }
        foreach (var c in name)
        {
            if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_' || c == '-')) { return false; }
        }

        return true;
    }

    private static byte[] ReadBytes(string name)
    {
        if (!IsValidName(name)) { throw new ArgumentException("invalid scenario name: " + name, nameof(name)); }
        var uri = new Uri(FolderUri + name + Extension);
        if (!AssetLoader.Exists(uri)) { throw new FileNotFoundException("scenario not found: " + name, uri.ToString()); }
        using var stream = AssetLoader.Open(uri);
        using var ms = new MemoryStream();
        stream.CopyTo(ms);
        return ms.ToArray();
    }

    // JSON 에 null 로 적힌 목록·사전을 빈 값으로 바꿔 적용기가 null 검사 없이 돌게 한다.
    private static void Normalize(TestbedScenario s)
    {
        s.Icons ??= new();
        s.Commands ??= new();
        s.Windows ??= new();
        s.Menus ??= new();
        s.Docks ??= new();
        s.Run ??= new();
        s.Open ??= new();
        if (s.Strings is not null)
        {
            s.Strings.Add ??= new();
            s.Strings.Override ??= new();
        }
    }
}
