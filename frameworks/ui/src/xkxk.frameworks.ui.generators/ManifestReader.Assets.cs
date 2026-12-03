// 매니페스트 B23 항목(창·아이콘·문구) 읽기 — ManifestReader 의 B23 부분(부록 a20 §9.2~§9.4·§9.7)
using System;
using System.Collections.Generic;
using System.Collections.Immutable;
using System.Text.Json;

namespace xkxk.frameworks.ui.generators;

/// <summary>창·아이콘·문구 항목을 읽어 모델로 바꾼다. 오류가 난 항목은 넣지 않는다.</summary>
internal sealed partial class ManifestReader
{
    private static readonly HashSet<string> s_windowKeys = new(StringComparer.Ordinal)
    {
        "id", "titleKey", "title", "descriptionKey", "iconKey", "category", "placement", "allowDuplicate", "prewarm",
        "aliases", "replace", "content", "createContent", "view", "viewModel", "args", "createViewModel", "when",
    };

    private static readonly HashSet<string> s_iconKeys = new(StringComparer.Ordinal)
    { "key", "pathData", "resourceKey", "description", "replace", "when" };

    // 문구 종류마다 허용 키(kind·when 공통)
    private static readonly Dictionary<string, string[]> s_stringKeys = new(StringComparer.Ordinal)
    {
        ["json"] = new[] { "pattern" },
        ["dictionary"] = new[] { "language", "entries" },
        ["language"] = new[] { "code", "name" },
        ["override"] = new[] { "language", "key", "value" },
    };

    private void ReadWindow(JsonElement e, string path, int index)
    {
        _itemFailed = false;
        CheckKeys(e, path, s_windowKeys);
        var id = Text(e, path, "id", required: true);
        var titleKey = Text(e, path, "titleKey");
        var title = Text(e, path, "title");
        var description = Text(e, path, "descriptionKey");
        var icon = Text(e, path, "iconKey");
        var category = Text(e, path, "category");
        var placement = Choice(e, path, "placement", "\"default\", \"sdi\"", ("default", "Default"), ("sdi", "Sdi"));
        var allowDuplicate = Bool(e, path, "allowDuplicate");
        var prewarm = Choice(e, path, "prewarm", "\"none\", \"warm\", \"keepReady\"",
            ("none", "None"), ("warm", "Warm"), ("keepReady", "KeepReady"));
        var aliases = StringArray(e, path, "aliases");
        var replace = Bool(e, path, "replace");
        var content = TypeRef(e, path, "content");
        var createContent = Method(e, path, "createContent");
        var view = TypeRef(e, path, "view");
        var viewModel = TypeRef(e, path, "viewModel");
        var args = TypeRef(e, path, "args");
        var createViewModel = Method(e, path, "createViewModel");
        var when = When(e, path);

        var contentKinds = (content is null ? 0 : 1) + (createContent is null ? 0 : 1) + (view is null ? 0 : 1);
        if (contentKinds > 1)
        {
            FailWith("XKUIGEN007", "WindowContentOneOf", path);
        }
        if (view is null && (viewModel is not null || args is not null || createViewModel is not null))
        {
            FailWith("XKUIGEN007", "WindowViewModelWithoutView", path);
        }
        if (view is not null && viewModel is null)
        {
            FailWith("XKUIGEN007", "WindowViewNeedsViewModel", path);
        }
        if (!_itemFailed)
        {
            _windows.Add(new ManifestWindow(_path, index, id!, titleKey, title, description, icon, category, placement,
                allowDuplicate, prewarm, aliases, replace, content, createContent, view, viewModel, args, createViewModel, when));
        }
    }

    private void ReadIcon(JsonElement e, string path, int index)
    {
        _itemFailed = false;
        CheckKeys(e, path, s_iconKeys);
        var key = Text(e, path, "key", required: true);
        var pathData = Text(e, path, "pathData");
        var resourceKey = Text(e, path, "resourceKey");
        var description = Text(e, path, "description");
        var replace = Bool(e, path, "replace");
        var when = When(e, path);
        if ((pathData is null) == (resourceKey is null))
        {
            FailWith("XKUIGEN007", "IconSourceOneOf", path);
        }
        if (!_itemFailed)
        {
            _icons.Add(new ManifestIcon(_path, index, key!, pathData, resourceKey, description, replace, when));
        }
    }

