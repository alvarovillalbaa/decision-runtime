"""Frozen local policy comparison; paired groups, all failures, exact replay."""

import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
from importlib.metadata import version
import math
from pathlib import Path
import random
import statistics
import subprocess
import sys
import time

from decision_runtime import Runtime
from decision_runtime.adapters import Classical, Scripted
from decision_runtime.fixtures import NumericDomain, observation, prepare
from decision_runtime.policies import harness
from decision_runtime.trace import digest, encode, load, read_journal, read_ref, write
from decision_runtime.verification import verify

ROOT = Path(__file__).resolve().parents[1]


def frozen():
    seal = load(ROOT / "experiments/freeze.json")
    for name, sha in seal["files"].items():
        raw = (ROOT / name).read_bytes()
        committed = subprocess.check_output(["git", "show", "HEAD:" + name], cwd=ROOT)
        if hashlib.sha256(raw).hexdigest() != sha or hashlib.sha256(committed).hexdigest() != sha:
            raise ValueError("changed_or_uncommitted_frozen_input:" + name)
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def arms():
    return [(family, policy, calls) for family in ["alpha", "beta"]
            for policy in ["single", "retry-fallback"] for calls in [1, 2]] + [("classical", "single", 1)]


def analyze(rows, protocol):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["arm"]].append(row)
    summaries = {}
    for arm, selected in sorted(grouped.items()):
        latency = sorted(r.get("runtime_wall_ms", r["response"]["usage"]["elapsed_ms"]) for r in selected)
        summaries[arm] = {"scheduled": len(selected), "attempted": len(selected), "unattempted": 0,
            "accepted": sum(r["valid"] for r in selected), "successful_and_valid": sum(r["success"] for r in selected),
            "invalid_accepted": sum(r["response"]["action"] is not None and not r["valid"] for r in selected),
            "fallbacks": sum(r["response"]["status"] == "fallback" for r in selected),
            "statuses": dict(Counter(r["response"]["status"] for r in selected)),
            "reasons": dict(Counter(r["response"]["reason"] for r in selected)),
            "adapter_calls": sum(r["response"]["usage"]["model_calls"] for r in selected),
            "latency_ms": {"mean": statistics.mean(latency), "p50": statistics.median(latency),
                           "p95": latency[math.ceil(0.95 * len(latency)) - 1], "maximum": max(latency)},
            "model_call_ms": sum(r["model_call_ms"] for r in selected),
            "provider_spend_eur": 0, "tokens": 0, "tool_calls": 0,
            "human_review_minutes": None, "human_review_missing_reason": "No human audit commissioned for deterministic predicates."}
    control = {r["group"]: r for r in rows if r["arm"] == protocol["control"]}
    treatment = {r["group"]: r for r in rows if r["arm"] == protocol["treatment"]}
    keys = sorted(control)
    differences = [int(treatment[g]["success"]) - int(control[g]["success"]) for g in keys]
    rng = random.Random(protocol["bootstrap_seed"])
    distribution = sorted(statistics.mean(rng.choices(differences, k=len(differences)))
                          for _ in range(protocol["bootstrap_resamples"]))
    primary = {"treatment": protocol["treatment"], "control": protocol["control"],
               "independent_groups": len(keys), "paired_difference": statistics.mean(differences),
               "interval_95": [distribution[int(len(distribution) * 0.025)], distribution[int(len(distribution) * 0.975)]],
               "scope": "Finite synthetic error mechanisms; no hosted-model or population reliability inference."}
    parsing_invalid = sum(not r["parser_reference"]["valid"] for r in rows if r["family"] != "classical")
    return {"summaries": summaries, "primary": primary,
            "parsing_only_reference_invalid_proposals": parsing_invalid,
            "runtime_invalid_accepted": sum(v["invalid_accepted"] for v in summaries.values()),
            "selected_hypotheses": {"H1": "Not tested: no ad-hoc configuration-variance sampling.",
                                    "H2": "Descriptive parser-only proposal reference versus full runtime; not random assignment.",
                                    "H3": "Scripted model x harness x call-budget cells; no real-model ranking."}}


