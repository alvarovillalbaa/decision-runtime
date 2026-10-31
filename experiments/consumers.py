"""Optional EN-03 execution and AI-01 scoring integrations, with pinned producers.

Neither producer is a dependency of the runtime library. This module imports
their declared APIs only when the separate integration command is selected.
"""

from dataclasses import asdict
import hashlib
from pathlib import Path

from energy_orchestration.model import Frame, generate, scenario_dict
from energy_orchestration.physics import Action, candidates, metrics, validate as physics_validate
from energy_orchestration.simulator import Simulator
from evaluation_lab import score, validate as validate_evaluation

from decision_runtime import Runtime
from decision_runtime.adapters import Classical
from decision_runtime.fixtures import NumericDomain, observation, prepare
from decision_runtime.trace import artifact, digest, load, write


class EnergyDomain:
    version = "en03-physics-0.1.0"
    action_space = "en03-site-bus-kW-lattice-v1"

    def constraints(self, obs):
        return [{"constraint_id": "battery-capacity", "operator": "le", "threshold": 2.0, "unit": "kWh"}]

    def validate(self, obs, action):
        try:
            return not physics_validate(Frame(**obs["current"]), obs["state"], Action(**action),
                                        final=obs["remaining"] == 1)
        except (TypeError, KeyError, ValueError):
            return False

    def propose(self, obs):
        feasible = candidates(Frame(**obs["current"]), obs["state"], final=obs["remaining"] == 1)
        # Preserve the episode's initial reserve at every step; a greedy drain
        # could otherwise leave insufficient charging power for terminal stock.
        feasible = [a for a in feasible if a.next_state >= 4]
        if not feasible:
            return {}
        return asdict(min(feasible, key=lambda a: (metrics(Frame(**obs["current"]), a)["objective"], a.next_state)))

    def fallback(self, obs):
        return self.propose(obs)


def energy_integration(root, seeds=(300, 301, 302, 303)):
    domain = EnergyDomain()
    adapter = Classical(domain.propose)
    episodes = []
    for seed in seeds:
        scenario = generate(seed, 4)
        sim = Simulator(scenario)
        responses = []
        for step in range(4):
            current = sim.observe()
            obs = {**asdict(current), "scope": "synthetic-site", "available_at": current.observed_at,
                   "evidence_class": "synthetic_fixture"}
            req, config, _ = prepare(root, adapter, domain, obs=obs, identity=f"energy-{seed}-{step}")
            response = Runtime(root).run(req, config, adapter, domain)
            if response["action"] is None:
                episodes.append({"scenario": scenario_dict(scenario), "responses": responses + [response],
                                 "executions": sim.ledger, "score": None, "failure": "controlled_stop"})
                break
            sim.step(req["request_id"], current, Action(**response["action"]))
            responses.append(response)
        else:
            episodes.append({"scenario": scenario_dict(scenario), "responses": responses,
                             "executions": sim.ledger, "score": sim.score()})
    return episodes


