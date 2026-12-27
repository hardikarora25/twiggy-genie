# Twiggy Genie

Twiggy Genie is a food-ordering project for India AI Open Round 2 (AI Engineer, Build). The Python 3.12 FastAPI service exposes a PostgreSQL catalogue, carts, checkout and simulated orders through REST and eight authenticated MCP tools. Genie handles multi-turn food ordering through authenticated chat and streaming APIs. Try the [live Twiggy Genie web app](https://twiggy-genie-opal-two.vercel.app).

## Run locally

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from the repository root.

```bash
uv python install 3.12
uv sync --locked
uv run --locked uvicorn app.main:app
```

In another terminal, run:

```bash
curl -fsS http://127.0.0.1:8000/health
```

Expected response is HTTP 200 with `{"status":"ok"}`. Interactive API docs are at `http://127.0.0.1:8000/docs`.

## PostgreSQL and configuration

The health endpoint runs with defaults. To use catalogue or account data, start Docker Desktop or another Docker Engine with Compose, then run `cp -n .env.example .env`. Set a strong, unique `POSTGRES_PASSWORD` in the ignored `.env`. Set `DATABASE_URL` to a `postgresql+psycopg` URL using that password, the role `twiggy`, host `127.0.0.1`, port `55432` and database `twiggy_genie`. Use a URL-safe password or percent-encode it in the URL. With an existing PostgreSQL instance, set `DATABASE_URL` for that instance and skip the Docker command.

```bash
docker compose up -d --wait postgres
uv run --locked --env-file .env alembic upgrade head
uv run --locked --env-file .env python -m app.seed
uv run --locked --env-file .env uvicorn app.main:app
```

Extract the official dataset before seeding. The seed upserts the two JSON files by source ID in one transaction. Running it again on unchanged files keeps the same rows. `--data-dir` overrides the default `data/raw/`.

For a hosted runtime, set `DATABASE_URL`, `UVICORN_HOST` and `UVICORN_PORT` through the host's environment. Install with `uv sync --locked --no-dev` and start with `uv run --locked --no-dev uvicorn app.main:app`. `AUTH_TOKEN_TTL_SECONDS` defaults to 86400.

The backend runs on Render Free at [twiggy-genie-rg22.onrender.com](https://twiggy-genie-rg22.onrender.com), with MCP at `/mcp`. `render.yaml` records the locked uv build and Uvicorn's `0.0.0.0:$PORT` start command. Render stores `DATABASE_URL` and `GEMINI_API_KEY` as service environment variables; set `MCP_PUBLIC_HOST` to the actual Render hostname. Genie derives its internal loopback MCP URL from runtime `PORT`. The production database is Neon; local `.env` remains for Docker development. Free instances can spin down when idle.

## Accounts

| Endpoint | Input and result |
| --- | --- |
| `POST /api/auth/signup` | Email, password (8–128 characters), address, city, diet, allergens and budget. Returns a token. |
| `POST /api/auth/login` | Email and password. Returns a new token. |
| `POST /api/eval/token` | Diet, allergens, city and budget. Returns a token for a fresh evaluator profile each time. |
| `GET /api/profile` | Bearer token. Returns the current profile. |
| `PUT /api/profile` | Bearer token plus address, city, diet, allergens and budget. Updates the current profile. |
| `POST /api/auth/logout` | Bearer token. Revokes that session. |

Send budgets as JSON numbers in rupees with up to two decimal places. Valid diets are `veg`, `jain`, `eggetarian` and `nonveg`. Pass tokens through the `Authorization: Bearer` header.

## Genie chat

Run the migrations and seeded server above. Set `GEMINI_API_KEY` only in the ignored local environment or the host secret manager. The default `GENIE_PROVIDER=gemini` adapter uses [Gemini 3.1 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite) with [function calling](https://ai.google.dev/gemini-api/docs/function-calling). Override `GENIE_MODEL` with a compatible Gemini model ID. Match `GENIE_MCP_URL` to the application's loopback port, normally `http://127.0.0.1:8000/mcp`.

In FastAPI's `/docs`, authorize with a fresh evaluator token and use `POST /api/chat` for each message. Try `{"message":"Suggest a vegetarian dish under ₹400, no peanuts"}`, then ask to add a suggested dish, change its quantity and show the checkout preview. Review the actual items, destination, ETA and total. Approve in a **new** message with `{"message":"yes","preview_id":"<displayed preview UUID>"}` or reply `no`. Above ₹2,000 review the second prompt and use its new UUID for the second approval.

[Chat API and SSE events](docs/API.md#genie-chat) cover history, constraints, live tool events and cart updates. Ordinary tests use a scripted model and require no provider credentials. To run a real Gemini smoke test, start the test database as below, extract the dataset and run `uv run --locked --env-file .env pytest -q tests/live_genie.py`. This opt-in test uses API quota and places a simulated order in an isolated schema.

Ask “Any restaurants open?” to browse kitchens without naming a dish. Genie checks opening hours in IST, can show closed kitchens and their listed hours for later, and explains a catalogue-confirmed dietary conflict before suggesting compatible alternatives.

## MCP access for judges

Start the seeded application with the PostgreSQL configuration above. Use the same base URL for the token request and the MCP server. Locally the base URL is `http://127.0.0.1:8000`. For a hosted server set `MCP_PUBLIC_HOST` to its public hostname, including a port if present, and forward the original Host and Authorization headers.

1. In `/docs`, select `POST /api/eval/token`, click **Try it out** and execute the JSON below. Each call creates a fresh user. Copy the response's `token` value privately.
2. In MCP Inspector select **Streamable HTTP** and enter `http://127.0.0.1:8000/mcp` or the deployed base URL followed by `/mcp`. Add the header `Authorization: Bearer <token>` and connect.
3. List tools, call `search_restaurants` with `{}`, then pass a returned ID to `get_menu` as `restaurant_id`. Follow the [eight tool contracts](docs/API.md#mcp-tools) for checkout. Display each preview and collect the user's approval before calling `place_order`.

```json
{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}
```

The included official Python SDK client obtains its own fresh evaluator credential. The first command checks initialization, discovery, search, menu and an empty cart. The second also adds an item and asks before placing, tracking and cancelling a simulated order. It requires an open restaurant. Set `--base-url` to the application root for a remote run.

```bash
uv run --locked python scripts/mcp_smoke.py
uv run --locked python scripts/mcp_smoke.py --checkout
```

## Commerce API

Use `GET /api/restaurants`, `GET /api/restaurants/{restaurant_id}/menu` and `GET /api/dishes` to browse using your delivery city and dietary profile. Use `/api/cart` and `/api/cart/items` to manage your cart. The cart enforces restaurant hours, dietary and allergen restrictions, and the profile budget. See [API reference](docs/API.md) for parameters, response fields, pricing and ETA rules.

Create a preview with `POST /api/checkout/preview` and submit its ID to `POST /api/orders` only after approval. A total over ₹2,000 returns a new ID and requires separate approval. Orders can be listed, tracked or cancelled before preparation. See [checkout API](docs/API.md#checkout-and-orders).

## Tests

```bash
uv run --locked pytest -q
```

To run the integration suite, set a separate `TEST_POSTGRES_PASSWORD` in `.env` and configure `TEST_DATABASE_URL` for role `twiggy` on `127.0.0.1:55433`, database `twiggy_genie_test`. Tests use a temporary schema in this dedicated database. Extract the official JSON files for the seed and SDK smoke tests. MCP tests start Uvicorn on a temporary loopback port.

```bash
docker compose --profile test up -d --wait postgres-test
uv run --locked --env-file .env pytest -q
docker compose --profile test stop postgres-test
```

## Dataset and submission

Extract the official Twiggy Genie v1 files from the India AI Open Round 2 portal into `data/raw/`. The directory is Git-ignored. The health endpoint runs independently of the data. See the [schema audit](docs/DATA.md), [competition checklist](docs/BRIEF.md), [architecture](ARCHITECTURE.md) and [evaluation plan](docs/EVALS.md).

Round 2 requires a fresh public repository, a live link, a short project summary and an AI walkthrough. The signed-in form screenshot shows 27 December at 11:59 p.m. IST. The public rules list 26 December at the same time. [Competition brief](docs/BRIEF.md#submission) · [Public rules](https://acciojob.com/aiopen/rules)

See the [AI usage log](docs/AI_USAGE.md) for the development assistance and checks recorded so far.

## Frontend

The React, TypeScript, Vite and Tailwind UI is in `frontend/`. Start PostgreSQL, migrate and seed as above, then run the backend and frontend in separate terminals.

```bash
uv run --locked --env-file .env uvicorn app.main:app --host 127.0.0.1 --port 8000
cd frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. Vite proxies `/api` to `http://127.0.0.1:8000`. Sign up with a delivery address, diet, allergies and budget, or log in. Genie streams tool activity and cart updates. Review a displayed checkout preview and press **Yes, place order**. Totals above ₹2,000 require the separate **Approve again** action. The UI also supports profile edits, order history, tracking, cancellation and mobile cart navigation.

In signup or Preferences, enter your delivery address, then choose **Use current location** if you are there or paste the latitude and longitude from your delivery pin. Confirm the pair before saving. The app uses the coordinates for an address-based estimate. Leaving them blank uses a labelled city estimate. Both estimates combine prep time with modeled travel time.

The production frontend runs on Vercel Hobby with project root `frontend/`. `frontend/vercel.json` uses `npm ci`, `npm run build` and output directory `dist`. The Vercel production build sets `VITE_API_BASE_URL=https://twiggy-genie-rg22.onrender.com`. Render sets `CORS_ORIGINS=https://twiggy-genie-opal-two.vercel.app`. Render holds the Gemini and database credentials. Browser sessions keep their own bearer token in session storage. The Vercel release was deployed with the CLI from the committed repository. Render Free instances spin down when idle and can return a brief `502` (`x-render-routing: no-deploy`) until cold start finishes (~20–30 s).

Verification commands are `npm run typecheck`, `npm test` and `npm run build` in `frontend/`, plus `uv run --locked --env-file .env pytest -q` at the repository root. `tests/live_browser.py` is an opt-in Chrome test against isolated PostgreSQL and real Gemini. It starts a temporary API, uses the running Vite server and creates only synthetic test accounts.

## Measured live evaluation

The [evaluation report](docs/EVAL_REPORT.md) and [machine-readable results](evals/results.json) contain 25 official intent runs with real Gemini, the MCP server, official catalogue and isolated users in a temporary test schema. The final attempts passed **23/25 (92%)**, with **0 observed constraint violations**. Clarification checks passed **4/4** and consent-flow checks **4/5**. Mean successful tool calls were **3.88** per task. Mean latency was **18.91 s**, with **45.786 s p95**. The provider reported **180,833 input** and **1,939 output** tokens for these final attempts, including **6 inference timeouts retried**. At the [official Gemini 3.1 Flash-Lite paid list prices](https://ai.google.dev/gemini-api/docs/pricing), the estimated cost is **$0.048119 USD**. Actual billed amount is unknown.

Intent 5's ₹400 profile budget conflicts with its requested above-₹2,000 approval. Intent 15 requests an exact dish absent from its delivery city. Both remain task failures and created no unsafe order. Earlier failures and reruns remain in the JSON results. The evaluation covered 25 IDs because the live run was taking substantial time. Run `GENIE_MIN_PROVIDER_INTERVAL_SECONDS=4.1 uv run --locked --env-file .env python -m scripts.eval_live --ids 1-25 --run-id step8-live-v2` with the dedicated test database configured to reproduce or resume it. See [evaluation method](docs/EVALS.md).

Including retained diagnostic and baseline attempts, the recorded paid-list cost estimate is **$0.078008 USD** across 41 attempts. This is a list-price calculation, not a billing statement.
