# AI usage disclosure

AI assistance was substantial in this competition project. ChatGPT assisted with data auditing, requirements/architecture drafting, implementation of the Python commerce API, official MCP SDK integration, Genie agent and UI, guardrail design, test/evaluation scripting, debugging, release documentation, and adapting the database layer to PostgreSQL for hosting. Real execution of integration tests, deterministic intent benchmarks and browser smoke tests was used to distinguish tested functionality from proposed or unverified work. A deliberately mocked model-provider test is not presented as a real LLM benchmark.

The participant supplied the competition brief, dataset and deployment constraints and selected a zero-cost hosting approach. Deployment, public repository ownership, actual provider credentials, code understanding and final submission must be verified by the participant. The participant should review the source and be able to explain it; this record does not certify sole authorship or understanding of every line.

Runtime model usage is independent of development AI assistance: when a configured real provider responds, Genie uses its streamed tool calls; deterministic safety and consent checks remain authoritative. The app explicitly labels no-key mode and provider-failure fallback. Raw evaluation artifacts record whether actual model calls occurred.

Codex assisted on December 27 with the UTF-8 fix, public deployment, credential configuration, live Inspector tests and the structured planning revision after missing previews during the initial OpenRouter evaluation.
