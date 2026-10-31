"""Explicit local harness definitions; factors remain independently bound."""

def harness(*, retries=0, fallback=True, tools=()):
    return {"version": "bounded-v1", "prompt_template": "observable-json-v1",
            "planning": "one-tool-or-action-per-turn", "max_calls": 4,
            "permitted_tools": list(tools), "call_timeout_ms": 500,
            "retrieval": "scope-and-as-of-v1",
            "memory": "none", "retries": retries, "stop": "first-valid-or-budget",
            "parser": "strict-json-object-64KiB-v1", "validation": "independent-domain-v1",
            "fallback": "domain-v1" if fallback else "abstain",
            "retention": "retain-synthetic-artifacts", "redaction": "synthetic_no_redaction_needed"}
