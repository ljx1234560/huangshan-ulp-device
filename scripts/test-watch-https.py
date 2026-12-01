"""Compile the watch HTTPS adapter on Windows and test it against a real TLS socket."""
import argparse
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cjson-dir", type=Path, required=True, help="directory with SDK cJSON.c and cJSON.h")
    parser.add_argument("--mbedtls-source", type=Path, required=True,
                        help="upstream Mbed TLS 2.28 source with include and library directories")
    parser.add_argument("--openssl", default="openssl")
    parser.add_argument("--cc", default="gcc")
    args = parser.parse_args()
    if not sys.platform.startswith("win"):
        parser.error("the watch host test uses a Windows RT-Thread timing stub")
    root = Path(__file__).resolve().parents[1]
    output = root / "test-results" / "watch-https"
    output.mkdir(parents=True, exist_ok=True)
    cert, key = output / "server.pem", output / "server.key"
    requests_path = args.cjson_dir.resolve()
    mbedtls_source = args.mbedtls_source.resolve()
    library = sorted((mbedtls_source / "library").glob("*.c"))
    if not library or not (mbedtls_source / "include/mbedtls/ssl.h").is_file():
        parser.error("Mbed TLS include/library directories were not found")
    env = dict(os.environ)
    req_config = output / "openssl.cnf"
    req_config.write_text("[req]\ndistinguished_name=dn\n[dn]\n", encoding="ascii")
    subprocess.run([args.openssl, "req", "-config", str(req_config),
                    "-x509", "-newkey", "rsa:2048",
                    "-nodes", "-days", "1", "-subj", "/CN=localhost",
                    "-addext", "subjectAltName=DNS:localhost",
                    "-keyout", str(key), "-out", str(cert)],
                   env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
    seen = []

    class ChatServer(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if (self.path != "/api/v1/chat" or self.headers.get("X-VelaPet-Token") != "fixture-token"
                    or data.get("context", {}).get("current_skin") != "star_purple"
                    or data.get("device_id") != "fixture-watch"
                    or (seen and data.get("conversation_id") != "fixture-session")):
                self.send_error(400)
                return
            seen.append(data)
            payload = json.dumps({"source": "local_fallback", "reply": "星灯陪着你。",
                                  "conversation_id": "fixture-session"}, ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(payload)

    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert, key)
    with ThreadingHTTPServer(("127.0.0.1", 0), ChatServer) as server:
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for host, expected in (("localhost", 0), ("127.0.0.1", -3)):
                provision = {"HOST": host, "PORT": str(server.server_port),
                             "DEVICE_ID": "fixture-watch", "TOKEN": "fixture-token",
                             "CA_PEM": cert.read_text(encoding="ascii")}
                (output / "vp_chat_http_local.h").write_text(
                    "\n".join(f"#define VP_CHAT_HTTP_{key} {json.dumps(value)}"
                              for key, value in provision.items()) + "\n", encoding="ascii")
                exe = output / "watch-https.exe"
                subprocess.run([args.cc, "-std=c99", "-Wall", "-Wextra", "-Werror",
                                "-DVELAPET_AI_HTTP", "-DVP_CHAT_HTTP_HOST_TEST", "-DVP_CHAT_JSON_HOST_TEST",
                                "-I" + str(output), "-I" + str(requests_path),
                                "-I" + str(mbedtls_source / "include"),
                                "-Itests/ai-chat-host/stubs", "-Isrc/app", "-Isrc/ui", "-Isrc/services",
                                "src/services/vp_chat_json.c", "src/services/vp_net_chat_http.c",
                                "tests/ai-chat-host/test_chat_https.c", str(requests_path / "cJSON.c"),
                                *map(str, library), "-lws2_32", "-lbcrypt", "-ladvapi32", "-o", str(exe)],
                               cwd=root, env=env, check=True, timeout=90)
                subprocess.run([str(exe), str(expected)], cwd=root, env=env, check=True, timeout=15)
        finally:
            server.shutdown()
            thread.join()
    if len(seen) != 2:
        raise SystemExit("TLS host verification failed or the session was not reused.")
    print("Verified two API requests and rejected the hostname-mismatched certificate.")


if __name__ == "__main__":
    main()
