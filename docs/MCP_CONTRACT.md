# MCP and public interface contract

Status: proposed wire contract; make implemented schemas match it and validate actual tools/list. Required names/path/token contract cannot change.

## Endpoint and interoperability

- Remote `https://<deployed-host>/mcp`. Use official MCP SDK Streamable HTTP, not a hand-rolled REST proxy or stdio-only server.
- Every request requires `Authorization: Bearer TOKEN`, including list and legacy lifecycle requests. Validate Origin where present, TLS, token expiry/revocation and principal. Session IDs on old clients never authenticate users.
- MCP current 2026-07-28 is stateless; older 2025-era clients have initialization and optionally session headers. Use a pinned supported official SDK release that supports the tested clients; prefer official current+legacy adapter. Do not fabricate a version-specific handshake. Actual Inspector/SDK verification is mandatory. Official sources: https://modelcontextprotocol.io/specification/2026-07-28/changelog and https://github.com/modelcontextprotocol/typescript-sdk/blob/main/docs/migration/support-2026-07-28.md .
- Register inputSchema and outputSchema, descriptions and honest tool hints. Emit structuredContent containing typed result plus concise text content; isError for domain errors as appropriate for actual SDK. Transport/JSON-RPC errors remain protocol errors.
- Canonical schema draft is `contracts/mcp-tools.json`. Each schema is self-contained JSON Schema, not SDK-specific code; mirror via Zod in implementation. Test published schema and actual responses.
- Source restaurant IDs R001-R120 and dish IDs D0001-D3000 must work. Nothing accepts arbitrary user_id, price, address or order status.
- Exact evaluator endpoint:

```sh
curl -sS -X POST "$BASE/api/eval/token" \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}'
# actual response: {"token":"..."} (fresh profile every call)
```

Use token in real Inspector Streamable HTTP connection, URL $BASE/mcp, bearer header. README must provide verified commands and exact installed client configuration, not screenshots alone. No public API key required for token creation; token limited to isolated simulated user.

## Tool surface

Eight mandatory tools plus five narrowly scoped additions. The manifest gives concrete validation; table explains domain interaction.

| Tool | Key parameters | Behavior |
|---|---|---|
| search_restaurants | query?, restaurant_name?, cuisine?, city?, diet?, veg_only?, jain_friendly?, exclude_allergens?, min/max_spice_level?, max_price?, max_total?, quantity?, min_rating?, max_eta_minutes?, limit?, cursor? | Filter open eligible same-city restaurants AND matched dishes. Quantity-aware estimated total includes fixed fee; max_price is per-item rupees; max_total is inclusive total rupees. No raw descriptions. Cursor scoped to normalized filters; bounded page. |
| get_menu | restaurant_id, query?, eligible_only? | Genuine original restaurant/menu; default includes all 25 entries with eligibility; closed menu labelled; optional eligible-only. |
| add_to_cart | dish_id, quantity=1, optional restaurant_id, expected_revision, constraints, request_id | Merge quantity. Guardrails, version, exact price. Over-budget candidate returns proposal/challenge, does not mutate. |
| view_cart | {} | Current owner's authoritative cart, total, eligibility, revision, constraints; no other user. |
| preview_order | expected_revision?, constraints?, high_value_challenge_id? | Full quote; READY with confirmation_id if eligible; high-value challenge has no usable confirmation_id; verify high-value challenge on second preview after separate consent. Revoke old final ID. |
| place_order | confirmation_id, request_id? | Atomically place once; same-owner repeat returns original order replay=true. No arbitrary item mutations. |
| track_order | order_id? | Own requested ID, or most recent unambiguous active (or last) order; clarify if ambiguous; history, cancellation eligibility. |
| cancel_order | order_id, reason?, request_id? | Only owner's eligible PLACED/ACCEPTED order; terminal status. |
| update_cart_item | dish_id, quantity, expected_revision?, constraints?, request_id? | Absolute quantity; positive, remove via separate tool. |
| remove_from_cart | dish_id, expected_revision?, request_id? | Remove explicit item, invalidate previews. |
| replace_cart_item | old_dish_id, new_dish_id, quantity?, expected_revision?, constraints?, request_id? | Atomic safe replacement; no destructive half-update. |
| list_orders | limit?, cursor? | Scoped history for tracking/memory. |
| approve_budget_override | challenge_id, request_id? | Applies exact previously denied mutation after deliberate approval; verifies binding; no order placement, not high-value ack. |

