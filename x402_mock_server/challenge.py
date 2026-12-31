"""Build the artifacts a real x402 server emits: the 402 challenge, the
PAYMENT-REQUIRED header, the browser paywall, and the discovery manifest.

These are kept spec-faithful on purpose — the CI suite runs x402-doctor against
the mock and expects a clean bill of health, so what you test against matches
what a correct server produces.
"""

from __future__ import annotations

import base64
import json
from typing import Any

from x402_mock_server.config import USDC_BASE, MockConfig, MockRoute, price_to_atomic


def build_accepts(config: MockConfig, route: MockRoute) -> list[dict[str, Any]]:
    """Build the ``accepts`` array for a route (Base first, optional Solana)."""
    amount = price_to_atomic(route.price, config.usdc_decimals)
    accepts: list[dict[str, Any]] = []
    for network in config.networks():
        entry: dict[str, Any] = {
            "scheme": "exact",
            "network": network,
            "payTo": config.pay_to_evm if network.startswith("eip155:") else config.pay_to_solana,
            "amount": amount,
            "maxTimeoutSeconds": 60,
            "asset": USDC_BASE if network.startswith("eip155:") else "USDC",
        }
        if network.startswith("eip155:"):
            entry["extra"] = {"name": "USD Coin", "version": "2"}
        accepts.append(entry)
    return accepts


def build_challenge(config: MockConfig, route: MockRoute) -> dict[str, Any]:
    """Build a spec-compliant x402 v2 challenge dict for a route."""
    return {
        "x402Version": 2,
        "accepts": build_accepts(config, route),
        "resource": {"description": route.description},
        "extensions": {},
    }


def build_malformed_challenge(config: MockConfig, route: MockRoute) -> dict[str, Any]:
    """Build a deliberately non-spec challenge (rogue top-level field) for testing."""
    ch = build_challenge(config, route)
    # A non-spec top-level field — the exact thing strict validators reject.
    ch["alternativeAuth"] = "this should be nested under extensions"
    return ch


def encode_header(challenge: dict[str, Any]) -> str:
    """Base64-encode a challenge for the ``PAYMENT-REQUIRED`` header (x402 v2)."""
    return base64.b64encode(json.dumps(challenge).encode("utf-8")).decode("ascii")


_PAYWALL_HTML = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Payment Required</title></head>
<body style="font-family:sans-serif;max-width:40rem;margin:4rem auto;padding:0 1rem">
<h1>Payment Required</h1>
<p>This is a <strong>mock</strong> x402 endpoint for testing payment clients.
A real client pays per call in USDC via the x402 protocol and receives JSON;
this page is what a human browser sees. No real payment is taken here.</p>
</body>
</html>"""


def paywall_html() -> str:
    """Return the static, no-JS paywall page served to browsers."""
    return _PAYWALL_HTML


def build_manifest(config: MockConfig, base_url: str = "") -> dict[str, Any]:
    """Build a ``/.well-known/x402`` discovery manifest from the configured routes."""
    accepts_names = ["base", "solana"] if config.dual_chain else ["base"]
    resources: list[dict[str, Any]] = []
    for key, route in config.routes.items():
        method, _, path = key.partition(" ")
        entry: dict[str, Any] = {
            "method": method or "GET",
            "path": path or key,
            "price": route.price,
            "accepts": accepts_names,
            "description": route.description,
        }
        if base_url:
            entry["url"] = base_url.rstrip("/") + (path or key)
        resources.append(entry)
    return {"x402Version": 2, "network": "mock", "asset": "USDC", "resources": resources}


def fake_receipt(network: str) -> dict[str, Any]:
    """Build a fake settlement receipt (for the ``PAYMENT-RESPONSE`` header)."""
    return {
        "success": True,
        "transaction": "0x" + "00" * 30 + "0402",
        "network": network,
        "payer": "0x0000000000000000000000000000000000000abc",
    }


def encode_receipt(receipt: dict[str, Any]) -> str:
    """Base64-encode a receipt for the ``PAYMENT-RESPONSE`` header."""
    return base64.b64encode(json.dumps(receipt).encode("utf-8")).decode("ascii")
