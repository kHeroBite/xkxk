// 테마 토큰·글꼴 구성 계약 시험 C105~C110 — 토큰 기록·진단 XKUI0601~0604·글꼴 리졸버 래핑 순서·크기 범위를 공개 API 로만 본다(a12, UADR-0019)
using System;
using System.Collections.Generic;
using System.Linq;
using Avalonia.Media;
using xkxk.frameworks.ui.shell.Framework;
using xkxk.frameworks.ui.shell.Theming;

namespace xkxk.frameworks.ui.test.framework.contract;

internal static class CustomizationChecks
{
    public static IEnumerable<ContractCase> All()
    {
        yield return new ContractCase("C105", "AddToken·AddTokens 가 순서대로 기록, 빈·공백 키 → XKUI0601 Error(등록 안 함)·그 밖 진단 없음", C105);
        yield return new ContractCase("C106", "같은 토큰 키 중복 → XKUI0602 Warning, 뒤에 준 값이 이김(원본 순서 보존)", C106);
        yield return new ContractCase("C107", "AddFamily 가 순서대로 기록(앞단 합성 원본)·FontResolver 는 호스트 리졸버 뒤에 감싸 호스트 결과 보존", C107);
        yield return new ContractCase("C108", "글꼴 이름 빈값 → XKUI0603 Error, 중복 → XKUI0603 Warning", C108);
        yield return new ContractCase("C109", "글자 크기 범위 밖(Shell·Document) → XKUI0604 Warning 각 1건, 범위 안·미지정 → 없음, 원본 보존", C109);
        yield return new ContractCase("C110", "저장값 있으면 크기 기본값이 덮지 않음(BaseFontSize·ShellFontSize 불변)", C110);
    }

    private static int Count(UiDiagnostics d, string id) => d.Entries.Count(e => e.Id == id);

    private static UiDiagnostic First(UiDiagnostics d, string id) => d.Entries.First(e => e.Id == id);

    private static void C105()
    {
        var o = new UiThemeOptions();
        Check.True(ReferenceEquals(o.AddToken("a", "#FF0000"), o) && ReferenceEquals(o.AddTokens("avares://x/tokens.axaml"), o), "AddToken·AddTokens 가 자기 자신을 돌려주지 않음");
        o.AddToken("b", "#00FF00");
        Check.True(o.Tokens.Count == 2 && o.Tokens[0].Key == "a" && o.Tokens[0].Value == "#FF0000" && o.Tokens[1].Key == "b", "토큰이 순서대로 기록되지 않음");
        Check.True(o.TokenSources.Count == 1 && o.TokenSources[0] == "avares://x/tokens.axaml", "토큰 사전 URI 가 기록되지 않음");

        var good = XkxkUi.CreateBuilder().ConfigureTheme(t => t.AddToken("c105.ok", "#112233")).Build();
        Check.True(!good.Diagnostics.Entries.Any(e => e.Id.StartsWith("XKUI06", StringComparison.Ordinal)), "정상 토큰에 XKUI06xx 진단이 생김");

        var app = XkxkUi.CreateBuilder().ConfigureTheme(t => t.AddToken("", "#FF0000").AddToken("  ", "#00FF00").AddToken("c105.fine", "#0000FF")).Build();
        Check.True(Count(app.Diagnostics, UiDiagnosticIds.ThemeTokenKeyEmpty) == 2 && UiDiagnosticIds.ThemeTokenKeyEmpty == "XKUI0601", "빈·공백 키 XKUI0601 이 2건이 아님");
        Check.True(First(app.Diagnostics, "XKUI0601").Severity == UiDiagnosticSeverity.Error, "XKUI0601 이 Error 가 아님");
        Check.True(Count(app.Diagnostics, UiDiagnosticIds.ThemeTokenDuplicate) == 0, "빈 키가 중복(XKUI0602)으로 센 것으로 보임");
        FeatureChecks.RestoreDefault();
    }

    private static void C106()
    {
        var o = new UiThemeOptions();
        o.AddToken("c106.k", "#111111").AddToken("c106.k", "#222222");
        Check.True(o.Tokens.Count == 2 && o.Tokens[1].Value == "#222222", "원본 순서(뒤에 준 값이 뒤)가 보존되지 않음");
        var app = XkxkUi.CreateBuilder().ConfigureTheme(t => t.AddToken("c106.k", "#111111").AddToken("c106.k", "#222222")).Build();
        Check.True(Count(app.Diagnostics, UiDiagnosticIds.ThemeTokenDuplicate) == 1 && UiDiagnosticIds.ThemeTokenDuplicate == "XKUI0602", "XKUI0602 가 1건이 아님");
        Check.True(First(app.Diagnostics, "XKUI0602").Severity == UiDiagnosticSeverity.Warning, "XKUI0602 가 Warning 이 아님");
        Check.True(!app.Diagnostics.HasErrors, "토큰 중복이 오류로 처리됨");
        FeatureChecks.RestoreDefault();
    }

