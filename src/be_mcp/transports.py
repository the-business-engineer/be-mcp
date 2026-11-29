"""Transports: stdio (default, what desktop clients launch) and Streamable HTTP (opt-in, for hosting later).

The HTTP transport uses only the standard library. It answers every POST with a single ``application/json``
response, which the Streamable HTTP spec allows; it keeps no sessions and sends no server-initiated messages.
It has NO authentication: by default it binds to 127.0.0.1 and rejects browser requests from other origins
(DNS-rebinding protection). Put it behind a proxy that handles sign-in before exposing it to the internet.
"""
from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Iterable, Optional
from urllib.parse import urlparse

from .server import SUPPORTED_VERSIONS, Server, handle_raw

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "[::1]"}
MAX_BODY = 1_000_000


def serve_stdio(server: Server, stdin=None, stdout=None) -> None:
    """Newline-delimited JSON-RPC over stdin/stdout. Logs go to stderr only."""
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        for reply in handle_raw(server, line):
            stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            stdout.flush()


def make_http_server(server: Server, host: str = "127.0.0.1", port: int = 8765, path: str = "/mcp",
                     allowed_origins: Optional[Iterable[str]] = None) -> ThreadingHTTPServer:
    allowed = {o.rstrip("/") for o in (allowed_origins or [])}

    class Handler(BaseHTTPRequestHandler):
        server_version = "be-mcp"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args) -> None:  # stderr, one line, no bodies
            sys.stderr.write("be-mcp http: " + (fmt % args) + "\n")

        def _send(self, code: int, body: Optional[dict] = None, extra: Optional[dict] = None) -> None:
            data = b"" if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            if body is not None:
                self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if data:
                self.wfile.write(data)

        def _origin_ok(self) -> bool:
            origin = self.headers.get("Origin")
            if not origin:
                return True  # non-browser clients do not send Origin
            if origin.rstrip("/") in allowed:
                return True
            return (urlparse(origin).hostname or "") in LOCAL_HOSTS

        def do_GET(self) -> None:
            if self.path.split("?")[0] == "/healthz":
                return self._send(200, {"status": "ok"})
            if self.path.split("?")[0] == path:
                return self._send(405, {"error": "This server does not offer a server-to-client stream; use POST."},
                                  {"Allow": "POST"})
            self._send(404, {"error": "not found"})

        def do_DELETE(self) -> None:
            self._send(405 if self.path.split("?")[0] == path else 404, None, {"Allow": "POST"})

        def do_POST(self) -> None:
            if self.path.split("?")[0] != path:
                return self._send(404, {"error": "not found"})
            if not self._origin_ok():
                return self._send(403, {"error": "Origin not allowed"})
            pv = self.headers.get("MCP-Protocol-Version")
            if pv and pv not in SUPPORTED_VERSIONS:
                return self._send(400, {"jsonrpc": "2.0", "id": None, "error": {
                    "code": -32022, "message": f"Unsupported protocol version {pv}",
                    "data": {"supported": SUPPORTED_VERSIONS, "requested": pv}}})
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if n <= 0 or n > MAX_BODY:
                return self._send(400 if n <= 0 else 413, {"error": "missing or oversized body"})
            raw = self.rfile.read(n).decode("utf-8", "replace")
            replies = handle_raw(server, raw)
            if not replies:
                return self._send(202)
            self._send(200, replies[0])

    return ThreadingHTTPServer((host, port), Handler)


def serve_http(server: Server, host: str = "127.0.0.1", port: int = 8765, path: str = "/mcp",
               allowed_origins: Optional[Iterable[str]] = None) -> None:
    if host not in LOCAL_HOSTS:
        print(f"be-mcp: WARNING binding to {host}: this transport has no authentication. Put it behind a proxy "
              "that handles sign-in before exposing it.", file=sys.stderr)
    httpd = make_http_server(server, host, port, path, allowed_origins)
    print(f"be-mcp: Streamable HTTP on http://{host}:{httpd.server_address[1]}{path}", file=sys.stderr)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
