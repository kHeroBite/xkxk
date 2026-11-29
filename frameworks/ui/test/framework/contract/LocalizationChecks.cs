// 문구 레지스트리 계약 시험 C113~C118 — 사전 병합·같은 키 먼저 값 유지·Override·추가 언어 ko 대체·입력 검증·JSON 패턴을 공개 API 로만 본다(a13, 계획 D1·D2)
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using xkxk.frameworks.ui.shell.Framework;
using xkxk.frameworks.ui.shell.Localization;

namespace xkxk.frameworks.ui.test.framework.contract;

internal static class LocalizationChecks
{
    private const int LanguageTimeoutMs = 5000;

    /// <summary>ko·en 값이 다른 내장 키(common.ko.json·common.en.json).</summary>
    private const string BuiltInKey = "common.ok";

    /// <summary>계약 시험 프로세스에 사전이 없는 실제 문화권 코드(추가 언어 시험용).</summary>
    private const string ExtraLanguage = "ja";

    public static IEnumerable<ContractCase> All()
    {
        yield return new ContractCase("C113", "AddDictionary 가 새 키를 병합해 Get·HasKey 로 반환, 체이닝·Sources(dictionary:ko) 기록, 진단 없음", C113);
        yield return new ContractCase("C114", "같은 키 AddDictionary(등록 키·내장 키) → 먼저 값 유지 + XKUI0702 Warning 키마다 1건, 새 키는 더함", C114);
        yield return new ContractCase("C115", "Override 가 내장 키를 덮어씀(진단 없음)·en 전환 뒤 ko 로 돌아와도 유지", C115);
        yield return new ContractCase("C116", "AddLanguage → Languages 포함·Sources(language:ja), 사전 없는 언어 → XKUI0704 Info·문구는 ko 대체", C116);
        yield return new ContractCase("C117", "null 인자 → ArgumentNullException, 빈 언어·빈 키·빈 언어 코드 → XKUI0701 Error(그 원본 건너뜀)", C117);
        yield return new ContractCase("C118", "AddJson: {lang} 없음 → XKUI0701 Error, 없는 파일 → XKUI0703 Warning, 임시 파일 패턴은 읽어 병합", C118);
    }

    private static IUiLocalizationRegistry Registry => XkxkUi.Current.LocalizationRegistry;

    private static IUiLocalizer Localizer => XkxkUi.Current.Localization;

    private static int Count(string id) => XkxkUi.Current.Diagnostics.Entries.Count(e => e.Id == id);

    private static int CountPrefix(string prefix) => XkxkUi.Current.Diagnostics.Entries.Count(e => e.Id.StartsWith(prefix, StringComparison.Ordinal));

    private static UiDiagnostic Last(string id) => XkxkUi.Current.Diagnostics.Entries.Last(e => e.Id == id);

    private static Dictionary<string, string> Dict(params (string Key, string Value)[] items) =>
        items.ToDictionary(i => i.Key, i => i.Value, StringComparer.Ordinal);

    private static void C113()
    {
        var reg = Registry;
        Check.True(reg is not null && ReferenceEquals(reg, XkxkUi.Current.LocalizationRegistry), "LocalizationRegistry 가 null 이거나 접근마다 다른 인스턴스");
        var diagBefore = CountPrefix("XKUI07");
        var sourcesBefore = reg!.Sources.Count;
        var returned = reg.AddDictionary(Loc.DefaultLanguage, Dict(("c113.key", "c113-value"), ("c113.other", "c113-other")));
        Check.True(ReferenceEquals(returned, reg), "AddDictionary 가 자기 자신을 돌려주지 않음");
        // ko(기본 언어)에만 있는 새 키는 현재 언어와 무관하게 ko 값으로 반환된다(Get 의 기본 언어 대체 규칙)
        Check.True(Localizer.Get("c113.key") == "c113-value" && Localizer["c113.other"] == "c113-other", $"병합한 키 값이 다름: '{Localizer.Get("c113.key")}'");
        Check.True(Localizer.HasKey("c113.key"), "병합한 키를 HasKey 가 모름");
        Check.True(reg.Sources.Count == sourcesBefore + 1 && reg.Sources[^1] == "dictionary:" + Loc.DefaultLanguage, $"Sources 마지막이 dictionary:ko 가 아님: {string.Join(",", reg.Sources)}");
        Check.True(CountPrefix("XKUI07") == diagBefore, "정상 사전 병합에 XKUI07xx 진단이 생김");
        Check.Throws<NotSupportedException>(() => ((IList<string>)reg.Sources).Add("x"), "Sources 가 읽기 전용이 아님");
    }

