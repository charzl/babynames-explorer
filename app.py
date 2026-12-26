"""Local web UI. Run: .venv/bin/python app.py  (opens http://127.0.0.1:8765)"""
import base64, html, io, sys, threading, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs, urlencode
import names
import profiles
import profile_ui
import name_lookup
import tag_ui

Y0, Y1 = names.year_range()
profiles.initialize(names.DB)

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
a{{color:#1d4ed8;text-underline-offset:3px}} h2{{font-size:18px;margin:0 0 14px}} h3{{font-size:15px;margin:12px 0 6px}}
.panel{{border:1px solid #e5e7eb;border-radius:12px;padding:20px;margin:18px 0;background:#fff}}
.profile-intro{{background:#f8faff;border-color:#dbe4f6}} .eyebrow{{font-size:11px;letter-spacing:2px;color:#64748b;margin:0}}
.profile-name{{font-size:38px;letter-spacing:-1px;margin:4px 0 8px}} .summary{{font-size:17px;max-width:760px}}
.badge{{display:inline-block;font-size:12px;border-radius:20px;padding:3px 9px;background:#eef2ff;color:#4338ca}}
.uncertain{{background:#fff7ed;color:#9a3412}} .small{{font-size:12px}} .section-head{{display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap}}
.origin-grid,.stats-grid{{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(200px,1fr))}}
.origin{{border-left:3px solid #bfdbfe;padding-left:15px}} .meaning{{font-weight:600;font-size:18px}}
.stat{{border-radius:9px;background:#f6f8fb;padding:16px}} .stat strong{{display:block;font-size:27px;color:#1e3a8a;margin:8px 0}}
.stat strong.stat-text{{font-size:17px}} .stat small{{font-size:13px;font-weight:400}}
.source{{font-size:12px;margin-left:8px;white-space:nowrap}}
.relationship-summary{{background:#eef2ff;border-radius:8px;padding:12px;font-size:16px}}
.relationship-grid{{display:grid;gap:18px;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr))}}
.relationship-group{{min-width:0}} .relationship-group h3{{color:#334155;border-bottom:1px solid #e2e8f0;padding-bottom:8px}}
.relationship-list{{list-style:none;padding:0}} .relationship-list li{{padding:10px 0;border-bottom:1px solid #f1f5f9}}
.relationship-list p{{margin:0 0 6px;overflow-wrap:anywhere}} .relationship-sources .source:first-child{{margin-left:0}}
.name-chips{{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}} .name-chips .name-link{{padding:5px 11px;background:#eff6ff;border-radius:20px;text-decoration:none}}
.online-entry{{border-left:3px solid #c7d2fe;padding-left:15px;overflow-wrap:anywhere}} .notice{{background:#eff6ff;color:#1e40af;padding:10px;border-radius:6px}}
.profile-search{{display:flex;gap:12px;align-items:center;flex-wrap:wrap}} .profile-search label{{margin:0}}
.sources li{{margin:8px 0}} table{{width:100%;border-collapse:collapse;margin-top:14px}} th,td{{padding:9px;text-align:left;border-bottom:1px solid #e5e7eb}}
summary{{cursor:pointer}} button:disabled{{opacity:.6;cursor:wait}}
.tag-badges{{display:flex;flex-wrap:wrap;gap:7px;margin:12px 0}}
.tag-badge{{display:inline-block;border:1px solid #dbeafe;border-radius:20px;padding:3px 10px;background:#eff6ff;color:#1e40af;font-size:12px;text-decoration:none}}
.tag-badge:hover{{text-decoration:underline;border-color:#93c5fd}} .tag-language{{background:#ecfdf5;border-color:#d1fae5;color:#065f46}}
.tag-form{{background:#f5f3ff;border-color:#ede9fe;color:#5b21b6}} .tag-research{{background:#fff7ed;border-color:#ffedd5;color:#9a3412}}
.tag-evidence{{font-size:12px;color:#64748b;margin-top:12px}} .tag-evidence li{{margin:8px 0}}
.tag-group{{border:0;border-top:1px solid #e2e8f0;padding:10px 0;margin:10px 0;min-width:0}}
.tag-group legend{{font-size:13px;font-weight:600;padding-right:10px;color:#475569}} .tag-options{{display:flex;flex-wrap:wrap;gap:8px}}
.tag-choice{{display:inline-flex;gap:6px;align-items:center;padding:6px 9px;border:1px solid #e2e8f0;border-radius:7px;background:white;margin:0!important}}
.tag-choice:has(input:checked){{border-color:#2563eb;background:#eff6ff}} .tag-choice input{{accent-color:#2563eb}}
.tag-exclude{{margin:12px 0;padding:10px;border:1px dashed #cbd5e1;border-radius:7px}}
.filter-controls{{display:flex;flex-wrap:wrap;align-items:center;gap:12px;margin-top:16px}} .filter-controls label{{margin:0}}
.name-results{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr));gap:16px}}
.name-result{{margin:0;display:flex;flex-direction:column}} .name-result h3{{font-size:22px;margin-top:0}} .name-result h3 a{{text-decoration:none}}
.name-result>p{{margin:4px 0 12px}} .pagination{{display:flex;gap:15px;align-items:center;justify-content:center;margin:20px 0}}
@media(max-width:600px){{.panel{{padding:16px}} .profile-search input{{max-width:210px}} .profile-name{{font-size:32px}}}}
</style>
<h1>Baby Names Explorer</h1><div class="mut">美国社保局 SSA 数据 · {y0}–{y1}</div>
<nav><a href="/?mode=trend" class="{ct}">名字趋势</a><a href="/?mode=top" class="{cp}">年度热门榜</a><a href="/?mode=profile" class="{cd}">名字档案</a><a href="/?mode=tags" class="{cl}">标签选名</a></nav>
<main>{form}{body}</main>"""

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
    if mode == 'tags':
        form, body = tag_ui.render(a)
    elif mode == 'profile':
        form, body = profile_ui.render(a, png)
    elif mode == "top":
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
            rows = names.top_rows(int(y0), int(y1), sex if sex in names.SEX else 'F', max(1, min(int(n), 100)))
            body += '<h2 style="margin-top:20px">点选名字，查看来源与含义</h2><table><thead><tr><th>序号</th><th>名字档案</th><th>性别</th><th>累计出生人数</th></tr></thead><tbody>'
            body += ''.join(f'<tr><td>{i+1}</td><td>{profile_ui.name_link(r[0], r[1])}</td><td>{"女" if r[1] == "F" else "男"}</td><td>{r[2]:,}</td></tr>' for i, r in enumerate(rows)) + '</tbody></table>'
        except ValueError as e:
            body = f'<p class="err">{html.escape(str(e))}</p>'
    else:
        nm, sex = g("names", "Emma, Olivia, Sophia"), g("sex", "B")
        metric, y0, y1 = g("metric", "count"), g("from", str(Y0)), g("to", str(Y1))
        if metric == 'per_million':
            metric = 'percent'
        form = f"""<form>
<input type=hidden name=mode value=trend>
<label>名字 <input name=names size=34 value="{html.escape(nm)}" placeholder="逗号分隔,最多 8 个"></label>
<label>性别 <select name=sex>{SEL(sex, SEXOPT)}</select></label>
<label>指标 <select name=metric>{SEL(metric, [("count", "出生人数"), ("percent", "出生占比（%）"), ("rank", "排名(需选单一性别)")])}</select></label>
<label>从 <input type=number name=from value="{html.escape(y0)}" min={Y0} max={Y1}></label>
<label>到 <input type=number name=to value="{html.escape(y1)}" min={Y0} max={Y1}></label>
<button>查询</button></form>"""
        try:
            lst = [x.strip() for x in nm.split(",") if x.strip()][:8]
            if sex not in names.SEX or metric not in names.LABEL:
                raise ValueError("bad parameter")
            fig, notes = names.trend_fig(lst, sex, metric, int(y0), int(y1))
            body = png(fig) + "<ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in notes) + "</ul>"
            body += '<p class="mut">查看名字的来源、含义与典故：</p><div class="name-chips">' + ''.join(profile_ui.name_link(n, sex) for n in lst) + '</div>'
        except ValueError as e:
            body = f'<p class="err">{html.escape(str(e))}</p>'
    return PAGE.format(y0=Y0, y1=Y1, ct="on" if mode not in ('top', 'profile', 'tags') else "", cp="on" if mode == "top" else "", cd='on' if mode == 'profile' else '', cl='on' if mode == 'tags' else '',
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

    def do_POST(self):
        if urlparse(self.path).path != '/lookup':
            self.send_error(404)
            return
        # Browsing a dossier is offline. Only an explicit same-site form submission
        # may contact the dictionary or modify its cache.
        origin = self.headers.get('Origin')
        if (origin and origin != 'http://' + self.headers.get('Host', '')) or self.headers.get('Sec-Fetch-Site') == 'cross-site':
            self.send_error(403)
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 4096:
                raise ValueError('Invalid form length')
            a = parse_qs(self.rfile.read(length).decode('utf-8'))
            name = profiles.clean_name(a.get('name', [''])[0])
            sex = a.get('sex', ['B'])[0]
            if sex not in names.SEX:
                raise ValueError('Invalid sex')
        except (ValueError, UnicodeError):
            self.send_error(400)
            return
        status = name_lookup.lookup_and_cache(names.DB, name, force=a.get('force', ['0'])[0] == '1')
        self.send_response(303)
        self.send_header('Location', '/?' + urlencode({'mode': 'profile', 'name': name, 'sex': sex, 'lookup': status}) + '#online')
        self.send_header('Content-Length', '0')
        self.end_headers()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    srv = HTTPServer(("127.0.0.1", port), H)  # single-threaded: matplotlib-safe
    url = f"http://127.0.0.1:{port}/"
    print("Serving", url, "(Ctrl+C to stop)")
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    srv.serve_forever()
