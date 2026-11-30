// 시나리오 적용 상태를 공개 API 로 읽어 원격 scenario.dump 응답 JSON 으로 만드는 덤프(B15 D7)
using System.Collections.Generic;
using System.Text.Json.Nodes;
using Avalonia;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.testbed.Scenarios;

/// <summary>
/// 시나리오 적용 결과의 실제 상태를 공개 API 로 읽는다. UI 스레드에서만 부른다.
/// </summary>
/// <remarks>
/// JSON 은 <c>JsonValue.Create</c> 와 비제네릭 <c>Add(JsonNode)</c> 로만 만든다(웹 트리밍, B07 교훈).
/// </remarks>
public static class ScenarioDump
{
    /// <summary>
    /// <c>{applied, lastApply, commandRuns, undoDepth, theme, fonts, strings, docks, settings, openDocs}</c> 를 만든다.
    /// </summary>
    public static JsonObject Dump()
    {
        var app = XkxkUi.Current;
        return new JsonObject
        {
            ["applied"] = Strings(ScenarioUndo.Applied),
            ["lastApply"] = ScenarioUndo.LastApply?.ToJson(),
            ["commandRuns"] = CommandRuns(),
            ["undoDepth"] = JsonValue.Create(ScenarioUndo.Depth),
            ["theme"] = Theme(app),
            ["fonts"] = new JsonObject
            {
                ["fontName"] = JsonValue.Create(app.Settings.FontName),
                ["baseFontSize"] = JsonValue.Create(app.Settings.BaseFontSize),
            },
            ["strings"] = StringsState(app),
            ["docks"] = new JsonObject { ["definitions"] = DockIds(app) },
            ["settings"] = new JsonObject { ["categoryIds"] = Strings(app.SettingsPages.CategoryIds) },
            ["openDocs"] = Strings(ScenarioUndo.OpenWindowIds()),
        };
    }

    /// <summary>설정의 테마 ID·지금 요청된 테마 ID·Avalonia 실제 변형(Light·Dark)이다.</summary>
    private static JsonObject Theme(IUiAppContext app)
    {
        string? requested;
        try
        {
            requested = app.Themes.Requested.Id;
        }
        catch (System.Exception)
        {
            requested = null; // 설정 설치 전 등 해석 불가 — 덤프는 실패시키지 않는다
        }

        var variant = Application.Current?.ActualThemeVariant?.ToString();
        return new JsonObject
        {
            ["settingThemeId"] = JsonValue.Create(app.Settings.ThemeId),
            ["requestedId"] = JsonValue.Create(requested),
            ["actualVariant"] = JsonValue.Create(variant),
        };
    }

    /// <summary>현재 언어와 마지막 적용 시나리오의 add·override 키의 현재 값이다.</summary>
    private static JsonObject StringsState(IUiAppContext app)
    {
        var loc = app.Localization;
        var probe = new JsonObject();
        foreach (var key in ProbeKeys(ScenarioUndo.LastScenario))
        {
            probe[key] = JsonValue.Create(loc.Get(key));
        }

        return new JsonObject
        {
            ["language"] = JsonValue.Create(loc.Language),
            ["probe"] = probe,
        };
    }

    /// <summary>시나리오 strings.add·override 의 모든 언어 키(중복 제거, 처음 나온 순서)다.</summary>
    private static List<string> ProbeKeys(TestbedScenario? scenario)
    {
        var keys = new List<string>();
        var seen = new HashSet<string>(System.StringComparer.Ordinal);
        if (scenario?.Strings is not { } s)
        {
            return keys;
        }

        foreach (var table in new[] { s.Add, s.Override })
        {
            if (table is null)
            {
                continue;
            }

            foreach (var entries in table.Values)
            {
                if (entries is null)
                {
                    continue;
                }

                foreach (var key in entries.Keys)
                {
                    if (!string.IsNullOrWhiteSpace(key) && seen.Add(key))
                    {
                        keys.Add(key);
                    }
                }
            }
        }

        return keys;
    }

    private static JsonObject CommandRuns()
    {
        var o = new JsonObject();
        foreach (var (id, n) in ScenarioUndo.CommandRuns)
        {
            o[id] = JsonValue.Create(n);
        }

        return o;
    }

    private static JsonArray DockIds(IUiAppContext app)
    {
        var arr = new JsonArray();
        foreach (var d in app.DockPanels.Definitions)
        {
            arr.Add((JsonNode?)JsonValue.Create(d.Id));
        }

        return arr;
    }

    private static JsonArray Strings(IEnumerable<string> items)
    {
        var arr = new JsonArray();
        foreach (var s in items)
        {
            arr.Add((JsonNode?)JsonValue.Create(s));
        }

        return arr;
    }
}
