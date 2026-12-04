// xkxkui-mcp --self-test — 자기 자신을 stdio MCP 서버로 띄워 initialize·tools/list·도구 6종 대표 호출을 판정한다(부록 a21 §6.4)
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;

namespace xkxk.frameworks.ui.mcp;

/// <summary>
/// 판정 결과는 stderr 에 줄마다 <c>PASS|FAIL 이름 근거</c> 로 쓴다. 전부 통과하면 rc 0, 하나라도 실패하면 rc 1.
/// 서버는 자식 프로세스로 띄워 실제 stdio(줄 단위 JSON-RPC)로만 대화한다.
/// </summary>
internal static class SelfTest
{
    private static readonly string[] s_expectedTools =
    {
        "search_docs", "get_api", "explain_diagnostic", "validate_manifest", "new_project_guide", "get_version_info",
    };

    // 올바른 매니페스트 최소 견본(템플릿 견본과 같은 꼴)과 오류 견본
    private const string ValidManifest =
        "{\"schema\":\"xkxkui-manifest/1\",\"commands\":[{\"id\":\"selftest.hello\",\"titleKey\":\"selftest.hello.title\",\"execute\":\"@AppModule.SayHello\"}]," +
        "\"menus\":[{\"id\":\"selftest.menu\",\"kind\":\"submenu\",\"titleKey\":\"selftest.menu.title\"},{\"id\":\"selftest.menu.hello\",\"parent\":\"selftest.menu\",\"kind\":\"command\",\"titleKey\":\"selftest.hello.title\",\"commandId\":\"selftest.hello\"}]}";
    private const string BrokenJson = "{\"schema\":\"xkxkui-manifest/1\",\"commands\":[";
    private const string MissingCommand =
        "{\"schema\":\"xkxkui-manifest/1\",\"menus\":[{\"id\":\"selftest.menu.x\",\"kind\":\"command\",\"titleKey\":\"selftest.x\",\"commandId\":\"selftest.none\"}]}";

    // 4번째 줄에 commandId 키가 있는 여러 줄 견본(위치 계산 확인용)
    private const string MissingCommandLines =
        "{\n  \"schema\": \"xkxkui-manifest/1\",\n  \"menus\": [\n    { \"id\": \"selftest.m\", \"kind\": \"command\", \"titleKey\": \"selftest.t\", \"commandId\": \"selftest.none\" }\n  ]\n}";

    private static int s_failed;
    private static int s_passed;

