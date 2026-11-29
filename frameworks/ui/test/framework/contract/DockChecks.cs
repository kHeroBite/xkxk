// 독 패널 레지스트리 계약 시험 C123~C126·C130 — 등록·Side 기본값·ID 검증 진단·기본값 불변·Remove/Changed·모듈 컨텍스트 저장소 공유를 공개 API 로만 본다(a13, 계획 D4·D5)
using System;
using System.Collections.Generic;
using System.Linq;
using Avalonia.Controls;
using xkxk.frameworks.ui.shell.Framework;
using xkxk.frameworks.ui.shell.Localization;

namespace xkxk.frameworks.ui.test.framework.contract;

/// <summary>AddPanel&lt;TViewModel, TView&gt; 시험용 빈 뷰모델.</summary>
internal sealed class DockCheckViewModel
{
}

internal static class DockChecks
{
    public static IEnumerable<ContractCase> All()
    {
        yield return new ContractCase("C123", "AddPanel·AddPanel<TVm,TView> 등록(true)·TryGet·Owner app·Definitions 등록 순, Side 기본 Left·지정값 유지, 정의 밖 Side → ArgumentOutOfRangeException(등록 안 됨), null 인자 → ANE", C123);
        yield return new ContractCase("C124", "빈·공백·예약 접두(xkxk.) ID → XKUI0901 Error·false, 같은 ID 재등록 → XKUI0902 Error·false·첫 등록 유지", C124);
        yield return new ContractCase("C125", "독 패널 등록 0 → Definitions 빈 목록·TryGet false(기본값 불변)", C125);
        yield return new ContractCase("C126", "독·설정 레지스트리 Remove → true·Changed Removed 알림, 없는 ID Remove → false·알림 없음, Remove(null) → ANE, 구독 해제 뒤 알림 없음", C126);
        yield return new ContractCase("C130", "IUiModuleContext.Localization·Settings·Docks 가 앱 컨텍스트 LocalizationRegistry·SettingsPages·DockPanels 와 같은 저장소(모듈 등록이 앱에서 보이고 Owner=모듈 ID)", C130);
    }

    private static IUiDockRegistry Registry => XkxkUi.Current.DockPanels;

    private static int Count(string id) => XkxkUi.Current.Diagnostics.Entries.Count(e => e.Id == id);

    private static UiDiagnostic Last(string id) => XkxkUi.Current.Diagnostics.Entries.Last(e => e.Id == id);

