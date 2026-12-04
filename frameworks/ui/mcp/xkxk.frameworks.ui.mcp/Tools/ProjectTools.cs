// MCP 도구 new_project_guide·get_version_info — 새 프로젝트 시작 명령·패키지 판과 판 호환 규칙을 돌려준다(부록 a21 §6.4)
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Linq;
using System.Text.RegularExpressions;
using ModelContextProtocol.Server;
using xkxk.frameworks.ui.mcp.Data;

namespace xkxk.frameworks.ui.mcp.Tools;

/// <summary>패키지 한 건(판은 별별UI 판과 같거나 외부 패키지 고정 판).</summary>
internal sealed record PackageInfo(string Id, string Version, string Role);

/// <summary>get_version_info 결과.</summary>
internal sealed record VersionInfo(string Version, IReadOnlyList<PackageInfo> Packages, IReadOnlyList<string> CompatRules, string McpSdk, int EmbeddedDocs);

/// <summary>new_project_guide 결과. 피드 설정 칸(<see cref="Feed"/>)은 B24-2 HTTP 실측(2026-12-04)으로 채웠다.</summary>
internal sealed record ProjectGuide(
    string Host,
    string Name,
    string TargetFramework,
    bool TemplateAvailable,
    IReadOnlyList<string> Commands,
    IReadOnlyList<PackageInfo> PackageReferences,
    string NugetConfig,
    FeedNote Feed,
    IReadOnlyList<string> Notes,
    IReadOnlyList<string> Docs,
    string? Error);

/// <summary>사내 피드 안내 자리.</summary>
internal sealed record FeedNote(
    string Status,
    string SourceName,
    string UrlPlaceholder,
    bool AllowInsecureConnections,
    IReadOnlyList<string> InsecureRequiredFor,
    string TemplateInstall,
    IReadOnlyList<string> CredentialKeys,
    IReadOnlyList<string> Notes);

[McpServerToolType]
public static class ProjectTools
{
    /// <summary>MCP C# SDK 판(csproj PackageReference 와 같게 둔다).</summary>
    internal const string McpSdk = "ModelContextProtocol 2.4.0";

    private const string AvaloniaVersion = "12.1.4";
    private const string AvaloniaBrowserVersion = "12.1.4-pd.1";
    private static readonly Regex s_name = new(@"^[A-Za-z_][A-Za-z0-9_.]{0,63}$", RegexOptions.CultureInvariant);

    /// <summary>새 프로젝트 안내 도구.</summary>
    [McpServerTool(Name = "new_project_guide", ReadOnly = true, Idempotent = true, OpenWorld = false)]
    [Description("별별UI 로 새 앱 프로젝트를 시작하는 방법을 돌려준다. host 는 desktop·browser·android 중 하나다. 결과는 {host, name, target_framework, template_available, commands[], package_references[], nuget_config, feed, notes[], docs[], error} JSON 이다.")]
    public static string NewProjectGuide(
        [Description("실행 호스트: desktop(기본) · browser · android")] string host = "desktop",
        [Description("프로젝트 이름(영문 식별자, 예 Acme.Report). 기본 MyXkxkUiApp")] string name = "MyXkxkUiApp")
        => ToolJson.Serialize(Guide(host, name));

    /// <summary>판 정보 도구.</summary>
    [McpServerTool(Name = "get_version_info", ReadOnly = true, Idempotent = true, OpenWorld = false)]
    [Description("이 MCP 도구에 든 별별UI 판, 함께 맞춰 써야 하는 패키지 목록과 판, 공개 API 호환 규칙을 돌려준다. 결과는 {version, packages[{id, version, role}], compat_rules[], mcp_sdk, embedded_docs} JSON 이다.")]
    public static string GetVersionInfo() => ToolJson.Serialize(Version());

    /// <summary>판 정보 본체(자체 확인에서도 쓴다).</summary>
    internal static VersionInfo Version()
    {
        var v = EmbeddedDocs.PackageVersion;
        var packages = new List<PackageInfo>
        {
            new("xkxk.frameworks.ui", v, "순수 UI 층"),
            new("xkxk.frameworks.ui.data", v, "데이터 층(비 UI)"),
            new("xkxk.frameworks.ui.fonts", v, "글꼴"),
            new("xkxk.frameworks.ui.shell", v, "컨트롤·셸·확장점(UiModule·레지스트리)"),
            new("xkxk.frameworks.ui.views", v, "화면 조립 층"),
            new("xkxk.frameworks.ui.hosting.desktop", v, "데스크톱 호스트(net11.0)"),
            new("xkxk.frameworks.ui.hosting.browser", v, "브라우저 호스트(net11.0-browser)"),
            new("xkxk.frameworks.ui.hosting.android", v, "Android 호스트(net11.0-android)"),
            new("xkxk.frameworks.ui.generators", v, "매니페스트 소스 생성기(빌드 전용, PrivateAssets=all)"),
            new("xkxk.frameworks.ui.templates", v, "dotnet new 템플릿(shortName xkxkui, 데스크톱)"),
            new("xkxk.frameworks.ui.mcp", v, "이 MCP 도구(xkxkui-mcp)"),
            new("Avalonia.Browser", AvaloniaBrowserVersion, "브라우저 호스트가 쓰는 패치판(사내 피드)"),
        };
        var rules = new List<string>
        {
            "별별UI 패키지(xkxk.frameworks.ui.*)는 모두 같은 판(" + v + ")으로 맞춘다. 판을 섞지 않는다.",
            "생성기·템플릿·MCP 도구 판도 라이브러리 판과 같다(판 한 곳 관리).",
            "같은 판은 다시 게시하지 않는다. 고친 내용은 새 판으로 나온다.",
        };
        rules.AddRange(CompatSummary());
        return new VersionInfo(v, packages, rules, McpSdk, EmbeddedDocs.Docs.Count());
    }

