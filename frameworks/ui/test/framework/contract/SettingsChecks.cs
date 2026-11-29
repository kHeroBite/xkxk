// 설정 페이지 레지스트리 계약 시험 C119~C122 — 등록·Order 정렬·CategoryIds·ID 검증 진단·숨김·기본값 불변을 공개 API 로만 본다(a13, 계획 D4)
using System;
using System.Collections.Generic;
using System.Linq;
using Avalonia.Controls;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.test.framework.contract;

internal static class SettingsChecks
{
    /// <summary>내장 5범주의 기본 순서(Appearance·Window·Language·Layout·System, Order 100~500).</summary>
    private static readonly string[] BuiltIns =
    {
        ShellSettingsIds.Appearance,
        ShellSettingsIds.Window,
        ShellSettingsIds.Language,
        ShellSettingsIds.Layout,
        ShellSettingsIds.System,
    };

    public static IEnumerable<ContractCase> All()
    {
        yield return new ContractCase("C119", "AddPage·AddPage<TPage> 등록(true)·TryGet·Owner app·Definitions Order 정렬·CategoryIds 가 Order 로 내장 범주 사이에 끼움·Changed Added, Remove 뒤 원복", C119);
        yield return new ContractCase("C120", "빈·공백·예약 접두(xkxk.) ID → XKUI0801 Error·false, 같은 ID 재등록 → XKUI0802 Error·false·첫 등록 유지, configure null → ANE", C120);
        yield return new ContractCase("C121", "Hide 내장 범주 → true·CategoryIds 에서 빠짐·VisibilityChanged 1회(재숨김은 true·알림 없음), 없는 범주 → XKUI0803 Warning·false, null → ANE", C121);
        yield return new ContractCase("C122", "등록·숨김 0 → CategoryIds = 내장 5범주 기본 순서, Definitions 빈 목록(기본값 불변)", C122);
    }

    private static IUiSettingsRegistry Registry => XkxkUi.Current.SettingsPages;

    private static int Count(string id) => XkxkUi.Current.Diagnostics.Entries.Count(e => e.Id == id);

    private static UiDiagnostic Last(string id) => XkxkUi.Current.Diagnostics.Entries.Last(e => e.Id == id);

    private static void C119()
    {
        var reg = Registry;
        Check.True(reg is not null && ReferenceEquals(reg, XkxkUi.Current.SettingsPages), "SettingsPages 가 null 이거나 접근마다 다른 인스턴스");
        var categoriesBefore = reg!.CategoryIds.ToArray();
        var events = new List<UiRegistryChangedEventArgs>();
        EventHandler<UiRegistryChangedEventArgs> handler = (_, e) => events.Add(e);
        reg.Changed += handler;
        try
        {
            Check.Throws<ArgumentNullException>(() => reg.AddPage("c119.null", null!), "AddPage(id, null)");
            Check.Throws<ArgumentNullException>(() => reg.AddPage<Border>("c119.null", null!), "AddPage<TPage>(id, null)");

            Check.True(reg.AddPage("c119.last", o => o.Title = "c119-last"), "AddPage(기본 Order) 가 false");
            Check.True(reg.AddPage("c119.first", o => { o.Title = "c119-first"; o.Order = 50; }), "AddPage(Order 50) 가 false");
            Check.True(reg.AddPage<Border>("c119.mid", o => { o.TitleKey = "c119.title"; o.Order = 250; }), "AddPage<TPage>(Order 250) 가 false");

            Check.True(reg.TryGet("c119.mid", out var mid) && mid.Id == "c119.mid", "TryGet 이 등록 페이지를 찾지 못함");
            Check.True(mid!.Owner == UiRegistryOwners.App && mid.TitleKey == "c119.title" && mid.Order == 250, $"정의 값이 옵션과 다름: Owner={mid.Owner} TitleKey={mid.TitleKey} Order={mid.Order}");
            Check.True(mid.CreateContent is not null, "AddPage<TPage> 가 CreateContent 를 채우지 않음");
            Check.True(reg.TryGet("c119.last", out var last) && last.Order == UiSettingsPageOptions.DefaultOrder && last.CreateContent is null && !last.CanReset, "기본 Order·CreateContent·Reset 이 기본값이 아님");
            Check.True(!reg.TryGet("c119.none", out var none) && none is null, "없는 ID 를 TryGet 이 찾음");
            Check.Throws<ArgumentNullException>(() => reg.TryGet(null!, out _), "TryGet(null)");

            var defs = reg.Definitions.Where(d => d.Id.StartsWith("c119.", StringComparison.Ordinal)).Select(d => d.Id).ToArray();
            Check.True(defs.SequenceEqual(new[] { "c119.first", "c119.mid", "c119.last" }), $"Definitions 가 Order 순이 아님: {string.Join(",", defs)}");
            Check.True(!reg.Definitions.Any(d => BuiltIns.Contains(d.Id)), "Definitions 에 내장 범주가 들어감");
            Check.Throws<NotSupportedException>(() => ((IList<UiSettingsPageDefinition>)reg.Definitions).Add(mid), "Definitions 가 읽기 전용이 아님");

            // 내장 Order 100~500 사이에 끼운다 — 50 은 맨 앞, 250 은 Window(200) 뒤, 기본 1000 은 맨 끝
            var expected = new List<string> { "c119.first" };
            foreach (var id in categoriesBefore)
            {
                expected.Add(id);
                if (id == ShellSettingsIds.Window)
                {
                    expected.Add("c119.mid");
                }
            }

            expected.Add("c119.last");
            var actual = reg.CategoryIds.ToArray();
            Check.True(categoriesBefore.Contains(ShellSettingsIds.Window), "시험 전제 위반 — Window 범주가 숨겨져 있음");
            Check.True(actual.SequenceEqual(expected), $"CategoryIds 순서가 다름: {string.Join(",", actual)}");

            var added = events.Where(e => e.Kind == UiRegistryChangeKind.Added).Select(e => e.Id).ToArray();
            Check.True(added.SequenceEqual(new[] { "c119.last", "c119.first", "c119.mid" }), $"Changed Added 알림이 등록 순 3건이 아님: {string.Join(",", added)}");
        }
        finally
        {
            reg.Changed -= handler;
            reg.Remove("c119.last");
            reg.Remove("c119.first");
            reg.Remove("c119.mid");
        }

        Check.True(reg.CategoryIds.SequenceEqual(categoriesBefore), "Remove 뒤 CategoryIds 가 원래대로 돌아오지 않음");
    }

