"""A real HTTP server on 127.0.0.1 that answers with scripted responses and records every request it gets."""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

TEST_TOKEN = "test-token"


@dataclass
class RecordedRequest:
    method: str
    path: str
    query: dict[str, list[str]]
    # Lowercased names.
    headers: dict[str, str]
    body: bytes

    def json(self) -> object:
        return json.loads(self.body)


@dataclass
class ScriptedResponse:
    status: int
    # Sent as JSON unless raw_body is set.
    body: object = None
    raw_body: bytes | None = None
    headers: dict[str, str] = field(default_factory=dict)
    # Close the connection without answering, as a dropped connection does.
    drop_connection: bool = False
    delay_seconds: float = 0.0


class ScriptedHandler(BaseHTTPRequestHandler):
    server: ScriptedServer

    def answer(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        url = urlsplit(self.path)
        self.server.requests.append(
            RecordedRequest(
                method=self.command,
                path=url.path,
                query=parse_qs(url.query),
                headers={name.lower(): value for name, value in self.headers.items()},
                body=body,
            )
        )
        scripted = self.server.next_response()
        if scripted.delay_seconds:
            time.sleep(scripted.delay_seconds)
        if scripted.drop_connection:
            self.close_connection = True
            return
        headers = dict(scripted.headers)
        if scripted.raw_body is not None:
            payload = scripted.raw_body
        elif scripted.body is None:
            payload = b""
        else:
            payload = json.dumps(scripted.body).encode("utf-8")
            headers.setdefault("Content-Type", "application/json")
        self.send_response(scripted.status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = answer
    do_POST = answer
    do_PUT = answer
    do_PATCH = answer
    do_DELETE = answer

    def log_message(self, format: str, *args: object) -> None:
        """Silenced: pytest shows what matters."""


class ScriptedServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), ScriptedHandler)
        self.responses: list[ScriptedResponse] = []
        self.requests: list[RecordedRequest] = []
        self.lock = threading.Lock()

    @property
    def origin(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"

    @property
    def base_url(self) -> str:
        return f"{self.origin}/v1/"

    def respond(
        self,
        status: int = 200,
        body: object = None,
        *,
        raw_body: bytes | None = None,
        headers: dict[str, str] | None = None,
        drop_connection: bool = False,
        delay_seconds: float = 0.0,
    ) -> None:
        """Queue the next response."""
        self.responses.append(
            ScriptedResponse(
                status=status,
                body=body,
                raw_body=raw_body,
                headers=headers or {},
                drop_connection=drop_connection,
                delay_seconds=delay_seconds,
            )
        )

    def next_response(self) -> ScriptedResponse:
        with self.lock:
            if self.responses:
                return self.responses.pop(0)
        return ScriptedResponse(500, {"detail": "The test server has no scripted response left."})

    def handle_error(self, request: object, client_address: object) -> None:
        """Silenced: a client that timed out leaves a broken pipe behind, which is expected here."""
