# Architecture

## Implemented baseline

Uvicorn serves `app.main:app` from a single Python 3.12 project. Runtime and test dependencies are managed by uv and locked in `uv.lock`. Uvicorn reads host and port from process environment variables. See [local setup](README.md).

`GET /health` reaches `app.main.health` and returns HTTP 200 with `{"status":"ok"}`. The endpoint is a public liveness probe with no database, dataset or network dependencies. Dependency readiness can be measured separately once those services exist.

## PostgreSQL and accounts

- `app.db` opens synchronous SQLAlchemy 2.0 sessions per request using psycopg. The engine is initialized on first database use. Alembic revision `0001` installs the schema.
- A restaurant has many dishes. `app.seed` checks JSON shape, types, duplicate IDs and references before an atomic upsert keyed by source ID. Menu prices retain the source unit of whole rupees. Profile budgets and order money use integer paise.
- A user has one profile and can hold multiple auth sessions. Registered accounts use normalized unique email addresses and Argon2id password hashes. Signup and evaluator issuance create the user, profile and first session atomically. Evaluator accounts have no login credentials and start without an address.
- `app.auth.validate_token` resolves opaque bearer tokens through an indexed digest and checks expiry and revocation. REST uses the result to derive the profile owner. Future MCP handlers can call the same validator with their own request-scoped session. Logout revokes just the presented token.
- Each owner can have one cart and many orders. Cart lines are unique per cart and dish. Order lines store dish name, quantity and captured unit price. Service-layer owner filtering and checkout behavior are next.

## Planned request path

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
- Commerce services must enforce cart and order ownership and preserve order line snapshots. Pending confirmation will link the owner, cart revision, immutable summary, expiry and consumption state.
- Conversations belong to a user. Track the latest relevant line, unresolved question, active constraints, last shown preview and confirmation stage. Do not treat model output as the authoritative cart.

## Decisions to verify against data

1. Map profile diets to dish `veg_type` and `jain_friendly`, and map allergen aliases to the seven observed labels explicitly. Unknown safety information must not silently pass a restricted request. Restaurant coordinates are supplied and eval profiles provide a city. Define a reproducible eval delivery origin, travel speed, rounding, overnight-hours and time-zone behavior, and multi-item ETA.
2. Profile and turn restrictions combine. Never weaken a stored allergy or diet. An explicit spending cap covers the whole order. Document how a new explicit budget interacts with the profile default. Treat “under 300” as strict and “up to 300” as inclusive. Avoid inventing fees. Never silently mix restaurants if the cart assumes one.
3. Use add_to_cart with a backward-compatible default add operation and explicit set/remove/replace operations if allowed by the dataset contract. An edit invalidates a previous preview. Recheck ownership, restrictions, price, availability, budget and version immediately before a write.
4. On preview, return an opaque short-lived ID and a priced summary. Genie shows this and waits for an explicit affirmative in a later user turn. Only the controller may submit the pending ID. Above ₹2,000, the first place attempt should request an additional confirmation and create no order. Use a separate short-lived challenge for the second approval. Keep the same tool name. Reject a first-call shortcut. The bare MCP server can verify the protocol sequence, while Genie must tie approvals to actual user turns. An external client is responsible for collecting real consent.
5. Consume approval and insert one order atomically. Lock or conditionally update the appropriate records. Enforce uniqueness for duplicate requests. Simulate progress from persisted timestamps and an injectable clock. Record cancellation as terminal and document its cutoff.

## Evidence to add

Include actual modules, an ER diagram, one successful request sequence, one rejected case, threat boundaries, deployment settings without credentials, testing evidence, tradeoffs and known limitations. Reconcile all provisional decisions before submission.
