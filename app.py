"""Local web UI. Run: .venv/bin/python app.py  (opens http://127.0.0.1:8765)"""
import base64, html, io, sys, threading, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
import names

Y0, Y1 = names.year_range()

PAGE = """<!doctype html><html lang="zh"><meta charset="utf-8"><title>Baby Names Explorer</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{{font:15px/1.5 -apple-system,system-ui,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px;color:#1f2328}}
h1{{font-size:21px;margin:0 0 4px}} .mut{{color:#6b7280}}
form{{background:#f6f8fa;border:1px solid #e5e7eb;border-radius:8px;padding:12px;margin:12px 0}}
form label{{margin-right:12px;white-space:nowrap}}
input,select{{padding:5px 7px;border:1px solid #d1d5db;border-radius:6px;font:inherit}}
input[type=number]{{width:80px}} button{{padding:6px 16px;background:#2563eb;color:#fff;border:0;border-radius:6px;font:inherit;cursor:pointer}}
nav a{{display:inline-block;padding:6px 14px;border:1px solid #e5e7eb;border-bottom:0;border-radius:6px 6px 0 0;text-decoration:none;color:#1f2328;background:#f6f8fa}}
nav a.on{{background:#1f2328;color:#fff}} img{{max-width:100%;border:1px solid #e5e7eb;border-radius:6px}}
.err{{color:#b91c1c}}
</style>
<h1>Baby Names Explorer</h1><div class="mut">美国社保局 SSA 数据 · {y0}–{y1}</div>
<nav><a href="/?mode=trend" class="{ct}">名字趋势</a><a href="/?mode=top" class="{cp}">年度热门榜</a></nav>
{form}{body}"""

SEL = lambda cur, opts: "".join(f'<option value="{k}"{" selected" if k == cur else ""}>{v}</option>' for k, v in opts)
SEXOPT = [("B", "男+女"), ("F", "女"), ("M", "男")]


def png(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130)
    return f'<img src="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}">'


def render(a):
    g = lambda k, d: a.get(k, [d])[0]
    mode = g("mode", "trend")
    body = ""
    if mode == "top":
        y0, y1 = g("from", str(Y1)), g("to", g("from", str(Y1)))
        sex, n = g("sex", "F"), g("n", "20")
        form = f"""<form>
<input type=hidden name=mode value=top>
<label>性别 <select name=sex>{SEL(sex, SEXOPT[1:] + SEXOPT[:1])}</select></label>
<label>从 <input type=number name=from value="{html.escape(y0)}" min={Y0} max={Y1}></label>
<label>到 <input type=number name=to value="{html.escape(y1)}" min={Y0} max={Y1}></label>
<label>前 <input type=number name=n value="{html.escape(n)}" min=1 max=100> 名</label>
<button>查询</button> <span class="mut">起止同年 = 单年榜单;不同 = 区间累计</span></form>"""
        try:
            fig, _ = names.top_fig(int(y0), int(y1), sex if sex in names.SEX else "F", max(1, min(int(n), 100)))
            body = png(fig)
        except ValueError as e:
            body = f'<p class="err">{html.escape(str(e))}</p>'
    else:
        nm, sex = g("names", "Emma, Olivia, Sophia"), g("sex", "B")
        metric, y0, y1 = g("metric", "count"), g("from", str(Y0)), g("to", str(Y1))
        form = f"""<form>
<input type=hidden name=mode value=trend>
<label>名字 <input name=names size=34 value="{html.escape(nm)}" placeholder="逗号分隔,最多 8 个"></label>
<label>性别 <select name=sex>{SEL(sex, SEXOPT)}</select></label>
<label>指标 <select name=metric>{SEL(metric, [("count", "出生人数"), ("per_million", "每百万新生儿占比"), ("rank", "排名(需选单一性别)")])}</select></label>
<label>从 <input type=number name=from value="{html.escape(y0)}" min={Y0} max={Y1}></label>
<label>到 <input type=number name=to value="{html.escape(y1)}" min={Y0} max={Y1}></label>
<button>查询</button></form>"""
        try:
            lst = [x.strip() for x in nm.split(",") if x.strip()][:8]
            if sex not in names.SEX or metric not in names.LABEL:
                raise ValueError("bad parameter")
            fig, notes = names.trend_fig(lst, sex, metric, int(y0), int(y1))
            body = png(fig) + "<ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in notes) + "</ul>"
        except ValueError as e:
            body = f'<p class="err">{html.escape(str(e))}</p>'
    return PAGE.format(y0=Y0, y1=Y1, ct="on" if mode != "top" else "", cp="on" if mode == "top" else "",
                       form=form, body=body)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlparse(self.path)
        if u.path != "/":
            self.send_error(404)
            return
        b = render(parse_qs(u.query)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    srv = HTTPServer(("127.0.0.1", port), H)  # single-threaded: matplotlib-safe
    url = f"http://127.0.0.1:{port}/"
    print("Serving", url, "(Ctrl+C to stop)")
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    srv.serve_forever()