    private static void C114()
    {
        var reg = Registry;
        var dupBefore = Count(UiDiagnosticIds.LocalizationKeyDuplicate);
        reg.AddDictionary(Loc.DefaultLanguage, Dict(("c114.k", "first")));
        reg.AddDictionary(Loc.DefaultLanguage, Dict(("c114.k", "second"), ("c114.new", "added")));
        Check.True(UiDiagnosticIds.LocalizationKeyDuplicate == "XKUI0702", "LocalizationKeyDuplicate 가 XKUI0702 가 아님");
        Check.True(Localizer.Get("c114.k") == "first", $"같은 키가 먼저 값을 유지하지 않음: '{Localizer.Get("c114.k")}'");
        Check.True(Localizer.Get("c114.new") == "added", "같은 사전의 새 키가 더해지지 않음");
        Check.True(Count(UiDiagnosticIds.LocalizationKeyDuplicate) == dupBefore + 1, $"등록 키 중복 XKUI0702 {Count("XKUI0702") - dupBefore}건(1건이어야 함)");
        Check.True(Last("XKUI0702").Severity == UiDiagnosticSeverity.Warning, "XKUI0702 가 Warning 이 아님");

        // 내장 키도 Add 로는 바뀌지 않는다(바꾸려면 Override)
        var builtInBefore = Localizer.Get(BuiltInKey);
        reg.AddDictionary(Loc.DefaultLanguage, Dict((BuiltInKey, "c114-should-not-win")));
        Check.True(Localizer.Get(BuiltInKey) == builtInBefore, $"Add 가 내장 키 {BuiltInKey} 를 덮어씀");
        Check.True(Count(UiDiagnosticIds.LocalizationKeyDuplicate) == dupBefore + 2, "내장 키 중복에 XKUI0702 가 생기지 않음");
        Check.True(!XkxkUi.Current.Diagnostics.Entries.Any(e => e.Id == "XKUI0702" && e.Severity == UiDiagnosticSeverity.Error), "XKUI0702 가 오류로 처리됨");
    }

    private static void C115()
    {
        var reg = Registry;
        var diagBefore = CountPrefix("XKUI07");
        string? original = null;
        RunWithLanguage(loc =>
        {
            loc.Language = Loc.DefaultLanguage;
            original = loc.Get(BuiltInKey);
            Check.True(ReferenceEquals(reg.Override(Loc.DefaultLanguage, BuiltInKey, "c115-override"), reg), "Override 가 자기 자신을 돌려주지 않음");
            Check.True(loc.Get(BuiltInKey) == "c115-override", $"Override 가 내장 키를 덮어쓰지 않음: '{loc.Get(BuiltInKey)}'");
            loc.Language = "en";
            Check.True(loc.Language == "en" && loc.Get(BuiltInKey) != "c115-override", "ko Override 가 en 문구까지 바꿈");
            loc.Language = Loc.DefaultLanguage;
            Check.True(loc.Get(BuiltInKey) == "c115-override", "언어 전환 뒤 Override 값이 유지되지 않음");
        }, () =>
        {
            if (original is not null)
            {
                Registry.Override(Loc.DefaultLanguage, BuiltInKey, original);
            }
        });
        Check.True(CountPrefix("XKUI07") == diagBefore, "Override 에 XKUI07xx 진단이 생김(명시 덮어쓰기는 진단 없음)");
        Check.True(Registry.Sources.Contains("override:" + Loc.DefaultLanguage + ":" + BuiltInKey), "Sources 에 override:ko:<키> 가 없음");
    }

