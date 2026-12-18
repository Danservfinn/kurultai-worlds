"""Local offline study controls. Start explicitly with python -m app.generation8.studio DIR."""

import json
import secrets
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from kurultai_worlds.continuous import FEEDS, Company, audit, report

from .model import FIX, digest, encode


def create(root, request):
    """Accept only an explicit synthetic fixture, scoped input mask and local policy."""
    if (
        set(request) != {"id", "feeds", "variant", "revision", "fixture"}
        or request["fixture"] != "oak-city-air"
        or not request["revision"]
    ):
        raise ValueError("unsupported simulation")
    if (
        type(request["id"]) != str
        or not request["id"]
        or not set(request["feeds"]) <= FEEDS
    ):
        raise ValueError("invalid inputs")
    if request["variant"] and request["variant"] not in FIX["variants"]:
        raise ValueError("unknown variant")
    key = digest(request["id"])
    folder = Path(root) / key
    record = folder / "request.json"
    if folder.exists():
        if not record.exists() or record.read_text() != encode(request):
            raise ValueError("changed or incomplete request")
        if not (folder / "world.sqlite").exists():
            raise ValueError("missing study")
        return folder
    folder.mkdir(mode=0o700, parents=True)
    w = Company(
        folder / "world.sqlite", feeds=request["feeds"], variant=request["variant"]
    )
    w.close()
    record.write_text(encode(request))
    return folder


PAGE = """<!doctype html><meta charset="utf-8"><title>Oak City Air · Worlds</title>
<style>
body{max-width:850px;margin:6vh auto;background:#f4f6f4;color:#163a42;font:16px system-ui;padding:18px}
label{display:inline-block;background:white;padding:15px;margin:4px;border-radius:8px}
button,select{padding:12px;border-radius:8px;font:inherit;border:1px solid #cad8da}
button{background:#135749;color:white;cursor:pointer}button:disabled{opacity:.4}
iframe{width:100%;height:600px;border:0}small{letter-spacing:2px}
</style>
<small>WORLDS &nbsp; / &nbsp; SYNTHETIC ONLY</small><h1>Oak City Air</h1>
<p>Choose which feeds dispatch can see. Hidden events still happen.</p>
<fieldset style="border:0;padding:0" id="choices">FEED_LIST
<p><select aria-label="Condition" id="variant"><option value="">Routine authority</option>
<option value="owner_required">Owner exception</option><option value="no_consent">No contact consent</option>
<option value="control">Decline the rule</option><option value="no_match">Wrong part</option></select></p></fieldset>
<button id="create">Create company</button>
<button id="advance" disabled>Advance one day</button>
<button id="week" disabled>Advance 14 days</button>
<p id="status" aria-live="polite"></p><iframe sandbox="allow-scripts" title="Decision timeline"></iframe>
<script>
let id=crypto.randomUUID(), busy=false
async function send(days){
 if(busy)return
 busy=true
 const field=document.querySelector('#choices')
 const status=document.querySelector('#status')
 try{
 const request={id,feeds:[...document.querySelectorAll('input:checked')].map(x=>x.value),variant:document.querySelector('#variant').value,revision:'1',fixture:'oak-city-air'}
 const r=await fetch('/',{method:'POST',headers:{'X-Worlds':'SESSION'},body:JSON.stringify({request,days})})
 if(!r.ok)throw Error('Study held. Check the inputs.')
 const v=await r.json()
 field.disabled=true
 document.querySelector('#create').disabled=true
 document.querySelector('#advance').disabled=document.querySelector('#week').disabled=false
 status.textContent='Day '+v.day+' · '+v.folder
 document.querySelector('iframe').srcdoc=v.html
 }catch(e){status.textContent=e.message}finally{busy=false}
}
for(const [button,days] of [['create',0],['advance',1],['week',14]])document.getElementById(button).onclick=()=>send(days)
</script>"""


def server(root):
    token = secrets.token_hex(24)

    class Handler(BaseHTTPRequestHandler):
        def send(self, body, kind):
            self.send_response(200)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(body.encode())

        def allowed(self):
            return (
                self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"
                and self.path == "/"
            )

        def do_GET(self):
            if not self.allowed():
                return self.send_error(403)
            choices = "".join(
                f'<label><input type="checkbox" checked value="{k}"> {k}</label>'
                for k in sorted(FEEDS)
            )
            self.send(
                PAGE.replace("FEED_LIST", choices).replace("SESSION", token),
                "text/html",
            )

        def do_POST(self):
            if not self.allowed() or self.headers.get("X-Worlds") != token:
                return self.send_error(403)
            try:
                size = int(self.headers["Content-Length"])
                if not 0 < size <= 4096:
                    raise ValueError
                data = json.loads(self.rfile.read(size))
                days = data["days"]
                if type(days) != int or days not in (0, 1, 14):
                    raise ValueError
                folder = create(root, data["request"])
                w = Company(folder / "world.sqlite")
                try:
                    if days:
                        w.days(days)
                    with TemporaryDirectory() as tmp:
                        path = Path(tmp) / "timeline.html"
                        report(w, path)
                        self.send(
                            encode(
                                {
                                    "day": audit(w)["day"],
                                    "folder": folder.name,
                                    "html": path.read_text(),
                                }
                            ),
                            "application/json",
                        )
                finally:
                    w.close()
            except (KeyError, TypeError, ValueError):
                self.send_error(400)

    return HTTPServer(("127.0.0.1", 0), Handler)


if __name__ == "__main__":
    with server(Path(sys.argv[1])) as srv:
        print(f"http://127.0.0.1:{srv.server_port}/", flush=True)
        srv.serve_forever()
