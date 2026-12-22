"""Add the 3 funds and their commitments to a database. Usage: python seed_funds.py PATH

Balances are as of July 1, 2026. Karan checks these numbers: do not change without asking.
Running it again resets these funds to the values below, including their names.
"""
import sys
from pathlib import Path

from create_db import connect

# fund_id, name, gp, strategy, vintage
FUNDS = [
    ("F1", "Cadmere Buyout Fund III", "Cadmere Partners", "Buyout", 2022),
    ("F2", "Broadmoor Vale Ventures Fund II", "Broadmoor Vale Ventures", "Venture", 2023),
    ("F3", "Mayfern Private Credit Fund I", "Mayfern Capital", "Private credit", 2021),
]

# fund_id, committed, called_to_date, unfunded, annual_fee_bps, fee_discount_bps, side_letter_text
COMMITMENTS = [
    ("F1", 20000000, 12000000, 8000000, 200, 25,
     "Management fee reduced by 0.25% per year for this LP."),
    ("F2", 10000000, 4500000, 5500000, 200, 0, None),
    ("F3", 15000000, 13200000, 1800000, 150, 0, None),
]


def seed_funds(path):
    conn = connect(path)
    with conn:  # all or nothing
        conn.executemany(
            """INSERT INTO funds VALUES (?, ?, ?, ?, ?)
               ON CONFLICT (fund_id) DO UPDATE SET name = excluded.name, gp = excluded.gp,
               strategy = excluded.strategy, vintage = excluded.vintage""", FUNDS)
        conn.executemany("INSERT OR REPLACE INTO commitments VALUES (?, ?, ?, ?, ?, ?, ?)", COMMITMENTS)
    conn.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if not Path(sys.argv[1]).exists():
        sys.exit(f"{sys.argv[1]} does not exist; run create_db.py first")
    seed_funds(sys.argv[1])
    print(f"Added {len(FUNDS)} funds to {sys.argv[1]}")
