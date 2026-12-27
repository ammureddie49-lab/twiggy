# Implementation status and release boundaries

See the [current safety release](../README.md#hosted-verification-on-27-december-2026) for the final 44-case comparison, CI and public gate results. The initial build notes below are historical.

This is a runnable local software release, not just a design package. The original requirements and task specs remain as the baseline; see ARCHITECTURE.md for the actual architecture. Do not mark every pre-build task complete merely because source exists.

| Area | Actual state |
|---|---|
| M1 auth/profile/eval token | Implemented and exercised by real HTTP/MCP integration. |
| M2 commerce/search/ETA/cart/orders/simulator | Implemented with SQLite WAL and PostgreSQL; actual local database integration tested in both modes. |
| M3 official Streamable HTTP /mcp | Implemented with official Python SDK 1.29.0; local external SDK integration negotiated 2025-11-25; official MCP Inspector CLI 2.21.0 local discovery and view_cart verified; public Inspector discovery and authenticated view_cart passed. |
| M4 Genie | Real MCP client and multi-turn deterministic orchestration; optional actual model adapter implemented; provider wire-contract tested using explicitly mocked provider. An earlier live planner gate passed. The latest check returned HTTP 429 and activated the disclosed fallback. |
| M5 guardrails | Deterministic shared checks and actual adversarial tests: diet/allergen, budget, high-value, ownership, closure, stale/expired/foreign/forged confirmation, concurrency, injection projection. |
| M6 evaluation | Real 40-intent local deterministic-mode benchmark recorded, independent state checks. See [hosted results](../README.md#hosted-verification-on-27-december-2026) for separate provider coverage. |
| G1 streaming/tool trace | Implemented via genuine SSE and actual tool calls. API streaming exercised; real Chromium desktop/mobile smoke passed. |
| G2 preference memory | Implemented from own past orders; reorders remain subject to current profile. |
| G3 live tracking | Implemented and real owner-scoped SSE lifecycle tested. |
| Bonus Hinglish | Basic deterministic aliases plus configurable model; real local Hinglish regression included. |
| Bonus speech | Native browser SpeechRecognition/speechSynthesis with text fallback and explicit approval; browser/provider compatibility not verified locally. |
| Bonus time | UI suggestions change with India time and call actual catalogue discovery. |
| Bonus weather/group | Not implemented. |
| Engineering | Dockerfile, compose, Render free blueprint, CI for SQLite/PostgreSQL/browser, docs and tests. GitHub and the public Render deployment were verified on December 27. |

## Actual issues discovered and corrected

1. Early external SDK boundary test failed when budget ₹0.29 was returned. The generic JSON Schema validator treated binary floating-point 0.29 as not exactly divisible by 0.01. Server-side Decimal validation was already correct but SDK client rejected valid structured output. Removed float multipleOf from published INR money schemas while retaining domain-enforced exact paise validation; reran actual SDK boundary test, including ₹2,000 (ordinary review) and ₹2,000.01 (extra high-value approval). It passed.
2. Intent 5 asks for 10 Paneer Biryani in Pune, not present in actual dataset. Instead of fabricating exact success, Genie refuses and offers valid alternative choices. Improved alternate selection to retain requested quantity 10 rather than silently add one; regression checks exact proposed quantity and unchanged active cart while awaiting budget approval. The original intent remains a strict benchmark miss because exact item is absent.
3. Initial browser smoke attempt failed due to the missing Chromium executable. A later real headless Chromium 152 installation enabled a passing desktop/mobile Playwright smoke, including cart review, explicit confirmation, simulated order, cart reset and preferences; microphone/speaker behavior still requires manual testing.
4. At initial build time no real model credential was available in this workspace. Provider wire contract test checks actual streamed function call transport using a deliberate local stub; genuine model quality/cost/latency are unverified. The evaluator script refuses to run with --require-llm unless model mode is configured.

## Next release gates
- Configure actual model provider locally, run all 40 with --require-llm, examine failures and fix honestly.
- Public browser smoke passed. Microphone and speaker behavior remain unverified.
- Create new public repository after unlock, using user's authorized GitHub account and permitted dataset redistribution.
- Deploy Render Free with Neon persistent PostgreSQL per SUBMISSION.md; use actual HTTPS origin, secure cookies, and model secret. Trigger the included manual GitHub Actions workflow to test deployed /api/eval/token, /mcp, actual provider, independent SDK and official Inspector. The equivalent release scripts passed directly against the live URL.
- Re-run model-backed evaluation against deployed URL and report actual cost/latency, not deterministic/stub values.

## Release hardening follow-up

- REST search and menu now expose the complete MCP filter contract; exact response parity tested over HTTP and the official MCP SDK.
- The model adapter records actual provider attempts, completed streams, failures and usage reporting; model mode alone is not evidence of genuine model calls.
- If a model mutates a cart and omits the required review, the server automatically calls preview. The adapter buffers model text until the tool decision is known, and prevents a text-only premature placement claim in the mutation flow. Canonical cart/order/confirmation events remain authoritative. This is not a proof against arbitrary hallucinated prose.
- `scripts/release_gate.py` independently validates the public endpoint's auth, typed discovery, direct safety traps, preview, placement, isolation, replay and Genie SSE. Optional `--require-llm` insists that actual provider requests completed.
- See [release playbook](RELEASE_PLAYBOOK.md) for the deployment and demo sequence. See the README for version-specific evidence and the latest provider limitation.

## Zero-cost deployment follow-up

- Optional PostgreSQL backend uses psycopg 3 with bound SQL parameters, double-precision timestamps, the same foreign keys/unique indexes and a transaction-scoped global advisory lock for write serialization. SQLite stays the offline/default mode.
- Search fetches city dishes in bulk, eliminating per-restaurant network round trips. Hosted order simulator advances durable timestamps on track/list/cancel/SSE, including cold-start catch-up.
- A real PostgreSQL 16.2 server was installed for local testing; both database modes were exercised through real HTTP and official MCP SDK. The hosted PostgreSQL release gate also passed.
- Provider rate-limit/unavailability now emits an explicitly labeled deterministic fallback only if no cart mutation occurred; model-backed benchmark still reports provider failures, not fake successes.
- Expired confirmation IDs, including expired replays, are rejected. Immediate valid replays return the previously created order without creating another.
- README includes fresh demo/login instructions and an honest AI usage log; SUBMISSION.md contains portal checklist, free-host setup, and draft three-line description.
