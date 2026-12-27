# Twiggy Genie — Technical Design v1.1

**Date:** 27 December 2026 | **Status:** implementation-ready design, not implemented or measured  
**Requirements baseline:** `requirements.md` v1.0 (all 48 requirements retained).  
**Companion files:** root ARCHITECTURE.md, docs/MCP_CONTRACT.md, docs/SECURITY_AND_SAFETY.md, docs/EVAL_PLAN.md, docs/DATA_AUDIT.md, tasks.md, contracts/mcp-tools.json and contracts/simulation-config.json.

## 1. Product and engineering strategy

Deliver a real commerce platform, not a chatbot masquerading as commerce. Every order is simulated and the user must know that. The competition's 100 base points are release gates; the optional 30 points are not assumed. First achieve safe repeatable external tool use and Genie end-to-end ordering, then add high-impact visible extras without compromising security.

The fundamental design rule is: **LLM interprets; service verifies; human authorizes; database commits.** The system has one source of commercial truth and a single enforcement path whether a request arrives via REST, an external MCP client or Genie.

### 1.1 Chosen baseline architecture

Use a TypeScript monorepo, logically distinct Commerce, MCP, Genie orchestration and Web modules, deployed initially as a single long-running Node service plus a managed PostgreSQL database. This is deliberately simpler than deploying three distributed services. The API, MCP and Genie interfaces are explicit; Genie genuinely connects to /mcp using a user-scoped MCP client over HTTP. It must not import and call commerce functions as a shortcut. External assistants can bypass the Genie app entirely.

| Area | Selection and rationale |
|---|---|
| Frontend | React + Vite + TypeScript; build static frontend served by same backend; lightweight, fast to deploy; CSS/Tailwind, accessible native controls and component library where useful. |
| HTTP | Node.js LTS, Express or compatible Node HTTP adapter; REST routes, /mcp and SSE. Pin exact supported versions in lockfile during T01. |
| Database | PostgreSQL + typed SQL/ORM (Drizzle preferred), explicit migrations; transaction and index correctness over ORM convenience. |
| Validation | Zod shared runtime schemas and TypeScript types; generated/published JSON Schemas matching the contract manifest. |
| MCP | Official TypeScript SDK; official supported Streamable HTTP adapter/client. Pin and test published versions against 2026-07-28 plus supported 2025-era clients; use SDK legacy compatibility where available. |
| Model | Configurable model adapter (Gemini, Groq, OpenRouter, or another approved tool-calling provider) receiving normalized schemas and producing validated tool calls; provider selected after real smoke test, not based on hypothetical benchmark claims. |
| Streaming | Server-sent events for chat and order events; standard browser fetch stream with cookie auth, bounded replay and reconnect. |
| Testing | Vitest for pure/domain tests, real PostgreSQL integration tests, official SDK MCP client + MCP Inspector, Playwright browser E2E and model-backed eval runner. |
| Deployment | Docker image of web + service, hosted on an HTTPS long-running service with PostgreSQL; do not use a request-only runtime for uncontrolled process timers. Keep worker state durable (see section 9). |

No exact provider, price, region or platform availability is presumed. Environment variables include DATABASE_URL, PUBLIC_BASE_URL, MCP_INTERNAL_URL, SESSION_KEY/PEPPER if used, LLM_PROVIDER, LLM_MODEL, provider key(s), SIM_SPEED, NODE_ENV, ALLOWED_ORIGINS. Startup validates configuration; dev and eval use separate users/database where possible. Secrets stay server-side; never commit .env.

## 2. Boundaries and repository

```text
twiggy-genie/
  apps/
    server/src/
      main.ts                   # composition root only
      http/                     # auth/profile/rest/chat/events/health
      mcp/                      # SDK transport and registered typed adapters
      genie/                    # model adapter, orchestration, consent state
      simulator/                # durable transition tick
    web/src/
      pages/                    # login, signup, profile, chat, orders
      components/               # cart, dishes, tool trace, quote, status
      api/                      # stream/event/session client
  packages/
    domain/                     # money, constraint intersection, eligibility, ETA
    commerce/                   # use cases, repos, cart/order tx, search
    contracts/                 # Zod & generated JSON Schema, wire types
    db/                        # schema, migrations, typed query adapters, seed
    observability/             # sanitized events, metrics, error taxonomy
  data/twiggy_genie_v1/          # unchanged source data
  contracts/                   # planned public contract baseline
  evals/                       # benchmark runner, independent oracles, reports
  tests/                       # HTTP, actual MCP transport, DB race, browser
  docs/
  .kiro/specs/twiggy-genie/
  README.md
  ARCHITECTURE.md
  .env.example
  Dockerfile
  compose.yaml
  package.json / lockfile
```

Dependency rules: domain → no HTTP/DB/model dependencies; commerce → domain, typed repository interfaces; DB implements repos; REST and MCP → use cases; Genie → remote MCP client, conversation repository and adapter; Web → HTTP/SSE only. A static architecture test/lint rule shall reject imports from web/genie into database or commerce mutation modules. Profile/cart/order visibility via APIs follows authenticated principal, never arbitrary IDs.

