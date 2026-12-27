# AI Usage Log

This project was designed, verified, and shipped for India AI Open Round 2 using AI coding assistants (Codex and Antigravity) as engineering productivity tools alongside manual architecture review, dataset verification, and live testing.

| Area | How AI assistance was used | Verification performed |
| --- | --- | --- |
| Baseline & Database | Assisted with initial FastAPI scaffolding, SQLAlchemy 2.0 models, Alembic migrations, and the idempotent catalogue seed script (`app/seed.py`). | Audited `restaurants.json`/`dishes.json` against CSVs, verified lockfiles, and confirmed atomic upsert of 120 restaurants and 3,000 dishes. |
| Commerce, Checkout & Orders | Helped draft catalogue filters, integer-paise cart calculations, two-stage confirmation state, snapshot persistence, and order-status simulation. | Verified with isolated PostgreSQL integration tests covering combined filters, concurrency locks, high-value approvals (>₹2,000), owner isolation, and cancellation. |
| MCP Server & Genie Agent | Assisted with Streamable HTTP MCP mounting (`app/mcp_server.py`), Gemini function-calling integration, SSE streaming, conversation persistence, and Hinglish parsing/guardrails. | Verified all 8 typed tools with the official Python MCP SDK (`scripts/mcp_smoke.py`), scripted multi-turn regressions, and live Gemini/MCP runs. |
| React Frontend | Helped scaffold and iteratively redesign the React/TypeScript/Vite/Tailwind UI (`frontend/`), live catalogue discovery, coordinate ETA picker, and responsive mobile drawers. | Verified with `tsc --noEmit`, 12 Vitest unit tests, Vite production builds, and headless Chrome desktop/mobile flows. |
| Evaluation & Hosting | Assisted with building the reproducible 25-intent live evaluation runner (`scripts/eval_live.py`), failure analysis, and Render/Vercel deployment configs. | Ran the 25-intent evaluation (`23/25` passed, 0 constraint violations) and verified the live Vercel + Render + Neon stack end-to-end during opening hours. |

All competition guardrails (diet, allergen, budget, and two-stage explicit checkout approval) are enforced deterministically in server code rather than relying on LLM prompts.
