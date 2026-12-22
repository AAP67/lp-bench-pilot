"""Stress test 2b: stress test 2 with one sentence added to the get_ledger_history description.

Usage: python stress2b/run_stress2b.py A|B RUN_NAME [--model MODEL]
Uses stress2's own code, notices and ledgers, so nothing else can differ.
Saves everything in stress2b/results/RUN_NAME/.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "stress2"))

import run_stress  # noqa: E402
import run_agent  # noqa: E402

ADDED_SENTENCE = " The original notice for any call listed here can be opened with read_notice."


def use_version(version):
    run_stress.use_version(version)
    run_agent.RESULTS = HERE / "results"
    history_tool = run_agent.TOOL_SPECS[-1]
    assert history_tool["name"] == "get_ledger_history"
    history_tool["description"] += ADDED_SENTENCE


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run stress test 2b.")
    parser.add_argument("version", choices=["A", "B"])
    parser.add_argument("run_name")
    parser.add_argument("--model", default=run_agent.DEFAULT_MODEL)
    options = parser.parse_args()
    use_version(options.version)
    run_agent.main(options.run_name, run_stress.NOTICE_IDS, options.model)