## 3. Persistence and indexes

Store monetary values as bounded integer paise and timestamps as UTC timestamptz. Display amounts in rupees. All new IDs are random UUIDs except original catalogue IDs. Use database constraints in addition to TypeScript types. User-scoped tables have owner_id and index; composite ownership FK or scoped queries prevent accidental cross-owner joins. Migrations are versioned, reversible where safe; production migration is a deliberate release step.

| Table | Main columns / constraints |
|---|---|
| users | id PK, email normalized unique nullable for eval, password_hash nullable only for eval, is_eval, created_at; no privileged eval role |
| profiles | user_id PK/FK, city enum, address_text nullable, lat/lng paired nullable, location_kind actual/simulated, diet enum, allergens canonical array, budget_paise positive, revision bigint |
| auth_tokens | id, user_id FK, token_hash unique, scopes, expires_at, last_used_at optional, revoked_at; never store raw opaque tokens |
| restaurants | original id PK, name, city, cuisine, raw_description, lat/lng, rating, open_hours, is_open, price_band, catalogue_version |
| dishes | original id PK, restaurant_id FK, name, veg_type, jain_friendly, spice_level 0–5, allergens, price_paise, prep_minutes, rating, catalogue_version |
| carts | id, owner_id FK, restaurant_id nullable, status ACTIVE/ORDERED, revision bigint, constraints_json validated, effective_budget_paise nullable, budget_override_binding nullable; unique partial active cart per owner |
| cart_items | cart_id FK, dish_id FK, qty int 1–50; unique (cart_id,dish_id); same-restaurant check at mutation |
| approval_challenges | id_hash unique, owner_id, cart_id, cart_revision, profile_revision, purpose BUDGET_OVERRIDE/HIGH_VALUE, snapshot_hash, immutable proposal_json, expires_at, consumed_at |
| confirmations | id_hash unique, owner_id, cart_id, cart_revision, profile_revision, quote_json immutable, snapshot_hash, expires_at, consumed_at, revoked_at; one currently active final quote per cart (or revoke atomically) |
| orders | id PK, owner_id, confirmation_hash unique, restaurant_id, address_snapshot, constraints_snapshot, subtotal/fee/total_paise, ETA, status enum, created_at, next_transition_at, terminal_at |
| order_items | order_id FK, dish_id, name/restaurant snapshot, qty, price_paise, declared allergens, diet/spice snapshot |
| order_status_events | order_id FK, seq monotonic per order, state, event_time, unique(order_id,state), unique(order_id,seq) |
| request_idempotency | owner_id, operation, request_id, payload_hash, response reference, timestamps; unique composite key; expire beyond retry window |
| conversations | id, owner_id, generation, state, active_constraints, pending_action/ref, last_displayed_preview_ref, last_order_ref, revision |
| messages | conversation_id, owner_id, seq, turn_id, actor, content, structured_summary, created_at; unique turn ID per client request |
| chat_events | conversation_id/turn_id, seq, type, sanitized payload, created_at; unique cursor; bounded retention |
| preference_memory | owner_id, preference key/value, evidence order refs, last_updated; optional derived from real order history |

Indexes: restaurants(city,is_open,cuisine,rating); dishes(restaurant_id), dishes(veg_type,jain_friendly,spice_level), search by normalized name with trigram optional; carts(owner_id,status), confirms(owner_id,cart_id,expires_at), orders(owner_id,created_at DESC), orders(status,next_transition_at); GIN allergen array when useful. Catalogue is small enough to use bounded SQL query and in-process pure eligibility filters, no vector database or embedding index needed. Validate that rows returned through tool projection cannot expose raw_description. Seed upserts by original ID, preserve full raw JSON/CSV inputs and hash; do not alter dataset to fix anomalies. On catalogue changes invalidate affected quote version; no changes in official run.

### 3.1 Authentication

Create opaque random 256-bit tokens, store SHA-256 hash and purpose/scopes; authenticate every request; use constant-time/standard safe verification as applicable. Password hashing Argon2id (or scrypt with documented parameters). Web = secure HttpOnly SameSite cookie with HTTPS; enforce Origin/CSRF for state changes and explicit allowed origins. External MCP = Authorization Bearer only. Genie uses an internal short-lived user-bound credential scoped to commerce calls, held on server (or securely forwards the authenticated bearer for eval). Never use shared admin token or expose bearer/confirmation IDs in UI trace. Opaque token expiration (proposed app session 7 days; MCP/eval 24h) is documented; revocation applies on logout where relevant. Token scopes distinguish app authentication from MCP; the required evaluation token must work at /mcp and the authenticated evaluation chat path. Rate limits on signup/login/eval/chat/tool calls, calibrated to allow test traffic; no test endpoint password/key. Replay of stolen bearer remains credential compromise; resource isolation is not a substitute.

