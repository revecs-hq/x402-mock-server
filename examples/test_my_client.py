"""Example: how YOU would test your own x402 payment client.

Run with: pytest examples/test_my_client.py

Replace ``pay_with_my_client`` with your real x402 client. A real client works
against the mock with a *fundless* throwaway key — the mock never verifies
on-chain, so no money and no wallet balance are needed.
"""

from __future__ import annotations

import httpx


def pay_with_my_client(url: str) -> httpx.Response:
    """Stand-in for your real x402 client's request flow.

    The real x402 client does this automatically: GET → receive 402 → sign a
    payment → resend with the payment header → receive 200 + receipt. Here we
    do it by hand so the example has no heavy dependencies.
    """
    first = httpx.get(url)
    assert first.status_code == 402  # your client detects the 402
    # ...your client signs a payment from the challenge here...
    return httpx.get(url, headers={"X-PAYMENT": "signed-by-my-client"})


def test_my_client_pays_and_gets_data(x402_mock) -> None:
    x402_mock.add_route("GET /weather", price="$0.01", response={"city": "London", "temp_c": 12})

    resp = pay_with_my_client(x402_mock.url("/weather"))

    assert resp.status_code == 200
    assert resp.json()["city"] == "London"
    x402_mock.assert_paid("/weather")


def test_my_client_handles_settlement_failure(x402_mock) -> None:
    # Inject a failure and confirm your client surfaces it rather than crashing.
    x402_mock.add_route("GET /weather", failure="settlement_fails")

    first = httpx.get(x402_mock.url("/weather"))
    assert first.status_code == 402
    retried = httpx.get(x402_mock.url("/weather"), headers={"X-PAYMENT": "sig"})
    assert retried.status_code == 402  # settlement rejected — your client should handle this
    x402_mock.assert_not_paid("/weather")
