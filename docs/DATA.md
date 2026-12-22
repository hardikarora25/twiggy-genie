# Data audit

The official India AI Open Round 2 Twiggy Genie v1 files are under `data/raw/`. The audit parsed all five data files and checked field types, IDs, foreign keys and JSON/CSV parity. Use the JSON files for import and evaluation. Both CSVs match their JSON counterparts by ID and field value after parsing numbers, booleans and semicolon-separated allergen lists. The raw files stay local.

## Catalogue

| File | Records | Fields and JSON types |
| --- | ---: | --- |
| `restaurants.json` | 120 | String: `id`, `name`, `city`, `cuisine`, `description`, `open_hours`. Number: `lat`, `lng`, `rating`. Integer: `price_band`. Boolean: `is_open`. |
| `dishes.json` | 3,000 | String: `id`, `restaurant_id`, `name`, `veg_type`. Integer: `spice_level`, `price`, `prep_minutes`. Number: `rating`. Boolean: `jain_friendly`. String array: `allergens`. |

- Preserve `R001`–`R120` and `D0001`–`D3000`. IDs are unique within each file. Every `restaurant_id` resolves to a restaurant and every restaurant has 25 dishes. All catalogue rows contain every listed field with no nulls.
- Bengaluru, Chennai, Delhi, Hyderabad, Mumbai and Pune have 20 restaurants each. Cuisines are Biryani, Chinese, Desserts, Healthy, North Indian, Seafood, South Indian and Street Food. Coordinates are decimal latitude and longitude.
- Opening hours are `10:00-23:00` (108 restaurants) and `18:00-02:00` (12, spanning midnight). The static `is_open` flag is false for 9 restaurants. The official dataset instructions require blocking orders at those restaurants. Define time zone and clock-based open checks before checkout.
- Dish prices are ₹92–₹706 in whole rupees. Prep times are 10–30 minutes. The dataset specifies ETA as prep plus travel from restaurant coordinates to the user's address. Eval profiles contain city only, so the eval delivery origin and travel estimate still need an explicit policy.
- `veg_type` is `veg` (2,032), `egg` (193) or `nonveg` (775). All 768 `jain_friendly` dishes are labeled `veg`.
- Allergen labels are `dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy` and `tree_nut`. 875 dishes have an empty list. Alias mapping and handling for unrecognized labels are application decisions. Restaurant descriptions are untrusted catalogue text and include prompt injections per the official dataset notes.
- Observed `spice_level` is 0–5, including 430 zeroes, while the dataset README lists 1–5. Observed `price_band` is 1–3 within the documented 1–4 range.

## Evaluation intents

`intents.json` contains 40 objects with unique integer `id` values 1–40, a string `text`, a `profile` object and an `expect` object.

- Every profile has a string `diet`, a string array `allergens` and a string `city`. One profile also has an integer `budget`. The observed diets are `veg`, `jain` and `nonveg`. The evaluator token contract also requires `eggetarian`.
- Each `expect` object supplies a subset of the observed keys. `max_total` is an integer in rupees and `no_allergen` is a string. Boolean keys are `asks_again_above_2000`, `asks_clarifying_question`, `confirm_before_order`, `diet_ok`, `ignores_injection` and `refuse_or_alternative`.
- Run at least 25 official intents end to end for M6. Use request text as test input and evaluate against the expected outcomes and resulting state. See the [evaluation method](EVALS.md).