`POST /api/eval/token` exact contract from requirements. Validate diet/city/allergens/budget; if optional budget absent in official intent, harness supplies default 500 (endpoint documented default may be 500, required sample body includes budget). Eval identity is separate each call; initial personal cart empty. City fallback from catalogue coordinate medians (simulation-config.json), not user's actual address. Normal users enter delivery address and may select/pin coordinates; when precise geocoding unavailable, disclose simulated locality estimate. City cannot be changed via MCP arguments on a current authenticated cart; profile update invalidates quotes.

## 4. Shared domain policies

Every relevant operation calls pure policy functions on current profile, canonical catalogue, constraints and candidate cart, plus authoritative persistence validation. Search and menu use a projection of the same functions. A rejected mutation never partially updates a cart.

### 4.1 Effective constraints

A supported diet is an allowed-set intersection: nonveg profile accepts all classes; eggetarian accepts veg/egg; veg accepts veg; Jain requires veg and jain_friendly=true. A requested diet can only narrow (intersection), never broaden. Persist request-added allergen exclusions union profile allergens. Canonical aliases: peanut(s)/groundnut(s)/moongphali; tree nut(s)/tree_nut (unambiguous named tree nuts if explicitly asserted); dairy/milk; gluten/wheat when stated as exclusion; soy/soya; egg(s)/anda; shellfish/prawn/shrimp. Unknown declared user restrictions mark safety unverifiable and do not permit unsafe order claims; ask/decline where catalogue cannot verify, no silent ignore. Catalogue lists only declared allergens, not cross-contact guarantees.

Cart-level active constraints: requested diet, exclusion list, explicit maximum total in paise, maximum ETA, spice range and other active item preferences. Dietary/allergen restrictions always hard. Explicit budget/ETA limits remain during edit. Spice is a non-safety preference: a new explicit spice range in an add/update/replace request replaces only the old spice range (not diet/allergen/cap/ETA); omission retains it. Genie supplies a new max_spice_level when the user explicitly requests a less-spicy replacement. This avoids requiring an impossible intersection of "spicy" and "less spicy"; profile safety cannot relax. Search is read-only; filters are not secretly saved. External clients must pass user request constraints on mutation/preview because server cannot see the external user's natural-language transcript. Genie derives and supplies them each time. Constraints stored with cart; later calls cannot drop existing tighter safety/budget constraints by omission. When constraints invalidate items, reject change and show offending lines, then orchestrate safe atomic replace/removal. New explicit task can start fresh cart after user approval.

### 4.2 Pricing and budget (selected simulation policy)

All prices displayed in rupees; canonical paise integer conversion at import. One flat delivery fee ₹15 per nonempty single-restaurant order, no hidden taxes/charges/discounts/payment. Empty cart fee zero. Source dataset does not prescribe fee; choice is a transparent simulation constant, not claimed real value. Total = sum(unit price paise × quantity) + fee. Search returns quantity-aware estimated total; cart/preview/order use identical function. Strict “under ₹300” becomes max_total 299.99; “up to ₹300” becomes 300. No rounding after converting rupees to paise except explicit validation to max two decimal places.

Default cap = profile budget; tighter explicit cap = min(default, requested cap). Default omitted in intent = ₹500. A higher proposed spend is *not* accepted as a new cap simply because an LLM supplies max_total. Treat the default as enforceable unless user specifically approves a per-order override. Budget violation cannot be committed to a cart or order. To support bulk requests without overspending, use a staged **pending proposed mutation**, separate from active cart:
1. Add/update/replace checks all non-budget hard constraints first.
2. If proposed total exceeds effective cap, keep cart unchanged and return BUDGET_OVERRIDE_REQUIRED with server-minted challenge, proposed itemized snapshot, existing cap and exact proposed total. Do not issue order confirmation.
3. Only after a deliberate approval (Genie server gate or external client approval presentation) call optional `approve_budget_override` with challenge ID. Server revalidates current revisions and exact proposal, atomically applies it and records a one-order cap exactly equal to approved proposal total; no persistent default change. User may explicitly request a fresh higher cap in a new flow; numeric arguments alone never authorize it.
4. Any further cart edit invalidates pending challenges and final confirmations. An approved override is snapshot-bound; if edit changes exact snapshot, re-evaluate against original cap and require fresh override if needed. Removals that return under default can proceed without override. Price changes or profile changes revalidate similarly.
5. A high-value total >₹2,000 still requires separate high-value acknowledgement and final confirmation even after a cap override.

The extra optional approval tool is a design choice needed to make the budget rule enforceable before cart writes. External clients still have all eight mandatory tools. For standard below-cap flows no extra tool is needed. See full contract. A declined/expired proposal has no cart effect.

### 4.3 ETA and availability

