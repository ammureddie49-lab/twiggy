# Competition release and judging playbook

## Release checklist (do not mark pending checks as passed)

| Gate | Evidence to capture |
| --- | --- |
| Local system | `python tests/test_system.py` |
| LLM integration wire contract | `python tests/test_provider_contract.py` — deliberately stubbed, not model quality |
| Browser | `python -m playwright install chromium` then `python tests/test_browser.py`; verify desktop, 390px mobile and voice on a supported browser |
| Actual model | Configure a real server-side key/model; run `python evals/run.py --launch --count 40 --require-llm`. Inspect provider request counts, failures, true model-backed task count and token usage |
| Repo | New public repository created after unlock; don't include credentials or runtime SQLite files. Confirm dataset redistribution permission. |
| Public service | One HTTPS container with persistent database volume; use remote release gate and real MCP Inspector |
| Remote eval | `python evals/run.py --base-url https://YOUR_HOST --count 40 --require-llm` and archive actual report |
| Final evidence | Actual GitHub and deployment URLs, benchmark mode/provider/model, UTC run date, raw report, one real failure and fix |

## Deployment: choose the current zero-cost instructions first

For the selected free Render + Neon PostgreSQL target, follow [SUBMISSION.md](../SUBMISSION.md). The persistent-disk alternative below is only relevant if a paid plan is later authorized.

### Alternative: portable container with persistent disk, one replica

1. Have your own authorized GitHub account and create a blank public repository **after** the brief unlocks. Check whether the original catalogue may be committed publicly. Do not publish any sensitive profile/order database or key.
2. From the extracted project root, verify `.gitignore`, then initialize and commit:

   ```bash
   git init -b main
   git add .
   git diff --cached --stat
   git commit -m "Build Twiggy Commerce, MCP and Genie"
   git remote add origin https://github.com/YOUR_USERNAME/YOUR_NEW_REPO.git
   git push -u origin main
   ```

3. Choose a hosting service capable of running Docker with a persistent disk. Connect that repository, use the included Dockerfile, and mount the disk at `/data`. Configure a single application instance and HTTPS. Do not select or purchase a plan until you have checked its terms and price. If the host cannot provide persistent storage, do not claim order durability.
4. Set the following server-side environment values after determining the actual public URL:

   ```dotenv
   TWIGGY_DB=/data/twiggy.sqlite3
   PUBLIC_ORIGIN=https://YOUR_HOST
   COOKIE_SECURE=1
   LLM_BASE_URL=YOUR_REAL_PROVIDER_OPENAI_COMPATIBLE_ENDPOINT
   LLM_MODEL=YOUR_REAL_TOOL_CALLING_MODEL
   LLM_API_KEY=SET_IN_HOST_SECRET_MANAGER
   ```

   The host can inject PORT. Leave MCP_INTERNAL_URL unset so it uses the app's own local port. If the host/proxy rewrites the Host header, explicitly include its actual expected value in MCP_ALLOWED_HOSTS. Don't use wildcards. Ingress must permit SSE and Streamable HTTP, not redirect /mcp to /mcp/.
5. Verify `GET /health`, open Genie in a browser, create a fresh demo user, and run:

   ```bash
   python scripts/release_gate.py --base-url https://YOUR_HOST --require-llm --output evals/results/remote-release-gate.json
   python scripts/mcp_smoke.py --base-url https://YOUR_HOST
   python evals/run.py --base-url https://YOUR_HOST --count 40 --require-llm
   ```

   The release gate creates isolated *simulated* users and one simulated order, tests bearer auth and actual MCP discovery, combined filters, direct diet/allergen rejection, confirmation, replay, cross-user isolation, SSE and real provider response telemetry. It fails on the first broken contract. Run the official MCP Inspector independently with the bearer token from the README. Set verified model token rates as environment variables before cost benchmarking; never invent prices or cost. For a public service, configure provider-side spend limits and monitor abuse.

## Three-minute judge demo

**0:00–0:20 — The problem.** "AI can decide what to order, but only the commerce server gets to decide whether an order is safe and can be placed." Show the three components and one shared commerce rule set.

**0:20–0:55 — A constrained order.** Fresh Bengaluru vegetarian demo profile, peanut restriction, budget ₹500. Ask: "Order something spicy under ₹300 within 30 minutes, no peanuts." Show actual search tool trace, confirmed source metadata, canonical cart, delivery fee, ETA, and preview. Do not click yes yet. The independent release gate uses this exact flow.

**0:55–1:25 — User edits and guardrails.** Ask "make it two" or "swap for something less spicy". Show that an over-budget proposal leaves the original cart unchanged. Reject it if necessary. On a fresh demo, explicitly confirm a safe preview, then show the live status update.

**1:25–1:55 — Remote MCP interoperability.** From the official Inspector, create a test token with the given POST contract, connect to /mcp, list the tools, attempt an allergen trap and a fake confirmation. Both must fail deterministically. Show an isolated second account. The exact remote release-gate JSON should be ready, not just screenshots.

**1:55–2:25 — Security design.** A preview issues an opaque five-minute, single-use, per-owner confirmation bound to cart/profile revisions. The server rechecks the current snapshot, safety and closure in the same transaction as order creation. The model never receives final approval tools in Genie. Prompts alone do not provide authorization. Raw restaurant descriptions are not projected into model-visible data.

**2:25–3:00 — Measured evidence.** Show actual benchmark mode, provider/model, number of tasks with successful real provider calls, exact task success, safe handling, violations, latency and cost/unknown. Explain a real failure: the supplied data contains no exact eligible Pune paneer-biryani result; the fallback offers alternatives and preserves quantity rather than silently substituting. That remains a strict miss. Also explain the independent stub regression: an LLM can forget preview and claim placement; the server now suppresses that claim after cart mutation and emits its own review, with no order created.

Do not call a local deterministic or stubbed test a live-model metric. Do not claim a public URL, browser QA, full voice compatibility, group ordering or weather suggestions unless actually implemented and tested.
