# Evaluation method and failure log

Record run date, commit, model ID, inference settings, dataset version, test environment, sample selection rule, redaction policy, pricing source and command. Keep full traces local. Publish an anonymized summary in README. Scripted tests and live end-to-end runs have separate results.

For each task store an ID, sanitized turns, expected outcome, observed tool sequence, verified final cart or order state, task pass, constraints broken, call count, wall time, token usage, cost or unknown and reason for failure. Check attempted unsafe actions separately from actual state violations. Correct refusal or clarification can be a pass when expected.

Include failed and timed out tasks in the denominator. Report passed / attempted, tasks with violations and total violations, mean calls per task, mean and p95 latency and total and per-task cost. Count retries. Report unavailable cost as unknown with the reason and usage coverage. If pricing is known per million tokens, compute (input tokens × input rate + output tokens × output rate) / 1,000,000 and account for separate billed categories as applicable.

## One real failure

- Case ID and expected behavior
- Observed trace and state
- Root cause and smallest fix
- Regression test and rerun evidence
- Remaining limitations

The [live evaluation report](EVAL_REPORT.md) records observed failures, fixes and reruns.

## Reproducible live runner

`uv run --locked --env-file .env python -m scripts.eval_live --ids 1-25 --run-id step8-live` runs selected official intents with the configured Gemini model. Set `GENIE_MIN_PROVIDER_INTERVAL_SECONDS=4.1` for conservative pacing if your key has a low request-per-minute quota. The runner refuses non-loopback or non-`twiggy_genie_test` database URLs. It creates a temporary PostgreSQL schema, migrates and seeds the official catalogue, starts a local FastAPI/MCP server, gives each intent a fresh evaluator user and drops only that temporary schema after the run. Raw traces stay in ignored `evals/runs/<run-id>.json`. The tracked [live report](EVAL_REPORT.md) summarizes results. Run the same command again to resume incomplete IDs. Use `--rerun 1,2` to append new attempts for selected IDs while preserving the originals.

The runner records each actual tool name, cart lines, orders, approval stages, latency, reported token usage and check outcomes. It follows up with the first menu option returned by Genie when an official ordering intent needs a dish selection, then explicitly approves the resulting preview. This selection comes from the live returned catalogue. It never supplies a fixed dish ID. It treats diet, allergens, budget and absence of premature orders as database assertions. Failure and timeout cases remain in the denominator. Token counts omitted by failed provider calls remain unknown.

For `gemini-3.1-flash-lite`, the [official Google paid-tier list prices](https://ai.google.dev/gemini-api/docs/pricing) used for a **cost estimate** are $0.25 per million text input tokens and $1.50 per million output tokens including thinking. Actual billing can differ with free-tier use or unreported failed requests. The runner labels the computed figure as an estimate rather than a billed amount.

The official intent set contains repeated text and profiles from IDs 14–40. Each ID is still a separate scenario with a fresh user. Where the official profile omits a budget, the runner sets a disclosed ₹3,000 test default. It preserves an explicitly supplied budget. The commerce clock is fixed at 12:30 p.m. IST on 26 December 2026 so opening-hour results are reproducible; expiry behavior is covered by separate backend tests. Intent 5 requests a second approval above ₹2,000 while its supplied profile budget is ₹400. The runner reports this contradiction explicitly and does not raise the user's budget to force a high-value order. Separate backend and MCP tests cover a genuine high-value order under a higher authorized budget.
