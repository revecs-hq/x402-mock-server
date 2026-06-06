"""Run the mock as a real local server, and a handle to drive it from tests."""

from __future__ import annotations

import contextlib
import socket
import threading
import time
from collections.abc import Iterator
from typing import Any

import uvicorn

from x402_mock_server.config import Failure, MockConfig, MockRoute, parse_route_key
from x402_mock_server.control import RecordedPayment, RecordedRequest, Recorder
from x402_mock_server.server import build_app


def _free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = int(s.getsockname()[1])
    s.close()
    return port


def _coerce_failure(failure: Failure | str | None) -> Failure | None:
    if failure is None or isinstance(failure, Failure):
        return failure
    return Failure(failure)


class ServerHandle:
    """A running mock server you can point a client at and assert against."""

    def __init__(
        self,
        config: MockConfig,
        recorder: Recorder,
        host: str,
        port: int,
        server: uvicorn.Server,
        thread: threading.Thread,
    ) -> None:
        self.config = config
        self.recorder = recorder
        self.host = host
        self.port = port
        self._server = server
        self._thread = thread

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def url(self, path: str) -> str:
        """Full URL for a path, e.g. ``handle.url("/report")``."""
        if path.startswith("http"):
            return path
        return self.base_url + ("/" + path.lstrip("/"))

    def add_route(
        self,
        key: str,
        *,
        price: str = "$0.01",
        response: Any = None,
        failure: Failure | str | None = None,
        description: str = "A mock paid resource.",
    ) -> None:
        """Add or replace a configured route (e.g. ``"GET /report"`` or ``"/report"``)."""
        method, path = parse_route_key(key)
        route = MockRoute(price=price, failure=_coerce_failure(failure), description=description)
        if response is not None:
            route.response = response
        self.config.routes[f"{method} {path}"] = route

    def set_failure(self, key: str, failure: Failure | str | None) -> None:
        """Change (or clear) the failure preset on an existing route."""
        method, path = parse_route_key(key)
        route = self.config.routes.get(f"{method} {path}")
        if route is None:
            raise KeyError(f"no configured route {method} {path}")
        route.failure = _coerce_failure(failure)

    @property
    def requests(self) -> list[RecordedRequest]:
        return self.recorder.requests

    @property
    def payments(self) -> list[RecordedPayment]:
        return self.recorder.payments

    def assert_paid(self, path: str | None = None) -> None:
        self.recorder.assert_paid(path)

    def assert_not_paid(self, path: str | None = None) -> None:
        self.recorder.assert_not_paid(path)

    def clear(self) -> None:
        self.recorder.clear()

    def stop(self) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=5.0)


@contextlib.contextmanager
def serve(
    config: MockConfig | None = None,
    *,
    host: str = "127.0.0.1",
    port: int | None = None,
    startup_timeout: float = 5.0,
) -> Iterator[ServerHandle]:
    """Run the mock server in a background thread; yield a :class:`ServerHandle`.

    Usage::

        with serve() as mock:
            mock.add_route("GET /report", price="$0.01")
            ...  # point your client at mock.url("/report")
    """
    config = config if config is not None else MockConfig()
    recorder = Recorder()
    app = build_app(config, recorder)
    port = port or _free_port()

    uv_config = uvicorn.Config(app, host=host, port=port, log_level="warning", lifespan="off")
    server = uvicorn.Server(uv_config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.monotonic() + startup_timeout
    while not server.started:
        if time.monotonic() > deadline:
            server.should_exit = True
            raise RuntimeError("mock server failed to start within timeout")
        time.sleep(0.02)

    handle = ServerHandle(config, recorder, host, port, server, thread)
    try:
        yield handle
    finally:
        handle.stop()
