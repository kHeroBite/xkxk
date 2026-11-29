// 저장소·로그 싱크 교체 계약 시험 C127~C129 — ConfigureStorage 입력 검증·Host 덮어쓰기·XKUI1001·로그 싱크 1회 등록·XKUI1002 를 공개 API 로만 본다(a13, 계획 D3)
using System;
using System.Collections.Generic;
using System.Linq;
using xkxk.frameworks.ui.data.Layout;
using xkxk.frameworks.ui.data.Logging;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.test.framework.contract;

internal static class StorageChecks
{
    public static IEnumerable<ContractCase> All()
    {
        yield return new ContractCase("C127", "ConfigureStorage 체이닝·null → ArgumentNullException·Build 뒤 → InvalidOperationException, Options.Storage 기본 비어 있음·AddLogSink(null) → ANE", C127);
        yield return new ContractCase("C128", "교체 저장소가 Host 값을 덮음·미지정은 호스트 값 유지·교체 시 XKUI1001 Info, 교체 없으면 Host 그대로·XKUI1001 없음", C128);
        yield return new ContractCase("C129", "같은 로그 싱크 빌더 안 중복 추가 → XKUI1002 Warning 1건, 다른 빌더 반복 Build 에도 PdLog 등록 1회(수신 1번), 다른 싱크는 진단 없이 등록", C129);
    }

    private static int Count(UiDiagnostics d, string id) => d.Entries.Count(e => e.Id == id);

    private static void C127()
    {
        var o = new XkxkUiBuilderOptions();
        Check.True(o.Storage is not null, "Options.Storage 가 null");
        Check.True(o.Storage.LayoutStore is null && o.Storage.SettingsStore is null && o.Storage.LayoutLibraryStore is null && o.Storage.LogSinks.Count == 0,
            "기본 Storage 구성이 비어 있지 않음(저장소 null·로그 싱크 0개여야 함)");

        var s = new UiStorageOptions();
        var sink = new CountingSink();
        Check.True(ReferenceEquals(s.AddLogSink(sink), s), "AddLogSink 가 자기 자신을 돌려주지 않음");
        Check.True(s.LogSinks.Count == 1 && ReferenceEquals(s.LogSinks[0], sink), "AddLogSink 가 기록되지 않음");
        Check.Throws<ArgumentNullException>(() => s.AddLogSink(null!), "AddLogSink(null)");

        var b = XkxkUi.CreateBuilder();
        Check.Throws<ArgumentNullException>(() => b.ConfigureStorage(null!), "ConfigureStorage(null)");
        var called = 0;
        Check.True(ReferenceEquals(b.ConfigureStorage(_ => called++), b), "ConfigureStorage 가 같은 빌더를 돌려주지 않음");
        Check.True(called == 1, $"ConfigureStorage 대리자 호출 {called}회(즉시 1회여야 함)");
        b.Build();
        Check.Throws<InvalidOperationException>(() => b.ConfigureStorage(_ => { }), "Build 뒤 ConfigureStorage");
        FeatureChecks.RestoreDefault();
    }

    private static void C128()
    {
        Check.True(UiDiagnosticIds.StorageReplaced == "XKUI1001", "StorageReplaced 가 XKUI1001 이 아님");
        var hostLayout = new MemoryLayoutStore();
        var hostSettings = new MemoryLayoutStore();
        var hostLibrary = new MemoryKeyValueStore();

        // 일부 교체 — 준 것만 바뀌고 나머지는 호스트 값 유지
        var replacedLayout = new MemoryLayoutStore();
        var b = XkxkUi.CreateBuilder();
        SetHost(b.Options.Host, hostLayout, hostSettings, hostLibrary);
        var app = b.ConfigureStorage(s => s.LayoutStore = replacedLayout).Build();
        Check.True(ReferenceEquals(app.Options.Host.LayoutStore, replacedLayout), "교체 LayoutStore 가 Host 값을 덮지 않음");
        Check.True(ReferenceEquals(app.Options.Host.SettingsStore, hostSettings), "미지정 SettingsStore 가 호스트 값을 유지하지 않음");
        Check.True(ReferenceEquals(app.Options.Host.LayoutLibraryStore, hostLibrary), "미지정 LayoutLibraryStore 가 호스트 값을 유지하지 않음");
        var infos = app.Diagnostics.Entries.Where(e => e.Id == UiDiagnosticIds.StorageReplaced).ToList();
        Check.True(infos.Count >= 1 && infos.All(e => e.Severity == UiDiagnosticSeverity.Info), $"교체 시 XKUI1001 Info 가 없거나 Info 가 아님({infos.Count}건)");
        Check.True(!app.Diagnostics.HasErrors, "저장소 교체가 오류로 처리됨");

        // 셋 다 교체
        var allLayout = new MemoryLayoutStore();
        var allSettings = new MemoryLayoutStore();
        var allLibrary = new MemoryKeyValueStore();
        var b2 = XkxkUi.CreateBuilder();
        SetHost(b2.Options.Host, hostLayout, hostSettings, hostLibrary);
        var app2 = b2.ConfigureStorage(s =>
        {
            s.LayoutStore = allLayout;
            s.SettingsStore = allSettings;
            s.LayoutLibraryStore = allLibrary;
        }).Build();
        Check.True(ReferenceEquals(app2.Options.Host.LayoutStore, allLayout) && ReferenceEquals(app2.Options.Host.SettingsStore, allSettings)
            && ReferenceEquals(app2.Options.Host.LayoutLibraryStore, allLibrary), "셋 다 교체했는데 Host 에 반영되지 않은 저장소가 있음");
        Check.True(Count(app2.Diagnostics, UiDiagnosticIds.StorageReplaced) >= 1, "셋 다 교체에 XKUI1001 이 없음");

        // 교체 없음 — Host 그대로·진단 없음(기본값 불변)
        var b3 = XkxkUi.CreateBuilder();
        SetHost(b3.Options.Host, hostLayout, hostSettings, hostLibrary);
        var app3 = b3.ConfigureStorage(_ => { }).Build();
        Check.True(ReferenceEquals(app3.Options.Host.LayoutStore, hostLayout) && ReferenceEquals(app3.Options.Host.SettingsStore, hostSettings)
            && ReferenceEquals(app3.Options.Host.LayoutLibraryStore, hostLibrary), "교체 없는 Build 가 Host 저장소를 바꿈");
        Check.True(Count(app3.Diagnostics, UiDiagnosticIds.StorageReplaced) == 0, "교체 없는 Build 에 XKUI1001 이 생김");
        var plain = XkxkUi.CreateBuilder().Build();
        Check.True(Count(plain.Diagnostics, UiDiagnosticIds.StorageReplaced) == 0 && Count(plain.Diagnostics, UiDiagnosticIds.LogSinkDuplicate) == 0,
            "ConfigureStorage 없는 기본 Build 에 XKUI10xx 진단이 생김");
        FeatureChecks.RestoreDefault();
    }

