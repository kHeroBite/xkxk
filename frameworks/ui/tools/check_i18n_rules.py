# 다국어 검사(Q17) 규칙 — ① 사전 대조·제품 이름 허용 목록·④ 목록 컨트롤 표시 경로(ItemTemplate 없음)·⑤ 기동 전 문구 사전 두 사본 일치
import glob
import json
import os
import re

import host_identity  # 호스트 경로 단일 출처(check_i18n.py 가 tools 폴더를 sys.path 에 넣는다)

LIST_TAG = re.compile(r"<(ComboBox|ListBox|ItemsControl|ListView)\b([^>]*?)(/?)>", re.S)

# 제품 이름(고유명사 — 번역 대상 아님, B14 D7). 문자열에서 이 이름을 지운 뒤에도 한글이 남아야 ② 하드코딩으로 센다.
PRODUCT_NAMES = ("별별UI",)

# 사전 위치(영역 루트 기준). 시험대 키는 시험대 사전으로 옮겨진다(UTODO-0052) — testbed 사전도 함께 읽는다(B14 D7).
DICT_GLOBS = (("src", "*", "Localization", "*.json"), ("testbed", "*", "Localization", "*.json"))
# ① 키 집합 대조 언어(B14 D9). 이 밖의 언어 파일(예 testbed.extend.ja.json)은 대조에서 빼고 ③ 사용 키 검사에만 넣는다.
CMP_LANGS = ("ko", "en")
# 영역 이름과 다른 접두를 허용하는 영역(소유 구분 경고 제외). system 은 시스템 메뉴 머리(menu.sys.*)와 공용 문구(sys.*)를 함께 가진다(UI-17 §3.7)
AREA_PREFIX_ALIASES = {"system": ("menu", "sys")}


def strip_product_names(s):
    """제품 이름을 지운 문자열(허용 목록 판정용)."""
    for n in PRODUCT_NAMES:
        s = s.replace(n, "")
    return s


def load_dicts(root):
    """{area: {lang: {key: value}}}. 파일 이름 <영역>.<언어>.json — 영역에 점이 들어갈 수 있다(예 testbed.extend.ko.json)."""
    out = {}
    for pat in DICT_GLOBS:
        for p in sorted(glob.glob(os.path.join(root, *pat))):
            parts = os.path.basename(p).split(".")
            if len(parts) < 3:
                continue
            area, lang = ".".join(parts[:-2]), parts[-2].lower()
            with open(p, encoding="utf-8-sig") as f:
                out.setdefault(area, {})[lang] = json.load(f)
    return out


def all_keys(d):
    """③ 사용 키 검사용 키 합집합: 영역마다 ko 키 + 대조 밖 언어 파일의 키."""
    keys = set()
    for by_lang in d.values():
        keys |= set(by_lang.get("ko", {}))
        for lang, kv in by_lang.items():
            if lang not in CMP_LANGS:
                keys |= set(kv)
    return keys


def check_dicts(d, problems, warns):
    """① 영역마다 ko↔en 키 집합 일치·빈 값 없음·접두 소유(경고)·영역 간 중복 키. 반환은 ③ 검사용 키 합집합."""
    for area, by_lang in sorted(d.items()):
        ko = by_lang.get("ko")
        if ko is None:
            problems.append("① 영역 %s: ko 사전 없음" % area)
            continue
        for lang in CMP_LANGS[1:]:
            other = by_lang.get(lang, {})
            miss, extra = sorted(set(ko) - set(other)), sorted(set(other) - set(ko))
            if miss:
                problems.append("① %s.%s: 번역 누락 %d개 %s" % (area, lang, len(miss), miss[:10]))
            if extra:
                problems.append("① %s.%s: ko 에 없는 키 %d개 %s" % (area, lang, len(extra), extra[:10]))
        for lang, kv in by_lang.items():
            empty = [k for k, v in kv.items() if not str(v).strip()]
            if empty:
                problems.append("① %s.%s: 빈 값 %s" % (area, lang, empty[:10]))
            head = area.split(".")[0]
            allowed = (head, "lang") + AREA_PREFIX_ALIASES.get(head, ())
            foreign = [k for k in kv if k.split(".")[0] not in allowed and area != "common"]
            if foreign:
                warns.append("① %s.%s: 영역과 다른 접두 키 %s(소유 구분 확인)" % (area, lang, foreign[:5]))
    # 영역 간 중복 키: Loc 는 모든 영역을 한 사전으로 합치므로 같은 키가 두 영역에 있으면 한쪽이 조용히 덮인다(UI-17 system·sysview 추가 때 도입)
    owners = {}
    for area, by_lang in d.items():
        for k in by_lang.get("ko", {}):
            owners.setdefault(k, []).append(area)
    dup = sorted((k, a) for k, a in owners.items() if len(a) > 1)
    if dup:
        problems.append("① 영역 간 중복 키 %d개 %s" % (len(dup), dup[:10]))
    return all_keys(d)