    private static void C116()
    {
        var reg = Registry;
        Check.True(!Localizer.Languages.Any(l => l.Code == ExtraLanguage), $"시험 전제 위반 — {ExtraLanguage} 가 이미 Languages 에 있음");
        var missingBefore = Count(UiDiagnosticIds.LocalizationLanguageMissing);
        var koValue = Localizer.Get("c113.key").Length > 0 ? "c113-value" : null;
        Check.True(ReferenceEquals(reg.AddLanguage(new UiLanguage(ExtraLanguage, "Japanese")), reg), "AddLanguage 가 자기 자신을 돌려주지 않음");
        Check.True(UiDiagnosticIds.LocalizationLanguageMissing == "XKUI0704", "LocalizationLanguageMissing 이 XKUI0704 가 아님");
        Check.True(Localizer.Languages.Any(l => l.Code == ExtraLanguage), $"AddLanguage 뒤 Languages 에 {ExtraLanguage} 가 없음");
        Check.True(Localizer.Languages[0].Code == Loc.DefaultLanguage, "AddLanguage 뒤 기본 언어가 첫 항목이 아님");
        Check.True(reg.Sources.Contains("language:" + ExtraLanguage), "Sources 에 language:ja 가 없음");
        Check.True(Count(UiDiagnosticIds.LocalizationLanguageMissing) == missingBefore + 1, $"사전 없는 언어 XKUI0704 {Count("XKUI0704") - missingBefore}건(1건이어야 함)");
        Check.True(Last("XKUI0704").Severity == UiDiagnosticSeverity.Info, "XKUI0704 가 Info 가 아님");

        string? koBuiltIn = null;
        RunWithLanguage(loc =>
        {
            loc.Language = Loc.DefaultLanguage;
            koBuiltIn = loc.Get(BuiltInKey);
            loc.Language = ExtraLanguage;
            Check.True(loc.Language == ExtraLanguage, $"추가 언어로 전환되지 않음: {loc.Language}");
            Check.True(loc.Get(BuiltInKey) == koBuiltIn, $"사전 없는 언어의 {BuiltInKey} 가 ko 로 대체되지 않음: '{loc.Get(BuiltInKey)}'");
            Check.True(koValue is null || loc.Get("c113.key") == koValue, "사전 없는 언어에서 등록 키가 ko 로 대체되지 않음");
        }, null);
    }

    private static void C117()
    {
        var reg = Registry;
        var entries = Dict(("c117.x", "v"));
        Check.Throws<ArgumentNullException>(() => reg.AddJson(null!), "AddJson(null)");
        Check.Throws<ArgumentNullException>(() => reg.AddDictionary(null!, entries), "AddDictionary(null, entries)");
        Check.Throws<ArgumentNullException>(() => reg.AddDictionary(Loc.DefaultLanguage, null!), "AddDictionary(ko, null)");
        Check.Throws<ArgumentNullException>(() => reg.Override(null!, "k", "v"), "Override(null, k, v)");
        Check.Throws<ArgumentNullException>(() => reg.Override(Loc.DefaultLanguage, null!, "v"), "Override(ko, null, v)");
        Check.Throws<ArgumentNullException>(() => reg.Override(Loc.DefaultLanguage, "k", null!), "Override(ko, k, null)");
        Check.Throws<ArgumentNullException>(() => reg.AddLanguage(null!), "AddLanguage(null)");

        var invalidBefore = Count(UiDiagnosticIds.LocalizationSourceInvalid);
        var sourcesBefore = reg.Sources.Count;
        reg.AddDictionary(" ", entries);
        reg.Override("", "c117.k", "v");
        reg.Override(Loc.DefaultLanguage, "  ", "v");
        reg.AddLanguage(new UiLanguage("", "Empty"));
        Check.True(UiDiagnosticIds.LocalizationSourceInvalid == "XKUI0701", "LocalizationSourceInvalid 가 XKUI0701 이 아님");
        Check.True(Count(UiDiagnosticIds.LocalizationSourceInvalid) == invalidBefore + 4, $"빈 언어·빈 키 XKUI0701 {Count("XKUI0701") - invalidBefore}건(4건이어야 함)");
        Check.True(reg.Sources.Count == sourcesBefore, "거부된 원본이 Sources 에 들어감");
        Check.True(!Localizer.HasKey("c117.x"), "빈 언어 사전의 키가 병합됨");

        // 빈 키 항목만 건너뛰고 나머지는 더한다
        reg.AddDictionary(Loc.DefaultLanguage, Dict(("", "empty"), ("c117.ok", "kept")));
        Check.True(Count(UiDiagnosticIds.LocalizationSourceInvalid) == invalidBefore + 5, "빈 키 항목에 XKUI0701 이 생기지 않음");
        Check.True(Localizer.Get("c117.ok") == "kept", "빈 키 옆의 정상 항목이 더해지지 않음");
        Check.True(Last("XKUI0701").Severity == UiDiagnosticSeverity.Error, "XKUI0701 이 Error 가 아님");
    }