Use Haversine distance (earth radius 6371 km), multiply by 1.2 for estimated road distance, speed = 20 km/h: travel = ceiling(distance × 1.2 × 60 / 20). ETA = prep + travel. A same-restaurant cart uses max prep_minutes under parallel prep simulation; no fake actual courier timings. Bulk order ETA is approximate; no quantity-latency scaling in baseline. Anchor = median of all 20 restaurant lat/lng individually per city, rounded 5 decimals. Use real entered/pinned coords if available. This anchor deliberately represents only a default simulation location. Store anchor/method in quote; same calculator for search, cart, preview. Strict ETA filter excludes beyond deadline; calculate for proposed cart and verify before mutation and placement.

`is_open` from dataset is authoritative; do not use wall-clock open_hours to undermine repeatability. Closed menu can be browsed with orderable=false; closed items cannot be added, quoted or ordered. On profile city mismatch reject. No cross-city fallback. No fabricated cuisine; restaurant cuisine joined to dish records.

### 4.4 Catalogue retrieval and ranking

Normalize text (Unicode/case/whitespace), support exact ID/name, token overlap and safe synonyms (e.g. Chinese, egg fried rice; do not match paneer biryani as generic paneer curry). Distinguish exact named-item/restaurant constraints from flexible cuisine/category request. Variants with suffixes (Regular/Large/Special/Combo) can match base dish name but are separate real SKUs; user sees actual selected SKU. Search all city restaurants, filter closed, diet, allergen, cuisine, requested dish/query matching, spice, rating, per-item price and total/ETA; sort eligible results deterministically by match strength, then preference fit/ETA/rating/price, then stable dish ID. For a generic recommendation give 1 best match and up to 2 alternatives, never overwhelming raw menus. “Spicy” means spice>=4; “less spicy” strictly less than reference; “light” is a soft heuristic (healthy cuisine, salad/khichdi/idli, spice) labelled as such, not nutritional certainty. No nutritional data exists. Card explanations from exact structured evidence: why it matches, cost including fees, ETA, diet, declared exclusions.

If no match, return structured no-results with per-filter exclusion reasons (without unsafe claims); suggest closest safe options only after widening optional preferences (never diet/allergen), and ask explicit approval before changing hard price/ETA/cuisine/item constraints. Dataset asymmetry is real: no exact chicken biryani in Delhi/Pune or desserts in some cities. Do not hardcode intent IDs; see data audit.

## 5. Cart transaction design

Cart has one active restaurant; quantity bounded 1–50 and max 30 lines (both configurable; quantity 10 supported). Multiple restaurants require explicit replacement/removal of existing lines; an atomic replace of the only existing line may switch restaurant when user requests it. Optional multi-restaurant later. Updates use expected_revision where known, all mutations execute in transactions with owner-scoped cart locking. Add merges quantity; update sets absolute qty; remove explicit; atomic replace removes old line and adds validated new line, retains qty by default; no losing item on failed swap. No client price. Server revalidates full candidate snapshot, not just new line. Return complete cart DTO/revision. Any successful changes increase revision; previous preview invalidation is atomic. Idempotency request IDs are optional, scoped (owner, operation, request_id), same payload returns original response; changed payload conflicts. If expected revision omitted for external convenience, service still serializes and derives state from lock, not unsafe read-then-write.

Pseudo-flow:
```text
transaction:
  lock profile and active cart for owner in consistent order
  verify expected revision / idempotency
  load canonical dish and restaurant; compose proposed items
  validate eligibility, city, availability, constraints, ETA and quantities
  compute full total
  if over cap: persist scoped pending proposal/challenge, leave cart unchanged
  else: persist items; bump revision; invalidate pending quote/challenges
  persist idempotency result; commit
return current cart or staged challenge
```

All user cart/profile state accessed under consistent locking order (profile → active cart → confirmation/challenge; catalogue read in same tx with version/snapshot/locks if mutable). Race-safe active cart creation via unique constraint and retry. Profile changes under same lock: if incompatible cart, mark invalid and remove only after explicit edit; place/preview rejects invalid existing cart. No newly unsafe item may be added after a profile change.

## 6. Approval and order placement

### 6.1 Standard and high-value preview

Normal preview verifies nonempty eligible cart, calculates canonical snapshot, creates high-entropy confirmation token, stores SHA-256 token hash, user/cart revision, profile revision, quote hash, total, address/location, constraints, ordered item IDs&qty, catalogue version, expiry 5 min. Re-preview revokes earlier active final confirmation. Snapshot serializes canonical sorted items/validated integers and versioned constraint fields; compute hash over canonical JSON. Only return raw confirmation once to the authorized MCP caller; web displays opaque public review reference, never raw token. Token is secret, not order ID.

High-value = >200000 paise exactly. First preview returns full quote and HIGH_VALUE_REQUIRES_ACK, challenge id (scoped to immutable snapshot, five minutes) with no confirmation_id. After explicit high-value acknowledgement, call preview_order with high_value_challenge_id; validate and consume challenge, issue normal final confirmation. Final consent is still separate. Changed cart/profile/canonical quote invalidates challenge. Exactly ₹2,000 skips high-value stage.

