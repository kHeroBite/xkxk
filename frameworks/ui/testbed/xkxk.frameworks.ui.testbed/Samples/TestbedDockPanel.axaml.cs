// 시험대 표본 독 패널 코드 — 패널 ID·제목 키 상수와 CreateContent 대리자용 생성 진입점, 언어 전환 때 문구 갱신(B14 D5·D9)
using System;
using Avalonia.Controls;
using Avalonia.Interactivity;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.testbed.Samples;

/// <summary>
/// <c>--testbed-extend</c> 일 때 <see cref="IUiDockRegistry.AddPanel(string, Action{UiDockPanelOptions})"/> 로 붙는 표본 독 패널이다.
/// 문구는 <c>testbed.extend.*</c> 사전 키만 쓰고, 언어가 바뀌면 다시 채운다.
/// </summary>
/// <remarks>
/// 등록 예: <c>docks.AddPanel(TestbedDockPanel.PanelId, o =&gt; { o.TitleKey = TestbedDockPanel.TitleKey; o.CreateContent = TestbedDockPanel.Create; });</c>
/// 매개변수 없는 생성자가 있어 <c>AddPanel&lt;TViewModel, TView&gt;</c> 의 뷰 형식으로도 쓸 수 있다.
/// 정적 가변 상태는 없다(누른 횟수는 인스턴스마다 따로 센다).
/// </remarks>
public partial class TestbedDockPanel : UserControl
{
    /// <summary>독 패널 ID(독 트리 Tool Id). 예약 접두어(xkxk.)를 피한다.</summary>
    public const string PanelId = "testbed.extend.panel";

    /// <summary>독 탭 제목 문구 키(<see cref="UiDockPanelOptions.TitleKey"/>).</summary>
    public const string TitleKey = "testbed.extend.panel.title";

    private const string HeadingKey = "testbed.extend.panel.heading";
    private const string BodyKey = "testbed.extend.panel.body";
    private const string ButtonKey = "testbed.extend.panel.button";
    private const string ClickedKey = "testbed.extend.panel.clicked";

    private int _clicks;

    /// <summary>패널 화면을 만든다. 화면에 붙을 때 언어 전환을 구독하고 떨어질 때 해제한다.</summary>
    public TestbedDockPanel()
    {
        InitializeComponent();
        RefreshTexts();
        AttachedToVisualTree += (_, _) =>
        {
            XkxkUi.Current.Localization.LanguageChanged += RefreshTexts;
            RefreshTexts();
        };
        DetachedFromVisualTree += (_, _) => XkxkUi.Current.Localization.LanguageChanged -= RefreshTexts;
    }

    /// <summary>패널이 들어간 영역. <see cref="Create"/> 로 만들었을 때만 값이 있다.</summary>
    public UiDockSide? Side { get; private set; }

    /// <summary><see cref="UiDockPanelOptions.CreateContent"/> 에 넘기는 생성 진입점이다.</summary>
    /// <param name="context">프레임워크가 넘기는 내용 생성 문맥. null 이면 <see cref="ArgumentNullException"/>.</param>
    /// <returns>새 패널 화면.</returns>
    public static Control Create(UiDockPanelContext context)
    {
        ArgumentNullException.ThrowIfNull(context);
        return new TestbedDockPanel { Side = context.Side };
    }

    private void OnTry(object? sender, RoutedEventArgs e)
    {
        _clicks++;
        RefreshStatus();
    }

    private void RefreshTexts()
    {
        var loc = XkxkUi.Current.Localization;
        HeadingText.Text = loc.Get(HeadingKey);
        BodyText.Text = loc.Get(BodyKey);
        TryButton.Content = loc.Get(ButtonKey);
        RefreshStatus();
    }

    private void RefreshStatus()
    {
        StatusText.Text = _clicks == 0 ? string.Empty : XkxkUi.Current.Localization.Format(ClickedKey, _clicks);
    }
}
