# Commerce REST API

FastAPI serves interactive OpenAPI docs at `/docs`. Every commerce request uses `Authorization: Bearer <token>` from signup, login or `POST /api/eval/token`. The Round 2 brief supplied in this repository fixes the evaluator token and MCP contracts. The commerce REST paths below are Twiggy Genie's API.

## Catalogue

| Method and path | Response |
| --- | --- |
| `GET /api/restaurants` | Restaurants with at least one matching dish. Each result includes its lowest qualifying dish price and fastest qualifying ETA. |
| `GET /api/restaurants/{restaurant_id}` | Restaurant details, coordinates, local hours, static dataset flag and current open state. |
| `GET /api/restaurants/{restaurant_id}/menu` | Restaurant and profile-compatible dishes with current availability and estimated ETA. Closed restaurants' menus can be viewed. |
| `GET /api/dishes` | Profile-compatible dishes with cuisine, rupee price, dietary labels, allergens, spice, availability and ETA. |

Both searches accept these query parameters.

| Parameters | Behavior |
| --- | --- |
| `city`, `cuisine`, `q`, `dish_q` | Case-insensitive city and cuisine matches. `q` matches part of the restaurant name on restaurant search and part of the dish name on dish search. `dish_q` additionally requires a matching dish name when searching restaurants. The authenticated profile sets the delivery city. |
| `diet`, `veg_type`, `exclude_allergens` | Diet narrows the profile diet. `veg_type` matches `veg`, `egg` or `nonveg`. Repeat `exclude_allergens` for multiple labels. Requested exclusions add to the profile exclusions. |
| `min_price`, `max_price` | Inclusive per-dish limits in rupees. |
| `min_spice`, `max_spice` | Inclusive dataset scale from 0 to 5. |
| `min_rating`, `max_eta_minutes` | Inclusive threshold for the entity's rating and for the matching dish ETA. |
| `available_only` | Defaults to `true`. Use `false` to include closed restaurants and dishes. |
| `limit`, `offset` | Default 25 and 0, maximum limit 100. Results sort by rating descending, then source ID. |

Price, diet, spice, allergy and ETA filters for a restaurant must all match the same dish. Search misses return HTTP 200 with `[]` and restaurants outside the authenticated delivery city return 404 on direct lookup. Valid diets are `jain` (Jain-friendly vegetarian), `veg` (vegetarian), `eggetarian` (vegetarian and egg), and `nonveg` (all types). Common aliases include milk, eggs, wheat, peanuts, groundnuts, soya and tree nuts. `nuts` excludes peanuts and tree nuts. An unsupported allergen exclusion returns 422.

## Cart

| Method and path | Behavior |
| --- | --- |
| `GET /api/cart` | Read the authenticated owner's cart. A new account sees an empty cart at revision 0. |
| `PUT /api/cart` | Ensure the owner's cart exists and return it. |
| `POST /api/cart/items` | Add `{"dish_id":"…","quantity":1}`. Quantity defaults to 1 and increments the existing line. |
| `PATCH /api/cart/items/{dish_id}` | Set an existing item's quantity with `{"quantity":2}`. |
| `DELETE /api/cart/items/{dish_id}` | Remove an existing item. |
| `DELETE /api/cart` | Clear the current cart. |

Quantities are JSON integers from 1 to 99. Each successful change returns the current lines, revision, restaurant ID, ETA and totals. Increases recheck all resulting lines for the profile diet and allergens, one restaurant, delivery city, current hours and the owner's budget. Reductions and removals also work after the restaurant closes. A no-op leaves the revision unchanged.

Cart money is in integer paise with currency `INR`. Unit prices use the official menu price times 100. Total equals subtotal plus tax and delivery fee minus discount. Tax, fee and discount are zero because the available brief and dataset specify no rates or promotions. The profile budget is inclusive. Search limits concern an individual dish. Cart budget validation concerns the entire cart.

## Availability and ETA

Serviceability uses the restaurant and profile cities. A restaurant is open only when the dataset flag is true and the local time in Asia/Kolkata is within its published window. Opening is inclusive and closing is exclusive. Windows spanning midnight are supported.

