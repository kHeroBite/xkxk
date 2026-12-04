#!/bin/bash
# 별별UI CI 용 로컬 Windows gitlab-runner(사용자 프로세스·shell 실행기·pwsh 7 portable)를 관리자 권한 없이 설치·등록·기동·중지하는 도구(B24 D-B24-2)
# 사용: runner_ctl.sh install|register <토큰파일>|start|stop|status|autostart [on|off]|--help
#   install   : %LOCALAPPDATA%\xkxk\gitlab-runner\gitlab-runner.exe(공식 latest, release.sha256 대조)와
#               %LOCALAPPDATA%\xkxk\pwsh\<판>\(PowerShell 공식 win-x64 zip, GitHub 릴리스 digest 대조)를 받는다. sha256 은 logs/runner/install.json
#   register  : gitlab_ctl.py runner-token --out <파일> 로 만든 인증 토큰 파일을 읽어(환경변수로만 넘김) non-interactive 등록,
#               executor shell·shell pwsh·builds_dir·cache_dir, concurrent = 1. 토큰 파일은 등록 뒤 지운다. config.toml 은 저장소 밖(LOCALAPPDATA)에만 둔다
#   start     : run_runner.cmd(pwsh 를 PATH 앞에 두고 gitlab-runner run)로 사용자 프로세스를 띄우고 Windows PID 를 logs/runner/pid.txt 에 남긴다
#   stop      : pid.txt 의 PID 이고 실행 파일 경로가 우리 것일 때만 종료한다(다른 gitlab-runner 는 건드리지 않는다)
#   status    : 설치·config(concurrent·shell)·프로세스 상태
#   autostart : 사용자 시작프로그램 폴더에 xkxk-gitlab-runner.cmd 를 두거나(on) 지운다(off). 관리자 불필요
# 관리자 명령(gitlab-runner install/start 서비스, sc, reg HKLM)은 쓰지 않는다. 포트를 열지 않는다. 토큰 값은 출력하지 않는다.
# 종료코드: 0 정상 · 1 실패 · 2 인자 오류 · 3 사전 조건 없음(설치·등록 안 됨)
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
LOGD="$ROOT/logs/runner"
PWSH_VER="${XKXK_PWSH_VERSION:-7.7.0}"
RUNNER_URL="https://gitlab-runner-downloads.s3.amazonaws.com/latest/binaries/gitlab-runner-windows-amd64.exe"
RUNNER_SHA_URL="https://gitlab-runner-downloads.s3.amazonaws.com/latest/release.sha256"
GL_URL="${XKXK_GITLAB_URL:-http://172.10.74.2:8931}"
BUILDS_WIN="${XKXK_RUNNER_BUILDS_DIR:-C:\\xkxk-ci\\builds}"

usage() { sed -n '3,13p' "$0" | sed 's/^# \{0,1\}//'; }

win_lad() { cmd.exe /d /c "echo %LOCALAPPDATA%" 2>/dev/null | tr -d '\r' | tail -1; }
LAD_WIN="$(win_lad)"
[ -n "$LAD_WIN" ] || { echo "LOCALAPPDATA 를 읽지 못했다" >&2; exit 1; }
BASE_WIN="$LAD_WIN\\xkxk\\gitlab-runner"
BASE="$(wslpath -u "$BASE_WIN")"
EXE_WIN="$BASE_WIN\\gitlab-runner.exe"
EXE="$BASE/gitlab-runner.exe"
CFG_WIN="$BASE_WIN\\config.toml"
CFG="$BASE/config.toml"
PWSH_DIR_WIN="$LAD_WIN\\xkxk\\pwsh\\$PWSH_VER"
PWSH_DIR="$(wslpath -u "$PWSH_DIR_WIN")"
CMD_WIN="$BASE_WIN\\run_runner.cmd"
mkdir -p "$LOGD"

sha() { sha256sum "$1" | cut -d' ' -f1; }

