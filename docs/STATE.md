# Project handoff

- Completed — Step 4 checkpoint `00992b6`. Step 5 serves all eight typed tools at `/mcp` using the official Python MCP SDK 1.30.0 and the shared commerce services. See [tool contracts](API.md#mcp-tools) and [AI usage log](AI_USAGE.md).
- Next — build the Genie client over authenticated MCP. Keep model access to tool targets fixed, collect explicit user approval after each displayed preview and keep confirmation IDs under controller control.
- Local setup — development PostgreSQL on loopback reached Alembic revision `0003`. `alembic upgrade head` and `alembic check` succeeded. The test service was stopped after the run.
- Verified — `uv run --locked --offline --env-file .env pytest -q --tb=line` passed all 31 tests on isolated PostgreSQL. The suite launches Uvicorn and runs the SDK smoke script as a separate process with the official catalogue. Coverage includes bearer failures, concurrent users, confirmation expiry and reuse, high-value orders, safety rules and cancellation.
- Decisions — the supplied brief fixes tool names and confirmation semantics. Tool fields follow existing REST service models. Stateless Streamable HTTP uses per-request auth and a database transaction per tool. See [judge access](../README.md#mcp-access-for-judges).
- Pending — deployed host configuration and public MCP verification, Genie, end-to-end intent evaluation and public GitHub submission. The [official brief](BRIEF.md#submission) records the two published deadline dates.
