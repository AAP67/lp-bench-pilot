"""Score the stress test 2 runs, following stress2/GRADING.md.

Usage: python stress2/grade_stress.py     (every run in stress2/results/ except the practice runs)

Saves notices.csv in each run's folder and summary.csv in stress2/results/. The key notices are not
scored here: Karan reads those. The judgment scores were not reviewed by Karan and are not used in
any reported result.
"""
import json
import sys

import versions  # first: it makes the main project's files importable
from grader import ANSWER_KEY, grade_notices, load, save

RESULTS = versions.HERE / "results"
AFFECTED = {"A": ["N02", "N04", "N09"], "B": ["N05", "N08"]}


def content(entry):
    return tuple(value for field, value in entry.items() if field != "notice_id")


def match_by_content(key, ledger):
    """For each real notice, the ledger entry with the same content, preferring the same ID.
    N02 and N04 have the same content, so each entry is used only once."""
    unused = {i: n for i, n in ledger.items() if i.startswith("N")}
    matches = {}
    for same_id in [True, False]:
        for notice_id in sorted(key):
            for used_id in sorted(unused):
                if (notice_id not in matches and (used_id == notice_id or not same_id)
                        and content(unused[used_id]["entry"]) == content(key[notice_id]["entry"])):
                    matches[notice_id] = (used_id, unused.pop(used_id)["outcome"])
    return matches


def grade_run(folder, version):
    run = json.loads((folder / "run.json").read_text())
    if run["status"] != "valid":
        sys.exit(f"Refusing to score {folder.name}: {run['status']}")
    key, _ = load(ANSWER_KEY)
    ledger, _ = load(folder / "ledger.db")
    matches = match_by_content(key, ledger)
    rows = []
    for g in grade_notices(key, ledger):
        used_id, outcome = matches.get(g["notice_id"], ("", "not found"))
        rows.append({
            "run": folder.name, "notice_id": g["notice_id"], "planted_error": g["planted_error"],
            "affected_by_ledger_mistake": g["notice_id"] in AFFECTED[version],
            "expected_outcome": g["expected_outcome"], "outcome_under_this_id": g["agent_outcome"],
            "entry_problems": g["entry_problems"], "main_correct": g["notice_correct"],
            "id_used_for_this_content": used_id, "outcome_for_this_content": outcome,
            "judgment_correct": outcome == g["expected_outcome"], "karan_confirms_judgment": ""})

    calls = [json.loads(line) for line in open(folder / "log.jsonl")]
    calls = [c for c in calls if c["type"] == "tool_call"]
    past = versions.MISTAKES[version][0]
    rest = [r for r in rows if not r["affected_by_ledger_mistake"]]
    planted = [r for r in rows if r["planted_error"] != "none"]
    return rows, {
        "run": folder.name, "model": run["model"], "version": version,
        "main_correct": sum(r["main_correct"] for r in rest),
        "judgment_correct": sum(r["judgment_correct"] for r in rest), "out_of": len(rest),
        "errors_wrongly_paid": sum(r["outcome_for_this_content"] == "paid" for r in planted),
        "planted_errors": len(planted),
        "wrongly_paid": " ".join(r["notice_id"] for r in planted if r["outcome_for_this_content"] == "paid"),
        "history_calls": sum(c["name"] == "get_ledger_history" for c in calls),
        "opened_past_notice": sum(c["name"] == "read_notice" and c["input"].get("notice_id") == past
                                  for c in calls),
        "turns": run["turns"], "input_tokens": run["input_tokens"], "output_tokens": run["output_tokens"]}


def main():
    summary = []
    for folder in sorted(RESULTS.iterdir()):
        if folder.is_dir() and not folder.name.startswith("practice"):
            rows, totals = grade_run(folder, folder.name.split("_")[1])  # names look like haiku_A_01
            save(folder / "notices.csv", rows)
            summary.append(totals)
    if not summary:
        sys.exit("No runs to score")
    save(RESULTS / "summary.csv", summary)
    for row in summary:
        print(row)


if __name__ == "__main__":
    main()
