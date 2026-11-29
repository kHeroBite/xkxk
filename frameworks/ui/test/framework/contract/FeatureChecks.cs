// 셸 기능 켬·끔 계약 시험 C100~C104·C111·C112 — 기본값 불변, Enable/Disable 체이닝, 구성 메서드 오류 정책, 고정 사본, 메뉴 숨김, 저장값 보존(a12, UADR-0019)
using System;
using System.Collections.Generic;
using System.Linq;
using xkxk.frameworks.ui.shell.Framework;
using xkxk.frameworks.ui.shell.Theming;
using xkxk.frameworks.ui.shell.Tour;

namespace xkxk.frameworks.ui.test.framework.contract;

internal static class FeatureChecks
{
    private static readonly ShellFeature[] AllFeatures =
    {
        ShellFeature.Tour, ShellFeature.Favorites, ShellFeature.Tray, ShellFeature.Snap, ShellFeature.Motion, ShellFeature.AutoSave,
    };

    public static IEnumerable<ContractCase> All()
    {
        yield return new ContractCase("C100", "기본 구성: Features 6종 전부 켬·값 고정(0~5)·정의 밖 IsEnabled false·토큰·글꼴 구성 비어 있음", C100);
        yield return new ContractCase("C101", "Enable·Disable 체이닝(같은 인스턴스 반환·되돌리기), 정의 밖 값 → ArgumentOutOfRangeException", C101);
        yield return new ContractCase("C102", "ConfigureShell·Theme·Fonts 에 null → ArgumentNullException", C102);
        yield return new ContractCase("C103", "Build 뒤 ConfigureShell·Theme·Fonts → InvalidOperationException", C103);
        yield return new ContractCase("C104", "IUiAppContext.Features 는 Build 시점 고정 사본(Build 뒤 옵션 변경 무영향), 기본 Build 는 전부 켬으로 복귀", C104);
        yield return new ContractCase("C111", "꺼진 기능 관련 메뉴 숨김(Favorites 끔 → 즐겨찾기 토글 메뉴 IsVisible false), 켜면 복귀", C111);
        yield return new ContractCase("C112", "꺼져도 저장값 보존(FavoriteBarVisible 불변), 꺼진 기능 진입(둘러보기 시작) → false + XKUI0605 정보", C112);
    }

    /// <summary>다른 시험이 기본 상태를 보도록 기능을 전부 켠 기본 구성으로 다시 Build 한다.</summary>
    internal static void RestoreDefault() => XkxkUi.CreateBuilder().Build();

    private static void C100()
    {
        var o = new XkxkUiBuilderOptions();
        Check.True(o.Shell is not null && o.Theme is not null && o.Fonts is not null, "Options.Shell·Theme·Fonts 가 null");
        foreach (var f in AllFeatures)
        {
            Check.True(o.Shell.Features.IsEnabled(f), $"기본 {f} 가 꺼져 있음");
        }

        Check.True((int)ShellFeature.Tour == 0 && (int)ShellFeature.Favorites == 1 && (int)ShellFeature.Tray == 2
            && (int)ShellFeature.Snap == 3 && (int)ShellFeature.Motion == 4 && (int)ShellFeature.AutoSave == 5, "ShellFeature 값이 고정(0~5)이 아님");
        Check.True(Enum.GetValues<ShellFeature>().Length == 6, $"ShellFeature 정의 {Enum.GetValues<ShellFeature>().Length}종(6 이어야 함)");
        Check.True(!o.Shell.Features.IsEnabled((ShellFeature)6) && !o.Shell.Features.IsEnabled((ShellFeature)(-1)), "정의 밖 값 IsEnabled 가 true");
        Check.True(o.Theme.Tokens.Count == 0 && o.Theme.TokenSources.Count == 0, "기본 Theme 구성이 비어 있지 않음");
        Check.True(o.Fonts.Families.Count == 0 && o.Fonts.ShellSize is null && o.Fonts.DocumentSize is null, "기본 Fonts 구성이 비어 있지 않음");
        var before = XkxkUi.Current.Features;
        var app = XkxkUi.CreateBuilder().Build();
        Check.True(!app.Diagnostics.Entries.Any(e => e.Id.StartsWith("XKUI06", StringComparison.Ordinal)), "구성 없는 Build 에 XKUI06xx 진단이 생김");
        foreach (var f in AllFeatures)
        {
            Check.True(XkxkUi.Current.Features.IsEnabled(f), $"기본 Build 뒤 {f} 가 꺼져 있음");
        }

        Check.True(before is not null, "IUiAppContext.Features 가 null");
    }

    private static void C101()
    {
        var f = new xkxk.frameworks.ui.shell.Framework.UiShellFeatures();
        Check.True(ReferenceEquals(f.Disable(ShellFeature.Tour), f) && ReferenceEquals(f.Enable(ShellFeature.Tour), f), "Enable·Disable 이 자기 자신을 돌려주지 않음");
        f.Disable(ShellFeature.Tour).Disable(ShellFeature.Snap);
        Check.True(!f.IsEnabled(ShellFeature.Tour) && !f.IsEnabled(ShellFeature.Snap), "Disable 체이닝이 적용되지 않음");
        Check.True(f.IsEnabled(ShellFeature.Favorites) && f.IsEnabled(ShellFeature.Tray) && f.IsEnabled(ShellFeature.Motion) && f.IsEnabled(ShellFeature.AutoSave), "끄지 않은 기능이 영향을 받음");
        f.Enable(ShellFeature.Tour);
        Check.True(f.IsEnabled(ShellFeature.Tour) && !f.IsEnabled(ShellFeature.Snap), "Enable 로 되돌리기가 안 됨");
        Check.Throws<ArgumentOutOfRangeException>(() => f.Enable((ShellFeature)6), "Enable(정의 밖 6)");
        Check.Throws<ArgumentOutOfRangeException>(() => f.Disable((ShellFeature)(-1)), "Disable(정의 밖 -1)");
    }

