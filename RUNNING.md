# Running the stress tests and scoring

Install the requirements and set your API key first, as described in the [README](README.md#how-to-run-it).

## Stress tests

Give the version, A or B, then a run name ending in the version and a number.

```bash
python stress2/run_stress.py A opus_A_04
python stress2/grade_stress.py
python stress2b/run_stress2b.py B opus_B_04
python stress2b/grade_stress2b.py
```

Add `--model claude-haiku-5-5`, for example, to change the model.

## Overwritten files

Use new run names: the run scripts stop if a run already exists. Scoring does overwrite some files:

- Grading several baseline runs at once replaces `results/all_runs.csv`, including its hand-added reason scores.
- The stress test scoring scripts rewrite `summary.csv` and every run's `notices.csv`.

## Escalation reasons

The baseline grader doesn't score reasons. It lists them in `reasons_to_review.csv` for a person to mark.