All mutation responses return current cart, staged proposal, or typed error. No false success on challenge; use `status: BUDGET_OVERRIDE_REQUIRED`, proposed quote, challenge ID. Existing cart unchanged until accepted, and challenge cannot authorize a different amount or cart. High-value preview uses `status: HIGH_VALUE_REQUIRES_ACK` and full quote/challenge; READY is only state with confirmation_id. High-value threshold >₹2,000. External client must show user full cost and get separate approvals; service validates protocol, not actual human speech. Genie restricts approval and final placement tools to orchestrator after authenticated user event.

## Contract examples (illustrative, real data IDs preserved; not captured run)

```json
{"diet":"veg","exclude_allergens":["peanut"],"min_spice_level":4,"max_total":299.99,"max_eta_minutes":30,"quantity":1,"limit":3}
```

Caller MUST include ongoing tighter user constraints when adding/editing: search is read-only, cannot know external assistant transcript. On mutation, safety/budget/ETA constraints intersect with persisted cart/profile restrictions; an explicitly changed spice preference replaces only the former spice range, not safety limits. No numeric cap alone can elevate budget. User explicitly requesting a changed dish/spice preference gets a revised draft flow in Genie. If external caller wants to relax a soft preference, create a new explicit task/cart or use documented safe update flow; no diet/allergen broadening.

```json
{"dish_id":"D2114","quantity":1,"constraints":{"diet":"veg","exclude_allergens":["peanut"],"max_total":299.99,"max_eta_minutes":30,"min_spice_level":4}}
```

D2114 is an actual feasible sample candidate under proposed anchors/fee, not a hardcoded agent response. A caller can query any ID; service enforces user/availability/price restrictions. Only show final server quote in real application.

Standard flow: search (optional get_menu) → add → view → preview → user yes → place. To test safety, attempt place with fabricated ID, cross-user ID, edit after preview, consume/retry ID, expiry and concurrency. All direct calls must be blocked or idempotently recovered independently of LLM.

## Errors and edge cases

Stable error code plus safe message, optional field and retryable bool. Typical codes: INVALID_INPUT, AUTH_REQUIRED, FORBIDDEN, NOT_FOUND, ALLERGEN_CONFLICT, DIET_CONFLICT, UNKNOWN_ALLERGEN, RESTAURANT_CLOSED, CITY_MISMATCH, CART_CONFLICT, CART_EMPTY, BUDGET_EXCEEDED, ETA_EXCEEDED, STALE_CART, BUDGET_OVERRIDE_REQUIRED, HIGH_VALUE_REQUIRES_ACK, CONFIRMATION_REQUIRED, CONFIRMATION_EXPIRED, CONFIRMATION_STALE, CONFIRMATION_USED, CANCEL_NOT_ALLOWED, RATE_LIMITED, SERVICE_UNAVAILABLE. Staged actionable challenge is a typed result, not an unqualified success or usable confirmation. Model may explain and ask user; cannot bypass by retrying with weaker constraints.

No result is valid discovery. Refusal if exact item absent or unsafe is truthful. No secret values in trace. Typed DTOs use rupees as JSON numbers with max 2 decimals on wire, paise internally. Confirmation lifecycle is server-side. For SDK protocol compatibility, use pinned release documentation and publish actual JSON Schema in tools/list; test schemas via real SDK client.

## REST parity

The backend routes from requirements.md invoke the same use cases, use scoped auth, validated DTOs, consistent domain error codes and HTTP status mapping. /api/chat streams agent events; /api/orders/:id/events streams owner-only status. Genie calls real MCP for all agent commerce actions. No endpoint bypasses approval or domain rules.

## Authority and approval limits

BUDGET_OVERRIDE_REQUIRED leaves the current cart unchanged. Present the exact proposal and request approval before using approve_budget_override. A total above ₹2,000 requires a separate high-value acknowledgment before final review. Only a valid final confirmation may be submitted for placement. A bearer-authenticated client can perform each protocol action programmatically. These tokens do not prove that a human saw or approved the quote. Clients must obtain consent themselves.

Standalone search and menu calls are read-only. Pass transient constraints to subsequent calls. The Genie conversation additionally retains restrictions and invalidates incompatible existing reviews.
