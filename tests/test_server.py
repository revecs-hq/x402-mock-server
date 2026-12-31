"""Integration tests against a real running mock (localhost, threaded uvicorn)."""

from __future__ import annotations

import base64
import json
import re

import httpx
import pytest

from x402_mock_server import Failure, MockConfig, MockRoute, serve

_PAY = {"PAYMENT-SIGNATURE": "mock-signed-payment"}


def test_issues_spec_faithful_402() -> None:
    with serve(MockConfig(routes={"GET /report": MockRoute(price="$0.01")})) as mock:
        r = httpx.get(mock.url("/report"))
        assert r.status_code == 402
        assert "payment-required" in {k.lower() for k in r.headers}
        assert r.headers["cache-control"] == "no-store"
        body = r.json()
        assert body["x402Version"] == 2
        assert body["accepts"][0]["network"] == "eip155:8453"
        offer = json.loads(base64.b64decode(r.headers["payment-required"]))["accepts"][0]
        assert offer == body["accepts"][0]
        assert type(offer["maxTimeoutSeconds"]) is int and offer["maxTimeoutSeconds"] > 0
        assert offer["extra"] == {"name": "USD Coin", "version": "2"}


def test_accepts_payment_and_records() -> None:
    with serve() as mock:
        mock.add_route("GET /report", price="$0.01")
        httpx.get(mock.url("/report"))  # challenge
        r = httpx.get(mock.url("/report"), headers=_PAY)  # pay
        assert r.status_code == 200
        assert "payment-response" in {k.lower() for k in r.headers}
        receipt = json.loads(base64.b64decode(r.headers["payment-response"]))
        assert receipt["success"] is True
        assert receipt["network"] == "eip155:8453"
        assert re.fullmatch(r"0x[0-9a-fA-F]{64}", receipt["transaction"])
        mock.assert_paid("/report")
        assert len(mock.requests) == 2


def test_dual_chain_offers_both() -> None:
    with serve(MockConfig(dual_chain=True, routes={"GET /r": MockRoute()})) as mock:
        nets = [a["network"] for a in httpx.get(mock.url("/r")).json()["accepts"]]
        assert nets[0].startswith("eip155:")
        assert any(n.startswith("solana:") for n in nets)


def test_browser_gets_html_paywall() -> None:
    with serve() as mock:
        mock.add_route("GET /r")
        r = httpx.get(mock.url("/r"), headers={"Accept": "text/html", "User-Agent": "Mozilla/5.0"})
        assert r.status_code == 402
        assert "text/html" in r.headers["content-type"]
        assert "<html" in r.text.lower()


def test_unconfigured_route_404() -> None:
    with serve() as mock:
        assert httpx.get(mock.url("/nope")).status_code == 404


def test_manifest_served() -> None:
    with serve(MockConfig(routes={"GET /r": MockRoute()})) as mock:
        m = httpx.get(mock.url("/.well-known/x402")).json()
        assert m["x402Version"] == 2
        assert m["resources"]


def test_cors_headers_present() -> None:
    with serve() as mock:
        mock.add_route("GET /r")
        h = {k.lower(): v for k, v in httpx.get(mock.url("/r")).headers.items()}
        assert h.get("access-control-allow-origin") == "*"
        assert "payment-required" in h.get("access-control-expose-headers", "").lower()


def test_never_402_returns_200_without_payment() -> None:
    with serve() as mock:
        mock.add_route("GET /free", failure=Failure.NEVER_402)
        r = httpx.get(mock.url("/free"))
        assert r.status_code == 200
        mock.assert_not_paid("/free")


def test_malformed_challenge_has_rogue_top_level_field() -> None:
    with serve() as mock:
        mock.add_route("GET /bad", failure="malformed_challenge")
        body = httpx.get(mock.url("/bad")).json()
        assert "alternativeAuth" in body  # non-spec field on purpose


def test_facilitator_timeout_returns_504() -> None:
    with serve() as mock:
        mock.add_route("GET /slow", failure=Failure.FACILITATOR_TIMEOUT)
        assert httpx.get(mock.url("/slow")).status_code == 504


@pytest.mark.parametrize(
    "preset", ["settlement_fails", "wrong_network", "amount_too_low", "expired_challenge"]
)
def test_payment_rejection_presets(preset: str) -> None:
    with serve() as mock:
        mock.add_route("GET /r", failure=preset)
        httpx.get(mock.url("/r"))  # challenge
        r = httpx.get(mock.url("/r"), headers=_PAY)  # attempt payment
        assert r.status_code == 402
        assert "error" in r.json()
        mock.assert_not_paid("/r")  # recorded as an attempt, but not settled


def test_set_failure_at_runtime() -> None:
    with serve() as mock:
        mock.add_route("GET /r")
        assert httpx.get(mock.url("/r"), headers=_PAY).status_code == 200
        mock.clear()
        mock.set_failure("GET /r", "settlement_fails")
        assert httpx.get(mock.url("/r"), headers=_PAY).status_code == 402
