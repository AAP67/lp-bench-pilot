"""Build a fresh agent ledger: empty tables plus the 3 funds at their July 1, 2026 balances.

Usage: python new_ledger.py PATH
"""
import sys

from create_db import create_db
from seed_funds import seed_funds


def new_ledger(path):
    create_db(path)  # stops if the file already exists
    seed_funds(path)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        new_ledger(sys.argv[1])
    except FileExistsError as e:
        sys.exit(str(e))
    print(f"Created {sys.argv[1]}")