    private static void C118()
    {
        var reg = Registry;
        var invalidBefore = Count(UiDiagnosticIds.LocalizationSourceInvalid);
        var sourcesBefore = reg.Sources.Count;
        Check.True(ReferenceEquals(reg.AddJson("c118-no-token.json"), reg), "AddJson 이 자기 자신을 돌려주지 않음");
        Check.True(Count(UiDiagnosticIds.LocalizationSourceInvalid) == invalidBefore + 1, "{lang} 없는 패턴에 XKUI0701 이 1건이 아님");
        Check.True(reg.Sources.Count == sourcesBefore, "{lang} 없는 패턴이 Sources 에 들어감");

        var dir = Path.Combine(Path.GetTempPath(), "xkxk_contract_c118_" + Guid.NewGuid().ToString("N"));
        try
        {
            Directory.CreateDirectory(dir);
            var unreadableBefore = Count(UiDiagnosticIds.LocalizationSourceUnreadable);
            reg.AddJson(Path.Combine(dir, "missing.{lang}.json"));
            Check.True(UiDiagnosticIds.LocalizationSourceUnreadable == "XKUI0703", "LocalizationSourceUnreadable 가 XKUI0703 이 아님");
            Check.True(Count(UiDiagnosticIds.LocalizationSourceUnreadable) == unreadableBefore + 1, $"없는 파일 XKUI0703 {Count("XKUI0703") - unreadableBefore}건(1건이어야 함)");
            Check.True(Last("XKUI0703").Severity == UiDiagnosticSeverity.Warning, "XKUI0703 이 Warning 이 아님");

            File.WriteAllText(Path.Combine(dir, "c118.ko.json"), "{ \"c118.key\": \"c118-ko\" }");
            File.WriteAllText(Path.Combine(dir, "c118.en.json"), "{ \"c118.key\": \"c118-en\" }");
            var pattern = Path.Combine(dir, "c118.{lang}.json");
            var before = Count(UiDiagnosticIds.LocalizationSourceUnreadable);
            reg.AddJson(pattern);
            Check.True(Count(UiDiagnosticIds.LocalizationSourceUnreadable) == before, "읽을 수 있는 임시 파일 패턴에 XKUI0703 이 생김");
            Check.True(reg.Sources.Contains(pattern), "읽은 패턴이 Sources 에 없음");
            Check.True(Localizer.HasKey("c118.key"), "임시 파일 사전의 키가 병합되지 않음");
            RunWithLanguage(loc =>
            {
                loc.Language = Loc.DefaultLanguage;
                Check.True(loc.Get("c118.key") == "c118-ko", $"ko 파일 값이 다름: '{loc.Get("c118.key")}'");
                loc.Language = "en";
                Check.True(loc.Get("c118.key") == "c118-en", $"en 파일 값이 다름: '{loc.Get("c118.key")}'");
            }, null);
        }
        finally
        {
            try
            {
                Directory.Delete(dir, true);
            }
            catch (IOException)
            {
                // 임시 폴더 정리 실패는 판정에 넣지 않는다
            }
        }
    }

    /// <summary>
    /// 언어를 바꾸는 본문을 별도 스레드에서 5초 제한으로 돌리고(C25 와 같은 방식), 끝나면 처음 언어·문화권으로 원복한다.
    /// <paramref name="cleanup"/> 은 언어 원복 전에 부른다.
    /// </summary>
    private static void RunWithLanguage(Action<IUiLocalizer> body, Action? cleanup)
    {
        var loc = Localizer;
        var original = loc.Language;
        var culture = CultureInfo.CurrentCulture;
        var uiCulture = CultureInfo.CurrentUICulture;
        var defCulture = CultureInfo.DefaultThreadCurrentCulture;
        var defUiCulture = CultureInfo.DefaultThreadCurrentUICulture;
        try
        {
            var task = Task.Run(() => body(loc));
            if (!task.Wait(LanguageTimeoutMs))
            {
                throw new CheckFailedException($"언어 전환 본문이 {LanguageTimeoutMs}ms 안에 끝나지 않음");
            }
        }
        catch (AggregateException ex) when (ex.InnerException is not null)
        {
            throw ex.InnerException is CheckFailedException cf ? cf : new CheckFailedException($"언어 전환 본문 예외 {ex.InnerException.GetType().Name}: {ex.InnerException.Message}");
        }
        finally
        {
            cleanup?.Invoke();
            if (loc.Language != original)
            {
                loc.Language = original;
            }

            CultureInfo.CurrentCulture = culture;
            CultureInfo.CurrentUICulture = uiCulture;
            CultureInfo.DefaultThreadCurrentCulture = defCulture;
            CultureInfo.DefaultThreadCurrentUICulture = defUiCulture;
        }
    }
}
