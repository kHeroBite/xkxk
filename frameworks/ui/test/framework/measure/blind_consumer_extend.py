# 블라인드 소비 시험의 extend 단계 — 생성 앱에 문서(docs/08 §3·§4.1~4.3·§5, docs/04 §3.1·§3.2·§3.4)에 적힌 방법만으로 매니페스트 명령·메뉴 1개와 강타입 창 1개를 더한다(B24-4)
"""사용: python3 -B blind_consumer_extend.py <앱 폴더> [--json] | --self-test

더하는 것(기존 파일은 고치지 않는다 — docs/08 §3 "파일은 여러 개로 나눠도 되고 생성기가 전부 모은다"):
  Manifest/extend.xkxkui.json  문구(ko 사전)·창 1개(view·viewModel 강타입, docs/08 §4.3)·명령 1개(execute @참조, §4.1)·메뉴 1개(최상위 command, §4.2)
  Extend.cs                    뷰모델(UiWindowViewModel, docs/04 §3.2)·코드 전용 뷰(UserControl, §3.4)·명령 처리기(c.Windows.Open, §3.2 끝)
이름은 생성된 AppModule.cs 의 namespace 와 모듈 Id(매니페스트 ID 접두어) 를 읽어 쓴다(docs/08 §5: 이름은 RootNamespace 기준으로 풀린다).
결과: 표준 출력에 한 줄 요약(--json 이면 {namespace, prefix, files, ids, doc_refs}). rc 0 성공·1 앱 폴더 해석 실패·2 인자 오류.
문서에 없는 방법은 쓰지 않는다. 쓸 수밖에 없으면 그 사실을 doc_gaps 에 남긴다(지금 0).
"""
import json
import os
import re
import sys
import tempfile

DOC_REFS = ["docs/08 §3", "docs/08 §4.1", "docs/08 §4.2", "docs/08 §4.3", "docs/08 §5", "docs/04 §3.2", "docs/04 §3.4"]


def read_app(app):
    p = os.path.join(app, "AppModule.cs")
    if not os.path.isfile(p):
        return None, None
    s = open(p, encoding="utf-8-sig").read()
    ns = re.search(r"^\s*namespace\s+([A-Za-z_][\w.]*)\s*;", s, re.M)
    mid = re.search(r'\bId\s*=>\s*"([^"]+)"', s)
    return (ns.group(1) if ns else None), (mid.group(1) if mid else None)


def manifest(prefix):
    return {
        "schema": "xkxkui-manifest/1",
        "strings": [{"kind": "dictionary", "language": "ko",
                     "entries": {f"{prefix}.extend.title": "추가 창", f"{prefix}.extend.open.title": "추가 창 열기"}}],
        "windows": [{"id": f"{prefix}.extend.window", "titleKey": f"{prefix}.extend.title",
                     "view": "@ExtendView", "viewModel": "@ExtendViewModel"}],
        "commands": [{"id": f"{prefix}.extend.open", "titleKey": f"{prefix}.extend.open.title", "execute": "@ExtendCommands.Open"}],
        "menus": [{"id": f"{prefix}.menu.extend", "kind": "command", "titleKey": f"{prefix}.extend.open.title",
                   "commandId": f"{prefix}.extend.open"}],
    }


def code(ns, prefix):
    return f"""// 블라인드 시험 extend 단계가 더한 강타입 창(뷰모델·뷰)과 그 창을 여는 명령 처리기
using System.Threading;
using System.Threading.Tasks;
using Avalonia.Controls;
using xkxk.frameworks.ui.shell.Framework;

namespace {ns};

public sealed class ExtendViewModel : UiWindowViewModel
{{
    private string _text = "열리는 중";
    public string Text {{ get => _text; private set => SetProperty(ref _text, value, nameof(Text)); }}

    protected override Task OnOpenedAsync(CancellationToken cancellationToken)
    {{
        Window.SetTitle("추가 창");
        Text = "열림";
        return Task.CompletedTask;
    }}
}}

public sealed class ExtendView : UserControl
{{
    public ExtendView()
    {{
        var text = new TextBlock(); Content = text;
        DataContextChanged += (_, _) =>
        {{
            if (DataContext is not ExtendViewModel vm) return;
            text.Text = vm.Text;
            vm.PropertyChanged += (_, _) => text.Text = vm.Text;
        }};
    }}
}}

internal static class ExtendCommands
{{
    internal static void Open(UiCommandContext context) => context.Windows.Open("{prefix}.extend.window");
}}
"""


