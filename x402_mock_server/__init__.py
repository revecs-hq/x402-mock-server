"""x402-mock-server — a fake x402 endpoint for testing payment clients.

Quick start (context manager)::

    from x402_mock_server import serve, MockConfig, MockRoute

    with serve(MockConfig(routes={"GET /report": MockRoute(price="$0.01")})) as mock:
        my_client.get(mock.url("/report"))
        mock.assert_paid("/report")

Or use the auto-registered ``x402_mock`` pytest fixture, or the
``x402-mock-server`` CLI. See the README.
"""

from x402_mock_server.config import Failure, MockConfig, MockRoute
from x402_mock_server.control import RecordedPayment, RecordedRequest, Recorder
from x402_mock_server.runner import ServerHandle, serve
from x402_mock_server.server import build_app

__version__ = "0.1.0"

__all__ = [
    "serve",
    "ServerHandle",
    "MockConfig",
    "MockRoute",
    "Failure",
    "build_app",
    "Recorder",
    "RecordedRequest",
    "RecordedPayment",
    "__version__",
]