def run(stage):
    protocol = load(ROOT / "experiments/protocol.json")
    output = ROOT / "reports" / stage
    if output.exists():
        raise ValueError("preserve_original_outcomes_use_new_version")
    revision = frozen() if stage == "main" else subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    seeds = protocol[stage + "_seeds"]
    output.mkdir(parents=True)
    ledger = output / "ledger"
    ledger.mkdir()
    domain = NumericDomain()
    rows, started = [], time.monotonic()
    for seed in seeds:
        rng = random.Random(seed)
        obs = observation(rng.randint(0, 5), case_seed=seed)
        for family, policy_name, calls in arms():
            arm = f"{family}-{policy_name}-{calls}"
            adapter = Classical(domain.propose) if family == "classical" else Scripted(family)
            policy = harness(retries=1 if policy_name == "retry-fallback" else 0,
                             fallback=policy_name == "retry-fallback")
            budget = {"max_model_calls": calls, "max_tool_calls": 0, "max_input_tokens": 0,
                      "max_output_tokens": 0, "max_wall_time_ms": 2000, "max_spend": {"amount": 0, "currency": "EUR"}}
            req, config, _ = prepare(ledger, adapter, domain, obs=obs, identity=f"{stage}-{seed}-{arm}",
                policy=policy, budget=budget, protocol=protocol, revision=revision,
                stage="confirmatory" if stage == "main" else "pilot")
            # This reference is explicitly unvalidated and cannot execute an action.
            raw = adapter.decide(obs, [], 0)["action"]
            run_started = time.monotonic()
            response = Runtime(ledger).run(req, config, adapter, domain)
            runtime_wall_ms = (time.monotonic() - run_started) * 1000
            valid = response["action"] is not None and domain.validate(obs, response["action"])
            record_path = ledger / "operations" / digest([req["run_id"], req["request_id"], "decision"]) / "journal.jsonl"
            records = read_journal(record_path)
            rows.append({"group": seed, "arm": arm, "family": family,
                "request": req, "response": response, "valid": valid, "runtime_wall_ms": runtime_wall_ms,
                "success": valid and response["action"]["action"] == obs["target"],
                "model_call_ms": sum(r["detail"].get("elapsed_ms", 0) for r in records if r["event"]["stage"] == "model_call"),
                "parser_reference": {"proposal": raw, "valid": domain.validate(obs, raw),
                                     "utility": raw.get("action") == obs["target"]},
                "journal_sha256": hashlib.sha256(record_path.read_bytes()).hexdigest()})
    write(output / "rows.json", rows)
    analysis = analyze(rows, protocol)
    write(output / "analysis.json", analysis)
    write(output / "execution.json", {"source_revision": revision, "protocol_sha256": hashlib.sha256(
        (ROOT / "experiments/protocol.json").read_bytes()).hexdigest(), "wall_seconds": time.monotonic() - started,
        "rows_sha256": hashlib.sha256((output / "rows.json").read_bytes()).hexdigest(),
        "python": sys.version, "dependencies": {p: version(p) for p in ["jsonschema", "referencing", "attrs", "rpds-py"]},
        "provider_calls": 0, "provider_spend_eur": 0, "verification": verify(ledger)})
    if stage == "pilot":
        left = {r["group"]: r for r in rows if r["arm"] == protocol["control"]}
        right = {r["group"]: r for r in rows if r["arm"] == protocol["treatment"]}
        variance = statistics.variance(int(right[g]["success"]) - int(left[g]["success"]) for g in left)
        write(output / "planning.json", {"groups": len(left), "paired_variance": variance,
            "approximate_groups_for_practical_effect": math.ceil((1.96 + 0.84)**2 * variance / protocol["practical_effect"]**2),
            "main_allocation": len(protocol["main_seeds"]), "decision": "Bounded descriptive estimation; no powered superiority claim.",
            "limitations": "Four invented pilot groups cannot establish real-model power."})
    print({"stage": stage, "rows": len(rows), "primary": analysis["primary"], "verification": verify(ledger)})


def replay(stage):
    output = ROOT / "reports" / stage
    rows = load(output / "rows.json")
    protocol = load(ROOT / "experiments/protocol.json")
    domain = NumericDomain()
    for row in rows:
        req, response = row["request"], row["response"]
        obs = read_ref(output / "ledger", req["observation"])
        path = output / "ledger/operations" / digest([req["run_id"], req["request_id"], "decision"]) / "journal.jsonl"
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["journal_sha256"]:
            raise ValueError("changed_journal")
        records = read_journal(path)
        if response != records[-1]["detail"]["response"]:
            raise ValueError("changed_response")
        adapter = Classical(domain.propose) if row["family"] == "classical" else Scripted(row["family"])
        if adapter.decide(obs, [], 0)["action"] != row["parser_reference"]["proposal"]:
            raise ValueError("deterministic_policy_replay_differs")
        valid = response["action"] is not None and domain.validate(obs, response["action"])
        if valid != row["valid"] or (valid and response["action"]["action"] == obs["target"]) != row["success"]:
            raise ValueError("domain_replay_differs")
    if analyze(rows, protocol) != load(output / "analysis.json"):
        raise ValueError("analysis_replay_differs")
    print({"stage": stage, "status": "PASS", **verify(output / "ledger")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["pilot", "main", "replay"])
    args = parser.parse_args()
    if args.mode == "replay":
        replay("pilot")
        replay("main")
    else:
        run(args.mode)