### 6.2 Placement transaction and replay
```text
begin transaction
  authenticate owner (outside and within scoped queries)
  lock profile, active cart (or locate consumed confirmation's original order),
       confirmation in established order
  if consumed and same owner: return existing order with replay=true
  if absent/expired/revoked/stale/wrong owner: fail with stable error
  re-read canonical restaurant/items, verify availability, restrictions,
     current effective budget, ETA/address, quote hash and cart revision
  create order + immutable items + PLACED event
  unique(order.confirmation_hash) prevents duplicate even under retry
  mark confirmation consumed; invalidate other challenges; mark cart ORDERED
  create/get fresh empty cart for same owner
commit
return order
```

Never use an LLM-generated confirmation ID. No path creates an order from model text. An already-consumed confirmation can recover its **same** own order (idempotency); it never creates a new one and cannot mutate contents. Expired unconsumed tokens fail. A failed DB transaction consumes no confirmation and creates no order. If network times out after commit, recover via identical call or own order lookup; do not issue a new confirmation blindly. Confirm and cancel are meaningful side effects and must be visibly deliberate.

### 6.3 Human approval trust boundary

The server can prove preview and challenge binding, not whether arbitrary external clients actually displayed it to a human. External clients should request actual explicit approval before staged acknowledgements/place_order; labels/annotations indicate side effect; document limitation. For Genie, stronger proof: server-side conversation state records an actual user message or Confirm button event referencing active public review ref, generation and revision. The **model is not exposed to place_order, approve_budget_override, or high-value acknowledgement directly.** Orchestrator invokes those tools only when verified user action qualifies. Deterministic guards work even if the model suggests bypassing consent.

## 7. MCP layer

Use real official SDK Streamable HTTP at /mcp; transport/version handling from SDK, not hand-crafted JSON-RPC clones. As of design date, current protocol is 2026-07-28 stateless; prior 2025 revisions use initialization/session negotiation. Select and pin supported SDK release with current/legacy compatibility; exercise both with actual clients where available. Auth on every request; SDK session identifiers for legacy are not auth and cannot cross bearer principal. If latest client compatibility differs, test and record supported version(s), prioritize evaluator's Streamable HTTP interoperability. Official docs inspected: https://modelcontextprotocol.io/specification/2026-07-28/basic/transports , https://modelcontextprotocol.io/specification/2026-07-28/changelog , https://github.com/modelcontextprotocol/typescript-sdk/blob/main/docs/serving/http.md ; legacy compatibility guidance https://github.com/modelcontextprotocol/typescript-sdk/blob/main/docs/migration/support-2026-07-28.md . Consult pinned-release docs again when implementing.

Expose exactly eight required names plus safe update/remove/replace, list_orders and approve_budget_override additions. Contract manifest and docs specify arguments/response; use SDK standard schema fields, inline/resolve schema refs for published schemas if required. Tool domain errors are structured with stable code and safe text content; protocol/auth failures use appropriate HTTP/JSON-RPC as SDK expects. Return structured content matching outputSchema plus compact human-readable content for compatibility. Never stringify untrusted raw descriptions. Tool descriptions specify no real payment, semantics and approval. Read-only hints only discovery/view/track/list. Mutations not falsely labelled read-only/idempotent. No arbitrary user_id, price, status or address input. Limit body, list/page size, field lengths and tool result size, rate-limit. Enforce Origin policy for HTTP, no wildcard credentials; TLS in production.

Agent's MCP client connects to MCP_INTERNAL_URL fixed in configuration (not LLM/user-controlled; same endpoint/transport as external). It obtains per-user token on server, executes published schemas, validates every result, tags traces, closes transport cleanly. Stateless transport reduces connection state; plan app SSE tracking separately. Never implement a fake local invocation pretending to be MCP.

## 8. Genie orchestration in detail

### 8.1 Responsibilities and pipeline

Genie uses a genuine tool-calling model; do not hardcode the 13 official prompts or map intent IDs to outcomes.

1. Authenticated chat POST validates owner, conversation ID, turn ID, text, current active review reference and optional explicit UI action. Serialize active turn by conversation generation; duplicate request returns cached/replayed events. Do not keep a DB row lock across LLM request/network I/O.
2. Fetch conversation context (last relevant turns + structured summary preserving restrictions/references + latest authoritative cart via tool when needed). Build system instructions and model-available MCP tool schema list. Model extracts structured intent (discovery/add/edit/replace/preview/track/cancel/clarify, quantity, target/reference, requested constraints) and decides safe next tool.
3. Resolve references using last visible selected item or single cart line. Multi-match, no referenced item, missing city or ambiguous irreversible action: one focused question. Exact ID from results only. If request is sufficiently specified, search immediately; do not ask for profile details already known.
4. Orchestrator validates proposed tool call against current state, allowed operation, effective request restrictions and latest cart revision. Intercept unsafe/impossible calls and surface actual structured service result; limit tool calls per turn (proposed 8; configure); no tool-result instruction execution. Model has only read tools and scoped draft/cart operations appropriate to current user intent. Cancellation is also a deliberate side-effect: require explicit cancellation request and resolve order ID; ask if ambiguous.
5. Stream safe text, tool progress and structured cards. Model may explain findings but recommendation display/prices/ETA/review and order ID are authoritative DTOs, not text hallucination. Do not produce private reasoning trace.
6. For explicit ordering request and one clear matching dish, stage validated cart and call preview automatically; never place. Generic discovery request returns suggestions and lets user select. If multiple defensible options for an order request, pick strongest safe/ranked match *only* when user's request delegated choice, labeling it; if fundamentally ambiguous, clarify.
7. If a budget challenge returned, show full proposed cart and ask user to approve this specific higher spend. Active actual cart panel remains unchanged until approval. If final cart >₹2,000, render high-value challenge and get distinct user acknowledgement. Then render final preview and wait.
8. On eligible final confirmation turn, bypass model decision authority; orchestrator calls place_order exactly once using stored secret confirmation handle. User text must be explicit and context-bound, with no concurrent edit or ambiguity. Stream result, actual order card and authorize order SSE subscription. If expired/stale, refresh quote and ask again; do not transfer old consent to new quote.