# ④ 허용 목록(lead 02:0x, odev-2 점검): 파일:ItemsSource 단위로만 허용 — 그 밖의 새 경고는 실패로 잡는다
ITEMTPL_ALLOW = {
    ("src/xkxk.frameworks.ui.views/PdApp.axaml", "{Binding Shell.LogLines}"): "로그 줄은 기록 당시 언어를 유지하는 것이 의도",
    # 화면 분할로 MainView.axaml → ShellSettingsPanel·ShellStatusBar 로 옮겨져 옛 키가 끊겼다(w14 Q17 오탐 3건, odev-fix) — 같은 3건을 새 위치로 옮긴다
    # 요건 7: 인라인 패널이 통합 설정 창 페이지로 옮겨져 앞 2건의 위치를 따라 옮겼다
    ("src/xkxk.frameworks.ui.views/Settings/LanguagePage.axaml", "{Binding LanguageNames}"): "각 언어의 자기 이름(한국어·English) — 번역 대상 아님",
    ("src/xkxk.frameworks.ui.views/Settings/AppearancePage.axaml", "{Binding FontNames}"): "시스템 글꼴 이름 — 번역 대상 아님",
    ("src/xkxk.frameworks.ui.views/ShellStatusBar.axaml", "{Binding Extras.Projects}"): "프로젝트 이름은 i18n-ok 샘플 데이터 — 번역 대상 아님",
}


def check_host_copies(root, dicts, problems):
    """
    ⑤ 기동 전 문구 사전 두 사본 일치(odev-3 02:0x, lead 지시): 셸 Localization/host.<lang>.json ↔ 웹 wwwroot/host.i18n.json({lang:{키:값}}).
    main.js 가 .NET 이전에 웹 사본을 읽으므로 한쪽만 고치면 기동 화면과 앱 화면 문구가 어긋난다 → 언어 집합·키 집합·값이 모두 같아야 한다.
    """
    shell = dicts.get("host")
    # 웹 사본 위치는 실행 프로젝트(host_identity browser.wwwroot_src)가 정본이다 — wwwroot 가 src 에서 testbed 로 옮겨졌다(UADR-0018)
    webs = glob.glob(os.path.join(root, *host_identity.get("browser.wwwroot_src").split("/"), "host.i18n.json"))
    if not shell and not webs:
        return
    if not shell or not webs:
        problems.append("⑤ host 사전 사본 한쪽만 있음(셸 %s · 웹 %s)" % (bool(shell), [os.path.relpath(w, root) for w in webs]))
        return
    for w in webs:
        web = {k.lower(): v for k, v in json.load(open(w, encoding="utf-8-sig")).items()}
        rel = os.path.relpath(w, root)
        if set(web) != set(shell):
            problems.append("⑤ host 언어 집합 다름: 셸 %s · %s %s" % (sorted(shell), rel, sorted(web)))
        for lang in sorted(set(web) & set(shell)):
            a, b = shell[lang], web[lang]
            if set(a) != set(b):
                problems.append("⑤ host.%s 키 다름: 셸에만 %s · 웹에만 %s" % (lang, sorted(set(a) - set(b)), sorted(set(b) - set(a))))
            diff = [k for k in set(a) & set(b) if a[k] != b[k]]
            if diff:
                problems.append("⑤ host.%s 값 다름(%s): %s" % (lang, rel, sorted(diff)))


def scan_item_templates(path, text, warns):
    """
    ④ 표시 경로 경고(odev-7c 01:5x 제안 ①): ItemsSource 가 있는데 ItemTemplate·DisplayMemberBinding 이 없는 목록 컨트롤은
    항목을 ToString() 으로 그린다 — 만들 때 1번만 읽혀 언어를 바꿔도 다시 그리지 않는다(Android i0136 '기본 어둡게 (내장)' 잔존).
    항목 형식(문자열 목록인지·ToString 이 Loc 을 쓰는지)은 정적으로 알 수 없어 실패가 아니라 경고로 낸다.
    """
    for m in LIST_TAG.finditer(text):
        tag, attrs, selfclose = m.group(1), m.group(2), m.group(3)
        if "ItemsSource" not in attrs or "ItemTemplate" in attrs or "DisplayMemberBinding" in attrs:
            continue
        body = ""
        if not selfclose:
            end = text.find("</%s>" % tag, m.end())
            body = text[m.end():end if end >= 0 else m.end()]
        if "<%s.ItemTemplate" % tag in body or "<DataTemplate" in body:
            continue
        src = re.search(r'ItemsSource="([^"]*)"', attrs)
        warns.append((path, text[:m.start()].count("\n") + 1, tag, src.group(1) if src else "?"))  # main 이 허용 목록과 대조
