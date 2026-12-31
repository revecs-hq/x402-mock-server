# x402-mock-server

[![CI](https://github.com/revecs-hq/x402-mock-server/actions/workflows/ci.yml/badge.svg)](https://github.com/revecs-hq/x402-mock-server/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**A fake [x402](https://x402.org) endpoint for testing your payment client** — no real crypto, no wallet, no funds. It issues spec-faithful `402` challenges and "accepts" payments so you can test that your client correctly **detects 402 → signs → retries → parses the receipt**, including every failure path.

Ships three ways to use it: a **pytest fixture**, an **in-process context manager**, and a **standalone CLI server** (so clients in *any* language can test against it).

---

## Why?

Testing an x402 *client* today means pointing it at a live paid endpoint and spending real money — or building a throwaway server yourself. There's no fake to test against. This is that fake:

- spin up a realistic x402 endpoint in one line
- your client completes the full handshake against it (a real client works with a **fundless** throwaway key — the mock never verifies on-chain)
- assert on what your client did: *did it pay? which `accepts` option? how many retries?*
- inject failures (settlement rejected, malformed challenge, facilitator timeout, …) to test your error handling

The challenges it emits are validated in CI by running [x402-doctor](https://github.com/revecs-hq/x402-doctor) against it — so what you test against matches the spec.

---

## Install

```bash
pip install x402-mock-server      # once published
# or from source:
pip install -e .
```

## Use it

### As a pytest fixture

```python
def test_my_client_pays(x402_mock):
    x402_mock.add_route("GET /report", price="$0.01")

    my_client.get(x402_mock.url("/report"))      # your x402 client

    x402_mock.assert_paid("/report")
```

### As a context manager

```python
from x402_mock_server import serve, MockConfig, MockRoute

with serve(MockConfig(routes={"GET /report": MockRoute(price="$0.01")})) as mock:
    resp = my_client.get(mock.url("/report"))
    assert mock.payments  # something got paid
```

### As a standalone server (any language)

```bash
x402-mock-server --route 'GET /report:$0.01' --port 8402 --dual-chain
# now point your TypeScript / Rust / Go client at http://localhost:8402/report
```

To exercise the Base offer with a real client, leave the mock running. In a second Bash terminal with Node.js 22.12+ and npm, run [Sato Agent in practice mode](https://github.com/satohubai/sato-agent/blob/v0.8.0/docs/practice.md) against the loopback URL. The single quotes in the server command keep Bash from expanding `$0`.

```bash
(
  set -e
  demo_home=$(mktemp -d)
  trap 'rm -rf -- "$demo_home"' EXIT
  export SATO_AGENT_HOME="$demo_home"
  practice_buyer() { npx -y --ignore-scripts sato-agent@0.8.0 "$@"; }
  practice_buyer practice start --json >/dev/null
  for attempt in 1 2; do
    practice_buyer pay http://127.0.0.1:8402/report --chain base --practice --job-id report-1 --json
  done
)
```

Look for `settled: true` in the simulated result and `existing: true` on retry. The client reuses its saved job. Only one GET carrying a payment header reaches the mock. No funds or real settlement are involved.


---

## See it work

The mock isn't a rough approximation — it emits the same spec-faithful `402` a correct server does. Here's [x402-doctor](https://github.com/revecs-hq/x402-doctor) run against a running mock:

```
$ x402-doctor http://localhost:8402/report

╭────────────── x402-doctor ───────────────╮
│ http://localhost:8402/report  —  HEALTHY │
╰──────────────────────────────────────────╯
✓  Returns 402 Payment Required    HTTP 402
✓  Payment challenge present       found in header
✓  Spec-compliant top-level shape  no rogue fields
✓  accepts[] entries well-formed   all entries valid
✓  Agents get JSON                 non-HTML response
✓  Browsers get a real paywall     served an HTML page
✓  402 is not cacheable            no-store
✓  CORS configured                 origin=*, header exposed
✓  /.well-known/x402 manifest      found (1 resource(s))

14 pass · 0 warn · 0 fail · 0 info · 0 skip
```

This exact check runs in CI on every commit, so the mock can't drift from the spec.

---

## Failure injection

Happy path is easy; the value is testing what your client does when things go wrong. Every route takes a `failure` preset:

| Preset | Simulates |
|---|---|
| `settlement_fails` | facilitator rejects the payment at settlement |
| `malformed_challenge` | a non-spec / broken `402` body |
| `facilitator_timeout` | a slow/unreachable facilitator |
| `wrong_network` | payment offered on an unsupported chain |
| `amount_too_low` | underpayment rejected |
| `expired_challenge` | the challenge has expired |
| `never_402` | route returns `200` without ever requiring payment |

```python
x402_mock.add_route("GET /flaky", price="$0.01", failure="settlement_fails")
```

---

## What it does **not** do

No cryptographic verification, no on-chain settlement — it's a **behavioural** test double. It accepts any payment header and returns a fake receipt. That's the point (fast, safe, fundless), but it means it is **not** a settlement or security validator, and must never be used as a real payment endpoint.

---

## About

Built by **[Revecs](https://github.com/revecs-hq)** — a builder in the agentic-payments space. Part of a small x402 toolkit: **build** your endpoint with [x402-paid-api-starter](https://github.com/revecs-hq/x402-paid-api-starter), **verify** it with [x402-doctor](https://github.com/revecs-hq/x402-doctor), **test your client** with x402-mock-server.

## Contributing & security

Issues and PRs welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). For vulnerabilities, see [SECURITY.md](SECURITY.md).

## License

MIT © Revecs — see [LICENSE](LICENSE).
