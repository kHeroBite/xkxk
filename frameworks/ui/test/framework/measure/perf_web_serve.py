# PERF-05 압축 전송 측정용 127.0.0.1 정적 서버 — Accept-Encoding 에 맞춰 사전 압축본(.br > .gz)을 Content-Encoding 으로 보낸다(D-93)
"""
perf_budget_web.py --part perf05 가 perf_budget_web_perf05.serve 를 거쳐 쓴다(직접 실행하지 않는다). 자기시험은 perf_budget_web_selftest.py 에 있다.
근거: PERF-05 정의 "브라우저 첫 화면(압축 전송)" — plan/04_기술스택/03_PoC_UI_합격기준_Mars실측.md 87행, Pd:plan/05_아키텍처/02_성능_최적화.md 35·47행.
공용 서버 perf_alt_hosts_lib._serve(무압축, 상대 web_startup_ms·PERF-12 rel 용)는 그대로 둔다. 이 서버는 PERF-05 절대 모드에서만 쓴다.
동작
  root.path     : 지금 보낼 번들 wwwroot(회차마다 바꾼다). 없으면 404.
  root.compress : True(기본) = 요청의 Accept-Encoding 이 허용하고 같은 이름 .br/.gz 가 있으면 그 파일을 Content-Encoding 과 함께 보낸다.
                  False = 무압축(참고 측정용). 어느 쪽이든 Content-Type 은 원본 확장자 기준이고 Vary: Accept-Encoding 을 붙인다.
압축이 실제로 쓰였는지는 서버가 아니라 브라우저가 받은 Content-Encoding(CDP Network.responseReceived)으로 판정한다(perf_budget_web_perf05).
"""
import http.server
import os
import posixpath
import threading
import urllib.parse

BIND = "127.0.0.1"
FORBIDDEN_PORTS = (5180, 5220, 5242, 5791)
ENCODINGS = (("br", ".br"), ("gzip", ".gz"))  # 우선순위 순
TYPES = {".wasm": "application/wasm", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
         ".dat": "application/octet-stream", ".html": "text/html; charset=utf-8", ".ico": "image/x-icon", ".png": "image/png",
         ".webmanifest": "application/manifest+json", ".css": "text/css", ".map": "application/json", ".txt": "text/plain; charset=utf-8"}


def accepted(header):
    """Accept-Encoding 값 → q>0 인 코딩 이름 집합(소문자). 형식이 깨진 q 는 1 로 본다."""
    out = set()
    for part in (header or "").split(","):
        bits = [b.strip() for b in part.split(";")]
        name = bits[0].lower()
        if not name:
            continue
        q = 1.0
        for b in bits[1:]:
            if b.lower().startswith("q="):
                try:
                    q = float(b[2:])
                except ValueError:
                    q = 1.0
        if q > 0:
            out.add(name)
    return out


def resolve(root_path, url_path, exists=os.path.isfile):
    """URL 경로 → 번들 안 파일 경로 또는 None. '..'·쿼리·조각은 버리고, 빈 경로·폴더는 index.html 이다."""
    if not root_path:
        return None
    p = urllib.parse.unquote(url_path.split("?", 1)[0].split("#", 1)[0])
    parts = [x for x in posixpath.normpath(p).split("/") if x and x not in (".", "..")]
    path = os.path.join(root_path, *parts) if parts else os.path.join(root_path, "index.html")
    if not exists(path) and exists(os.path.join(path, "index.html")):
        path = os.path.join(path, "index.html")
    return path if exists(path) else None


def plan_response(root_path, url_path, accept, compress, exists=os.path.isfile):
    """(보낼 파일, Content-Encoding 또는 None, Content-Type) 또는 None(404). 순수 함수 — 자기시험이 그대로 부른다."""
    path = resolve(root_path, url_path, exists)
    if path is None:
        return None
    ctype = TYPES.get(os.path.splitext(path)[1].lower(), "application/octet-stream")
    if compress:
        acc = accepted(accept)
        for enc, ext in ENCODINGS:
            if enc in acc and exists(path + ext):
                return path + ext, enc, ctype
    return path, None, ctype


def _handler(root):
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, body):
            plan = plan_response(root.path, self.path, self.headers.get("Accept-Encoding"), getattr(root, "compress", True))
            if plan is None:
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            path, enc, ctype = plan
            with open(path, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Vary", "Accept-Encoding")
            if enc:
                self.send_header("Content-Encoding", enc)
            self.end_headers()
            if body:
                try:
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):  # 헤드리스 브라우저가 먼저 닫는 경우
                    pass

        def do_GET(self):
            self._send(True)

        def do_HEAD(self):
            self._send(False)

    return H


def serve(port, root):
    """127.0.0.1:port 에 서버를 띄워 돌려준다(데몬 스레드). 금지 포트는 ValueError(측정기가 INVALID 로 기록)."""
    if int(port) in FORBIDDEN_PORTS:
        raise ValueError("금지 포트 %s" % port)
    if not hasattr(root, "compress"):
        root.compress = True
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    srv = http.server.ThreadingHTTPServer((BIND, int(port)), _handler(root))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
