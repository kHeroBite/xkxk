// 문구 레지스트리 구현(D1·D2) — JSON 패턴·사전·덮어쓰기·추가 언어를 검증해 Loc 에 병합하고 XKUI0701~0704 를 보고한다
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using Avalonia.Platform;
using xkxk.frameworks.ui.shell.Localization;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// <see cref="IUiLocalizationRegistry"/> 구현. 앱 컨텍스트가 1개 만들고, 모듈용 보기(<see cref="ViewFor"/>)는 같은 상태를 진단 싱크·출처만 바꿔 본다.
/// </summary>
/// <remarks>
/// <para>문구 서비스(<see cref="Loc"/>)는 처음 등록할 때 얻는다 — 등록이 0 이면 Loc 를 건드리지 않는다(기본값 불변).</para>
/// <para>병합은 즉시 한다(플랫폼 준비 전 avares:// 만 보류 — UiLocalizationRegistry.Deferred.cs). 상태 잠금은 패턴·원본·보류 목록에만 쓰고, Loc 병합·진단 보고는 잠금 밖에서 한다. UI 스레드에서 부른다(Loc 규칙과 같음).</para>
/// </remarks>
internal sealed partial class UiLocalizationRegistry : IUiLocalizationRegistry
{
    private const string LangToken = "{lang}";
    private static readonly JsonDocumentOptions JsonOptions = new() { CommentHandling = JsonCommentHandling.Skip, AllowTrailingCommas = true };

    private readonly State _state;
    private readonly UiDiagnostics _sink;
    private readonly string? _owner;

    /// <summary>앱 수준 레지스트리를 만든다.</summary>
    /// <param name="loc">문구 서비스 공급(처음 등록할 때 1회 부른다).</param>
    /// <param name="diagnostics">진단 싱크(앱 Diagnostics).</param>
    internal UiLocalizationRegistry(Func<Loc> loc, UiDiagnostics diagnostics)
        : this(new State(loc ?? throw new ArgumentNullException(nameof(loc))), diagnostics, null)
    {
    }

    private UiLocalizationRegistry(State state, UiDiagnostics sink, string? owner)
    {
        ArgumentNullException.ThrowIfNull(sink);
        _state = state;
        _sink = sink;
        _owner = owner;
    }

    /// <inheritdoc />
    public IReadOnlyList<string> Sources
    {
        get
        {
            lock (_state.Gate)
            {
                return _state.Sources.ToArray();
            }
        }
    }

    /// <summary>같은 상태를 보는 모듈용 보기. 진단은 <paramref name="sink"/> 로, 진단 출처는 <paramref name="owner"/> 로 남긴다.</summary>
    internal UiLocalizationRegistry ViewFor(UiDiagnostics sink, string? owner) => new(_state, sink, owner);

    /// <inheritdoc />
    public IUiLocalizationRegistry AddJson(string pattern)
    {
        ArgumentNullException.ThrowIfNull(pattern);
        if (string.IsNullOrWhiteSpace(pattern) || !pattern.Contains(LangToken, StringComparison.Ordinal))
        {
            Report(UiDiagnosticIds.LocalizationSourceInvalid, UiDiagnosticSeverity.Error, $"사전 패턴 '{pattern}' 에 {LangToken} 이 없어 건너뛴다."); // i18n-ok 개발자 진단
            return this;
        }

        var loc = _state.Loc;
        lock (_state.Gate)
        {
            _state.Patterns.Add(pattern);
            _state.Sources.Add(pattern);
        }

        var read = 0;
        foreach (var code in loc.LanguageCodes)
        {
            read += LoadPattern(loc, pattern, code) ? 1 : 0;
        }

        UiModuleTimings.Mark("localization.load_loop"); // 진단판 전용(D-116 W-M6) — probe 뒤 언어 루프 끝까지(보류 등록·'사전 보류' 로그·나머지 언어)

        if (read == 0 && !IsDeferred(pattern))
        {
            Report(UiDiagnosticIds.LocalizationSourceUnreadable, UiDiagnosticSeverity.Warning, $"사전 패턴 '{pattern}' 로 읽은 언어 파일이 없다(기동은 계속)."); // i18n-ok 개발자 진단
        }

        loc.NotifyMerged();
        UiModuleTimings.Mark("localization.notify"); // 진단판 전용(D-116 W-M6) — 보류 확인·변경 알림
        return this;
    }

