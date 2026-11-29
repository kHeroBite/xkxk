// 원격 명령(B14 D10) ext.info — 문구 병합·설정 창 범주·독 도구·저장소의 실제 화면 상태를 돌려준다(확장점 시험 extension_smoke 용)
#if PD_DIAGNOSTICS // 진단 빌드 전용(PdDiagnostics=true) — 제품판에는 이 명령이 없다
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Avalonia.VisualTree;
using Dock.Model.Controls;
using Dock.Model.Core;
using xkxk.frameworks.ui.data.Layout;
using xkxk.frameworks.ui.data.Logging;
using xkxk.frameworks.ui.shell.Docking;
using xkxk.frameworks.ui.shell.Framework;
using xkxk.frameworks.ui.shell.ViewModels.Settings;

namespace xkxk.frameworks.ui.shell.Diagnostics.Remote;

/// <summary>
/// 확장점(문구·설정 페이지·독 패널·저장소) 결과를 등록 표가 아니라 실제 상태에서 읽는다.
/// loc 는 병합 뒤 Loc 사전, settings.window 는 열린 설정 창 뷰모델의 Categories, dock.tools 는 현재 독 트리, storage 는 App 에 연결된 저장소 인스턴스다.
/// 키 sha256 정의: ko 키를 Ordinal 정렬해 "\n" 으로 이은 UTF-8 바이트의 SHA-256 소문자 16진(extension_smoke.py 와 같은 정의). 읽기 전용이다.
/// </summary>
internal static class RemoteExtensionCommands
{
    internal static void Register(RemoteCommandRouter r)
    {
        r.Register("ext.info", "확장점 실제 상태(B14 D10) [keys=1 이면 ko 키 전체 포함] → {loc:{language,languages,sources,koKeyCount,koKeySha256,koKeys?},settings:{categoryIds(레지스트리 실효 순서),definitions,window(열린 설정 창 Categories 의 Key 목록, 닫혀 있으면 null)},dock:{rootReady,tools:[{id,title,area,extension,panelId}]},storage:{layoutStore,settingsStore,layoutLibraryStore(FreshGuard 래퍼를 벗긴 Host 형식, 각 *Wrapper·*Target 동반),logSinks}}. 읽기 전용", Info);
    }

    private static JsonNode? Info(JsonObject a) => new JsonObject
    {
        ["loc"] = LocJson(a.Bool("keys")),
        ["settings"] = SettingsJson(),
        ["dock"] = DockJson(),
        ["storage"] = StorageJson(),
    };

    private static JsonObject LocJson(bool withKeys)
    {
        var loc = UiAppContext.Instance.CoreLoc; // 앱 컨텍스트 경유(B04 — RemoteLangCommands 와 같은 경로)
        var keys = loc.AllKeys.OrderBy(k => k, StringComparer.Ordinal).ToList();
        var result = new JsonObject
        {
            ["language"] = JsonValue.Create(loc.Language),
            ["languages"] = Strings(loc.Languages.Select(l => l.Code)),
            ["sources"] = Strings(XkxkUi.Current.LocalizationRegistry.Sources),
            ["koKeyCount"] = JsonValue.Create(keys.Count),
            ["koKeySha256"] = JsonValue.Create(KeySha256(keys)),
        };
        if (withKeys)
        {
            result["koKeys"] = Strings(keys);
        }

        return result;
    }