    private static void C123()
    {
        var reg = Registry;
        Check.True(reg is not null && ReferenceEquals(reg, XkxkUi.Current.DockPanels), "DockPanels 가 null 이거나 접근마다 다른 인스턴스");
        var o = new UiDockPanelOptions();
        Check.True(o.Side == UiDockSide.Left && o.CreateContent is null && o.Title is null && o.TitleKey is null && o.Icon is null, "UiDockPanelOptions 기본값이 다름(Side Left·나머지 null 이어야 함)");
        Check.Throws<ArgumentOutOfRangeException>(() => o.Side = (UiDockSide)99, "Side 에 정의 밖 값");
        Check.Throws<ArgumentOutOfRangeException>(() => o.Side = (UiDockSide)(-1), "Side 에 음수 값");
        Check.True(o.Side == UiDockSide.Left, "거부된 Side 값이 남음");
        o.Side = UiDockSide.Top;
        Check.True(o.Side == UiDockSide.Top, "정의된 Side 값이 저장되지 않음");

        Check.Throws<ArgumentNullException>(() => reg!.AddPanel(null!, _ => { }), "AddPanel(null, configure)");
        Check.Throws<ArgumentNullException>(() => reg!.AddPanel("c123.null", null!), "AddPanel(id, null)");
        Check.Throws<ArgumentNullException>(() => reg!.AddPanel<DockCheckViewModel, Border>(null!, _ => { }), "AddPanel<TVm,TView>(null, configure)");
        Check.Throws<ArgumentNullException>(() => reg!.AddPanel<DockCheckViewModel, Border>("c123.null", null!), "AddPanel<TVm,TView>(id, null)");
        Check.Throws<ArgumentNullException>(() => reg!.TryGet(null!, out _), "TryGet(null)");
        try
        {
            Check.True(reg!.AddPanel("c123.left", p => { p.Title = "c123-left"; p.Icon = "c123.icon"; }), "AddPanel(기본 Side) 가 false");
            Check.True(reg.AddPanel("c123.bottom", p => { p.TitleKey = "c123.title"; p.Side = UiDockSide.Bottom; }), "AddPanel(Side Bottom) 가 false");
            Check.True(reg.AddPanel<DockCheckViewModel, Border>("c123.typed", p => p.Side = UiDockSide.Right), "AddPanel<TVm,TView> 가 false");

            Check.True(reg.TryGet("c123.left", out var left) && left.Side == UiDockSide.Left, $"Side 기본값이 Left 가 아님: {left?.Side}");
            Check.True(left!.Owner == UiRegistryOwners.App && left.Title == "c123-left" && left.Icon == "c123.icon" && left.CreateContent is null, "AddPanel 정의 값이 옵션과 다름");
            Check.True(reg.TryGet("c123.bottom", out var bottom) && bottom.Side == UiDockSide.Bottom && bottom.TitleKey == "c123.title", "지정한 Side·TitleKey 가 정의에 남지 않음");
            Check.True(reg.TryGet("c123.typed", out var typed) && typed.Side == UiDockSide.Right && typed.CreateContent is not null, "AddPanel<TVm,TView> 정의의 Side·CreateContent 가 다름");
            Check.True(!reg.TryGet("c123.none", out var none) && none is null, "없는 ID 를 TryGet 이 찾음");

            var ids = reg.Definitions.Where(d => d.Id.StartsWith("c123.", StringComparison.Ordinal)).Select(d => d.Id).ToArray();
            Check.True(ids.SequenceEqual(new[] { "c123.left", "c123.bottom", "c123.typed" }), $"Definitions 가 등록 순이 아님: {string.Join(",", ids)}");
            Check.Throws<NotSupportedException>(() => ((IList<UiDockPanelDefinition>)reg.Definitions).Add(left), "Definitions 가 읽기 전용이 아님");

            // 대리자가 정의 밖 Side 를 넣으면 예외가 그대로 나오고 등록되지 않는다
            Check.Throws<ArgumentOutOfRangeException>(() => reg.AddPanel("c123.bad", p => p.Side = (UiDockSide)99), "AddPanel 대리자의 정의 밖 Side");
            Check.True(!reg.TryGet("c123.bad", out _), "정의 밖 Side 로 실패한 패널이 등록됨");
        }
        finally
        {
            reg!.Remove("c123.left");
            reg.Remove("c123.bottom");
            reg.Remove("c123.typed");
            reg.Remove("c123.bad");
        }
    }

    private static void C124()
    {
        var reg = Registry;
        Check.True(UiDiagnosticIds.DockPanelIdInvalid == "XKUI0901" && UiDiagnosticIds.DockPanelDuplicate == "XKUI0902", "독 패널 진단 ID 가 XKUI0901·XKUI0902 가 아님");
        var invalidBefore = Count(UiDiagnosticIds.DockPanelIdInvalid);
        var countBefore = reg.Definitions.Count;
        Check.True(!reg.AddPanel("", _ => { }), "빈 ID 가 true");
        Check.True(!reg.AddPanel("   ", _ => { }), "공백 ID 가 true");
        Check.True(!reg.AddPanel(UiRegistryOwners.ReservedPrefix + "c124", _ => { }), "예약 접두 ID 가 true");
        Check.True(!reg.AddPanel<DockCheckViewModel, Border>(UiRegistryOwners.ReservedPrefix + "c124.typed", _ => { }), "AddPanel<TVm,TView> 예약 접두 ID 가 true");
        Check.True(Count(UiDiagnosticIds.DockPanelIdInvalid) == invalidBefore + 4, $"무효 ID XKUI0901 {Count("XKUI0901") - invalidBefore}건(4건이어야 함)");
        Check.True(Last("XKUI0901").Severity == UiDiagnosticSeverity.Error, "XKUI0901 이 Error 가 아님");
        Check.True(reg.Definitions.Count == countBefore, "무효 ID 가 등록됨");

        var dupBefore = Count(UiDiagnosticIds.DockPanelDuplicate);
        try
        {
            Check.True(reg.AddPanel("c124.panel", p => p.Title = "first"), "첫 등록이 false");
            Check.True(!reg.AddPanel("c124.panel", p => { p.Title = "second"; p.Side = UiDockSide.Bottom; }), "같은 ID 재등록이 true");
            Check.True(!reg.AddPanel<DockCheckViewModel, Border>("c124.panel", p => p.Title = "third"), "같은 ID AddPanel<TVm,TView> 재등록이 true");
            Check.True(Count(UiDiagnosticIds.DockPanelDuplicate) == dupBefore + 2, $"중복 XKUI0902 {Count("XKUI0902") - dupBefore}건(2건이어야 함)");
            Check.True(Last("XKUI0902").Severity == UiDiagnosticSeverity.Error, "XKUI0902 가 Error 가 아님");
            Check.True(reg.TryGet("c124.panel", out var def) && def.Title == "first" && def.Side == UiDockSide.Left && def.CreateContent is null, $"첫 등록이 유지되지 않음: '{def?.Title}' {def?.Side}");
            Check.True(reg.Definitions.Count(d => d.Id == "c124.panel") == 1, "같은 ID 가 두 번 들어감");
        }
        finally
        {
            reg.Remove("c124.panel");
        }
    }