    /// <inheritdoc />
    public IUiLocalizationRegistry AddDictionary(string language, IReadOnlyDictionary<string, string> entries)
    {
        ArgumentNullException.ThrowIfNull(language);
        ArgumentNullException.ThrowIfNull(entries);
        if (string.IsNullOrWhiteSpace(language))
        {
            Report(UiDiagnosticIds.LocalizationSourceInvalid, UiDiagnosticSeverity.Error, "사전 언어 코드가 비어 있어 건너뛴다."); // i18n-ok 개발자 진단
            return this;
        }

        var loc = _state.Loc;
        var code = loc.NormalizeCode(language);
        var valid = new List<KeyValuePair<string, string>>(entries.Count);
        foreach (var (key, value) in entries)
        {
            if (string.IsNullOrWhiteSpace(key))
            {
                Report(UiDiagnosticIds.LocalizationSourceInvalid, UiDiagnosticSeverity.Error, $"사전({code})에 빈 키 항목이 있어 그 항목만 건너뛴다."); // i18n-ok 개발자 진단
                continue;
            }

            valid.Add(new KeyValuePair<string, string>(key, value ?? string.Empty));
        }

        lock (_state.Gate)
        {
            _state.Sources.Add("dictionary:" + code);
        }

        Merge(loc, code, valid, "dictionary:" + code);
        loc.NotifyMerged();
        return this;
    }

    /// <inheritdoc />
    public IUiLocalizationRegistry Override(string language, string key, string value)
    {
        ArgumentNullException.ThrowIfNull(language);
        ArgumentNullException.ThrowIfNull(key);
        ArgumentNullException.ThrowIfNull(value);
        if (string.IsNullOrWhiteSpace(language) || string.IsNullOrWhiteSpace(key))
        {
            Report(UiDiagnosticIds.LocalizationSourceInvalid, UiDiagnosticSeverity.Error, $"덮어쓰기 언어 '{language}'·키 '{key}' 중 빈 값이 있어 건너뛴다."); // i18n-ok 개발자 진단
            return this;
        }

        var loc = _state.Loc;
        var code = loc.NormalizeCode(language);
        loc.OverrideEntry(code, key, value);
        lock (_state.Gate)
        {
            _state.Sources.Add("override:" + code + ":" + key);
        }

        loc.NotifyMerged();
        return this;
    }

    /// <inheritdoc />
    public IUiLocalizationRegistry AddLanguage(UiLanguage language)
    {
        ArgumentNullException.ThrowIfNull(language);
        if (string.IsNullOrWhiteSpace(language.Code))
        {
            Report(UiDiagnosticIds.LocalizationSourceInvalid, UiDiagnosticSeverity.Error, "추가 언어 코드가 비어 있어 건너뛴다."); // i18n-ok 개발자 진단
            return this;
        }

        var loc = _state.Loc;
        var code = loc.NormalizeCode(language.Code);
        var created = loc.EnsureLanguage(code, language.Name);
        string[] patterns;
        lock (_state.Gate)
        {
            _state.Sources.Add("language:" + code);
            patterns = created ? _state.Patterns.ToArray() : Array.Empty<string>();
        }

        // 새로 생긴 언어면 이미 더한 패턴을 그 언어로 읽는다(언어 파일이 없는 패턴은 조용히 건너뛴다).
        foreach (var pattern in patterns)
        {
            LoadPattern(loc, pattern, code);
        }

        if (!loc.HasEntries(code) && !DeferLanguageCheck(code))
        {
            Report(UiDiagnosticIds.LocalizationLanguageMissing, UiDiagnosticSeverity.Info, $"추가 언어 '{code}' 의 사전이 없어 문구는 {Loc.DefaultLanguage} 로 대체된다."); // i18n-ok 개발자 진단
        }

        loc.NotifyMerged();
        return this;
    }

