# AI usage disclosure

AI assistance was substantial in this competition project. ChatGPT assisted with data auditing, requirements/architecture drafting, implementation of the Python commerce API, official MCP SDK integration, Genie agent and UI, guardrail design, test/evaluation scripting, debugging, release documentation, and adapting the database layer to PostgreSQL for hosting. Real execution of integration tests, deterministic intent benchmarks and browser smoke tests was used to distinguish tested functionality from proposed or unverified work. A deliberately mocked model-provider test is not presented as a real LLM benchmark.

The participant supplied the competition brief, dataset and deployment constraints and selected a zero-cost hosting approach. Deployment, public repository ownership, actual provider credentials, code understanding and final submission must be verified by the participant. The participant should review the source and be able to explain it; this record does not certify sole authorship or understanding of every line.

Runtime model usage is independent of development AI assistance: when a configured real provider responds, Genie uses its streamed tool calls; deterministic safety and consent checks remain authoritative. The app explicitly labels no-key mode and provider-failure fallback. Raw evaluation artifacts record whether actual model calls occurred.

Codex assisted on December 27 with the UTF-8 fix, public deployment, credential configuration, live Inspector tests and the structured planning revision after missing previews during the initial OpenRouter evaluation.

## December 27 release revision

The participant supplied a proposed Claude patch and a written list of independently observed failures. Codex reviewed the patch and used selected ideas with additional implementation, including list parsing, unsupported-allergy refusal, transactional review revocation, model constraint merging, menu grounding, bounded provider cooldown, a canonical safety summary and new tests. A separate Claude audit file was unavailable for this pass.

Codex compared the same 44 targeted cases with the archived c579731 snapshot, ran the separate official benchmark, verified CI on the release branch, deployed 6dd544d to the existing service, and tested the public app, PostgreSQL, SDK and Inspector. The provider-required public gate passed 28/29 checks. The live OpenRouter request returned HTTP 429. The hosted browser exercised fallback. Controlled stub tests demonstrate adapter behavior only. No new model-backed success or actual provider cost is claimed.
