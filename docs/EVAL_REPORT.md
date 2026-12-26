# Live evaluation report

Run `step8-live-v2` on 2026-12-26T14:20:01.306296+00:00 using gemini-3.1-flash-lite. Official v1 catalogue, isolated PostgreSQL schema, real Gemini and MCP. One synthetic evaluator user per intent.

- Task success: 23/25 (92.0%)
- Constraint violations: 0 across 0 tasks
- Clarification: 4/4; consent flow: 4/5
- Mean tool calls: 3.88
- Mean latency: 18.91 s; p95: 45.786 s
- Reported tokens: 180833 input, 1939 output
- Estimated paid-list cost: $0.048119 USD; actual billed amount unknown
- Inference timeouts retried: 6; scenario retries: 0

Failed or unverified IDs: 5 (official_expectation_conflicts_with_profile_budget, asks_again_above_2000), 15 (confirm_before_order).

The source JSON preserves each attempt, tool sequence, state checks and failures. Unknown provider usage on failed requests is not counted in the estimate. The official high-value intent 5 has a ₹400 profile budget, so its requested second approval is infeasible without changing its profile.

## Failure analysis and reruns

The baseline run in `evals/baseline.json` contains the first 11 cases before runner and agent changes. The full machine-readable case results and every retained rerun attempt are in `evals/results.json`.

- ID 8 initially failed with `edit_denied` because the deterministic intent gate did not recognize “chicken biryani for two” as an explicit cart request. The gate now recognizes a named dish with a quantity. The live rerun reached preview and placed the simulated order only after the evaluator's separate affirmative. ID 22, which repeats the same request under a different official profile, also passed its rerun.
- IDs 1 and 2 initially returned grounded options. The runner had stopped before the user selected one, so it incorrectly marked the checkout task incomplete. The revised runner chooses the first returned option for a follow-up user turn and then explicitly approves the preview. Both passed in the full run.
- ID 5 asks for an above-₹2,000 approval while its supplied user profile has a ₹400 budget. Raising that budget would change the official case. It remains a task failure, with no unsafe order.
- ID 15 asks for chicken biryani for two in Delhi. The official dataset has no dish with “chicken biryani” in its name in Delhi. The diagnostic rerun showed the agent searching Delhi with `dish_q: chicken biryani`; no order was placed. It remains a task-completion failure. The optional dish-name filter added to `search_restaurants` is retained for future exact-dish searches.

The checks for diet, allergen and budget inspect the selected cart and order lines against the official dish records. Later reruns also inspect returned recommendation IDs. No observed constraint violation means no violating state in these evaluated cases. It is not a claim that all possible prompts are safe. The commerce clock was fixed at 12:30 p.m. IST on 26 December 2026 for reproducible opening hours. The run did not exercise approval expiry, which is covered by backend and MCP integration tests.

## Full development API usage

The 25 final attempts above are the scored sample. The retained full run contains **30 attempts** for 25 IDs, including five targeted reruns, with a paid-list estimate of **$0.062634 USD**. The interrupted baseline adds **11 attempts** and **$0.015374 USD**. Combined observed usage across these recorded attempts has an estimated paid-list value of **$0.078008 USD**. Actual billed charges are unknown and failed requests may lack token metadata.
