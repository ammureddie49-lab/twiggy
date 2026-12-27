# Twiggy Genie — implemented architecture

**Actual runnable release:** Python 3.12, FastAPI, SQLite WAL for local mode / PostgreSQL for persistent hosted mode, official Python MCP SDK, native responsive JavaScript/CSS web app. The original build used SQLite for a simple offline setup; a real PostgreSQL adapter was added for zero-cost hosted persistence. The competition permits any stack. The old proposed specifications are retained under .kiro/specs and docs/PROPOSED_ARCHITECTURE.md; this document describes actual source.

## System context

```mermaid
flowchart TD
  U[Customer browser] -->|cookie or eval bearer| H[FastAPI HTTP and SSE]
  X[External MCP SDK client] -->|Bearer; Streamable HTTP| M[MCP endpoint /mcp]
  H --> G[Genie orchestration and consent]
  G -->|official SDK HTTP client; per-user token| M
  G <-->|Streamed JSON plan or function calls| L[Configured LLM provider]
  M --> C[Shared commerce service]
  H --> C
  C --> P[Deterministic domain policies]
  P --> D[(SQLite local / PostgreSQL hosted)]
  C --> D
  G --> D
  W[Durable status simulator: timer / read catch-up] --> D
  H -->|Owner-scoped pushed statuses| W
  S[Original dataset] -->|Idempotent seed| D
```

Genie really calls /mcp through the official SDK, including in deterministic demo mode. HTTP handlers and MCP use validated_call and the same commerce methods. The provider adapter is optional and genuine OpenAI-compatible streamed function calling when credentials are configured; there is no undisclosed fake model. The deployed openrouter/free route requests a single streamed JSON plan. Genie accepts a price, ETA or rating preference and checks proposed catalogue filters against literal user text. The server runs MCP calls, computes the quote and owns the review. Explicit cart edits and confirmation follow deterministic routes. Other model IDs retain the multi-turn tool adapter. The live release gate requires a completed provider response as well as a review. Local deterministic mode is clearly labelled in UI, health and eval report.

## Source modules

