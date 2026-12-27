# Twiggy Genie — start here

This is a runnable release of the competition project, not just a blueprint.

1. [README.md](README.md): setup, features, exact test-token and MCP contract, verified metrics.
2. [SUBMISSION.md](SUBMISSION.md): time-sensitive GitHub and zero-cost Render + Neon deployment instructions.
3. [ARCHITECTURE.md](ARCHITECTURE.md): actual implementation and security/transaction tradeoffs.
4. [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md): measured and unverified features.
5. [docs/AI_USAGE_LOG.md](docs/AI_USAGE_LOG.md): accurate development assistance disclosure.

Run from source: create a Python 3.12 virtual environment, install requirements.txt, and run python run.py. No provider key is needed for labeled local deterministic mode; configure OpenRouter for model-assisted search planning and server-driven MCP calls. PostgreSQL hosting requires a private DATABASE_URL.

The old pre-implementation requirements and task plan remain under .kiro/specs/twiggy-genie and BUILD_WITH_KIRO_OR_CODEX.md for traceability. They are historical planning materials, not the actual release status.
