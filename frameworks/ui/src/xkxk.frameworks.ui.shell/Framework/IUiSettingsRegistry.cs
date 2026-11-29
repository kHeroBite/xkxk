// 설정 페이지 레지스트리 공개 계약 — 소비 제품이 설정 창에 페이지를 더하거나 내장 범주를 숨기는 진입점(D4)
using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using Avalonia.Controls;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// 소비 제품이 설정 창에 범주(페이지)를 더하거나 내장 범주를 숨기는 레지스트리다.
/// 모듈에서는 <c>IUiModuleContext.Settings</c>, 앱에서는 <c>IUiAppContext.SettingsPages</c> 로 얻는다.
/// </summary>
/// <remarks>
/// <para>프레임워크만 구현한다. 소비자는 이 인터페이스를 구현하지 않는다.</para>
/// <para>ID 는 Ordinal 로 비교한다. null·빈 값·공백 ID 와 예약 접두어(<see cref="UiRegistryOwners.ReservedPrefix"/>, "xkxk.") ID 는
/// XKUI0801(Error)로 보고하고 등록하지 않는다. 같은 ID 를 다시 등록하면 XKUI0802(Error)로 보고하고 첫 등록을 유지한다.
/// 없는 범주를 숨기면 XKUI0803(Warning)으로 보고하고 무시한다.</para>
/// <para>내장 범주 ID 는 <see cref="ShellSettingsIds"/> 이며 정렬 순서는 100·200·300·400·500 이다.</para>
/// <para>아무것도 등록·숨기지 않으면 설정 창은 지금과 같은 내장 5범주를 같은 순서로 보인다(기본값 불변).
/// 설정 창을 연 뒤의 등록·숨김은 창을 다시 열어야 반영된다.</para>
/// <para>확장 규칙: 멤버 추가만 한다(제거·서명 변경 금지).</para>
/// </remarks>
public interface IUiSettingsRegistry
{
    /// <summary>설정 페이지를 등록한다.</summary>
    /// <param name="id">페이지 ID(범주 키). 예약 접두어 "xkxk." 는 쓸 수 없다.</param>
    /// <param name="configure">옵션을 채우는 구성 대리자. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <returns>등록했으면 true, ID 가 잘못됐거나(XKUI0801) 이미 있어(XKUI0802) 거절했으면 false.</returns>
    bool AddPage(string id, Action<UiSettingsPageOptions> configure);

    /// <summary>
    /// 내용 형식으로 설정 페이지를 등록한다. 구성 대리자를 부르기 전에 <see cref="UiSettingsPageOptions.CreateContent"/> 를
    /// <c>new TPage()</c> 로 채운다(대리자가 다시 바꾸면 그 값을 쓴다).
    /// </summary>
    /// <typeparam name="TPage">페이지 내용 컨트롤 형식.</typeparam>
    /// <param name="id">페이지 ID(범주 키). 예약 접두어 "xkxk." 는 쓸 수 없다.</param>
    /// <param name="configure">옵션을 채우는 구성 대리자. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <returns>등록했으면 true, ID 가 잘못됐거나(XKUI0801) 이미 있어(XKUI0802) 거절했으면 false.</returns>
    bool AddPage<TPage>(string id, Action<UiSettingsPageOptions> configure)
        where TPage : Control, new();

    /// <summary>
    /// 범주를 설정 창에서 숨긴다. 내장 범주(<see cref="ShellSettingsIds"/>)와 등록한 페이지 ID 를 받는다.
    /// 없는 범주면 XKUI0803(Warning)으로 보고하고 무시한다. 이미 숨긴 범주는 아무것도 하지 않는다.
    /// </summary>
    /// <param name="categoryId">숨길 범주 ID. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <returns>숨김이 반영됐으면 true(이미 숨긴 범주도 true), 없는 범주라 무시했으면(XKUI0803) false.</returns>
    bool Hide(string categoryId);

    /// <summary>등록한 페이지를 제거한다. 내장 범주는 제거할 수 없다(숨김은 <see cref="Hide"/>).</summary>
    /// <param name="id">페이지 ID. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <returns>제거했으면 true, 그 ID 의 등록 페이지가 없으면 false.</returns>
    bool Remove(string id);

    /// <summary>등록한 페이지 정의를 ID(Ordinal)로 찾는다.</summary>
    /// <param name="id">페이지 ID. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <param name="definition">찾은 정의. 없으면 null.</param>
    /// <returns>찾았으면 true.</returns>
    bool TryGet(string id, [NotNullWhen(true)] out UiSettingsPageDefinition? definition);

    /// <summary>등록한 페이지 정의 목록(읽기 전용 사본, Order 순·같으면 등록 순). 내장 범주는 들어가지 않는다.</summary>
    IReadOnlyList<UiSettingsPageDefinition> Definitions { get; }

    /// <summary>
    /// 설정 창에 보일 범주 ID 의 실효 순서(읽기 전용 사본) — 내장 5범주 + 등록 페이지 − 숨긴 범주를 Order 순(같으면 내장·등록 순)으로 둔다.
    /// 등록·숨김이 0 이면 <see cref="ShellSettingsIds"/> 5개를 Appearance·Window·Language·Layout·System 순서로 돌려준다.
    /// </summary>
    IReadOnlyList<string> CategoryIds { get; }

    /// <summary>
    /// 등록(<see cref="UiRegistryChangeKind.Added"/>)·제거(<see cref="UiRegistryChangeKind.Removed"/>)·
    /// 숨김(<see cref="UiRegistryChangeKind.VisibilityChanged"/>) 뒤에 잠금 밖에서 발생한다.
    /// </summary>
    event EventHandler<UiRegistryChangedEventArgs>? Changed;
}
