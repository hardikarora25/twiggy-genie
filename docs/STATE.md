# Project handoff

- Completed — initialized local Git on `main`, audited the official v1 dataset, and set up FastAPI and Uvicorn on Python 3.12 with uv.
- Next — implement the catalogue schema and an idempotent seed from v1 JSON, preserving the source IDs and validating dish references. Use an isolated test database.
- Run from the repository root — `uv sync --locked`, then `uv run --locked uvicorn app.main:app`. Host and port can be set through the environment. See [README](../README.md).
- Verified — on CPython 3.12.12, `uv lock --check --offline` succeeded and `uv run --locked --offline pytest -q` passed (1 test). `uv sync --locked --offline --no-dev` succeeded in a fresh temporary environment. Uvicorn loaded a temporary env file and `curl` returned HTTP 200 with `{"status":"ok"}`.
- Data — audited 120 restaurants, 3,000 dishes and 40 intents. JSON and CSV catalogue values match. Restore the Git-ignored official files under `data/raw/` on another machine. See [DATA.md](DATA.md).
- Pending verification — the signed-in Round 2 brief and portal deadline, hosted deployment and end-to-end evaluation. Public submission rules are linked in the README. Database models, authentication and application features remain pending.
- Open decisions — eval delivery origin, hours and ETA rules, diet and allergen alias mapping, budget semantics, MCP argument details, deployment host and model provider.
