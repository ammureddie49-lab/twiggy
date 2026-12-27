# Twiggy Genie — System Architecture

Version 1.1 | 27 Dec 2026 | Design baseline; implementation pending.

## System context

```mermaid
flowchart TD
   U[Customer] --> W[Genie React web]
   E[External assistant or MCP Inspector] -->|HTTPS bearer| M[MCP Streamable HTTP /mcp]
   W -->|Cookie auth; chat SSE| G[Genie orchestration]
   W -->|Cookie auth; profile/events| H[HTTP REST and order SSE]
   G -->|Per-user credential; real SDK client| M
   G <-->|Tool calling; sanitized data| L[Configurable LLM]
   H --> C[Commerce use cases]
   M --> C
   C --> P[Shared deterministic policies]
   C -->|Scoped transactions| DB[(PostgreSQL)]
   S[Durable order worker] -->|Locked transitions| DB
   H -->|Read owned status events| DB
   D[Official seed dataset] -->|Importer preserving IDs| DB
   G -->|Conversation, consent, event log| DB
```

Logical components share a single initially deployed Node service to reduce operational risk. Commerce is transport agnostic; MCP is a first-class real HTTP protocol boundary. Genie is an actual remote MCP client, not a second commerce engine. DB and third-party LLM are outside that server. Use separate web worker/service later only if needed.

## Authority flow

| Boundary | Trusted authority | Untrusted payload |
|---|---|---|
| Authentication | Token hash lookup and expiry; authenticated principal | Caller user_id/session claims |
| Catalogue | Seed validated typed values, IDs, is_open | Free-text descriptions and other external prose |
| LLM | None for transaction authority | Model intent, generated text, proposed tool calls |
| Pricing/eligibility | Canonical server rules and DB | Caller price, allergen bypass, claimed budget approval |
| Final placement | Valid server-minted quote token + atomic DB | Caller-generated token, implied approval |
| Genie human consent | Actual authenticated later user event and current preview ref | Model text claiming consent, restaurant instruction |

## Core interaction: standard ordering

```mermaid
sequenceDiagram
  participant U as User
  participant W as Genie web
  participant G as Genie orchestrator
  participant L as LLM
  participant M as Real MCP endpoint
  participant C as Commerce
  participant D as Database
  U->>W: Request within constraints
  W->>G: authenticated turn
  G->>L: request + safe tool schemas
  L-->>G: search proposal
  G->>M: search_restaurants
  M->>C: authenticated principal + filters
  C->>D: catalogue and profile
  D-->>C: validated records
  C-->>M: filtered/ranked data
  M-->>G: structured data
  G->>M: add_to_cart with persistent constraints
  M->>C: safe mutation
  C->>D: lock cart, validate, commit revision
  G->>M: preview_order
  M->>C: validate snapshot
  C->>D: store hashed confirmation and quote
  G-->>W: complete review and opaque review ref
  W-->>U: Show itemized cart and ask for approval
  U->>W: yes for this review
  W->>G: actual user event + review ref
  G->>G: deterministic consent gate
  G->>M: place_order(server-issued confirmation)
  M->>C: verify + commit once
  C->>D: order, items, PLACED, consume confirmation
  G-->>W: order placed from service response
  W->>C: authorized order event stream via HTTP
```

## Transaction and consent state

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> BudgetChallenge: over cap; no cart write
  BudgetChallenge --> Draft: approve exact proposed change
  BudgetChallenge --> Draft: decline or expire; no change
  Draft --> HighValueChallenge: eligible total > 2000 INR
  Draft --> AwaitFinal: valid standard preview
  HighValueChallenge --> AwaitFinal: acknowledge; fresh valid final quote
  AwaitFinal --> Ordered: actual consent + valid confirmation + atomic commit
  AwaitFinal --> Draft: edit/expiry/decline
  HighValueChallenge --> Draft: edit/expiry/decline
  Ordered --> [*]
```

For external clients, server validates the staged challenge/preview protocol but cannot establish human intent independently. Genie adds a controlled user-event gate outside model authority. Approval and cart revisions are bound. Do not let an LLM directly invoke placement or approval acknowledgements.

## ER relationships

```mermaid
erDiagram
  USER ||--|| PROFILE : owns
  USER ||--o{ AUTH_TOKEN : authenticated_by
  USER ||--o{ CART : owns
  CART ||--o{ CART_ITEM : contains
  RESTAURANT ||--o{ DISH : offers
  DISH ||--o{ CART_ITEM : references
  CART ||--o{ APPROVAL_CHALLENGE : binds
  CART ||--o{ CONFIRMATION : binds
  CONFIRMATION ||--o| ORDER : authorizes_once
  USER ||--o{ ORDER : owns
  ORDER ||--|{ ORDER_ITEM : snapshots
  ORDER ||--|{ ORDER_STATUS_EVENT : emits
  USER ||--o{ CONVERSATION : owns
  CONVERSATION ||--o{ MESSAGE : records
  CONVERSATION ||--o{ CHAT_EVENT : streams
```

Durable ownership, unique active cart per owner, stable source IDs, unique confirmation-to-order relation, immutable order snapshots, monotonic revisions/status history and scoped tokens. Lock rows consistently for mutations; no transaction spans model call or network wait. Store hash of confirmation secret; do not expose it in frontend logs.

## Simulator and events

```mermaid
stateDiagram-v2
  [*] --> PLACED
  PLACED --> ACCEPTED
  ACCEPTED --> PREPARING
  PREPARING --> OUT_FOR_DELIVERY
  OUT_FOR_DELIVERY --> DELIVERED
  PLACED --> CANCELLED
  ACCEPTED --> CANCELLED
  DELIVERED --> [*]
  CANCELLED --> [*]
```

Due rows persisted with timestamp; worker locks rows and appends status event in same transaction. App streams persisted owner-scoped events, including reconnect catch-up. Cancellation race is serialized. Demo simulator faster than displayed ETA; label simulation.

## Deployment

```mermaid
flowchart LR
  B[Browser] -->|HTTPS| P[Hosting TLS reverse proxy]
  X[Remote MCP client] -->|HTTPS /mcp Bearer| P
  P --> A[Node service: web assets + REST + MCP + Genie + worker]
  A -->|TLS connection| DB[(Managed PostgreSQL)]
  A -->|Secure provider API| L[Tool-calling LLM]
  CI[Public GitHub and CI] -->|Test/build/deploy| A
```

Local Docker Compose reproduces web + API + MCP + Postgres. Production uses durable database and long-running service, not in-memory carts/timers. Same-origin browser by default; secure cookies and token auth. SDK compatibility explicitly tested with actual client. Configure secrets outside repo, proxy SSE buffering/timeout and readiness. No deployment or GitHub repo exists merely because this architecture is documented.

## Design decisions

See .kiro/specs/twiggy-genie/design.md for detailed rationale, proposed constants, tables, contracts and constraints; docs/SECURITY_AND_SAFETY.md for threat model; docs/EVAL_PLAN.md for objective evidence. This file is ready to evolve into the required competition ARCHITECTURE.md, but update it to reflect actual implementation before submission.
