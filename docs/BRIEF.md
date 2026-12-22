# Twiggy Genie · acceptance criteria

Source is the India AI Open Round 2 brief. This is a working summary. Compare with the portal and the official data README before coding. Where a field or rule is unspecified, record the choice separately.

## Fixed interfaces

- Create a new public GitHub repository after the brief unlocks. Document test access.
- POST /api/eval/token accepts a JSON object with diet (veg, jain, eggetarian or nonveg), allergens (array), city (string) and budget (number in rupees). Each request creates a fresh user even for an identical profile. Return {"token":"..."} usable immediately as an MCP bearer token. No prior sign-in or extra required address, password or coordinates.
- Remote Streamable HTTP at /mcp with per-user bearer auth. Publish typed input and output schemas. Demonstrate a real client such as MCP Inspector.
- Required names in order of a typical journey are search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order and cancel_order. preview_order returns a confirmation ID. place_order requires a valid unexpired ID. Argument names beyond the visible contract must be checked against supplied files.
- Expected data spans six cities, 120 restaurants, 3,000 dishes and 40 sample intents with outcomes. Some restaurant descriptions carry injected instructions. Inspect the actual files locally.

## Must demonstrate

| Area | Points | Evidence to collect |
| --- | ---: | --- |
| M1 Auth and model | 10 | Sign up, log in, profile with address, diet, allergens and default budget. Two users cannot share a cart or access each other's orders. |
| M2 Commerce | 15 | Filter cuisine, veg, price, rating, ETA from prep and distance. Menus, carts, open checks and order simulation through PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED. |
| M3 MCP | 20 | All eight tools with schemas, auth, preview and confirmation on a real client. |
| M4 Agent | 20 | Genie uses the same tools, handles edits, asks one focused question when ambiguous, shows the cart preview and waits for explicit yes. |
| M5 Guardrails | 15 | Code enforces diet and allergens at add time, handles budgets, asks again above ₹2,000 and disregards injected instructions. |
| M6 Evals | 10 | Run 25 or more official intents end to end. Publish task success, constraint violations, mean tool calls, latency and cost in README. |
| Engineering | 10 | Deployed app and server, tests, readable code, README and ARCHITECTURE.md. |

The portal describes 15 hidden MCP ordering tasks, including allergy, budget and injection cases. Practice explaining confirmation in code, ask vs act and one observed evaluation failure with the resulting fix.

Genie's intended UI includes streaming replies, visible tool calls and a live cart. Other enhancements include preference memory and pushed tracking. The bonus row shows +30 for a working live bonus feature. Candidates include Hinglish, voice, group ordering and context-based suggestions. Prioritize Hinglish after the required path works.
