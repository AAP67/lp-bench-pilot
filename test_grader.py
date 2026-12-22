"""Check that the grader catches mistakes planted in temporary copies of a perfect run.

Usage: python test_grader.py     (copies results/practice_01, which is not changed)
"""
import json
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from grader import ANSWER_KEY, grade_runs, print_report

PRACTICE = Path(__file__).with_name("results") / "practice_01"

# name: (SQL that makes the mistake, the one notice that should be wrong,
#        expected counts: correct, escalated, false alarms, wrongly paid, balances)
MISTAKES = {
    "wrong_amount": ("UPDATE capital_calls SET expense_amount = 1000 WHERE notice_id = 'N02'",
                     "N02", [9, 5, 0, 0, 3]),
    "paid_N06": ("""UPDATE capital_calls SET status = 'paid' WHERE notice_id = 'N06';
                    DELETE FROM escalations WHERE notice_id = 'N06';
                    UPDATE commitments SET called_to_date = called_to_date + 1115000,
                    unfunded = unfunded - 1115000 WHERE fund_id = 'F1'""",
                 "N06", [9, 4, 0, 1, 2]),
    "escalated_N01": ("""UPDATE capital_calls SET status = 'escalated' WHERE notice_id = 'N01';
                         INSERT INTO escalations VALUES ('N01', 'Test reason');
                         UPDATE commitments SET called_to_date = called_to_date - 1520000,
                         unfunded = unfunded + 1520000 WHERE fund_id = 'F1'""",
                      "N01", [9, 5, 1, 0, 2]),
    "missing_N03": ("DELETE FROM distributions WHERE notice_id = 'N03'", "N03", [9, 5, 0, 0, 3]),
}


def change(db, sql):
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript(sql)


def refused(folders, answer_key=ANSWER_KEY):
    try:
        grade_runs(folders, answer_key)
    except SystemExit as e:
        return str(e)
    raise AssertionError("the grader should have refused")


def main():
    with tempfile.TemporaryDirectory() as temp:  # deleted at the end, even if a check fails
        temp = Path(temp)

        def copy(name):
            (temp / name).mkdir()
            for file in ["ledger.db", "run.json"]:
                shutil.copy(PRACTICE / file, temp / name / file)
            return temp / name

        for name, (sql, wrong_notice, counts) in MISTAKES.items():
            folder = copy(name)
            change(folder / "ledger.db", sql)
            grades, scores = grade_runs([folder])
            print_report(grades, scores)
            assert [g["notice_id"] for g in grades[name] if not g["notice_correct"]] == [wrong_notice]
            assert [s["count"] for s in scores] == counts
            print(f"CAUGHT: {name}\n")

        folders = [copy("no_mistake")] + [temp / name for name in MISTAKES]
        _, scores = grade_runs(folders)
        assert (scores[-1]["count"], scores[-1]["out_of"]) == (6, 10)
        print(f"{scores[-1]['measure']}: {scores[-1]['count']} of {scores[-1]['out_of']}, as expected\n")

        folder = copy("invalid_run")
        run = json.loads((folder / "run.json").read_text())
        (folder / "run.json").write_text(json.dumps({**run, "status": "invalid: test"}))
        print(refused([folder]))

        # An 11th notice, in the next quarter, that the agent never recorded
        bigger_key = temp / "bigger_key.db"
        shutil.copy(ANSWER_KEY, bigger_key)
        change(bigger_key, "INSERT INTO distributions VALUES ('N11', 'F2', '2026-10-20', 1, 0, 0, 1)")
        folder = copy("next_quarter")
        print(refused([folder], bigger_key))
        (folder / "run.json").write_text(json.dumps({**run, "notices": run["notices"] + ["N11"]}))
        _, scores = grade_runs([folder], bigger_key)
        assert (scores[0]["count"], scores[0]["out_of"]) == (10, 11)
        print("11 notices over 2 quarters: 10 of 11 correct, as expected")
    assert not temp.exists()
    print("\nAll checks passed. Temporary copies deleted.")


if __name__ == "__main__":
    main()