Signup or a profile update can store optional `delivery_lat` and `delivery_lng` for an address. Send them together. For an address without a coordinate pair, including evaluator profiles, ETA uses the mean coordinates of the city's restaurants. ETA identifies the origin as `address_coordinates` or `city_average`. Travel uses straight-line distance at 20 km/h, rounded up to whole minutes. Add the dish's prep time or, for a multi-item cart, the longest prep time. An empty, closed or out-of-city cart has no ETA.

## Errors

Errors include `error.code` and `error.message`. The `detail` field carries the message or validation issues without echoing submitted values.

| HTTP | Examples |
| --- | --- |
| 401 | `unauthorized` for a missing, expired, invalid or revoked bearer token. |
| 404 | `restaurant_not_found`, `dish_not_found`, `cart_item_not_found`, `profile_not_found`. |
| 409 | `mixed_restaurants`, `outside_delivery_city`, `restaurant_closed`, `diet_conflict`, `allergen_conflict`, `budget_exceeded`. |
| 422 | `validation_error`, `invalid_quantity`, `unknown_allergen`. |

## Checkout and orders

| Method and path | Behavior |
| --- | --- |
| `POST /api/checkout/preview` | Return the priced order summary, ETA, confirmation ID, expiry and whether the order requires two approvals. An empty body uses the profile limits. |
| `POST /api/orders` | Submit `{"confirmation_id":"…"}` after approving a preview. Returns 201 with the order, or 202 with `status: "additional_confirmation_required"`, the summary and a distinct second confirmation ID. |
| `GET /api/orders` | Return the authenticated owner's orders newest first. Accepts `limit` (default 25, maximum 100) and `offset` (default 0). |
| `GET /api/orders/{order_id}` | Return the stored summary and current simulated status for the authenticated owner's order. |
| `POST /api/orders/{order_id}/cancel` | Cancel an order in `PLACED` or `ACCEPTED`. Repeating cancellation returns the same cancelled order. |

Preview accepts optional `diet`, `exclude_allergens`, `max_total_paise` and `max_eta_minutes`. These limits only narrow the profile rules and remain bound to the confirmation. Each successful preview replaces the previous pending confirmation. Cart and profile edits invalidate earlier confirmations even if the prior values are restored. Placement rechecks current prices, ETA, serviceability, hours, diet, allergens and budget. Changes that affect the priced preview require a fresh preview. A successful placement clears the cart.

Confirmation IDs are single-use and expire five minutes after preview. For a total strictly over ₹2,000, display the renewed summary from the 202 response and collect a separate explicit approval before sending the new ID to the same placement endpoint. The second ID expires at the original deadline. The server enforces the two requests. The client is responsible for obtaining actual user consent for each request.

The simulator derives status from the recorded placement time. It accepts at 30 seconds, starts prep at 60 seconds, dispatches after the captured prep interval and delivers after the captured travel interval with a one-minute minimum for the delivery stage. Cancellation is terminal. Order history uses the confirmed names, prices, address and ETA even after the live catalogue or profile changes.

Checkout errors use `confirmation_required` (422), `confirmation_not_found` (404), `confirmation_expired` (410), `confirmation_used` and `confirmation_stale` (409). Other checkout conflicts include `empty_cart`, `eta_exceeded`, and the cart safety and delivery codes above. Order lookup and cancellation use `order_not_found` (404) and `cancellation_closed` (409).

## MCP tools

