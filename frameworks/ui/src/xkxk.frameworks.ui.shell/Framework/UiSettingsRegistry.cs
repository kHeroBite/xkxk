// 설정 페이지 레지스트리 구현(D4) — 페이지 등록·숨김·제거와 범주 실효 순서(CategoryIds)를 관리하고 XKUI0801~0803 을 보고한다
using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.Linq;
using Avalonia.Controls;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// <see cref="IUiSettingsRegistry"/> 구현. 앱 컨텍스트가 1개 만들고, 모듈용 보기(<see cref="ViewFor"/>)는 같은 상태를 진단 싱크·출처만 바꿔 본다.
/// </summary>
/// <remarks>
/// <para>정적 가변 상태는 없다. 상태는 인스턴스(<see cref="State"/>)에만 둔다.</para>
/// <para>잠금은 1개이며 구성 대리자 호출·Changed 발생·진단 보고는 잠금 밖에서 한다. Changed 의 sender 는 앱 수준 인스턴스다.</para>
/// </remarks>
internal sealed class UiSettingsRegistry : IUiSettingsRegistry
{
    /// <summary>내장 범주와 정렬 순서. 순서는 SettingsCategoryId 열거 순서(Appearance·Window·Language·Layout·System)와 같다.</summary>
    private static readonly (string Id, int Order)[] BuiltIns =
    {
        (ShellSettingsIds.Appearance, 100),
        (ShellSettingsIds.Window, 200),
        (ShellSettingsIds.Language, 300),
        (ShellSettingsIds.Layout, 400),
        (ShellSettingsIds.System, 500),
    };

    private readonly State _state;
    private readonly UiDiagnostics _sink;
    private readonly string? _owner;

    /// <summary>앱 수준 레지스트리를 만든다.</summary>
    /// <param name="diagnostics">진단 싱크(앱 Diagnostics).</param>
    internal UiSettingsRegistry(UiDiagnostics diagnostics)
        : this(new State(), diagnostics, null)
    {
        _state.Root = this;
    }

    private UiSettingsRegistry(State state, UiDiagnostics sink, string? owner)
    {
        ArgumentNullException.ThrowIfNull(sink);
        _state = state;
        _sink = sink;
        _owner = owner;
    }

    /// <inheritdoc />
    public event EventHandler<UiRegistryChangedEventArgs>? Changed
    {
        add { lock (_state.Gate) { _state.Changed += value; } }
        remove { lock (_state.Gate) { _state.Changed -= value; } }
    }

    /// <inheritdoc />
    public IReadOnlyList<UiSettingsPageDefinition> Definitions
    {
        get
        {
            lock (_state.Gate)
            {
                return _state.Pages.OrderBy(p => p.Order).ToArray(); // OrderBy 는 안정 정렬 — 같은 Order 는 등록 순.
            }
        }
    }

    /// <inheritdoc />
    public IReadOnlyList<string> CategoryIds
    {
        get
        {
            lock (_state.Gate)
            {
                return BuiltIns.Select(b => (b.Id, b.Order))
                    .Concat(_state.Pages.Select(p => (p.Id, p.Order)))
                    .Where(c => !_state.Hidden.Contains(c.Id))
                    .OrderBy(c => c.Order) // 안정 정렬 — 같은 Order 는 내장 다음 등록 순.
                    .Select(c => c.Id)
                    .ToArray();
            }
        }
    }

    /// <summary>같은 상태를 보는 모듈용 보기. 진단은 <paramref name="sink"/> 로, 진단 출처는 <paramref name="owner"/> 로 남긴다.</summary>
    internal UiSettingsRegistry ViewFor(UiDiagnostics sink, string? owner) => new(_state, sink, owner);

    /// <inheritdoc />
    public bool AddPage(string id, Action<UiSettingsPageOptions> configure)
    {
        ArgumentNullException.ThrowIfNull(configure);
        return Add(id, new UiSettingsPageOptions(), configure);
    }

    /// <inheritdoc />
    public bool AddPage<TPage>(string id, Action<UiSettingsPageOptions> configure)
        where TPage : Control, new()
    {
        ArgumentNullException.ThrowIfNull(configure);
        return Add(id, new UiSettingsPageOptions { CreateContent = _ => new TPage() }, configure);
    }

