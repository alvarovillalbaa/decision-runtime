"""Bounded harness interpreter; authority, budgets and the journal stay here."""

import copy
from datetime import datetime, timezone
import fcntl
import hashlib
import inspect
import json
from pathlib import Path
import time

from jsonschema import Draft202012Validator
from research_contracts import validate, validate_bundle

from .trace import append, artifact, digest, encode, read_journal, read_ref, resolve
from .worker import invoke


def utc(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.utcoffset() != timezone.utc.utcoffset(stamp):
        raise ValueError("UTC_required")
    return stamp.timestamp()


def available(value, scope, as_of):
    try:
        return (isinstance(value, dict) and value.get("scope") == scope
                and utc(value["available_at"]) <= utc(as_of))
    except (ValueError, TypeError, KeyError, AttributeError):
        return False


def implementation(obj):
    target = obj.__func__ if inspect.ismethod(obj) else obj if inspect.isfunction(obj) else type(obj)
    state = vars(obj) if not callable(obj) else {}
    if inspect.ismethod(obj):
        state = vars(obj.__self__)
    state = {k: implementation(v) if callable(v) else v for k, v in state.items()}
    captured = [cell.cell_contents for cell in (getattr(target, "__closure__", None) or [])]
    return digest({"source": inspect.getsource(target), "state": state,
                   "defaults": getattr(target, "__defaults__", None), "closure": captured})


def configuration(adapter, domain, tools, harness, budget):
    """Bind independent factors and the exact local interpreter implementation."""
    return {"model": {"identifier": adapter.name, "implementation": implementation(adapter),
                      "parameters": getattr(adapter, "script", None),
                      "policy": implementation(adapter.propose) if hasattr(adapter, "propose") else None,
                      "capabilities": adapter.capabilities},
            "domain": {"version": domain.version, "implementation": implementation(domain)},
            "tools": {name: {"implementation": implementation(tool["call"]),
                             "schema": tool["schema"], "version": tool["version"], "mode": tool["mode"]}
                      for name, tool in tools.items()},
            "harness": copy.deepcopy(harness), "budget": copy.deepcopy(budget),
            "runtime": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in sorted(Path(__file__).parent.glob("*.py"))}}


