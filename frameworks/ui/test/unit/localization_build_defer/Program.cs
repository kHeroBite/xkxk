// 문구 레지스트리 Build 구간 보류(D-102) 자기시험 — 플랫폼 유무·UseXkxkUi 유무 3사례를 자식 프로세스로 돌려 예전과 같은 결과인지 본다
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using Avalonia;
using Avalonia.Headless;
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.test.unit.localization_build_defer;

/// <summary>헤드리스 플랫폼용 빈 앱.</summary>
internal sealed class TestApp : Application
{
}

/// <summary>Build 중 avares:// 사전 1개를 등록하는 시험 모듈.</summary>
internal sealed class DeferModule : UiModule
{
    public const string Pattern = "avares://LocalizationBuildDeferCheck/Loc/ldc.{lang}.json";

    public override string Id => "ldc.module";

    public override void Configure(IUiModuleContext context) => context.Localization.AddJson(Pattern);
}

/// <summary>
/// 사용: dotnet run -c Release -- [--out bin/result/localization_build_defer.json]
/// 사례(각각 자식 프로세스 — 문구·로케이터 상태가 프로세스 전역이라):
///   no-platform        플랫폼 없이 Build → 사전 미적재(예전과 같음), XKUI0703 없음, Build 중 IAssetLoader 예외 0
///   platform-first     UseXkxkUi 없이 헤드리스 플랫폼을 먼저 띄운 뒤 Build → Build 직후 바로 적재(예전과 같음, D-102 보완 대상)
///   use-xkxkui         Build(플랫폼 없음) → UseXkxkUi 로 헤드리스 Setup → 플랫폼 준비 콜백이 적재, Build 중 IAssetLoader 예외 0
/// rc 0 = 3사례 PASS, 1 = 그 밖. 결과 파일은 고정 경로에 덮어쓴다.
/// </summary>
internal static class Program
{
    private const string CaseArg = "--case";
    private static readonly string[] Cases = ["no-platform", "platform-first", "use-xkxkui"];

    private static int Main(string[] args)
    {
        Console.OutputEncoding = Encoding.UTF8;
        if (args.Length == 2 && args[0] == CaseArg)
        {
            return RunCase(args[1]);
        }

        var outPath = Path.GetFullPath(args.Length >= 2 && args[0] == "--out" ? args[1] : Path.Combine("bin", "result", "localization_build_defer.json"));
        Directory.CreateDirectory(Path.GetDirectoryName(outPath)!);
        var rows = new List<Dictionary<string, object>>();
        var failed = 0;
        foreach (var name in Cases)
        {
            var (rc, output) = RunChild(name);
            var pass = rc == 0;
            failed += pass ? 0 : 1;
            rows.Add(new Dictionary<string, object> { ["case"] = name, ["pass"] = pass, ["rc"] = rc, ["output"] = output.Trim() });
            Console.WriteLine($"{(pass ? "PASS" : "FAIL")} {name}{(pass ? "" : " — " + output.Trim())}");
        }

        File.WriteAllText(outPath, JsonSerializer.Serialize(new Dictionary<string, object> { ["failed"] = failed, ["cases"] = rows }, new JsonSerializerOptions { WriteIndented = true }));
        Console.WriteLine($"결과 {Cases.Length - failed}/{Cases.Length} PASS → {outPath}");
        return failed == 0 ? 0 : 1;
    }

    private static (int Rc, string Output) RunChild(string name)
    {
        var self = Environment.ProcessPath ?? throw new InvalidOperationException("Environment.ProcessPath 가 없다");
        var psi = new ProcessStartInfo(self) { RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false };
        if (Path.GetFileNameWithoutExtension(self).Equals("dotnet", StringComparison.OrdinalIgnoreCase))
        {
            psi.ArgumentList.Add(typeof(Program).Assembly.Location); // dotnet 호스트로 돌 때는 dll 을 넘긴다
        }

        psi.ArgumentList.Add(CaseArg);
        psi.ArgumentList.Add(name);
        using var p = Process.Start(psi) ?? throw new InvalidOperationException("자식 프로세스 시작 실패");
        var stdout = p.StandardOutput.ReadToEndAsync();
        var stderr = p.StandardError.ReadToEndAsync();
        if (!p.WaitForExit(60_000))
        {
            p.Kill(true);
            return (124, "시간 초과(60초)");
        }

        return (p.ExitCode, stdout.Result + stderr.Result);
    }

