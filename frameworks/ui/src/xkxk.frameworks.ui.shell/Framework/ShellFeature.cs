// 셸 기능 켬·끔 대상 열거 — 값은 고정이고 새 기능은 끝에만 추가한다(UADR-0009, B13)
namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// 소비 제품이 <see cref="UiShellFeatures"/> 로 켜고 끌 수 있는 셸 기능이다.
/// </summary>
/// <remarks>
/// 값(번호)은 저장·원격 호환을 위해 고정이다. 새 값은 끝에만 추가하고 기존 값의 순서·번호는 바꾸지 않는다.
/// 기본은 전부 켬이다. 끄면 실효만 끄고 사용자 설정 저장값은 보존한다.
/// </remarks>
public enum ShellFeature
{
    /// <summary>둘러보기. 꺼지면 시작·단계 진행을 하지 않고 관련 메뉴를 숨긴다.</summary>
    Tour = 0,

    /// <summary>즐겨찾기. 꺼지면 막대를 표시하지 않고 추가하지 않는다.</summary>
    Favorites = 1,

    /// <summary>트레이. 꺼지면 트레이 메뉴 모델이 비어 있다.</summary>
    Tray = 2,

    /// <summary>창 스냅. 꺼지면 SDI 창 스냅과 스냅 설정의 실효를 끈다.</summary>
    Snap = 3,

    /// <summary>모션(전환 애니메이션). 꺼지면 실효를 끈다.</summary>
    Motion = 4,

    /// <summary>레이아웃 자동 저장. 꺼지면 실효를 끈다.</summary>
    AutoSave = 5,
}
