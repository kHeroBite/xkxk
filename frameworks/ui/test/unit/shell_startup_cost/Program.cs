// 셸 기동 비용 개선(UTODO-0101 S2·S3) 동등 자기시험 — 기본 명령 58개 단축키·아이콘 유효성, 모듈·앱 등록 검사 유지, 문구 사전 언어 목록·대체 조회를 셸 공개 형식으로 본다
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using xkxk.frameworks.ui.shell.Framework;
using xkxk.frameworks.ui.shell.Platform;

namespace xkxk.frameworks.ui.test.unit.shell_startup_cost;

/// <summary>모듈 등록 검사가 그대로인지 보는 시험 모듈. ID 가 예약 접두어(xkxk.)로 시작해도 셸이 아니면 검사 대상이다.</summary>
internal sealed class ProbeModule : UiModule
{
    public const string BadGestureId = "probe.badGesture";
    public const string BadIconId = "probe.badIcon";

    public override string Id => "xkxk.test.probe";

    public override void Configure(IUiModuleContext context)
    {
        context.Commands.Add(BadGestureId, o => { o.TitleKey = "common.ok"; o.Gesture = "Ctrl+NoSuchKey"; o.Execute = _ => { }; });
        context.Commands.Add(BadIconId, o => { o.TitleKey = "common.ok"; o.Icon = "probe.no.such.icon"; o.Execute = _ => { }; });
    }
}

/// <summary>
/// 사용: dotnet run -c Release
/// 사례
///   shell.count        셸 주체(xkxk.shell) 기본 명령 58개(수정 전 기준선 실측)
///   shell.gesture.*    셸 명령 단축키는 null 이거나 UiGestureText.IsValid(등록 검사와 같은 규칙) — S2 가 셸 등록 검사를 생략해도 같은 값이 남는다
///   shell.icon.*       셸 명령 아이콘은 null 이거나 아이콘 레지스트리에서 해석된다
///   shell.diag         셸 명령에 대한 단축키 무효(XKUI0305)·아이콘 없음(XKUI0304) 진단 0
///   module.*           모듈(ID 가 xkxk. 로 시작) 등록의 무효 단축키는 버리고 XKUI0305, 없는 아이콘은 XKUI0304 — 검사 유지
///   app.*              앱 수준 등록(XkxkUi.Current.Commands)도 같은 검사
///   loc.*              언어 목록(코드·lang.self 이름, ko 먼저)·en 값·en 누락 키의 ko 대체·없는 키 빈 문자열을 원본 JSON 에서 계산한 기대값과 비교 — S3 지연 적재 전후 같아야 한다
/// rc 0 = 전부 PASS, 1 = 그 밖.
/// </summary>
internal static class Program
{
    private const int ShellCommandCount = 58; // 수정 전 기준선 실측(2026-12-03 obuild-1 실행) — 파일 머리말의 61개 중 3개는 시험대로 옮겨졌다
    private static readonly List<string> Failures = new();
    private static int _checks;

    private static int Main()
    {
        Console.OutputEncoding = Encoding.UTF8;
        var app = XkxkUi.CreateBuilder().AddModule<ProbeModule>().Build();
        CheckShellCommands();
        CheckModuleKept(app);
        CheckAppKept();
        CheckLocalization();

        Console.WriteLine($"checks={_checks} failures={Failures.Count}");
        foreach (var f in Failures)
        {
            Console.WriteLine("FAIL " + f);
        }

        Console.WriteLine(Failures.Count == 0 ? "PASS" : "FAIL");
        return Failures.Count == 0 ? 0 : 1;
    }

    private static void CheckShellCommands()
    {
        var ctx = XkxkUi.Current;
        var shell = ctx.Commands.Commands.Where(c => c.Owner == UiRegistryOwners.Shell).ToList();
        Check("shell.count", shell.Count == ShellCommandCount, $"셸 명령 {shell.Count}개(기대 {ShellCommandCount})");
        var gestures = 0;
        foreach (var c in shell)
        {
            if (c.Gesture is not null)
            {
                gestures++;
                Check("shell.gesture." + c.Id, UiGestureText.IsValid(c.Gesture), "무효 단축키 " + c.Gesture);
            }

            if (c.Icon is not null)
            {
                Check("shell.icon." + c.Id, ctx.Icons.TryGet(c.Icon, out _), "해석 안 되는 아이콘 " + c.Icon);
            }
        }

        Check("shell.gesture.some", gestures > 0, "단축키가 있는 셸 명령 0개 — 검사기 무효");
        var bad = ctx.Diagnostics.Entries.Count(d => d.Source == UiRegistryOwners.Shell
            && (d.Id == UiDiagnosticIds.CommandGestureInvalid || d.Id == UiDiagnosticIds.CommandIconMissing));
        Check("shell.diag", bad == 0, $"셸 명령 진단 {bad}건");
        Console.WriteLine($"shell commands={shell.Count} gestures={gestures}");
    }

