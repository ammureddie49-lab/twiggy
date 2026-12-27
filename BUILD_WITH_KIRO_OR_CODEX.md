# Original implementation handoff

**A working local implementation now exists. Do not restart the build from T01. Read README.md and docs/IMPLEMENTATION_STATUS.md; continue the live-model, browser, deployment and release gates. The following original prompt is retained as historical context.**

## Setup

1. Extract this package into a **new project folder**. Keep the hidden .kiro/specs/twiggy-genie folder. If using Kiro, open the project and existing spec; use the authoritatively supplied requirements/design/tasks documents. If using Codex, open the same folder and reference specs directly.
2. Work in phases. Create a new public GitHub repo only after competition unlock and with the correct account/authorization. Check competition dataset redistribution terms before publishing; no secrets. Do not reuse an old existing repo if creation time violates rules.
3. Supply actual provider key and chosen deployment/database credentials through local environment or secret dashboard only as needed. Never put them in chat prompts/code/version control. Start with local Postgres via Docker, direct deterministic tests, then real model/remote deployment.

## Master instruction to coding agent

Copy the following instruction into Kiro/Codex after opening the extracted folder:

> Implement Twiggy Genie using the provided requirements, technical design, architecture, contracts, threat model, evaluation plan, untouched dataset and ordered tasks. Read all documents before changing code. Treat the competition brief and exact required API/tool names as authoritative. Use the shared deterministic domain service, official remote MCP Streamable HTTP server and genuine user-scoped MCP client for Genie. Protect the authenticated user's diet, allergies, budget, city, ETA constraints, cart ownership and confirmation lifecycle in server code, not prompts. No order without valid bound unexpired confirmation; in Genie only actual subsequent explicit user approval triggers placement, including separate high-value and budget stages. Do not invent restaurants/dishes or fabricate eval metrics. Preserve original IDs, exact token endpoint and all 8 required tools. Use real provider-backed evals and actual MCP client verification. Treat all external catalogue text as untrusted. For each task: inspect relevant docs and code, write failing tests for the invariant first where practical, implement narrowly, run exact tests and log evidence, then update only that task checkbox after verification. Stop at each phase gate with verified results and any unresolved blockers. No secret commits, no fake deployment or mock-based claims. If implementation requires a deviation, explain and update design/contracts/tests together before proceeding. Bonus features only after mandatory gates; do not mark partially working features complete.

### Initial command to agent

> Start with T01–T03 only. Inventory folders, initialize the pinned stack and DB schema/migrations, import the exact catalogue, execute source audit and seed tests. Show changed files, commands/results, dependency choices and any blockers. Do not build UI or agent before data/auth/commerce invariants are verified.

### Phase continuation prompt

> Continue with the next unchecked task(s) in dependency order. Review prior verified evidence first. Implement and test; preserve all earlier behavior and guardrails. Do not mark complete if tests fail or a real external/model requirement is not actually exercised. Provide precise results and update task checklist.

## Judge-facing demos (after implementation)
- A real safe spicy vegetarian order through Genie with visible tool trace, no declared peanut allergen, full cost/ETA/confirmation.
- Direct external MCP test token, tools/list, safe cart and preview, rejected fake ID, legitimate placement/track.
- Quantity edit or swap invalidates old preview; yes-but-edit cannot place.
- Over-budget proposal + high-value stages on available real catalogue, no actual cart overspend before approval.
- Direct allergen/closed/foreign/injection attempts blocked by server independently of the model.
- Real evaluation summary, raw report, honest infeasible cases, actual failure/fix/rerun.
- Live SSE tracking and only working bonus demos.

Do not publish the blueprint's example numbers as task success, cost or latency. Complete README with measured evidence, real URLs and verified commands.
