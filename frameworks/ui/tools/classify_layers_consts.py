# 클라이언트 소스 계층 분류기의 상수·정규식 표 — classify_layers.py 가 가져다 쓴다(B24-3 에서 300줄 상한 때문에 분리)
"""classify_layers.py 전용 상수 모듈이다. 단독 실행하지 않는다. 스캔 루트·프로젝트 이름·C#·axaml 파싱 정규식을 둔다."""
import re

SRC, ROOTS, TESTBED = "src", ("src", "testbed", "mcp"), "xkxk.frameworks.ui.testbed"  # 시험대는 src 밖 testbed/, MCP 도구는 mcp/ 에 있다
MCP = "xkxk.frameworks.ui.mcp"  # MCP 도구 프로젝트(B24-3, a21 §6) — Tool 층
HOSTS = ("xkxk.frameworks.ui.hosting.desktop", "xkxk.frameworks.ui.hosting.browser", "xkxk.frameworks.ui.hosting.android")
SHELL = "xkxk.frameworks.ui.shell"
FIXED = {"xkxk.frameworks.ui": "Ui", "xkxk.frameworks.ui.views": "Views", "xkxk.frameworks.ui.data": "Data"}
SKIP = {"bin", "obj", ".vs", "node_modules", "__pycache__"}
TOKEN = re.compile(r"(?s)@\"(?:[^\"]|\"\")*\"|\"\"\".*?\"\"\"|\$@?\"|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])+'|//[^\n]*|/\*.*?\*/")
DECL = re.compile(r"\b(class|struct|interface|enum|record(?:\s+(?:struct|class))?|delegate\s+[\w<>\[\],\s?.]+?)\s+([A-Z_]\w*)")
ACCESS = re.compile(r"\b(public|internal|private|protected)\b")
USING = re.compile(r"^\s*(?:global\s+)?using\s+(static\s+)?(?:(\w+)\s*=\s*)?([\w.]+)\s*;", re.M)
NS = re.compile(r"^\s*namespace\s+([\w.]+)", re.M)
IDENT = re.compile(r"[A-Za-z_]\w*")
XMLNS = re.compile(r"xmlns:(\w+)=\"using:([\w.]+)")
XCLASS = re.compile(r"x:Class=\"([\w.]+)\"")
XAML_COMMENT = re.compile(r"(?s)<!--.*?-->")
AVARES = re.compile(r"avares://([\w.]+)/([\w./#-]*)")
LINE_COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)
DEP_PATTERNS = {"avalonia": re.compile(r"\bAvalonia\b"), "dock_model": re.compile(r"\bDock\.Model\b"), "dock_avalonia": re.compile(r"\bDock\.(Avalonia|Settings)\b")}
