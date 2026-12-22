# Project handoff

- Completed — Step 1 checkpoint `5624b7d`. Step 2 adds PostgreSQL 17 setup, Alembic revision `0001`, models for catalogue, accounts, carts and orders, repeatable JSON seeding and REST account endpoints with shared bearer validation.
- Next — implement the shared commerce services and REST routes for catalogue search, menus and owner-scoped carts. Test account isolation at the service boundary and enforce diet, allergens, availability and budget in code.
- Local setup — start PostgreSQL, configure the database URL in the ignored `.env`, apply `alembic upgrade head` and run `python -m app.seed` through uv. See [README](../README.md).
- Verified — `alembic upgrade head` and `alembic check` passed on a disposable PostgreSQL 17 instance. Two CLI seed runs left 120 restaurants and 3,000 dishes. The integration suite passed all 4 tests, covering health, profile ownership, distinct eval users, session expiry and revocation, full catalogue equality and seed rollback.
- Pending verification — the signed-in Round 2 brief, portal deadline, hosted deployment and end-to-end evaluation. Commerce APIs and MCP remain pending.
- Open decisions — eval delivery origin, hours and ETA rules, diet and allergen aliases, budget semantics, checkout confirmation persistence, MCP arguments, deployment host and model provider.