do_install() {
  mkdir -p "$BASE" "$PWSH_DIR" || return 1
  local want got tmp zip dg
  want="$(curl -fsSL "$RUNNER_SHA_URL" | awk '/binaries\/gitlab-runner-windows-amd64.exe$/{print $1}')"
  [ -n "$want" ] || { echo "runner sha256 목록을 받지 못했다" >&2; return 1; }
  if [ ! -f "$EXE" ] || [ "$(sha "$EXE")" != "$want" ]; then
    tmp="$EXE.part"
    curl -fsSL -o "$tmp" "$RUNNER_URL" || { rm -f "$tmp"; echo "runner 내려받기 실패" >&2; return 1; }
    got="$(sha "$tmp")"
    [ "$got" = "$want" ] || { rm -f "$tmp"; echo "runner sha256 불일치" >&2; return 1; }
    mv -f "$tmp" "$EXE"
  fi
  if [ ! -f "$PWSH_DIR/pwsh.exe" ]; then
    zip="$PWSH_DIR.zip"
    dg="$(gh api "repos/PowerShell/PowerShell/releases/tags/v$PWSH_VER" --jq ".assets[] | select(.name==\"PowerShell-$PWSH_VER-win-x64.zip\") | .digest" 2>/dev/null | sed 's/^sha256://')"
    [ -n "$dg" ] || { echo "pwsh $PWSH_VER digest 를 받지 못했다" >&2; return 1; }
    curl -fsSL -o "$zip" "https://github.com/PowerShell/PowerShell/releases/download/v$PWSH_VER/PowerShell-$PWSH_VER-win-x64.zip" || { rm -f "$zip"; return 1; }
    [ "$(sha "$zip")" = "$dg" ] || { rm -f "$zip"; echo "pwsh zip sha256 불일치" >&2; return 1; }
    python3 -B -c 'import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$zip" "$PWSH_DIR" || return 1
    PWSH_SHA="$dg"
    rm -f "$zip"
  fi
  local ver pv
  ver="$("$EXE" --version 2>/dev/null | tr -d '\r' | awk -F': *' '/^Version/{print $2}')"
  pv="$("$PWSH_DIR/pwsh.exe" -NoLogo -NoProfile -Command '$PSVersionTable.PSVersion.ToString()' 2>/dev/null | tr -d '\r')"
  printf '{"runner_version":"%s","runner_sha256":"%s","pwsh_version":"%s","pwsh_zip_sha256":"%s","base":"%s","at":"%s"}\n' \
    "$ver" "$(sha "$EXE")" "$pv" "${PWSH_SHA:-기존 설치}" "$(printf '%s' "$BASE_WIN" | sed 's/\\/\\\\/g')" "$(date -Iseconds)" >"$LOGD/install.json"
  # 사용자 프로세스 기동용 래퍼(pwsh 를 PATH 앞에 둔다)
  printf '@echo off\r\nset "PATH=%s;%%PATH%%"\r\n"%s" run --config "%s" --working-directory "%s"\r\n' \
    "$PWSH_DIR_WIN" "$EXE_WIN" "$CFG_WIN" "$BASE_WIN" >"$BASE/run_runner.cmd"
  echo "install: runner=$ver pwsh=$pv base=$BASE_WIN"
}

set_concurrent() {
  python3 -B - "$CFG" <<'PY'
import re, sys
p = sys.argv[1]
t = open(p, encoding="utf-8").read()
t = re.sub(r"(?m)^concurrent\s*=\s*\d+", "concurrent = 1", t) if re.search(r"(?m)^concurrent\s*=", t) else "concurrent = 1\n" + t
open(p, "w", encoding="utf-8").write(t)
PY
}

do_register() {
  local tf="${1:-}" bwin cwin
  [ -n "$tf" ] && [ -f "$tf" ] || { echo "토큰 파일이 필요하다(gitlab_ctl.py runner-token --out <파일>)" >&2; return 2; }
  [ -f "$EXE" ] || { echo "먼저 install" >&2; return 3; }
  bwin="$BUILDS_WIN"
  mkdir -p "$(wslpath -u "$bwin")" 2>/dev/null || { bwin="$LAD_WIN\\xkxk\\ci\\builds"; mkdir -p "$(wslpath -u "$bwin")" || return 1; }
  cwin="${bwin%\\builds}\\cache"
  mkdir -p "$(wslpath -u "$cwin")"
  CI_SERVER_TOKEN="$(cat "$tf")" WSLENV="CI_SERVER_TOKEN${WSLENV:+:$WSLENV}" \
    "$EXE" register --non-interactive --config "$CFG_WIN" --url "$GL_URL" --executor shell --shell pwsh \
    --builds-dir "$bwin" --cache-dir "$cwin" --name "xkxk-win-shell-$(hostname)" 2>&1 | tr -d '\r' | sed -E 's/gl(pat|rt|dt)-[A-Za-z0-9_.-]+/***/g'
  local rc=${PIPESTATUS[0]}
  rm -f "$tf"
  [ "$rc" -eq 0 ] || return 1
  set_concurrent
  echo "register: config=$CFG_WIN builds_dir=$bwin concurrent=1 shell=pwsh (토큰 파일 삭제)"
}

