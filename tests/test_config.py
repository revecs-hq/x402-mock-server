"""Unit tests for config + challenge building (no server needed)."""

from __future__ import annotations

from x402_mock_server import MockConfig, MockRoute
from x402_mock_server.challenge import build_challenge, build_malformed_challenge, build_manifest
from x402_mock_server.config import parse_route_key, price_to_atomic

SPEC_TOP_LEVEL = {"x402Version", "accepts", "error", "resource", "extensions"}


def test_price_to_atomic() -> None:
    assert price_to_atomic("$0.01", 6) == "10000"
    assert price_to_atomic("1", 6) == "1000000"
    assert price_to_atomic("$0.001", 6) == "1000"


def test_parse_route_key() -> None:
    assert parse_route_key("GET /report") == ("GET", "/report")
    assert parse_route_key("/report") == ("GET", "/report")
    assert parse_route_key("post /x") == ("POST", "/x")


def test_challenge_is_spec_shaped() -> None:
    ch = build_challenge(MockConfig(), MockRoute(price="$0.01"))
    assert set(ch.keys()) <= SPEC_TOP_LEVEL
    assert ch["x402Version"] == 2
    entry = ch["accepts"][0]
    assert {"scheme", "network", "payTo", "amount"} <= set(entry)
    assert entry["network"] == "eip155:8453"


def test_dual_chain_challenge() -> None:
    ch = build_challenge(MockConfig(dual_chain=True), MockRoute())
    nets = [a["network"] for a in ch["accepts"]]
    assert nets[0].startswith("eip155:")
    assert any(n.startswith("solana:") for n in nets)


def test_malformed_challenge_has_rogue_field() -> None:
    ch = build_malformed_challenge(MockConfig(), MockRoute())
    assert not (set(ch.keys()) <= SPEC_TOP_LEVEL)  # deliberately non-spec


def test_manifest_lists_routes() -> None:
    cfg = MockConfig(routes={"GET /a": MockRoute(), "GET /b": MockRoute()})
    m = build_manifest(cfg, base_url="http://x")
    assert m["x402Version"] == 2
    assert len(m["resources"]) == 2
    assert all(r["url"].startswith("http://x") for r in m["resources"])
