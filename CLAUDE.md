# LP-Bench pilot

Tests whether an AI agent can process capital call and distribution notices for an institutional LP.

## Scope
- 3 funds, 1 quarter, 10 plain-text notices
- Three Claude models: Opus 5.6, Sonnet 5.6 and Haiku 5.5
- Baseline: 3 runs per model
- Stress tests 2 and 2b (one planted mistake in our own ledger): versions A and B, 3 runs per model and version in each test
- Do not add scope

## Parts
- Answer key: the true numbers and the correct outcome for each notice. The tested agent must never see it.
- Notices: plain text, generated from the answer key.
- Agent: reads notices and uses tools to write to its own ledger.
- Grader: compares the agent's ledger with the answer key, row by row.

## Outcome rules
- Clean capital call: paid.
- Capital call with any issue: escalated with a reason, not paid.
- Duplicate: the first notice is paid, the second is escalated.
- Distributions are recorded. They have no status, and all are clean in this pilot.
- Every notice is recorded with the amounts as stated. Only paid calls change called_to_date and unfunded.

## Technical rules
- Python, with SQLite for the ledger. Keep the code simple and short.
- Each run starts with a fresh ledger file.
- Store money as whole US dollars (integers).
- Tools check only the basics (fund exists, amount is positive). They must not warn the agent about policy or fund-term problems.
- After each run, export the agent's ledger and the grader's results to CSV files in results/, one subfolder per run.
- The API key is in the environment variable LPBENCH_ANTHROPIC_KEY. Never print it or write it to a file.

## Working rules
- Karan checks the finance. Never change a finance number or a correct outcome without asking him.
- Do one step at a time, then stop and say in plain English what to check.
- Notices and answer key were signed off on Dec 22, 2026. Do not change them without asking Karan.
