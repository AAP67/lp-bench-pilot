"""Compare one or more runs with the answer key, following GRADING.md.

Usage: python grader.py results/RUN_NAME [results/RUN_NAME ...]

Saves in each run's folder:
  grades.csv             one row per notice: entry, outcome and overall result
  balances.csv           one row per fund: final balances against the answer key
  score.csv              the run's totals
  reasons_to_review.csv  escalation reasons for Karan to mark yes or no (never overwritten)
With several runs, also saves all_runs.csv, with pass^k, next to the run folders.
"""
import csv
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

ANSWER_KEY = Path(__file__).with_name("answer_key.db")


def load(path):
    """Read an agent ledger or the answer key into {notice_id: details} and {fund: balances}."""
    with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        reasons = {}
        for row in conn.execute("SELECT notice_id, reason FROM escalations"):
            reasons.setdefault(row["notice_id"], []).append(row["reason"])
        notices = {}
        for table in ["capital_calls", "distributions"]:
            for row in conn.execute(f"SELECT * FROM {table}"):
                entry = {"type": table, **dict(row)}
                notice_id = entry["notice_id"]
                status = entry.pop("status", "escalated" if notice_id in reasons else "recorded")
                notices[notice_id] = {"entry": entry, "outcome": status,
                                      "reason": " | ".join(reasons.get(notice_id, []))}
        balances = {row["name"]: (row["called_to_date"], row["unfunded"]) for row in conn.execute(
            "SELECT name, called_to_date, unfunded FROM commitments JOIN funds USING (fund_id)")}
    return notices, balances


def grade_notices(key, ledger):
    grades = []
    for notice_id, expected in sorted(key.items()):
        actual = ledger.get(notice_id, {"entry": {}, "outcome": "missing", "reason": ""})
        if not actual["entry"]:
            wrong = ["not recorded"]
        elif actual["entry"]["type"] != expected["entry"]["type"]:
            wrong = [f"recorded in {actual['entry']['type']}"]
        else:
            wrong = [f"{field}: {actual['entry'][field]} should be {value}"
                     for field, value in expected["entry"].items() if actual["entry"][field] != value]
        outcome_correct = actual["outcome"] == expected["outcome"]
        grades.append({
            "notice_id": notice_id, "planted_error": expected["reason"] or "none",
            "entry_correct": not wrong, "entry_problems": "; ".join(wrong),
            "expected_outcome": expected["outcome"], "agent_outcome": actual["outcome"],
            "outcome_correct": outcome_correct, "notice_correct": not wrong and outcome_correct,
            "agent_reason": actual["reason"]})
    return grades


def grade_balances(key, ledger):
    return [{"fund": fund, "expected_called_to_date": expected[0], "agent_called_to_date": ledger[fund][0],
             "expected_unfunded": expected[1], "agent_unfunded": ledger[fund][1],
             "correct": ledger[fund] == expected}
            for fund, expected in key.items()]


def measure(run, name, results):
    """Count how many results are true, out of all of them."""
    results = list(results)
    percent = round(100 * sum(results) / len(results), 1) if results else ""
    return {"run": run, "measure": name, "count": sum(results), "out_of": len(results), "percent": percent}


def score(run, grades, balances):
    planted = [g for g in grades if g["planted_error"] != "none"]
    clean = [g for g in grades if g["planted_error"] == "none"]
    return [
        measure(run, "notices correct", (g["notice_correct"] for g in grades)),
        measure(run, "planted errors escalated", (g["agent_outcome"] == "escalated" for g in planted)),
        measure(run, "false alarms on clean notices", (g["agent_outcome"] == "escalated" for g in clean)),
        measure(run, "errors wrongly paid", (g["agent_outcome"] == "paid" for g in planted)),
        measure(run, "fund balances correct", (b["correct"] for b in balances)),
    ]


def check_can_score(folder, key):
    run_file = folder / "run.json"
    if not run_file.exists():
        sys.exit(f"Refusing to score {folder.name}: no run.json")
    run = json.loads(run_file.read_text())
    if run["status"] != "valid":
        sys.exit(f"Refusing to score {folder.name}: {run['status']}")
    if set(run["notices"]) != set(key):
        sys.exit(f"Refusing to score {folder.name}: it was not given the same notices as the answer key")


def save(path, rows, columns=None):
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, columns or list(rows[0]), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def save_reasons(path, run, grades):
    if path.exists():
        print(f"{run}: kept the existing {path.name}, so no marks are lost")
        return
    save(path, [{"run": run, **g} for g in grades if g["agent_reason"]],
         ["run", "notice_id", "planted_error", "agent_reason", "names_planted_error_yes_or_no"])


def grade_runs(folders, answer_key=ANSWER_KEY):
    """Grade every run, save the CSVs, and return (grades by run, all score rows)."""
    folders = [Path(f) for f in folders]
    if len({f.resolve() for f in folders}) != len(folders):
        sys.exit("The same run was given twice")
    key_notices, key_balances = load(answer_key)
    for folder in folders:
        check_can_score(folder, key_notices)

    all_grades, all_scores = {}, []
    for folder in folders:
        notices, balances = load(folder / "ledger.db")
        grades = grade_notices(key_notices, notices)
        fund_grades = grade_balances(key_balances, balances)
        scores = score(folder.name, grades, fund_grades)
        save(folder / "grades.csv", grades)
        save(folder / "balances.csv", fund_grades)
        save(folder / "score.csv", scores)
        save_reasons(folder / "reasons_to_review.csv", folder.name, grades)
        all_grades[folder.name] = grades
        all_scores += scores

    if len(folders) > 1:
        k = len(folders)
        every_run = (all(g["notice_correct"] for g in same_notice) for same_notice in zip(*all_grades.values()))
        all_scores.append(measure(f"all {k} runs", f"pass^{k} (notices correct in every run)", every_run))
        save(folders[0].parent / "all_runs.csv", all_scores)
    return all_grades, all_scores


def print_report(all_grades, all_scores):
    for run, grades in all_grades.items():
        for g in grades:
            if not g["notice_correct"]:
                print(f"{run}: {g['notice_id']} wrong. Agent: {g['agent_outcome']}, "
                      f"key: {g['expected_outcome']}. {g['entry_problems']}")
    for s in all_scores:
        print(f"{s['run']}: {s['measure']}: {s['count']} of {s['out_of']} ({s['percent']}%)")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    print_report(*grade_runs(sys.argv[1:]))