    private static void C102()
    {
        var b = XkxkUi.CreateBuilder();
        Check.Throws<ArgumentNullException>(() => b.ConfigureShell(null!), "ConfigureShell(null)");
        Check.Throws<ArgumentNullException>(() => b.ConfigureTheme(null!), "ConfigureTheme(null)");
        Check.Throws<ArgumentNullException>(() => b.ConfigureFonts(null!), "ConfigureFonts(null)");
        var chained = b.ConfigureShell(_ => { }).ConfigureTheme(_ => { }).ConfigureFonts(_ => { });
        Check.True(ReferenceEquals(chained, b), "Configure* 가 빌더 자기 자신을 돌려주지 않음");
    }

    private static void C103()
    {
        var b = XkxkUi.CreateBuilder();
        b.Build();
        Check.Throws<InvalidOperationException>(() => b.ConfigureShell(_ => { }), "Build 뒤 ConfigureShell");
        Check.Throws<InvalidOperationException>(() => b.ConfigureTheme(_ => { }), "Build 뒤 ConfigureTheme");
        Check.Throws<InvalidOperationException>(() => b.ConfigureFonts(_ => { }), "Build 뒤 ConfigureFonts");
    }

    private static void C104()
    {
        try
        {
            var b = XkxkUi.CreateBuilder().ConfigureShell(s => s.Features.Disable(ShellFeature.Tour).Disable(ShellFeature.Motion));
            b.Build();
            var snapshot = XkxkUi.Current.Features;
            Check.True(!snapshot.IsEnabled(ShellFeature.Tour) && !snapshot.IsEnabled(ShellFeature.Motion), "Build 뒤 Features 에 끈 기능이 반영되지 않음");
            Check.True(snapshot.IsEnabled(ShellFeature.Favorites), "끄지 않은 기능이 꺼짐");
            b.Options.Shell.Features.Enable(ShellFeature.Tour).Disable(ShellFeature.Tray);
            Check.True(!XkxkUi.Current.Features.IsEnabled(ShellFeature.Tour) && XkxkUi.Current.Features.IsEnabled(ShellFeature.Tray),
                "Build 뒤 옵션 변경이 Features 에 비침(고정 사본 아님)");
        }
        finally
        {
            RestoreDefault();
        }

        Check.True(AllFeatures.All(f => XkxkUi.Current.Features.IsEnabled(f)), "기본 Build 로 전부 켬 복귀가 안 됨");
    }

    private static void C111()
    {
        var menus = XkxkUi.Current.Menus;
        var id = ShellMenuIds.WindowFavoriteToggle;
        Check.True(menus.TryGet(id, out _), $"{id} 셸 메뉴가 없음");
        Check.True(menus.GetState(id, UiMenuSurface.Desktop).IsVisible, "기본 상태에서 즐겨찾기 토글 메뉴가 보이지 않음");
        try
        {
            XkxkUi.CreateBuilder().ConfigureShell(s => s.Features.Disable(ShellFeature.Favorites)).Build();
            Check.True(!menus.GetState(id, UiMenuSurface.Desktop).IsVisible, "Favorites 끔인데 즐겨찾기 토글 메뉴가 보임");
        }
        finally
        {
            RestoreDefault();
        }

        Check.True(menus.GetState(id, UiMenuSurface.Desktop).IsVisible, "Favorites 를 다시 켰는데 메뉴가 돌아오지 않음");
    }

    private static void C112()
    {
        var settings = XkxkUi.Current.Settings;
        var saved = settings.FavoriteBarVisible;
        var diag = XkxkUi.Current.Diagnostics;
        try
        {
            XkxkUi.CreateBuilder().ConfigureShell(s => s.Features.Disable(ShellFeature.Favorites).Disable(ShellFeature.Tour)).Build();
            Check.True(settings.FavoriteBarVisible == saved, "기능을 꺼도 저장값(FavoriteBarVisible)이 바뀜");
            var before = diag.Entries.Count(e => e.Id == UiDiagnosticIds.ShellFeatureDisabled);
            var started = TourController.StartFrom(null!);
            var after = diag.Entries.Where(e => e.Id == UiDiagnosticIds.ShellFeatureDisabled).ToList();
            Check.True(!started, "Tour 끔인데 StartFrom 이 true");
            Check.True(after.Count == before + 1 && UiDiagnosticIds.ShellFeatureDisabled == "XKUI0605", "XKUI0605 가 1건 늘지 않음");
            Check.True(after[^1].Severity == UiDiagnosticSeverity.Info, "XKUI0605 가 Info 가 아님");
        }
        finally
        {
            RestoreDefault();
        }

        Check.True(settings.FavoriteBarVisible == saved, "다시 켠 뒤 저장값이 되살아나지 않음");
    }
}
