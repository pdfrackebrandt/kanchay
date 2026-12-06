"""Build a self-contained offline HTML snapshot (home + demo) from the local server. Token never written to output."""
import base64, re, sys, urllib.request
from pathlib import Path
here = Path(__file__).parent; tok = Path(sys.argv[1]).read_text().strip(); out = sys.argv[2]
get = lambda p: urllib.request.urlopen(f"http://127.0.0.1:8765{p}{'&' if '?' in p else '?'}k={tok}").read().decode()
css = (here / "static/ds.css").read_text()
for f in ("carlito-latin.woff2", "carlito-latin-ext.woff2"):
    css = css.replace(f"vendor/fonts/{f}", "data:font/woff2;base64," + base64.b64encode((here / "static/vendor/fonts" / f).read_bytes()).decode())
def body(s): return s.split("<main class=fade>", 1)[1].split("</main>")[0]
h, d = get("/"), get("/demo")
layout = h.split("<style>")[1].split("</style>")[0]; top = h.split("<main", 1)[0].split("</style>", 1)[1]
html = (f"<!doctype html><html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Kanchay snapshot</title>"
        f"<style>{css}\n{layout}</style>{top}<main><p class=small>Offline snapshot. Buttons are display-only; open the local app to submit.</p>{body(h)}<hr id=demo style='border:0;border-top:1px solid var(--line);margin:var(--sp-7) 0'>{body(d).replace("<details class=card>","<details class=card open>")}</main></html>")
html = re.sub(r"href='/demo\?k=[^']*'", "href='#demo'", html); html = re.sub(r"\?k=[^'\"]*", "", html)
html = html.replace("<form ", "<form onsubmit='return false' ")
assert tok not in html; Path(out).write_text(html)