    private void ReadString(JsonElement e, string path, int index)
    {
        _itemFailed = false;
        var kindValue = Text(e, path, "kind", required: true);
        if (kindValue is null)
        {
            return;
        }
        if (kindValue.IsSymbol || !s_stringKeys.TryGetValue(kindValue.Text, out var keys))
        {
            FailWith("XKUIGEN008", "StringKindUnknown", path + ".kind");
            return;
        }
        var known = new HashSet<string>(keys, StringComparer.Ordinal) { "kind", "when" };
        CheckKeys(e, path, known);
        var kind = kindValue.Text;
        ManifestValue? pattern = null, language = null, key = null, value = null;
        var entries = EquatableArray<ManifestEntry>.Empty;
        switch (kind)
        {
            case "json":
                pattern = Text(e, path, "pattern", required: true);
                if (pattern is { IsSymbol: false } && pattern.Text.IndexOf("{lang}", StringComparison.Ordinal) < 0)
                {
                    FailWith("XKUIGEN008", "StringPatternNoLang", path + ".pattern");
                }
                break;
            case "dictionary":
                language = Text(e, path, "language", required: true);
                entries = Entries(e, path + ".entries");
                break;
            case "language":
                language = Text(e, path, "code", required: true);
                value = Text(e, path, "name", required: true);
                break;
            default:
                language = Text(e, path, "language", required: true);
                key = Text(e, path, "key", required: true);
                value = Text(e, path, "value", required: true);
                break;
        }
        var when = When(e, path);
        if (!_itemFailed)
        {
            _strings.Add(new ManifestString(_path, index, kind, pattern, language, entries, key, value, when));
        }
    }

    private EquatableArray<ManifestEntry> Entries(JsonElement e, string path)
    {
        var builder = ImmutableArray.CreateBuilder<ManifestEntry>();
        if (!e.TryGetProperty("entries", out var entries))
        {
            Fail("MissingKey", path);
        }
        else if (entries.ValueKind != JsonValueKind.Object)
        {
            Fail("NotObject", path);
        }
        else
        {
            foreach (var property in entries.EnumerateObject())
            {
                if (property.Value.ValueKind != JsonValueKind.String)
                {
                    FailWith("XKUIGEN008", "StringEntryNotString", path + "." + property.Name);
                    continue;
                }
                builder.Add(new ManifestEntry(new ManifestValue(property.Name, false),
                    new ManifestValue(property.Value.GetString() ?? string.Empty, false)));
            }
        }
        return new EquatableArray<ManifestEntry>(builder.ToImmutable());
    }

    /// <summary>정해진 문자열 값 중 하나를 C# 열거 멤버 이름으로 바꾼다. 없으면 null, 틀리면 XKUIGEN004.</summary>
    private string? Choice(JsonElement e, string path, string key, string allowed, params (string Json, string Member)[] choices)
    {
        var value = Text(e, path, key);
        if (value is null)
        {
            return null;
        }
        foreach (var (json, member) in choices)
        {
            if (!value.IsSymbol && value.Text == json)
            {
                return member;
            }
        }
        Fail("InvalidValue", path + "." + key, allowed);
        return null;
    }

    private EquatableArray<ManifestValue> StringArray(JsonElement e, string path, string key)
    {
        var builder = ImmutableArray.CreateBuilder<ManifestValue>();
        if (e.TryGetProperty(key, out var list))
        {
            if (list.ValueKind != JsonValueKind.Array)
            {
                Fail("NotStringArray", path + "." + key);
            }
            else
            {
                var i = 0;
                foreach (var item in list.EnumerateArray())
                {
                    if (ToValue(item, path + "." + key + "[" + i++ + "]") is { } value)
                    {
                        builder.Add(value);
                    }
                }
            }
        }
        return new EquatableArray<ManifestValue>(builder.ToImmutable());
    }

    /// <summary>형식 참조(<c>"@형식"</c>)를 읽는다. 리터럴이면 XKUIGEN004.</summary>
    private string? TypeRef(JsonElement e, string path, string key)
    {
        var value = Text(e, path, key);
        if (value is { IsSymbol: false })
        {
            Fail("NotTypeRef", path + "." + key);
            return null;
        }
        return value?.Text;
    }
}