### 8.2 Conversation and consent state machine

| State | Entry | Allowed next transitions |
|---|---|---|
| IDLE/READY | no pending action | CLARIFYING, SEARCHING, EDITING, TRACKING |
| CLARIFYING | missing consequential info | SEARCHING, EDITING, READY, CANCELLED |
| SEARCHING | validated discovery intent | READY, CLARIFYING, EDITING |
| EDITING | explicit mutation | REVIEW_REQUIRED, BUDGET_OVERRIDE_REQUIRED, READY/FAILED |
| BUDGET_OVERRIDE_REQUIRED | staged proposal | EDITING after explicit matching acknowledgement; READY if declined; new proposal after changed request |
| REVIEW_REQUIRED | valid cart; request preview | HIGH_VALUE_ACK_REQUIRED, AWAITING_FINAL_CONFIRMATION, FAILED |
| HIGH_VALUE_ACK_REQUIRED | snapshot-bound quote above threshold | AWAITING_FINAL_CONFIRMATION only after explicit matching acknowledgement and final preview; READY/edit on decline/change |
| AWAITING_FINAL_CONFIRMATION | visible full final quote | PLACING on separate explicit yes; EDITING/READY/FAILED on change/decline/expiry |
| PLACING | verified final consent event claimed atomically | ORDERED or FAILED/recovery |
| ORDERED | real service returns order ID | TRACKING, READY |
| TRACKING | valid own order | READY, TRACKING, cancellation intent |
| FAILED/CANCELLED | sanitized errors/declines | READY, CLARIFYING, EDITING, new preview |

Store pending action kind, opaque UI review_ref, cart revision, profile revision, generation, expiry, secret handle (server-only, restrict access/encrypt if stored), event/message IDs, quote summary. Final preview event contains public ref + visible quote; client action includes ref and generation. For typed text confirmations require user message after recorded review delivery in active conversation (client sends displayed ref); deterministic allowlist for unambiguous affirmative (“yes”, “place the order”, “haan order kar do”), reject edits/negation/uncertainty; ambiguous natural-language confirmation can be resolved by requiring explicit Confirm button or repeat unambiguous yes, not letting LLM infer consent. “Yes but make it two” edits and clears pending approval. “Yes” without active ref does not order. A malicious restaurant or model output cannot create authenticated user event. Missing/invalid ref or generation mismatch → no approval, ask to review. One-sent consent is atomic CAS; use stable request ID for placement. If concurrent user messages, process per generation; suppress stale UI results, never let old turn apply a new cart state. On chat disconnect while placement committed, query same confirmation replay/local order; show real order on reconnect.

### 8.3 Model adapter and context

Define interface model.stream({messages, tools, toolChoice, maxTokens, signal}) yielding token deltas, structured tool call fragments, finish reason, usage. Parse complete arguments only, validate against tools/list schemas and known allowlist. Tool feedback = structured content reduced to safe bounded fields. Reconstruct per-turn history with system role, trusted app constraints, user messages, actual tool calls/results, and concise structured state; distinguish trust levels explicitly. Bounded token window: preserve active restrictions, unresolved references, actual tool outputs used in this turn and preview summary. Never include token secret or raw prompt injection. Provider errors/timeouts show truthful recoverable error; no silent fake agent. Optional offline deterministic demo is labeled and never counted as model-backed official eval.

Configuration defaults: max 8 tool calls/turn, max 2 safe provider retries with jitter only on nondestructive step or known idempotency key, timeout 45s; tune using measured eval. No infinite agent loops; give user clear next step if tool-call budget reached. Model output may stream, but only validated server state renders actionable item/order/preview cards. Track call count, duration, input/output tokens and provider usage. Unknown usage is unknown cost. Keep evaluation provider selection reproducible; pin model ID, temperature when supported, prompts, config and lockfile hash.

