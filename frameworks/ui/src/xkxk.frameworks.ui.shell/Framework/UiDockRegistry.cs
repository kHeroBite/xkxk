// 독 패널 레지스트리 구현(D5) — ID 검증·중복 거부·정의 복사·변경 알림, 레이아웃 생성 뒤 등록 XKUI0904·내용 생성 예외 XKUI0903 을 보고한다
using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using Avalonia.Controls;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// <see cref="IUiDockRegistry"/> 구현. 앱 컨텍스트가 1개 만들고, 모듈용 보기(<see cref="ViewFor"/>)는 같은 상태를 진단 싱크·등록 주체만 바꿔 본다.
/// </summary>
/// <remarks>
/// <para>정적 가변 상태가 없다. 상태는 인스턴스(공유 <see cref="State"/>)에만 있다.</para>
/// <para>잠금은 1개이며 구성 대리자 호출·진단 보고·<see cref="IUiDockRegistry.Changed"/> 발생은 잠금 밖에서 한다.</para>
/// <para>레이아웃 생성 쪽(DockLayoutBuilder)은 <see cref="Definitions"/> 를 읽어 탭을 만들고 <see cref="MarkLayoutBuilt"/> 를 부르며,
/// 내용은 <see cref="CreateContent"/> 로 만든다(예외 → null + XKUI0903).</para>
/// </remarks>
internal sealed class UiDockRegistry : IUiDockRegistry
{
    private readonly State _state;
    private readonly UiDiagnostics _sink;
    private readonly string _owner;

    /// <summary>앱 수준 레지스트리를 만든다(등록 주체 <see cref="UiRegistryOwners.App"/>).</summary>
    /// <param name="diagnostics">진단 싱크(앱 Diagnostics).</param>
    internal UiDockRegistry(UiDiagnostics diagnostics)
        : this(new State(), diagnostics, UiRegistryOwners.App)
    {
    }

