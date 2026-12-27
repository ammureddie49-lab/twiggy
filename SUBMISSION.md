# Submission checklist — deadline 27 December 2026, 11:59 PM IST

> Historical pre-deployment checklist. See [current links and live evidence](README.md#hosted-verification-on-27-december-2026) for the December 27 deployment.

**Do not submit until both actual URLs work and you have reviewed the source.** Links lock on submission. The required service must remain accessible until 31 January. Render Free plus Neon Free is the chosen zero-cost deployment target, with cold starts and third-party quotas; it is not a guarantee of uninterrupted availability.

## 1. Public GitHub repository

Use your **new public** repo on GitHub, created after the unlocked date of 21 December 2026 00:00 IST (the current date is 27 December). Name suggestion: `twiggy-genie`. If the repo is empty, use the commands below. If you already initialized the repo with a README, clone it first, copy the extracted project contents into that clone (including dotfiles), then add/commit/push. Do not force-push. Confirm the provided competition dataset is permitted in public source before pushing.

If using Git on Windows, open PowerShell inside the extracted *twiggy-genie* directory (where the README and Dockerfile are):

```powershell
git init -b main
git add .
git status --short
git diff --cached --stat
git commit -m "Build Twiggy Genie commerce and MCP agent"
git remote add origin https://github.com/YOUR_USERNAME/twiggy-genie.git
git push -u origin main
```

GitHub may ask for your own authentication. Do not paste any GitHub, OpenRouter, or Neon secret into this repo or chat. `.gitignore` excludes .env and database files. GitHub's repo URL is the first submission link.

## 2. Persistent Neon free PostgreSQL

Create a free Neon project and database named `twiggy-genie` at https://console.neon.tech. Select a region near Singapore where available. Copy the **private connection string** with SSL required from its Connect dashboard. This is sensitive. Do not put it in files tracked by Git. Do not use Render's expiring free Postgres database for the January 31 deadline.

## 3. Render free public web service

Sign in to your free Render account at https://dashboard.render.com with GitHub. Once the repo is public and contains the source, in Render:

- Select New → Web Service → connect the new GitHub repository.
- Branch: main; runtime: Docker; region: Singapore if offered; instance type: Free. Use the supplied Dockerfile. Render allocates HTTPS and the PORT.
- Under environment variables, set **DATABASE_URL** to the private Neon connection string, **LLM_API_KEY** to the private OpenRouter key, **LLM_BASE_URL** to `https://openrouter.ai/api/v1`, **LLM_MODEL** to `openrouter/free`, **TWIGGY_REQUIRE_DATABASE** to `1`, and **COOKIE_SECURE** to `1`. Do not enter a local PUBLIC_ORIGIN or MCP_INTERNAL_URL: these are derived automatically.
- Set HTTP health check path to `/ready`. The actual data readiness endpoint is `/health`.
- Alternatively import the supplied render.yaml Blueprint; it has the same free configuration and prompts for both secrets. Review the plan before approval; it must be Free.
- Deploy. Wait for the service to genuinely start and for the real public URL. No cost is authorized beyond free tiers. Do not buy or upgrade any plan by accident.

Render sleeps after inactivity; the first request can take around a minute. Neon persists the accounts, carts, confirmations and orders separately across web-service shutdowns. Order progression uses durable scheduled times and catches up on read after inactivity.

## 4. Verify the actual live URL before submitting

In an incognito browser open the real URL (not localhost). Open `/health`; verify status ok, 120 restaurants, 3000 dishes, database postgresql, agent_mode llm. Try demo from the home UI. Set Bengaluru, vegetarian, peanuts and ₹500. Ask for spicy veg under ₹300 within 30 minutes; check cart preview, then click confirm; track the simulated order. Also check mobile viewport.

**Recommended: no local Python installation needed.** Open your GitHub repo → Actions → **Verify live Twiggy deployment** → Run workflow. Enter the actual HTTPS root URL, not /mcp. Leave the optional five-intent live sample off initially to conserve OpenRouter quota. This workflow runs the independent public HTTPS PostgreSQL/provider gate, official SDK and pinned official MCP Inspector. When finished, check the job results and download the remote-release-evidence artifact. If the first run passes and quota permits, repeat with the small live sample enabled. Update README using only observed results.

Alternatively use PowerShell or any terminal with Python and requirements installed:

```bash
python scripts/release_gate.py --base-url https://YOUR_ACTUAL_RENDER_URL --require-postgres --require-llm --output evals/results/remote-release-gate.json
python scripts/mcp_smoke.py --base-url https://YOUR_ACTUAL_RENDER_URL
python scripts/inspector_smoke.py --base-url https://YOUR_ACTUAL_RENDER_URL
```

OpenRouter free variants can be rate limited (typically 50 requests/day for unfunded accounts), and free routing can select different tool-capable models. The app makes provider failures visible and safely falls back to deterministic orchestration without ever bypassing confirmation. For the actual model-backed benchmark, run `python evals/run.py --base-url https://YOUR_ACTUAL_RENDER_URL --count 40 --require-llm`. A full real-provider run may exceed quota; do not claim it passed if it did not. Run a smaller live smoke first if quota is limited: `python evals/run.py --base-url https://YOUR_ACTUAL_RENDER_URL --ids 1 2 3 7 9 --require-llm`; existing 40-intent deterministic evidence is independent, labelled and reproducible. For free-only USD rates, set both LLM_INPUT_PRICE_PER_MILLION and LLM_OUTPUT_PRICE_PER_MILLION to 0 in your evaluation shell.

After verification, update README with the actual public root and MCP URL and any genuine model-backed results, then push. Do not replace local benchmark numbers with unsupported claims.

Actual MCP Inspector: create a fresh test token using the POST contract in README, then connect Streamable HTTP to `https://YOUR_ACTUAL_RENDER_URL/mcp` with bearer authentication. Check discovery and one safe search.

## 5. Submission form

- GitHub repository link: the real public repo URL.
- Live link: the real Render HTTPS root URL, not /mcp; README should state the MCP endpoint.
- Suggested three-line description (adjust to match the actually deployed state):

Twiggy Genie is a food-ordering agent with a seeded commerce API and authenticated remote MCP tools, shared by Genie and external assistants.
It enforces diet, allergen, budget, ETA and ownership policies in code, with versioned cart reviews and single-use confirmation before simulated checkout.
Genie provides streaming chat, tool traces, live cart and order tracking, with reproducible end-to-end evaluations.

- Read and disclose AI usage (docs/AI_USAGE_LOG.md). Only make the form's personal authorship/understanding attestation if it is true and consistent with competition rules. 
- Verify README setup, .env.example, demo/test login, feature status, AI usage; ARCHITECTURE.md diagram/data model/trade-offs. Check no secrets are present in Git history.
- Preserve the public deployment and Neon account through 31 January; do not delete the project, revoke necessary secrets, or use a temporary tunnel. Check the URL periodically within usage allowances; free-tier uptime/cold starts and provider availability remain outside the app's control.