    private static void C125()
    {
        // 다른 시험보다 먼저 돈다(Program.RunLast = -1) — 이 프로세스에서 아직 독 패널 등록이 없는 상태
        var reg = Registry;
        Check.True(reg.Definitions.Count == 0, $"등록 0 인데 Definitions {reg.Definitions.Count}건: {string.Join(",", reg.Definitions.Select(d => d.Id))}");
        Check.True(!reg.TryGet("c125.none", out var none) && none is null, "등록 0 인데 TryGet 이 찾음");
        Check.True(!reg.Remove("c125.none"), "등록 0 인데 Remove 가 true");
    }

    private static void C126()
    {
        var docks = Registry;
        var settings = XkxkUi.Current.SettingsPages;
        var dockEvents = new List<UiRegistryChangedEventArgs>();
        var settingEvents = new List<UiRegistryChangedEventArgs>();
        EventHandler<UiRegistryChangedEventArgs> onDock = (_, e) => dockEvents.Add(e);
        EventHandler<UiRegistryChangedEventArgs> onSetting = (_, e) => settingEvents.Add(e);
        Check.Throws<ArgumentNullException>(() => docks.Remove(null!), "독 Remove(null)");
        Check.Throws<ArgumentNullException>(() => settings.Remove(null!), "설정 Remove(null)");
        docks.Changed += onDock;
        settings.Changed += onSetting;
        try
        {
            Check.True(docks.AddPanel("c126.panel", p => p.Title = "c126"), "c126.panel 등록이 false");
            Check.True(settings.AddPage("c126.page", p => p.Title = "c126"), "c126.page 등록이 false");
            Check.True(docks.Remove("c126.panel") && !docks.TryGet("c126.panel", out _), "독 Remove 가 false 거나 정의가 남음");
            Check.True(settings.Remove("c126.page") && !settings.TryGet("c126.page", out _) && !settings.CategoryIds.Contains("c126.page"), "설정 Remove 가 false 거나 정의·범주가 남음");
            Check.True(Kinds(dockEvents, "c126.panel").SequenceEqual(new[] { UiRegistryChangeKind.Added, UiRegistryChangeKind.Removed }), $"독 Changed 알림이 Added·Removed 가 아님: {string.Join(",", Kinds(dockEvents, "c126.panel"))}");
            Check.True(Kinds(settingEvents, "c126.page").SequenceEqual(new[] { UiRegistryChangeKind.Added, UiRegistryChangeKind.Removed }), $"설정 Changed 알림이 Added·Removed 가 아님: {string.Join(",", Kinds(settingEvents, "c126.page"))}");

            var dockCount = dockEvents.Count;
            var settingCount = settingEvents.Count;
            Check.True(!docks.Remove("c126.panel") && !settings.Remove("c126.page"), "없는 ID Remove 가 true");
            Check.True(dockEvents.Count == dockCount && settingEvents.Count == settingCount, "없는 ID Remove 에 Changed 알림이 남");
        }
        finally
        {
            docks.Changed -= onDock;
            settings.Changed -= onSetting;
            docks.Remove("c126.panel");
            settings.Remove("c126.page");
        }

        var afterDock = dockEvents.Count;
        var afterSetting = settingEvents.Count;
        try
        {
            docks.AddPanel("c126.after", _ => { });
            settings.AddPage("c126.after", _ => { });
            Check.True(dockEvents.Count == afterDock && settingEvents.Count == afterSetting, "구독 해제 뒤에도 Changed 알림이 옴");
        }
        finally
        {
            docks.Remove("c126.after");
            settings.Remove("c126.after");
        }
    }

