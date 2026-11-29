// 시험대 확장점 적용기 — --testbed-extend 인자가 있을 때만 문구·설정 페이지·독 패널·저장소 확장점을 건다(B14 D9)
using System;
using xkxk.frameworks.ui.shell.Framework;
using xkxk.frameworks.ui.testbed.Samples;

namespace xkxk.frameworks.ui.testbed;

/// <summary>시험대 호스트가 빌더에 B14 확장점(Localization·Settings·Docks·ConfigureStorage)을 적용하는 확장 메서드.</summary>
public static class TestbedExtensions
{
    /// <summary>확장 켬 인자.</summary>
    public const string Flag = "--testbed-extend";

    /// <summary>확장 전용 사전 패턴(<c>{lang}</c> 자리에 언어 코드가 들어간다).</summary>
    public const string DictionaryPattern = "avares://xkxk.frameworks.ui.testbed/Localization/testbed.extend.{lang}.json";

    /// <summary>추가 언어 코드.</summary>
    public const string ExtraLanguageCode = "ja";

    /// <summary>추가 언어 표시 이름(언어 자기 이름이라 번역 대상이 아니다).</summary>
    public const string ExtraLanguageName = "日本語";

    /// <summary>표본 설정 페이지 ID.</summary>
    public const string SettingsPageId = "testbed.extend.settings";

    /// <summary>표본 설정 페이지 제목 문구 키.</summary>
    public const string SettingsPageTitleKey = "testbed.extend.settings.title";

    /// <summary>표본 설정 페이지 순서(내장 5범주 100~500 뒤).</summary>
    public const int SettingsPageOrder = 600;

    /// <summary>확장 모드에서 숨기는 내장 설정 범주.</summary>
    public const string HiddenCategoryId = ShellSettingsIds.Layout;

    /// <summary>표본 독 패널 ID.</summary>
    public const string DockPanelId = TestbedDockPanel.PanelId;

    /// <summary>표본 독 패널 제목 문구 키.</summary>
    public const string DockPanelTitleKey = TestbedDockPanel.TitleKey;

    /// <summary>표본 독 패널 기본 위치.</summary>
    public const UiDockSide DockPanelSide = UiDockSide.Right;

    /// <summary>
    /// args 에 <see cref="Flag"/> 가 있을 때만 확장 모듈과 저장소 교체를 건다. 없으면 빌더를 그대로 돌려준다(기본값 불변).
    /// </summary>
    /// <param name="b">빌더.</param>
    /// <param name="args">명령줄 인자.</param>
    /// <returns>체이닝용 빌더.</returns>
    public static XkxkUiBuilder ApplyTestbedExtensions(this XkxkUiBuilder b, string[] args)
    {
        ArgumentNullException.ThrowIfNull(b);
        if (args is null || Array.IndexOf(args, Flag) < 0)
        {
            return b;
        }

        var store = new TestbedRecordingStore(DataDir(args));
        return b
            .AddModule(new TestbedExtensionModule(store))
            .ConfigureStorage(s =>
            {
                s.LayoutStore = store;
                s.SettingsStore = store.Settings;
                s.LayoutLibraryStore = store;
                s.AddLogSink(store);
            });
    }

    /// <summary>--data-dir 값(공백 분리·= 형식 모두). 없으면 null.</summary>
    private static string? DataDir(string[] args)
    {
        string? dir = null;
        for (var i = 0; i < args.Length; i++)
        {
            var a = args[i];
            if (a.Equals("--data-dir", StringComparison.OrdinalIgnoreCase))
            {
                dir = i + 1 < args.Length ? args[i + 1] : null;
            }
            else if (a.StartsWith("--data-dir=", StringComparison.OrdinalIgnoreCase))
            {
                dir = a["--data-dir=".Length..];
            }
        }

        return string.IsNullOrWhiteSpace(dir) ? null : dir;
    }

    /// <summary>확장 모드에서만 추가되는 모듈 — 확장 사전·추가 언어·표본 설정 페이지·범주 숨김·표본 독 패널을 등록한다.</summary>
    private sealed class TestbedExtensionModule : UiModule
    {
        private readonly TestbedRecordingStore _store;

        /// <summary>설정 페이지가 위치·기록 수를 보일 기록 저장소를 받는다.</summary>
        /// <param name="store">ConfigureStorage 에 넣은 것과 같은 기록 저장소.</param>
        public TestbedExtensionModule(TestbedRecordingStore store) => _store = store;

        /// <inheritdoc />
        public override string Id => TestbedIds.ModuleId + ".extend";

        /// <inheritdoc />
        public override void Configure(IUiModuleContext context)
        {
            context.Localization.AddJson(DictionaryPattern).AddLanguage(new UiLanguage(ExtraLanguageCode, ExtraLanguageName));

            var store = _store;
            context.Settings.AddPage(SettingsPageId, o =>
            {
                o.TitleKey = SettingsPageTitleKey;
                o.Order = SettingsPageOrder;
                o.CreateContent = _ => new TestbedSettingsPage { Store = store };
            });
            context.Settings.Hide(HiddenCategoryId);

            context.Docks.AddPanel(DockPanelId, o =>
            {
                o.TitleKey = DockPanelTitleKey;
                o.Side = DockPanelSide;
                o.CreateContent = TestbedDockPanel.Create;
            });
        }
    }
}
