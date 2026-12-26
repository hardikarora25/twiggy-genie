# Architecture

## Implemented baseline

Uvicorn serves `app.main:app` from a single Python 3.12 project. Runtime and test dependencies are managed by uv and locked in `uv.lock`. Uvicorn reads host and port from process environment variables. See [local setup](README.md).

`GET /health` reaches `app.main.health` and returns HTTP 200 with `{"status":"ok"}`. The endpoint is a public liveness probe with no database, dataset or network dependencies. Dependency readiness can be measured separately once those services exist.

## PostgreSQL and accounts

- `app.db` opens synchronous SQLAlchemy 2.0 sessions per request using psycopg. Alembic revision `0001` installs the schema, `0002` adds profile delivery coordinates, and `0003` adds checkout confirmations, profile revision and order snapshots.
- A restaurant has many dishes. `app.seed` checks JSON shape, types, duplicate IDs and references before an atomic upsert keyed by source ID. Menu prices retain the source unit of whole rupees. Profile budgets and order money use integer paise.
- A user has one profile and can hold multiple auth sessions. Registered accounts use normalized unique email addresses and Argon2id password hashes. Signup and evaluator issuance create the user, profile and first session atomically. Evaluator accounts have no login credentials and start without an address.
- `app.auth.validate_token` resolves opaque bearer tokens through an indexed digest and checks expiry and revocation. REST and MCP derive the owner from this validator. Logout revokes just the presented token.
- Each owner can have one cart and many orders. Cart lines are unique per cart and dish. Order lines store dish name, quantity and captured unit price.

## Commerce services

`app.commerce_api` authenticates the request, resolves the owner from the bearer session and delegates to `app.catalogue` or `app.cart`. Services accept a database session and a clock value. Cart writes use row locks and commit in the REST route. Profile locks serialize cart increases with profile edits, and owner-keyed cart locks protect line updates and revisions. The API takes dish IDs, while the authenticated owner determines every cart lookup.

`app.catalogue` loads one city's catalogue and checks qualifying dishes together, so a fast expensive dish and a slow cheap dish cannot jointly satisfy a search. `app.commerce_rules` centralizes diet, allergen labels, IST opening hours and delivery estimates. ETA uses address coordinates when supplied and a city average otherwise. The calculation uses the longest prep time for a cart plus one trip. Prices are computed in paise. Charges and discounts are zero under the available requirements. See [API reference](docs/API.md).

## Checkout and orders

`app.order_api` passes the authenticated owner and a clock into `app.orders`. A preview stores a digest of the opaque approval ID, the owner, cart and profile revisions, quote, limits and expiry. Issuing a new preview supersedes the previous pending approval. Profile updates increment the checkout revision only when values change.

Order placement locks the profile and cart, then validates the owner-scoped confirmation and locks the quoted catalogue rows against concurrent updates. It rechecks current policies and compares the rebuilt quote with the stored preview. For a high-value order, stage one consumes its ID and issues a distinct stage-two ID with the original deadline. Final placement consumes the ID, persists the approved snapshot and line prices, and clears the cart in one transaction. The unique owner and cart revision constraint backs up serialization.

Order tracking derives status from placement time and captured prep and travel intervals. This avoids a background worker and uses the same clock for history, tracking and cancellation. Cancellation is persisted and terminal. The address, price, preparation interval and ETA displayed in order history come from the placement snapshot. REST clients and Genie each collect actual consent before sending a confirmation ID. The backend enforces sequencing and expiry.

## MCP transport

`app.main` registers an ASGI route at `/mcp`. Each FastAPI lifespan starts and closes its own official Python SDK Streamable HTTP session manager. Stateless JSON transport supports independent clients without shared protocol sessions. Host and origin validation accepts loopback and an optional configured public host.

`app.mcp_server` authenticates each HTTP request and puts the verified owner UUID in its ASGI scope. The SDK request context carries that identity into the tool handler. Each call validates its arguments, runs the synchronous commerce service in a worker thread with a fresh database transaction and serializes the typed result. Failures roll back changes and return structured errors. This adds an authentication lookup per request and lets logout take effect on the next request.

