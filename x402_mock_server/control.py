"""Recording + assertions — what the mock observed your client do."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RecordedRequest:
    """One request the mock received."""

    method: str
    path: str
    had_payment_header: bool
    user_agent: str


@dataclass(frozen=True)
class RecordedPayment:
    """One payment attempt the mock received (settled or rejected)."""

    method: str
    path: str
    payment_header: str
    settled: bool


@dataclass
class Recorder:
    """Collects requests + payment attempts, and answers questions about them."""

    requests: list[RecordedRequest] = field(default_factory=list)
    payments: list[RecordedPayment] = field(default_factory=list)

    def record_request(self, req: RecordedRequest) -> None:
        self.requests.append(req)

    def record_payment(self, payment: RecordedPayment) -> None:
        self.payments.append(payment)

    def clear(self) -> None:
        self.requests.clear()
        self.payments.clear()

    # --- queries -----------------------------------------------------------
    def settled_payments(self, path: str | None = None) -> list[RecordedPayment]:
        return [p for p in self.payments if p.settled and (path is None or p.path == path)]

    def request_count(self, path: str | None = None) -> int:
        return len([r for r in self.requests if path is None or r.path == path])

    # --- assertions --------------------------------------------------------
    def assert_paid(self, path: str | None = None) -> None:
        """Assert the client successfully paid (optionally for a specific path)."""
        if not self.settled_payments(path):
            target = f" for {path}" if path else ""
            raise AssertionError(
                f"expected a settled payment{target}, but none was recorded "
                f"(payment attempts: {len(self.payments)}, requests: {len(self.requests)})"
            )

    def assert_not_paid(self, path: str | None = None) -> None:
        """Assert the client did NOT successfully pay."""
        settled = self.settled_payments(path)
        if settled:
            raise AssertionError(f"expected no settled payment, but found {len(settled)}")
