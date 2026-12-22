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

No results recorded yet.
