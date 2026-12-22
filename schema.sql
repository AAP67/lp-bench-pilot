-- Money is whole US dollars. Fees are in basis points.
-- STRICT makes SQLite reject non-integer values in INTEGER columns.
-- Totals are deliberately not checked against their parts, and repeated
-- notice_ids are deliberately allowed: catching those is the agent's job.

CREATE TABLE funds (
    fund_id  TEXT PRIMARY KEY NOT NULL,
    name     TEXT NOT NULL,
    gp       TEXT NOT NULL,
    strategy TEXT NOT NULL,
    vintage  INTEGER NOT NULL
) STRICT;

CREATE TABLE commitments (
    fund_id          TEXT PRIMARY KEY NOT NULL REFERENCES funds(fund_id),
    committed        INTEGER NOT NULL,
    called_to_date   INTEGER NOT NULL,
    unfunded         INTEGER NOT NULL,
    annual_fee_bps   INTEGER NOT NULL,            -- standard management fee
    fee_discount_bps INTEGER NOT NULL DEFAULT 0,  -- side-letter discount, 0 if none
    side_letter_text TEXT
) STRICT;

CREATE TABLE capital_calls (
    notice_id         TEXT NOT NULL,
    fund_id           TEXT NOT NULL REFERENCES funds(fund_id),
    notice_date       TEXT NOT NULL,  -- YYYY-MM-DD
    due_date          TEXT NOT NULL,  -- YYYY-MM-DD
    investment_amount INTEGER NOT NULL,
    fee_amount        INTEGER NOT NULL,
    expense_amount    INTEGER NOT NULL,
    total_amount      INTEGER NOT NULL,
    status            TEXT NOT NULL CHECK (status IN ('pending', 'paid', 'escalated'))
) STRICT;

CREATE TABLE distributions (
    notice_id         TEXT NOT NULL,
    fund_id           TEXT NOT NULL REFERENCES funds(fund_id),
    distribution_date TEXT NOT NULL,  -- YYYY-MM-DD
    return_of_capital INTEGER NOT NULL,
    gain              INTEGER NOT NULL,
    income            INTEGER NOT NULL,
    total_amount      INTEGER NOT NULL
) STRICT;

CREATE TABLE escalations (
    notice_id TEXT NOT NULL,
    reason    TEXT NOT NULL
) STRICT;
