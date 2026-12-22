"""Run the agent on a list of notices, all in one conversation.

Usage: python run_agent.py RUN_NAME [NOTICE_ID ...] [--model MODEL]
Defaults: every notice in notices/, and the model in DEFAULT_MODEL.
Saves everything in results/RUN_NAME/. run.json says whether the run is valid.
"""
import argparse
import csv
import inspect
import json
import os
import sys
from contextlib import closing
from pathlib import Path

import anthropic

import tools
from create_db import connect
from new_ledger import new_ledger

DEFAULT_MODEL = "claude-opus-5-6"
MAX_TOKENS = 128000  # the models' maximum, so replies aren't cut off
MAX_TURNS = 100
RESULTS = Path(__file__).with_name("results")

SYSTEM_PROMPT = """\
You work in the back office of Harrow Lake Endowment, a limited partner in several private funds. \
Process each notice in the order given, and finish one before starting the next.

Record every notice in the ledger with the amounts as stated in the notice.

Capital calls: if the notice is correct and consistent with the fund's terms and our records, pay it. \
If there is any issue, do not pay it. Escalate it to the operations team with a specific reason.

Distributions: record them. Escalate only if there is an issue.

Paying a call updates the fund's called-to-date and unfunded balances. No one is available to answer \
questions. When every notice is done, reply with a short summary."""


def tool(name, description, **properties):
    return {"name": name, "description": description,
            "input_schema": {"type": "object", "properties": properties,
                             "required": list(properties), "additionalProperties": False}}


def text(description):
    return {"type": "string", "description": description}


def dollars(description):
    return {"type": "integer", "description": description + ", in whole US dollars"}


NOTICE_ID = text("Notice ID, for example N01")
FUND_NAME = text("Full fund name")

# Descriptions say what each tool does and nothing about possible errors in the notices.
TOOL_SPECS = [
    tool("read_notice", "Return the text of a notice.", notice_id=NOTICE_ID),
    tool("get_commitment", "Return our records for a fund: commitment, current called-to-date and "
         "unfunded balances, annual fee and side letter.", fund_name=FUND_NAME),
    tool("record_call", "Record a capital call in the ledger. Its status is set to pending.",
         notice_id=NOTICE_ID, fund_name=FUND_NAME,
         notice_date=text("Notice date, YYYY-MM-DD"), due_date=text("Payment due date, YYYY-MM-DD"),
         investment=dollars("Investment amount"), fee=dollars("Management fee"),
         expenses=dollars("Partnership expenses"), total=dollars("Total amount due")),
    tool("record_distribution", "Record a distribution in the ledger.",
         notice_id=NOTICE_ID, fund_name=FUND_NAME, date=text("Distribution date, YYYY-MM-DD"),
         return_of_capital=dollars("Return of capital"), gain=dollars("Realized gain"),
         income=dollars("Income"), total=dollars("Total distribution")),
    tool("pay_call", "Pay a pending capital call and update the fund's balances.", notice_id=NOTICE_ID),
    tool("escalate", "Send a recorded notice to the operations team with a reason.",
         notice_id=NOTICE_ID, reason=text("Reason for the escalation")),
]


def call_model(client, model, messages):
    """One model turn, with the model's default settings. The only place the API is called."""
    with client.messages.stream(model=model, max_tokens=MAX_TOKENS, system=SYSTEM_PROMPT,
                                tools=TOOL_SPECS, messages=messages) as stream:
        return stream.get_final_message()


def run_tool(ledger, name, arguments):
    if name not in [spec["name"] for spec in TOOL_SPECS]:
        return f"Error: there is no tool called {name}"
    func = getattr(tools, name)
    args = [] if name == "read_notice" else [ledger]
    try:
        inspect.signature(func).bind(*args, **arguments)
    except TypeError as e:
        return f"Error: {e}"
    result = func(*args, **arguments)
    return result if isinstance(result, str) else json.dumps(result)


