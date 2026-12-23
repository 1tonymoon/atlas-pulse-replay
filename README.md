# Atlas Pulse Replay

**Offline regression checks for swap quote integrations.**

Replay lets Solana application developers reproduce quote failures deterministically before changing routing or quote-handling code. It consumes a small normalized JSON fixture format; it is not a Jupiter API client, a swap simulator, or a trading engine. No wallet, key, network access, dependencies or transactions are required. The initial fixtures are synthetic, not captured market data.

## Quick start

Python 3.10+ is sufficient. From the repository root:

```sh
python3 -m atlas_replay fixtures/synthetic.json
python3 -m unittest discover -s tests -v
```

The runner checks 20 sample scenarios, including stale quotes and slots, missing routes, timeout, rate limits, asset and amount mismatch, impact and price divergence. Output is a deterministic JSON regression report. Exit 0 means all expected observations match; 1 indicates regression; 2 means invalid suite. PASS means the configured observational checks passed, not that a transaction is safe or authorized.

## Fixture format

`schema_version: 1`, `cases`: array of objects containing unique `id`, `observation`, and `expected` ordered list of diagnostic codes. See [sample fixtures](fixtures/synthetic.json). An observation has `status` (`ok`, `no_route`, `timeout`, `rate_limited`, `error`). For `ok`, supply input/output identifiers, requested and quoted input amount, output and minimum output amounts (integer atomic units), reference output amount (decimal string, same atomic units), price impact in basis points (decimal string), quote and observation timestamps in milliseconds, and quote and observation slots. Normalize third-party API payloads locally before passing them to Replay. No real mint addresses or raw response captures are required.

Default example policy: quote age ≤5 seconds, slot lag ≤20, impact ≤100 bps, reference divergence ≤50 bps. These are illustrative test settings, **not trading recommendations** or a comprehensive transaction safety policy. Python callers can supply their own `Policy` to `evaluate`.

## Status

Initial release candidate v0.1.0. Current capabilities are fixture replay and regression comparison. Future work: documented Jupiter response adapters with sanitized captures, richer quote invariants, and feedback from external Solana developers. No claimed external adoption yet.

## Contributing

Submit small reproducible synthetic fixtures and tests. Never include credentials, wallet details, private transaction logs or proprietary trading rules. Run the test suite before proposing changes. Report suspected security issues privately to a maintainer rather than sharing sensitive details in a public issue.

## License

MIT, applying only to this standalone repository. Atlas Pulse, Atlas Engine and their private infrastructure are not part of this release.
