// 문구 레지스트리 보류 적재(D-31) — Avalonia 플랫폼 준비 전에 열지 못한 avares:// 사전을 모아 두었다가 준비 직후 한 번에 병합한다
using System;
using System.Collections.Generic;
using System.Linq;
using xkxk.frameworks.ui.shell.Localization;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// 보류 적재 부분. 모듈 Configure(빌더 Build)는 Avalonia 플랫폼 설정보다 먼저 돌아 avares:// 자산 로더가 아직 없다
/// (2026-11-29 실측: "Unable to locate 'Avalonia.Platform.IAssetLoader'"). 그 실패는 진단 대신 보류 목록에 담고,
/// <see cref="XkxkUiAppBuilderExtensions.UseXkxkUi"/> 의 플랫폼 서비스 준비 콜백이 <see cref="FlushDeferred"/> 로 적재한다.
/// 준비 뒤에도 못 읽으면 그때 XKUI0703 을 남긴다. 상태는 인스턴스(State)에만 두고 정적 가변 상태는 없다.
/// </summary>
internal sealed partial class UiLocalizationRegistry
{
    /// <summary>
    /// 플랫폼 준비 전 avares:// 열기 실패면 패턴을 보류 목록에 담고 true. 준비 뒤이거나 avares:// 가 아니면 false(부른 쪽이 진단).
    /// </summary>
    private bool TryDefer(string pattern, string path)
    {
        if (!path.StartsWith("avares://", StringComparison.OrdinalIgnoreCase))
        {
            return false;
        }

        bool added;
        lock (_state.Gate)
        {
            if (_state.PlatformReady)
            {
                return false;
            }

            added = !_state.Deferred.Any(d => string.Equals(d.Pattern, pattern, StringComparison.Ordinal));
            if (added)
            {
                _state.Deferred.Add(new DeferredJson(pattern, _owner));
            }
        }

        if (added)
        {
            UiModuleTimings.Mark("localization.pre_log"); // 진단판 전용(D-117) — 보류 등록까지
            Loc.LogMerge($"사전 보류 pattern={pattern} — Avalonia 자산 로더 준비 뒤(UseXkxkUi) 적재"); // i18n-ok 개발자 진단
            UiModuleTimings.Mark("localization.log"); // 진단판 전용(D-117) — 시각 포맷 뒤 콘솔 출력(loc.warn_format 이 앞을 끊는다)
        }

        return true;
    }

    /// <summary>패턴이 보류 중이면 true(AddJson 이 '읽은 파일 없음' 진단을 미룬다).</summary>
    private bool IsDeferred(string pattern)
    {
        lock (_state.Gate)
        {
            return _state.Deferred.Any(d => string.Equals(d.Pattern, pattern, StringComparison.Ordinal));
        }
    }

    /// <summary>보류 사전이 있으면 추가 언어의 '사전 없음' 판정을 적재 뒤로 미루고 true.</summary>
    private bool DeferLanguageCheck(string code)
    {
        lock (_state.Gate)
        {
            if (_state.Deferred.Count == 0)
            {
                return false;
            }

            _state.DeferredLanguages.Add(new DeferredLanguage(code, _owner));
            return true;
        }
    }

    /// <summary>
    /// 플랫폼 서비스가 준비됐음을 표시하고 보류 사전을 지금 언어 전체로 적재한다. 보류가 없으면 Loc 를 건드리지 않는다(기본값 불변).
    /// 준비 뒤에도 한 언어도 못 읽은 패턴은 XKUI0703, 사전이 끝내 없는 추가 언어는 XKUI0704 를 남긴다. UI 스레드에서 부른다.
    /// </summary>
    internal void FlushDeferred()
    {
        DeferredJson[] patterns;
        DeferredLanguage[] languages;
        lock (_state.Gate)
        {
            _state.PlatformReady = true;
            patterns = _state.Deferred.ToArray();
            languages = _state.DeferredLanguages.ToArray();
            _state.Deferred.Clear();
            _state.DeferredLanguages.Clear();
        }

        if (patterns.Length == 0 && languages.Length == 0)
        {
            return;
        }

        var loc = _state.Loc;
        foreach (var d in patterns)
        {
            var view = new UiLocalizationRegistry(_state, _sink, d.Owner);
            var read = 0;
            foreach (var code in loc.LanguageCodes)
            {
                read += view.LoadPattern(loc, d.Pattern, code) ? 1 : 0;
            }

            if (read == 0)
            {
                view.Report(UiDiagnosticIds.LocalizationSourceUnreadable, UiDiagnosticSeverity.Warning, $"사전 패턴 '{d.Pattern}' 로 읽은 언어 파일이 없다(플랫폼 준비 뒤 적재, 기동은 계속)."); // i18n-ok 개발자 진단
            }
        }

        foreach (var l in languages)
        {
            if (!loc.HasEntries(l.Code))
            {
                new UiLocalizationRegistry(_state, _sink, l.Owner).Report(UiDiagnosticIds.LocalizationLanguageMissing, UiDiagnosticSeverity.Info, $"추가 언어 '{l.Code}' 의 사전이 없어 문구는 {Loc.DefaultLanguage} 로 대체된다."); // i18n-ok 개발자 진단
            }
        }

        loc.NotifyMerged();
    }

    /// <summary>보류한 JSON 패턴과 등록 주체(진단 출처).</summary>
    private sealed record DeferredJson(string Pattern, string? Owner);

    /// <summary>'사전 없음' 판정을 미룬 추가 언어와 등록 주체.</summary>
    private sealed record DeferredLanguage(string Code, string? Owner);

    /// <summary>보류 상태(앱 레지스트리와 모듈 보기가 공유, Gate 잠금 안에서만 읽고 쓴다).</summary>
    private sealed partial class State
    {
        internal bool PlatformReady { get; set; }

        internal List<DeferredJson> Deferred { get; } = new();

        internal List<DeferredLanguage> DeferredLanguages { get; } = new();
    }
}
