// 시나리오 적용으로 생긴 변경의 되돌리기 스택·적용 기록 상태와 적용·되돌리기 결과 형식(B15 D5·D6·D7)
using System;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using xkxk.frameworks.ui.shell.Docking;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.testbed.Scenarios;

/// <summary>
/// 시나리오 적용 상태를 한곳에 둔다. 모든 멤버는 UI 스레드에서만 부른다(적용기·원격 명령·설정 패널이 같은 상태를 쓴다).
/// </summary>
/// <remarks>
/// <para>되돌리기는 성공한 변경마다 <see cref="Push"/> 로 쌓고 <see cref="ResetAll"/> 이 쌓은 역순으로 실행한다.</para>
/// <para>strings.add 는 공개 제거 수단이 없어 쌓지 않는다(a14 한계).</para>
/// </remarks>
public static class ScenarioUndo
{
    private static readonly List<Entry> s_stack = new();
    private static readonly List<string> s_applied = new();
    private static readonly Dictionary<string, int> s_commandRuns = new(StringComparer.Ordinal);
    private static readonly List<PocDocument> s_openedDocuments = new();

    /// <summary>쌓인 되돌리기 개수다.</summary>
    public static int Depth => s_stack.Count;

    /// <summary>마지막 되돌리기 이후 적용한 시나리오 이름(적용 순서)이다.</summary>
    public static IReadOnlyList<string> Applied => s_applied;

    /// <summary>마지막 적용 결과다. 적용한 적이 없으면 null 이다.</summary>
    public static ScenarioApplyResult? LastApply { get; private set; }

    /// <summary>마지막으로 적용한 시나리오다(덤프의 문구 probe 키 산출용). 적용한 적이 없으면 null 이다.</summary>
    public static TestbedScenario? LastScenario { get; private set; }

    /// <summary>시나리오 명령의 실행 횟수(명령 ID → 횟수)다.</summary>
    public static IReadOnlyDictionary<string, int> CommandRuns => s_commandRuns;

    /// <summary>되돌리기 하나를 쌓는다.</summary>
    /// <param name="section">섹션 이름(예 commands·menus·theme).</param>
    /// <param name="id">항목 ID.</param>
    /// <param name="undo">되돌리는 동작.</param>
    public static void Push(string section, string id, Action undo)
    {
        ArgumentNullException.ThrowIfNull(section);
        ArgumentNullException.ThrowIfNull(undo);
        s_stack.Add(new Entry(section, id ?? string.Empty, undo));
    }

    /// <summary>시나리오 명령이 한 번 실행됐음을 센다.</summary>
    public static void CountRun(string commandId)
    {
        ArgumentNullException.ThrowIfNull(commandId);
        s_commandRuns.TryGetValue(commandId, out var n);
        s_commandRuns[commandId] = n + 1;
    }

    /// <summary>시나리오가 연 문서를 기록한다(덤프의 openDocs, 되돌릴 때 닫기).</summary>
    public static void TrackOpened(PocDocument document)
    {
        ArgumentNullException.ThrowIfNull(document);
        if (!s_openedDocuments.Contains(document)) { s_openedDocuments.Add(document); }
    }

    /// <summary>시나리오가 연 문서 중 지금도 열려 있는 문서의 창 ID 다.</summary>
    public static IReadOnlyList<string> OpenWindowIds()
    {
        var ids = new List<string>();
        var shell = XkxkUi.Current.Shell;
        if (shell is null) { return ids; }

        var open = shell.Documents;
        foreach (var doc in s_openedDocuments)
        {
            if (Contains(open, doc)) { ids.Add(doc.WindowId); }
        }

        return ids;
    }

    /// <summary>적용 하나가 끝났음을 기록한다(적용기 전용).</summary>
    internal static void RecordApply(string? name, TestbedScenario scenario, ScenarioApplyResult result)
    {
        if (!string.IsNullOrEmpty(name)) { s_applied.Add(name); }

        LastScenario = scenario;
        LastApply = result;
    }

    /// <summary>
    /// 쌓인 되돌리기를 역순으로 모두 실행한다. 하나가 실패해도 나머지를 계속하고 실패는 결과의 errors 에 남긴다.
    /// 적용 이름·명령 실행 횟수·연 문서 기록도 비운다(마지막 결과·시나리오는 덤프 대조용으로 남긴다).
    /// </summary>
    public static ScenarioResetResult ResetAll()
    {
        var result = new ScenarioResetResult();
        for (var i = s_stack.Count - 1; i >= 0; i--)
        {
            var e = s_stack[i];
            try
            {
                e.Undo();
                result.Undone++;
            }
            catch (Exception ex)
            {
                result.Errors.Add(new ScenarioError(e.Section, e.Id, ex.Message));
            }
        }

        s_stack.Clear();
        s_applied.Clear();
        s_commandRuns.Clear();
        s_openedDocuments.Clear();
        return result;
    }

    /// <summary>문서가 지금 열린 문서 목록에 있는지 본다.</summary>
    internal static bool Contains(IReadOnlyList<PocDocument> open, PocDocument doc)
    {
        foreach (var d in open)
        {
            if (ReferenceEquals(d, doc)) { return true; }
        }

        return false;
    }

    private sealed record Entry(string Section, string Id, Action Undo);
}

