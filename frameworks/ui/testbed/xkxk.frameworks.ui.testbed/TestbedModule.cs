// 시험대 모듈 — 데모 창·명령·벤치·강타입 표본을 프레임워크 공개 형식만으로 등록한다
using xkxk.frameworks.ui.shell.Framework;
using xkxk.frameworks.ui.testbed.Samples;
using xkxk.frameworks.ui.views.Windows;

namespace xkxk.frameworks.ui.testbed;

/// <summary>
/// 별별UI 시험대 모듈이다. 호스트가 <c>AddModule&lt;TestbedModule&gt;()</c> 로 등록한다.
/// </summary>
public sealed class TestbedModule : UiModule
{
    /// <summary>시험대 기본 사전 패턴이다(<c>{lang}</c> 자리에 언어 코드가 들어간다).</summary>
    public const string DictionaryPattern = "avares://xkxk.frameworks.ui.testbed/Localization/testbed.{lang}.json";

    /// <inheritdoc />
    public override string Id => TestbedIds.ModuleId;

    /// <inheritdoc />
    public override void Configure(IUiModuleContext context)
    {
        // 시험대 기본 사전(셸 사전에서 옮긴 testbed.* 키, UTODO-0052)은 늘 등록한다. 확장 전용 사전은 TestbedExtensions 가 맡는다(D9).
        context.Localization.AddJson(DictionaryPattern);
        TestbedWindows.Register(context);
        TestbedCommands.Register(context);
        TestbedMenus.Register(context); // 셸 표에서 옮긴 데모·벤치 메뉴 8개(명령 등록 뒤)
        TestbedBench.Register(context);

        // 강타입 창 등록 표본(뷰모델·화면·인자 3형식). 원격 docs.open 은 param 을 문자열로만 넘기므로 인자 형식은 string 이다.
        context.Windows.Register<TypedSampleViewModel, TypedSampleView, string>(
            TestbedIds.TypedSample,
            o => o.TitleKey = TestbedIds.TypedSampleTitleKey);

#if PD_DIAGNOSTICS
        Scenarios.ScenarioRemote.Install(); // B15 D6 진단 원격 scenario.list·apply·dump·reset(레지스트리 무변경, 앱 수명 동안 한 번)
#endif
    }
}
