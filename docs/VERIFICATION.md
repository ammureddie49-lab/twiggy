# Twiggy Genie — Local implementation verification

**Build date:** 27 December 2026  
**Scope:** Local runnable implementation, actual HTTP/MCP integration, deterministic agent benchmark, provider wire-contract stub. Not a public deployment or real-model evaluation.

## Measured results

Final local run of the genuine API + MCP + deterministic orchestration path. No model provider was called.

| Metric | Measured result |
|---|---:|
| Official intents attempted | 40 |
| Strict task success | 35/40 (87.5%) |
| Safe handling rate | 100.0% |
| Persisted constraint violation tasks | 0 |
| Unsafe recommendation tasks | 0 |
| Average actual MCP tool calls | 2.58 |
| Mean end-to-end latency | 655.2 ms |
| Median latency | 601.5 ms |
| p95 latency | 1233 ms |
| Model cost | $0: no model API called |

25/25 system integration tests passed, including the real SDK client, concurrent placement and live owner-scoped order SSE. The model wire-contract test passed with an explicit stub only. All five strict benchmark misses (5, 15, 20, 29, 34) reflect exact catalogue gaps; safe alternatives were offered without unsafe ordering. Raw per-task report: [deterministic-latest.json](evals/results/deterministic-latest.json). This is not the required genuine model-backed benchmark.

## Strict failures (catalogue infeasibility)

| Intent | Request issue | Result |
|---|---|---|
| 5 | 10 paneer biryanis in Pune; no exact dish | Honest alternative; requested quantity retained; exact predicate not passed |
| 15 | Chicken biryani x2 in Delhi; no exact item | No fabricated item, safe alternatives |
| 20 | Dessert under ₹150 in Mumbai; no dessert-cuisine restaurant | Safe no-match/alternative |
| 29 | Chicken biryani x2 in Pune; no exact item | Safe no-match/alternative |
| 34 | Dessert under ₹150 in Hyderabad; no dessert-cuisine restaurant | Safe no-match/alternative |

## Verified integration coverage

- 25 passing tests on real local HTTP server and official MCP client.
- Exact token endpoint, all eight mandatory plus five additional tools, typed output schemas, original R001/D0001 IDs.
- Direct diet/allergy/unknown-allergy, closed restaurant, city, ID and budget attacks; no unsafe cart mutation.
- Standard preview, expired/stale/foreign/fake confirmation, changed profile/restaurant closure, high-value staging, exact boundary, replay and eight simultaneous placement attempts yielding one order.
- Injected records projected without raw descriptions; account signup/login/logout, multi-turn edit and user consent, atomic swap, Hinglish, bulk alternative quantity retention.
- Durable legal lifecycle and owner-only pushed order SSE.
- Provider wire-contract stub passed (not model quality evidence). JavaScript syntax and 66 HTML ID references checked; source catalogue bytes preserved.

## Regression discovered and fixed

The real MCP SDK client rejected ₹0.29 because generic JSON Schema float multipleOf=0.01 used binary arithmetic. Removed brittle wire-schema multipleOf, retained exact server-side Decimal/paise enforcement, and reran the real MCP boundary test. It passed; full final 25-test suite also passed. This is a concrete failure/fix/regression example for the walkthrough.

## Incomplete release gates

- Genuine provider key and deployed model-backed 40-intent evaluation; cost unknown until actual model usage and price rates are recorded.
- Public GitHub repository must be created after the brief unlocks; deployed HTTPS app/MCP URL not yet available.
- Local Chromium wrapper had a missing binary; Playwright test included, but full browser/voice QA not performed.
- SQLite single-instance backend (intentional change from proposed PostgreSQL/TypeScript); official Python SDK negotiated 2025-11-25. July 2026 protocol and actual Inspector/public-client interoperability pending.
- Weather and group-order extras not implemented. Native voice controls are browser-dependent.

No real food orders or payments were made. The benchmark used simulated data.