our_pid() {
  # pid.txt 의 PID 가 살아 있고 실행 파일이 우리 경로면 PID 를 출력
  [ -f "$LOGD/pid.txt" ] || return 1
  local p path
  p="$(awk '{print $1}' "$LOGD/pid.txt")"
  [ -n "$p" ] || return 1
  path="$(powershell.exe -NoProfile -NonInteractive -Command "(Get-Process -Id $p -ErrorAction SilentlyContinue).Path" 2>/dev/null | tr -d '\r')"
  [ "${path,,}" = "${EXE_WIN,,}" ] && echo "$p"
}

do_start() {
  [ -f "$CFG" ] || { echo "먼저 register" >&2; return 3; }
  if our_pid >/dev/null; then echo "start: 이미 실행 중 pid=$(our_pid)"; return 0; fi
  local before after
  before="$(powershell.exe -NoProfile -NonInteractive -Command "@(Get-Process gitlab-runner -ErrorAction SilentlyContinue | % Id) -join ' '" 2>/dev/null | tr -d '\r')"
  setsid nohup cmd.exe /d /c "$CMD_WIN" >"$LOGD/runner.log" 2>&1 < /dev/null &
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    sleep 2
    after="$(powershell.exe -NoProfile -NonInteractive -Command "@(Get-Process gitlab-runner -ErrorAction SilentlyContinue | ? { \$_.Path -eq '$EXE_WIN' } | % Id) -join ' '" 2>/dev/null | tr -d '\r')"
    for p in $after; do
      case " $before " in *" $p "*) ;; *) echo "$p $EXE_WIN $(date -Iseconds)" >"$LOGD/pid.txt"; echo "start: pid=$p log=logs/runner/runner.log"; return 0 ;; esac
    done
  done
  echo "start: 프로세스를 찾지 못했다(logs/runner/runner.log 확인)" >&2
  return 1
}

do_stop() {
  local p
  p="$(our_pid)" || { echo "stop: 장부에 살아 있는 우리 PID 없음"; return 0; }
  taskkill.exe /PID "$p" /T /F >/dev/null 2>&1
  echo "stop: pid=$p 종료 요청"
  rm -f "$LOGD/pid.txt"
}

do_status() {
  echo "base=$BASE_WIN exe=$([ -f "$EXE" ] && echo 있음 || echo 없음) pwsh=$([ -f "$PWSH_DIR/pwsh.exe" ] && echo "$PWSH_VER" || echo 없음)"
  if [ -f "$CFG" ]; then
    echo "config: $(grep -E '^\s*(concurrent|shell|executor|builds_dir) *=' "$CFG" | tr -s ' ' | tr '\n' ';')"
  else
    echo "config: 없음"
  fi
  local p
  if p="$(our_pid)"; then echo "process: 실행 중 pid=$p"; else echo "process: 중지"; return 3; fi
}

do_autostart() {
  local sw="${1:-on}" su
  su="$(wslpath -u "$(cmd.exe /d /c "echo %APPDATA%" 2>/dev/null | tr -d '\r' | tail -1)\\Microsoft\\Windows\\Start Menu\\Programs\\Startup")"
  case "$sw" in
    on) printf '@echo off\r\nrem 별별UI CI 러너(xkxk) 로그온 자동 시작 — tools/runner_ctl.sh autostart off 로 지운다\r\nstart "" /min cmd /d /c "%s"\r\n' "$CMD_WIN" >"$su/xkxk-gitlab-runner.cmd"
        echo "autostart: on ($su/xkxk-gitlab-runner.cmd)" ;;
    off) rm -f "$su/xkxk-gitlab-runner.cmd"; echo "autostart: off" ;;
    *) echo "autostart on|off" >&2; return 2 ;;
  esac
}

case "${1:-}" in
  install) do_install ;;
  register) do_register "${2:-}" ;;
  start) do_start ;;
  stop) do_stop ;;
  status) do_status ;;
  autostart) do_autostart "${2:-on}" ;;
  -h|--help) usage ;;
  *) usage >&2; exit 2 ;;
esac