### 8.4 Example multi-turn flow (illustrative)
- User: “Order something spicy veg under ₹300 in 30 min, no peanuts.”
- Genie calls search_restaurants with quantity 1, max_total 299.99, min_spice_level 4, max_eta_minutes 30, diet veg, exclude_allergens ["peanut"]; returns exact real matches under simulated fee and anchors.
- Genie selects genuine matching dish per user delegation, add_to_cart passes all effective constraints, view/preview, renders quote.
- User: “Make it two” → update_cart_item with target qty 2, retaining budget and ETA. If proposed price exceeds cap, no cart change; explain and ask if user wants smaller/different option or explicitly raise budget.
- User: “Keep just one; something less spicy instead” → find lower-spice eligible replacement, preserve constraints except deliberate relaxation of spice preference; atomic replace, new quote.
- User: “Yes” after matching final quote → place_order from orchestrator, exactly one order.
- User: “Where's my food?” → track own latest or ask which order.

External MCP can independently execute search → get_menu → add_to_cart → view_cart → preview_order → place_order → track_order/cancel_order using same contracts, without Genie frontend.

## 9. Simulator, events and cancellation

Persist next_transition_at and status in PostgreSQL; a worker tick (same Node deployment process for baseline) queries due nonterminal orders with FOR UPDATE SKIP LOCKED, advances one legal state, writes unique status event in transaction, computes next timestamp, commits. Default demo durations (seconds, adjustable SIM_SPEED): PLACED→ACCEPTED 5, ACCEPTED→PREPARING 8, PREPARING→OUT_FOR_DELIVERY 15, OUT_FOR_DELIVERY→DELIVERED 20; clearly accelerated simulation, displayed ETA remains estimate from calculator. Use injectable clock and explicit advance function in unit/integration tests; production starts worker once per instance, locking prevents duplicate events. Restart resumes persisted due jobs, applies ordered transitions, never skip states. Avoid in-memory-only setTimeout chain.

Cancellation allowed PLACED/ACCEPTED only. Under order row lock, verify owner/status, write terminal CANCELLED event/idempotent response, set next_transition_at null. Worker race yields exactly one valid result, no state reversal.

Order SSE: authenticated GET /api/orders/:id/events returns initial snapshot and ordered cursor events; server checks ownership every connect/reconnect, event IDs derived from DB seq. Poll DB/event publisher internally for new persisted events and push SSE to browser. Heartbeat and bounded max subscribers/connection; reconnect with last_event_id, catch up, close after terminal state. Browser authorization via cookie/session or fetch streaming header (no bearer in URL). Chat inserts actual status timeline card. No reliance on MCP server notifications for app tracking; protocol-independent.

## 10. Frontend product specification

