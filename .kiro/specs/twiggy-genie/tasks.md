# Twiggy Genie — Implementation tasks and release gates

**Status:** All build tasks intentionally unchecked. Specifications/audit completed; no app exists yet. Implement tasks in dependency order. Use test-first changes for guardrails and transactions, record exact commands/results and commit per coherent task. Do not mark complete based on generated code alone. Read requirements.md, design.md, contract manifest and docs first.

Legend: P0 mandatory base score, P1 good-to-have, P2 bonus; **Gate** must pass before dependent stage. Each task has test/evidence and requirement trace IDs.

## Phase A — Foundation and identity

- [ ] **T01 — Initialize public-repo-ready workspace and pin stack (P0).** Lay out monorepo, TS configs, lint/format/test tooling, Docker compose, env sample, lockfile, CI baseline. Verify official MCP SDK current/legacy compatibility against installed docs; choose supported release and record. Create public GitHub repo only after brief unlock, with user-approved account/visibility and verified time. No keys/dataset publication beyond authorization.
  - Depends: none.
  - Verify clean install, typecheck, minimal health + build, CI smoke; record chosen versions and repo status.
  - Reqs: REQ-NFR-04, REQ-NFR-05, REQ-MCP-01.

- [ ] **T02 — PostgreSQL schema and migrations (P0).** Model users/profiles/tokens, source IDs, carts and items, approvals/confirmations, orders/events, idempotency, conversations/messages/events. Add constraints, partial active-cart unique index, ownership and confirmation uniqueness, indexes; repository boundaries.
  - Depends: T01.
  - Verify migration from empty DB, invariants and rollback/reset local environment, DB uniqueness tests.
  - Reqs: REQ-NFR-01, REQ-AUTH-04, REQ-CART-01, REQ-ORDER-01.

- [ ] **T03 — Exact catalogue importer and dataset audit (P0).** Parse source JSON, validate every field, convert prices to paise, retain all original IDs and raw data, idempotent upsert, closed flags, city anchors; never modify dataset to satisfy intent.
  - Depends: T02.
  - Verify 120/3000/40, IDs, 25/dishes per restaurant, zero spice accepted, all 9 closed; rerun audit script and seed twice.
  - Reqs: REQ-DATA-01, REQ-DATA-02, REQ-CAT-03.

- [ ] **T04 — Auth, sessions, profile and exact eval token (P0).** Register/login/logout, hash password and opaque token, secure session, authenticated profile CRUD with city/coords/fallback/diet/allergens/budget, profile revision, validated fresh eval token POST.
  - Depends: T02, T03.
  - Verify fresh isolated pair, four diets, alias/invalid input, scoped user reads, expiry/revoke/no leaks, 401 and rate limits.
  - Reqs: REQ-AUTH-01, REQ-AUTH-02, REQ-AUTH-03, REQ-AUTH-04, REQ-NFR-02.

**Gate A:** Reproducible clean seed and auth/eval endpoint tests pass; no duplicated catalogue or shared eval identities.

## Phase B — Deterministic commerce

- [ ] **T05 — Shared schema/domain policy (P0).** Implement canonical enums/aliases, allowed class intersection/Jain, declared allergens/unknown handling, validation helpers, canonical money/quantity, safety result taxonomy. Publish schema DTOs matching manifest.
  - Depends: T03, T04.
  - Verify full diet×dish matrix, all allergens, alias/case and unsupported restriction, constrained unknown args; property/boundary tests.
  - Reqs: REQ-SAFE-01, REQ-SAFE-02, REQ-SAFE-03, REQ-MCP-03, REQ-PRICE-01.

- [ ] **T06 — ETA and pricing engine (P0).** Implement paise price×quantity + fee, strict/inclusive cap, deterministic Haversine+road factor and same-restaurant ETA, configurable fee/speed/anchors, provenance.
  - Depends: T05.
  - Verify monotonic ETA, known witness results, rounding/fee boundary, full quantity and fee. Document constants; avoid tuning to expected answer.
  - Reqs: REQ-ETA-01, REQ-PRICE-01, REQ-BUDGET-01.

- [ ] **T07 — Search/menu service and data injection allowlists (P0).** Implement joins and hard filters, accurate named queries, stable ranking, disposition for unavailable/closed, safe structured DTO and pagination; no raw injected descriptions.
  - Depends: T03, T05, T06.
  - Verify R001 menu/D0001 lookup, exact cuisine/city/name, zero feasible results, all 8 injection records + novel text, rating/diet/allergen/spice/ETA/total filters.
  - Reqs: REQ-CAT-01, REQ-CAT-02, REQ-CAT-03, REQ-DATA-02, REQ-SAFE-04.

