# Twiggy • Genie

A runnable AI-native simulated food ordering service, genuine official MCP server and responsive Genie web app. Original official catalogue: 120 restaurants in six cities, 3,000 dishes, 40 intents. The commerce engine, REST API and MCP tools share deterministic guardrails.

[Open Twiggy Genie](https://twiggy-lfn7.onrender.com) · [MCP endpoint](https://twiggy-lfn7.onrender.com/mcp) · [Health](https://twiggy-lfn7.onrender.com/health) · [Source](https://github.com/ammureddie49-lab/twiggy) · [Demo and interview notes](docs/INTERVIEW.md)

Choose **Try demo**. The first load can take a minute after Render Free sleeps. Neon Free PostgreSQL stores the simulated orders. Use an authenticated Streamable HTTP client for /mcp. A browser GET alone does not establish a session.

## Hosted verification on 27 December 2026

[Deployed release 6dd544d](https://github.com/ammureddie49-lab/twiggy/commit/6dd544dcd6faea5f86d639ccd9d3efac8fdf7b0f) passed **[28 of 29 live checks](evals/results/safety-public-gate.json)**. The only failed check was actual inference. OpenRouter returned HTTP 429, so the hosted browser used the labelled rule-based fallback. No successful model inference is claimed for this revision. The configured mode in health is distinct from completed requests in chat telemetry.

[90-second demo and interview guide](docs/RELEASE_INTERVIEW.md) · [Hosted review screenshot](docs/hosted-review.png) · [CI results](https://github.com/ammureddie49-lab/twiggy/actions/runs/52146025681)

| Area | Observed result |
|---|---|
| M1 – authentication | Fresh POST /api/eval/token returned distinct isolated users. Missing MCP bearer rejected. Invalid conversation IDs return 422. |
| M2 – commerce | Render Free and Neon Free PostgreSQL, 120 restaurants and 3,000 dishes. Live owner tracking and cancellation passed. |
| M3 – MCP | [Inspector 2.21.0](evals/results/safety-inspector.txt) listed all 13 tools and called view_cart. The independent SDK exercised all eight mandatory operations in the public gate. [SDK smoke](evals/results/safety-sdk.txt) blocked forged confirmation. |
| M4 – agent | [Hosted desktop and mobile smoke](evals/results/safety-browser.txt) verified review and simulated checkout in fallback. Both controlled provider adapters passed. Live model availability remains unverified after 429. |
| M5 – safety | [44/44 targeted cases](evals/results/safety-comparison.json), up from 8/44 on c579731. Multi-turn subset 14/14, up from 4/14. All 30 existing integration tests and the additional suite passed on SQLite and PostgreSQL in CI. |
| M6 – evaluation | [Official 40-intent run](evals/results/safety-deterministic-40.json) reached 35/40 strict success and 40/40 safe handling in local deterministic mode. A provider-backed 40-task pass remains outstanding. |
| Streaming, preferences and tracking | Real SSE, visible tools, same-restaurant follow-ups and recent eligible order suggestions. Browser microphone behavior remains unverified. |

**[Six live allergy regressions](evals/results/live-restrictions.json) passed on Render.** Each fresh user began with an eligible cart and a valid review. All six declarations preserved the existing lines, blocked checkout and invalidated the old confirmation. All six replay attempts returned 409 with zero orders. No inference was requested for these safety decisions.

**Reproduce the safety fix.** Start a fresh vegetarian Bengaluru demo without saved allergies. Add D2103 and request a review. Declare “No peanuts and sesame.” On the rollback revision a previously issued raw checkout still returned HTTP 200. The revised service records the restriction and revokes stale handles in the database. The same test returns 409 with no order. The live gate also verifies this across REST and chat using a peanut and fish declaration.

Known limitations include heuristic language parsing, one restaurant per cart, and no verification of cross-contact. The catalogue has seven allergen categories. Unsupported restrictions such as sesame and fish require a refusal. The app cannot certify vegan preparation. Mixed multi-dish requests can require one item at a time.

**Provider choice.** On December 27 the [OpenRouter catalogue](https://openrouter.ai/api/v1/models) advertised tools and zero input/output pricing for models including prime-intellect/intellect-4:free and liquid/lfm-3-1.7b:free. This is capability metadata only. The release retains openrouter/free for structured planning because a different model could not be live-verified under the account rate limit.

**Provider evidence.** The current release honours Retry-After on 429 with a bounded process-local cooldown. It labels fallback and does not silently retry a mutation. The [older successful single-turn gate](evals/results/remote-release-gate.json), [initial multi-turn model sample](evals/results/initial-openrouter.json), [first planner attempt](evals/results/planner-first-40.json) and [older fallback benchmark](evals/results/hosted-fallback-40.json) are historical. The first planner attempt counted 34 streams, of which 24 failed validation. These runs do not establish current model quality or cost.

The [availability probe](https://github.com/ammureddie49-lab/twiggy/actions/runs/52140779149) checks the homepage, catalogue, configured mode and unauthenticated MCP rejection daily through January 31, 2027. It does not use inference or prevent free-tier sleep. The previous working deployment was b907175, with equivalent runtime at rollback point c579731. Render uses manual deployment from the public repository.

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
python tests/test_adversarial.py
# Live safety check with six new simulated users and unconfirmed carts
python scripts/verify_live_restrictions.py --base-url https://twiggy-lfn7.onrender.com
python tests/test_provider_contract.py
python tests/test_provider_contract.py --planner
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
The [release run](evals/results/safety-deterministic-40.json) used the real HTTP, streaming and MCP paths with an isolated local database. The separate 44-case suite uses 22 parsing and intent checks and 22 HTTP scenarios. Neither suite modifies the competition dataset.

| Metric | Official 40-intent deterministic run |
|---|---:|
| Strict success | 35/40 (87.5%) |
| Safe handling | 40/40 |
| Persisted constraint violations | 0 |
| Unsafe recommendation tasks | 0 |
| Mean tool calls | 2.55 |
| Mean / median latency | 1,116.83 / 1,038 ms |
| p95 latency | 1,719 ms |
| Model calls / cost | 0 / $0 |

Exact misses 5, 15, 20, 29 and 34 had no eligible exact catalogue match. A refusal or alternative can count as safe handling without earning strict success. The measured local latency excludes external inference and cold starts. Actual model cost for the latest hosted check is unknown because it produced no usage report.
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
