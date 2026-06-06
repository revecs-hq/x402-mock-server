"""Configuration for the mock server — routes, pricing, and failure presets."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

# Clearly-fake payee addresses. This server never receives anything; these only
# populate the challenge so a client has something to "pay to".
MOCK_EVM_PAYEE = "0x0000000000000000000000000000000000000402"
MOCK_SOLANA_PAYEE = "MockSo1anaPayee1111111111111111111111111111"
# USDC on Base (public contract) — realistic filler for the asset field.
USDC_BASE = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"

BASE_MAINNET = "eip155:8453"
SOLANA_MAINNET = "solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp"


class Failure(str, Enum):
    """A failure scenario to simulate for a route."""

    SETTLEMENT_FAILS = "settlement_fails"
    MALFORMED_CHALLENGE = "malformed_challenge"
    FACILITATOR_TIMEOUT = "facilitator_timeout"
    WRONG_NETWORK = "wrong_network"
    AMOUNT_TOO_LOW = "amount_too_low"
    EXPIRED_CHALLENGE = "expired_challenge"
    NEVER_402 = "never_402"


@dataclass
class MockRoute:
    """One configured paid route.

    Attributes:
        price: Human price string, e.g. ``"$0.01"``.
        response: JSON body returned once payment is accepted.
        failure: A :class:`Failure` preset to simulate, or None for the happy path.
        description: Human-readable description (used in the challenge + paywall).
    """

    price: str = "$0.01"
    response: Any = field(default_factory=lambda: {"ok": True, "data": "mock resource"})
    failure: Failure | None = None
    description: str = "A mock paid resource."


@dataclass
class MockConfig:
    """Top-level mock configuration.

    Attributes:
        routes: Map of ``"METHOD /path"`` → :class:`MockRoute`.
        dual_chain: If True, every challenge offers Base *and* Solana.
        pay_to_evm / pay_to_solana: Payee addresses placed in the challenge.
        usdc_decimals: Token decimals used to convert price → atomic amount.
        serve_manifest: If True, serve a ``/.well-known/x402`` discovery manifest.
        facilitator_timeout_seconds: How long the ``facilitator_timeout`` preset
            sleeps before responding (0 = respond immediately with 504).
    """

    routes: dict[str, MockRoute] = field(default_factory=dict)
    dual_chain: bool = False
    pay_to_evm: str = MOCK_EVM_PAYEE
    pay_to_solana: str = MOCK_SOLANA_PAYEE
    usdc_decimals: int = 6
    serve_manifest: bool = True
    facilitator_timeout_seconds: float = 0.0

    def networks(self) -> list[str]:
        return [BASE_MAINNET, SOLANA_MAINNET] if self.dual_chain else [BASE_MAINNET]


def parse_route_key(key: str) -> tuple[str, str]:
    """Split a ``"GET /path"`` key into ``("GET", "/path")``. Method defaults to GET."""
    parts = key.strip().split(None, 1)
    if len(parts) == 1:
        return "GET", parts[0]
    return parts[0].upper(), parts[1]


def price_to_atomic(price: str, decimals: int) -> str:
    """Convert a ``"$0.01"`` price to a smallest-unit string (e.g. ``"10000"``)."""
    cleaned = price.strip().lstrip("$").strip()
    try:
        value = float(cleaned)
    except ValueError:
        value = 0.0
    return str(int(round(value * (10**decimals))))