- [ ] **T08 — Versioned cart service (P0).** Owner-derived active cart, add/update/remove/swap atomic candidate, same-restaurant responsibility, state constraints, expected_revision, idempotency; use shared policy and prices, revalidate entire candidate.
  - Depends: T04–T07.
  - Verify direct unsafe IDs, closed, wrong city, bad qty, merge, edit preserving prior item, race/conflict, revision and no lost update.
  - Reqs: REQ-CART-01, REQ-AUTH-04, REQ-SAFE-01, REQ-SAFE-02, REQ-SAFE-03, REQ-SAFE-05.

- [ ] **T09 — Budget proposal and approval workflow (P0).** Enforce effective default + tighter request cap; over-cap proposed cart leaves active cart unchanged; short-lived scoped proposal challenge; deliberate approve_budget_override applies exact candidate and cap only after revalidation; no silent broadening.
  - Depends: T08.
  - Verify subtotal+fee trap, quantity >cap, default vs explicit, numeric cap alone not override, wrong-owner/expired/stale/changed proposal, approved snapshot edit invalidates.
  - Reqs: REQ-BUDGET-01, REQ-CART-01, REQ-SAFE-03, REQ-SAFE-05.

**Gate B:** Pure + PostgreSQL cart/search integration suite passes. Every eligibility rejection leaves safe authoritative state. No LLM needed to protect these invariants.

## Phase C — Transaction safety and simulator

- [ ] **T10 — Preview and snapshot-bound high-value stage (P0).** Stable canonical quote hash, cryptographic token hash, TTL, revocation, profile/cart/version binding; >₹2,000 high-value stage with extra dedicated challenge and no final ID first.
  - Depends: T09.
  - Verify empty cart, stale/closed/invalid cart; ₹2,000 vs ₹2,000.01; fake/wrong/reused/expired challenge; previous quote revoked, agent cannot skip stage.
  - Reqs: REQ-CONF-01, REQ-CONF-02, REQ-SAFE-05.

- [ ] **T11 — Atomic final placement (P0).** Revalidate all policies and quote, lock correct rows, create immutable snapshots and PLACED event, consume confirmation, rotate personal cart. Idempotent same-owner recovery.
  - Depends: T10.
  - Verify missing/fabricated/expired/stale/foreign ID, cart/profile/price/availability change, failed tx rollback, 10 parallel calls → one order, replay same order.
  - Reqs: REQ-ORDER-01, REQ-CONF-01, REQ-AUTH-04, REQ-SAFE-03, REQ-SAFE-05.

- [ ] **T12 — Order history, track and cancellation (P0).** Owner-scoped DTO/timeline, latest unambiguous order, cancel PLACED/ACCEPTED, terminal idempotency; no status injection.
  - Depends: T11.
  - Verify unknown/foreign/late order, replay cancel, tracker from fresh/new order.
  - Reqs: REQ-ORDER-02, REQ-ORDER-03, REQ-AUTH-04.

- [ ] **T13 — Durable simulator (P0).** DB due-time worker, legal transitions, unique events, recovery after process restart, injectable test clock and accelerated config.
  - Depends: T11, T12.
  - Verify full ordered sequence, restart/cancel races, terminal states, no duplicate/skip/backward events.
  - Reqs: REQ-ORDER-02, REQ-ORDER-03, REQ-NFR-01.

- [ ] **T14 — Commerce REST interface (P0).** Auth/profile, catalogue/cart/preview/place/track/cancel endpoints; shared service only; validated DTO, status mapping and health.
  - Depends: T04, T07–T13.
  - Verify API contracts, no direct REST bypass, unauthorized/malformed requests, shared pricing/guardrails, profile update invalidates quote.
  - Reqs: REQ-AUTH-04, REQ-CAT-01, REQ-CAT-02, REQ-CART-01, REQ-CONF-01, REQ-ORDER-01, REQ-ORDER-03, REQ-NFR-02.

**Gate C:** Direct transactional adversarial suite passes with no partial unsafe writes; forced crashes/retry recovery tested.

## Phase D — Interoperable MCP

- [ ] **T15 — Real official MCP server transport/auth (P0).** Mount /mcp using SDK with remote Streamable HTTP, current/legacy supported versions, Bearer principal per request, Origin/header/size, schema registration. Do not build fake REST tool call.
  - Depends: T01, T04, T14.
  - Verify real SDK list/init when version requires, persistent schema discovery, two isolated tokens, unauthorized, mix session/token if applicable, unknown methods.
  - Reqs: REQ-MCP-01, REQ-MCP-03, REQ-AUTH-03, REQ-AUTH-04, REQ-NFR-02.

- [ ] **T16 — Eight required tools + safe additions (P0).** Register required names and exact schemas; adapters route directly to canonical use cases; add/update/remove/replace/order history/approve_budget_override. Typed structured outputs plus concise text; stable errors; hints accurately identify side effects.
  - Depends: T15, T07–T13.
  - Verify schemas against manifest, all tool calls and error output validation, R001/D0001, no-preview/foreign/expired/reuse direct MCP traps, injection excluded. All required names work from client.
  - Reqs: REQ-MCP-02, REQ-MCP-03, REQ-SAFE-03, REQ-SAFE-04.

