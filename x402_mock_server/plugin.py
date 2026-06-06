"""pytest plugin — exposes the ``x402_mock`` fixture (auto-registered on install).

Usage in any test::

    def test_my_client_pays(x402_mock):
        x402_mock.add_route("GET /report", price="$0.01")
        my_client.get(x402_mock.url("/report"))
        x402_mock.assert_paid("/report")
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from x402_mock_server.config import MockConfig
from x402_mock_server.runner import ServerHandle, serve


@pytest.fixture
def x402_mock() -> Iterator[ServerHandle]:
    """A fresh, running mock x402 server for one test."""
    with serve(MockConfig()) as handle:
        yield handle