    private static UiRegistryChangeKind[] Kinds(List<UiRegistryChangedEventArgs> events, string id) =>
        events.Where(e => e.Id == id).Select(e => e.Kind).ToArray();

    private static void C130()
    {
        const string ModuleId = "c130.module";
        IUiModuleContext? seen = null;
        bool? pageAdded = null;
        bool? panelAdded = null;
        var b = XkxkUi.CreateBuilder();
        b.AddModule(new RecordingModule(ModuleId, new List<string>(), c =>
        {
            seen = c;
            c.Localization.AddDictionary(Loc.DefaultLanguage, new Dictionary<string, string>(StringComparer.Ordinal) { ["c130.key"] = "c130-value" });
            pageAdded = c.Settings.AddPage("c130.page", p => p.Title = "c130");
            panelAdded = c.Docks.AddPanel("c130.panel", p => p.Title = "c130");
        }));
        try
        {
            b.Build();
            var app = XkxkUi.Current;
            Check.True(seen is not null, "Configure 에 컨텍스트가 오지 않음");
            Check.True(seen!.Localization is not null && seen.Settings is not null && seen.Docks is not null, "모듈 컨텍스트 Localization·Settings·Docks 중 null 이 있음");
            Check.True(pageAdded == true && panelAdded == true, $"모듈 등록 결과가 true 가 아님: page={pageAdded} panel={panelAdded}");

            // 모듈 등록이 앱 레지스트리에서 보인다(같은 저장소) — 등록 주체는 모듈 ID
            Check.True(app.Localization.HasKey("c130.key") && app.Localization.Get("c130.key") == "c130-value", "모듈 Localization 사전이 앱 문구에 병합되지 않음");
            Check.True(app.LocalizationRegistry.Sources.Contains("dictionary:" + Loc.DefaultLanguage), "앱 LocalizationRegistry.Sources 에 모듈 사전이 없음");
            Check.True(app.SettingsPages.TryGet("c130.page", out var page) && page.Owner == ModuleId, $"모듈 Settings 등록이 앱 SettingsPages 에 없거나 Owner 가 모듈 ID 가 아님: {page?.Owner}");
            Check.True(app.SettingsPages.CategoryIds.Contains("c130.page"), "모듈 등록 페이지가 앱 CategoryIds 에 없음");
            Check.True(app.DockPanels.TryGet("c130.panel", out var panel) && panel.Owner == ModuleId, $"모듈 Docks 등록이 앱 DockPanels 에 없거나 Owner 가 모듈 ID 가 아님: {panel?.Owner}");

            // 반대 방향 — 앱 쪽 등록·제거가 Build 뒤 모듈 컨텍스트에서도 보인다
            Check.True(app.SettingsPages.AddPage("c130.app", p => p.Title = "c130-app") && seen.Settings.TryGet("c130.app", out _), "앱 SettingsPages 등록이 모듈 Settings 에서 보이지 않음");
            Check.True(app.DockPanels.AddPanel("c130.app", p => p.Title = "c130-app") && seen.Docks.TryGet("c130.app", out _), "앱 DockPanels 등록이 모듈 Docks 에서 보이지 않음");
            app.LocalizationRegistry.AddDictionary(Loc.DefaultLanguage, new Dictionary<string, string>(StringComparer.Ordinal) { ["c130.app"] = "c130-app" });
            Check.True(app.Localization.Get("c130.app") == "c130-app", "앱 LocalizationRegistry 사전이 병합되지 않음");
            Check.True(seen.Docks.Remove("c130.panel") && !app.DockPanels.TryGet("c130.panel", out _), "모듈 Docks.Remove 가 앱 저장소에서 지우지 않음");
            Check.True(seen.Settings.Remove("c130.page") && !app.SettingsPages.TryGet("c130.page", out _), "모듈 Settings.Remove 가 앱 저장소에서 지우지 않음");
        }
        finally
        {
            var app = XkxkUi.Current;
            app.SettingsPages.Remove("c130.page");
            app.SettingsPages.Remove("c130.app");
            app.DockPanels.Remove("c130.panel");
            app.DockPanels.Remove("c130.app");
            FeatureChecks.RestoreDefault();
        }
    }
}
