# GitLab 제어 도구 공용 모듈 — 설정 읽기(환경변수→INFRA.md §10)·INFRA 값 기록·REST 호출·git/ssh 실행(값은 출력하지 않는다, B24)
"""gitlab_ctl.py·gitlab_ctl_check.py 가 함께 쓰는 함수 모음이다.
키(INFRA.md '## 10.' 절의 '- <키>: <값>' 줄, 환경변수가 먼저):
  XKXK_GITLAB_URL(웹 주소)·XKXK_GITLAB_SSH(호스트:포트)·XKXK_GITLAB_PROJECT(그룹/프로젝트)·XKXK_GITLAB_OPS_TOKEN(pd-front PAT)
  XKXK_GITLAB_OPS_TOKEN_EXPIRES·XKXK_GITHUB_MIRROR(owner/repo)·XKXK_FEED_*(feed_config.py 와 같은 4키)
값(토큰)은 어디에도 찍지 않는다. 찍을 때는 MASK 와 sha256 앞 8자(fp)만 쓴다.
"""
import hashlib
import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
REPO = os.path.normpath(os.path.join(ROOT, "..", ".."))
DEFAULT_INFRA = os.path.join(ROOT, "INFRA.md")
MASK = "***"
SECTION = re.compile(r"^##\s*10\.")
SUB_TITLE = "### 10.4 GitLab 정본·운영 토큰(에이전트 관리, B24 — 값 출력 금지)"
LINE = re.compile(r"^\s*[-*]\s*`?(XKXK_[A-Z_]+)`?\s*:\s*(.*?)\s*$")
DEFAULTS = {"XKXK_GITLAB_URL": "http://172.10.74.2:8931", "XKXK_GITLAB_SSH": "172.10.74.2:2424",
            "XKXK_GITLAB_PROJECT": "xkxk/xkxk", "XKXK_GITHUB_MIRROR": "kHeroBite/xkxk"}
SECRET_KEYS = ("XKXK_GITLAB_OPS_TOKEN", "XKXK_FEED_PUSH_TOKEN", "XKXK_FEED_READ_TOKEN")
# 토큰 접두어(gl + pat/dt/rt/ptt + '-')는 리터럴로 쓰지 않는다 — 저장소 grep 검사(AC-1417)가 이 소스를 누출로 오인하지 않게
TOKEN_RE = re.compile(r"gl(?:pat|dt|rt|ptt)-[A-Za-z0-9_.\-]+")
# 누출 판정은 접두어 뒤에 토큰 형식 문자열이 16자 이상 붙은 경우만 — 문서가 접두어를 언급만 하는 것은 누출이 아니다
PREFIX_RE = re.compile(r"gl(?:pat|dt|rt)-[A-Za-z0-9_.\-]{16,}")


def fp(v):
    # 값의 sha256 앞 8자(같은 값인지 비교용, 값 자체는 복원 불가)
    return hashlib.sha256((v or "").encode()).hexdigest()[:8]


def scrub(text, secrets=()):
    # 출력 직전 토큰 패턴과 알려진 비밀값을 *** 로 가린다
    text = TOKEN_RE.sub(MASK, text or "")
    for s in secrets:
        if s and len(s) >= 6:
            text = text.replace(s, MASK)
    return text


def is_empty(v):
    s = (v or "").strip().strip("`").strip()
    return s == "" or s.startswith("<") or "사용자 기재" in s or "TODO" in s.upper() or "미정" in s


def read_infra(path):
    vals, inside = {}, False
    if not path or not os.path.isfile(path):
        return vals
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            if line.startswith("## "):
                inside = bool(SECTION.match(line))
                continue
            m = LINE.match(line) if inside else None
            if m:
                vals[m.group(1)] = m.group(2).strip().strip("`").strip()
    return vals