    private static int RunCase(string name)
    {
        try
        {
            var problems = name switch
            {
                "no-platform" => NoPlatform(),
                "platform-first" => PlatformFirst(),
                "use-xkxkui" => UseXkxkUiPath(),
                _ => [$"알 수 없는 사례 {name}"],
            };
            Console.WriteLine(problems.Count == 0 ? "ok" : string.Join("; ", problems));
            return problems.Count == 0 ? 0 : 1;
        }
        catch (Exception ex)
        {
            Console.WriteLine($"예외 {ex.GetType().Name}: {ex.Message}");
            return 1;
        }
    }

    private static List<string> NoPlatform()
    {
        var (app, loaderExceptions) = BuildCounting();
        var problems = Common(app, loaderExceptions);
        Expect(problems, !XkxkUi.Current.Localization.HasKey("ldc.hello"), "플랫폼 없이 사전이 적재됨(예전에는 보류)");
        return problems;
    }

    private static List<string> PlatformFirst()
    {
        StartHeadless(null);
        var (app, _) = BuildCounting();
        var problems = new List<string>();
        Expect(problems, app.ModuleIds.Contains("ldc.module"), "모듈이 구성되지 않음");
        Expect(problems, XkxkUi.Current.Localization.HasKey("ldc.hello"), "UseXkxkUi 없이 플랫폼이 먼저 떴는데 Build 직후 사전이 적재되지 않음(예전에는 바로 적재)");
        Expect(problems, !HasUnreadable(app), "XKUI0703 이 남음");
        return problems;
    }

    private static List<string> UseXkxkUiPath()
    {
        var (app, loaderExceptions) = BuildCounting();
        var problems = Common(app, loaderExceptions);
        Expect(problems, !XkxkUi.Current.Localization.HasKey("ldc.hello"), "Build 직후(플랫폼 준비 전) 사전이 이미 적재됨");
        StartHeadless(app);
        Expect(problems, XkxkUi.Current.Localization.HasKey("ldc.hello"), "UseXkxkUi 플랫폼 준비 콜백 뒤에도 사전이 적재되지 않음");
        Expect(problems, !HasUnreadable(app), "플랫폼 준비 뒤 XKUI0703 이 남음");
        return problems;
    }

    /// <summary>Build 중 'IAssetLoader' 를 찾지 못한 첫 기회 예외 수를 센다(D-102: 0 이어야 함).</summary>
    private static (XkxkUiApplication App, int LoaderExceptions) BuildCounting()
    {
        var count = 0;
        void OnFirstChance(object? s, System.Runtime.ExceptionServices.FirstChanceExceptionEventArgs e)
        {
            if (e.Exception.Message.Contains("IAssetLoader", StringComparison.Ordinal))
            {
                count++;
            }
        }

        AppDomain.CurrentDomain.FirstChanceException += OnFirstChance;
        try
        {
            return (XkxkUi.CreateBuilder().AddModule<DeferModule>().Build(), count);
        }
        finally
        {
            AppDomain.CurrentDomain.FirstChanceException -= OnFirstChance;
        }
    }

    private static List<string> Common(XkxkUiApplication app, int loaderExceptions)
    {
        var problems = new List<string>();
        Expect(problems, app.ModuleIds.Contains("ldc.module"), "모듈이 구성되지 않음");
        Expect(problems, loaderExceptions == 0, $"Build 중 IAssetLoader 예외 {loaderExceptions}건(0 이어야 함)");
        Expect(problems, !HasUnreadable(app), "Build 중 XKUI0703 이 남음(보류여야 함)");
        return problems;
    }

    private static bool HasUnreadable(XkxkUiApplication app) =>
        app.Diagnostics.Entries.Concat(XkxkUi.Current.Diagnostics.Entries)
            .Any(d => d.Id == UiDiagnosticIds.LocalizationSourceUnreadable && d.Message.Contains("ldc.", StringComparison.Ordinal));

    private static void StartHeadless(XkxkUiApplication? app)
    {
        var builder = AppBuilder.Configure<TestApp>().UseHeadless(new AvaloniaHeadlessPlatformOptions());
        (app is null ? builder : builder.UseXkxkUi(app)).SetupWithoutStarting();
    }

    private static void Expect(List<string> problems, bool condition, string message)
    {
        if (!condition)
        {
            problems.Add(message);
        }
    }
}