    /// <summary>docs/README.md 의 '호환 규칙 요약' 절 글머리표를 그대로 가져온다(문서와 판이 항상 같다).</summary>
    private static IEnumerable<string> CompatSummary()
    {
        var doc = EmbeddedDocs.Find("docs/README.md");
        if (doc is null)
        {
            yield break;
        }
        var inSection = false;
        foreach (var line in doc.Lines)
        {
            if (line.StartsWith("## ", StringComparison.Ordinal))
            {
                inSection = line.Contains("호환 규칙", StringComparison.Ordinal);
                continue;
            }
            if (inSection && line.StartsWith("- ", StringComparison.Ordinal))
            {
                yield return line.Substring(2).Trim();
            }
        }
    }

    /// <summary>안내 본체(자체 확인에서도 쓴다).</summary>
    internal static ProjectGuide Guide(string host, string name)
    {
        var v = EmbeddedDocs.PackageVersion;
        var h = (host ?? "desktop").Trim().ToLowerInvariant();
        var n = string.IsNullOrWhiteSpace(name) ? "MyXkxkUiApp" : name.Trim();
        var feed = Feed(v);
        var empty = Array.Empty<string>();
        if (!s_name.IsMatch(n))
        {
            return new ProjectGuide(h, n, string.Empty, false, empty, Array.Empty<PackageInfo>(), string.Empty, feed, empty, empty,
                "name 은 영문자·숫자·_·. 로 된 식별자여야 한다(최대 64자, 숫자로 시작하지 않음).");
        }

        var generator = new PackageInfo("xkxk.frameworks.ui.generators", v, "PrivateAssets=all");
        var views = new PackageInfo("xkxk.frameworks.ui.views", v, "화면 조립 층");
        var docs = new List<string> { "01_시작하기.md", "07_템플릿으로_시작하기.md", "08_매니페스트로_등록하기.md", "02_확장_메뉴명령아이콘.md" };
        switch (h)
        {
            case "desktop":
                return new ProjectGuide(h, n, "net11.0", true,
                    new[]
                    {
                        "dotnet new install xkxk.frameworks.ui.templates@" + v + " --force",
                        "dotnet new xkxkui -n " + n,
                        "cd " + n,
                        "dotnet build",
                        "dotnet run",
                    },
                    new[] { new PackageInfo("Avalonia.Desktop", AvaloniaVersion, "데스크톱 플랫폼"), new PackageInfo("xkxk.frameworks.ui.hosting.desktop", v, "데스크톱 호스트"), views, generator },
                    NugetConfig(), feed,
                    new[]
                    {
                        "템플릿 견본은 매니페스트 모드(XkxkUiManifestMode=true)로 Manifest/*.xkxkui.json 에서 메뉴·명령·문구를 만든다.",
                        "매니페스트를 고친 뒤 validate_manifest(path=\"Manifest\") 로 빌드 전에 확인할 수 있다.",
                    },
                    docs, null);
            case "browser":
                return new ProjectGuide(h, n, "net11.0-browser", false,
                    new[] { "dotnet workload install wasm-tools", "dotnet new console -n " + n + " (빈 프로젝트를 만든 뒤 TargetFramework 를 net11.0-browser 로 바꾼다)", "dotnet build" },
                    new[] { new PackageInfo("Avalonia.Browser", AvaloniaBrowserVersion, "브라우저 플랫폼(사내 피드 패치판)"), new PackageInfo("xkxk.frameworks.ui.hosting.browser", v, "브라우저 호스트"), views, generator },
                    NugetConfig(), feed,
                    new[]
                    {
                        "dotnet new 템플릿은 데스크톱(xkxkui)만 있다. 브라우저 앱은 호스팅 진입점(공개 API 명세 api/10_호스팅.md)을 보고 구성한다.",
                        "Avalonia.Browser 는 사내 피드의 패치판(" + AvaloniaBrowserVersion + ")을 쓴다. nuget.org 원본 판과 섞지 않는다.",
                    },
                    docs.Append("api/10_호스팅.md").ToList(), null);
            case "android":
                return new ProjectGuide(h, n, "net11.0-android", false,
                    new[] { "dotnet workload install android", "dotnet new android -n " + n + " (만든 뒤 별별UI 패키지를 더한다)", "dotnet build" },
                    new[] { new PackageInfo("Avalonia.Android", AvaloniaVersion, "Android 플랫폼"), new PackageInfo("xkxk.frameworks.ui.hosting.android", v, "Android 호스트"), views, generator },
                    NugetConfig(), feed,
                    new[]
                    {
                        "dotnet new 템플릿은 데스크톱(xkxkui)만 있다. Android 앱은 호스팅 진입점(공개 API 명세 api/10_호스팅.md)을 보고 구성한다.",
                        "ApplicationId·데이터 폴더 이름은 호스트 옵션으로 넘긴다(AndroidHostOptions).",
                    },
                    docs.Append("api/10_호스팅.md").ToList(), null);
            default:
                return new ProjectGuide(h, n, string.Empty, false, empty, Array.Empty<PackageInfo>(), string.Empty, feed, empty, empty,
                    "host 는 desktop·browser·android 중 하나여야 한다.");
        }
    }

