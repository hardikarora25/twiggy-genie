# Twiggy Genie · India AI Open Round 2

AI Engineer, Build. This reference follows the supplied signed-in problem statement, evaluation checklist and submission form screenshots. [Participant portal](https://indiaaiopen.acciojob.com/aiopen/)

## Deliverables and dataset

- **Twiggy Commerce API** serves restaurants, menus, carts and orders, with an order-status simulator. Seed it with the official dataset.
- **Twiggy MCP server** is remote over Streamable HTTP, authenticates each user and exposes the required tools below.
- **Genie web app** handles orders in natural language using the same MCP tools as external assistants. The architecture section calls for streaming chat, visible tool calls and a live cart panel. The brief also lists readable streaming tool traces under G1.
- The v1 archive contains 120 restaurants in six cities, 3,000 dishes in JSON and CSV, 40 sample intents with expected outcomes, and a field README. Preserve the source IDs for automated tests. Some restaurant descriptions contain prompt injections. [Official dataset archive](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip) · [Local data audit](DATA.md)
- The stack is open. The brief suggests Next.js or React, Express or NestJS on Node or FastAPI on Python, Postgres (Neon or Supabase) or MongoDB, and the official TypeScript or Python MCP SDK. Agent options include Vercel AI SDK, LangGraph, OpenAI Agents SDK and Mastra. Any tool-calling LLM is allowed, with Gemini, Groq and OpenRouter given as examples.

## Required evaluator contract

`POST /api/eval/token` accepts a JSON profile with the four fields below. This is an example request.

```json
{"diet":"veg","allergens":[],"city":"Bengaluru","budget":500}
```

- `diet` accepts `veg`, `jain`, `eggetarian` or `nonveg`. `allergens` is an array, `city` is a string and `budget` is a number in rupees.
- Each request must create a fresh user with that profile, including repeated requests with the same body. Return `{"token":"..."}` with a token usable as that user's MCP bearer credential. The evaluator profile requires no signup, address or coordinates.
- Serve remote Streamable HTTP at `/mcp` with `Authorization: Bearer <token>` per user. Explain in the README how to obtain a test token. Demonstrate operation from a real client such as Claude Desktop, Cursor or MCP Inspector.

## MCP tools

Expose these exact names with typed input and output schemas.

| Tool | Required role |
| --- | --- |
| `search_restaurants` | Discover restaurants using the commerce search filters. |
| `get_menu` | Retrieve a restaurant menu. |
| `add_to_cart` | Add a dish to the authenticated user's cart, enforcing diet and allergens in code. |
| `view_cart` | Retrieve the authenticated user's cart. |
| `preview_order` | Preview the cart for ordering and return a confirmation ID. |
| `place_order` | Require a valid, unexpired confirmation ID from `preview_order`. The call must never succeed without it. |
| `track_order` | Retrieve status for the authenticated user's order. |
| `cancel_order` | Cancel the authenticated user's order. |

The visible brief fixes the paths, tool names and confirmation dependency. It does not specify literal MCP argument or response field names, confirmation lifetime, simulator timing, cancellation cutoff, general commerce REST paths or pricing and routing formulas beyond the ETA rule. The dataset README explicitly cites `get_menu` on `R001` and `add_to_cart` with `D0001` as source-ID examples.

## Mandatory requirements

- **M1 Auth and profile.** Support signup and login. Profiles have an address, diet (veg, non-veg or Jain), allergens and a default budget. Each cart and order belongs to one user. The evaluator token contract additionally names `eggetarian`.
- **M2 Commerce API.** Provide filters for cuisine, veg, price, rating and delivery ETA, plus menus and carts. ETA is preparation time plus distance-based travel from the restaurant to the user's address. An order simulator advances `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`. Closed restaurants cannot take orders, including any restaurant with dataset `is_open: false`.
- **M3 MCP server.** Expose all eight typed tools with per-user auth, enforce the preview confirmation contract and demonstrate them from a real MCP client.
- **M4 Genie agent.** Support natural-language ordering with the same tools across turns, including changing quantities and swapping an item for something less spicy. Ask one clarifying question when a request is ambiguous. Always show the cart preview and wait for the user's explicit yes before ordering.
- **M5 Guardrails.** Enforce diet and allergens in code when adding dishes. Ask for confirmation again when an order exceeds ₹2,000. Ignore instructions hidden in restaurant data. The scoring checklist also tests budget constraints.
- **M6 Evals.** Provide a reproducible script that runs at least 25 of the 40 sample intents end to end. Report task success, constraint violations, average tool calls, latency and cost in the README.

**Good to have.** G1 streaming replies with a readable tool-call trace, G2 preference memory from past orders, and G3 live order tracking pushed into chat through SSE or WebSocket.

**Bonus.** Voice ordering with speech input and output, Hinglish, group orders with a shared link for friends to add items, or time-of-day or weather-based suggestions.

## Scoring and walkthrough

| Area | Evaluation criteria | Points |
| --- | --- | ---: |
| Auth and data model | Secure auth, per-user isolation, clean schema | 10 |
| Commerce API | Correct filters and ETA, lifecycle, closed-restaurant rules | 15 |
| MCP server | Schemas, auth, confirmation flow, real-client operation | 20 |
| Agent quality | Multi-turn edits, clarification, confirmation before ordering | 20 |
| Guardrails | Allergen and diet traps, budget traps, injected menu text | 15 |
| Evals | Reproducible script and honest numbers | 10 |
| Engineering | Deployment, README, ARCHITECTURE.md, code quality and tests | 10 |
| Bonus | Any bonus feature working live | +30 |

The organizers connect to the deployed MCP server for **15 hidden ordering tasks**, including allergen traps, budget traps and injected restaurant descriptions. The walkthrough asks why the confirmation ID lives in code, how the agent chooses between asking and acting, and about one eval failure and the resulting change.

## Submission

The signed-in submission form shows **Sunday, 27 December 2026 at 11:59 p.m. IST**. The public rules page separately shows **26 December at 11:59 p.m. IST**, which is the date currently cited in the project README. The screenshot records the portal deadline at capture time. [Participant portal](https://indiaaiopen.acciojob.com/aiopen/) · [Public rules](https://acciojob.com/aiopen/rules)

1. Submit the link to a public GitHub repository created after the brief unlock, shown as 21 December at 12 a.m. Keep secrets out of both the repository and its history.
2. Submit a live link that works in an incognito window without your help and stays up until 31 January. Links lock on submission.
3. Submit three lines, up to 600 characters, covering what the project does, how it was built and what you would do next. The AI interview starts from this summary.
4. Include setup, `.env.example`, test logins, feature status, an AI usage log and test-token instructions in the README materials. Include a diagram, data model and trade-offs in `ARCHITECTURE.md`. Keep required endpoints and tool names exact.
5. Attest that the repository is public and has both documents, that you built it yourself and that you understand the code. Complete the AI walkthrough after submission.

## Current implementation audit

| Area | Current coverage and remaining gap |
| --- | --- |
| Auth and evaluator access | Signup, login, profiles, per-user carts and the evaluator token request and response are implemented. REST tests cover distinct evaluator users and expired and revoked tokens. MCP bearer acceptance and order access isolation still need implementation and verification. |
| Commerce and checkout | Catalogue seed, filters, menus, cart edits, pricing, ETA and cart-time open checks are implemented. Address-specific ETA requires coordinates. A text-only address uses the city-average estimate. The order schema exists. Preview, confirmation, placement-time open checks, simulator, tracking and cancellation still need implementation. |
| MCP and Genie | `/mcp`, all eight MCP tools and a real-client demonstration are missing. Genie chat, multi-turn edits through MCP, clarification, approval and live cart UI are missing. |
| Guardrails | REST cart edits enforce stored diet, allergens and budget. The second approval above ₹2,000 and end-to-end handling of injected descriptions and turn-level budget constraints are pending. |
| Evals and engineering | Local tests and setup docs exist. The end-to-end intent runner and measured README results are missing. Public GitHub submission readiness and live deployment are unverified. README still needs an AI usage log and final evaluator access instructions. Architecture needs the shipped system diagram and documented trade-offs. |
