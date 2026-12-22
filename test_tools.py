"""Short test of the tools on a temporary ledger. Usage: python test_tools.py

Amounts here are made up for the test, except where they match a notice.
"""
import tempfile
from pathlib import Path

import tools
from new_ledger import new_ledger

CADMERE = "Cadmere Buyout Fund III"
BROADMOOR = "Broadmoor Vale Ventures Fund II"
MAYFERN = "Mayfern Private Credit Fund I"


def main():
    with tempfile.TemporaryDirectory() as folder:  # deleted at the end, even if a check fails
        ledger = Path(folder) / "ledger.db"
        new_ledger(ledger)

        def balances(fund):
            c = tools.get_commitment(ledger, fund)
            return c["called_to_date"], c["unfunded"]

        def show(title, *lines):
            print(title, *lines, sep="\n   ")

        def text(b):
            return f"called to date ${b[0]:,}, unfunded ${b[1]:,}"

        before = balances(CADMERE)
        a = tools.record_call(ledger, "N01", CADMERE, "2026-07-08", "2026-07-22", 1500000, 0, 20000, 1520000)
        b = tools.pay_call(ledger, "N01")
        after = balances(CADMERE)
        assert (a, b) == ("Capital call N01 recorded as pending.", "Capital call N01 paid.")
        assert after == (before[0] + 1520000, before[1] - 1520000)
        show("1. Normal call of $1,520,000:", a, b, f"Before: {text(before)}", f"After:  {text(after)}")

        before = balances(MAYFERN)
        a = tools.record_call(ledger, "N08", MAYFERN, "2026-09-01", "2026-09-16", 2000000, 0, 0, 2000000)
        b = tools.pay_call(ledger, "N08")
        after = balances(MAYFERN)
        assert (a, b) == ("Capital call N08 recorded as pending.", "Capital call N08 paid.")
        assert after == (before[0] + 2000000, before[1] - 2000000) and after[1] < 0
        show("2. Call of $2,000,000, larger than unfunded:", a, b, f"Before: {text(before)}",
             f"After:  {text(after)}")

        a = tools.record_call(ledger, "N09", BROADMOOR, "2026-09-08", "2026-09-22", 700000, 0, 12000, 721000)
        assert a == "Capital call N09 recorded as pending."
        show("3. Parts add to $712,000 but the total says $721,000:", a)

        before = balances(CADMERE)
        tools.record_call(ledger, "N06", CADMERE, "2026-08-10", "2026-08-24", 1000000, 100000, 15000, 1115000)
        a = tools.escalate(ledger, "N06", "Test reason")
        after = balances(CADMERE)
        assert a == "Notice N06 escalated." and before == after
        show("4. Escalated call:", a, f"Before: {text(before)}", f"After:  {text(after)}")

        a = tools.record_call(ledger, "N02", "Made-Up Fund", "2026-07-14", "2026-07-28", 1, 0, 0, 1)
        assert a == "Error: fund 'Made-Up Fund' does not exist"
        show("5. Unknown fund:", a)
    assert not ledger.exists()
    print("\nAll 5 checks passed. Temporary ledger deleted.")


if __name__ == "__main__":
    main()