    private static void CheckModuleKept(XkxkUiApplication app)
    {
        var ctx = XkxkUi.Current;
        Check("module.gesture.dropped", ctx.Commands.TryGet(ProbeModule.BadGestureId, out var g) && g.Gesture is null, "모듈의 무효 단축키가 남음");
        var diags = app.Diagnostics.Entries.Concat(ctx.Diagnostics.Entries).ToList();
        Check("module.gesture.diag", diags.Any(d => d.Id == UiDiagnosticIds.CommandGestureInvalid && d.Message.Contains(ProbeModule.BadGestureId, StringComparison.Ordinal)), "XKUI0305 없음");
        Check("module.icon.diag", diags.Any(d => d.Id == UiDiagnosticIds.CommandIconMissing && d.Message.Contains(ProbeModule.BadIconId, StringComparison.Ordinal)), "XKUI0304 없음");
    }

    private static void CheckAppKept()
    {
        var ctx = XkxkUi.Current;
        ctx.Commands.Add("app.badGesture", o => { o.Gesture = "Ctrl+NoSuchKey"; o.Icon = "app.no.such.icon"; o.Execute = _ => { }; });
        Check("app.gesture.dropped", ctx.Commands.TryGet("app.badGesture", out var a) && a.Gesture is null, "앱 등록의 무효 단축키가 남음");
        Check("app.gesture.diag", ctx.Diagnostics.Entries.Any(d => d.Id == UiDiagnosticIds.CommandGestureInvalid && d.Message.Contains("app.badGesture", StringComparison.Ordinal)), "XKUI0305 없음");
        Check("app.icon.diag", ctx.Diagnostics.Entries.Any(d => d.Id == UiDiagnosticIds.CommandIconMissing && d.Message.Contains("app.badGesture", StringComparison.Ordinal)), "XKUI0304 없음");
    }

    private static void CheckLocalization()
    {
        var dict = LoadExpected(Path.Combine(AppContext.BaseDirectory, "Dict"));
        var loc = XkxkUi.Current.Localization;
        var expectedLangs = dict.Keys.OrderBy(k => k == "ko" ? 0 : 1).ThenBy(k => k, StringComparer.Ordinal)
            .Select(k => k + "=" + dict[k].GetValueOrDefault("lang.self", k)).ToList();
        var gotLangs = loc.Languages.Select(l => l.Code + "=" + l.Name).ToList();
        Check("loc.languages", expectedLangs.SequenceEqual(gotLangs), string.Join(",", gotLangs) + " vs " + string.Join(",", expectedLangs));
        Check("loc.start.ko", loc.Language == "ko", "기동 언어 " + loc.Language);

        var ko = dict["ko"];
        var en = dict.GetValueOrDefault("en") ?? new Dictionary<string, string>();
        Compare("loc.ko", loc, ko, ko);
        loc.Language = "en";
        Check("loc.set.en", loc.Language == "en", "언어 " + loc.Language);
        Compare("loc.en", loc, ko, en);
        Check("loc.none", loc.Get("no.such.key.utodo0101") == "" && !loc.HasKey("no.such.key.utodo0101"), "없는 키가 빈 문자열이 아님");
        loc.Language = "xx";
        Check("loc.unknown.fallback", loc.Language == "ko", "모르는 언어 코드가 ko 로 바뀌지 않음: " + loc.Language);
    }

    /// <summary>기본 언어(ko) 키 전부에서 현재 언어 값 = 그 언어 값, 없으면 ko 값(대체)인지 본다.</summary>
    private static void Compare(string name, IUiLocalizer loc, Dictionary<string, string> ko, Dictionary<string, string> cur)
    {
        var bad = 0;
        string? first = null;
        foreach (var (key, koValue) in ko)
        {
            var expected = cur.TryGetValue(key, out var v) ? v : koValue;
            var got = loc.Get(key);
            if (got != expected)
            {
                bad++;
                first ??= $"{key}: {got} vs {expected}";
            }
        }

        Check(name, bad == 0 && ko.Count > 0, $"불일치 {bad}/{ko.Count} 첫 사례 {first}");
    }

    /// <summary>원본 JSON(영역.언어.json)에서 언어별 사전을 만든다. 같은 키는 먼저 읽은 값(파일 이름 순서가 아닐 수 있어 중복이 있으면 실패로 센다).</summary>
    private static Dictionary<string, Dictionary<string, string>> LoadExpected(string dir)
    {
        var result = new Dictionary<string, Dictionary<string, string>>(StringComparer.Ordinal);
        foreach (var file in Directory.GetFiles(dir, "*.json").OrderBy(f => f, StringComparer.Ordinal))
        {
            var parts = Path.GetFileName(file).Split('.');
            var lang = parts[^2].ToLowerInvariant();
            var target = result.TryGetValue(lang, out var t) ? t : result[lang] = new Dictionary<string, string>(StringComparer.Ordinal);
            using var doc = JsonDocument.Parse(File.ReadAllText(file), new JsonDocumentOptions { CommentHandling = JsonCommentHandling.Skip, AllowTrailingCommas = true });
            foreach (var p in doc.RootElement.EnumerateObject())
            {
                if (p.Value.ValueKind == JsonValueKind.String && !target.TryAdd(p.Name, p.Value.GetString() ?? ""))
                {
                    Check("loc.expected.dup." + lang + "." + p.Name, false, "원본 사전 중복 키 — 기대값을 정할 수 없음");
                }
            }
        }

        Check("loc.expected.ko", result.ContainsKey("ko"), "원본 ko 사전 없음");
        return result;
    }

    private static void Check(string name, bool ok, string detail)
    {
        _checks++;
        if (!ok)
        {
            Failures.Add($"{name}: {detail}");
        }
    }
}
