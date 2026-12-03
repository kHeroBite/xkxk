// 셸 기동 비용 개선(UTODO-0101 S2·S3) 동등 자기시험 — 기본 명령 58개 단축키·아이콘 유효성, 모듈·앱 등록 검사 유지, 문구 사전 언어 목록·대체 조회를 셸 공개 형식으로 본다
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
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

/// <summary>모든 호출에 null 을 돌려주는 가짜 구현(DispatchProxy). 로케이터 판정 시험의 가짜 자산 로더·다른 형식 로케이터로 쓴다.</summary>
internal class NullProxy : DispatchProxy
{
    protected override object? Invoke(MethodInfo? targetMethod, object?[]? args) => null;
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
///   probe.*            자산 로더 판정(D-170 UnsafeAccessor 경로)이 폴백 리플렉션 경로(D-170 이전 판정)와 같은지 — 로더 없음(Application.Current 없음)=true,
///                      Current 가 다른 형식 로케이터=null, 로더 바인딩=false, 강제 폴백도 같은 값, 이 런타임에서 접근자가 해석됐는지.
///                      예외: 이 사례만 셸 internal 판정 함수를 NonPublic 리플렉션으로 부른다(공개 표면이 없는 내부 판정의 동등성 확인 — 공개 API 추가 0 유지).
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
        CheckLoaderProbe();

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

    /// <summary>자산 로더 판정 동등성(D-170) — 새 경로(AssetLoaderMissing)와 폴백 리플렉션 경로를 세 로케이터 상태에서 비교한다. 이 시험은 플랫폼을 띄우지 않는다.</summary>
    private static void CheckLoaderProbe()
    {
        var reg = typeof(XkxkUi).Assembly.GetType("xkxk.frameworks.ui.shell.Framework.UiLocalizationRegistry");
        var probe = reg?.GetMethod("AssetLoaderMissing", BindingFlags.NonPublic | BindingFlags.Static, Type.EmptyTypes);
        var byReflection = reg?.GetMethod("AssetLoaderMissingByReflection", BindingFlags.NonPublic | BindingFlags.Static);
        var unavailable = reg?.GetField("_accessorUnavailable", BindingFlags.NonPublic | BindingFlags.Static);
        var locatorType = Type.GetType("Avalonia.AvaloniaLocator, Avalonia.Base");
        var loaderType = Type.GetType("Avalonia.Platform.IAssetLoader, Avalonia.Base");
        var resolverType = Type.GetType("Avalonia.IAvaloniaDependencyResolver, Avalonia.Base");
        var currentProp = locatorType?.GetProperty("Current", BindingFlags.Public | BindingFlags.Static);
        if (probe is null || byReflection is null || unavailable is null || locatorType is null || loaderType is null || resolverType is null || currentProp is null)
        {
            Check("probe.setup", false, "판정 함수·로케이터 형식을 찾지 못함");
            return;
        }

        MethodInfo p = probe, f = byReflection;
        FieldInfo u = unavailable;
        bool? Probe() => (bool?)p.Invoke(null, null);
        bool? Fallback() => (bool?)f.Invoke(null, [false]);
        string Show(bool? v) => v?.ToString() ?? "null";
        var accessorFailed = false;
        void Same(string name, bool? expected)
        {
            var got = Probe();
            var old = Fallback();
            var saved = u.GetValue(null);
            accessorFailed |= saved is true;
            Check(name, got == expected && old == expected, $"새 경로 {Show(got)}, 폴백 {Show(old)}, 기대 {Show(expected)}");
            u.SetValue(null, true); // 강제 폴백 분기(접근자 해석 실패 뒤 경로)도 같은 값인지
            var forced = Probe();
            u.SetValue(null, saved);
            Check(name + ".forced", forced == expected, $"강제 폴백 {Show(forced)}, 기대 {Show(expected)}");
        }

        var app = Type.GetType("Avalonia.Application, Avalonia.Controls")?.GetProperty("Current", BindingFlags.Public | BindingFlags.Static)?.GetValue(null);
        Check("probe.no_app", app is null, "Application.Current 가 있음 — 로더 없음 사례 전제 깨짐");
        Same("probe.none", true);

        var original = currentProp.GetValue(null);
        currentProp.SetValue(null, DispatchProxy.Create(resolverType, typeof(NullProxy)));
        try
        {
            Same("probe.foreign", null); // AvaloniaLocator 가 아닌 로케이터 — 옛 경로는 Invoke 형식 불일치로 null
        }
        finally
        {
            currentProp.SetValue(null, original);
        }

        var mutable = locatorType.GetProperty("CurrentMutable", BindingFlags.Public | BindingFlags.Static)?.GetValue(null);
        var helper = locatorType.GetMethod("Bind", BindingFlags.Public | BindingFlags.Instance)?.MakeGenericMethod(loaderType).Invoke(mutable, null);
        var toConstant = helper?.GetType().GetMethod("ToConstant", BindingFlags.Public | BindingFlags.Instance);
        if (toConstant is null)
        {
            Check("probe.loader.setup", false, "로더 바인딩 API 를 찾지 못함");
        }
        else
        {
            (toConstant.IsGenericMethodDefinition ? toConstant.MakeGenericMethod(loaderType) : toConstant)
                .Invoke(helper, [DispatchProxy.Create(loaderType, typeof(NullProxy))]);
            Same("probe.loader", false);
        }

        Check("probe.accessor.used", !accessorFailed && u.GetValue(null) is false, "이 런타임에서 UnsafeAccessor 가 해석되지 않아 폴백만 씀");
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
