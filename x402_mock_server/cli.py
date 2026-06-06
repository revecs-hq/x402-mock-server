"""Standalone mock server: ``x402-mock-server --route "GET /report:$0.01"``.

Run a real local x402 endpoint that any client — in any language — can be
tested against. It accepts any payment (no crypto), so never expose it publicly.
"""

from __future__ import annotations

import argparse
import sys

import uvicorn

from x402_mock_server.config import Failure, MockConfig, MockRoute, parse_route_key
from x402_mock_server.control import Recorder
from x402_mock_server.server import build_app


def _parse_route_spec(spec: str) -> tuple[str, MockRoute]:
    """Parse ``"GET /report:$0.01:settlement_fails"`` → (key, MockRoute)."""
    parts = spec.split(":")
    route_part = parts[0]
    price = parts[1] if len(parts) > 1 and parts[1] else "$0.01"
    failure = Failure(parts[2]) if len(parts) > 2 and parts[2] else None
    method, path = parse_route_key(route_part)
    return f"{method} {path}", MockRoute(price=price, failure=failure)


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="x402-mock-server",
        description="Run a fake x402 endpoint for testing payment clients. "
        "Accepts any payment (no crypto) — never expose this publicly.",
    )
    p.add_argument(
        "--route",
        action="append",
        default=[],
        metavar="SPEC",
        help='Route spec "METHOD /path:$price[:failure]" (repeatable). '
        'e.g. "GET /report:$0.01" or "/flaky:$0.01:settlement_fails".',
    )
    p.add_argument("--port", type=int, default=8402, help="Port to listen on (default 8402).")
    p.add_argument("--host", default="127.0.0.1", help="Host to bind (default 127.0.0.1).")
    p.add_argument("--dual-chain", action="store_true", help="Offer Base AND Solana in challenges.")
    p.add_argument("--no-manifest", action="store_true", help="Disable /.well-known/x402.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    config = MockConfig(dual_chain=args.dual_chain, serve_manifest=not args.no_manifest)
    for spec in args.route:
        key, route = _parse_route_spec(spec)
        config.routes[key] = route
    if not config.routes:
        config.routes["GET /paid"] = MockRoute()  # sensible default

    print("x402-mock-server  (TEST DOUBLE — accepts any payment, no crypto)")
    print(f"  listening on http://{args.host}:{args.port}")
    print(f"  dual-chain: {args.dual_chain}   manifest: {not args.no_manifest}")
    print("  routes:")
    for key, route in config.routes.items():
        fail = f"  [failure={route.failure.value}]" if route.failure else ""
        print(f"    {key}  {route.price}{fail}")
    print("  Ctrl+C to stop.\n")

    app = build_app(config, Recorder())
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


if __name__ == "__main__":
    sys.exit(main())
