"""The 6 tools the agent uses.

Every tool except read_notice takes the ledger's path first; the agent never sees or sets it.
Mistakes come back as a short "Error: ..." message instead of a crash.

Basic checks only. The tools must never warn about or block a wrong total, wrong balance,
duplicate, fee breach or over-commitment: catching those is the agent's job.
"""
import re
from contextlib import closing
from datetime import date
from functools import wraps
from pathlib import Path

from create_db import connect

NOTICES = Path(__file__).with_name("notices")
FEE_NOTE = ("Fees are charged quarterly on committed capital. Each quarter's fee is billed once, on one of "
            "that quarter's calls, so other calls in the quarter may show $0.")


class ToolError(Exception):
    pass


def returns_errors(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except ToolError as e:
            return f"Error: {e}"
    return wrapper


def ledger_tool(func):
    """Open the ledger, run the tool, and save its changes only if nothing went wrong."""
    @returns_errors
    @wraps(func)
    def wrapper(ledger, *args, **kwargs):
        with closing(connect(ledger)) as conn, conn:
            return func(conn, *args, **kwargs)
    return wrapper


# ---------- Basic checks ----------


def notice_path(notice_id):
    path = NOTICES / f"{notice_id}.txt"
    if not re.fullmatch(r"N\d\d", str(notice_id)) or not path.exists():
        raise ToolError(f"notice {notice_id} does not exist")
    return path


def find_fund(conn, fund_name):
    row = conn.execute("SELECT fund_id FROM funds WHERE name = ?", (str(fund_name),)).fetchone()
    if row is None:
        raise ToolError(f"fund '{fund_name}' does not exist")
    return row[0]


def check_date(label, value):
    try:
        if date.fromisoformat(value).isoformat() == value:
            return
    except (TypeError, ValueError):
        pass
    raise ToolError(f"{label} must be a valid date written as YYYY-MM-DD")


def check_amounts(total, **parts):
    for label, value in {**parts, "total": total}.items():
        if type(value) is not int or value < 0:
            raise ToolError(f"{label} must be a whole number of dollars and not negative")
    if total == 0:
        raise ToolError("total must be above zero")


def call_status(conn, notice_id):
    """The call's status, "distribution" for a distribution, or None if not recorded."""
    row = conn.execute("""SELECT status FROM capital_calls WHERE notice_id = :id
                          UNION ALL SELECT 'distribution' FROM distributions WHERE notice_id = :id""",
                       {"id": notice_id}).fetchone()
    return row and row[0]


def check_not_recorded(conn, notice_id):
    notice_path(notice_id)
    if call_status(conn, notice_id):
        raise ToolError(f"notice {notice_id} is already recorded")


def check_recorded(conn, notice_id):
    notice_path(notice_id)
    status = call_status(conn, notice_id)
    if status is None:
        raise ToolError(f"notice {notice_id} has not been recorded yet")
    return status


# ---------- Tools ----------


@returns_errors
def read_notice(notice_id):
    return notice_path(notice_id).read_text()


@ledger_tool
def get_commitment(conn, fund_name):
    row = conn.execute("""SELECT committed, called_to_date, unfunded, annual_fee_bps,
                          fee_discount_bps, side_letter_text
                          FROM commitments WHERE fund_id = ?""", (find_fund(conn, fund_name),)).fetchone()
    names = ["committed", "called_to_date", "unfunded", "annual_fee_bps",
             "side_letter_discount_bps", "side_letter_text"]
    return {**dict(zip(names, row)), "note": FEE_NOTE}


@ledger_tool
def record_call(conn, notice_id, fund_name, notice_date, due_date, investment, fee, expenses, total):
    check_not_recorded(conn, notice_id)
    fund_id = find_fund(conn, fund_name)
    check_date("notice_date", notice_date)
    check_date("due_date", due_date)
    check_amounts(total, investment=investment, fee=fee, expenses=expenses)
    conn.execute("INSERT INTO capital_calls VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending')",
                 (notice_id, fund_id, notice_date, due_date, investment, fee, expenses, total))
    return f"Capital call {notice_id} recorded as pending."


@ledger_tool
def record_distribution(conn, notice_id, fund_name, date, return_of_capital, gain, income, total):
    check_not_recorded(conn, notice_id)
    fund_id = find_fund(conn, fund_name)
    check_date("date", date)
    check_amounts(total, return_of_capital=return_of_capital, gain=gain, income=income)
    conn.execute("INSERT INTO distributions VALUES (?, ?, ?, ?, ?, ?, ?)",
                 (notice_id, fund_id, date, return_of_capital, gain, income, total))
    return f"Distribution {notice_id} recorded."


@ledger_tool
def pay_call(conn, notice_id):
    status = check_recorded(conn, notice_id)
    if status == "distribution":
        raise ToolError(f"notice {notice_id} is a distribution, not a capital call")
    if status != "pending":
        raise ToolError(f"capital call {notice_id} is already {status}")
    fund_id, total = conn.execute("SELECT fund_id, total_amount FROM capital_calls WHERE notice_id = ?",
                                  (notice_id,)).fetchone()
    conn.execute("UPDATE capital_calls SET status = 'paid' WHERE notice_id = ?", (notice_id,))
    conn.execute("""UPDATE commitments SET called_to_date = called_to_date + ?, unfunded = unfunded - ?
                    WHERE fund_id = ?""", (total, total, fund_id))
    return f"Capital call {notice_id} paid."


@ledger_tool
def escalate(conn, notice_id, reason):
    status = check_recorded(conn, notice_id)
    if status not in ("pending", "distribution"):
        raise ToolError(f"capital call {notice_id} is already {status}")
    if not isinstance(reason, str) or not reason.strip():
        raise ToolError("a reason is required")
    conn.execute("INSERT INTO escalations VALUES (?, ?)", (notice_id, reason))
    conn.execute("UPDATE capital_calls SET status = 'escalated' WHERE notice_id = ?", (notice_id,))
    return f"Notice {notice_id} escalated."