    private static void C107()
    {
        var f = new UiFontOptions();
        Check.True(ReferenceEquals(f.AddFamily("A", "avares://a#A"), f), "AddFamily 가 자기 자신을 돌려주지 않음");
        f.AddFamily("B", "avares://b#B");
        Check.True(f.Families.Count == 2 && f.Families[0].Key == "A" && f.Families[1].Key == "B" && f.Families[0].Value == "avares://a#A", "글꼴 가족이 순서대로 기록되지 않음");

        var original = UiSettings.FontResolver;
        var hostCalls = new List<string>();
        Func<string, FontFamily> host = name =>
        {
            hostCalls.Add(name);
            return new FontFamily(name);
        };
        try
        {
            UiSettings.FontResolver = host;
            XkxkUi.CreateBuilder().ConfigureFonts(x => x.AddFamily("c107.added", "avares://c107#c107.added")).Build();
            Check.True(!ReferenceEquals(UiSettings.FontResolver, host) && UiSettings.FontResolver is not null, "리졸버가 호스트 것 그대로(래핑 없음)이거나 null");
            hostCalls.Clear();
            var resolved = UiSettings.FontResolver("c107.other-host-font");
            Check.True(resolved is not null && hostCalls.Contains("c107.other-host-font"), "래핑 뒤 호스트 리졸버가 호출되지 않음(호스트 리졸버 보존 실패)");
        }
        finally
        {
            UiSettings.FontResolver = original;
            FeatureChecks.RestoreDefault();
        }
    }

    private static void C108()
    {
        var app = XkxkUi.CreateBuilder().ConfigureFonts(x => x.AddFamily("", "avares://x").AddFamily(" ", "avares://y")).Build();
        var errors = app.Diagnostics.Entries.Where(e => e.Id == UiDiagnosticIds.FontFamilyInvalid && e.Severity == UiDiagnosticSeverity.Error).ToList();
        Check.True(errors.Count == 2 && UiDiagnosticIds.FontFamilyInvalid == "XKUI0603", $"빈 이름 XKUI0603 Error {errors.Count}건(2건이어야 함)");
        var dup = XkxkUi.CreateBuilder().ConfigureFonts(x => x.AddFamily("c108.dup", "avares://a#c108").AddFamily("c108.dup", "avares://b#c108")).Build();
        var warns = dup.Diagnostics.Entries.Where(e => e.Id == UiDiagnosticIds.FontFamilyInvalid && e.Severity == UiDiagnosticSeverity.Warning).ToList();
        Check.True(warns.Count == 1, $"중복 이름 XKUI0603 Warning {warns.Count}건(1건이어야 함)");
        Check.True(!dup.Diagnostics.HasErrors, "글꼴 중복이 오류로 처리됨");
        FeatureChecks.RestoreDefault();
    }

    private static void C109()
    {
        Check.True(UiFontOptions.MinSize < UiFontOptions.MaxSize && UiFontOptions.MinSize > 0, "글자 크기 허용 범위가 정의되지 않음");
        var low = UiFontOptions.MinSize - 5;
        var high = UiFontOptions.MaxSize + 50;
        var f = new UiFontOptions();
        Check.True(ReferenceEquals(f.Shell(low), f) && ReferenceEquals(f.Document(high), f), "Shell·Document 가 자기 자신을 돌려주지 않음");
        Check.True(f.ShellSize == low && f.DocumentSize == high, "범위 밖 원본 값이 보존되지 않음");

        var app = XkxkUi.CreateBuilder().ConfigureFonts(x => x.Shell(low).Document(high)).Build();
        Check.True(Count(app.Diagnostics, UiDiagnosticIds.FontSizeOutOfRange) == 2 && UiDiagnosticIds.FontSizeOutOfRange == "XKUI0604", "범위 밖 크기 XKUI0604 가 2건이 아님");
        Check.True(app.Diagnostics.Entries.Where(e => e.Id == "XKUI0604").All(e => e.Severity == UiDiagnosticSeverity.Warning), "XKUI0604 가 Warning 이 아님");

        var inside = (UiFontOptions.MinSize + UiFontOptions.MaxSize) / 2;
        var ok = XkxkUi.CreateBuilder().ConfigureFonts(x => x.Shell(inside).Document(inside)).Build();
        Check.True(Count(ok.Diagnostics, UiDiagnosticIds.FontSizeOutOfRange) == 0, "범위 안 크기에 XKUI0604 가 생김");
        var none = XkxkUi.CreateBuilder().Build();
        Check.True(Count(none.Diagnostics, UiDiagnosticIds.FontSizeOutOfRange) == 0, "크기 미지정에 XKUI0604 가 생김");
        FeatureChecks.RestoreDefault();
    }

    private static void C110()
    {
        var s = XkxkUi.Current.Settings;
        var docBefore = s.BaseFontSize;
        var shellBefore = s.ShellFontSize;
        // 현재 값(저장값 또는 로드된 값)과 다른 크기를 구성해도 이미 있는 값이 우선해야 한다
        var docConfigured = docBefore + 2 <= UiFontOptions.MaxSize ? docBefore + 2 : docBefore - 2;
        var shellConfigured = shellBefore + 2 <= UiFontOptions.MaxSize ? shellBefore + 2 : shellBefore - 2;
        XkxkUi.CreateBuilder().ConfigureFonts(x => x.Document(docConfigured).Shell(shellConfigured)).Build();
        Check.True(s.BaseFontSize == docBefore, $"Document 구성이 기존 값을 덮음({docBefore}→{s.BaseFontSize})");
        Check.True(s.ShellFontSize == shellBefore, $"Shell 구성이 기존 값을 덮음({shellBefore}→{s.ShellFontSize})");
        FeatureChecks.RestoreDefault();
    }
}