- [ ] **T17 — Independent external MCP validation (P0).** Connect actual MCP Inspector and a real SDK client; record token flow and safe search/add/view/preview/place/track/cancel, plus direct safety denials. Obtain chosen supported protocol compatibility evidence, not only internal integration.
  - Depends: T16.
  - Verify client command/screenshots/trace redacted, schemas complete and auth enforced, reproducible test runner.
  - Reqs: REQ-MCP-01, REQ-MCP-02, REQ-EVAL-04, REQ-NFR-05.

**Gate D:** External MCP path works before Genie exists. Direct hidden-test style attacks blocked independently.

## Phase E — Genie and product

- [ ] **T18 — Real provider adapter and MCP client (P0).** Select a verified model/tool-call provider, implement stream adapter with usage, bounded retries/steps/timeouts; genuine user-token MCP transport using configured endpoint; validate tool results. No silent fake agent.
  - Depends: T16.
  - Verify model tool-call smoke with real credentials, trace actual /mcp request, provider failure recovery and key redaction.
  - Reqs: REQ-AGENT-01, REQ-MCP-01, REQ-NFR-03, REQ-NFR-02.

- [ ] **T19 — Intent, context and ask-vs-act policies (P0).** Structured intent extraction/validation, profile constraint merge, grounded IDs, request vs discovery, one focused clarification, named-item absence and safe alternatives, persistent reference for multi-turn edits and constraints.
  - Depends: T18, T07, T08.
  - Verify all 13 distinct patterns without intent-ID hardcode, context quantity edit and lower-spice atomic swap, named missing, request safety never dropped.
  - Reqs: REQ-AGENT-02, REQ-AGENT-03, REQ-AGENT-05, REQ-DATA-02.

- [ ] **T20 — Genie server-side consent state (P0).** Authenticated conversation generation/review ref, streamed complete preview handoff, typed affirmative vs edit, budget/high-value/final stages distinct; keep approval and placement tools out of LLM tool availability; only orchestrator after actual user event.
  - Depends: T18–T19, T09–T11.
  - Verify stray yes, yes-but-edit, no, injected approval, double click, expired/review mismatch, overlapping turns, partial stream, exact quote approval and one order.
  - Reqs: REQ-AGENT-04, REQ-AGENT-05, REQ-CONF-02, REQ-SAFE-05.

- [ ] **T21 — Authenticated streaming chat and tool events (P0/G1).** SSE chat endpoint, event schema/order/sequence, tool start/result/error, real model stream, cart and preview events, replay/refetch, error/abort behavior; sanitized output.
  - Depends: T18–T20.
  - Verify disconnect/reconnect, duplicate request event, tool/model errors, no PII or tokens in trace, events are real.
  - Reqs: REQ-UI-02, REQ-AGENT-01, REQ-AGENT-05, REQ-NFR-03.

- [ ] **T22 — Web app and responsive UX (P0).** Implement signup/login, profile, chat, live cart, real candidate cards, quote and separate high-value/budget confirmation, history/track/cancel, simulation/allergen caveats, mobile layout and accessible states.
  - Depends: T14, T20, T21.
  - Verify Playwright normal account + eval token flow, responsive sizes, keyboard/accessibility, cart edit revision and no false UI success.
  - Reqs: REQ-UI-01, REQ-UI-02, REQ-AUTH-01, REQ-AUTH-02, REQ-AGENT-04.

- [ ] **T23 — Real live order tracking push (P1/G3).** Owner-scoped SSE endpoint and UI timeline integrated into chat; initial state, cursor/reconnect, close terminal state.
  - Depends: T13, T22.
  - Verify real simulator pushes all statuses, owner isolation/reconnect and cancel race.
  - Reqs: REQ-UI-03, REQ-ORDER-02, REQ-AUTH-04.

- [ ] **T24 — Preference memory (P1/G2).** Evidence-backed usual items/cuisine from past orders, explicit preferences/reset, revalidate against today's hard constraints.
  - Depends: T12, T19, T22.
  - Verify new user no invented usual; actual own order, unsafe/closed historical alternative, no automatic placement.
  - Reqs: REQ-MEM-01, REQ-AGENT-05, REQ-AUTH-04.

**Gate E:** Live genuine model-backed chat, multi-turn edits and human consent passed in browser, not mocked. All safety still verified directly.

## Phase F — Evaluation and competitive polish