    private static void C129()
    {
        Check.True(UiDiagnosticIds.LogSinkDuplicate == "XKUI1002", "LogSinkDuplicate 가 XKUI1002 가 아님");
        var sink = new CountingSink();
        var other = new CountingSink();
        try
        {
            // 같은 빌더에서 같은 싱크 2번 + 다른 싱크 1번
            var app1 = XkxkUi.CreateBuilder().ConfigureStorage(s => s.AddLogSink(sink).AddLogSink(sink).AddLogSink(other)).Build();
            var dup1 = app1.Diagnostics.Entries.Where(e => e.Id == UiDiagnosticIds.LogSinkDuplicate).ToList();
            Check.True(dup1.Count == 1, $"같은 싱크 중복 추가 XKUI1002 {dup1.Count}건(1건이어야 함)");
            Check.True(dup1[0].Severity == UiDiagnosticSeverity.Warning, "XKUI1002 가 Warning 이 아님");
            Check.True(!app1.Diagnostics.HasErrors, "로그 싱크 중복이 오류로 처리됨");

            // 다른 빌더로 Build 반복 — 이미 등록된 같은 싱크(D-29: XKUI1002 는 빌더 안 중복만, 반복 Build 는 PdLog 등록 1회로 판정)
            var app2 = XkxkUi.CreateBuilder().ConfigureStorage(s => s.AddLogSink(sink)).Build();
            Check.True(Count(app2.Diagnostics, UiDiagnosticIds.LogSinkDuplicate) == 0, $"다른 빌더의 반복 Build 에 XKUI1002 {Count(app2.Diagnostics, "XKUI1002")}건(빌더 안 중복이 아니므로 0건이어야 함)");
            Check.True(!app2.Diagnostics.HasErrors, "반복 Build 의 같은 싱크가 오류로 처리됨");

            var level = PdLog.IsEnabled(PdLogLevel.Warning) ? PdLogLevel.Warning : PdLogLevel.Critical;
            var marker = "c129-" + Guid.NewGuid().ToString("N");
            PdLog.Write(level, PdLogCategory.System, marker);
            Check.True(sink.CountOf(marker) == 1, $"같은 싱크가 로그 1건을 {sink.CountOf(marker)}번 받음(PdLog 등록 1회여야 함)");
            Check.True(other.CountOf(marker) == 1, $"다른 싱크가 로그 1건을 {other.CountOf(marker)}번 받음(1번이어야 함)");
        }
        finally
        {
            PdLog.RemoveSink(sink);
            PdLog.RemoveSink(other);
            FeatureChecks.RestoreDefault();
        }
    }

    private static void SetHost(UiHostOptions host, ILayoutStore layout, ILayoutStore settings, IKeyValueStore library)
    {
        host.LayoutStore = layout;
        host.SettingsStore = settings;
        host.LayoutLibraryStore = library;
    }

    /// <summary>받은 로그 메시지를 세는 시험용 싱크.</summary>
    private sealed class CountingSink : ILogSink
    {
        private readonly object _gate = new();
        private readonly List<string> _messages = new();

        public void Write(in PdLogEntry entry)
        {
            lock (_gate)
            {
                _messages.Add(entry.Message);
            }
        }

        public int CountOf(string message)
        {
            lock (_gate)
            {
                return _messages.Count(m => m == message);
            }
        }
    }
}
