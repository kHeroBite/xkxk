// 시험대 시나리오 JSON(xkxk.testbed.scenario/1)을 담는 공개 모델 형식(B15 D2·D3)
using System.Collections.Generic;
using System.Text.Json;

namespace xkxk.frameworks.ui.testbed.Scenarios;

/// <summary>시나리오 파일 하나다. 섹션 목록은 기본 빈 목록이고 단일 섹션(theme·fonts·strings)은 없으면 null 이다.</summary>
public sealed class TestbedScenario
{
    /// <summary>지원하는 형식 이름이다.</summary>
    public const string SchemaId = "xkxk.testbed.scenario/1";

    /// <summary>형식 이름(<see cref="SchemaId"/>)이다.</summary>
    public string? Schema { get; set; }

    /// <summary>시나리오 이름(파일 이름과 같다)이다.</summary>
    public string? Name { get; set; }

    /// <summary>설명이다.</summary>
    public string? Description { get; set; }

    /// <summary>등록할 아이콘이다.</summary>
    public List<ScenarioIcon> Icons { get; set; } = new();

    /// <summary>등록할 명령이다.</summary>
    public List<ScenarioCommand> Commands { get; set; } = new();

    /// <summary>등록할 창이다.</summary>
    public List<ScenarioWindow> Windows { get; set; } = new();

    /// <summary>추가·숨김·제거할 메뉴다.</summary>
    public List<ScenarioMenu> Menus { get; set; } = new();

    /// <summary>등록할 독 패널이다.</summary>
    public List<ScenarioDock> Docks { get; set; } = new();

    /// <summary>바꿀 테마다.</summary>
    public ScenarioTheme? Theme { get; set; }

    /// <summary>바꿀 글꼴이다.</summary>
    public ScenarioFonts? Fonts { get; set; }

    /// <summary>더하거나 덮어쓸 문구다.</summary>
    public ScenarioStrings? Strings { get; set; }

    /// <summary>적용 뒤 실행할 명령 ID 다.</summary>
    public List<string> Run { get; set; } = new();

    /// <summary>적용 뒤 열 창 ID 다.</summary>
    public List<string> Open { get; set; } = new();

    /// <summary>적용 뒤 기대값(Python 판정 전용 — 적용기는 읽지 않는다)이다.</summary>
    public List<JsonElement>? Expect { get; set; }

    /// <summary>되돌린 뒤 기대값(Python 판정 전용)이다.</summary>
    public List<JsonElement>? ExpectAfterReset { get; set; }
}

/// <summary>아이콘 키와 경로(리소스 URI 또는 경로 데이터)다.</summary>
public sealed class ScenarioIcon
{
    /// <summary>아이콘 키다.</summary>
    public string? Key { get; set; }

    /// <summary>아이콘 경로다.</summary>
    public string? Path { get; set; }
}

/// <summary>명령 정의다. action 생략·"count" 는 실행 횟수만 세고 "open:&lt;창 ID&gt;" 는 그 창을 연다.</summary>
public sealed class ScenarioCommand
{
    /// <summary>명령 ID 다.</summary>
    public string? Id { get; set; }

    /// <summary>제목 사전 키다.</summary>
    public string? TitleKey { get; set; }

    /// <summary>제목 문자열(TitleKey 가 없을 때)이다.</summary>
    public string? Title { get; set; }

    /// <summary>아이콘 키다.</summary>
    public string? Icon { get; set; }

    /// <summary>단축키 문자열이다.</summary>
    public string? Gesture { get; set; }

    /// <summary>실행 동작이다.</summary>
    public string? Action { get; set; }
}

/// <summary>창 정의다. 내용은 textKey(있으면 사전 값) 아니면 text 를 보이는 TextBlock 이다.</summary>
public sealed class ScenarioWindow
{
    /// <summary>창 ID 다.</summary>
    public string? Id { get; set; }

    /// <summary>제목 사전 키다.</summary>
    public string? TitleKey { get; set; }

    /// <summary>제목 문자열이다.</summary>
    public string? Title { get; set; }

    /// <summary>아이콘 키다.</summary>
    public string? Icon { get; set; }

    /// <summary>내용 사전 키다.</summary>
    public string? TextKey { get; set; }

    /// <summary>내용 문자열이다.</summary>
    public string? Text { get; set; }

    /// <summary>중복 열기 허용 여부다.</summary>
    public bool? AllowDuplicate { get; set; }
}

/// <summary>메뉴 정의다. op 는 "add"(기본)·"hide"·"remove" 다.</summary>
public sealed class ScenarioMenu
{
    /// <summary>메뉴 ID 다.</summary>
    public string? Id { get; set; }

    /// <summary>동작이다.</summary>
    public string? Op { get; set; }

    /// <summary>부모 메뉴 ID 다.</summary>
    public string? Parent { get; set; }

    /// <summary>연결할 명령 ID 다.</summary>
    public string? Command { get; set; }

    /// <summary>제목 사전 키다.</summary>
    public string? TitleKey { get; set; }

    /// <summary>제목 문자열이다.</summary>
    public string? Title { get; set; }

    /// <summary>아이콘 키다.</summary>
    public string? Icon { get; set; }

    /// <summary>이 메뉴 ID 뒤에 넣는다.</summary>
    public string? InsertAfter { get; set; }

    /// <summary>이 메뉴 ID 앞에 넣는다.</summary>
    public string? InsertBefore { get; set; }
}

/// <summary>독 패널 정의다. side 는 "Left"·"Bottom"·"Right"·"Top" 이다.</summary>
public sealed class ScenarioDock
{
    /// <summary>패널 ID 다.</summary>
    public string? Id { get; set; }

    /// <summary>제목 사전 키다.</summary>
    public string? TitleKey { get; set; }

    /// <summary>제목 문자열이다.</summary>
    public string? Title { get; set; }

    /// <summary>붙는 쪽이다.</summary>
    public string? Side { get; set; }

    /// <summary>내용 사전 키다.</summary>
    public string? TextKey { get; set; }

    /// <summary>내용 문자열이다.</summary>
    public string? Text { get; set; }
}

/// <summary>테마 바꾸기다.</summary>
public sealed class ScenarioTheme
{
    /// <summary>테마 ID 다.</summary>
    public string? ThemeId { get; set; }
}

/// <summary>글꼴 바꾸기다.</summary>
public sealed class ScenarioFonts
{
    /// <summary>글꼴 이름이다.</summary>
    public string? FontName { get; set; }

    /// <summary>기본 글꼴 크기다.</summary>
    public double? BaseFontSize { get; set; }
}

/// <summary>문구 바꾸기다. add·override 는 언어 → (키 → 값) 사전이다.</summary>
public sealed class ScenarioStrings
{
    /// <summary>바꿀 현재 언어다.</summary>
    public string? Language { get; set; }

    /// <summary>더할 문구다.</summary>
    public Dictionary<string, Dictionary<string, string>> Add { get; set; } = new();

    /// <summary>덮어쓸 문구다.</summary>
    public Dictionary<string, Dictionary<string, string>> Override { get; set; } = new();
}