    public static async Task<int> RunAsync()
    {
        using var process = StartServer();
        if (process is null)
        {
            Report(false, "spawn", "서버 프로세스를 띄우지 못했다");
            return 1;
        }
        _ = Task.Run(() => DrainStderr(process));
        var rpc = new Rpc(process);
        try
        {
            var init = await rpc.CallAsync("initialize", new JsonObject
            {
                ["protocolVersion"] = "2025-06-18",
                ["capabilities"] = new JsonObject(),
                ["clientInfo"] = new JsonObject { ["name"] = "xkxkui-mcp-selftest", ["version"] = "1" },
            }).ConfigureAwait(false);
            var serverName = init?["result"]?["serverInfo"]?["name"]?.GetValue<string>();
            Report(serverName == "xkxkui-mcp", "initialize", "serverInfo.name=" + serverName);
            await rpc.NotifyAsync("notifications/initialized").ConfigureAwait(false);

            var list = await rpc.CallAsync("tools/list", new JsonObject()).ConfigureAwait(false);
            var names = (list?["result"]?["tools"] as JsonArray)?.Select(t => t?["name"]?.GetValue<string>() ?? string.Empty).ToList()
                        ?? new List<string>();
            var missing = s_expectedTools.Except(names).ToList();
            Report(missing.Count == 0 && names.Count == s_expectedTools.Length, "tools/list",
                "tools=" + string.Join(",", names) + (missing.Count > 0 ? " missing=" + string.Join(",", missing) : string.Empty));

            await CheckAsync(rpc, "search_docs", new JsonObject { ["query"] = "매니페스트", ["limit"] = 3 },
                r => r is JsonArray a && a.Count > 0 && a[0]?["doc"] is not null, "결과 1건 이상");
            await CheckAsync(rpc, "get_api", new JsonObject { ["name"] = "IUiCommandRegistry" },
                r => r?["found"]?.GetValue<bool>() == true && r?["shipped"]?.GetValue<bool>() == true, "found·shipped");
            await CheckAsync(rpc, "explain_diagnostic", new JsonObject { ["code"] = "XKUIGEN006" },
                r => r?["found"]?.GetValue<bool>() == true && r?["severity"]?.GetValue<string>() == "Error", "found·Error");
            await CheckAsync(rpc, "validate_manifest", new JsonObject { ["json"] = ValidManifest },
                r => r?["ok"]?.GetValue<bool>() == true && (r?["diagnostics"] as JsonArray)?.Count == 0, "정상 견본 진단 0");
            await CheckAsync(rpc, "validate_manifest", new JsonObject { ["json"] = BrokenJson },
                r => HasCode(r, "XKUIGEN001"), "JSON 문법 오류 → XKUIGEN001");
            await CheckAsync(rpc, "validate_manifest", new JsonObject { ["json"] = MissingCommand },
                r => HasCode(r, "XKUIGEN006"), "없는 commandId → XKUIGEN006");
            await CheckAsync(rpc, "new_project_guide", new JsonObject { ["host"] = "desktop", ["name"] = "Acme.Demo" },
                r => r?["template_available"]?.GetValue<bool>() == true && (r?["commands"] as JsonArray)?.Count > 0, "desktop 명령");
            await CheckAsync(rpc, "new_project_guide", new JsonObject { ["host"] = "desktop", ["name"] = "Acme.Feed" },
                FeedGuideOk, "사내 피드 안내(B24-2 실측: 사내 소스에만 allowInsecureConnections·new install --force·주소 자리표시·내부망·자격증명 키)");
            // 블라인드 소비 시험 회귀(M-1~M-3): 한국어 질의 순위, 소비자가 먼저 만나는 진단, 매니페스트 오류 위치
            await CheckAsync(rpc, "search_docs", new JsonObject { ["query"] = "화면 추가", ["limit"] = 3 },
                r => TopHas(r, "04_확장_창.md", "등록") || TopHas(r, "03_AI_활용안내.md", "창 등록"), "\"화면 추가\" 상위 3 에 창 등록 절");
            await CheckAsync(rpc, "search_docs", new JsonObject { ["query"] = "창 열기", ["limit"] = 3 },
                r => TopHas(r, "04_확장_창.md", "열기") || TopHas(r, "03_AI_활용안내.md", "열기"), "\"창 열기\" 상위 3 에 창 열기 절");
            await CheckAsync(rpc, "explain_diagnostic", new JsonObject { ["code"] = "NU1302" },
                r => r?["found"]?.GetValue<bool>() == true && r?["fix"]?.GetValue<string>()?.Contains("allowInsecureConnections", StringComparison.Ordinal) == true, "NU1302 → allowInsecureConnections 안내");
            await CheckAsync(rpc, "explain_diagnostic", new JsonObject { ["code"] = "CS0103" },
                r => r?["found"]?.GetValue<bool>() == true, "CS0103 found");
            await CheckAsync(rpc, "explain_diagnostic", new JsonObject { ["code"] = "XKUIGEN006" },
                r => r?["fix"]?.GetValue<string>()?.Contains("항목을 더하거나", StringComparison.Ordinal) == true, "XKUIGEN006 fix = 문서 08 표 해법");
            await CheckAsync(rpc, "validate_manifest", new JsonObject { ["json"] = MissingCommandLines },
                r => (r?["diagnostics"] as JsonArray)?.Any(d => d?["id"]?.GetValue<string>() == "XKUIGEN006" && d?["line"]?.GetValue<int>() == 4
                     && d?["path"]?.GetValue<string>() == "menus[0].commandId") == true, "XKUIGEN006 위치 = commandId 키 줄(4)·경로");
            await CheckAsync(rpc, "get_version_info", new JsonObject(),
                r => !string.IsNullOrEmpty(r?["version"]?.GetValue<string>()) && (r?["packages"] as JsonArray)?.Count > 0, "version·packages");
        }
        catch (Exception ex) when (ex is IOException or TimeoutException or JsonException or InvalidOperationException)
        {
            Report(false, "rpc", ex.GetType().Name + ": " + ex.Message);
        }
        finally
        {
            try
            {
                process.StandardInput.Close();
                if (!process.WaitForExit(5000))
                {
                    process.Kill(entireProcessTree: true);
                }
            }
            catch (InvalidOperationException)
            {
            }
        }
        Console.Error.WriteLine($"SELFTEST passed={s_passed} failed={s_failed}");
        return s_failed == 0 && s_passed > 0 ? 0 : 1;
    }