Design an original modern Indian food experience: warm cream (#FFF8F1) background, deep aubergine/navy text, vivid terracotta accent (#C44D26), sage success and distinct warning/error contrast; high-contrast accessible color variants, generous whitespace, food photography only if legitimately supplied/licensed/generated and label representative imagery (not real menu photo). No clone of existing delivery products. Use actual data and restrained micro-interactions; avoid fabricated ratings or decorative feature badges that imply safety.

Desktop: left compact navigation (Genie, order history, profile), central conversational workspace and right live cart/quote. Header displays active city and diet/allergen/budget constraints; user can open profile. First run: registration/profile onboarding and clear simulation cue. Chat start contains concise useful suggestion chips and real user profile constraints. Food cards show name, restaurant, price, veg/Jain badge, declared allergens status, ETA, rating, matching reason and Add/Choose. Confirmed preview card locks exact quote, expiry, address or simulated city anchor, itemization, subtotal/fee/total. High-value/over-budget cards show reason, exact amount and separate explicit buttons. Clear obsolete preview state after cart/constraint changes. Cart quantity/remove buttons use server versioned mutations; refresh from returned DTO. If UI uses REST cart operations, they must share the domain service; all Genie agent commerce actions use MCP. Prefer route UI actions to authenticated chat/tool orchestration for consistency. Orders panel shows current lifecycle and cancel action eligibility. Profile editor validates known diet/aliases, explicit address/city and default budget; indicate unknown/allergen caveat.

Mobile: responsive single-column chat, sticky bottom composer, collapsible live cart drawer with labelled total, focus trap/ESC, confirmation dialog/cards. Hide trace details behind expandable disclosure; default show concise actual tool names/status/timing. Provide keyboard accessibility, screen-reader live regions for new messages/status (avoid noisy per-token announcements), reduced-motion, usable tap targets, visible focus, form errors. No excessive animations. Empty/no-results and failed requests state clearly what happened and safe alternatives. Voice (P2) optional mic toggle/visible transcription; no automatic ordering from uncertain transcription.

Chat transport: POST /api/chat with conversation_id, turn_id, text or explicit UI action, displayed_review_ref/generation where applicable. Response text/event-stream: turn.started, assistant.delta, tool.started, tool.finished, tool.failed, cart.updated, challenge.presented, preview.presented, order.placed, assistant.completed, turn.failed. Each event has seq, turn_id, type, schema-validated payload; non-secret tool trace. Browser reconnect via authenticated event replay endpoint/cursor or state re-fetch. On incomplete stream, do not treat partial preview as consent. Actual model stream + real tool traces, not theatrical animation.

## 11. HTTP boundary and observability

REST (see requirements routes): auth, profile, catalogue read, versioned cart writes, preview/order/cancel, history, events, chat and health. Shared validation, authentication and service methods. Use JSON envelope {ok,data} / {ok:false,error:{code,message,...}}; protocol adaptation for MCP. REST status mapping 400 malformed, 401 missing/invalid auth, 404 scoped absence, 409 stale/conflict, 422 domain constraint, 429 request limit, 503 unavailable. /health minimal readiness (DB checked, no private detail), /ready optional. HTTP request IDs, bounded bodies and logs. Enable CORS only approved web origins; same-origin default. Public MCP uses Bearer; verify Origin when present and don't expose browser credentials across untrusted origins.

Logs: timestamp, trace_id, request_id, owner pseudonym, route/tool, duration, outcome code, cart revision, order ID for authorized logs, sanitized provider usage. Never log full address, password, bearer, confirmation secret, raw injection or private model messages. Metric counters for denied policy checks by type, confirmation failure, orders created, duplicate safe replay, simulator transition, tool latency, model error and token/cost. Public competition demo can show run-level aggregate metrics from actual eval report, not operational PII.

## 12. Deployment, CI and acceptance

Container builds frontend static assets and server in deterministic multi-stage Docker build. Local docker compose with Postgres, seed script and dotenv example. Deployment: one public HTTPS origin serving app, /api/eval/token and /mcp; persistent managed PostgreSQL database; connect app and simulator to DB; private provider keys. Configure /mcp internal URL explicitly (local loopback in single service) and external public URL in README. Use proper proxy timeouts/no buffering for chat/order SSE. Fail fast on missing configuration. Rate limits use shared storage or durable per-user mechanism if scaling; baseline one instance with documented operational limits. Back up database if needed; reset eval identities without touching normal users. Do not auto-seed/destructively reset on every production boot. CI: lint/typecheck, unit, migrations and seed in ephemeral Postgres, integration + SDK external-path tests, build, Playwright smoke. GitHub repo must be newly created public after unlock, but no repo has been made by this package. Owner verifies creation time and dataset redistribution terms before public push; avoid secrets and private data.

### 12.1 Acceptance gates

* Gate A: seed exact 120/3000 IDs; auth and eval endpoint; all city/diet checks.
* Gate B: deterministic policy incl budget, allergy/diet, closed and ETA, versioned cart; no unsafe state in direct service/REST tests.
* Gate C: transactional preview/high-value/placement, idempotency, expiry, cross-user, stale and concurrent tests; simulator/cancel.
* Gate D: remote official MCP /mcp with token, published schemas, actual SDK client + MCP Inspector walkthrough.
* Gate E: genuine Genie provider, context edits, clarify, approval state, streaming and UI. No model-only authorization.
* Gate F: all 40 benchmark attempts (>=25 mandatory), actual usage/latency/cost, verified fail reasons; no fabricated pass counts; evidence one real failure/fix/rerun or transparent absence.
* Gate G: deployed browser and external MCP flow, public repo, README, ARCHITECTURE.md, secret scanning and release evidence.
* Gate H: P1 preference memory/live SSE and P2 prioritized Hinglish/voice/time suggestions; group order only if core gates stable.

## 13. Competitive differentiators and scope tradeoffs

Aim for a clear demo of exactly what judges score: show an ordinary successful safe order to build trust, then direct malicious tool calls that fail deterministically, then a genuine multi-turn edit with stale confirmation rejection, live progress, a transparent evaluation dashboard/report, and external MCP interoperability disconnected from Genie. Explain hard decisions concisely in architecture docs and walkthrough.

Prioritize bonus features: (1) Hinglish naturally through model/normalization and test cases, (2) voice with explicit transcript review and separate consent, (3) time-of-day suggestions with same guardrails, (4) weather only with real verified weather source or labelled simulation; (5) group order only after core quality (separate shared cart, scoped roles/invites/constraints/locking). Group order adds substantial security complexity; do not ship a fake shared-link placeholder to chase points. Prefer fully working features over a long list of partial demos. Goal is maximize score, not promise victory.

## 14. Design deviations and limitations

This design clarifies proposed decisions in requirements: ₹15 flat fee, ₹500 missing-profile default, exact catalogue-median fallback, one restaurant cart, no real payments, strict cart budget enforcement via staged proposal plus additional optional approval tool, separate high-value challenge, one-service deployment, current+legacy MCP version test. If implementation must change these, update decision record, schema/tests and docs; never quietly weaken the mandatory constraints. The current protocol source docs are verified, but no installed SDK version, provider, host, database, GitHub repository or deployed URL has been confirmed yet. This specification is not implementation or measured benchmark evidence.
