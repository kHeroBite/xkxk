// 문구 서비스 병합 부분(D2) — 레지스트리가 넘긴 사전·덮어쓰기·추가 언어를 내장 사전에 합치고 화면을 갱신한다
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Linq;

namespace xkxk.frameworks.ui.shell.Localization;

/// <summary>
/// <see cref="Loc"/> 의 병합 부분. 공개 멤버는 없고 문구 레지스트리(UiLocalizationRegistry)만 부른다.
/// 병합은 "먼저 읽은 값 사용" 규칙(내장 사전 로딩과 같음)을 따르고, 덮어쓰기만 기존 값을 바꾼다.
/// 사전이 바뀌면 PropertyChanged("Item[]")·("Item") 로 인덱서·Tr 바인딩을 다시 그리게 한다. UI 스레드에서 부른다.
/// </summary>
public sealed partial class Loc
{
    /// <summary>사전이 있는 언어 코드(병합 대상 언어 목록). 호출 시점의 사본.</summary>
    internal IReadOnlyList<string> LanguageCodes => _dict.Keys.ToList();

    /// <summary>언어 코드를 사전 키 형식으로 맞춘다(공백 제거·소문자·지역 제거, ko-KR → ko). 모르는 코드도 그대로 둔다.</summary>
    internal string NormalizeCode(string code) => Normalize(code, keepUnknown: true);

    /// <summary>그 언어 사전이 있고 lang.self 밖의 키가 하나라도 있으면 true.</summary>
    internal bool HasEntries(string code) =>
        _dict.TryGetValue(code, out var d) && d.Keys.Any(k => !string.Equals(k, "lang.self", StringComparison.Ordinal));

    /// <summary>
    /// 언어 사전을 만든다(없을 때만). lang.self 가 없으면 이름을 넣는다. 새로 만들었으면 true.
    /// 화면 갱신은 하지 않는다 — 부른 쪽이 묶음 끝에 <see cref="NotifyMerged"/> 를 부른다.
    /// </summary>
    internal bool EnsureLanguage(string code, string name)
    {
        var created = false;
        if (!_dict.TryGetValue(code, out var d))
        {
            d = _dict[code] = new Dictionary<string, string>(StringComparer.Ordinal);
            created = true;
        }

        if (!string.IsNullOrEmpty(name))
        {
            d.TryAdd("lang.self", name);
        }

        return created;
    }

    /// <summary>
    /// 새 키만 더한다. 이미 있는 키는 먼저 값을 유지하고 그 키를 <paramref name="duplicates"/> 에 모은다.
    /// 더한 키 수를 돌려준다. 화면 갱신은 하지 않는다.
    /// </summary>
    internal int MergeEntries(string code, IEnumerable<KeyValuePair<string, string>> entries, List<string> duplicates)
    {
        var target = _dict.TryGetValue(code, out var t) ? t : _dict[code] = new Dictionary<string, string>(StringComparer.Ordinal);
        var added = 0;
        foreach (var (key, value) in entries)
        {
            if (target.TryAdd(key, value ?? ""))
            {
                added++;
            }
            else
            {
                duplicates.Add(key);
            }
        }

        return added;
    }

    /// <summary>키 문구를 덮어쓴다(없으면 더한다). 화면 갱신은 하지 않는다.</summary>
    internal void OverrideEntry(string code, string key, string value)
    {
        var target = _dict.TryGetValue(code, out var t) ? t : _dict[code] = new Dictionary<string, string>(StringComparer.Ordinal);
        target[key] = value ?? "";
    }

    /// <summary>병합 기록을 문구 서비스 경고 출력(<see cref="Warn"/>)으로 남긴다.</summary>
    internal static void LogMerge(string message) => Log(message);

    /// <summary>
    /// 사전이 바뀌었음을 알린다 — 인덱서 바인딩 전체(Item[]·Item)와 언어 목록(Languages)을 다시 읽게 한다.
    /// 언어 변경 통지 도중에는 통지가 끝나며 어차피 다시 읽으므로 건너뛴다. LanguageChanged 는 내지 않는다(언어는 그대로다).
    /// </summary>
    internal void NotifyMerged()
    {
        if (_notifying)
        {
            return;
        }

        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(nameof(Languages)));
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs("Item[]"));
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs("Item"));
    }
}
