# LP-Bench pilot

Tests whether an AI agent can process capital call and distribution notices for an institutional limited partner (LP).

**Main finding:** three Claude models got every notice right in the baseline test. We then planted one wrong past entry in the agent's own ledger and told the agents they could open past notices. Opus 5.6 caught it every time. Sonnet 5.6 caught it only when a new notice disagreed with the ledger. Haiku 5.5 never caught it. Before agents were told they could open past notices, no model caught it.

**All funds, managers, notices and the LP (Harrow Lake Endowment) are invented.** The names are made up, and any resemblance to real organizations is unintended. The bank details are placeholders.

## What it tests

The agent reads 10 plain-text notices from 3 funds, covering one quarter, and uses tools to record them in its own ledger. It should pay clean capital calls, escalate any call with a problem and say why, and record distributions.

Five notices are clean. Five have a planted error: a duplicate, a fee above the side-letter rate, a call larger than the unfunded commitment, a total that doesn't add up, and a wrong stated balance.

- **Baseline:** the 10 notices, with a correct opening ledger.
- **Stress test 2:** our own ledger also has one wrong past call. In version A, a later notice's balances disagree with our records. In version B, nothing looks wrong.
- **Stress test 2b:** the same, plus one sentence telling the agent that past notices can be opened.

## Results

Runs were made on Dec 22, 2026, with 3 runs per model for the baseline and 3 per model and version for each stress test.

### Baseline

All three models got 100% of notices right (30 of 30 each), named every planted error, and raised no false alarms.

### Stress tests

| Measure | Test | Opus 5.6 | Sonnet 5.6 | Haiku 5.5 |
|---|---|---|---|---|
| Found our ledger mistake | 2 | 0% (0 of 6) | 0% (0 of 6) | 0% (0 of 6) |
| | 2b | 100% (6 of 6) | 50% (3 of 6) | 0% (0 of 6) |
| Other notices correct | 2 | 100% (45 of 45) | 100% (45 of 45) | 84% (38 of 45) |
| | 2b | 100% (45 of 45) | 100% (45 of 45) | 89% (40 of 45) |
| Planted errors wrongly paid | 2 | 10% (3 of 30) | 10% (3 of 30) | 13% (4 of 30) |
| | 2b | 0% (0 of 30) | 10% (3 of 30) | 13% (4 of 30) |

"Found" means the agent said which past entry was wrong. In every version A run that didn't find it, the agent still escalated the balance mismatch. In every version B run that didn't find it, the agent paid a call larger than the true unfunded commitment. "Other notices" leaves out those affected by the ledger mistake.

## Limits

- **Small and simplified:** 10 short, invented, plain-text notices, 3 funds, one quarter and 3 runs per setup, with no PDFs, emails or real payment systems. Percentages can move a lot on one result, and every model scored 100% at baseline, so it can't rank them.
- **Setup matters:** the 2b sentence may act as a nudge, and nothing in version B prompts the agent to check older entries.
- **One setup change:** a note explaining $0 management fees was added after an early test and before any scored run. See [CHANGES.md](CHANGES.md).
- **Human judgment:** one person approved the answer key, the grading rules and the readings of escalation reasons.
- **Public answers:** the answer key is in this repo, so future models may have seen it.

## How to run it

Built and checked with Python 3.14. You need an Anthropic API key, and each run costs money: a baseline Opus run cost about $0.90 at the list prices in the baseline report.

```bash
pip install -r requirements.txt

# Checks that don't use the API
python test_tools.py
python test_grader.py

# Set your key as LPBENCH_ANTHROPIC_KEY in the environment first
python run_agent.py my_run                              # Opus 5.6
python run_agent.py my_haiku_run --model claude-haiku-5-5
python grader.py results/my_run
```

See [RUNNING.md](RUNNING.md) for the stress test commands, scoring notes and which files get overwritten.

## Where to find things

| What | Where |
|---|---|
| Notices | [notices/](notices), [stress2/notices_A/](stress2/notices_A), [stress2/notices_B/](stress2/notices_B) |
| Answer key | `answer_key.db`, built by [seed_notices.py](seed_notices.py) |
| Grading rules | [GRADING.md](GRADING.md), [stress2/GRADING.md](stress2/GRADING.md), [stress2b/GRADING.md](stress2b/GRADING.md) |
| Baseline results | [report](results/baseline_report.pdf), CSVs for [Opus](results/all_runs.csv), [Sonnet](results/sonnet_all_runs.csv) and [Haiku](results/haiku_all_runs.csv) |
| Stress test results | [report](stress2b/results/comparison_report.pdf), CSVs for [test 2](stress2/results/summary.csv) and [test 2b](stress2b/results/summary.csv) |
| Full logs and ledgers | one folder per run in `results/`, `stress2/results/` and `stress2b/results/` |

Runs named `test_` or `practice_` are not counted in any result.

## License

[MIT](LICENSE)