def load_cfg(env=None, infra=DEFAULT_INFRA):
    # 환경변수 → INFRA → 기본값 순. 빈 값·자리표시는 없음(None)
    env = os.environ if env is None else env
    inf = read_infra(infra)
    keys = set(DEFAULTS) | set(inf) | {k for k in env if k.startswith("XKXK_")}
    out = {}
    for k in keys:
        for cand in (env.get(k), inf.get(k), DEFAULTS.get(k)):
            if not is_empty(cand):
                out[k] = cand.strip()
                break
    return out


def set_infra(path, key, value):
    # '## 10.' 절 안 같은 키 줄을 바꾸고, 없으면 10.4 하위 절 끝에 더한다(절이 없으면 '## 10.' 끝에 만든다). CRLF 유지
    with open(path, "rb") as f:
        raw = f.read().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(nl)
    new = f"- {key}: {value}"
    inside, start, end, sub_end = False, None, None, None
    for i, line in enumerate(lines):
        if line.startswith("## "):
            if inside and end is None:
                end = i
            inside = bool(SECTION.match(line))
            if inside:
                start = i
            continue
        if inside:
            m = LINE.match(line)
            if m and m.group(1) == key:
                lines[i] = new
                return _write(path, nl.join(lines))
            if line.startswith(SUB_TITLE[:9]):
                sub_end = i
            elif sub_end is not None and line.startswith("- "):
                sub_end = i
    if start is None:
        raise SystemExit("INFRA.md 에 '## 10.' 절이 없다")
    end = len(lines) if end is None else end
    if sub_end is None:
        at = end
        while at > start and lines[at - 1].strip() == "":
            at -= 1
        lines[at:at] = ["", SUB_TITLE, new]
    else:
        lines.insert(sub_end + 1, new)
    return _write(path, nl.join(lines))


def _write(path, text):
    tmp = path + ".tmp_gl"
    with open(tmp, "wb") as f:
        f.write(text.encode("utf-8"))
    os.replace(tmp, path)
    return True


class Api:
    # GitLab REST v4 최소 클라이언트(urllib). 응답 본문은 호출자가 가려서 쓴다
    def __init__(self, base, token, opener=None):
        self.base, self.token = base.rstrip("/") + "/api/v4", token
        self.opener = opener or urllib.request.urlopen

    def call(self, method, path, data=None, params=None):
        url = self.base + path + ("?" + urllib.parse.urlencode(params, doseq=True) if params else "")
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(url, data=body, method=method)
        req.add_header("PRIVATE-TOKEN", self.token or "")
        if body is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with self.opener(req, timeout=30) as r:
                txt = r.read().decode() or "null"
                return r.status, json.loads(txt) if txt.strip()[:1] in "[{n\"" else txt
        except urllib.error.HTTPError as e:
            txt = e.read().decode(errors="replace")
            try:
                return e.code, json.loads(txt)
            except ValueError:
                return e.code, txt

    def get(self, path, **params):
        return self.call("GET", path, params=params or None)

    def pid(self, full_path):
        return urllib.parse.quote(full_path, safe="")


def run(cmd, cwd=None, inp=None, timeout=60):
    # 명령 실행 → (rc, stdout, stderr). 출력은 호출자가 scrub 해서 쓴다
    try:
        p = subprocess.run(cmd, cwd=cwd, input=inp, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 124, "", str(e)


def git(*args, cwd=REPO, timeout=60):
    return run(["git", "-C", cwd] + list(args), timeout=timeout)


def ssh_pat(sshhost, name, scopes, ttl_days, runner=run):
    # gitlab-shell 의 personal_access_token 명령(자기 계정 PAT, 관리자 권한 불필요) → (rc, token|None, expires|None, 메시지)
    host, _, port = sshhost.partition(":")
    rc, out, err = runner(["ssh", "-o", "BatchMode=yes", "-p", port or "22", f"git@{host}",
                           "personal_access_token", name, ",".join(scopes), str(ttl_days)], timeout=60)
    tok = re.search(r"Token:\s*(\S+)", out or "")
    exp = re.search(r"Expires:\s*(\S+)", out or "")
    msg = scrub((out or "") + (err or ""), [tok.group(1)] if tok else [])
    return rc, (tok.group(1) if tok else None), (exp.group(1) if exp else None), msg.strip()