class Runtime:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def run(self, request, config, adapter, domain, *, tools=None, operation="decision", cancel=None):
        """Execute once per run/request/operation; conflicting duplicates fail closed.

        A recovered incomplete operation terminates as uncertain without repeating
        any call. Cross-request side effects are unsupported: tools are read-only.
        """
        started = time.monotonic()
        request, config = copy.deepcopy(request), copy.deepcopy(config)
        adapter, domain, tools = copy.deepcopy(adapter), copy.deepcopy(domain), copy.deepcopy(tools or {})
        encode(request)
        encode(config)
        if len(encode(request)) > 65536:
            raise ValueError("request_too_large")
        if validate(request, "decision-request", root=self.root):
            raise ValueError("invalid_request_contract")
        policy, budget = config["harness"], request["budget"]
        if configuration(adapter, domain, tools, policy, config["budget"]) != config:
            raise ValueError("plugin_or_configuration_changed")
        if (request["execution_mode"] not in {"fixture", "offline_simulation"}
                or policy["redaction"] != "synthetic_no_redaction_needed"
                or policy["retention"] != "retain-synthetic-artifacts"
                or request["harness_version"] != policy["version"]
                or request["validator_version"] != domain.version):
            raise ValueError("unsupported_configuration")
        caps = adapter.capabilities
        if (caps["modalities"] != ["json"] or not caps["structured_output"]
                or caps["streaming"] or caps["revision"] != "local-source-digest"
                or caps["usage"] != "exact_zero_tokens_and_zero_provider_cost"):
            raise ValueError("unsupported_adapter_capability")
        if (policy["parser"] != "strict-json-object-64KiB-v1"
                or policy["retrieval"] != "scope-and-as-of-v1" or policy["memory"] != "none"
                or policy["planning"] != "one-tool-or-action-per-turn"
                or policy["validation"] != "independent-domain-v1"
                or policy["fallback"] not in {"domain-v1", "abstain"}
                or policy["prompt_template"] != "observable-json-v1"
                or policy["stop"] != "first-valid-or-budget"
                or type(policy["retries"]) is not int or not 0 <= policy["retries"] <= 10
                or type(policy["max_calls"]) is not int or not 1 <= policy["max_calls"] <= 16
                or not 1 <= policy["call_timeout_ms"] <= budget["max_wall_time_ms"]):
            raise ValueError("unsupported_harness_policy")
        from .policies import harness
        if set(policy) != set(harness()):
            raise ValueError("unknown_harness_field")
        if not set(request["allowed_tools"]) <= set(policy["permitted_tools"]) <= tools.keys():
            raise ValueError("unregistered_tool_policy")
        if any(tool["mode"] != "synthetic_read_only" or "$ref" in encode(tool["schema"]).decode()
               for tool in tools.values()):
            raise ValueError("unsupported_tool_mode_or_schema")
        experiment = read_ref(self.root, request["experiment_ref"])
        if validate(experiment, "experiment", root=self.root):
            raise ValueError("invalid_experiment")
        bindings = {name: next((r for r in experiment["input_artifacts"] if r["sha256"] == experiment[field]), {})
                    for name, field in [("protocol", "protocol_sha256"), ("dependency_lock", "dependency_lock_sha256")]}
        if validate_bundle({"experiment": experiment, "bindings": bindings}, root=self.root):
            raise ValueError("invalid_experiment_bindings")
        arm = next((a for a in experiment["arms"] if a["arm_id"] == request["arm_id"]), None)
        if (not arm or experiment["experiment_id"] != request["experiment_ref"]["artifact_id"]
                or experiment["project_id"] != request["project_id"]
                or read_ref(self.root, {"locator": arm["configuration_ref"],
                                      "sha256": arm["configuration_sha256"]}) != config
                or arm["budget"] != config["budget"]):
            raise ValueError("unregistered_arm")
        if any(budget[k] > arm["budget"][k] for k in budget if k != "max_spend") or (
                budget["max_spend"]["currency"] != arm["budget"]["max_spend"]["currency"]
                or budget["max_spend"]["amount"] > arm["budget"]["max_spend"]["amount"]):
            raise ValueError("budget_escalation")
        observation = read_ref(self.root, request["observation"])
        if len(encode(observation)) > 65536:
            raise ValueError("observation_too_large")
        if (request["action_space_id"] != domain.action_space
                or request["constraints"] != domain.constraints(observation)):
            raise ValueError("domain_contract_mismatch")
        key = digest([request["run_id"], request["request_id"], operation])
        directory = resolve(self.root, "operations/" + key)
        directory.mkdir(parents=True, exist_ok=True)
        lock_path = resolve(self.root, f"operations/{key}/lock")
        journal_path = resolve(self.root, f"operations/{key}/journal.jsonl")
        with lock_path.open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError("operation_in_progress") from None
            return self._execute(journal_path, request, config, observation,
                                 adapter, domain, tools, key, cancel or (lambda: False), started)

    def _execute(self, path, req, config, obs, adapter, domain, tools, key, cancelled, started):
        records = read_journal(path)
        fingerprint = digest({"request": req, "config": config})
        if records and records[0]["detail"]["fingerprint"] != fingerprint:
            raise ValueError("idempotency_conflict")
        if records and records[-1]["event"]["stage"] == "completion":
            return records[-1]["detail"]["response"]
        budget, policy = req["budget"], config["harness"]
        until = started + min(budget["max_wall_time_ms"] / 1000, utc(req["deadline"]) - time.time())
        usage = {"model_calls": 0, "tool_calls": 0, "input_tokens": 0, "output_tokens": 0}
        for record in records:
            for field, delta in record["detail"].get("resource_delta", {}).items():
                usage[field] += delta
        refs = [artifact(self.root, req), artifact(self.root, config), req["observation"], req["experiment_ref"]]

        def emit(stage, status, message, *, delta=None, output=None, **details):
            output_refs = [artifact(self.root, output)] if output is not None else []
            event = {"schema_version": "0.1.0", "event_id": f"event:{key}:{len(records)}",
                     "run_id": req["run_id"], "request_id": req["request_id"],
                     "sequence": len(records), "timestamp": datetime.now(timezone.utc).isoformat(),
                     "stage": stage, "status": status, "input_refs": refs,
                     "output_refs": output_refs, "redaction": policy["redaction"], "message": message}
            append(path, records, event, {"resource_delta": delta or {}, **details})

        def finish(status, action, reason):
            elapsed = (time.monotonic() - started) * 1000
            if action is not None and (cancelled() or time.monotonic() >= until):
                status, action, reason = "error", None, "cancelled" if cancelled() else "deadline"
            response = {"schema_version": "0.1.0", "response_id": "response:" + key,
                        "request_id": req["request_id"], "run_id": req["run_id"],
                        "status": status, "action": action,
                        "constraint_verdict": "pass" if action is not None else "not_evaluated",
                        "validator_version": domain.version,
                        "uncertainty_statement": "Deterministic synthetic policy; no calibrated probability or hosted-model claim.",
                        "evidence_refs": [], "usage": {**usage, "elapsed_ms": elapsed,
                          "spend": {"amount": 0, "currency": budget["max_spend"]["currency"]}}, "reason": reason}
            emit("completion", "ok" if action is not None else "cancelled" if reason == "cancelled" else "error",
                 reason, response=response, output=response)
            return response

        def call(stage, function, args, *, count=None):
            if cancelled():
                return {"ok": False, "reason": "cancelled"}
            if time.monotonic() >= until:
                return {"ok": False, "reason": "deadline"}
            delta = {count: 1} if count else {}
            if count and usage[count] >= budget["max_" + count]:
                emit(stage, "rejected", "budget_exhausted")
                return {"ok": False, "reason": "budget_exhausted"}
            # Durable reservation precedes execution, including crashes/timeouts.
            emit(stage, "ok", "started", delta=delta)
            for field in delta:
                usage[field] += 1
            result = invoke(function, args, min(until, time.monotonic() + policy["call_timeout_ms"] / 1000), cancelled)
            emit("validation" if stage == "fallback" else stage,
                 "ok" if result["ok"] else "cancelled" if result["reason"] == "cancelled" else "error",
                 "returned" if result["ok"] else result["reason"], output=result,
                 elapsed_ms=result["elapsed_ms"])
            return result

        if records:
            return finish("error", None, "recovery_uncertain_no_reissue")
        emit("observation_received", "ok", "snapshot_bound", fingerprint=fingerprint)
        if (not available(obs, req["authorization_scope"], req["observed_at"])
                or obs.get("observed_at") != req["observed_at"]
                or obs.get("evidence_class") != "synthetic_fixture"):
            return finish("error", None, "observation_scope_or_time_rejected")
        if cancelled() or time.monotonic() >= until:
            return finish("error", None, "cancelled" if cancelled() else "deadline")
        history, failures, reason = [], 0, "no_action"
        for turn in range(policy["max_calls"]):
            result = call("model_call", adapter.decide, (obs, history, turn), count="model_calls")
            if not result["ok"]:
                reason = result["reason"]
                if reason in {"cancelled", "deadline", "budget_exhausted"}:
                    break
                failures += 1
                if failures <= policy["retries"]:
                    continue
                break
            value = result["value"]
            if not isinstance(value, dict) or set(value) not in ({"action"}, {"tool"}):
                reason = "parser_failure"
                emit("validation", "rejected", reason)
            elif "tool" in value:
                query = value["tool"]
                name = query.get("name") if isinstance(query, dict) else None
                if (not isinstance(name, str) or name not in req["allowed_tools"]
                        or set(query) != {"name", "arguments"}
                        or not isinstance(query["arguments"], dict)
                        or not Draft202012Validator(tools[name]["schema"]).is_valid(query["arguments"])):
                    reason = "tool_authorization_rejected"
                    emit("tool_call", "rejected", reason)
                else:
                    found = call("tool_call", tools[name]["call"], (query["arguments"],), count="tool_calls")
                    if not found["ok"]:
                        reason = found["reason"]
                        break
                    evidence = found["value"]
                    if not available(evidence, req["authorization_scope"], req["observed_at"]):
                        reason = "retrieval_scope_or_time_rejected"
                        emit("retrieval", "rejected", reason)
                    else:
                        emit("retrieval", "ok", "authorized_evidence", output=evidence)
                        history.append(evidence)
                        continue
            else:
                checked = call("validation", domain.validate, (obs, value["action"]))
                if checked["ok"] and checked["value"] is True:
                    if cancelled() or time.monotonic() >= until:
                        reason = "cancelled" if cancelled() else "deadline"
                        break
                    return finish("proposed", value["action"], "independently_validated")
                reason = checked.get("reason", "domain_rejected")
                emit("validation", "rejected", reason)
            failures += 1
            if failures > policy["retries"]:
                break
        if reason in {"cancelled", "deadline"}:
            return finish("error", None, reason)
        if policy["fallback"] == "domain-v1":
            emit("validation", "rejected", reason)
            fallback = call("fallback", domain.fallback, (obs,))
            if fallback["ok"]:
                checked = call("validation", domain.validate, (obs, fallback["value"]))
                if checked["ok"] and checked["value"] is True and not cancelled() and time.monotonic() < until:
                    return finish("fallback", fallback["value"], reason)
            reason = "no_feasible_fallback"
        return finish("abstain", None, reason)