    private UiDockRegistry(State state, UiDiagnostics sink, string owner)
    {
        ArgumentNullException.ThrowIfNull(sink);
        ArgumentNullException.ThrowIfNull(owner);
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
    public IReadOnlyList<UiDockPanelDefinition> Definitions
    {
        get
        {
            lock (_state.Gate)
            {
                return _state.Items.ToArray();
            }
        }
    }

    /// <summary>레이아웃이 이미 만들어졌는지. 그 뒤의 등록은 다음 레이아웃 초기화 때 반영된다(XKUI0904).</summary>
    internal bool LayoutBuilt
    {
        get
        {
            lock (_state.Gate)
            {
                return _state.LayoutBuilt;
            }
        }
    }

    /// <summary>같은 상태를 보는 모듈용 보기. 진단은 <paramref name="sink"/> 로, 등록 주체·진단 출처는 <paramref name="owner"/> 로 남긴다.</summary>
    internal UiDockRegistry ViewFor(UiDiagnostics sink, string owner) => new(_state, sink, owner);

    /// <summary>레이아웃 생성 쪽이 레이아웃을 만든 직후 부른다. 이후 등록은 XKUI0904(Info)를 남긴다.</summary>
    internal void MarkLayoutBuilt()
    {
        lock (_state.Gate)
        {
            _state.LayoutBuilt = true;
        }
    }

    /// <summary>
    /// 정의의 내용 생성 대리자를 부른다. 대리자가 없으면 null(빈 패널), 예외를 던지면 XKUI0903(Error)을 남기고 null 이다(기동 계속).
    /// </summary>
    /// <param name="panel">패널 정의.</param>
    /// <param name="context">내용 생성 문맥.</param>
    internal Control? CreateContent(UiDockPanelDefinition panel, UiDockPanelContext context)
    {
        ArgumentNullException.ThrowIfNull(panel);
        ArgumentNullException.ThrowIfNull(context);
        if (panel.CreateContent is not { } create)
        {
            return null;
        }

        try
        {
            return create(context);
        }
        catch (Exception ex)
        {
            _sink.Report(new UiDiagnostic(UiDiagnosticIds.DockPanelContentFailed, UiDiagnosticSeverity.Error,
                $"독 패널 '{panel.Id}' 의 내용을 만들지 못해 빈 패널로 둔다: {ex.Message}", panel.Owner)); // i18n-ok 개발자 진단
            return null;
        }
    }

    /// <inheritdoc />
    public bool AddPanel(string id, Action<UiDockPanelOptions> configure)
    {
        ArgumentNullException.ThrowIfNull(id);
        ArgumentNullException.ThrowIfNull(configure);
        var options = new UiDockPanelOptions();
        configure(options);
        return Add(id, options);
    }

    /// <inheritdoc />
    public bool AddPanel<TViewModel, TView>(string id, Action<UiDockPanelOptions> configure)
        where TView : Control, new()
        where TViewModel : class, new()
    {
        ArgumentNullException.ThrowIfNull(id);
        ArgumentNullException.ThrowIfNull(configure);
        var options = new UiDockPanelOptions();
        configure(options);
        options.CreateContent = static _ => new TView { DataContext = new TViewModel() };
        return Add(id, options);
    }

    /// <inheritdoc />
    public bool Remove(string id)
    {
        ArgumentNullException.ThrowIfNull(id);
        EventHandler<UiRegistryChangedEventArgs>? handler;
        lock (_state.Gate)
        {
            var index = IndexOf(id);
            if (index < 0)
            {
                return false;
            }

            _state.Items.RemoveAt(index);
            handler = _state.Changed;
        }

        handler?.Invoke(this, new UiRegistryChangedEventArgs(UiRegistryChangeKind.Removed, id)); // 잠금 밖. 구독자 예외는 삼키지 않는다.
        return true;
    }

    /// <inheritdoc />
    public bool TryGet(string id, [NotNullWhen(true)] out UiDockPanelDefinition? panel)
    {
        ArgumentNullException.ThrowIfNull(id);
        lock (_state.Gate)
        {
            var index = IndexOf(id);
            panel = index < 0 ? null : _state.Items[index];
            return panel is not null;
        }
    }

    /// <summary>검증 뒤 옵션을 정의로 복사해 맨 뒤에 붙인다.</summary>
    private bool Add(string id, UiDockPanelOptions options)
    {
        if (string.IsNullOrWhiteSpace(id) || (UiRegistryOwners.IsReserved(id) && !UiRegistryOwners.IsFramework(_owner)))
        {
            return Fail(UiDiagnosticIds.DockPanelIdInvalid, $"독 패널 ID '{id}' 가 비었거나 예약 접두어({UiRegistryOwners.ReservedPrefix})를 써서 등록하지 않는다."); // i18n-ok 개발자 진단
        }

        var panel = new UiDockPanelDefinition(id, _owner, options);
        bool duplicate;
        bool deferred = false;
        EventHandler<UiRegistryChangedEventArgs>? handler = null;
        lock (_state.Gate)
        {
            duplicate = IndexOf(id) >= 0;
            if (!duplicate)
            {
                _state.Items.Add(panel);
                handler = _state.Changed;
                deferred = _state.LayoutBuilt;
            }
        }

        if (duplicate)
        {
            return Fail(UiDiagnosticIds.DockPanelDuplicate, $"독 패널 '{id}' 가 이미 등록돼 있어 첫 등록을 유지한다."); // i18n-ok 개발자 진단
        }

        if (deferred)
        {
            _sink.Report(new UiDiagnostic(UiDiagnosticIds.DockPanelDeferred, UiDiagnosticSeverity.Info,
                $"독 패널 '{id}' 는 레이아웃 생성 뒤 등록돼 다음 레이아웃 초기화 때 반영된다.", _owner)); // i18n-ok 개발자 진단
        }

        handler?.Invoke(this, new UiRegistryChangedEventArgs(UiRegistryChangeKind.Added, id)); // 잠금 밖. 구독자 예외는 삼키지 않는다.
        return true;
    }

    private int IndexOf(string id) => _state.Items.FindIndex(p => string.Equals(p.Id, id, StringComparison.Ordinal));

    private bool Fail(string id, string message)
    {
        _sink.Report(new UiDiagnostic(id, UiDiagnosticSeverity.Error, message, _owner));
        return false;
    }

    /// <summary>앱 레지스트리와 모듈 보기가 함께 쓰는 상태.</summary>
    private sealed class State
    {
        internal object Gate { get; } = new();

        internal List<UiDockPanelDefinition> Items { get; } = new();

        internal bool LayoutBuilt { get; set; }

        internal EventHandler<UiRegistryChangedEventArgs>? Changed { get; set; }
    }
}
