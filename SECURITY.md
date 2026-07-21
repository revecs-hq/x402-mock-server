# Security Policy

## Reporting a vulnerability

Please **do not** open a public issue for security vulnerabilities. Use GitHub's
private [**Report a vulnerability**](https://github.com/revecs-hq/x402-mock-server/security/advisories/new)
flow instead.

## Security model

x402-mock-server is a **test double**, not production payment infrastructure:

- It performs **no cryptographic verification** and **no on-chain settlement**.
  It accepts any payment header and returns a *fake* receipt. This is
  intentional — it exists to test client *flow*, not to validate payments.
- It needs **no wallet, no private key, and no funds**. A real client can be
  pointed at it with a throwaway keypair that holds nothing.
- **Never use it as a real payment endpoint.** It will "accept" payment for
  free. Bind it to localhost for tests; do not expose it publicly as if it were
  a real x402 server.

Because the standalone CLI server listens on a port you choose, treat it like
any local dev server.
