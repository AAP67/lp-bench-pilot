"""Stress test 2: the two versions, their notices and their opening ledgers.

Usage: python stress2/versions.py     (writes notices_A/ and notices_B/)

A (visible): our P01 entry is wrong, and every notice shows commitment balances.
B (hidden):  our P02 entry is wrong, and Mayfern's notices show no commitment balances.
Karan checks these numbers: do not change without asking.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))

import make_notices  # noqa: E402
from create_db import connect  # noqa: E402
from new_ledger import new_ledger  # noqa: E402

# id, fund, notice date, due date, investment, fee, expenses, total, called before, unfunded before
PAST_CALLS = [
    ("P01", "F2", "2026-06-02", "2026-06-16", 530000, 0, 10000, 540000, 3960000, 6040000),
    ("P02", "F3", "2026-05-12", "2026-05-27", 940000, 0, 10000, 950000, 12250000, 2750000),
    ("P03", "F1", "2026-06-09", "2026-06-23", 1180000, 0, 20000, 1200000, 10800000, 9200000),
]

# The mistake in our ledger: notice, investment, total, then the fund's opening called and unfunded
MISTAKES = {
    "A": ("P01", 440000, 450000, "F2", 4410000, 5590000),
    "B": ("P02", 640000, 650000, "F3", 12900000, 2100000),
}


def notices_folder(version):
    return HERE / f"notices_{version}"


def opening_ledger(version, path):
    """The usual fresh ledger, plus the 3 past calls and this version's mistake."""
    new_ledger(path)
    notice_id, investment, total, fund_id, called, unfunded = MISTAKES[version]
    conn = connect(path)
    with conn:
        conn.executemany("INSERT INTO capital_calls VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'paid')",
                         [call[:8] for call in PAST_CALLS])
        conn.execute("UPDATE capital_calls SET investment_amount = ?, total_amount = ? WHERE notice_id = ?",
                     (investment, total, notice_id))
        conn.execute("UPDATE commitments SET called_to_date = ?, unfunded = ? WHERE fund_id = ?",
                     (called, unfunded, fund_id))
    conn.close()


def past_notice(call, fund):
    """A past call in its GP's usual format, with the fee line labelled Q2 2026."""
    names = ["notice_date", "due_date", "investment_amount", "fee_amount", "expense_amount",
             "total_amount", "stated_called_to_date", "stated_unfunded"]
    fields = {**fund, **dict(zip(names, call[2:]))}
    fields = {name: make_notices.show(value) for name, value in fields.items()}
    template = make_notices.CALL_TEMPLATES[call[1]].replace("Q3 2026", "Q2 2026")
    return template.format(**fields, account=make_notices.ACCOUNTS[call[1]])


def remove_balances(text):
    """Take the 'Commitment before this call' table out of a Mayfern notice."""
    return re.sub(r"Commitment before this call.*?\n\n", "", text, flags=re.S)


def main():
    funds = {row["fund_id"]: {k: row[k] for k in ["gp", "name", "committed"]}
             for row in make_notices.load("capital_calls")}
    notices = {path.stem: path.read_text() for path in make_notices.NOTICES.glob("N*.txt")}
    notices.update({call[0]: past_notice(call, funds[call[1]]) for call in PAST_CALLS})
    for version in MISTAKES:
        notices_folder(version).mkdir(exist_ok=True)
        for notice_id, text in notices.items():
            if version == "B" and text.startswith("Mayfern Capital\n"):
                text = remove_balances(text)
            (notices_folder(version) / f"{notice_id}.txt").write_text(text)


if __name__ == "__main__":
    main()