/// <summary>적용·되돌리기 중 항목 하나의 실패다.</summary>
/// <param name="Section">섹션 이름.</param>
/// <param name="Id">항목 ID(없으면 빈 문자열).</param>
/// <param name="Message">실패 내용.</param>
public sealed record ScenarioError(string Section, string Id, string Message)
{
    /// <summary>원격 응답용 JSON 이다.</summary>
    public JsonObject ToJson() => new()
    {
        ["section"] = JsonValue.Create(Section),
        ["id"] = JsonValue.Create(Id),
        ["message"] = JsonValue.Create(Message),
    };
}

/// <summary><see cref="ScenarioUndo.ResetAll"/> 결과다.</summary>
public sealed class ScenarioResetResult
{
    /// <summary>실행한 되돌리기 개수다.</summary>
    public int Undone { get; internal set; }

    /// <summary>실패한 되돌리기다.</summary>
    public List<ScenarioError> Errors { get; } = new();

    /// <summary>원격 응답 <c>{undone, errors[]}</c> 이다.</summary>
    public JsonObject ToJson()
    {
        var errors = new JsonArray();
        foreach (var e in Errors)
        {
            errors.Add((JsonNode)e.ToJson());
        }

        return new JsonObject
        {
            ["undone"] = JsonValue.Create(Undone),
            ["errors"] = errors,
        };
    }
}

/// <summary>
/// <see cref="ScenarioApplier.Apply"/> 결과다. 원격 응답(D6)은 <see cref="ToJson"/> 이다.
/// </summary>
public sealed class ScenarioApplyResult
{
    private static readonly string[] s_sections =
        { "icons", "commands", "windows", "menus", "docks", "strings", "theme", "fonts", "run", "open" };

    private readonly Dictionary<string, int> _applied = new(StringComparer.Ordinal);
    private readonly List<ScenarioError> _errors = new();

    internal ScenarioApplyResult(string? name, string? sha256)
    {
        Name = name;
        Sha256 = sha256;
        foreach (var s in s_sections)
        {
            _applied[s] = 0;
        }
    }

    /// <summary>시나리오 이름이다.</summary>
    public string? Name { get; }

    /// <summary>원본 sha256 이다.</summary>
    public string? Sha256 { get; }

    /// <summary>오류가 하나도 없으면 true 다.</summary>
    public bool Ok => _errors.Count == 0;

    /// <summary>섹션별 성공 개수다.</summary>
    public IReadOnlyDictionary<string, int> Applied => _applied;

    /// <summary>항목별 실패다.</summary>
    public IReadOnlyList<ScenarioError> Errors => _errors;

    /// <summary>이번 적용 동안 새로 남은 진단이다.</summary>
    public IReadOnlyList<UiDiagnostic> Diagnostics => DiagnosticList;

    /// <summary>되돌릴 수 없어 기록만 한 변경이다(예 strings.override:en:key).</summary>
    public List<string> UndoUnavailable { get; } = new();

    /// <summary>적용에 걸린 시간(ms)이다.</summary>
    public double Ms { get; internal set; }

    internal List<UiDiagnostic> DiagnosticList { get; } = new();

    /// <summary>섹션 성공 개수를 하나 늘린다.</summary>
    public void Count(string section)
    {
        ArgumentNullException.ThrowIfNull(section);
        _applied.TryGetValue(section, out var n);
        _applied[section] = n + 1;
    }

    /// <summary>항목 실패를 남긴다.</summary>
    public void AddError(string section, string? id, string message)
    {
        ArgumentNullException.ThrowIfNull(section);
        _errors.Add(new ScenarioError(section, id ?? string.Empty, message ?? string.Empty));
    }

    /// <summary>
    /// 원격 응답 <c>{name,sha256,ok,applied,errors[],diagnostics[],undoUnavailable[],ms}</c> 이다.
    /// </summary>
    public JsonObject ToJson()
    {
        var applied = new JsonObject();
        foreach (var pair in _applied)
        {
            applied[pair.Key] = JsonValue.Create(pair.Value);
        }

        var errors = new JsonArray();
        foreach (var e in _errors)
        {
            errors.Add((JsonNode)e.ToJson());
        }

        var diagnostics = new JsonArray();
        foreach (var d in DiagnosticList)
        {
            diagnostics.Add((JsonNode)new JsonObject
            {
                ["id"] = JsonValue.Create(d.Id),
                ["severity"] = JsonValue.Create(d.Severity.ToString()),
                ["message"] = JsonValue.Create(d.Message),
                ["source"] = JsonValue.Create(d.Source),
            });
        }

        var undoUnavailable = new JsonArray();
        foreach (var u in UndoUnavailable)
        {
            undoUnavailable.Add((JsonNode?)JsonValue.Create(u));
        }

        return new JsonObject
        {
            ["name"] = JsonValue.Create(Name),
            ["sha256"] = JsonValue.Create(Sha256),
            ["ok"] = JsonValue.Create(Ok),
            ["applied"] = applied,
            ["errors"] = errors,
            ["diagnostics"] = diagnostics,
            ["undoUnavailable"] = undoUnavailable,
            ["ms"] = JsonValue.Create(Math.Round(Ms, 1)),
        };
    }
}
