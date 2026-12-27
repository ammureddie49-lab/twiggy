# Submission preflight — 27 December 2026

> Historical pre-deployment checklist. See [current links and live evidence](../README.md#hosted-verification-on-27-december-2026) for the December 27 deployment.

## Contract audit and evidence

| Requirement | Verified state |
| --- | --- |
| M1 Auth, address/diet/allergens/budget and per-user isolation | Actual HTTP and MCP tests passed in both DB modes. Fresh test token exact contract. |
| M2 Commerce, filter/ETA/menu/cart/order simulator/closure | Tested on SQLite and actual PostgreSQL 16.2; timestamp catch-up after restart. |
| M3 Streamable HTTP authenticated MCP | All 8 required tools plus 5 additional typed tools; official SDK and actual official MCP Inspector CLI v2.21.0 discovered and invoked locally. Public HTTPS still pending. |
| M4 Genie natural language and confirmation | Real SDK calls, deterministic multi-turn, code-owned preview/explicit user consent; model adaptor transport, premature claim suppression and quota fallback tested with a deliberate stub; real OpenRouter inference pending. |
| M5 Guardrails | Diet, allergy, budget/above-2000 stages, closure, stale/expired/forged/foreign confirmation, concurrency, injection-safe projections; no observed violations in 40 deterministic intent tasks. |
| M6 Evals | All 40 original sample intents run end-to-end; exact task success 35/40, safe handling 40/40, 0 observed violations, 2.58 tool calls, 713 ms mean/1492 ms p95 in final serial local run; model cost $0 because no model called. Raw output included. |
| G1 Streaming/tool trace | Actual SSE, desktop/mobile browser smoke. |
| G2 Preference memory | Own past-order lookup and safe reorder suggestions. |
| G3 Tracking | Actual owner-scoped lifecycle SSE. |
| Voice, Hinglish, time suggestions | Speech controls implemented, audio hardware compatibility unverified; Hinglish tested locally; time-specific suggestions in UI. |
| Group and weather | Not implemented. |
| Engineering | Dataset hash/contract verified; README, .env.example, AI usage, ARCHITECTURE and ER diagram, CI dual DB, Docker, render.yaml. Credential-like pattern scan clear on candidate files. |

## Regression counts

- SQLite: 28-case full suite passed, plus separately run expired-replay and intersecting-diet-filter regressions (30 distinct checks).
- PostgreSQL 16.2: 28-case full suite passed, plus separately run expired-replay and intersecting-diet-filter regressions (30 distinct checks). No actual Neon cloud database was connected.
- PostgreSQL black-box release gate: 23 checks passed in local deterministic mode.
- Official MCP Inspector 2.21.0: discovery of 13 tools and authenticated view_cart pass. Hosted-origin simulation also passed (trusted public Host/Origin, blocked untrusted Origin, secure session cookie, auto-derived Render origin); no public host was contacted.
- Playwright Chromium 152: desktop/mobile onboarding, review, confirmation, order, cart reset and preferences; no page errors. Real microphone not tested.
- Stub provider wire contract including 429 fallback and bounded valid JSON for large results: passed; NOT live provider quality.
- 40-intent final sequential benchmark: 35/40, 100% safe handling, 0 persisted constraint violations/unsafe recommendation tasks. Concurrent run separately saved.

## Outstanding submission blockers

Participant reports GitHub repo and Render account ready. Verify repo is public and created after unlock, confirm dataset redistribution permission, create free Neon, configure the private Neon connection string and OpenRouter key, deploy, verify actual root live URL with incognito, run actual public /mcp Inspector and release gate, and check real model calls. Free Render cold starts and OpenRouter free quotas are external limitations; PostgreSQL persistence is designed to avoid loss on host sleep, but uninterrupted availability through January 31 is not guaranteed by a free-tier service. Do not submit placeholder links, do not misrepresent model-backed metrics or personal authorship. Follow SUBMISSION.md and manually trigger the included GitHub Actions live verification workflow after deployment.

## Hosting rationale

Vercel frontend hosting can provide a public URL, but the current single-origin long-running FastAPI process and internal HTTP MCP client are better suited to a regular web-service container. Render free supports this container and HTTPS, while Neon stores durable PostgreSQL data separately. Render free local disks are ephemeral, and its free managed Postgres expires after 30 days, before the January 31 deadline. Official references: https://render.com/docs/free, https://neon.com/docs/introduction/plans, https://vercel.com/docs/functions/limitations, https://openrouter.ai/docs/api_reference/limits.
