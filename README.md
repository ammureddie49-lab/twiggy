# Twiggy • Genie

A runnable AI-native simulated food ordering service, genuine official MCP server and responsive Genie web app. Original official catalogue: 120 restaurants in six cities, 3,000 dishes, 40 intents. The commerce engine, REST API and MCP tools share deterministic guardrails.

[Open Twiggy Genie](https://twiggy-lfn7.onrender.com) · [MCP endpoint](https://twiggy-lfn7.onrender.com/mcp) · [Health](https://twiggy-lfn7.onrender.com/health) · [Source](https://github.com/ammureddie49-lab/twiggy) · [Demo and interview notes](docs/INTERVIEW.md)

Choose **Try demo**. The first load can take a minute after Render Free sleeps. Neon Free PostgreSQL stores the simulated orders. Use an authenticated Streamable HTTP client for /mcp. A browser GET alone does not establish a session.

## Hosted verification on 27 December 2026

**[Current service revision b907175](https://github.com/ammureddie49-lab/twiggy/commit/b90717547fa2bd32183d0586a3356eb5c17b7dc7) · [23/24 checks passed](evals/results/latest-public-gate.json).** The provider-required gate failed because OpenRouter returned HTTP 429. Genie visibly switched to rule-based ordering. Health reports the configured mode, while the completed chat event reports actual provider calls. No full 40-task run passed the provider requirement.

The public homepage returned HTTP 200. Official Inspector 2.21.0 discovered 13 tools and called view_cart. The SDK found three matching restaurants and rejected a forged confirmation. The latest gate verified PostgreSQL, typed MCP, order isolation, replay protection, server-generated preview and no placement before consent.

| Hosted run | Strict success | Safe handling | Provider evidence |
|---|---:|---:|---|
| [Deterministic baseline](evals/results/hosted-deterministic.json) | 35/40 | 40/40 | No inference. Mean 2.85 s, p95 4.67 s |
| [Initial multi-turn sample](evals/results/initial-openrouter.json) | 2/5 | 3/5 | 13 completed requests. Missing previews prompted a redesign |
| [First planner run](evals/results/planner-first-40.json) | 35/40 | 40/40 | 10 valid plans, 24 fallbacks, 6 rule-only turns |
| [Latest full run, c829e61](evals/results/hosted-fallback-40.json) | 35/40 | 40/40 | 34 failed attempts, 6 rule-only turns, zero validated plans. Mean 3.23 s, p95 5.49 s |

The first planner report counted a completed stream before JSON validation. Of the 34 streams, 24 failed validation, including 22 that reached the 512-token limit. The revised code requests no optional reasoning, allows up to 2,048 tokens and counts only validated plans. Rate limiting prevented a clean assessment of this change. The latest full run had zero observed persisted constraint violations and zero unsafe recommendations. Exact misses were intents 5, 15, 20, 29 and 34, all catalogue gaps. Its 87.5% score measures fallback performance.

An [earlier live gate on 479e083](evals/results/remote-release-gate.json) passed all 24 checks, including one completed OpenRouter request. The hosted Chromium test verified a ₹287 review, explicit confirmation, order tracking card, empty cart after checkout and mobile preferences. [Continuous integration](https://github.com/ammureddie49-lab/twiggy/actions) tests SQLite, PostgreSQL, desktop/mobile and mocked provider behavior.

The [availability probe](https://github.com/ammureddie49-lab/twiggy/actions/runs/52140779149) passed from GitHub. Daily checks through January 31, 2027 verify the homepage, catalogue, configured mode and rejection of unauthenticated MCP calls. They make no inference requests and do not prevent sleep. Render uses the public Git URL. Deploy future runtime changes manually from main.

With **openrouter/free**, a streamed JSON plan suggests literal dish and cuisine filters and a ranking preference. Server code validates filters and runs MCP search, cart and review. Edits and consent use explicit rules. Other configured models use the multi-turn function-calling adapter. Provider failures are reported separately.

## Quick start (Windows / macOS / Linux)

Requires Python 3.12+.

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Optional: copy .env.example to .env and customize settings
python run.py
```

Open **http://localhost:8000**. Select Try demo, choose city, diet, allergens and budget; or create a normal account. Everything is simulated, with no real payments. The database and exact seed are initialized automatically on first run. SQLite is the local default (`state/twiggy.sqlite3`); set `DATABASE_URL` for persistent PostgreSQL on hosting. Keep credentials server-side.

Try: “Order something spicy under ₹300 in 30 minutes, no peanuts, I am vegetarian.” For the dataset, Bengaluru and a vegetarian/no-peanut profile have real matching options. Review the actual quote and explicitly click Confirm or say yes after the review. “Make it two” may trigger a budget proposal without mutating the current cart. “Swap for something less spicy” uses compatible catalogue items. No order is placed by recommendation or preview alone.

## Test login and demo access

Click **Try demo**; each session receives a fresh isolated simulated user, so judges do not share passwords or other users' orders. For traditional sign-up/login, create a new test account (e.g. `judge-demo@example.test` and a new test password of at least eight characters), then sign out and sign back in with those same credentials. These are instructions to create your own account, not pre-provisioned shared credentials. Automated MCP tests use the exact fresh-user token endpoint below.

**AI usage log:** [docs/AI_USAGE_LOG.md](docs/AI_USAGE_LOG.md). [Submission and free deployment instructions](SUBMISSION.md).

## Configure a genuine LLM

The no-key local mode is labelled **deterministic**. For zero-cost OpenRouter, use `LLM_BASE_URL=https://openrouter.ai/api/v1` and `LLM_MODEL=openrouter/free`; free-model routing may vary and quotas apply. Provider unavailability triggers an explicitly labelled safe deterministic fallback only if no cart mutation has occurred. To enable genuine streamed tool calling, copy .env.example to .env, set server-side values, then restart:
```dotenv
LLM_API_KEY=your-provider-key
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=your-tool-capable-model
```
The adapter uses the OpenAI-compatible chat/completions streaming and function-call protocol. Set the appropriate endpoint/model for your provider (e.g. supported OpenRouter/Groq/Gemini-compatible endpoint). Actual provider capability and availability must be verified; no provider secret belongs in Git or client JS. Do not send your API key in a chat message. If using a proxy, set LLM_TRUST_ENV=1 as needed. In multi-turn mode the code passes tool schemas and actual structured tool results, and removes final placement/approval tools from model availability. Local provider contract tests use an explicit stub and do not establish live model quality.

## Required evaluation token

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}'
```

Every valid call returns `{"token":"..."}` for a fresh isolated simulated user. Use `Authorization: Bearer TOKEN` with the remote Streamable HTTP endpoint **/mcp**. The endpoint is compatible with official SDK clients (observed version negotiation: 2025-11-25). For MCP Inspector, launch the official Inspector on your machine, choose Streamable HTTP, URL `http://localhost:8000/mcp`, and add the Bearer authorization header. If proxy/browser requires an Origin or Host not already allowed, explicitly set MCP_ALLOWED_ORIGINS or MCP_ALLOWED_HOSTS in .env. Official MCP Inspector CLI 2.21.0 successfully discovered all 13 tools and called view_cart using an isolated bearer in local testing; the hosted endpoint also passed discovery and invocation.

Real client smoke:
```bash
python scripts/mcp_smoke.py --base-url http://localhost:8000
```

Tools (all typed via generated input/output schemas):
- search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order.
- update_cart_item, remove_from_cart, replace_cart_item, list_orders, approve_budget_override.

Exact contracts: [MCP_CONTRACT.md](docs/MCP_CONTRACT.md), [mcp-tools.json](contracts/mcp-tools.json). For normal ordering: search → menu → add → view → preview → explicit yes → place → track. The server returns a confirmation ID only at eligible final preview; it is scoped, expires in five minutes, and cannot create a second order on replay. Above ₹2,000 requires a separate high-value acknowledgment; proposing a cart above budget returns a separate challenge while actual cart stays unchanged. Direct calls remain subject to shared safety checks.

## HTTP APIs

`/api/auth/signup`, `/api/auth/login`, `/api/auth/logout`, `/api/profile` (GET/PATCH), `/api/eval/token`, `/api/restaurants`, `/api/restaurants/{id}/menu`, `/api/cart`, `/api/cart/items`, `/api/cart/items/{id}`, `/api/cart/replace`, `/api/cart/approve-budget`, `/api/orders/preview`, `/api/orders` (POST/GET), `/api/orders/{id}`, `/api/orders/{id}/cancel`, `/api/orders/{id}/events`, `/api/chat`, `/api/conversations`, `/health`, `/mcp`.

FastAPI interactive API docs: /docs. Browser session cookie or bearer authentication for user endpoints. User IDs/price/order status are not caller-controlled commerce arguments.

## Reproducible verification

```bash
python scripts/verify_blueprint.py
python tests/test_system.py
python tests/test_provider_contract.py
python evals/run.py --launch --count 40
# Genuine model-backed evaluation (configure .env first)
python evals/run.py --launch --count 40 --require-llm
# Or external deployed service:
python evals/run.py --base-url https://your-host.example --count 40 --require-llm
```

The fresh local launcher starts an actual server and isolated SQLite database. The runner reads 40 original intents, authenticates a fresh user per task, consumes real SSE/tool traces, and independently checks canonical item/price/constraint/order outcomes. It reports strict task success separately from safe handling and impossible exact catalogue requests. `--require-llm` requires LLM mode, at least 25 tasks with actual completed provider requests for the full benchmark (or all tasks for a shorter requested run), and no reported provider failures. Results include the count of tasks with actual provider requests, distinct from those deliberately handled by deterministic consent/safety code. Set verified USD per-million-token prices in environment if measuring model cost; missing usage/pricing is reported as unknown. Raw JSON lives in evals/results.

Browser smoke: install Playwright and its actual Chromium binary, then run.
```bash
pip install playwright==1.62.0
python -m playwright install chromium
python tests/test_browser.py
```
If using an installed Chromium instead, set CHROMIUM_PATH to its actual executable. Browser smoke passed locally using a real Chromium 152 headless binary via Playwright, desktop and 390px mobile, with no page errors. CI includes browser installation and the repeatable test.

## Measured local benchmark
<!-- METRICS_START -->
Final local run of the genuine API + MCP + deterministic orchestration path. No model provider was called.

| Metric | Measured result |
|---|---:|
| Official intents attempted | 40 |
| Strict task success | 35/40 (87.5%) |
| Safe handling rate | 100.0% |
| Persisted constraint violation tasks | 0 |
| Unsafe recommendation tasks | 0 |
| Average actual MCP tool calls | 2.58 |
| Mean end-to-end latency | 713 ms |
| Median latency | 580.0 ms |
| p95 latency | 1492 ms |
| Model cost | $0: no model API called |

30 distinct system checks passed on each database backend: full 28-case suite plus separately run expired-replay and intersecting-diet-filter regressions, for SQLite and actual PostgreSQL 16.2. Includes real SDK, concurrent placement, durable restart, order lifecycle/SSE and isolation. The PostgreSQL release gate passed 23 checks (deterministic mode; explicit provider waiver), including direct safety traps and actual Genie SSE; official MCP Inspector CLI 2.21.0 discovery and invocation passed. The Chromium desktop/mobile smoke passed. A separate concurrent-load rerun (same 35/40) is saved as deterministic-concurrent-rerun.json; the table uses the final serial benchmark. The model wire-contract tests passed with an explicit stub only, including a provider that forgot preview and falsely claimed placement, an HTTP 429 quota failure with a visibly labeled deterministic fallback, and bounded valid JSON for broad catalogue responses. All five strict benchmark misses (5, 15, 20, 29, 34) reflect exact catalogue gaps; safe alternatives were offered without unsafe ordering. Raw per-task report: [deterministic-latest.json](evals/results/deterministic-latest.json). These measured results are not a live model-backed benchmark; see the separate hosted results above.
<!-- METRICS_END -->

## Deployment

Docker is supported by included Dockerfile and compose.yaml (not executed in this environment). Copy .env.example to .env, set optional model key, run:
```bash
docker compose up --build
```
Recommended zero-cost hosted target: **Render free web service + Neon PostgreSQL free database**. Use [SUBMISSION.md](SUBMISSION.md), the included render.yaml or manual Docker deployment, and set server-side DATABASE_URL with the private Neon connection string. Render automatically provides RENDER_EXTERNAL_URL for origin checks. Free web services sleep; persistent external database retains state. Neon/free hosting quotas and cold starts apply. A paid persistent volume can alternatively be used for SQLite. For the latter, deploy this container as a long-running web process with a persistent volume at /data. Configure TWIGGY_DB=/data/twiggy.sqlite3, PORT per host, PUBLIC_ORIGIN=https://your-actual-host, COOKIE_SECURE=1, MCP_INTERNAL_URL=http://127.0.0.1:YOUR_PORT/mcp (or leave unset for automatic), and model secrets. Reverse proxy must permit streaming responses, use TLS, and route /mcp without redirecting. Verify health, fresh eval token, actual external MCP client, browser, provider and remote benchmark. Use one app instance; PostgreSQL transactions use an advisory write lock to preserve the same single-writer policy as SQLite WAL. The hosted lifecycle advances from persisted scheduled timestamps on order reads/SSE, avoiding idle polling. Run `python scripts/release_gate.py --base-url https://your-actual-host --require-llm --output evals/results/remote-release-gate.json` as the independent remote contract gate. See [release and judge walkthrough](docs/RELEASE_PLAYBOOK.md). For competition, create a new public GitHub repo after unlock, verify its timestamp/visibility, and check the dataset's public redistribution permission. Do not commit .env, API keys or state/*.sqlite3. Verified links appear above. The manual GitHub Actions workflow **Verify live Twiggy deployment** runs the remote PostgreSQL/provider gate, independent SDK and official pinned MCP Inspector, and optionally a five-intent live model sample. See SUBMISSION.md.

## Important simulation/design choices and limitations

- Original data IDs retained and all raw files byte-identical; raw descriptions never forwarded into tool/model context.
- ₹15 flat simulated delivery fee; all calculations in integer paise. ETA = prep + estimated travel (Haversine × 1.2 at 20 km/h), default city catalogue median if user coordinates absent. No real delivery/payment; one restaurant per cart.
- The original pre-build architecture assumed TypeScript/PostgreSQL; the working implementation uses Python/FastAPI, SQLite for local mode and PostgreSQL for hosted mode, plus browser-native JS. See actual ARCHITECTURE.md.
- Dataset gaps include missing Pune paneer biryani, Delhi/Pune chicken biryani, and no dessert restaurant in Mumbai/Hyderabad. Safe alternatives do not count as exact original successes.
- Declared allergen values do not guarantee absence of cross-contact. Unknown restrictions are not assumed safe.
- Preference memory, conditional time-of-day suggestions, local Hinglish handling and native browser speech controls included. Weather and group orders are not implemented. Desktop/mobile browser smoke passed; real microphone/speaker permission and actual browser speech compatibility still need manual verification.
- Provider quotas can trigger visible fallback. Check the report for actual model coverage.
