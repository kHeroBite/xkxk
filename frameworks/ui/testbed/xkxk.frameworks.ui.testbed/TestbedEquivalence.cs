// 동등성 시험 전용 표본 — 아이콘 표본 1개 손 등록과 진단 원격 testbed.registry_extra(B23 a20 §9.9·§9.10, XKXK_UI_EQUIV_SAMPLE 일 때만 컴파일)
#if XKXK_UI_EQUIV_SAMPLE
using System;
using xkxk.frameworks.ui.shell.Framework;
#if PD_DIAGNOSTICS
using System.Linq;
using System.Text.Json.Nodes;
using xkxk.frameworks.ui.shell.Diagnostics.Remote;
#endif

namespace xkxk.frameworks.ui.testbed;

/// <summary>
/// 매니페스트 동등성 판정(AC-1310) 전용 표본이다. MSBuild 속성 <c>XkxkUiEquivalenceSample=true</c> 일 때만 들어가므로
/// 기본 빌드·성능 측정 빌드의 런타임은 바뀌지 않는다(D-176). 프레임워크 공개 API 만 쓴다.
/// </summary>
internal static class TestbedEquivalence
{
    /// <summary>표본 아이콘 키다(손 코드 아이콘 등록이 0건이라 종류마다 1개 이상 판정을 위해 둔다).</summary>
    internal const string SampleIconKey = "testbed.equiv.sample";

    /// <summary>표본 아이콘 그림(SVG path, 24 격자)이다.</summary>
    internal const string SamplePathData = "M4 4h16v16H4z";

    /// <summary>표본 아이콘 개발자용 설명이다.</summary>
    internal const string SampleDescription = "manifest equivalence sample";

    /// <summary>손 코드 모드의 표본 아이콘 등록이다. 매니페스트 모드는 Manifest/icons.xkxkui.json 의 같은 항목이 대신한다.</summary>
    internal static void RegisterSample(IUiModuleContext context)
    {
        ArgumentNullException.ThrowIfNull(context);
        context.Icons.Add(SampleIconKey, o =>
        {
            o.PathData = SamplePathData;
            o.Description = SampleDescription;
        });
    }

#if PD_DIAGNOSTICS
    private static int s_installed;

    /// <summary>진단 원격 testbed.registry_extra 를 앱 수명 동안 한 번 설치한다.</summary>
    internal static void InstallRemote()
    {
        if (System.Threading.Interlocked.Exchange(ref s_installed, 1) != 0)
        {
            return;
        }

        RemoteCommandRouter.AddExtension(r => r.Register(
            "testbed.registry_extra",
            "registry extra for manifest equivalence (B23) [keys=a,b explicit icon keys] -> {windows:[{id,titleKey,title,descriptionKey,icon,category}],icons:[{key,kind,pathData,resourceKey,description,owner}],strings:{sources:[...]}}. read only",
            Extra));
    }

    private static JsonNode Extra(JsonObject a)
    {
        var app = XkxkUi.Current;
        var windows = new JsonArray();
        foreach (var w in app.Windows.Items)
        {
            windows.Add((JsonNode)new JsonObject
            {
                ["id"] = w.Id, ["titleKey"] = w.TitleKey, ["title"] = w.Title, ["descriptionKey"] = w.DescriptionKey,
                ["icon"] = w.Icon, ["category"] = w.Category,
            });
        }

        // 명시 아이콘 키 목록은 공개 API 에 없으므로 판정기가 registry.dump 의 icons.explicit 을 keys 로 넘긴다(순서 유지)
        var icons = new JsonArray();
        var keys = (a.Str("keys") ?? string.Empty).Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        foreach (var k in keys)
        {
            icons.Add(app.Icons.TryGet(k, out var d)
                ? new JsonObject
                {
                    ["key"] = d.Key, ["kind"] = d.Kind.ToString(), ["pathData"] = d.PathData, ["resourceKey"] = d.ResourceKey,
                    ["description"] = d.Description, ["owner"] = d.Owner,
                }
                : new JsonObject { ["key"] = k, ["missing"] = true });
        }

        // 문구 원본은 등록 순서가 뜻을 가지므로 순서 그대로 낸다(a20 §9.4)
        var sources = new JsonArray(app.LocalizationRegistry.Sources.Select(s => (JsonNode?)JsonValue.Create(s)).ToArray());
        return new JsonObject { ["windows"] = windows, ["icons"] = icons, ["strings"] = new JsonObject { ["sources"] = sources } };
    }
#endif
}
#endif
