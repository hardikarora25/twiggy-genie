# Project handoff

- Completed — Step 3 checkpoint `7b0a2ec`. Step 4 adds quoted checkout, staged confirmations, atomic placement, order snapshots, owner-scoped history, simulated tracking and cancellation. See [API reference](API.md) and [AI usage log](AI_USAGE.md).
- Next — expose the eight required MCP tools over authenticated Streamable HTTP at `/mcp`, using the existing commerce and order services. Verify the evaluator bearer token against a real MCP client.
- Local setup — development PostgreSQL on loopback reached Alembic revision `0003`. `alembic upgrade head` and `alembic check` succeeded. The test service was stopped after the run.
- Verified — `uv run --locked --offline --env-file .env pytest -q --tb=line` passed all 26 tests on isolated PostgreSQL, including expiry, replay, revised carts and profiles, concurrent placement, staged approval, ownership, cancellation and checkout guardrails. `uv lock --check --offline` passed.
- Decisions — five-minute confirmation lifetime across both approval stages. Cancellation is allowed before preparation. ETA continues to use a city-average origin without address coordinates. See [API reference](API.md).
- Pending — MCP, Genie and verification of separate user consent at the conversation layer, end-to-end intent evaluation, public repository and live deployment. The [official brief](BRIEF.md#submission) records the two published deadline dates.
