// 별별UI MCP 도구(xkxkui-mcp) 진입점 — stdio MCP 서버를 띄우거나 --self-test 로 도구 6종을 점검한다(부록 a21 §6)
using System;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using ModelContextProtocol.Protocol;
using xkxk.frameworks.ui.mcp.Data;

namespace xkxk.frameworks.ui.mcp;

internal static class Program
{
    /// <summary>
    /// 인자 없음: stdio MCP 서버. stdout 에는 MCP 메시지만 나가고 로그는 전부 stderr 로 간다(a21 §6.1 출력 규칙).
    /// <c>--self-test</c>: 자기 자신을 stdio 서버로 띄워 initialize·tools/list·도구 6종을 호출해 본다(rc 0 통과, 1 실패).
    /// <c>--version</c>: 판을 stderr 에 적고 끝낸다(stdout 오염 금지).
    /// </summary>
    public static async Task<int> Main(string[] args)
    {
        // Windows 콘솔 기본 코드 페이지로 stderr 한글이 깨지지 않게 UTF-8(BOM 없음)로 맞춘다. MCP stdout 은 SDK 가 스트림으로 직접 쓴다
        Console.OutputEncoding = new UTF8Encoding(false);
        if (args.Contains("--self-test", StringComparer.Ordinal))
        {
            return await SelfTest.RunAsync().ConfigureAwait(false);
        }
        if (args.Contains("--version", StringComparer.Ordinal))
        {
            Console.Error.WriteLine("xkxkui-mcp " + EmbeddedDocs.PackageVersion);
            return 0;
        }

        // 기본값 없는 빈 빌더: 현재 폴더의 appsettings·환경 설정을 읽지 않는다(소비 제품 폴더에서 실행되므로)
        var builder = Host.CreateEmptyApplicationBuilder(new HostApplicationBuilderSettings { Args = args });
        builder.Logging.AddConsole(o => o.LogToStandardErrorThreshold = LogLevel.Trace);
        builder.Logging.SetMinimumLevel(LogLevel.Warning);
        builder.Services
            .AddMcpServer(o =>
            {
                o.ServerInfo = new Implementation { Name = "xkxkui-mcp", Version = EmbeddedDocs.PackageVersion };
                o.ServerInstructions =
                    "별별UI(xkxk.frameworks.ui) 도구다. 사용법은 search_docs, 정확한 공개 API 이름·서명은 get_api, " +
                    "빌드 진단은 explain_diagnostic, 매니페스트(*.xkxkui.json)는 validate_manifest, 새 앱은 new_project_guide, " +
                    "판·호환 규칙은 get_version_info 로 확인한다.";
            })
            .WithStdioServerTransport()
            .WithToolsFromAssembly(typeof(Program).Assembly);

        await builder.Build().RunAsync().ConfigureAwait(false);
        return 0;
    }
}
