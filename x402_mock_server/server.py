"""The mock x402 ASGI application.

Builds a FastAPI app that behaves like a real x402 resource server: it issues
spec-faithful ``402`` challenges, serves a browser paywall to browsers and JSON
to agents, "accepts" any payment header and returns a fake receipt, and honours
per-route failure presets. No cryptography, no settlement — a behavioural double.
"""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware

from x402_mock_server.challenge import (
    build_challenge,
    build_malformed_challenge,
    build_manifest,
    encode_header,
    encode_receipt,
    fake_receipt,
    paywall_html,
)
from x402_mock_server.config import Failure, MockConfig
from x402_mock_server.control import RecordedPayment, RecordedRequest, Recorder

_CORS = {
    "access-control-allow-origin": "*",
    "access-control-allow-methods": "*",
    "access-control-allow-headers": "*",
    "access-control-expose-headers": "PAYMENT-REQUIRED, PAYMENT-RESPONSE",
}


class _CorsMiddleware(BaseHTTPMiddleware):
    """Always advertise CORS (incl. exposing PAYMENT-REQUIRED) like a real server."""

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        response = await call_next(request)
        for k, v in _CORS.items():
            response.headers.setdefault(k, v)
        return response


def _is_browser(request: Request) -> bool:
    accept = request.headers.get("accept", "")
    ua = request.headers.get("user-agent", "")
    return "text/html" in accept and "Mozilla" in ua


def _challenge_headers(challenge: dict[str, Any]) -> dict[str, str]:
    return {"PAYMENT-REQUIRED": encode_header(challenge), "Cache-Control": "no-store"}


def build_app(config: MockConfig, recorder: Recorder) -> FastAPI:
    """Build the mock FastAPI app bound to ``config`` and ``recorder``.

    ``config`` is read live on every request, so mutating it (adding routes,
    changing failure presets) after the server starts takes effect immediately.
    """
    app = FastAPI(title="x402-mock-server", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(_CorsMiddleware)

    @app.get("/.well-known/x402", include_in_schema=False)
    def manifest(request: Request) -> Response:
        if not config.serve_manifest:
            return JSONResponse({"error": "manifest disabled"}, status_code=404)
        return JSONResponse(build_manifest(config, base_url=str(request.base_url)))

    @app.api_route(
        "/{full_path:path}",
        methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
        include_in_schema=False,
    )
    async def handle(full_path: str, request: Request) -> Response:
        path = "/" + full_path
        key = f"{request.method} {path}"
        payment_header = request.headers.get("payment-signature") or request.headers.get(
            "x-payment"
        )
        recorder.record_request(
            RecordedRequest(
                method=request.method,
                path=path,
                had_payment_header=bool(payment_header),
                user_agent=request.headers.get("user-agent", ""),
            )
        )

        route = config.routes.get(key)
        if route is None:
            return JSONResponse(
                {"error": "no such mock route", "configured": list(config.routes)},
                status_code=404,
            )

        # --- failure presets that apply before/around the handshake ---------
        if route.failure is Failure.NEVER_402:
            return JSONResponse(route.response, status_code=200)

        if route.failure is Failure.FACILITATOR_TIMEOUT:
            if config.facilitator_timeout_seconds > 0:
                await asyncio.sleep(config.facilitator_timeout_seconds)
            return JSONResponse({"error": "facilitator timeout"}, status_code=504)

        # --- no payment yet → issue the challenge ---------------------------
        if not payment_header:
            if route.failure is Failure.MALFORMED_CHALLENGE:
                challenge = build_malformed_challenge(config, route)
                return JSONResponse(
                    challenge, status_code=402, headers=_challenge_headers(challenge)
                )
            challenge = build_challenge(config, route)
            headers = _challenge_headers(challenge)
            if _is_browser(request):
                return HTMLResponse(paywall_html(), status_code=402, headers=headers)
            return JSONResponse(challenge, status_code=402, headers=headers)

        # --- payment present → settle (or reject per preset) ----------------
        rejecting = {
            Failure.SETTLEMENT_FAILS: ("settlement failed", "mock settlement rejection"),
            Failure.WRONG_NETWORK: ("unsupported network", "payment offered on a rejected chain"),
            Failure.AMOUNT_TOO_LOW: ("insufficient amount", "payment below required amount"),
            Failure.EXPIRED_CHALLENGE: ("challenge expired", "the payment challenge has expired"),
        }
        if route.failure in rejecting:
            recorder.record_payment(
                RecordedPayment(request.method, path, payment_header, settled=False)
            )
            error, details = rejecting[route.failure]
            return JSONResponse({"error": error, "details": details}, status_code=402)

        # happy path — accept and return a fake receipt
        recorder.record_payment(RecordedPayment(request.method, path, payment_header, settled=True))
        network = config.networks()[0]
        headers = {"PAYMENT-RESPONSE": encode_receipt(fake_receipt(network))}
        return JSONResponse(route.response, status_code=200, headers=headers)

    return app