    /// <summary>
    /// 피드 안내 문구 판정(B24-2 HTTP 실측). 허용 속성은 nuget.config 에서 사내 소스 줄 하나에만 있고, 템플릿 설치는 --force,
    /// 주소는 자리표시, 내부망 한정 안내, 읽기 자격증명은 키 이름만 있어야 한다. TODO 가 남아 있으면 실패다.
    /// </summary>
    private static bool FeedGuideOk(JsonNode? r)
    {
        var config = r?["nuget_config"]?.GetValue<string>() ?? string.Empty;
        var insecureLines = config.Split('\n').Where(l => l.Contains("allowInsecureConnections=\"true\"", StringComparison.Ordinal)).ToList();
        var feed = r?["feed"];
        var notes = string.Join("\n", (feed?["notes"] as JsonArray)?.Select(n => n?.GetValue<string>()) ?? Array.Empty<string>());
        var keys = string.Join("\n", (feed?["credential_keys"] as JsonArray)?.Select(n => n?.GetValue<string>()) ?? Array.Empty<string>());
        var commands = (r?["commands"] as JsonArray)?.Select(c => c?.GetValue<string>() ?? string.Empty).ToList() ?? new List<string>();
        return insecureLines.Count == 1 && insecureLines[0].Contains("key=\"xkxk-feed\"", StringComparison.Ordinal)
               && insecureLines[0].Contains("<XKXK_FEED_URL>", StringComparison.Ordinal)
               && feed?["allow_insecure_connections"]?.GetValue<bool>() == true
               && feed?["template_install"]?.GetValue<string>()?.EndsWith(" --force", StringComparison.Ordinal) == true
               && commands.Any(c => c.StartsWith("dotnet new install xkxk.frameworks.ui.templates@", StringComparison.Ordinal) && c.EndsWith(" --force", StringComparison.Ordinal))
               && !commands.Any(c => c.Contains("::", StringComparison.Ordinal))
               && notes.Contains("내부망", StringComparison.Ordinal)
               && keys.Contains("Username", StringComparison.Ordinal) && keys.Contains("XKXK_FEED_READ_TOKEN", StringComparison.Ordinal)
               && config.Contains("%XKXK_FEED_READ_TOKEN%", StringComparison.Ordinal)
               && !(feed?.ToJsonString() ?? string.Empty).Contains("TODO", StringComparison.Ordinal);
    }

    /// <summary>검색 결과 앞 3건 안에 문서·제목 낱말이 맞는 절이 있는지(예정 절 제외).</summary>
    private static bool TopHas(JsonNode? r, string doc, string headingWord) =>
        (r as JsonArray)?.Take(3).Any(h => h?["doc"]?.GetValue<string>() == doc
            && h?["heading"]?.GetValue<string>() is { } head && head.Contains(headingWord, StringComparison.Ordinal) && !head.Contains("예정", StringComparison.Ordinal)) == true;

    private static bool HasCode(JsonNode? result, string code) =>
        result?["ok"]?.GetValue<bool>() == false
        && (result?["diagnostics"] as JsonArray)?.Any(d => d?["id"]?.GetValue<string>() == code) == true;

