# Contributing

Thanks for your interest! The aim is a **small, faithful, dependency-light**
test double for x402 clients. The 402 challenges it emits should always stay
spec-faithful (they're validated in CI by running `x402-doctor` against the
mock), so changes there deserve care.

## Getting set up

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Before opening a PR

Run what CI runs:

```bash
ruff check .            # lint
mypy x402_mock_server   # type-check
pytest -q               # tests (incl. the x402-doctor dogfood)
```

Please:

- Keep full type hints + docstrings (house style).
- Add a test for new behaviour, including a new failure preset.
- Keep the emitted 402 spec-faithful — the dogfood test must keep passing.
- Never add real cryptographic verification: this is a behavioural mock by
  design (see [SECURITY.md](SECURITY.md)).

For **security** issues, follow [SECURITY.md](SECURITY.md) rather than filing a
public issue.