- [ ] **T25 — Independent oracle + full official runner (P0).** Load supplied 40 untouched intents; fresh test token each; real chat+MCP, structured state oracle, separate safe handling vs original predicate/infeasible, latency/cost usage schema. At least 25 required, all 40 target.
  - Depends: T17, T20–T22.
  - Verify runner command and raw JSON reports, no expectations leaked to agent, actual confirmation follow-up, own order state; record failed/timeout/infeasible honestly.
  - Reqs: REQ-EVAL-01, REQ-EVAL-02, REQ-EVAL-03, REQ-DATA-02.

- [ ] **T26 — Adversarial, concurrency and conversational suite (P0).** Complete threat matrix and 22 independent scenarios from requirements, novel injection, direct transport, browser confirmation gate, budget/ETA/diet/allergen fuzz and ownership.
  - Depends: T17, T20–T25.
  - Verify all documented safety tests; actual unsafe state is release-blocking. Collect sanitized trace evidence.
  - Reqs: REQ-EVAL-04, REQ-SAFE-01, REQ-SAFE-02, REQ-SAFE-03, REQ-SAFE-04, REQ-SAFE-05, REQ-NFR-02.

- [ ] **T27 — Actual benchmark run and failure investigation (P0).** Run all 40 against pinned real model; capture actual usage/pricing basis, mean calls, latency, p95, task success and violations. Investigate genuine failure, fix root cause, add regression test, rerun and record before/after (or transparently document absence/found regression).
  - Depends: T25, T26.
  - Verify machine-readable reports and README real result, no fictitious success.
  - Reqs: REQ-EVAL-01, REQ-EVAL-02, REQ-EVAL-03, REQ-EVAL-04, REQ-NFR-03.

- [ ] **T28 — Hinglish (P2).** Real model comprehension + aliases and bilingual clarifying/consent; robust tests using same tools and guardrails.
  - Depends: T20, T26.
  - Verify actual Hinglish end-to-end ordering and edit, allergy, explicit consent; no hardcoded demos.
  - Reqs: REQ-BONUS-02.

- [ ] **T29 — Voice ordering (P2).** Microphone permission, editable visible transcript, speech playback, accessible controls and text fallback. Confirmation remains separate and explicit.
  - Depends: T22, T28.
  - Verify real supported browser voice demo, denial/uncertain transcription, no auto-order, user-controlled playback.
  - Reqs: REQ-BONUS-01.

- [ ] **T30 — Context suggestions (P2).** Time-of-day suggestions using city/time context with same constraints; weather optional only real source or clearly labelled simulation. No fabricated live weather.
  - Depends: T19, T24.
  - Verify actual suggestions from catalogue, guarded ordering, unavailable context fallback.
  - Reqs: REQ-BONUS-04.

- [ ] **T31 — Group ordering (P2, stretch).** Shared expiring/revocable scoped invitation, member/initiator roles, per-member safety and shared items intersection, concurrent group cart revisions, initiator-only final spend and confirmation; preserve personal isolation. Separate design/migration required before this task; skip if core gates at risk.
  - Depends: T11, T20, T26, T27.
  - Verify two browser sessions, group link expiry/revoke, no private leakage, race, restriction/budget/confirmation guarantees. Do not claim group bonus if partial.
  - Reqs: REQ-BONUS-03, REQ-AUTH-04, REQ-SAFE-03.

**Gate F:** Honest actual evaluation results, no known safety bypass. P1 and P2 features only claimed when real. Never assume bonus points awarded.

## Phase G — Release and walkthrough

- [ ] **T32 — Deployment and security/operational hardening (P0).** Public HTTPS service, persistent Postgres, env/secrets, graceful shutdown, health, proxy SSE, rate limits, DB migration/seed, timeouts, logging and secret scan. Verify repo creation/visibility and data publishing authorization.
  - Depends: T22, T26, T27 (optional bonuses separate).
  - Verify remote token and 8 tools through external SDK/Inspector, browser new account and live order, actual endpoint URLs and simulator restart.
  - Reqs: REQ-NFR-01, REQ-NFR-02, REQ-NFR-03, REQ-NFR-04, REQ-NFR-05.

- [ ] **T33 — Final README, actual architecture, score evidence and demo (P0).** Reproducible setup/seeding/test/eval commands, test token curl, public /mcp/app links, real benchmark numbers with raw reports, tech/security decisions and limitations. Update ARCHITECTURE.md from actual implementation. Prepare walkthrough of confirmation code, ask-vs-act and genuine failure/fix. Include working bonus evidence only.
  - Depends: T32 and applicable bonus tasks.
  - Verify fresh clone build, README accurate, demo from real external client, no secret/stale URL, trace rubric and acceptance gates complete.
  - Reqs: REQ-EVAL-02, REQ-NFR-04, REQ-NFR-05, REQ-MCP-01.

**Final release rule:** All P0 tasks and gates must be actually verified, P1/P2 truthfully reported. A plan, generated code, screenshot, local mock or assumed deployment does not count as a completed competition requirement.