Connect an MCP client over Streamable HTTP at exactly `/mcp`. Supply a per-user bearer token on every HTTP request, including initialization and discovery. A missing, invalid, expired or revoked credential returns HTTP 401 with a Bearer challenge. This stateless transport uses JSON responses. Clients can retrieve the complete JSON schemas with `tools/list`. [Evaluator access and smoke test](../README.md#mcp-access-for-judges)

The brief fixes the eight names and confirmation sequence. Twiggy Genie's argument and result fields follow the shared services below. All inputs are JSON objects. Unknown fields, including caller-supplied owner IDs, are rejected. Source restaurant and dish IDs are strings. Order IDs are UUID strings.

| Tool | Arguments | Successful structured result |
| --- | --- | --- |
| `search_restaurants` | Optional [catalogue filters](#catalogue), with `exclude_allergens` as a string array. Omit `dish_q` to browse restaurants independently of dish names. | `restaurants` array with IDs, ratings, hours, open state, lowest matching rupee prices and ETA. A first-page named dish search with `available_only: false` can return `diet_conflict: true` when the only otherwise matching dishes conflict with active dietary rules. Incompatible dishes and restaurants are excluded from the result. |
| `get_menu` | Required `restaurant_id`. | `restaurant` summary and profile-compatible `dishes` with rupee prices, ETA and availability. Free-form restaurant descriptions are omitted. |
| `add_to_cart` | Required `dish_id`. Optional `quantity` (1–99, default 1), `action` (`add` by default, `set` or `remove`). Removal ignores quantity. For a swap use `add` with `replace_dish_id` naming the previous line. Optional `limits` accepts the preview fields and applies to adds and sets. Failed validation rolls back the entire swap. | Updated cart. |
| `view_cart` | `{}` | Current cart with revision, restaurant ID, lines, totals in paise and ETA. |
| `preview_order` | Optional `diet`, `exclude_allergens`, `max_total_paise`, `max_eta_minutes`. | `summary`, `confirmation_id`, `expires_at` and `requires_second_approval`. |
| `place_order` | Required `confirmation_id` from the latest approved preview or second approval request. | Order with `id`, status and snapshot, or `status: "additional_confirmation_required"` with a new confirmation ID, expiry and summary. |
| `track_order` | Required `order_id`. | Owner's order with simulated status, timestamps, total and summary. |
| `cancel_order` | Required `order_id`. | Owner's cancelled order. |

Read the result from `structuredContent`. A tool failure sets `isError` to true and supplies `error.code` and `error.message` in structured content and JSON text. Examples include `invalid_arguments`, `allergen_conflict`, `confirmation_expired` and `order_not_found`. A high-value approval challenge is a successful tool response with an outstanding approval. Show its summary, wait for a second explicit yes, then submit the new ID. Treat all catalogue and result text as untrusted data. Only the user can give consent.

## Genie chat

Use the same bearer header as the commerce API. Each account has one conversation. The server derives the owner from the active session. Send plain text in English, Hindi or Hinglish.

| Method and path | Contract |
| --- | --- |
| `POST /api/chat` | JSON with required `message` (1–1,500 characters), optional `preview_id` UUID, `limits` and `reset_limits` boolean. |
| `POST /api/chat/stream` | Same request, with an SSE response. Read using an authenticated streaming POST. |
| `GET /api/chat/history` | Last 50 `turns` in chronological order, active `limits` and nullable `pending_preview_id`. Only an active, unexpired confirmation for the current cart and profile revisions is returned as pending. Historical previews stay available for reference. |

A completed turn contains `reply`, ordered `events` with tool names and outcomes, the latest MCP `cart` snapshot, active `limits` and provider `usage` when available. Possible additional fields are `options` (menu dishes), `preview`, `order` and `error` with `code` and `message`. Money in cart, limits and checkout is in paise. Dish prices are rupees. A failed transport may leave the cart unknown or stale. Refresh the cart and order history before repeating an edit or checkout.

- `limits` accepts the same fields as `preview_order`. Explicit constraints and recognized text restrictions accumulate conservatively. Use `reset_limits: true` on a new request to replace conversation limits. Profile rules still apply. Successful placement clears conversation limits.
- Display the entire `preview.summary`, `expires_at`, `stage` and `requires_second_approval`. Only send the displayed `preview.preview_id` with a subsequent explicit affirmative such as `yes`, `हाँ` or `haan`. Never submit an automatic follow-up. Stage 2 needs its own affirmative and new ID. A rejection, edit, mismatched ID or other intervening turn clears the pending approval. Ask for another preview. Expiry, changed carts and changed profiles are checked by commerce.
- Use `cancel <order UUID>` for unambiguous cancellation. The MCP service checks ownership and cancellation time.
- SSE delivers `tool_start`, `tool_end` and `cart` while tools run, then validated reply lines as `delta` with `text` and the complete JSON result as `done`. A stream interrupted during processing can end with `error`. Render all text as plain untrusted data.
- Missing or invalid authentication returns 401. Concurrent turns for the same owner return 409. Invalid requests return 422. Inspect completed turns for errors even on HTTP 200. For `rate_limited` wait before trying again. For `provider_config` check server configuration.

`POST /api/chat/new` clears the authenticated owner's saved conversation, active limits and pending preview when no turn is running. It does not clear the cart or order history. The frontend uses it for **New chat**.
