"""Authenticated loopback-only HTTP bridge for the Chromium extension."""

from __future__ import annotations

import hmac
import json
import sqlite3
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from guardian.browser.activity import BrowserActivityService
from guardian.monitoring.models import MonitoringState
from guardian.monitoring.service import MonitoringService

_EXTENSION_ORIGIN = re.compile(r"^(?:chrome-extension|edge-extension|extension)://[a-p]{32}$")
_DEFAULT_PORT = 57318


class LocalBrowserBridge:
    """Expose only session state and host-only activity on the local computer."""

    def __init__(
        self,
        monitoring: MonitoringService,
        browser_activity: BrowserActivityService,
        token: str,
        port: int = _DEFAULT_PORT,
    ) -> None:
        self._monitoring = monitoring
        self._browser_activity = browser_activity
        self._token = token
        self._requested_port = port
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self.error: str | None = None

    @property
    def port(self) -> int | None:
        return self._server.server_port if self._server is not None else None

    @property
    def is_running(self) -> bool:
        return self._server is not None

    def start(self) -> None:
        if self._server is not None:
            return
        handler = self._make_handler()
        server = None
        for port in range(self._requested_port, self._requested_port + 10):
            try:
                server = ThreadingHTTPServer(("127.0.0.1", port), handler)
                break
            except OSError:
                continue
        if server is None:
            self.error = "The local browser connection could not reserve a port."
            return
        server.daemon_threads = True
        server.allow_reuse_address = True
        self._server = server
        self._thread = threading.Thread(
            target=server.serve_forever,
            name="GuardianBrowserBridge",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        server = self._server
        if server is None:
            return
        self._server = None
        server.shutdown()
        server.server_close()
        thread = self._thread
        self._thread = None
        if thread is not None:
            thread.join(timeout=2)

    def set_token(self, token: str) -> None:
        with self._lock:
            self._token = token

    def _make_handler(self):
        bridge = self

        class RequestHandler(BaseHTTPRequestHandler):
            server_version = "GuardianLocalBridge/1"

            def do_OPTIONS(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
                self._send_response(204, None, include_cors=True)

            def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
                if not self._authorize():
                    self._send_response(401, {"error": "unauthorized"})
                    return
                if self.path != "/api/status":
                    self._send_response(404, {"error": "not_found"})
                    return
                self._send_response(200, bridge._status_payload())

            def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
                if not self._authorize():
                    self._send_response(401, {"error": "unauthorized"})
                    return
                if self.path != "/api/browser/activity":
                    self._send_response(404, {"error": "not_found"})
                    return
                length_header = self.headers.get("Content-Length", "")
                if not length_header.isdigit() or int(length_header) > 512:
                    self._send_response(413, {"error": "invalid_size"})
                    return
                try:
                    payload = json.loads(self.rfile.read(int(length_header)))
                    if not isinstance(payload, dict) or set(payload) != {"host"}:
                        raise ValueError("Expected a host field only")
                    host = payload["host"]
                    if host is not None and not isinstance(host, str):
                        raise ValueError("Host must be text or null")
                    accepted = bridge._browser_activity.record_host(host)
                except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
                    self._send_response(400, {"error": "invalid_payload"})
                    return
                except (OSError, RuntimeError, sqlite3.Error):
                    self._send_response(503, {"error": "temporarily_unavailable"})
                    return
                if not accepted:
                    self._send_response(409, {"error": "monitoring_inactive"})
                    return
                self._send_response(200, {"accepted": True})

            def _authorize(self) -> bool:
                if not self._host_is_loopback():
                    return False
                auth = self.headers.get("Authorization", "")
                if not auth.startswith("Bearer "):
                    return False
                with bridge._lock:
                    expected = bridge._token
                return hmac.compare_digest(auth[7:], expected)

            def _host_is_loopback(self) -> bool:
                expected = f"127.0.0.1:{bridge.port}"
                return self.headers.get("Host", "").lower() == expected

            def _send_response(
                self, status: int, body: dict[str, Any] | None, include_cors: bool = False
            ) -> None:
                encoded = b"" if body is None else json.dumps(body).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(encoded)))
                origin = self.headers.get("Origin", "")
                if _EXTENSION_ORIGIN.fullmatch(origin):
                    self.send_header("Access-Control-Allow-Origin", origin)
                    self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                    self.send_header(
                        "Access-Control-Allow-Headers", "Authorization, Content-Type"
                    )
                    self.send_header("Vary", "Origin")
                self.end_headers()
                if encoded:
                    self.wfile.write(encoded)

            def log_message(self, format: str, *args: object) -> None:
                # Request paths, bodies, and pairing tokens are never written to logs.
                return

        return RequestHandler

    def _status_payload(self) -> dict[str, str | bool | None]:
        state = self._monitoring.state
        return {"state": state.value}