The menu adapter omits restaurant descriptions. All other returned text is untrusted display data. Clients must collect separate user approval after every checkout prompt. The server enforces the existing expiring, single-use confirmation sequence. [MCP contracts](docs/API.md#mcp-tools)

## Request path

```mermaid
flowchart TD
  U[Future chat UI] -->|Authenticated stream| G[FastAPI Genie]
  G <-->|Tool proposals and results| L[Model provider]
  G -->|MCP client| M[Authenticated /mcp]
  I[MCP Inspector] --> M
  R[Commerce REST] --> S[Shared commerce services]
  M --> S
  S --> D[(PostgreSQL)]
```

One FastAPI deployment hosts chat, REST and the MCP ASGI application. The future UI can consume the [chat stream](docs/API.md#genie-chat). The current controller emits tool and cart events immediately, then validated reply lines. Raw model output stays internal.

## Conversation and provider

`app.chat_api` reserves one turn per authenticated owner using a row lock and a 75-second lease. It commits before network I/O and saves the result in a second short transaction conditional on the lease ID. A competing turn receives 409. A crashed worker leaves a bounded wait. Migration 0004 adds `conversations` keyed by the user FK with cascading deletion. A bounded JSONB history keeps the last 50 exchanges. Only eight recent exchanges, the live cart, active limits and relevant profile fields enter model context. This bounds the prompt at the cost of older conversational references.

`app.genie` opens a fresh official MCP session to the configured loopback `/mcp` with the caller's bearer header. It discovers the eight tools, validates inputs and results with the server's models and feeds structured results back to `app.provider`. The Gemini REST adapter translates schemas, preserves function signatures within the turn and sends its key only in the Google API header. Adding another adapter requires registering it in `PROVIDERS`. The caller cannot select a network target. Raw credentials, addresses and backend confirmation IDs are excluded from model context.

A turn has at most eight model rounds, twelve commerce tool calls including the initial cart read, one cart mutation and 60 seconds overall. MCP reads time out after ten seconds. Only inference may retry once on timeout. Rate limiting ends the turn. Multiple read calls are executed sequentially and batches containing writes are refused. Cart changes already committed by MCP survive subsequent model failures, so clients should inspect current state before retrying.

## Constraints and approval

- The model can ask one question or select dish IDs from matching menus. Python renders actual names, prices and ETAs. The MCP menu excludes descriptions. `app.chat_rules` filters obvious injected text before sending tool results and history to Gemini. Text filtering is heuristic. Tool allowlisting, typed arguments, mutation checks, owner isolation and the placement gate enforce the important boundaries independently.
- Recognized text constraints and explicit limits can tighten diet, exclusions, total budget and ETA. “Under ₹300” caps the order at 29,999 paise. “Up to ₹300” permits 30,000. A reset clears conversation limits only. The profile remains authoritative. For a swap, MCP removes the old line and adds the new one in one transaction. Applying the shared quote checks before commit rolls back an unsafe replacement.
- On preview Genie displays the server quote, ends the turn and saves the short-lived MCP confirmation ID in private pending state. Only a separate random public reference appears in chat. Reserving the next turn clears that pending state. Python accepts an exact affirmative with the matching reference and no constraint edits. It calls `place_order` directly via MCP. A model-generated placement is always denied. Above ₹2,000 the additional approval gets a fresh reference and requires a separate turn.
- For example, changing a quantity after preview changes the cart revision. The next approval fails commerce validation with `confirmation_stale`. A new preview is required. Cancellation requires an explicit order ID and follows the same ownership and timing rules as REST.

## Web client

`frontend/` is a React and TypeScript Vite application styled with Tailwind and a small design stylesheet. The development server proxies `/api` to FastAPI. Production serves the built assets from the same origin or sets a fixed API origin and a matching explicit CORS origin. The Gemini key and MCP credentials stay on the server. The browser sends only its own bearer token to REST and `/api/chat/stream`.

Chat consumes SSE `tool_start`, `tool_end`, `cart`, `delta` and `done` events. The cart panel also refreshes from the owner-scoped REST API after a turn. Preview controls submit the public `preview_id` with a new affirmative or rejection message. Backend consent checks and order confirmation remain authoritative. Profile and cart edits disable the displayed approval control until a new preview is issued. The account session token is kept in browser session storage and cleared on logout.

A responsive sidebar, central conversation and cart panel become drawers on narrow viewports. Recommendation cards render actual returned dish records. Order cards render stored snapshots and current simulated status. All strings are rendered as React text. No catalogue text is treated as markup.
