// 시험대 시나리오 진단 원격 명령 scenario.list·apply·dump·reset 을 원격 라우터 확장으로 더한다(B15 D6, 진단 빌드 전용)
#if PD_DIAGNOSTICS
using System;
using System.IO;
using System.Text;
using System.Text.Json.Nodes;
using System.Threading;
using xkxk.frameworks.ui.shell.Diagnostics.Remote;

namespace xkxk.frameworks.ui.testbed.Scenarios;

/// <summary>
/// 시나리오 원격 명령이다. <see cref="RemoteCommandRouter.AddExtension"/> 공개 진입점만 쓰고 레지스트리는 바꾸지 않는다
/// (명령이 실행될 때만 시나리오가 레지스트리를 바꾼다). 응답 JSON 은 <c>JsonValue.Create</c> 와 비제네릭 <c>Add(JsonNode)</c> 로 만든다(웹 트리밍).
/// </summary>
public static class ScenarioRemote
{
    /// <summary>시나리오 목록 명령 이름이다.</summary>
    public const string ListCommand = "scenario.list";

    /// <summary>시나리오 적용 명령 이름이다.</summary>
    public const string ApplyCommand = "scenario.apply";

    /// <summary>시나리오 상태 덤프 명령 이름이다.</summary>
    public const string DumpCommand = "scenario.dump";

    /// <summary>시나리오 되돌리기 명령 이름이다.</summary>
    public const string ResetCommand = "scenario.reset";

    private static int s_installed;

    /// <summary>
    /// 원격 라우터에 시나리오 명령 4개를 더한다. 확장 목록은 앱 전역이라 모듈 구성이 여러 번 돌아도 한 번만 더한다.
    /// </summary>
    public static void Install()
    {
        if (Interlocked.Exchange(ref s_installed, 1) != 0)
        {
            return;
        }

        RemoteCommandRouter.AddExtension(Register);
    }

    private static void Register(RemoteCommandRouter r)
    {
        // 아래 도움말은 진단 원격 help 응답 전용이다(화면 문구 아님 — 원격 라우터 기본 명령과 같은 관례, 줄 끝 i18n-ok).
        r.Register(ListCommand, "시험대 시나리오 목록 → {scenarios:[{name,sha256}]}(sha256 = 리소스 원본 바이트)", _ => List()); // i18n-ok 진단 help
        r.Register(ApplyCommand,
            "시나리오 적용 name=<이름>|json=<본문> [reset=true 면 먼저 되돌림] → {name,sha256,ok,applied,errors,diagnostics,undoUnavailable,ms}", // i18n-ok 진단 help
            Apply);
        r.Register(DumpCommand, "시나리오 적용 상태(공개 API 로 읽은 실제 값) → applied·lastApply·commandRuns·undoDepth·theme·fonts·strings·docks·settings·openDocs", // i18n-ok 진단 help
            _ => ScenarioDump.Dump());
        r.Register(ResetCommand, "시나리오로 바꾼 것을 모두 되돌림 → {undone,errors[]}", _ => ScenarioUndo.ResetAll().ToJson()); // i18n-ok 진단 help
    }

    private static JsonNode List()
    {
        var arr = new JsonArray();
        foreach (var (name, sha256) in ScenarioLoader.List())
        {
            arr.Add((JsonNode)new JsonObject
            {
                ["name"] = JsonValue.Create(name),
                ["sha256"] = JsonValue.Create(sha256),
            });
        }

        return new JsonObject { ["scenarios"] = arr };
    }

    private static JsonNode Apply(JsonObject a)
    {
        var name = a.Str("name");
        var json = a.Str("json");
        if (string.IsNullOrEmpty(name) == string.IsNullOrEmpty(json))
        {
            throw new RemoteCommandException("인자 name 또는 json 중 하나만 주어야 합니다."); // i18n-ok 진단 원격 오류 응답
        }

        TestbedScenario scenario;
        string sha256;
        try
        {
            if (!string.IsNullOrEmpty(name))
            {
                var loaded = ScenarioLoader.Load(name);
                scenario = loaded.Scenario;
                sha256 = loaded.Sha256;
            }
            else
            {
                scenario = ScenarioLoader.Parse(json!);
                sha256 = ScenarioLoader.Sha256Hex(new UTF8Encoding(false).GetBytes(json!));
                name = string.IsNullOrEmpty(scenario.Name) ? "inline" : scenario.Name;
            }
        }
        catch (Exception ex) when (ex is FormatException or ArgumentException or FileNotFoundException)
        {
            // 형식 오류·없는 이름은 앱을 살린 채 명령 실패({ok:false,error})로 돌려준다.
            throw new RemoteCommandException(ex.Message);
        }

        if (a.Bool("reset"))
        {
            ScenarioUndo.ResetAll();
        }

        return ScenarioApplier.Apply(scenario, name, sha256).ToJson();
    }
}
#endif
