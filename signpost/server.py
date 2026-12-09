"""A tiny JSON server: the whole backend, with relate embedded in the process."""

from __future__ import annotations

import json
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from . import __version__
from .graph import Store

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


class Handler(BaseHTTPRequestHandler):
    store: Store
    store_path: str = "data/signpost.rl"

    def log_message(self, fmt: str, *args) -> None:  # keep the console for the demo
        pass

    # -- helpers ------------------------------------------------------------
    def _send(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, payload: dict, status: int = 200) -> None:
        self._send(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _error(self, status: int, message: str) -> None:
        self._json({"error": message}, status)

    # -- routes -------------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        try:
            if parsed.path == "/api/bootstrap":
                return self._json(
                    {
                        "version": __version__,
                        "relate": getattr(__import__("relate"), "__version__", "1.6.0"),
                        "store": self.store_path,
                        "stats": self.store.stats(),
                        "tasks": self.store.tasks(),
                        "weights": {
                            k: v
                            for k, v in __import__(
                                "signpost.graph", fromlist=["EDGE_WEIGHT"]
                            ).EDGE_WEIGHT.items()
                        },
                    }
                )
            if parsed.path == "/api/context":
                task = (params.get("task") or ["T-101"])[0]
                budget = int((params.get("budget") or ["1200"])[0])
                budget = max(300, min(4000, budget))
                return self._json(self.store.context(task, budget))
            if parsed.path == "/api/keyword":
                task = (params.get("task") or ["T-101"])[0]
                limit = int((params.get("limit") or ["6"])[0])
                return self._json(self.store.keyword_baseline(task, limit))
            if parsed.path == "/api/health":
                return self._json({"ok": True})
            if parsed.path in ("/", "/index.html"):
                return self._static("index.html")
            if parsed.path == "/app.js":
                return self._static("app.js")
            if parsed.path == "/style.css":
                return self._static("style.css")
            if parsed.path == "/favicon.ico":
                return self._send(204, b"", "image/x-icon")
            return self._error(404, "not found")
        except KeyError as exc:
            return self._error(404, str(exc))
        except Exception as exc:  # a demo should say what broke
            return self._error(500, f"{type(exc).__name__}: {exc}")

    def _static(self, name: str) -> None:
        path = os.path.join(WEB_DIR, name)
        if not os.path.exists(path):
            return self._error(404, f"missing {name}")
        ctype = mimetypes.guess_type(path)[0] or "text/plain"
        with open(path, "rb") as fh:
            self._send(200, fh.read(), ctype + "; charset=utf-8")


def serve(store_path: str = "data/signpost.rl", host: str = "127.0.0.1", port: int = 8777) -> None:
    Handler.store = Store(store_path, read_only=True)
    Handler.store_path = store_path
    httpd = HTTPServer((host, port), Handler)
    print(f"Signpost on http://{host}:{port}  (store: {store_path})")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        Handler.store.close()


if __name__ == "__main__":
    serve()
