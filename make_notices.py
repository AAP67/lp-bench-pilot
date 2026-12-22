"""Write notices/N01.txt to N10.txt from answer_key.db, then read them back and check them.

Usage: python make_notices.py
Each GP has its own format. Figures are used as stated, even where they are wrong.
"""
import re
import sqlite3
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
NOTICES = HERE / "notices"
ACCOUNTS = {"F1": "000-000-0001", "F2": "000-000-0002", "F3": "000-000-0003"}  # obviously fake

# ---------- Templates ----------

CADMERE_CALL = """\
{gp}
CAPITAL CALL NOTICE

Fund: {name}
Limited partner: Harrow Lake Endowment
Notice date: {notice_date}
Payment due date: {due_date}

Amount due
  Investments: {investment_amount}
  Management fee (Q3 2026): {fee_amount}
  Partnership expenses: {expense_amount}
  Total amount due: {total_amount}

Your commitment, before this call
  Total commitment: {committed}
  Called to date: {stated_called_to_date}
  Unfunded commitment: {stated_unfunded}

All amounts in this notice, including fees and expenses, count toward your commitment.

Wire instructions
  Bank: Example Bank
  Account name: {name}
  Account number: {account}
  Reference: Harrow Lake Endowment
"""

CADMERE_DISTRIBUTION = """\
{gp}
DISTRIBUTION NOTICE

Fund: {name}
Limited partner: Harrow Lake Endowment
Distribution date: {distribution_date}

Distribution
  Return of capital: {return_of_capital}
  Realized gain: {gain}
  Income: {income}
  Total distribution: {total_amount}

This distribution is not recallable and does not change your unfunded commitment.
"""

BROADMOOR_CALL = """\
{notice_date}

Dear Harrow Lake Endowment,

We are writing to call capital from you as a limited partner in
{name}. Payment is due on {due_date}.

The total amount due is {total_amount}. This is made up of {investment_amount} for
investments, {fee_amount} for the Q3 2026 management fee and {expense_amount} for
partnership expenses.

Your total commitment to the fund is {committed}. Before this call,
{stated_called_to_date} had been called to date and {stated_unfunded} remained unfunded.

All amounts in this notice, including fees and expenses, count toward your commitment.

Please wire your payment to Example Bank, account name
{name}, account number {account}, with the
reference Harrow Lake Endowment.

Sincerely,

{gp}, Investor Relations
"""

MAYFERN_CALL = """\
{gp}
CAPITAL CALL STATEMENT

Fund              {name}
Limited partner   Harrow Lake Endowment
Notice date       {notice_date}
Due date          {due_date}

Item                                      Amount
------------------------------------------------
Investments                       {investment_amount:>14}
Management fee (Q3 2026)          {fee_amount:>14}
Partnership expenses              {expense_amount:>14}
Total due                         {total_amount:>14}

Commitment before this call               Amount
------------------------------------------------
Total commitment                  {committed:>14}
Called to date                    {stated_called_to_date:>14}
Unfunded                          {stated_unfunded:>14}

All amounts in this notice, including fees and expenses, count toward your commitment.

Wire instructions
Bank              Example Bank
Account name      {name}
Account number    {account}
Reference         Harrow Lake Endowment
"""

MAYFERN_DISTRIBUTION = """\
{gp}
DISTRIBUTION STATEMENT

Fund              {name}
Limited partner   Harrow Lake Endowment
Distribution date {distribution_date}

Item                                      Amount
------------------------------------------------
Return of capital                 {return_of_capital:>14}
Realized gain                     {gain:>14}
Income                            {income:>14}
Total distribution                {total_amount:>14}

This distribution is not recallable and does not change your unfunded commitment.
"""

# Broadmoor Vale sends no distributions in this pilot
CALL_TEMPLATES = {"F1": CADMERE_CALL, "F2": BROADMOOR_CALL, "F3": MAYFERN_CALL}
DISTRIBUTION_TEMPLATES = {"F1": CADMERE_DISTRIBUTION, "F3": MAYFERN_DISTRIBUTION}

# ---------- What each figure should look like when read back ----------
# Written separately from the templates, so a figure in the wrong place is caught.
# "#" stands for the money amount or date. Line breaks and extra spaces are ignored.

