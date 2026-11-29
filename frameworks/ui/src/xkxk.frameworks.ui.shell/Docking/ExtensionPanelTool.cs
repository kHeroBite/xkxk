// 확장 독 패널 도구(B14 D5) — IUiDockRegistry 에 등록된 패널을 기존 패널 영역 탭 끝에 넣고, 문구 키 제목을 언어 전환 때 스스로 다시 채운다(W5)
using System;
using System.Collections.Generic;
using Avalonia.Controls;
using Dock.Model.Controls;
using Dock.Model.Core;
using Dock.Model.Mvvm.Controls;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.shell.Docking;

/// <summary>
/// <see cref="IUiDockRegistry"/> 에 등록된 확장 독 패널 1건을 담는 Dock 도구다. 화면은 views <c>PdApp.axaml</c> 의 DataTemplate 이
/// <see cref="Content"/> 를 그대로 보인다.
/// </summary>
/// <remarks>
/// <para>공개 생성자가 없다. 레이아웃 생성(<c>DockLayoutBuilder</c>)이 등록 정의마다 만든다. 기존 도구와 같은 규칙(닫기·띄우기 금지, 문서처럼 탭 합류 허용)을 따른다.</para>
/// <para>문구 키가 있으면 언어 전환을 구독해 제목을 다시 채운다. 구독은 <see cref="Dispose"/> 때, 또는 레이아웃이 다시 만들어져
/// 도구가 옛 트리에 남았음이 확인될 때(다음 언어 전환) 해제한다. 정적 상태는 갖지 않는다.</para>
/// </remarks>
public sealed class ExtensionPanelTool : Tool, IDisposable
{
    private readonly string? _titleKey;
    private readonly Func<IRootDock?> _currentRoot;
    private IUiLocalizer? _localizer;

    /// <summary>등록 정의로 도구를 만든다(프레임워크 전용).</summary>
    /// <param name="definition">패널 정의. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <param name="content">내용 Control. 없으면 null(빈 패널).</param>
    /// <param name="localizer">언어 전환 통지원. null 이면 제목을 다시 채우지 않는다.</param>
    /// <param name="currentRoot">현재 레이아웃 루트를 돌려주는 함수. 옛 트리 판정에 쓴다.</param>
    internal ExtensionPanelTool(UiDockPanelDefinition definition, Control? content, IUiLocalizer? localizer, Func<IRootDock?> currentRoot)
    {
        ArgumentNullException.ThrowIfNull(definition);
        ArgumentNullException.ThrowIfNull(currentRoot);
        Id = definition.Id;
        PanelId = definition.Id;
        Icon = definition.Icon;
        Content = content;
        CanClose = false;
        CanFloat = false; // 기존 도구와 같다(DockLayoutBuilder 주석: 무효 놓기가 탭을 어디에도 없게 만드는 것을 막는다)
        CanDockAsDocument = true;
        _currentRoot = currentRoot;
        _titleKey = string.IsNullOrEmpty(definition.TitleKey) ? null : definition.TitleKey;
        Title = _titleKey is not null ? Localization.Loc.Tr(_titleKey) : definition.Title ?? definition.Id;
        if (_titleKey is not null && localizer is not null)
        {
            _localizer = localizer;
            _localizer.LanguageChanged += OnLanguageChanged;
        }
    }

    /// <summary>패널 ID(<see cref="UiDockPanelDefinition.Id"/>). 독 도구 ID 와 같다.</summary>
    public string PanelId { get; }

    /// <summary>아이콘 키(<see cref="UiDockPanelDefinition.Icon"/>). 없으면 null.</summary>
    public string? Icon { get; }

    /// <summary>패널 내용. 내용 생성 대리자가 없거나 실패했으면 null(빈 패널).</summary>
    public Control? Content { get; }

    /// <summary>언어 전환 구독을 해제한다. 여러 번 불러도 된다.</summary>
    public void Dispose()
    {
        if (_localizer is { } loc)
        {
            loc.LanguageChanged -= OnLanguageChanged;
            _localizer = null;
        }
    }

    private void OnLanguageChanged()
    {
        if (IsInStaleTree())
        {
            Dispose(); // 레이아웃이 다시 만들어져 옛 트리에 남은 도구 — 더 보이지 않으므로 구독을 푼다
            return;
        }

        if (_titleKey is not null)
        {
            Title = Localization.Loc.Tr(_titleKey);
        }
    }

    /// <summary>소유 사슬 끝이 현재 루트가 아닌 다른 루트이면 true. 잠시 떨어진 상태(사슬이 루트에 닿지 않음)는 false 로 두어 구독을 유지한다.</summary>
    private bool IsInStaleTree()
    {
        IDockable? node = this;
        var guard = 0;
        while (node?.Owner is { } owner && guard++ < 256)
        {
            node = owner;
        }

        return node is IRootDock top && _currentRoot() is { } current && !ReferenceEquals(top, current);
    }

    /// <summary>
    /// 등록된 확장 패널을 영역별 탭 끝에 붙인다. 등록이 0 이면 아무것도 바꾸지 않는다(기본 레이아웃 불변).
    /// 끝나면 레지스트리에 레이아웃 생성을 알린다(이후 등록은 XKUI0904 정보, 다음 레이아웃 초기화 때 반영).
    /// </summary>
    /// <param name="registry">독 패널 레지스트리(앱 컨텍스트 <c>DockPanels</c>).</param>
    /// <param name="homeTabs">영역별 탭 영역(DockLayoutState.HomeTabs).</param>
    /// <param name="localizer">언어 전환 통지원.</param>
    /// <param name="currentRoot">현재 레이아웃 루트를 돌려주는 함수.</param>
    internal static void AppendRegistered(IUiDockRegistry registry, IReadOnlyDictionary<PanelArea, PanelDocumentDock> homeTabs,
        IUiLocalizer? localizer, Func<IRootDock?> currentRoot)
    {
        var store = registry as UiDockRegistry;
        foreach (var def in registry.Definitions)
        {
            if (!homeTabs.TryGetValue(AreaOf(def.Side), out var tabs) || tabs.VisibleDockables is not { } list)
            {
                continue;
            }

            var content = store?.CreateContent(def, new UiDockPanelContext(def.Id, def.Side)); // 예외 → null + XKUI0903
            var tool = new ExtensionPanelTool(def, content, localizer, currentRoot);
            list.Add(tool);
            tabs.ActiveDockable ??= tool; // 비어 있던 영역(여분 패널)만 새 도구를 보인다. 기존 도구의 활성은 그대로다
        }

        store?.MarkLayoutBuilt();
    }

    /// <summary>등록 위치 → 기존 패널 영역(Left=탐색기·Bottom=로그·Right=알림·Top=여분).</summary>
    private static PanelArea AreaOf(UiDockSide side) => side switch
    {
        UiDockSide.Bottom => PanelArea.Log,
        UiDockSide.Right => PanelArea.Notification,
        UiDockSide.Top => PanelArea.Extra,
        _ => PanelArea.Explorer,
    };
}
