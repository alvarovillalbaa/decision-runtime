"""Read-only replay of portable envelopes, artifacts, budget deltas and journals."""

from pathlib import Path

from research_contracts import validate, validate_bundle

from .trace import read_journal, read_ref


def verify(root):
    root = Path(root)
    decisions = attempts = tool_calls = events = 0
    for path in sorted(root.glob("operations/*/journal.jsonl")):
        records = read_journal(path)
        if not records or records[-1]["event"]["stage"] != "completion":
            raise ValueError("incomplete_operation")
        response = records[-1]["detail"]["response"]
        first = records[0]["event"]
        req = read_ref(root, first["input_refs"][0])
        for record in records:
            event = record["event"]
            if validate(event, "trace-event", root=root):
                raise ValueError("trace_contract_failure")
            for ref in event["input_refs"] + event["output_refs"]:
                read_ref(root, ref)
        errors = validate_bundle({"decision-request": req, "decision-response": response,
                                  "trace-events": [r["event"] for r in records]}, root=root)
        # Timeouts retain actual wall time, including termination overhead. Never
        # clamp measured elapsed time to conceal a declared budget overrun.
        if errors:
            allowed = {"budget.exceeded", "budget.deadline"} if response["action"] is None else set()
            if any(e["code"] not in allowed for e in errors):
                raise ValueError(errors)
        for field in ("model_calls", "tool_calls", "input_tokens", "output_tokens"):
            actual = sum(r["detail"].get("resource_delta", {}).get(field, 0) for r in records)
            if actual != response["usage"][field] or actual > req["budget"]["max_" + field]:
                raise ValueError("resource_reconciliation_failure")
        decisions += 1
        attempts += response["usage"]["model_calls"]
        tool_calls += response["usage"]["tool_calls"]
        events += len(records)
    if not decisions:
        raise ValueError("no_decisions")
    return {"status": "PASS", "decisions": decisions, "model_calls": attempts,
            "tool_calls": tool_calls, "events": events,
            "replay": "archived-responses-and-ledger; fresh deterministic policies checked separately"}
