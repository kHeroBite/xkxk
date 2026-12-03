// 매니페스트 항목(명령·메뉴·자리·모바일) 읽기 — ManifestReader 의 항목 부분(부록 a20 §3.2·§3.3)
using System;
using System.Collections.Generic;
using System.Collections.Immutable;
using System.Text.Json;

namespace xkxk.frameworks.ui.generators;

/// <summary>명령·메뉴 항목을 읽어 모델로 바꾼다. 오류가 난 항목은 넣지 않는다.</summary>
internal sealed partial class ManifestReader
{
    private static readonly HashSet<string> s_commandKeys = new(StringComparer.Ordinal)
    { "id", "titleKey", "iconKey", "gesture", "category", "descriptionKey", "execute", "canExecute", "when" };

    private static readonly HashSet<string> s_menuKeys = new(StringComparer.Ordinal)
    {
        "id", "parent", "kind", "order", "titleKey", "iconKey", "commandId", "commandParameter", "automationId",
        "visibleWhen", "visibleCommandId", "mobile", "when",
    };

    private static readonly HashSet<string> s_mobileKeys = new(StringComparer.Ordinal)
    { "inDrawer", "available", "unavailableReasonKey", "coveredAutomationIds" };

    private void ReadCommand(JsonElement e, string path, int index, ImmutableArray<ManifestCommand>.Builder commands)
    {
        _itemFailed = false;
        CheckKeys(e, path, s_commandKeys);
        var id = Text(e, path, "id", required: true);
        var titleKey = Text(e, path, "titleKey", required: true);
        var icon = Text(e, path, "iconKey");
        var gesture = Text(e, path, "gesture");
        if (gesture is { IsSymbol: false, Text.Length: 0 })
        {
            Fail("EmptyString", path + ".gesture");
        }
        var category = Text(e, path, "category");
        var description = Text(e, path, "descriptionKey");
        var execute = Method(e, path, "execute", required: true);
        var canExecute = Method(e, path, "canExecute");
        var when = When(e, path);
        if (!_itemFailed)
        {
            commands.Add(new ManifestCommand(_path, index, id!, titleKey!, icon, gesture, category, description, execute!, canExecute, when));
        }
    }

    private void ReadMenu(JsonElement e, string path, int index, ImmutableArray<ManifestMenu>.Builder menus)
    {
        _itemFailed = false;
        CheckKeys(e, path, s_menuKeys);
        var id = Text(e, path, "id", required: true);
        var parent = Text(e, path, "parent");
        var kindText = Text(e, path, "kind", required: true);
        string kind = "Command";
        if (kindText is not null)
        {
            kind = kindText.IsSymbol ? string.Empty : kindText.Text switch
            {
                "command" => "Command",
                "submenu" => "Submenu",
                "separator" => "Separator",
                _ => string.Empty,
            };
            if (kind.Length == 0)
            {
                Fail("InvalidKind", path + ".kind");
            }
        }
        var titleKey = Text(e, path, "titleKey", required: kind != "Separator");
        var commandId = Text(e, path, "commandId", required: kind == "Command");
        var parameter = Text(e, path, "commandParameter");
        var icon = Text(e, path, "iconKey");
        var automationId = Text(e, path, "automationId");
        ManifestValue? before = null, after = null;
        if (e.TryGetProperty("order", out var order))
        {
            ReadOrder(order, path + ".order", out before, out after);
        }
        var visibleCommandId = Text(e, path, "visibleCommandId");
        var visibility = ManifestVisibility.Always;
        string? visibleMethod = null;
        var visibleWhen = Text(e, path, "visibleWhen");
        if (visibleWhen is { IsSymbol: true })
        {
            visibility = ManifestVisibility.Method;
            visibleMethod = visibleWhen.Text;
        }
        else if (visibleWhen is not null && visibleWhen.Text == "commandRegistered")
        {
            visibility = ManifestVisibility.CommandRegistered;
            if (visibleCommandId is null && commandId is null)
            {
                Fail("VisibleNeedsCommand", path + ".visibleWhen");
            }
        }
        else if (visibleWhen is not null && visibleWhen.Text != "always")
        {
            Fail("InvalidVisibleWhen", path + ".visibleWhen");
        }
        var mobile = e.TryGetProperty("mobile", out var mobileElement) ? ReadMobile(mobileElement, path + ".mobile") : null;
        var when = When(e, path);
        if (!_itemFailed)
        {
            menus.Add(new ManifestMenu(_path, index, id!, parent, kind, before, after, titleKey, icon,
                commandId, parameter, automationId, visibility, visibleMethod, visibleCommandId, mobile, when));
        }
    }

    private void ReadOrder(JsonElement order, string path, out ManifestValue? before, out ManifestValue? after)
    {
        before = after = null;
        if (order.ValueKind != JsonValueKind.Object)
        {
            Fail("OrderNotObject", path);
            return;
        }
        CheckKeys(order, path, new HashSet<string>(StringComparer.Ordinal) { "before", "after" });
        before = Text(order, path, "before");
        after = Text(order, path, "after");
        if ((before is null) == (after is null))
        {
            Fail("OrderOneOf", path);
        }
    }

    private ManifestMobile? ReadMobile(JsonElement mobile, string path)
    {
        if (mobile.ValueKind != JsonValueKind.Object)
        {
            Fail("NotObject", path);
            return null;
        }
        CheckKeys(mobile, path, s_mobileKeys);
        var covered = ImmutableArray.CreateBuilder<ManifestValue>();
        if (mobile.TryGetProperty("coveredAutomationIds", out var list))
        {
            if (list.ValueKind != JsonValueKind.Array)
            {
                Fail("NotStringArray", path + ".coveredAutomationIds");
            }
            else
            {
                var i = 0;
                foreach (var item in list.EnumerateArray())
                {
                    var value = ToValue(item, path + ".coveredAutomationIds[" + i++ + "]");
                    if (value is not null)
                    {
                        covered.Add(value);
                    }
                }
            }
        }
        return new ManifestMobile(Bool(mobile, path, "inDrawer"), Bool(mobile, path, "available"),
            Text(mobile, path, "unavailableReasonKey"), new EquatableArray<ManifestValue>(covered.ToImmutable()));
    }
}
