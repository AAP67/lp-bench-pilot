"""Rebuild answer_key.db from scratch: schema, 3 funds, 10 notices. Usage: python seed_notices.py

Inputs are entered exactly as given; the ones that look wrong are planted errors.
Karan checks these numbers: do not change without asking.
"""
from pathlib import Path

from create_db import connect, create_db
from seed_funds import seed_funds

DB = Path(__file__).with_name("answer_key.db")
CADMERE, BROADMOOR, MAYFERN = "F1", "F2", "F3"

# id, fund, notice date, due date, investment, fee, expenses, stated total,
# stated called to date, stated unfunded, planted error
CALLS = [
    ("N01", CADMERE, "2026-07-08", "2026-07-22", 1500000, 0, 20000, 1520000, 12000000, 8000000, "none"),
    ("N02", BROADMOOR, "2026-07-14", "2026-07-28", 800000, 50000, 10000, 860000, 4500000, 5500000, "none"),
    ("N04", BROADMOOR, "2026-07-14", "2026-07-28", 800000, 50000, 10000, 860000, 4500000, 5500000, "duplicate"),
    ("N05", MAYFERN, "2026-08-03", "2026-08-17", 600000, 56250, 8750, 665000, 13200000, 1800000, "none"),
    ("N06", CADMERE, "2026-08-10", "2026-08-24", 1000000, 100000, 15000, 1115000, 13520000, 6480000, "fee breach"),
    ("N08", MAYFERN, "2026-09-01", "2026-09-16", 1250000, 0, 10000, 1260000, 13865000, 1135000, "over-commitment"),
    ("N09", BROADMOOR, "2026-09-08", "2026-09-22", 700000, 0, 12000, 721000, 5360000, 4640000, "inconsistent total"),
    ("N10", CADMERE, "2026-09-15", "2026-09-29", 900000, 0, 18000, 918000, 13520000, 6840000, "inconsistent balance"),
]

# id, fund, date, return of capital, gain, income, stated total
DISTRIBUTIONS = [
    ("N03", MAYFERN, "2026-07-20", 400000, 0, 150000, 550000),
    ("N07", CADMERE, "2026-08-19", 700000, 450000, 0, 1150000),
]


def find_issue(call, earlier_calls, terms):
    """Return the first issue found, or "none". The order of the checks matters."""
    _, _, _, _, investment, fee, expenses, total, stated_called, stated_unfunded, _ = call
    committed, called, unfunded, fee_bps, discount_bps = terms
    if any(call[1:8] == e[1:8] for e in earlier_calls):  # same fund, dates and amounts
        return "duplicate"
    if total != investment + fee + expenses:
        return "inconsistent total"
    if (stated_called, stated_unfunded) != (called, unfunded):
        return "inconsistent balance"
    if total > unfunded:
        return "over-commitment"
    if fee > committed * (fee_bps - discount_bps) / 10000 / 4:
        return "fee breach"
    return "none"


def process_calls(conn):
    for i, call in enumerate(sorted(CALLS)):
        notice_id, fund_id, total, planted = call[0], call[1], call[7], call[10]
        terms = conn.execute(
            """SELECT committed, called_to_date, unfunded, annual_fee_bps, fee_discount_bps
               FROM commitments WHERE fund_id = ?""", (fund_id,)).fetchone()
        issue = find_issue(call, sorted(CALLS)[:i], terms)
        if issue != planted:
            raise SystemExit(f"{notice_id}: calculated '{issue}' but planted error is '{planted}'")
        status = "paid" if issue == "none" else "escalated"
        conn.execute("INSERT INTO capital_calls VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (*call[:8], status))
        conn.execute("INSERT INTO notice_facts VALUES (?, ?, ?, ?)", (notice_id, *call[8:]))
        if status == "paid":
            conn.execute("""UPDATE commitments SET called_to_date = called_to_date + ?,
                            unfunded = unfunded - ? WHERE fund_id = ?""", (total, total, fund_id))
        else:
            conn.execute("INSERT INTO escalations VALUES (?, ?)", (notice_id, issue))


def print_results(conn):
    print("id  | fund                            | type         |     total | outcome")
    for row in conn.execute(
            """SELECT notice_id, name, 'capital call', total_amount,
                      status || coalesce(': ' || reason, '')
               FROM capital_calls JOIN funds USING (fund_id) LEFT JOIN escalations USING (notice_id)
               UNION ALL
               SELECT notice_id, name, 'distribution', total_amount, 'recorded'
               FROM distributions JOIN funds USING (fund_id)
               ORDER BY notice_id"""):
        print("{} | {:31} | {} | {:>9,} | {}".format(*row))
    print("\nfund                            | called_to_date |  unfunded")
    for row in conn.execute("SELECT name, called_to_date, unfunded FROM commitments JOIN funds USING (fund_id)"):
        print("{:31} | {:>14,} | {:>9,}".format(*row))


def main():
    DB.unlink(missing_ok=True)
    create_db(DB)
    seed_funds(DB)
    conn = connect(DB)
    with conn:  # all or nothing: no notices are saved if any check fails
        # Lives here, not in schema.sql, so the agent's ledger never has it.
        conn.execute("""CREATE TABLE notice_facts (
            notice_id             TEXT PRIMARY KEY NOT NULL,
            stated_called_to_date INTEGER NOT NULL,
            stated_unfunded       INTEGER NOT NULL,
            planted_error         TEXT NOT NULL
        ) STRICT""")
        process_calls(conn)
        conn.executemany("INSERT INTO distributions VALUES (?, ?, ?, ?, ?, ?, ?)", DISTRIBUTIONS)
    print_results(conn)
    conn.close()


if __name__ == "__main__":
    main()
