"""OBS Browser Source server (Pro): local-only HTTP overlay.

OBS adds http://127.0.0.1:8766/ as a Browser Source; the page polls
/state.json. Everything stays on localhost — keystrokes never leave the PC.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PAGE = """<!doctype html><meta charset=utf-8><title>KeyForge overlay</title>
<style>body{margin:0;background:transparent;font-family:system-ui,sans-serif;
overflow:hidden}#row{position:absolute;bottom:24px;left:0;right:0;display:flex;
gap:10px;justify-content:center}.pill{padding:12px 20px;border-radius:14px;
font-weight:800;font-size:30px;box-shadow:0 6px 0 rgba(0,0,0,.55),
0 14px 28px rgba(0,0,0,.45);animation:pop .18s ease-out;position:relative}
.cap{display:block;font-size:15px;font-weight:600;opacity:.85;text-align:center}
@keyframes pop{from{transform:scale(.6);opacity:0}to{transform:scale(1);opacity:1}}
#apm{position:absolute;top:14px;right:18px;font-weight:800;font-size:22px;
text-shadow:0 2px 8px #000}
.glass{background-image:linear-gradient(135deg,rgba(255,255,255,.55),
rgba(255,255,255,.08) 45%,rgba(255,255,255,.3))!important;
backdrop-filter:blur(6px)}
.solid{box-shadow:0 7px 0 rgba(0,0,0,.85)}
.isometric{transform:skewY(-2deg);box-shadow:8px 8px 0 rgba(0,0,0,.5),
16px 16px 24px rgba(0,0,0,.4)}
.realistic,.pastel{background-image:linear-gradient(180deg,
rgba(255,255,255,.28),rgba(255,255,255,0) 45%,rgba(0,0,0,.22))}
.vintage,.typewriter{font-family:Georgia,serif;
background-image:radial-gradient(rgba(90,60,20,.25) 1px,transparent 1.4px),
linear-gradient(180deg,rgba(255,255,255,.35),rgba(120,80,30,.18));
background-size:9px 9px,100% 100%}
.typewriter{border-radius:999px}
.carbon{background-image:repeating-linear-gradient(45deg,
rgba(255,255,255,.14) 0 3px,transparent 3px 7px),
repeating-linear-gradient(-45deg,rgba(0,0,0,.5) 0 3px,transparent 3px 7px)}
.metal{background-image:repeating-linear-gradient(180deg,
rgba(255,255,255,.25) 0 1px,transparent 1px 3px),
linear-gradient(180deg,rgba(255,255,255,.35),rgba(0,0,0,.25))}
.wood{background-image:repeating-radial-gradient(ellipse at 20% 50%,
rgba(0,0,0,.28) 0 2px,transparent 2px 11px),
linear-gradient(180deg,rgba(255,200,140,.25),rgba(0,0,0,.25))}
.marble{background-image:linear-gradient(115deg,transparent 42%,
rgba(100,116,139,.45) 43%,transparent 45%),
linear-gradient(65deg,transparent 62%,rgba(100,116,139,.35) 63%,transparent 65%)}
.leather{background-image:radial-gradient(rgba(0,0,0,.35) 1px,transparent 1.5px);
background-size:6px 6px;outline:2px dashed rgba(255,220,180,.55);
outline-offset:-7px}</style>
<div id=apm></div><div id=row></div><script>
async function tick(){try{const s=await(await fetch('/state.json')).json();
const t=s.theme,m=s.material||'flat';
document.getElementById('row').innerHTML=s.pills.map(p=>
`<div class="pill ${m}" style="background-color:${p.modifier?t[4]:t[1]};
color:${p.modifier&&m==='isometric'?'#fff':t[2]};
border:2px solid ${t[5]}">${p.label}${p.caption?
`<span class=cap>${p.caption}</span>`:''}</div>`).join('');
document.getElementById('apm').textContent=s.show_apm?('APM '+s.apm):'';
document.getElementById('apm').style.color=t[3];}catch(e){}
setTimeout(tick,90)}tick();</script>"""


class ObsServer:
    def __init__(self, state_fn, port: int = 8766):
        self.state_fn = state_fn
        self.port = port
        self._srv = None
        self._thread = None

    @property
    def running(self) -> bool:
        return self._srv is not None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/"

    def start(self) -> str:
        if self.running:
            return self.url
        state_fn = self.state_fn

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                if self.path.startswith("/state.json"):
                    body = json.dumps(state_fn()).encode()
                    ctype = "application/json"
                else:
                    body, ctype = PAGE.encode(), "text/html; charset=utf-8"
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):  # keep console clean
                pass

        self._srv = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        self._thread = threading.Thread(target=self._srv.serve_forever, daemon=True)
        self._thread.start()
        return self.url

    def stop(self) -> None:
        if self._srv:
            self._srv.shutdown()
            self._srv = None
