// 문구 레지스트리 공개 계약 — 소비 제품이 사전 병합·키 덮어쓰기·언어 추가를 하는 진입점(D1·D2, UADR-0011 과 분리)
using System.Collections.Generic;

namespace xkxk.frameworks.ui.shell.Framework;

/// <summary>
/// 소비 제품이 UI 문구 사전을 더하거나 내장 문구를 바꾸고 언어를 추가하는 레지스트리다.
/// 모듈에서는 <c>IUiModuleContext.Localization</c>, 앱에서는 <c>IUiAppContext.LocalizationRegistry</c> 로 얻는다.
/// </summary>
/// <remarks>
/// <para>프레임워크만 구현한다. 소비자는 이 인터페이스를 구현하지 않는다.</para>
/// <para>병합 규칙: Add* 는 새 키만 더한다. 이미 있는 키(내장·먼저 등록한 키)는 먼저 값을 유지하고 XKUI0702(Warning)를 남긴다.
/// 내장 키를 바꾸려면 <see cref="Override"/> 를 쓴다(명시 덮어쓰기, 진단 없음).</para>
/// <para>잘못된 원본(빈 키·빈 언어·패턴에 <c>{lang}</c> 없음)은 XKUI0701(Error)로 보고하고 건너뛴다.
/// 읽지 못한 원본은 XKUI0703(Warning)으로 보고하고 기동을 계속한다. 사전이 없는 추가 언어는 XKUI0704(Info)이며 ko 문구로 대체된다.</para>
/// <para>null 인자는 <see cref="System.ArgumentNullException"/> 을 던진다.</para>
/// <para>아무것도 등록하지 않으면 문구 서비스는 지금과 똑같이 동작한다(기본값 불변).</para>
/// <para>확장 규칙: 멤버 추가만 한다(제거·서명 변경 금지).</para>
/// </remarks>
public interface IUiLocalizationRegistry
{
    /// <summary>
    /// JSON 사전 패턴을 더한다. 패턴의 <c>{lang}</c> 자리를 언어 코드로 바꿔 avares:// 리소스 또는 파일 경로를 읽는다.
    /// 지금 있는 언어마다 읽고, 뒤에 <see cref="AddLanguage"/> 로 더한 언어도 그때 읽는다.
    /// </summary>
    /// <param name="pattern">사전 경로 패턴(예 <c>avares://Acme/Localization/acme.{lang}.json</c>). <c>{lang}</c> 이 없으면 XKUI0701.</param>
    /// <returns>체이닝용 자기 자신.</returns>
    IUiLocalizationRegistry AddJson(string pattern);

    /// <summary>한 언어의 문구 사전을 더한다(새 키만, 같은 키는 먼저 값 유지 + XKUI0702).</summary>
    /// <param name="language">언어 코드(예 "ko"). 빈 값이면 XKUI0701.</param>
    /// <param name="entries">키와 문구. 빈 키 항목은 XKUI0701 로 건너뛰고 나머지는 더한다. null 문구는 빈 문자열로 둔다.</param>
    /// <returns>체이닝용 자기 자신.</returns>
    IUiLocalizationRegistry AddDictionary(string language, IReadOnlyDictionary<string, string> entries);

    /// <summary>한 언어의 키 문구를 명시적으로 덮어쓴다(내장 키 포함, 진단 없음). 언어를 바꿨다가 돌아와도 유지된다.</summary>
    /// <param name="language">언어 코드. 빈 값이면 XKUI0701.</param>
    /// <param name="key">문구 키. 빈 값이면 XKUI0701.</param>
    /// <param name="value">새 문구.</param>
    /// <returns>체이닝용 자기 자신.</returns>
    IUiLocalizationRegistry Override(string language, string key, string value);

    /// <summary>
    /// 언어를 추가한다. 문구 서비스의 언어 목록에 들어가고 이미 더한 JSON 패턴을 그 언어로 읽는다.
    /// 그 언어 사전이 없으면 XKUI0704(Info)를 남기며 없는 키는 ko 문구로 대체된다.
    /// </summary>
    /// <param name="language">추가할 언어(코드·표시 이름). 코드가 빈 값이면 XKUI0701.</param>
    /// <returns>체이닝용 자기 자신.</returns>
    IUiLocalizationRegistry AddLanguage(UiLanguage language);

    /// <summary>
    /// 등록 순서대로의 원본 목록(읽기 전용 사본). JSON 패턴은 패턴 문자열, 나머지는
    /// <c>dictionary:&lt;언어&gt;</c>·<c>override:&lt;언어&gt;:&lt;키&gt;</c>·<c>language:&lt;언어&gt;</c> 형식이다. 거부된 원본은 들어가지 않는다.
    /// </summary>
    IReadOnlyList<string> Sources { get; }
}
