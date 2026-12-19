"""Integration tests for a real local HTTP mock of the Observability API."""

from __future__ import annotations

import importlib.util
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "skills/lemonade-splunk-otel/scripts/splunk_trace_readback.py"
spec = importlib.util.spec_from_file_location("trace_readback_mock", MODULE_PATH)
assert spec and spec.loader
readback = importlib.util.module_from_spec(spec)
spec.loader.exec_module(readback)

TRACE_ID = "0123456789abcdef0123456789abcdef"
SPAN_ID = "fedcba9876543210"


class MockApi(BaseHTTPRequestHandler):
    attempts: dict[str, int] = {}
    headers: list[dict[str, str]] = []

    def do_GET(self) -> None:  # noqa: N802
        MockApi.attempts[self.path] = MockApi.attempts.get(self.path, 0) + 1
        MockApi.headers.append(
            {key.lower(): value for key, value in self.headers.items()}
        )
        path = self.path.split("?", 1)[0]
        if path.endswith("/organization"):
            self.reply(200, {"id": "org-local"})
            return
        if path.endswith("/segments"):
            attempt = MockApi.attempts[self.path]
            if attempt == 1:
                self.reply(404, {"error": "not indexed"}, retry_after="0")
            elif attempt == 2:
                self.reply(429, {"error": "busy"}, retry_after="0")
            else:
                self.reply(200, [100])
            return
        if path.endswith("/100"):
            self.reply(
                200, [{"traceId": TRACE_ID, "spanId": SPAN_ID, "objectType": "span"}]
            )
            return
        self.reply(404, {"error": "unknown"})

    def reply(
        self, status: int, payload: object, retry_after: str | None = None
    ) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if retry_after is not None:
            self.send_header("Retry-After", retry_after)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args: object) -> None:
        return


@pytest.fixture
def mock_api():
    MockApi.attempts = {}
    MockApi.headers = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockApi)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def local_client(server: ThreadingHTTPServer):
    client = readback.SplunkApiClient(
        realm="local",
        token="mock-token",
        deadline_seconds=30,
        request_timeout=2,
        sleep=lambda _delay: None,
    )
    client.origin = f"http://127.0.0.1:{server.server_port}"
    return client


def test_real_socket_api_retries_authenticates_and_reads_all_segments(mock_api) -> None:
    client = local_client(mock_api)
    segments, spans = readback.retrieve_all_segments(client, TRACE_ID)
    assert segments == (100,)
    assert spans[0]["spanId"] == SPAN_ID
    assert MockApi.attempts[f"/v2/apm/trace/{TRACE_ID}/segments"] == 4
    assert all(item.get("x-sf-token") == "mock-token" for item in MockApi.headers)
    assert all(item.get("accept") == "application/json" for item in MockApi.headers)


def test_real_socket_api_rejects_wrong_trace_identity(mock_api) -> None:
    client = local_client(mock_api)
    original = MockApi.do_GET

    def wrong_span(self: MockApi) -> None:
        if self.path.split("?", 1)[0].endswith("/100"):
            MockApi.reply(
                self,
                200,
                [{"traceId": "f" * 32, "spanId": SPAN_ID, "objectType": "span"}],
            )
        else:
            original(self)

    MockApi.do_GET = wrong_span
    try:
        with pytest.raises(readback.ReadbackError, match="different trace"):
            readback.retrieve_all_segments(client, TRACE_ID)
    finally:
        MockApi.do_GET = original