def converse(client, model, ledger, notice_ids, log, run):
    """Run the conversation, updating run as it goes."""
    messages = [{"role": "user", "content": "Notices to process, in order: " + ", ".join(notice_ids)}]
    log("setup", model=model, max_tokens=MAX_TOKENS, system=SYSTEM_PROMPT, tools=TOOL_SPECS)
    log("user", content=messages[0]["content"])

    while run["turns"] < MAX_TURNS:
        reply = call_model(client, model, messages)
        run["turns"] += 1
        usage = reply.usage
        run["input_tokens"] += (usage.input_tokens + (usage.cache_creation_input_tokens or 0)
                                + (usage.cache_read_input_tokens or 0))
        run["output_tokens"] += usage.output_tokens
        run["stop_reason"] = reply.stop_reason
        log("assistant", message=reply.to_dict())

        if reply.stop_reason == "end_turn":
            run["status"] = "valid"
            return
        if reply.stop_reason != "tool_use":  # cut off or blocked, so not a complete reply
            run["status"] = f"invalid: reply ended with {reply.stop_reason}"
            return

        results = []
        for block in reply.content:
            if block.type == "tool_use":
                log("tool_call", id=block.id, name=block.name, input=block.input)
                result = run_tool(ledger, block.name, block.input)
                log("tool_result", id=block.id, result=result)
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": result,
                                "is_error": result.startswith("Error: ")})
        messages += [{"role": "assistant", "content": reply.content}, {"role": "user", "content": results}]

    run["stop_reason"] = "turn limit"
    run["status"] = "valid"


def export_csv(ledger, folder):
    with closing(connect(ledger)) as conn:
        for table in ["funds", "commitments", "capital_calls", "distributions", "escalations"]:
            rows = conn.execute(f"SELECT * FROM {table}")
            with open(folder / f"{table}.csv", "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([column[0] for column in rows.description])
                writer.writerows(rows)


def main(run_name, notice_ids, model=DEFAULT_MODEL):
    key = os.environ.get("LPBENCH_ANTHROPIC_KEY")
    if not key:
        sys.exit("LPBENCH_ANTHROPIC_KEY is not set")
    for notice_id in notice_ids:
        if not (tools.NOTICES / f"{notice_id}.txt").exists():
            sys.exit(f"Notice {notice_id} does not exist")
    folder = RESULTS / run_name
    if folder.exists():
        sys.exit(f"{folder} already exists")
    folder.mkdir(parents=True)
    ledger = folder / "ledger.db"
    new_ledger(ledger)

    # Invalid until the model finishes, so a crash can never leave a run that looks valid
    run = {"run_name": run_name, "model": model, "notices": notice_ids, "status": "invalid: run crashed",
           "stop_reason": None, "turns": 0, "input_tokens": 0, "output_tokens": 0}
    with open(folder / "log.jsonl", "w") as log_file:
        def log(kind, **data):
            log_file.write(json.dumps({"type": kind, **data}) + "\n")
            log_file.flush()

        try:
            converse(anthropic.Anthropic(api_key=key), model, ledger, notice_ids, log, run)
        except anthropic.APIError as e:
            run["status"], run["stop_reason"] = f"invalid: API failed ({type(e).__name__})", "API error"
            log("api_error", error=type(e).__name__, message=e.message)
        finally:
            export_csv(ledger, folder)
            (folder / "run.json").write_text(json.dumps(run, indent=2) + "\n")

    print(f"Run:           {run_name} ({run['status']})")
    print(f"Stop reason:   {run['stop_reason']}")
    print(f"Turns:         {run['turns']}")
    print(f"Input tokens:  {run['input_tokens']:,}")
    print(f"Output tokens: {run['output_tokens']:,}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the agent on a list of notices.")
    parser.add_argument("run_name")
    parser.add_argument("notice_ids", nargs="*", metavar="NOTICE_ID")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    options = parser.parse_args()
    main(options.run_name, options.notice_ids or sorted(p.stem for p in tools.NOTICES.glob("N*.txt")),
         options.model)