    /// <summary>tools/call 한 건을 부르고 텍스트 결과(JSON)를 판정한다.</summary>
    private static async Task CheckAsync(Rpc rpc, string tool, JsonObject arguments, Func<JsonNode?, bool> judge, string expectation)
    {
        var response = await rpc.CallAsync("tools/call", new JsonObject { ["name"] = tool, ["arguments"] = arguments }).ConfigureAwait(false);
        var result = response?["result"];
        var isError = result?["isError"]?.GetValue<bool>() == true;
        var text = (result?["content"] as JsonArray)?.FirstOrDefault(c => c?["type"]?.GetValue<string>() == "text")?["text"]?.GetValue<string>();
        JsonNode? parsed = null;
        if (text is not null)
        {
            try
            {
                parsed = JsonNode.Parse(text);
            }
            catch (JsonException)
            {
            }
        }
        var ok = !isError && parsed is not null && judge(parsed);
        var detail = text is null ? (response?["error"]?.ToJsonString() ?? "결과 없음") : text;
        Report(ok, tool, expectation + (ok ? string.Empty : " | " + (detail.Length > 300 ? detail.Substring(0, 300) : detail)));
    }

    private static void Report(bool ok, string name, string detail)
    {
        if (ok)
        {
            s_passed++;
        }
        else
        {
            s_failed++;
        }
        Console.Error.WriteLine((ok ? "PASS " : "FAIL ") + name + " " + detail);
    }

    /// <summary>같은 실행 파일을 인자 없이 띄운다. dotnet 호스트로 실행 중이면 어셈블리 경로를 인자로 넘긴다.</summary>
    private static Process? StartServer()
    {
        var self = Environment.ProcessPath;
        if (string.IsNullOrEmpty(self))
        {
            return null;
        }
        var info = new ProcessStartInfo(self)
        {
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
            CreateNoWindow = true,
            StandardOutputEncoding = new UTF8Encoding(false),
            StandardErrorEncoding = new UTF8Encoding(false),
            StandardInputEncoding = new UTF8Encoding(false),
        };
        var hostName = Path.GetFileNameWithoutExtension(self);
        if (string.Equals(hostName, "dotnet", StringComparison.OrdinalIgnoreCase))
        {
            info.ArgumentList.Add(typeof(SelfTest).Assembly.Location);
        }
        return Process.Start(info);
    }

    private static async Task DrainStderr(Process process)
    {
        try
        {
            string? line;
            while ((line = await process.StandardError.ReadLineAsync().ConfigureAwait(false)) is not null)
            {
                Console.Error.WriteLine("  [server] " + line);
            }
        }
        catch (Exception ex) when (ex is IOException or ObjectDisposedException or InvalidOperationException)
        {
        }
    }

    /// <summary>줄 단위 JSON-RPC 2.0 클라이언트(요청 id 로 응답을 고른다, 알림·서버 요청 줄은 건너뛴다).</summary>
    private sealed class Rpc
    {
        private readonly Process _process;
        private int _nextId;

        public Rpc(Process process) => _process = process;

        public async Task NotifyAsync(string method)
        {
            var message = new JsonObject { ["jsonrpc"] = "2.0", ["method"] = method };
            await _process.StandardInput.WriteLineAsync(message.ToJsonString()).ConfigureAwait(false);
            await _process.StandardInput.FlushAsync().ConfigureAwait(false);
        }

        public async Task<JsonNode?> CallAsync(string method, JsonObject parameters)
        {
            var id = Interlocked.Increment(ref _nextId);
            var message = new JsonObject { ["jsonrpc"] = "2.0", ["id"] = id, ["method"] = method, ["params"] = parameters };
            await _process.StandardInput.WriteLineAsync(message.ToJsonString()).ConfigureAwait(false);
            await _process.StandardInput.FlushAsync().ConfigureAwait(false);

            using var cts = new CancellationTokenSource(TimeSpan.FromSeconds(60));
            while (true)
            {
                var line = await _process.StandardOutput.ReadLineAsync(cts.Token).ConfigureAwait(false)
                           ?? throw new IOException("서버 stdout 이 닫혔다(" + method + ")");
                if (line.Trim().Length == 0)
                {
                    continue;
                }
                // stdout 에 MCP 메시지 말고 다른 글이 섞이면 JSON 파싱이 실패한다 — 출력 규칙 위반으로 실패시킨다
                var node = JsonNode.Parse(line);
                if (node?["id"] is JsonValue value && value.TryGetValue<int>(out var got) && got == id && node["method"] is null)
                {
                    return node;
                }
            }
        }
    }
}
