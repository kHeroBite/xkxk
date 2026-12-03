// 매니페스트 값 동등 모델 — 입력이 그대로면 증분 캐시가 재생성을 건너뛴다(부록 a20 §4.1)
using System;
using System.Collections;
using System.Collections.Generic;
using System.Collections.Immutable;
using System.Linq;

namespace xkxk.frameworks.ui.generators;

/// <summary>요소 단위 값 동등성을 가진 불변 배열. 레코드 필드로 써서 모델 전체가 값 동등이 되게 한다.</summary>
internal readonly struct EquatableArray<T> : IEquatable<EquatableArray<T>>, IEnumerable<T>
    where T : IEquatable<T>
{
    private readonly ImmutableArray<T> _items;

    public EquatableArray(ImmutableArray<T> items) => _items = items;

    public static EquatableArray<T> Empty => new(ImmutableArray<T>.Empty);

    public ImmutableArray<T> Items => _items.IsDefault ? ImmutableArray<T>.Empty : _items;

    public int Count => Items.Length;

    public T this[int index] => Items[index];

    public bool Equals(EquatableArray<T> other) => Items.SequenceEqual(other.Items);

    public override bool Equals(object? obj) => obj is EquatableArray<T> other && Equals(other);

    public override int GetHashCode()
    {
        var hash = 17;
        foreach (var item in Items)
        {
            hash = unchecked((hash * 31) + (item is null ? 0 : item.GetHashCode()));
        }
        return hash;
    }

    public IEnumerator<T> GetEnumerator() => ((IEnumerable<T>)Items).GetEnumerator();

    IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
}

/// <summary>
/// 매니페스트의 문자열 값. <c>@</c> 로 시작하면 C# 기호 참조(<see cref="IsSymbol"/>)이고 <see cref="Text"/> 는 <c>@</c> 를 뗀 식별자다.
/// 그 밖은 리터럴이며 <see cref="Text"/> 가 원문 그대로다(a20 §3.4).
/// </summary>
internal sealed record ManifestValue(string Text, bool IsSymbol)
{
    /// <summary>같은 종류 안 id 비교·참조 검사에 쓰는 키(기호와 리터럴을 구분한다).</summary>
    public string Key => IsSymbol ? "@" + Text : Text;
}

/// <summary>명령 선언(a20 §3.3) — <c>IUiCommandRegistry.Add</c> 한 번에 대응한다.</summary>
internal sealed record ManifestCommand(
    string File,
    int Index,
    ManifestValue Id,
    ManifestValue TitleKey,
    ManifestValue? IconKey,
    ManifestValue? Gesture,
    ManifestValue? Category,
    ManifestValue? DescriptionKey,
    string Execute,
    string? CanExecute,
    string? When);

/// <summary>메뉴 가시 조건(a20 §3.2 visibleWhen).</summary>
internal enum ManifestVisibility
{
    /// <summary>지정 없음 또는 <c>always</c> — <c>IsVisible</c> 를 두지 않는다.</summary>
    Always = 0,

    /// <summary><c>commandRegistered</c> — 명령 레지스트리에 판정 명령이 있을 때만 보인다.</summary>
    CommandRegistered = 1,

    /// <summary><c>@형식.메서드</c> — 메서드 그룹을 그대로 넣는다.</summary>
    Method = 2,
}

/// <summary>모바일 투영 힌트(a20 §3.2 mobile) — 값이 없는 키는 옵션 기본값을 그대로 둔다.</summary>
internal sealed record ManifestMobile(
    bool? InDrawer,
    bool? Available,
    ManifestValue? UnavailableReasonKey,
    EquatableArray<ManifestValue> CoveredAutomationIds);

/// <summary>메뉴 항목 선언(a20 §3.2) — <c>IUiMenuRegistry.Add</c> 한 번에 대응한다.</summary>
internal sealed record ManifestMenu(
    string File,
    int Index,
    ManifestValue Id,
    ManifestValue? Parent,
    string Kind,
    ManifestValue? InsertBefore,
    ManifestValue? InsertAfter,
    ManifestValue? TitleKey,
    ManifestValue? IconKey,
    ManifestValue? CommandId,
    ManifestValue? CommandParameter,
    ManifestValue? AutomationId,
    ManifestVisibility Visibility,
    string? VisibleMethod,
    ManifestValue? VisibleCommandId,
    ManifestMobile? Mobile,
    string? When);

/// <summary>창 선언(a20 §9.2) — <c>IUiWindowRegistry.Add</c> 또는 강타입 <c>UiWindowViewRegistration.Register</c> 한 번에 대응한다.
/// 형식·메서드 키(<see cref="Content"/> 등)는 <c>@</c> 를 뗀 기호다.</summary>
internal sealed record ManifestWindow(
    string File,
    int Index,
    ManifestValue Id,
    ManifestValue? TitleKey,
    ManifestValue? Title,
    ManifestValue? DescriptionKey,
    ManifestValue? IconKey,
    ManifestValue? Category,
    string? Placement,
    bool? AllowDuplicate,
    string? Prewarm,
    EquatableArray<ManifestValue> Aliases,
    bool? Replace,
    string? Content,
    string? CreateContent,
    string? View,
    string? ViewModel,
    string? Args,
    string? CreateViewModel,
    string? When);

/// <summary>아이콘 명시 등록(a20 §9.3) — <c>IUiIconRegistry.Add</c> 한 번에 대응한다.</summary>
internal sealed record ManifestIcon(
    string File,
    int Index,
    ManifestValue Key,
    ManifestValue? PathData,
    ManifestValue? ResourceKey,
    ManifestValue? Description,
    bool? Replace,
    string? When);

/// <summary>사전 항목 한 쌍(a20 §9.4 dictionary.entries).</summary>
internal sealed record ManifestEntry(ManifestValue Key, ManifestValue Value);

/// <summary>
/// 문구 원천 선언(a20 §9.4). <see cref="Kind"/> 는 json·dictionary·language·override 이고 종류마다 쓰는 필드만 채운다.
/// language 종류는 <see cref="Language"/> 에 code, <see cref="Value"/> 에 name 을 담는다.
/// </summary>
internal sealed record ManifestString(
    string File,
    int Index,
    string Kind,
    ManifestValue? Pattern,
    ManifestValue? Language,
    EquatableArray<ManifestEntry> Entries,
    ManifestValue? Key,
    ManifestValue? Value,
    string? When);

/// <summary>
/// 생성기 진단 한 건. <see cref="Microsoft.CodeAnalysis.Diagnostic"/> 은 값 동등이 아니어서 모델에는 문자열로 담고 출력 때 만든다.
/// <see cref="Line"/>·<see cref="Column"/> 은 0 부터 센다(위치를 모르면 0). 문구는 리소스 키 <see cref="MessageKey"/> 와 인자로 담는다(문화권별 출력).
/// </summary>
internal sealed record ManifestDiagnostic(string Id, string File, int Line, int Column, string MessageKey, EquatableArray<string> Args);

/// <summary>매니페스트 파일 하나를 읽은 결과.</summary>
internal sealed record ManifestFile(
    string Path,
    EquatableArray<ManifestCommand> Commands,
    EquatableArray<ManifestMenu> Menus,
    EquatableArray<ManifestWindow> Windows,
    EquatableArray<ManifestIcon> Icons,
    EquatableArray<ManifestString> Strings,
    EquatableArray<ManifestDiagnostic> Diagnostics);

/// <summary>MSBuild 속성에서 읽은 생성 설정(a20 §4.1 ④).</summary>
internal sealed record GeneratorSettings(string Namespace, bool Enabled);
