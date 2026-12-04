"""Send a triangle through the installed GUI and verify the renderer receives its bytes."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic

model = b"v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n"
received = Event()
page = b"""<!doctype html><script>
addEventListener("message", async event => {
  if (event.source === parent && event.data.type === "imaginy:preview-load") {
    await fetch("/received", {method: "POST", body: event.data.buffer});
  }
});
parent.postMessage({type: "imaginy:preview-ready"}, "*");
</script>"""


class Renderer(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(page)

    def do_POST(self):
        data = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.send_response(204)
        self.end_headers()
        if self.path == "/received" and data == model:
            received.set()


with TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1", 0), Renderer) as server:
    path = Path(temp) / "triangle.obj"
    path.write_bytes(model)
    Thread(target=server.serve_forever, daemon=True).start()
    proc = subprocess.Popen([sys.argv[1], str(path), "--url", f"http://127.0.0.1:{server.server_port}/"])
    try:
        deadline = monotonic() + 75
        while not received.wait(.5):
            if proc.poll() is not None or monotonic() >= deadline:
                raise RuntimeError(f"Installed renderer failed to receive the model. Exit code {proc.poll()}")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        server.shutdown()
