// 시험대 모듈 — 데모 창·명령·벤치·강타입 표본을 프레임워크 공개 형식만으로 등록한다
using System.Diagnostics;
using xkxk.frameworks.ui.shell.Framework;
#if !XKXK_UI_MANIFEST
using xkxk.frameworks.ui.testbed.Samples;
using xkxk.frameworks.ui.views.Windows;
#endif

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
        Stamp(0);

#if XKXK_UI_MANIFEST
        // 매니페스트 모드(XkxkUiManifestMode=true, a20 §7·§9.9): 문구·아이콘·창·명령·메뉴 손 등록 전부를 생성 코드가 대체한다(Manifest/*.xkxkui.json).
        // 생성 순서는 문구 → 아이콘 → 창(강타입 포함) → 명령 → 메뉴라 하위 구간 기록은 한 구간(localization)에 몰린다.
        XkxkUiManifest.Register(context);
        Stamp(1);
        Stamp(2);
        Stamp(3);
#else
#if XKXK_UI_EQUIV_SAMPLE
        TestbedEquivalence.RegisterSample(context); // 동등성 빌드 전용 아이콘 표본(D-176, 기본 빌드에는 없음)
#endif
        // 시험대 기본 사전(셸 사전에서 옮긴 testbed.* 키, UTODO-0052)은 늘 등록한다. 확장 전용 사전은 TestbedExtensions 가 맡는다(D9).
        context.Localization.AddJson(DictionaryPattern);
        Stamp(1);
        TestbedWindows.Register(context);
        Stamp(2);
        TestbedCommands.Register(context);
        Stamp(3);
        TestbedMenus.Register(context); // 셸 표에서 옮긴 데모·벤치 메뉴 8개(명령 등록 뒤)
#endif
        Stamp(4);
        TestbedBench.Register(context);
        Stamp(5);

#if !XKXK_UI_MANIFEST
        // 강타입 창 등록 표본(뷰모델·화면·인자 3형식). 원격 docs.open 은 param 을 문자열로만 넘기므로 인자 형식은 string 이다.
        context.Windows.Register<TypedSampleViewModel, TypedSampleView, string>(
            TestbedIds.TypedSample,
            o => o.TitleKey = TestbedIds.TypedSampleTitleKey);
#endif
        Stamp(6);

#if PD_DIAGNOSTICS
        Scenarios.ScenarioRemote.Install(); // B15 D6 진단 원격 scenario.list·apply·dump·reset(레지스트리 무변경, 앱 수명 동안 한 번)
        Stamp(7);
        ModuleStages.Install();
#if XKXK_UI_EQUIV_SAMPLE
        TestbedEquivalence.InstallRemote(); // 동등성 판정 전용 원격 testbed.registry_extra(D-176)
#endif
#endif
    }

    /// <summary>진단판 전용(UTODO-0101 S0) 구간 시각 기록 — 제품판은 [Conditional] 로 호출 자체가 빠진다. 셸 내부 Mark 는 internal 이라 시험대는 자기 기록을 쓴다.</summary>
    [Conditional("PD_DIAGNOSTICS")]
    private static void Stamp(int i) => ModuleStages.Stamps[i] = Stopwatch.GetTimestamp();

    /// <summary>진단판 전용 구간 기록과 원격 조회 명령 testbed.module_stages(마지막 Configure 1회분, ms).</summary>
    private static class ModuleStages
    {
        internal static readonly long[] Stamps = new long[8];

#if PD_DIAGNOSTICS
        private static readonly string[] Names = { "localization", "windows", "commands", "menus", "bench", "typed", "scenario" };

        private static int s_installed;

        internal static void Install()
        {
            if (System.Threading.Interlocked.Exchange(ref s_installed, 1) != 0)
            {
                return;
            }

            xkxk.frameworks.ui.shell.Diagnostics.Remote.RemoteCommandRouter.AddExtension(r => r.Register(
                "testbed.module_stages", "시험대 모듈 Configure 하위 구간 ms(UTODO-0101 S0) → {localization,windows,commands,menus,bench,typed,scenario}", // i18n-ok 진단 help
                _ =>
                {
                    var o = new System.Text.Json.Nodes.JsonObject();
                    for (var i = 0; i < Names.Length; i++)
                    {
                        o[Names[i]] = System.Math.Round(Stopwatch.GetElapsedTime(Stamps[i], Stamps[i + 1]).TotalMilliseconds, 3);
                    }

                    return o;
                }));
        }
#endif
    }
}
