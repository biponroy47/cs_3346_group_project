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
*{box-sizing:border-box}body{margin:0;background:#e9eef5;color:#1e2c3d;font:14px -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
main{max-width:1268px;margin:16px auto;padding:0 24px}
header{display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:0 4px 12px}
.brand{margin-right:auto}.eyebrow{display:block;font-size:10px;font-weight:700;letter-spacing:.16em;color:#1c855b;margin-bottom:3px}
h1{font-size:20px;font-weight:650;letter-spacing:-.5px;margin:0}.mode-hint{color:#687889;font-size:12px;margin-right:8px}
button{padding:9px 15px;background:#fff;color:#27394d;border:1px solid #d2dce8;border-radius:8px;font:inherit;font-weight:550;cursor:pointer;box-shadow:0 1px 2px #1e2c3d08}
button:first-of-type{background:#1c855b;border-color:#1c855b;color:white}button:hover{filter:brightness(.96)}button:focus-visible{outline:3px solid #86c7af;outline-offset:3px}
img{display:block;width:auto;height:auto;max-width:100%;max-height:calc(100vh - 130px);outline:none;margin:0 auto;border-radius:12px;box-shadow:0 12px 36px #1e2c3d12;touch-action:none;user-select:none}
p{display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;font-size:11px;color:#687889;margin:10px 4px;line-height:1.5}.legend{display:inline-flex;gap:6px;align-items:center}.dot{width:7px;height:7px;border-radius:50%;display:inline-block}.blue{background:#3c82ba}.orange{background:#e69442}
@media(max-width:700px){main{padding:0 10px;margin:10px auto}.mode-hint{display:none}h1{font-size:17px}button{padding:7px 9px;font-size:12px}}
</style><main><header><div class="brand"><span class="eyebrow">CS3346 / PARKING LAB</span><h1>Truck parking simulator</h1></div>
<span class="mode-hint">Shift: Human / AI</span><button id="start">Start / retry <span aria-hidden="true">&#8629;</span></button><button id="reset">Reset</button></header>
<img id="screen" width="1220" height="740" tabindex="0" draggable="false" alt="Live truck simulation. Shift switches Human / AI; Enter starts AI or resets a result. WASD drives, arrows browse maps and categories, Space brakes or pauses AI. Map categories and a draggable scrollbar are on the right; a keyboard guide is along the bottom.">
<p><span class="legend"><i class="dot blue"></i>Actual truck <i class="dot orange"></i>AI routes &middot; latest is brightest</span><span>Successful times are saved per map &middot; AI planning is measured separately</span></p>
</main><script>
const screen=document.getElementById('screen');
const keys=new Set(['w','a','s','d','r','h','ArrowUp','ArrowDown','ArrowLeft','ArrowRight',' ','Enter','Escape','F2','Shift']);
const held=new Set();
let inputQueue=Promise.resolve();
function send(event){inputQueue=inputQueue.then(()=>fetch('/input',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(event),keepalive:true})).catch(()=>{});return inputQueue;}
function pulse(key){send({type:'keydown',key});send({type:'keyup',key});screen.focus();}
document.getElementById('start').onclick=()=>pulse('Enter');
document.getElementById('reset').onclick=()=>pulse('r');
window.addEventListener('keydown',e=>{const key=e.key.length===1?e.key.toLowerCase():e.key;if(!keys.has(key))return;e.preventDefault();if(!held.has(key)){held.add(key);send({type:'keydown',key});}});
window.addEventListener('keyup',e=>{const key=e.key.length===1?e.key.toLowerCase():e.key;if(!keys.has(key))return;e.preventDefault();held.delete(key);send({type:'keyup',key});});
window.addEventListener('blur',()=>{held.clear();send({type:'blur'});});
window.addEventListener('focus',()=>send({type:'focus'}));
document.addEventListener('visibilitychange',()=>{if(document.hidden){held.clear();send({type:'blur'});}else send({type:'focus'});});
function position(e){const r=screen.getBoundingClientRect();return {x:(e.clientX-r.left)*screen.naturalWidth/r.width,y:(e.clientY-r.top)*screen.naturalHeight/r.height};}
let pointerActive=false,dragged=false,origin=null,pendingMove=null,moveFrame=0;
function flushMove(){moveFrame=0;if(pendingMove){send({type:'pointermove',...pendingMove});pendingMove=null;}}
screen.addEventListener('pointerdown',e=>{if(e.button!==0)return;pointerActive=true;dragged=false;origin=position(e);screen.setPointerCapture(e.pointerId);send({type:'pointerdown',...origin});screen.focus();});
screen.addEventListener('pointermove',e=>{if(!pointerActive)return;const p=position(e);if(Math.hypot(p.x-origin.x,p.y-origin.y)>3)dragged=true;pendingMove=p;if(!moveFrame)moveFrame=requestAnimationFrame(flushMove);});
function endPointer(e){if(!pointerActive)return;pendingMove=position(e);if(moveFrame)cancelAnimationFrame(moveFrame);flushMove();pointerActive=false;send({type:'pointerup',...position(e)});}
screen.addEventListener('pointerup',endPointer);
screen.addEventListener('pointercancel',endPointer);
screen.addEventListener('lostpointercapture',e=>{if(pointerActive)endPointer(e);});
screen.onclick=e=>{if(!dragged)send({type:'click',...position(e)});dragged=false;screen.focus();};
screen.addEventListener('wheel',e=>{e.preventDefault();const r=screen.getBoundingClientRect();send({type:'wheel',x:(e.clientX-r.left)*screen.naturalWidth/r.width,dy:e.deltaY});},{passive:false});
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
                        "keydown", "keyup", "click", "wheel", "focus", "blur",
                        "pointerdown", "pointermove", "pointerup"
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
