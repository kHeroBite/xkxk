// 독 패널 레지스트리 공개 계약 — 소비 제품이 기존 패널 영역 탭 끝에 패널을 더하는 진입점(D5, 등록 0 이면 기본 레이아웃 불변)
using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using Avalonia.Controls;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// 독 패널을 ID 로 등록·제거·조회하는 레지스트리다.
/// 모듈에서는 <c>IUiModuleContext.Docks</c>, 앱에서는 <c>IUiAppContext.DockPanels</c> 로 얻는다.
/// </summary>
/// <remarks>
/// <para>프레임워크만 구현한다. 소비자는 이 인터페이스를 구현하지 않는다. 앞으로 멤버가 추가될 수 있다.</para>
/// <para>배치: 패널은 <see cref="UiDockPanelOptions.Side"/> 에 해당하는 기존 패널 영역의 탭 끝에 닫기·띄우기가 막힌 도구로 들어간다.
/// 새 패널 영역은 만들지 않으며 레이아웃 저장 형식도 바뀌지 않는다. 저장된 레이아웃에 지금 없는 패널 ID 는 복원 때 건너뛴다.</para>
/// <para>시점: 패널은 레이아웃을 만들 때 반영된다. 레이아웃이 이미 만들어진 뒤에 등록하면 다음 레이아웃 초기화 때 반영되고
/// XKUI0904(Info)를 남긴다. 제거도 다음 레이아웃 초기화 때 반영된다.</para>
/// <para>규칙 위반은 예외 대신 진단을 남기고 false 를 돌려준다 — 빈·공백 ID 또는 프레임워크 밖 주체의 예약 접두어(xkxk.) ID 는 XKUI0901,
/// 같은 ID 재등록은 XKUI0902(첫 등록 유지). 내용 생성 대리자가 예외를 던지면 빈 패널 + XKUI0903 이다.
/// 인자가 null 이면 <see cref="ArgumentNullException"/>, 정의되지 않은 <see cref="UiDockSide"/> 는 <see cref="ArgumentOutOfRangeException"/> 이다.</para>
/// <para>아무것도 등록하지 않으면 <see cref="Definitions"/> 는 빈 목록이고 독 레이아웃은 지금과 같다(기본값 불변).</para>
/// <para>스레드: UI 스레드에서 부른다. <see cref="Changed"/> 는 내부 잠금 밖에서 발생하며 구독자 예외는 삼키지 않는다.</para>
/// <para>확장 규칙(UADR-0009): 멤버 추가와 옵션 객체(<see cref="UiDockPanelOptions"/>) 속성 추가로만 넓힌다.</para>
/// </remarks>
public interface IUiDockRegistry
{
    /// <summary>독 패널을 등록한다.</summary>
    /// <param name="id">패널 ID(대소문자 구분). null 이면 <see cref="ArgumentNullException"/>. 빈·공백·예약 접두어면 XKUI0901 후 false.</param>
    /// <param name="configure">옵션을 채우는 대리자. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <returns>등록했으면 true. 무효 ID(XKUI0901)·중복 ID(XKUI0902)면 등록하지 않고 false.</returns>
    /// <exception cref="ArgumentNullException"><paramref name="id"/> 또는 <paramref name="configure"/> 가 null 일 때.</exception>
    /// <exception cref="ArgumentOutOfRangeException">대리자가 정의되지 않은 <see cref="UiDockSide"/> 를 넣을 때.</exception>
    bool AddPanel(string id, Action<UiDockPanelOptions> configure);

    /// <summary>
    /// 뷰와 뷰모델 형식으로 독 패널을 등록한다. 내용은 <typeparamref name="TView"/> 를 만들고
    /// <c>DataContext</c> 에 새 <typeparamref name="TViewModel"/> 을 넣어 만든다(대리자가 정한 <see cref="UiDockPanelOptions.CreateContent"/> 보다 우선).
    /// </summary>
    /// <typeparam name="TViewModel">뷰모델 형식(매개변수 없는 생성자).</typeparam>
    /// <typeparam name="TView">뷰 형식(매개변수 없는 생성자를 가진 Control).</typeparam>
    /// <param name="id">패널 ID. 규칙은 <see cref="AddPanel(string, Action{UiDockPanelOptions})"/> 와 같다.</param>
    /// <param name="configure">옵션을 채우는 대리자. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <returns><see cref="AddPanel(string, Action{UiDockPanelOptions})"/> 와 같다.</returns>
    /// <exception cref="ArgumentNullException"><paramref name="id"/> 또는 <paramref name="configure"/> 가 null 일 때.</exception>
    bool AddPanel<TViewModel, TView>(string id, Action<UiDockPanelOptions> configure)
        where TView : Control, new()
        where TViewModel : class, new();

    /// <summary>독 패널을 제거한다. 다음 레이아웃 초기화 때 화면에서 빠진다.</summary>
    /// <param name="id">패널 ID. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <returns>제거했으면 true. 없으면 false(진단 없음).</returns>
    /// <exception cref="ArgumentNullException"><paramref name="id"/> 가 null 일 때.</exception>
    bool Remove(string id);

    /// <summary>ID 로 독 패널 정의를 찾는다.</summary>
    /// <param name="id">패널 ID. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <param name="panel">찾은 정의. 없으면 null.</param>
    /// <returns>찾았으면 true.</returns>
    /// <exception cref="ArgumentNullException"><paramref name="id"/> 가 null 일 때.</exception>
    bool TryGet(string id, [NotNullWhen(true)] out UiDockPanelDefinition? panel);

    /// <summary>등록된 독 패널 정의 전체의 사본(등록 순서). 등록이 없으면 빈 목록이다.</summary>
    IReadOnlyList<UiDockPanelDefinition> Definitions { get; }

    /// <summary>독 패널이 등록·제거되면 발생한다. <see cref="UiRegistryChangedEventArgs.Id"/> 는 패널 ID 다.</summary>
    /// <remarks>종류는 <see cref="UiRegistryChangeKind.Added"/>·<see cref="UiRegistryChangeKind.Removed"/> 다. 모르는 종류를 받으면 전체가 바뀐 것으로 보고 다시 읽는다.</remarks>
    event EventHandler<UiRegistryChangedEventArgs>? Changed;
}
