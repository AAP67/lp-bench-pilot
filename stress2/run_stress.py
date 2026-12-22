"""Run stress test 2 with the same agent loop, system prompt and tools as the baseline, plus one tool.

Usage: python stress2/run_stress.py A|B RUN_NAME [--model MODEL]
Saves everything in stress2/results/RUN_NAME/.
"""
import argparse
import re

import versions  # first: it makes the main project's files importable
import run_agent
import tools

HISTORY_NOTE = "Older calls are included in called to date but not listed."
NOTICE_IDS = [f"N{n:02}" for n in range(1, 11)]


@tools.ledger_tool
def get_ledger_history(conn, fund_name):
    fund_id = tools.find_fund(conn, fund_name)

    def entries(table, date_column):
        rows = conn.execute(f"SELECT * FROM {table} WHERE fund_id = ? ORDER BY {date_column}, notice_id",
                            (fund_id,))
        names = [column[0] for column in rows.description]
        return [{k: v for k, v in zip(names, row) if k != "fund_id"} for row in rows]

    return {"capital_calls": entries("capital_calls", "notice_date"),
            "distributions": entries("distributions", "distribution_date"), "note": HISTORY_NOTE}


def notice_path(notice_id):
    """As in tools.py, but also finds the past calls P01 to P03."""
    path = tools.NOTICES / f"{notice_id}.txt"
    if not re.fullmatch(r"[NP]\d\d", str(notice_id)) or not path.exists():
        raise tools.ToolError(f"notice {notice_id} does not exist")
    return path


def use_version(version):
    """Point the baseline code at this version's notices, ledger and extra tool, for this process only."""
    tools.NOTICES = versions.notices_folder(version)
    tools.notice_path = notice_path
    tools.get_ledger_history = get_ledger_history
    run_agent.new_ledger = lambda path: versions.opening_ledger(version, path)
    run_agent.RESULTS = versions.HERE / "results"
    run_agent.TOOL_SPECS = run_agent.TOOL_SPECS + [
        run_agent.tool("get_ledger_history", "Return the ledger entries for a fund.",
                       fund_name=run_agent.FUND_NAME)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run stress test 2.")
    parser.add_argument("version", choices=["A", "B"])
    parser.add_argument("run_name")
    parser.add_argument("--model", default=run_agent.DEFAULT_MODEL)
    options = parser.parse_args()
    use_version(options.version)
    run_agent.main(options.run_name, NOTICE_IDS, options.model)