    /// <inheritdoc />
    public bool Hide(string categoryId)
    {
        ArgumentNullException.ThrowIfNull(categoryId);
        bool known;
        bool added;
        lock (_state.Gate)
        {
            known = IsBuiltIn(categoryId) || IndexOf(categoryId) >= 0;
            added = known && _state.Hidden.Add(categoryId);
        }

        if (!known)
        {
            Report(UiDiagnosticIds.SettingsCategoryNotFound, UiDiagnosticSeverity.Warning, $"숨기려는 설정 범주 '{categoryId}' 가 없어 무시한다."); // i18n-ok 개발자 진단
        }
        else if (added)
        {
            Raise(UiRegistryChangeKind.VisibilityChanged, categoryId);
        }

        return known;
    }

    /// <inheritdoc />
    public bool Remove(string id)
    {
        ArgumentNullException.ThrowIfNull(id);
        lock (_state.Gate)
        {
            var i = IndexOf(id);
            if (i < 0)
            {
                return false;
            }

            _state.Pages.RemoveAt(i);
        }

        Raise(UiRegistryChangeKind.Removed, id);
        return true;
    }

    /// <inheritdoc />
    public bool TryGet(string id, [NotNullWhen(true)] out UiSettingsPageDefinition? definition)
    {
        ArgumentNullException.ThrowIfNull(id);
        lock (_state.Gate)
        {
            var i = IndexOf(id);
            definition = i < 0 ? null : _state.Pages[i];
        }

        return definition is not null;
    }

    private static bool IsBuiltIn(string id) => Array.Exists(BuiltIns, b => string.Equals(b.Id, id, StringComparison.Ordinal));

    /// <summary>ID 검증 → 구성 대리자(잠금 밖) → 중복 검사·등록(잠금 안) → Changed(잠금 밖).</summary>
    private bool Add(string? id, UiSettingsPageOptions options, Action<UiSettingsPageOptions> configure)
    {
        if (string.IsNullOrWhiteSpace(id) || UiRegistryOwners.IsReserved(id))
        {
            Report(UiDiagnosticIds.SettingsPageIdInvalid, UiDiagnosticSeverity.Error, $"설정 페이지 ID '{id}' 가 비었거나 예약 접두어({UiRegistryOwners.ReservedPrefix})를 써서 등록하지 않는다."); // i18n-ok 개발자 진단
            return false;
        }

        configure(options);
        var definition = new UiSettingsPageDefinition(id, _owner ?? UiRegistryOwners.App, options.TitleKey, options.Title, options.Order, options.CreateContent, options.Reset);
        bool duplicate;
        lock (_state.Gate)
        {
            duplicate = IndexOf(id) >= 0;
            if (!duplicate)
            {
                _state.Pages.Add(definition);
            }
        }

        if (duplicate)
        {
            Report(UiDiagnosticIds.SettingsPageDuplicate, UiDiagnosticSeverity.Error, $"설정 페이지 '{id}' 가 이미 있어 첫 등록을 유지한다."); // i18n-ok 개발자 진단
            return false;
        }

        Raise(UiRegistryChangeKind.Added, id);
        return true;
    }

    /// <summary>잠금 안에서 부른다.</summary>
    private int IndexOf(string id) => _state.Pages.FindIndex(p => string.Equals(p.Id, id, StringComparison.Ordinal));

    private void Raise(UiRegistryChangeKind kind, string id)
    {
        EventHandler<UiRegistryChangedEventArgs>? handler;
        lock (_state.Gate)
        {
            handler = _state.Changed;
        }

        handler?.Invoke(_state.Root, new UiRegistryChangedEventArgs(kind, id)); // 잠금 밖. 구독자 예외는 삼키지 않는다.
    }

    private void Report(string id, UiDiagnosticSeverity severity, string message) => _sink.Report(new UiDiagnostic(id, severity, message, _owner));

    /// <summary>앱 레지스트리와 모듈 보기가 함께 쓰는 상태.</summary>
    private sealed class State
    {
        internal object Gate { get; } = new();

        internal List<UiSettingsPageDefinition> Pages { get; } = new();

        internal HashSet<string> Hidden { get; } = new(StringComparer.Ordinal);

        internal EventHandler<UiRegistryChangedEventArgs>? Changed { get; set; }

        /// <summary>Changed 의 sender(앱 수준 인스턴스). 앱 생성자에서 1회 정한다.</summary>
        internal UiSettingsRegistry? Root { get; set; }
    }
}