    /// <summary>패턴을 한 언어로 읽어 병합한다. 파일이 없으면 false(진단 없음), 파일이 있는데 깨졌으면 XKUI0703 뒤 false.</summary>
    private bool LoadPattern(Loc loc, string pattern, string code)
    {
        var path = pattern.Replace(LangToken, code, StringComparison.Ordinal);
        if (DeferDuringBuild(path) && TryDefer(pattern, path))
        {
            return false; // Build 중 avares:// 이고 자산 로더가 없음이 확인됨 — 열어 보지 않고 바로 보류(D-102, 예외 0). 적재는 FlushDeferred 가 한다(UiLocalizationRegistry.Build.cs)
        }

        Stream? stream;
        try
        {
            stream = Open(path);
        }
        catch (Exception ex)
        {
            if (TryDefer(pattern, path))
            {
                return false; // 플랫폼 준비 전 — 보류, 준비 뒤 FlushDeferred 가 다시 읽는다(D-31)
            }

            Report(UiDiagnosticIds.LocalizationSourceUnreadable, UiDiagnosticSeverity.Warning, $"사전 '{path}' 를 열지 못했다: {ex.Message}"); // i18n-ok 개발자 진단
            return false;
        }

        if (stream is null)
        {
            Loc.LogMerge($"사전 없음 lang={code} path={path} — 건너뜀"); // i18n-ok 개발자 진단
            return false;
        }

        try
        {
            using (stream)
            using (var doc = JsonDocument.Parse(stream, JsonOptions))
            {
                var entries = new List<KeyValuePair<string, string>>();
                foreach (var p in doc.RootElement.EnumerateObject())
                {
                    if (p.Value.ValueKind == JsonValueKind.String && !string.IsNullOrWhiteSpace(p.Name))
                    {
                        entries.Add(new KeyValuePair<string, string>(p.Name, p.Value.GetString() ?? string.Empty));
                    }
                }

                Merge(loc, code, entries, path);
                return true;
            }
        }
        catch (Exception ex)
        {
            Report(UiDiagnosticIds.LocalizationSourceUnreadable, UiDiagnosticSeverity.Warning, $"사전 '{path}' 를 읽지 못했다: {ex.Message}"); // i18n-ok 개발자 진단
            return false;
        }
    }

    /// <summary>avares:// 는 앱 리소스로, 그 밖은 파일 경로로 연다. 없으면 null.</summary>
    private static Stream? Open(string path)
    {
        if (path.StartsWith("avares://", StringComparison.OrdinalIgnoreCase))
        {
            var uri = new Uri(path);
            return AssetLoader.Exists(uri) ? AssetLoader.Open(uri) : null;
        }

        return File.Exists(path) ? File.OpenRead(path) : null;
    }

    /// <summary>새 키만 더하고, 같은 키는 먼저 값을 유지하며 키마다 XKUI0702 를 남긴다.</summary>
    private void Merge(Loc loc, string code, IEnumerable<KeyValuePair<string, string>> entries, string source)
    {
        var duplicates = new List<string>();
        loc.MergeEntries(code, entries, duplicates);
        foreach (var key in duplicates)
        {
            Report(UiDiagnosticIds.LocalizationKeyDuplicate, UiDiagnosticSeverity.Warning, $"같은 키 lang={code} key={key} ({source}) — 먼저 값 유지, 바꾸려면 Override 를 쓴다."); // i18n-ok 개발자 진단
        }
    }

    private void Report(string id, UiDiagnosticSeverity severity, string message) => _sink.Report(new UiDiagnostic(id, severity, message, _owner));

    /// <summary>앱 레지스트리와 모듈 보기가 함께 쓰는 상태.</summary>
    private sealed partial class State
    {
        private readonly Lazy<Loc> _loc;

        internal State(Func<Loc> loc) => _loc = new Lazy<Loc>(loc);

        internal object Gate { get; } = new();

        internal List<string> Patterns { get; } = new();

        internal List<string> Sources { get; } = new();

        internal Loc Loc => _loc.Value;
    }
}
