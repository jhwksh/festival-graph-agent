"""데모 화면. python app.py → http://localhost:8765  (추가 설치 없음)"""
import html
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from agent import ask
from visualize import page

OUT = Path(__file__).parent / "output"
EXAMPLES = ["월요일에 갈 수 있는 궁은?", "오늘 갈 수 있는 박물관", "청계천 빛초롱축제 근처 맛집", "1월 15일에 하는 서울 축제"]


def render(q, day, graph):
    e = html.escape
    body = f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>그날 갈 수 있는 곳</title><style>body{{font-family:sans-serif;max-width:900px;margin:20px auto;padding:0 12px}}
input,select,button{{font-size:16px;padding:8px}}#q{{width:100%;box-sizing:border-box;margin-bottom:6px}}
pre{{white-space:pre-wrap;background:#fff7e6;padding:14px;border-radius:10px}}code{{display:block;margin:2px 0}}
iframe{{width:100%;height:480px;border:1px solid #ddd;border-radius:10px}}</style>
<h2>그날 갈 수 있는 곳 (축제·궁·박물관 그래프)</h2>
<form><input id="q" name="q" value="{e(q)}" placeholder="예: 월요일에 갈 수 있는 궁은?">
기준일 <input type="date" name="day" value="{day}">
<select name="graph"><option value="after">바꾼 뒤 그래프</option><option value="before"{" selected" if graph == "before" else ""}>바꾸기 전 그래프</option></select>
<button>물어보기</button></form>
<p>{" · ".join(f'<a href="/?q={e(x)}&day={day}&graph={graph}">{e(x)}</a>' for x in EXAMPLES)}</p>"""
    if q:
        out = ask(q, date.fromisoformat(day), graph, use_ai=True)
        triples = out["triples"]
        body += f"<h3>답</h3><small>질문 해석: {out['by']}</small><pre>{e(out['answer'])}</pre>"
        if triples:
            drawing = page(triples, "이번에 조회한 부분", "400px", out["results"])
            body += f'<h3>조회한 부분 그래프</h3><iframe srcdoc="{e(drawing)}"></iframe>'
            body += f"<h3>조회한 삼중항 {len(triples)}개</h3>" + "".join(f"<code>({e(h)}) -[{e(r)}]-> ({e(t)})</code>" for h, r, t in triples)
    return body + '<p><a href="/output/graph_before.html">전체 그래프: 전</a> · <a href="/output/graph_after.html">후</a></p>'


def respond(path, query):
    if path in ("/output/graph_before.html", "/output/graph_after.html"):
        return (OUT / path.rsplit("/", 1)[1]).read_text(encoding="utf-8")
    p = {k: v[0] for k, v in parse_qs(query).items()}
    try:
        day = date.fromisoformat(p.get("day", "")).isoformat()
    except ValueError:
        day = datetime.now(timezone(timedelta(hours=9))).date().isoformat()  # 서버가 어디 있어도 한국 날짜
    return render(p.get("q", "")[:200], day, "before" if p.get("graph") == "before" else "after")


def app(environ, start_response):
    """배포(Vercel)용 입구. 키 파일(.env)이 없으면 규칙으로만 답한다."""
    path = environ.get("PATH_INFO", "/")
    query = environ.get("QUERY_STRING", "")
    body = respond(path, query).encode("utf-8")
    start_response("200 OK", [("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(body)))])
    return [body]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        text = respond(url.path, url.query)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(text.encode("utf-8"))


if __name__ == "__main__":
    print("http://localhost:8765")
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