    private static void C120()
    {
        var reg = Registry;
        Check.True(UiDiagnosticIds.SettingsPageIdInvalid == "XKUI0801" && UiDiagnosticIds.SettingsPageDuplicate == "XKUI0802", "설정 페이지 진단 ID 가 XKUI0801·XKUI0802 가 아님");
        var invalidBefore = Count(UiDiagnosticIds.SettingsPageIdInvalid);
        var countBefore = reg.Definitions.Count;
        var called = 0;
        Check.True(!reg.AddPage("", _ => called++), "빈 ID 가 true");
        Check.True(!reg.AddPage("   ", _ => called++), "공백 ID 가 true");
        Check.True(!reg.AddPage(UiRegistryOwners.ReservedPrefix + "c120", _ => called++), "예약 접두 ID 가 true");
        Check.True(!reg.AddPage<Border>(UiRegistryOwners.ReservedPrefix + "c120.page", _ => called++), "AddPage<TPage> 예약 접두 ID 가 true");
        Check.True(Count(UiDiagnosticIds.SettingsPageIdInvalid) == invalidBefore + 4, $"무효 ID XKUI0801 {Count("XKUI0801") - invalidBefore}건(4건이어야 함)");
        Check.True(Last("XKUI0801").Severity == UiDiagnosticSeverity.Error, "XKUI0801 이 Error 가 아님");
        Check.True(called == 0, $"무효 ID 인데 구성 대리자가 {called}회 불림");
        Check.True(reg.Definitions.Count == countBefore, "무효 ID 가 등록됨");

        var dupBefore = Count(UiDiagnosticIds.SettingsPageDuplicate);
        try
        {
            Check.True(reg.AddPage("c120.page", o => o.Title = "first"), "첫 등록이 false");
            Check.True(!reg.AddPage("c120.page", o => o.Title = "second"), "같은 ID 재등록이 true");
            Check.True(!reg.AddPage<Border>("c120.page", o => o.Title = "third"), "같은 ID AddPage<TPage> 재등록이 true");
            Check.True(Count(UiDiagnosticIds.SettingsPageDuplicate) == dupBefore + 2, $"중복 XKUI0802 {Count("XKUI0802") - dupBefore}건(2건이어야 함)");
            Check.True(Last("XKUI0802").Severity == UiDiagnosticSeverity.Error, "XKUI0802 가 Error 가 아님");
            Check.True(reg.TryGet("c120.page", out var def) && def.Title == "first" && def.CreateContent is null, $"첫 등록이 유지되지 않음: '{def?.Title}'");
            Check.True(reg.Definitions.Count(d => d.Id == "c120.page") == 1, "같은 ID 가 두 번 들어감");
        }
        finally
        {
            reg.Remove("c120.page");
        }
    }

