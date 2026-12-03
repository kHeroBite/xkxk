// 화면 층 등록 지점 자리 — 옛 위임 접근자 ViewRegistry.Current 는 B21 에 지웠고 등록은 XkxkUi.Current.RegisterViews 로 한다
using xkxk.frameworks.ui.shell.Framework;

namespace xkxk.frameworks.ui.shell;

/// <summary>옛 화면 층 보관소 자리. 위임 접근자 <c>ViewRegistry.Current</c> 는 B21 에 지웠다(UADR-0011·UADR-0027). 등록은 <see cref="IUiAppContext.RegisterViews"/>, 조회는 <see cref="IUiAppContext.Views"/>(<see cref="XkxkUi.Current"/>)로 한다.</summary>
public static class ViewRegistry
{
}
