"""Test the auto-registered ``x402_mock`` pytest fixture end-to-end."""

from __future__ import annotations

import httpx


def test_fixture_records_payment(x402_mock) -> None:
    x402_mock.add_route("GET /report", price="$0.01")

    # Simulate a client: hit it (get 402), then resend with a payment header.
    assert httpx.get(x402_mock.url("/report")).status_code == 402
    paid = httpx.get(x402_mock.url("/report"), headers={"X-PAYMENT": "sig"})

    assert paid.status_code == 200
    x402_mock.assert_paid("/report")


def test_fixture_is_isolated_between_tests(x402_mock) -> None:
    # A fresh fixture each test => no leakage from the previous one.
    assert x402_mock.requests == []
    assert x402_mock.payments == []
