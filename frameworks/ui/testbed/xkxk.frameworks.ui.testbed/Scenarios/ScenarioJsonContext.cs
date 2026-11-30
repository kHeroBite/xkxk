// 시나리오 JSON 을 리플렉션 없이 읽는 System.Text.Json 소스 생성 문맥(B15 D3)
using System.Text.Json;
using System.Text.Json.Serialization;

namespace xkxk.frameworks.ui.testbed.Scenarios;

/// <summary>시나리오 모델의 소스 생성 문맥이다. camelCase·주석 건너뛰기·끝 쉼표를 허용한다.</summary>
[JsonSourceGenerationOptions(
    PropertyNamingPolicy = JsonKnownNamingPolicy.CamelCase,
    ReadCommentHandling = JsonCommentHandling.Skip,
    AllowTrailingCommas = true)]
[JsonSerializable(typeof(TestbedScenario))]
public sealed partial class ScenarioJsonContext : JsonSerializerContext
{
}