def extend(app):
    ns, prefix = read_app(app)
    if not ns or not prefix:
        return None
    m = manifest(prefix)
    mp = os.path.join(app, "Manifest", "extend.xkxkui.json")
    os.makedirs(os.path.dirname(mp), exist_ok=True)
    with open(mp, "w", encoding="utf-8") as f:
        f.write(json.dumps(m, ensure_ascii=False, indent=2) + "\n")
    with open(os.path.join(app, "Extend.cs"), "w", encoding="utf-8") as f:
        f.write(code(ns, prefix))
    ids = {"window": m["windows"][0]["id"], "command": m["commands"][0]["id"], "menu": m["menus"][0]["id"]}
    return {"namespace": ns, "prefix": prefix, "files": ["Manifest/extend.xkxkui.json", "Extend.cs"], "ids": ids,
            "doc_refs": DOC_REFS, "doc_gaps": []}


def self_test():
    fails = []

    def t(name, cond):
        print(f"{'PASS' if cond else 'FAIL'} {name}")
        if not cond:
            fails.append(name)
    with tempfile.TemporaryDirectory() as td:
        app = os.path.join(td, "MyApp")
        os.makedirs(os.path.join(app, "Manifest"))
        with open(os.path.join(app, "AppModule.cs"), "w", encoding="utf-8") as f:
            f.write('// x\nusing a;\n\nnamespace MyApp;\n\ninternal sealed class AppModule : UiModule\n{\n    public override string Id => "myapp";\n}\n')
        r = extend(app)
        t("namespace·접두어 읽기", r is not None and r["namespace"] == "MyApp" and r["prefix"] == "myapp")
        m = json.load(open(os.path.join(app, "Manifest", "extend.xkxkui.json"), encoding="utf-8"))
        t("매니페스트 스키마·4절 키", m["schema"] == "xkxkui-manifest/1" and m["windows"][0]["view"] == "@ExtendView"
          and m["windows"][0]["viewModel"] == "@ExtendViewModel" and m["menus"][0]["commandId"] == m["commands"][0]["id"])
        t("메뉴·명령·창 1개씩", [len(m[k]) for k in ("windows", "commands", "menus")] == [1, 1, 1])
        t("문구 키가 사전에 있음", {m["windows"][0]["titleKey"], m["commands"][0]["titleKey"]} <= set(m["strings"][0]["entries"]))
        cs = open(os.path.join(app, "Extend.cs"), encoding="utf-8").read()
        t("코드 namespace·처리기·창 ID", "namespace MyApp;" in cs and 'Windows.Open("myapp.extend.window")' in cs
          and "class ExtendViewModel : UiWindowViewModel" in cs and cs.startswith("// "))
        t("기존 매니페스트 파일 안 건드림", sorted(os.listdir(os.path.join(app, "Manifest"))) == ["extend.xkxkui.json"])
        os.remove(os.path.join(app, "AppModule.cs"))
        t("AppModule.cs 없음 → 실패", extend(app) is None)
    print(f"SELFTEST failed={len(fails)}")
    return 1 if fails else 0


def main(argv):
    if argv[:1] == ["--self-test"]:
        return self_test()
    if not argv or argv[0].startswith("-"):
        print(__doc__.strip().splitlines()[0], file=sys.stderr)
        return 2
    r = extend(argv[0])
    if r is None:
        print(f"앱 폴더 해석 실패(AppModule.cs 의 namespace·Id): {argv[0]}", file=sys.stderr)
        return 1
    print(json.dumps(r, ensure_ascii=False) if "--json" in argv else f"extend ns={r['namespace']} ids={r['ids']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