def evaluator_pack(root, tasks, outcomes, *, revision, protocol):
    """Translate archived runtime decisions into the AI-01 documented pack shape."""
    from decision_runtime.trace import read_ref
    # The evaluator has its own project and experiment; runtime operation IDs and
    # hashes remain in the source binding rather than impersonating AI-01 runs.
    runtime_ref = artifact(root, outcomes)
    source = artifact(root, tasks)
    dataset = {"schema_version": "0.1.0", "dataset_id": "fnd02-ai01-dataset", "project_id": "AI-01",
        "payload": source, "source_url": "urn:fnd02:synthetic-consumer", "source_version": revision,
        "accessed_on": "2026-10-31", "evidence_class": "synthetic_fixture",
        "rights": {"status": "permission_confirmed", "basis": "Internal synthetic task execution and replay; no redistribution license.",
                   "allowed_uses": ["internal-evaluation", "replay"], "redistribution": "requires_review"},
        "sensitivity": "synthetic_only", "row_count": len(tasks),
        "splits": [{"name": "fixture", "record_ids": [t["scenario_id"] for t in tasks]}],
        "split_policy": {"grouping_key": "group_id", "time_policy": "Whole groups; no training.",
                         "deduplication_policy": "Exact input hashes.", "holdout_access_policy": "Consumer fixture; no generalization claim."},
        "parent_dataset_ids": [], "limitations": ["Synthetic integration, not a new empirical model study."]}
    dataset_ref = artifact(root, dataset, scope="manifest")
    first = outcomes[0]
    experiment = read_ref(root, first["request"]["experiment_ref"])
    experiment = {**experiment, "experiment_id": "fnd02-ai01-experiment", "project_id": "AI-01",
        "input_artifacts": [source, runtime_ref], "input_manifests": [dataset_ref],
        "scenario_ids": [t["scenario_id"] for t in tasks],
        "arms": [{**experiment["arms"][0], "arm_id": "runtime-classical"}]}
    factor = {"model": {"id": "local-classical", "family": "local-classical", "version": "0.1.0"},
              "harness": {"id": "bounded", "version": "bounded-v1"},
              "tools": {"id": "none", "version": "none-v1", "allowlist": []},
              "budget": {"id": "local", "version": "v1", "wall_time_ms": 2000, "spend": 0}}
    policy = {"currency": "EUR", "rights": "internal-synthetic-only", "demonstrations": [],
              "tuning": [], "retrieval_answers": [], "judge_exemplars": []}
    rubric = {"version": "ai01-rubric-0.1.0", "mode": "deterministic"}
    sample = {"rows": [{"row_id": t["scenario_id"], "sha256": digest(t)} for t in tasks],
              "data_policy_fingerprint": digest(policy)}
    schedule, attempts, trace = [], [], []
    for t, outcome in zip(tasks, outcomes, strict=True):
        run = "ai01-" + t["scenario_id"]
        aid = run + "-a0"
        row = {"run_id": run, "scenario_id": t["scenario_id"], "arm_id": "runtime-classical", "repetition": 0}
        schedule.append(row)
        response = outcome["response"]
        attempts.append({"attempt_id": aid, "run_id": run, "attempt_index": 0, "final": True,
            "status": "success" if response["action"] is not None else "invalid_output",
            "output": response["action"], "elapsed_ms": response["usage"]["elapsed_ms"], "latency_missing_reason": None,
            **{k: response["usage"][k] for k in ["model_calls", "tool_calls", "input_tokens", "output_tokens"]},
            "costs": [{"stage": s, "amount": 0, "currency": "EUR", "price_timestamp": "2026-10-31T00:00:00Z",
                       "kind": "not_applicable", "missing_reason": None}
                      for s in ["ingestion", "retrieval", "model", "verifier", "tool", "retry"]],
            "grades": [], "measurement_kind": "observed", "started_at": "2026-10-31T00:00:00Z",
            "target_revision": revision})
        for sequence, stage in enumerate(["observation_received", "validation", "completion"]):
            trace.append({"schema_version": "0.1.0", "event_id": f"{aid}-{sequence}", "run_id": run,
                "request_id": aid, "sequence": sequence, "timestamp": "2026-10-31T00:00:00Z",
                "stage": stage, "status": "ok", "input_refs": [runtime_ref], "output_refs": [],
                "redaction": "synthetic_no_redaction_needed", "message": "Imported archived FND-02 operation; see immutable source ledger."})
    manifest = {"schema_version": "0.1.0", "scoring_version": "ai01-scorer-0.1.0", "experiment": experiment,
        "dataset": dataset, "tasks": tasks, "factors": {"runtime-classical": factor},
        "data_policy": policy, "data_policy_fingerprint": digest(policy), "rubric": rubric, "rubric_sha256": digest(rubric),
        "sample_manifest": {**sample, "sample_manifest_id": digest(sample)}, "schedule": schedule,
        "unsupported_cells": [], "bindings": first["bindings"]}
    errors = validate_evaluation(manifest, root=root)
    if errors:
        raise ValueError(errors)
    bundle = {"manifest": manifest, "attempts": attempts, "trace_events": trace}
    return bundle, score(bundle)


def ai_integration(root, tasks, revision, protocol):
    domain = NumericDomain()
    adapter = Classical(domain.propose)
    outcomes = []
    for task in tasks:
        obs = observation(**task["input"])
        req, config, bindings = prepare(root, adapter, domain, obs=obs, identity="ai-" + task["scenario_id"],
                                        revision=revision, protocol=protocol)
        result = Runtime(root).run(req, config, adapter, domain)
        outcomes.append({"request": req, "response": result, "bindings": bindings})
    bundle, scorecard = evaluator_pack(root, tasks, outcomes, revision=revision, protocol=protocol)
    write(root / "ai01-bundle.json", bundle)
    write(root / "ai01-scorecard.json", scorecard)
    return {"tasks": len(tasks), "scored_rows": len(scorecard["rows"]),
            "successful_and_valid": sum(r["successful_and_valid"] for r in scorecard["rows"])}
