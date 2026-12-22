"""Build an empty ledger database. Usage: python create_db.py PATH"""
import sqlite3
import sys
from pathlib import Path

SCHEMA = Path(__file__).with_name("schema.sql")


def connect(path):
    """Open a ledger. SQLite only enforces fund_id links if asked on each connection."""
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_db(path):
    if Path(path).exists():
        raise FileExistsError(f"{path} already exists; not overwriting it")
    conn = connect(path)
    conn.executescript(SCHEMA.read_text())
    conn.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        create_db(sys.argv[1])
    except FileExistsError as e:
        sys.exit(str(e))
    print(f"Created {sys.argv[1]}")
