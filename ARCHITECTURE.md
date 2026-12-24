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

Order tracking derives status from placement time and captured prep and travel intervals. This avoids a background worker and uses the same clock for history, tracking and cancellation. Cancellation is persisted and terminal. The address, price, preparation interval and ETA displayed in order history come from the placement snapshot. REST clients and future Genie clients each collect actual consent before sending a confirmation ID. The backend enforces sequencing and expiry.

## MCP transport

`app.main` registers an ASGI route at `/mcp`. Each FastAPI lifespan starts and closes its own official Python SDK Streamable HTTP session manager. Stateless JSON transport supports independent clients without shared protocol sessions. Host and origin validation accepts loopback and an optional configured public host.

`app.mcp_server` authenticates each HTTP request and puts the verified owner UUID in its ASGI scope. The SDK request context carries that identity into the tool handler. Each call validates its arguments, runs the synchronous commerce service in a worker thread with a fresh database transaction and serializes the typed result. Failures roll back changes and return structured errors. This adds an authentication lookup per request and lets logout take effect on the next request.

The menu adapter omits restaurant descriptions. All other returned text is untrusted display data. Clients must collect separate user approval after every checkout prompt. The server enforces the existing expiring, single-use confirmation sequence. [MCP contracts](docs/API.md#mcp-tools)

## Request path including planned Genie client

```mermaid
flowchart TD
  U[React chat] -->|Authenticated stream| G[FastAPI Genie]
  G <-->|Tool proposals and results| L[Model provider]
  G -->|MCP client| M[Authenticated /mcp]
  I[MCP Inspector] --> M
  R[Commerce REST] --> S[Shared commerce services]
  M --> S
  S --> D[(PostgreSQL)]
```

One Python deployment hosts HTTP routes, the agent and the official MCP ASGI app. Use an async MCP client with a fixed server URL and per-request credentials. Release database transactions before waiting for a network response. Never share a user's headers across requests. Keep REST for the commerce API and account endpoints. All Genie shopping actions use MCP. Render a live cart from actual tool results.

## Entities and boundaries

- Keep catalogue descriptions as untrusted display data. See the [data audit](docs/DATA.md).
- Order access and cancellation are owner-scoped. Checkout snapshots capture the quoted cart and delivery destination.
- Conversations belong to a user. Track the latest relevant line, unresolved question, active constraints, last shown preview and confirmation stage. Do not treat model output as the authoritative cart.

## Decisions to verify against data

1. Extend established catalogue and cart rules to turn-specific restrictions when Genie is implemented. Never weaken a stored allergy or diet. An explicit spending cap covers the whole order. Define how a new explicit budget interacts with the profile budget. Treat “under 300” as strict and “up to 300” as inclusive.
2. Use add_to_cart with a backward-compatible default add operation and explicit set/remove/replace operations if allowed by the competition contract. An edit invalidates a previous preview. Recheck ownership, restrictions, price, availability, budget and version immediately before checkout.
3. Genie must display the current summary and wait for an explicit affirmative in a later turn. Above ₹2,000, it must display the second approval request and wait for a separate affirmative. The controller submits the pending server-generated ID after the corresponding user turn.

## Evidence to add

Include actual modules, an ER diagram, one successful request sequence, one rejected case, threat boundaries, deployment settings without credentials, testing evidence, tradeoffs and known limitations. Reconcile all provisional decisions before submission.
