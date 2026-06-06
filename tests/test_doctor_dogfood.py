"""Dogfood: run x402-doctor against the mock and expect a clean bill of health.

This proves the mock emits spec-faithful 402 challenges — what you test against
matches what a correct x402 server produces. Skips if x402-doctor isn't
installed (it's an optional dev dependency).
"""

from __future__ import annotations

import pytest

from x402_mock_server import MockConfig, MockRoute, serve


def test_doctor_reports_mock_healthy() -> None:
    doctor = pytest.importorskip("x402_doctor")
    with serve(MockConfig(routes={"GET /paid": MockRoute(price="$0.01")})) as mock:
        report = doctor.diagnose(mock.url("/paid"))
        # No check should FAIL — the mock is a reference-correct server.
        assert report.ok, report.summary()
