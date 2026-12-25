# AI usage log

This log records Codex assistance visible in the project work and the checks run during that work.

| Step | AI assistance | Verification performed |
| --- | --- | --- |
| 1. Baseline | Audited the official catalogue files and drafted the FastAPI baseline, dependency setup and docs. | Compared JSON and CSV values, checked the uv lockfile, ran the health test and verified HTTP 200 over local Uvicorn. |
| 2. Database and auth | Implemented PostgreSQL models, Alembic migrations, the seed command and account and evaluator-token routes. | Ran the isolated PostgreSQL integration suite and confirmed two seed runs left 120 restaurants and 3,000 dishes. |
| 3. Commerce and brief audit | Implemented catalogue and cart services, documented API rules and compared the project with the entrant's supplied portal screenshots. | Ran the isolated commerce suite, confirmed development catalogue counts, and checked the evaluator schema and missing MCP route. |
| 4. Checkout and orders | Implemented confirmation state, order snapshots, lifecycle simulation and REST routes. Drafted the migration, integration coverage and API documentation. | Checked staging before checkpointing Step 3. The checkout suite covers replay, concurrent placement, changed constraints, second approval, owner isolation and cancellation. Results are recorded in the project handoff. |
| 5. MCP server | Inspected the official Python SDK interfaces, implemented the authenticated Streamable HTTP adapter and drafted the client smoke script and judge instructions. | Checked staging before checkpointing Step 4. Ran the SDK against Uvicorn and isolated PostgreSQL, including the official catalogue, concurrent clients, invalid and revoked credentials, guardrail failures and both confirmation stages. |
| 6. Genie agent | Codex checked the Step 5 checkpoint, reviewed Google function calling, implemented the Gemini adapter, MCP loop, persistent chat, limits, staged consent, streaming, tests and documentation. | Scripted tests used real MCP over HTTP and isolated PostgreSQL. Initial live inference timed out intermittently. Added one bounded inference retry and verified recommendation, follow-up selection, checkout preview and a separately approved simulated order with live Gemini. |

The contestant supplied project scope and the official portal screenshots. Model-backed smoke tests use synthetic evaluator profiles with the official catalogue. They do not measure the full competition intent set.
