"""Optional loopback preview for browser-first pairing. No telemetry proxy."""
import asyncio
import mimetypes
import re
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from windows_discovery import windows_discovery


class JoinWindow:
    """One pending request, consumed by the relay only between idle polls."""
    def __init__(self):
        self.requested = threading.Event()
        self.finished = threading.Event()
        self.state = "offline"
        self.deadline = 0

    def request(self):
        if self.state != "online" or self.requested.is_set():
            return False
        self.finished.clear()
        self.deadline = time.monotonic() + 5
        self.requested.set()
        return True

    def take(self, idle):
        if not self.requested.is_set():
            return False
        if time.monotonic() >= self.deadline or self.finished.is_set():
            self.requested.clear()
            return False
        if not idle:
            return False
        self.state = "opening"
        self.requested.clear()
        return True

    async def wait_for_browser(self, stop):
        try:
            await asyncio.sleep(1)
            with windows_discovery(True):
                self.state = "choose"
                end = time.monotonic() + 60
                while time.monotonic() < end and not (self.finished.is_set() or stop.exists()):
                    await asyncio.sleep(.2)
        finally:
            self.state = "joining"


def handler_for(root, window):
    # Only the compiled admin app is served. No user-supplied file paths or
    # arbitrary commands. Do not expose device information or backend tokens.
    html = (root / "index.html").read_bytes().replace(
        b"</head>", b'<meta name="vp-join" content="1"></head>')
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send(self, code, body=b"", mime="text/plain"):
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "frame-ancestors 'none'; connect-src 'self'")
            self.end_headers()
            self.wfile.write(body)

        def local(self):
            return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

        def do_GET(self):
            if not self.local():
                return self.send(403)
            if self.path == "/_watch/state":
                return self.send(200, window.state.encode("ascii"))
            if re.fullmatch(r"/assets/[\w.-]+\.(?:js|css|svg|png|webp|woff2?)", self.path):
                path = (root / self.path[1:]).resolve()
                if not path.is_relative_to(root) or not path.is_file():
                    return self.send(404)
                mime = "text/javascript" if path.suffix == ".js" else mimetypes.guess_type(path)[0]
                return self.send(200, path.read_bytes(), mime or "application/octet-stream")
            if self.path.startswith(("/assets/", "/_watch/", "/api/")):
                return self.send(404)
            return self.send(200, html, "text/html;charset=utf-8")

        def do_POST(self):
            if (not self.local() or self.headers.get("X-VelaPet-Join") != "1"
                    or self.headers.get("Origin") != "http://" + self.headers["Host"]
                    or self.headers.get("Content-Length", "0") != "0"):
                return self.send(403)
            with lock:
                if self.path == "/_watch/join":
                    return self.send(202 if window.request() else 409)
                if self.path == "/_watch/resume":
                    window.finished.set()
                    return self.send(204)
            return self.send(404)

    return Handler


@contextmanager
def preview(port):
    if port is None:
        yield None
        return
    root = Path(__file__).resolve().parents[1] / "web" / "apps" / "admin" / "dist"
    window = JoinWindow()
    server = ThreadingHTTPServer(("127.0.0.1", port), handler_for(root, window))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        print(f"Admin http://127.0.0.1:{server.server_port}/bluetooth", flush=True)
        yield window
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