    /// <summary>정렬 키 sha256. 플랫폼이 해시를 지원하지 않으면 null(smoke 가 keys=1 로 받은 키에서 직접 계산한다).</summary>
    private static string? KeySha256(IReadOnlyList<string> sortedKeys)
    {
        try
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(string.Join("\n", sortedKeys)));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
        catch (PlatformNotSupportedException ex)
        {
            System.Diagnostics.Debug.WriteLine($"[경고][ext.info] SHA256 미지원 {ex.GetType().Name}");
            return null;
        }
    }

    private static JsonObject SettingsJson()
    {
        var registry = XkxkUi.Current.SettingsPages;
        var view = VisualTreeInspector.TopLevels().SelectMany(t => t.GetVisualDescendants())
            .OfType<Avalonia.Controls.Control>().FirstOrDefault(c => c is ISettingsRootView);
        JsonNode? window = null;
        if (view?.DataContext is SettingsWindowViewModel vm)
        {
            // 화면 목록 그대로(검색어가 있으면 걸러진 목록이다 — search 도 함께 낸다)
            window = new JsonObject
            {
                ["search"] = JsonValue.Create(vm.SearchText),
                ["keys"] = Strings(vm.Categories.Select(c => c.Key)),
                ["ids"] = Strings(vm.Categories.Select(c => c.Id.ToString())),
                ["titles"] = Strings(vm.Categories.Select(c => c.Title)),
            };
        }

        return new JsonObject
        {
            ["categoryIds"] = Strings(registry.CategoryIds),
            ["definitions"] = Strings(registry.Definitions.Select(d => d.Id)),
            ["window"] = window,
        };
    }

    private static JsonObject DockJson()
    {
        var root = RemoteShellAccess.Vm.Factory.Root;
        var tools = new JsonArray();
        if (root is not null)
        {
            var seen = new HashSet<IDockable>(ReferenceEqualityComparer.Instance);
            Walk(root, null, tools, seen);
        }

        return new JsonObject { ["rootReady"] = JsonValue.Create(root is not null), ["tools"] = tools };
    }

    /// <summary>독 트리를 돈다 — 보이는 자식, 루트의 숨김·고정(핀) 목록, 떠 있는 창의 레이아웃까지. area 는 도구를 담은 가장 가까운 독의 Id.</summary>
    private static void Walk(IDockable node, string? area, JsonArray tools, HashSet<IDockable> seen)
    {
        if (!seen.Add(node))
        {
            return;
        }

        if (node is ITool tool)
        {
            tools.Add((JsonNode)new JsonObject
            {
                ["id"] = JsonValue.Create(tool.Id),
                ["title"] = JsonValue.Create(tool.Title),
                ["area"] = JsonValue.Create(area),
                ["extension"] = JsonValue.Create(tool is ExtensionPanelTool),
                ["panelId"] = JsonValue.Create((tool as ExtensionPanelTool)?.PanelId),
            });
        }

        if (node is not IDock dock)
        {
            return;
        }

        foreach (var child in Children(dock))
        {
            Walk(child, dock.Id, tools, seen);
        }
    }

    private static IEnumerable<IDockable> Children(IDock dock)
    {
        IEnumerable<IDockable> all = dock.VisibleDockables ?? Enumerable.Empty<IDockable>();
        if (dock is IRootDock root)
        {
            all = all.Concat(root.HiddenDockables ?? Enumerable.Empty<IDockable>())
                .Concat(root.LeftPinnedDockables ?? Enumerable.Empty<IDockable>())
                .Concat(root.RightPinnedDockables ?? Enumerable.Empty<IDockable>())
                .Concat(root.TopPinnedDockables ?? Enumerable.Empty<IDockable>())
                .Concat(root.BottomPinnedDockables ?? Enumerable.Empty<IDockable>())
                .Concat((root.Windows ?? Enumerable.Empty<IDockWindow>()).Select(w => w.Layout).OfType<IDockable>());
        }

        return all.Where(d => d is not null).ToList();
    }

    /// <summary>
    /// App 은 Host 저장소를 FreshGuard 래퍼(--fresh 격리·진단 프로필)로 감싼다. xxxStore 는 래퍼를 벗긴 Host 저장소 형식,
    /// xxxWrapper 는 바깥 형식, xxxTarget 은 지금 실제로 읽고 쓰는 대상(격리 중이면 메모리) 형식이다.
    /// </summary>
    private static JsonObject StorageJson()
    {
        var o = new JsonObject();
        Store(o, "layoutStore", App.LayoutStore);
        Store(o, "settingsStore", App.SettingsStore);
        Store(o, "layoutLibraryStore", App.LayoutLibraryStore);
        o["logSinks"] = LogSinks();
        return o;
    }

    private static void Store(JsonObject o, string name, object? store)
    {
        var wrapper = store is FreshGuardLayoutStore or FreshGuardKeyValueStore;
        o[name] = JsonValue.Create((wrapper ? Private(store!, "_inner") : store)?.GetType().Name);
        o[name + "Wrapper"] = JsonValue.Create(wrapper ? store!.GetType().Name : null);
        o[name + "Target"] = JsonValue.Create((wrapper ? Private(store!, "Target") : store)?.GetType().Name);
    }

    /// <summary>FreshGuard 래퍼의 private 필드·속성 값(진단 전용 리플렉션). 읽지 못하면 null.</summary>
    private static object? Private(object store, string member)
    {
        try
        {
            var t = store is FreshGuardLayoutStore ? typeof(FreshGuardLayoutStore) : typeof(FreshGuardKeyValueStore);
            const BindingFlags flags = BindingFlags.NonPublic | BindingFlags.Instance;
            return t.GetField(member, flags)?.GetValue(store) ?? t.GetProperty(member, flags)?.GetValue(store);
        }
        catch (Exception ex)
        {
            System.Diagnostics.Debug.WriteLine($"[경고][ext.info] 저장소 래퍼 {member} 읽기 실패 {ex.GetType().Name}");
            return null;
        }
    }

    /// <summary>PdLog 에 실제로 붙은 싱크 형식 이름(공개 목록이 없어 진단 전용으로 내부 배열을 읽는다). 읽지 못하면 null.</summary>
    private static JsonNode? LogSinks()
    {
        try
        {
            var field = typeof(PdLog).GetField("s_sinks", BindingFlags.NonPublic | BindingFlags.Static);
            return field?.GetValue(null) is ILogSink[] sinks ? Strings(sinks.Select(s => s.GetType().Name)) : null;
        }
        catch (Exception ex)
        {
            System.Diagnostics.Debug.WriteLine($"[경고][ext.info] 로그 싱크 목록 읽기 실패 {ex.GetType().Name}");
            return null;
        }
    }

    // 제네릭 Add<T>·JsonArray 원소 자동 변환은 웹 트리밍에서 깨진다(B07) — JsonValue.Create + JsonNode 배열
    private static JsonArray Strings(IEnumerable<string?> values) =>
        new(values.Select(v => (JsonNode?)JsonValue.Create(v)).ToArray());
}
#endif
