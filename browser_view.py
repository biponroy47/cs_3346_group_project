"""Local browser display and controls for the existing Pygame renderer."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
from queue import Empty, Full, Queue
from threading import Lock, Thread
from time import monotonic


PAGE = b"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Truck parking simulator</title>
<style>
body{margin:0;background:#f0f0f0;color:#30363b;font:15px system-ui,sans-serif}
main{max-width:1100px;margin:20px auto;padding:0 16px}
header{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
h1{font-size:20px;margin:0 auto 0 0}button{padding:8px 14px;background:white;border:1px solid #b6bec6;border-radius:5px;cursor:pointer}
button:hover{background:#e7edf2}img{display:block;width:auto;height:auto;max-width:100%;max-height:calc(100vh - 170px);outline:none;margin:8px auto}
p{font-size:13px;color:#55616b;line-height:1.6}
</style><main><header><h1>Truck parking simulator</h1>
<button id="mode">Human / AI</button><button id="start">Enter: start / retry</button><button id="reset">Reset</button></header>
<img id="screen" width="960" height="720" tabindex="0" alt="Live truck simulation. Use the Human / AI button to switch modes, then Enter to start AI. In human mode use W A S D or arrow keys to drive, and Space to brake.">
<p>Choose a parking map and switch to AI, then press Enter. Orange truck: candidate preview while searching. Blue truck: actual driving.
<br>Human: W/S or up/down to drive, A/D or left/right to steer, Space to brake. AI: Space to pause. R resets. F2 switches mode.</p>
</main><script>
const screen=document.getElementById('screen');
const keys=new Set(['w','a','s','d','r','m','ArrowUp','ArrowDown','ArrowLeft','ArrowRight',' ','Enter','Escape','F2']);
const held=new Set();
let inputQueue=Promise.resolve();
function send(event){inputQueue=inputQueue.then(()=>fetch('/input',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(event),keepalive:true})).catch(()=>{});return inputQueue;}
function pulse(key){send({type:'keydown',key});send({type:'keyup',key});screen.focus();}
document.getElementById('mode').onclick=()=>pulse('F2');
document.getElementById('start').onclick=()=>pulse('Enter');
document.getElementById('reset').onclick=()=>pulse('r');
window.addEventListener('keydown',e=>{const key=e.key.length===1?e.key.toLowerCase():e.key;if(!keys.has(key))return;e.preventDefault();if(!held.has(key)){held.add(key);send({type:'keydown',key});}});
window.addEventListener('keyup',e=>{const key=e.key.length===1?e.key.toLowerCase():e.key;if(!keys.has(key))return;e.preventDefault();held.delete(key);send({type:'keyup',key});});
window.addEventListener('blur',()=>{held.clear();send({type:'blur'});});
window.addEventListener('focus',()=>send({type:'focus'}));
document.addEventListener('visibilitychange',()=>{if(document.hidden){held.clear();send({type:'blur'});}else send({type:'focus'});});
screen.onclick=e=>{const r=screen.getBoundingClientRect();send({type:'click',x:(e.clientX-r.left)*960/r.width,y:(e.clientY-r.top)*720/r.height});screen.focus();};
let previous;
async function refresh(){try{const response=await fetch('/frame.png',{cache:'no-store'});if(response.ok){const next=URL.createObjectURL(await response.blob());screen.src=next;if(previous)URL.revokeObjectURL(previous);previous=next;}}catch(error){}setTimeout(refresh,40);}
send({type:'focus'});refresh();
</script></html>"""


class BrowserView:
    def __init__(self, port=8765):
        self.events = Queue(maxsize=256)
        self.lock = Lock()
        self.frame = b""
        self.last_publish = 0.0
        view = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                path = self.path.split("?", 1)[0]
                if path == "/":
                    self.reply(200, "text/html; charset=utf-8", PAGE)
                elif path == "/frame.png":
                    with view.lock:
                        frame = view.frame
                    self.reply(200 if frame else 503, "image/png", frame)
                else:
                    self.reply(404, "text/plain", b"Not found")

            def do_POST(self):
                if self.path != "/input":
                    self.reply(404, "text/plain", b"Not found")
                    return
                if self.headers.get_content_type() != "application/json":
                    self.reply(415, "text/plain", b"JSON input required")
                    return
                try:
                    length = int(self.headers.get("Content-Length", 0))
                    if not 0 < length <= 2048:
                        raise ValueError("Invalid event size")
                    event = json.loads(self.rfile.read(length))
                    if not isinstance(event, dict) or event.get("type") not in (
                        "keydown", "keyup", "click", "focus", "blur"
                    ):
                        raise ValueError("Invalid event")
                    view.events.put_nowait(event)
                except (ValueError, Full):
                    self.reply(400, "text/plain", b"Invalid input")
                    return
                self.reply(204, "text/plain", b"")

            def reply(self, status, content_type, data):
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                try:
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.server.daemon_threads = True
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def drain_events(self):
        while True:
            try:
                yield self.events.get_nowait()
            except Empty:
                return

    def publish(self, screen):
        if monotonic() - self.last_publish < 1 / 24:
            return
        import pygame

        buffer = BytesIO()
        pygame.image.save(screen, buffer, "frame.png")
        with self.lock:
            self.frame = buffer.getvalue()
        self.last_publish = monotonic()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=1)
