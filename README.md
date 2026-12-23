# Atlas Pulse Replay

**Offline regression checks for swap quote integrations.**

Replay lets Solana application developers reproduce quote failures deterministically before changing routing or quote-handling code. It supports both normalized fixtures and saved Jupiter quote-only responses; it is not a network API client, a swap simulator, or a trading engine. No wallet, key, network access, dependencies or transactions are required. The initial fixtures are synthetic, not captured market data.

## Quick start

Python 3.10+ is sufficient. From the repository root:

```sh
python3 -m atlas_replay fixtures/synthetic.json
python3 -m atlas_replay.jupiter fixtures/jupiter_synthetic.json
python3 -m unittest discover -s tests -v
```

The runner checks 20 sample scenarios, including stale quotes and slots, missing routes, timeout, rate limits, asset and amount mismatch, impact and price divergence. Output is a deterministic JSON regression report. Exit 0 means all expected observations match; 1 indicates regression; 2 means invalid suite. PASS means the configured observational checks passed, not that a transaction is safe or authorized.

## Fixture format

`schema_version: 1`, `cases`: array of objects containing unique `id`, `observation`, and `expected` ordered list of diagnostic codes. See [sample fixtures](fixtures/synthetic.json). An observation has `status` (`ok`, `no_route`, `timeout`, `rate_limited`, `error`). For `ok`, supply input/output identifiers, requested and quoted input amount, output and minimum output amounts (integer atomic units), reference output amount (decimal string, same atomic units), price impact in basis points (decimal string), quote and observation timestamps in milliseconds, and quote and observation slots. Normalize third-party API payloads locally before passing them to Replay. No real mint addresses or raw response captures are required.

Default example policy: quote age ≤5 seconds, slot lag ≤20, impact ≤100 bps, reference divergence ≤50 bps. These are illustrative test settings, **not trading recommendations** or a comprehensive transaction safety policy. Python callers can supply their own `Policy` to `evaluate`.

## Jupiter capture adapter (v0.2.0)

Run the second command above to replay 16 additional, explicitly synthetic captures shaped after the [Swap V2 Order](https://developers.jup.ag/docs/api-reference/swap/order) and [legacy V1 Quote](https://developers.jup.ag/docs/swap/v1/get-quote) documentation. V1 is retained for archived integrations; prefer V2 for newer ones.

The capture envelope includes `format` (`jupiter-v2-order` or `jupiter-v1-quote`), `http_status`, a quote-only `request` (input/output asset and amount), `response`, `quote_received_ms`, `evaluated_ms`, optional `observed_slot`, and optional `reference_output_amount`. See [capture examples](fixtures/jupiter_synthetic.json). A timeout may be encoded as `transport: timeout`. Preserve the original timestamps externally and use the same units for the quoted output and reference. No real request or quote is fetched by Replay.

The adapter compares requested vs returned assets and amounts, flags expired and stale captures, impact magnitude, missing routes, divergent reference output, HTTP failures, and unsupported quote modes. Impact conversion differs across the documented versions: V2 `priceImpact` is in percentage points (multiply by 100 for bps), V1 `priceImpactPct` is a decimal ratio (multiply by 10,000). If V2 only has the legacy field, Replay uses that ratio. Missing slot, reference or expiry are explicitly reported as `not_checked`, not invented. PASS with skipped checks does not establish transaction safety. It rejects non-quote-only payloads with nonempty transaction or taker identifiers. Do not share raw production logs: retain only documented quote fields/metadata, remove transaction bodies, identifying data and headers, and use synthetic asset aliases when reporting bugs.

## Status

v0.2.0 adds offline Jupiter response-shape checks (36 total regression scenarios). Real sanitized third-party captures and external adoption have not been verified. Next: feedback from Solana developers, capture minimization tooling, and more regression examples.

## Contributing

Submit small reproducible synthetic fixtures and tests. Never include credentials, wallet details, private transaction logs or proprietary trading rules. Run the test suite before proposing changes. Report suspected security issues privately to a maintainer rather than sharing sensitive details in a public issue.

## License

MIT, applying only to this standalone repository. Atlas Pulse, Atlas Engine and their private infrastructure are not part of this release.
