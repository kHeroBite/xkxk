// 시험대 표본 설정 페이지 코드 — 기본 생성자(AddPage<TPage>)·언어 전환 때 문구 갱신·기록 저장소 위치/기록 수 표시(B14 D4·D9)
using System;
using Avalonia.Controls;
using Avalonia.Threading;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.testbed.Samples;

/// <summary>
/// <c>--testbed-extend</c> 일 때 <see cref="IUiSettingsRegistry"/> 의 <c>AddPage&lt;TPage&gt;</c> 로 붙는 표본 설정 페이지다.
/// 문구는 <c>testbed.extend.*</c> 사전 키만 쓰고, 언어가 바뀌면 다시 채운다.
/// </summary>
/// <remarks>
/// 매개변수 없는 생성자가 있어 <c>AddPage&lt;TestbedSettingsPage&gt;(id, ...)</c> 로 등록할 수 있다.
/// <see cref="Store"/> 를 주면(예 <c>o.CreateContent = _ =&gt; new TestbedSettingsPage { Store = store }</c>) 기록 저장소 위치와 기록 수를 함께 보인다.
/// 정적 가변 상태는 없다.
/// </remarks>
public partial class TestbedSettingsPage : UserControl
{
    private const string HeaderKey = "testbed.extend.settings.header";
    private const string DescKey = "testbed.extend.settings.desc";
    private const string EnabledKey = "testbed.extend.settings.enabled";
    private const string RecordingKey = "testbed.extend.settings.recording";
    private const string RecordingDescKey = "testbed.extend.settings.recording.desc";
    private const string PathKey = "testbed.extend.settings.recording.path";
    private const string CountKey = "testbed.extend.settings.recording.count";

    private TestbedRecordingStore? _store;
    private bool _attached;

    /// <summary>페이지 화면을 만든다. 화면에 붙을 때 언어 전환·기록 알림을 구독하고 떨어질 때 해제한다.</summary>
    public TestbedSettingsPage()
    {
        InitializeComponent();
        RefreshTexts();
        AttachedToVisualTree += (_, _) =>
        {
            _attached = true;
            XkxkUi.Current.Localization.LanguageChanged += RefreshTexts;
            Subscribe(_store);
            RefreshTexts();
        };
        DetachedFromVisualTree += (_, _) =>
        {
            _attached = false;
            XkxkUi.Current.Localization.LanguageChanged -= RefreshTexts;
            Unsubscribe(_store);
        };
    }

    /// <summary>표시할 기록 저장소. null 이면 위치·기록 수 줄을 숨긴다.</summary>
    public TestbedRecordingStore? Store
    {
        get => _store;
        set
        {
            if (ReferenceEquals(_store, value))
            {
                return;
            }

            Unsubscribe(_store);
            _store = value;
            Subscribe(_store);
            RefreshStore();
        }
    }

    /// <summary>표본 옵션 체크 상태(인스턴스 상태, 저장하지 않는다).</summary>
    public bool SampleEnabled
    {
        get => EnabledCheck.IsChecked == true;
        set => EnabledCheck.IsChecked = value;
    }

    private void Subscribe(TestbedRecordingStore? store)
    {
        if (store is not null && _attached)
        {
            store.Recorded += OnRecorded;
        }
    }

    private void Unsubscribe(TestbedRecordingStore? store)
    {
        if (store is not null)
        {
            store.Recorded -= OnRecorded;
        }
    }

    // 기록은 아무 스레드에서나 올 수 있으므로 화면 갱신은 UI 스레드로 넘긴다.
    private void OnRecorded() => Dispatcher.UIThread.Post(RefreshStore);

    private void RefreshTexts()
    {
        var loc = XkxkUi.Current.Localization;
        HeaderText.Text = loc.Get(HeaderKey);
        DescText.Text = loc.Get(DescKey);
        EnabledCheck.Content = loc.Get(EnabledKey);
        RecordingText.Text = loc.Get(RecordingKey);
        RecordingDescText.Text = loc.Get(RecordingDescKey);
        RefreshStore();
    }

    private void RefreshStore()
    {
        var store = _store;
        PathText.IsVisible = store is not null;
        CountText.IsVisible = store is not null;
        if (store is null)
        {
            return;
        }

        var loc = XkxkUi.Current.Localization;
        PathText.Text = loc.Format(PathKey, store.Folder ?? "-");
        CountText.Text = loc.Format(CountKey, store.RecordCount);
    }
}