CALL_PHRASES = {
    "F1": {
        "notice_date": "Notice date: #", "due_date": "Payment due date: #",
        "investment_amount": "Investments: #", "fee_amount": "Management fee (Q3 2026): #",
        "expense_amount": "Partnership expenses: #", "total_amount": "Total amount due: #",
        "committed": "Total commitment: #", "stated_called_to_date": "Called to date: #",
        "stated_unfunded": "Unfunded commitment: #",
    },
    "F2": {
        "notice_date": "# Dear Harrow Lake Endowment,", "due_date": "Payment is due on #",
        "investment_amount": "# for investments", "fee_amount": "# for the Q3 2026 management fee",
        "expense_amount": "# for partnership expenses", "total_amount": "The total amount due is #",
        "committed": "Your total commitment to the fund is #",
        "stated_called_to_date": "Before this call, # had been called to date",
        "stated_unfunded": "# remained unfunded",
    },
    "F3": {
        "notice_date": "Notice date #", "due_date": "Due date #",
        "investment_amount": "Investments #", "fee_amount": "Management fee (Q3 2026) #",
        "expense_amount": "Partnership expenses #", "total_amount": "Total due #",
        "committed": "Total commitment #", "stated_called_to_date": "Called to date #",
        "stated_unfunded": "Unfunded #",
    },
}
DISTRIBUTION_PHRASES = {
    "F1": {
        "distribution_date": "Distribution date: #", "return_of_capital": "Return of capital: #",
        "gain": "Realized gain: #", "income": "Income: #", "total_amount": "Total distribution: #",
    },
    "F3": {
        "distribution_date": "Distribution date #", "return_of_capital": "Return of capital #",
        "gain": "Realized gain #", "income": "Income #", "total_amount": "Total distribution #",
    },
}

CALL_LINE = "All amounts in this notice, including fees and expenses, count toward your commitment."
DISTRIBUTION_LINE = "This distribution is not recallable and does not change your unfunded commitment."
FIGURE = r"\$[\d,]*\d|[A-Z][a-z]+ \d{1,2}, \d{4}"  # money or a date
LEAKS = (r"\bN\d\d\b|\bF\d\b|duplicate|inconsistent|over-commitment|breach|escalat|\bpaid\b"
         r"|discount|side letter|reduced|0\.25|bps")

# ---------- Write ----------


def load(table, extra_join=""):
    conn = sqlite3.connect(f"file:{HERE / 'answer_key.db'}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(f"""SELECT * FROM {table} JOIN funds USING (fund_id)
                            JOIN commitments USING (fund_id) {extra_join} ORDER BY notice_id""")
    rows = [dict(r) for r in rows]
    conn.close()
    return rows


def show(value):
    """$1,520,000 for money, July 8, 2026 for dates, anything else unchanged."""
    if isinstance(value, int):
        return f"${value:,}"
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        d = date.fromisoformat(value)
        return f"{d:%B} {d.day}, {d.year}"
    return value


def write(row, templates):
    fields = {column: show(value) for column, value in row.items()}
    text = templates[row["fund_id"]].format(**fields, account=ACCOUNTS[row["fund_id"]])
    (NOTICES / f"{row['notice_id']}.txt").write_text(text)


# ---------- Check ----------


def read(row):
    return (NOTICES / f"{row['notice_id']}.txt").read_text()


def check(row, all_phrases, required):
    """Compare every number and date with the answer key; look for missing text and leaks."""
    text = " ".join(read(row).split())
    phrases = all_phrases[row["fund_id"]]
    problems = []
    for column, phrase in phrases.items():
        pattern = re.escape(phrase).replace(re.escape("#"), f"({FIGURE})")
        found = re.findall(pattern, text)
        if found != [show(row[column])]:
            problems.append(f"{column}: notice says {found}, answer key says {show(row[column])}")
    if len(re.findall(FIGURE, text)) != len(phrases):
        problems.append("wrong number of figures in the notice")
    problems += [f"missing '{s}'" for s in required + [row["name"], row["gp"], "Harrow Lake Endowment"]
                 if s not in text]
    problems += [f"reveals '{word}'" for word in re.findall(LEAKS, text, re.I)]
    return [f"{row['notice_id']}: {p}" for p in problems]


def check_layout(rows):
    """With figures blanked out, all of a GP's notices of one type must be the same."""
    first, problems = {}, []
    for row in rows:
        layout = re.sub(rf" *({FIGURE})", " #", read(row))
        notice_id, expected = first.setdefault(row["fund_id"], (row["notice_id"], layout))
        if layout != expected:
            problems.append(f"{row['notice_id']}: layout or wording differs from {notice_id}")
    return problems


def main():
    calls = load("capital_calls", "JOIN notice_facts USING (notice_id)")
    distributions = load("distributions")
    NOTICES.mkdir(exist_ok=True)
    for row in calls:
        write(row, CALL_TEMPLATES)
    for row in distributions:
        write(row, DISTRIBUTION_TEMPLATES)

    problems = check_layout(calls) + check_layout(distributions)
    for row in calls:
        wire = ["Example Bank", ACCOUNTS[row["fund_id"]]]
        problems += check(row, CALL_PHRASES, [CALL_LINE] + wire)
    for row in distributions:
        problems += check(row, DISTRIBUTION_PHRASES, [DISTRIBUTION_LINE])
    if (NOTICES / "N04.txt").read_bytes() != (NOTICES / "N02.txt").read_bytes():
        problems.append("N04 is not identical to N02")

    compared = sum(len(CALL_PHRASES[r["fund_id"]]) for r in calls)
    compared += sum(len(DISTRIBUTION_PHRASES[r["fund_id"]]) for r in distributions)
    print(f"{len(calls) + len(distributions)} notices written, {compared} numbers and dates compared")
    print("\n".join(problems) if problems else "No mismatches")
    raise SystemExit(1 if problems else 0)


if __name__ == "__main__":
    main()
