"""Minimal HTTP health endpoint for a container."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit


def response(path: str) -> tuple[int, bytes]:
    if urlsplit(path).path == "/health":
        return 200, b'{"status":"ok"}'
    return 404, b'{"status":"not_found"}'


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        status, body = response(self.path)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    with HTTPServer(("0.0.0.0", 8080), HealthHandler) as server:
        server.serve_forever()