    private static void C121()
    {
        var reg = Registry;
        Check.True(UiDiagnosticIds.SettingsCategoryNotFound == "XKUI0803", "SettingsCategoryNotFound 가 XKUI0803 이 아님");
        Check.Throws<ArgumentNullException>(() => reg.Hide(null!), "Hide(null)");
        var events = new List<UiRegistryChangedEventArgs>();
        EventHandler<UiRegistryChangedEventArgs> handler = (_, e) => events.Add(e);
        reg.Changed += handler;
        try
        {
            // 내장 범주 숨김 — 다시 보이게 하는 API 가 없어 System 범주는 이 프로세스에서 숨긴 채 남는다(C122 는 먼저 돈다)
            Check.True(reg.Hide(ShellSettingsIds.System), "내장 범주 Hide 가 false");
            Check.True(!reg.CategoryIds.Contains(ShellSettingsIds.System), "숨긴 내장 범주가 CategoryIds 에 남음");
            Check.True(reg.CategoryIds.Contains(ShellSettingsIds.Appearance), "다른 내장 범주까지 빠짐");
            Check.True(reg.Hide(ShellSettingsIds.System), "이미 숨긴 범주 Hide 가 false");
            var visibility = events.Where(e => e.Kind == UiRegistryChangeKind.VisibilityChanged).ToArray();
            Check.True(visibility.Length == 1 && visibility[0].Id == ShellSettingsIds.System, $"VisibilityChanged 알림 {visibility.Length}건(재숨김 포함 1건이어야 함)");

            // 등록 페이지도 숨길 수 있다 — 정의는 남고 CategoryIds 에서만 빠진다
            Check.True(reg.AddPage("c121.page", o => o.Title = "c121"), "c121.page 등록이 false");
            Check.True(reg.Hide("c121.page"), "등록 페이지 Hide 가 false");
            Check.True(!reg.CategoryIds.Contains("c121.page") && reg.TryGet("c121.page", out _), "숨긴 등록 페이지가 CategoryIds 에 남거나 정의가 사라짐");

            var notFoundBefore = Count(UiDiagnosticIds.SettingsCategoryNotFound);
            var categories = reg.CategoryIds.ToArray();
            var eventsBefore = events.Count;
            Check.True(!reg.Hide("c121.none"), "없는 범주 Hide 가 true");
            Check.True(Count(UiDiagnosticIds.SettingsCategoryNotFound) == notFoundBefore + 1, $"없는 범주 XKUI0803 {Count("XKUI0803") - notFoundBefore}건(1건이어야 함)");
            Check.True(Last("XKUI0803").Severity == UiDiagnosticSeverity.Warning, "XKUI0803 이 Warning 이 아님");
            Check.True(reg.CategoryIds.SequenceEqual(categories) && events.Count == eventsBefore, "없는 범주 Hide 가 CategoryIds 를 바꾸거나 알림을 냄");
        }
        finally
        {
            reg.Changed -= handler;
            reg.Remove("c121.page");
        }
    }

    private static void C122()
    {
        // 다른 시험보다 먼저 돈다(Program.RunLast = -1) — 이 프로세스에서 아직 등록·숨김이 없는 상태
        var reg = Registry;
        var ids = reg.CategoryIds.ToArray();
        Check.True(ids.SequenceEqual(BuiltIns), $"등록 0 인데 CategoryIds 가 내장 5범주 기본 순서가 아님: {string.Join(",", ids)}");
        Check.True(reg.Definitions.Count == 0, $"등록 0 인데 Definitions {reg.Definitions.Count}건");
        Check.True(!reg.TryGet(ShellSettingsIds.Appearance, out _), "내장 범주가 TryGet(등록 페이지 조회)에 잡힘");
        Check.True(!reg.Remove(ShellSettingsIds.Appearance) && reg.CategoryIds.SequenceEqual(BuiltIns), "내장 범주를 Remove 로 지울 수 있음");
    }
}