| Module | Function |
|---|---|
| twiggy/config.py | Environment, simulation constants, provider mode |
| twiggy/db.py | Dual SQL backend, transactional connections, exact seed, random opaque tokens |
| twiggy/auth.py | scrypt account credentials, profiles, auth/eval users |
| twiggy/domain.py | Exact integer paise, diet/allergen normalization and restrictions, Haversine ETA |
| twiggy/commerce.py | Search/menu, versioned cart and proposals, confirmations, atomic orders, cancellation, durable simulator |
| twiggy/mcp_gateway.py | Official SDK low-level Server and StreamableHTTP session manager, auth, Host/Origin/rate checks, schema validation |
| twiggy/agent.py | Real MCP client, deterministic fallback, optional provider streaming, current review action gate |
| twiggy/app.py | FastAPI routing, SSE chat, replay and order events, owner checks |
| twiggy/static/* | Responsive HTML/CSS/JS client, chat and cart and progress |
| contracts/mcp-tools.json | Published typed input/output contracts |
| tests/ | Real local HTTP/MCP integration, explicit provider stub contract, browser test script |
| evals/run.py | Genuine end-to-end HTTP/chat/MCP evaluation with independent catalogue checks |

## Data & transaction semantics

The seed retains 120 restaurants, 3,000 dishes and original IDs. Catalogue descriptions are kept in the database but never projected into search/menu outputs. Orders store immutable canonical quote JSON; separate status events persist sequence and lifecycle. User token hashes, owner IDs, unique active cart index, revision and unique confirmation/order relation enforce isolation and single creation. Monetary values are stored in paise; JSON wire amounts are INR numbers. Decimal validation is performed using Decimal to avoid external MCP JSON Schema binary-float rejection of legitimate prices.

SQLite WAL plus BEGIN IMMEDIATE serializes local writes; hosted PostgreSQL uses a transaction-scoped advisory lock to retain the single-writer safety model. Within one transaction, order placement validates ownership, expiry, revocation, cart/profile revision, current price, diet/allergens, availability, ETA and exact quote; inserts order and initial event; consumes the confirmation; rotates cart. An identical same-owner consumed ID that is still unexpired replays the existing order rather than creating a duplicate. Eight simultaneous placements were exercised in the integration suite. This is a deliberate single-application-instance baseline; PostgreSQL keeps durable state across process restarts. Distributed rate limits and multiple application instances remain future production hardening.

## Relational data model

```mermaid
erDiagram
  USERS ||--|| PROFILES : owns
  USERS ||--o{ TOKENS : authenticates
  USERS ||--o{ CARTS : owns
  CARTS ||--o{ CART_ITEMS : contains
  RESTAURANTS ||--o{ DISHES : serves
  DISHES ||--o{ CART_ITEMS : references
  CARTS ||--o{ CHALLENGES : requires
  CARTS ||--o{ CONFIRMATIONS : previews
  CONFIRMATIONS ||--o| ORDERS : authorizes
  USERS ||--o{ ORDERS : owns
  ORDERS ||--|{ ORDER_EVENTS : records
  USERS ||--o{ CONVERSATIONS : owns
  CONVERSATIONS ||--o{ MESSAGES : contains
  CONVERSATIONS ||--o{ CHAT_TURNS : deduplicates
```

The active-cart partial unique index constrains each owner to a single active cart. Confirmations hash opaque random IDs and bind active cart/profile revisions; each confirmation maps to at most one order.

## Approval state machine

```mermaid
stateDiagram-v2
  [*] --> Cart
  Cart --> BudgetProposal: candidate above cap; cart unchanged
  BudgetProposal --> Cart: deliberate approval; apply exact proposed snapshot
  BudgetProposal --> Cart: decline or expiry; no cart change
  Cart --> HighValue: preview total > INR 2000
  Cart --> FinalReview: standard valid preview
  HighValue --> FinalReview: separate acknowledgment
  FinalReview --> Ordered: actual later Genie approval + valid confirmation
  HighValue --> Cart: edit, expiry, decline
  FinalReview --> Cart: edit, expiry, decline
  Ordered --> [*]
```

The budget challenge and high value stage are server-minted, snapshot-bound and expiring. A high-value challenge is not a valid final confirmation. Genie keeps the secret handle server-side, sends only an opaque review ref to the web, and permits final placement only on an actual subsequent affirmative user turn/explicit button referencing the active review. Model tools omit placement and budget approval; high value ack cannot be invented by model. A raw MCP client can prove valid preview/acknowledgment handles, not human speech; external clients must present the review and ask approval.

## Runtime and deployment

One web process and one same-origin browser/API/MCP endpoint. Local SQLite uses a periodic simulator. Hosted PostgreSQL advances due orders on track/list/cancel and SSE reads using persisted transition times, so statuses catch up after a free-host cold start without constant database polling. The browser receives updates via authenticated SSE. Reverse proxy must preserve streaming and supply HTTPS in production. Dockerfile/compose can mount a local persistent volume; free Render hosting uses Neon PostgreSQL and the Render-provided public origin. The free service can sleep and has provider quotas. The public service runs on Render Free in Singapore with direct SSL connections to Neon Free in Singapore. The installed SDK negotiated 2025-11-25 Streamable HTTP in testing; official MCP Inspector CLI 2.21.0 also connected and called a tool locally. The public Inspector test also discovered all 13 tools and invoked view_cart.

## Security limitations and deliberate tradeoffs

- Declared allergens are modelled, cross-contact is not. Unknown explicit allergy is refused because no matching catalogue field exists.
- Fixed ₹15 simulation fee, city medians without precise coordinates, one restaurant per cart and accelerated lifecycle. No real payment.
- No raw descriptions or human approval authority in model tool data.
- Normal auth uses HttpOnly SameSite cookie; eval tokens are short-lived hashed server-side and used as bearer. In local demo the browser keeps only its own temporary eval token in sessionStorage.
- Local limits are single-process, not distributed. Deployment requires TLS and secure cookie configuration.
- See [hosted evidence](README.md#hosted-verification-on-27-december-2026) for measured provider coverage and client results. A successful health check alone does not establish provider availability.

## December 27 safety revision

Genie treats free-form language, model suggestions and catalogue data as untrusted. The parsing layer recognizes direct exclusions, lists, intolerance and Hinglish phrases. It expands a generic nut exclusion to peanut and tree nut. The catalogue does not declare sesame or finfish. An unrecognized declared restriction blocks selection, and vegetarian filtering cannot certify vegan status. This is a simulation with heuristic language coverage.

The conversation stores the union of exclusions, the stricter diet and the applicable lower budget and ETA ceilings. Explicit user budget changes can replace the request ceiling while the profile limit still applies. A valid model quantity survives an omitted user quantity in the tool adapter. The free-router planner only suggests rank and literal terms. Eligibility is checked against canonical catalogue values and eligible menu results can ground subsequent selections. Model prose never supplies final placement or allergy claims.

An updated restriction can make an existing cart ineligible without silently deleting items. A separate write transaction records the constraint change, increments the revision and invalidates old approvals before a later mutation or checkout can fail. Review also reapplies saved constraints when items entered through another interface. Standalone MCP searches remain read-only. A raw MCP client is responsible for carrying its own transient preferences between calls.

An allowlist of total, ETA and cart questions can preserve an unexpired review with the same cart and revision. Edits, new restrictions and ambiguous consent clear the chat approval reference. The database remains authoritative even if a stale card remains open. BUDGET_OVERRIDE_REQUIRED means the proposed edit has not been applied. Spending approval, acknowledgment above ₹2,000 and final checkout are separate actions. A bearer-authenticated MCP client can execute these steps itself. The protocol provides no cryptographic proof that a human consented.

A 429 sets a process-local cooldown using Retry-After seconds or HTTP date, bounded to 30 seconds through 24 hours with a 60-second default. During cooldown the app reports rule-based fallback without making another inference request. The deployment uses one process. Restarting it clears the cooldown. A valid configured model name alone provides no evidence of successful inference.

The release gate uses isolated simulated users and independent SDK sessions to verify all mandatory tools. It also obtains a REST review, declares new allergies through chat, and verifies rejection of the old confirmation with an empty order history. See [public gate](evals/results/safety-public-gate.json) and [comparison](evals/results/safety-comparison.json).