    /// <summary>
    /// 사내 피드 안내(B24-2 HTTP 실측, logs/b24/http_feed_paths.md). 사내 피드는 HTTP 라 push·restore·dnx·tool 은
    /// 사내 소스에 allowInsecureConnections="true" 가 있어야 하고, dotnet new install 은 그 속성과 무관하게 rc 103 이라 --force 가 필요하다.
    /// </summary>
    internal static FeedNote Feed(string version) => new(
        "measured(B24-2 2026-12-04, .NET SDK 11.0.100)",
        "xkxk-feed",
        "<XKXK_FEED_URL>",
        true,
        new[] { "dotnet nuget push", "dotnet restore", "dnx", "dotnet tool install" },
        "dotnet new install xkxk.frameworks.ui.templates@" + version + " --force",
        new[] { "Username(배포 담당이 알려 준 읽기용 사용자 이름)", "ClearTextPassword = %XKXK_FEED_READ_TOKEN%(읽기 토큰 환경변수)" },
        new[]
        {
            "사내 피드는 사내망 HTTP 서버라 내부망에서만 쓴다. 전송 구간이 암호화되지 않으므로 내부망 밖에서 쓰지 않는다.",
            "allowInsecureConnections=\"true\" 는 nuget.config 의 사내 소스(xkxk-feed) 항목에만 넣는다. nuget.org 등 다른 소스에는 넣지 않는다.",
            "dotnet new install 은 allowInsecureConnections 와 무관하게 HTTP 소스를 막아 rc 103 이 나므로 --force 를 붙인다. 판은 SDK 11 권장 꼴 패키지@판 으로 적는다(옛 꼴 :: 은 경고).",
            "dotnet new install 은 실행 폴더의 nuget.config 에서 피드를 읽는다. nuget.config 가 있는 폴더에서 실행한다.",
            "피드 주소(<XKXK_FEED_URL> 자리)는 INFRA 문서나 운영(배포) 담당에게 받는다. 이 도구는 주소·토큰 값을 갖고 있지 않다.",
            "읽기 자격증명: 배포 담당에게 읽기용 사용자 이름과 읽기 토큰을 받아, 토큰은 파일에 쓰지 않고 환경변수 XKXK_FEED_READ_TOKEN 으로 설정한 뒤 restore 한다(정의되지 않은 변수는 글자 그대로 남아 인증이 실패한다).",
            "MCP 도구 실행: dnx xkxk.frameworks.ui.mcp@" + version + " --yes --configfile nuget.config",
        });

    /// <summary>소비 제품 nuget.config 견본(B24-2 실측 반영). 주소·사용자 이름은 자리표시, 토큰은 환경변수 참조만 둔다.</summary>
    private static string NugetConfig() =>
        "<?xml version=\"1.0\" encoding=\"utf-8\"?>\n" +
        "<configuration>\n" +
        "  <packageSources>\n" +
        "    <clear />\n" +
        "    <add key=\"nuget.org\" value=\"https://api.nuget.org/v3/index.json\" />\n" +
        "    <!-- 사내망 HTTP 피드: 이 항목에만 allowInsecureConnections 를 둔다(push·restore·dnx·tool 에 필요) -->\n" +
        "    <add key=\"xkxk-feed\" value=\"<XKXK_FEED_URL>\" allowInsecureConnections=\"true\" />\n" +
        "  </packageSources>\n" +
        "  <packageSourceCredentials>\n" +
        "    <xkxk-feed>\n" +
        "      <add key=\"Username\" value=\"<배포 담당이 알려 준 사용자 이름>\" />\n" +
        "      <add key=\"ClearTextPassword\" value=\"%XKXK_FEED_READ_TOKEN%\" />\n" +
        "    </xkxk-feed>\n" +
        "  </packageSourceCredentials>\n" +
        "  <packageSourceMapping>\n" +
        "    <packageSource key=\"xkxk-feed\">\n" +
        "      <package pattern=\"xkxk.frameworks.ui*\" />\n" +
        "      <package pattern=\"Avalonia.Browser\" />\n" +
        "    </packageSource>\n" +
        "    <packageSource key=\"nuget.org\">\n" +
        "      <package pattern=\"*\" />\n" +
        "    </packageSource>\n" +
        "  </packageSourceMapping>\n" +
        "</configuration>\n";
}
