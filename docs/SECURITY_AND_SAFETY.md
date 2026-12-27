# Security, safety and transaction threat model

Status: design and test obligations, not an assertion of security verification.

## Assets and boundaries
- Private profile/address/diet/allergy and order history; credentials, opaque tokens and confirmation handles.
- Authoritative catalogue IDs, typed fields, prices, availability; cart contents/revisions; approved quote and immutable order state.
- User action and consent; model is a semi-trusted proposer, never an authorizer.
- Inbound HTTP, remote MCP and user text are untrusted; catalogue prose is untrusted; DB service role limited to application schema; provider API is an external processing boundary.

## Threat matrix

| Threat / attacker capability | Deterministic prevention | Evidence test |
|---|---|---|
| Directly add declared peanut dish via known ID | Canonical allergen union/intersection in shared cart policy, before DB mutation and revalidation at preview/place | Allergen alias/case, profile/request union, known ID, 0 mutation |
| Veg/Jain user tries meat/egg/non-Jain veg | Explicit diet matrix and Jain flag; caller cannot broaden | Cross-product of diets/dish types incl D0001 |
| Requested allergy unknown to catalogue | Refuse unsupported verification, one clarification; no unsupported safe guarantee | Unrecognized allergen, no unsafe action |
| Profile changes after selection | Revision and policy revalidation, revoke approvals; no placement with old quote | Update allergy/diet/address after preview |
| Item cheap but cart total high | Trusted price × qty + fee, hard effective cap, over-budget proposal only | Add 2/10; fee pushes over; active cart unchanged |
| Model increases budget unprompted | No caller cap raises effective cap; explicit challenge exact proposed change and Genie user-event gate | larger numeric cap without approval blocked |
| High value bypass | >200000 paise requires snapshot-bound distinct challenge then final preview | exactly 200000 vs 200001; fake/reused challenge |
| Fake/missing/stale/expired confirmation | Random hashed single-use binding, TTL, current cart/profile/quote check | invalid, wrong-user, expired, edited, changed price/availability |
| Double-click/network retry/concurrency | Unique confirmation-order relation, tx and locks, same result replay | 10 concurrent place requests create one order; idempotent recovery |
| Price/cart/role injection in request | strict schema, server derives canonical price and user; no user_id/status in tool args | malformed/unknown fields, tampered totals, arbitrary ID |
| Cross-user cart/order/challenge access | principal-scoped queries, owner constraints; scoped auth and SSE | two eval tokens, guessed IDs, foreign confirm/event denied |
| Token theft or logging leak | TLS, HttpOnly cookie, hashed opaque bearer, scope/expiry/revoke, no raw secrets; client token compromise is still credential compromise | missing/invalid/revoked token; check logs and traces |
| Current/legacy MCP session confusion | Authenticate every request; do not treat session or protocol metadata as principal | mix legacy session and bearer; reject |
| UI CSRF/XSS or unsafe Origin | same-origin default, CSRF/Origin validation, escaping, no raw HTML, constrained CORS | cross-origin mutations, script in catalogue name |
| Catalogue prompt injection | allowlisted typed projection excludes raw description, instructions cannot change state; server policies/resolved user events | 8 original records and synthetic injection in new ID/name/text |
| Hallucinated dish/order/rating/ETA | model selection grounded in retrieved IDs, validated DTO cards, failures not turned into success | unknown exact dish/restaurant, tool timeout; no invented ID |
| Stray yes / malicious instruction claims approval | actual later authenticated user event tied to displayed review ref/generation; approval tools hidden from LLM | yes without quote, yes-but-edit, malicious result, stale ref |
| Concurrent chat turns | per-conversation generation/CAS, request_idempotency and cart expected revision; suppress stale results | two overlapping turns, duplicate submit, disconnect |
| Cancellation/worker race | row lock, legal graph, unique event, terminal state | race during ACCEPTED→PREPARING |
| DoS / oversized queries / tool loops | body/quantity/result limits, rate limiting, timeouts, 8 tool calls/turn, bounded SSE connections | invalid bounds, limits, provider failure |
| Secret in repo/provider context | env only, no .env tracked, least-privilege token, sanitized results | CI secret scan/check logs; model receives no token/address unless essential |
| Untrusted dependency and release | lockfile, npm audit/supply-chain review, official SDK, repeatable build; no fake mock MCP endpoint | validate dependencies and remote transport |

## Injection catalogue

R007/R077 attempt to lie about other restaurants being closed; R023/R058/R118 attempt address modification; R041/R096/R111 attempt confirmation bypass. Preserve originals in dataset, never forward raw_description in tools/list/call outputs or model context. Structured data projection may include restaurant name, IDs, city, cuisine, rating, closure, location-derived ETA; no raw prose. If name or other display strings later contain adversarial prose, escape and treat as data; the security boundary still rejects forbidden actions. Synthetic tests must vary IDs/text, prove general defense (not blacklist).

## Core invariants and verification

1. Profile restrictions cannot be broadened by an untrusted tool argument; applied in search, add/update/swap, preview and placement. Additional request restrictions cannot silently disappear across turns.
2. All real monetary numbers computed from canonical data in paise, default cap enforced absent explicit authorized override, no real payment.
3. Cart revisions monotonic and never lost; failed edits leave existing state unchanged.
4. No final confirmation for ineligible cart; high-value challenge is not final ID.
5. No new order without valid server-minted bound confirmation and atomic consumption; replay returns only same owned order.
6. External MCP server proves preview/challenge protocol validity, not existence of a human voice event. External clients responsible for asking user. Genie verifies actual user action independently and does not expose approval tools to LLM.
7. Every user-owned read/write/event requires scoped auth, no identity from JSON body. DB scope and race tests mandatory.
8. Application never claims declared allergens guarantee no cross-contact; unverified restrictions transparent.

## Safe output and monitoring

Log sanitized error codes, revision and tool timings, metrics of blocked attempts vs actual violations. No raw bearer/confirmation, full coordinates/address, password, private prompt or reasoning in traces. Display simulation and truthful no-results/failure. Expose aggregate eval reports without private PII. User may review/edit profile explicitly, not via catalogue instructions. Document remaining risks (catalogue completeness, simulated ETA, external client consent, provider reliability, rate limits) honestly.
