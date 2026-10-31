"""Small synthetic task and portable request authoring, shared by CLI and tests."""

from datetime import datetime, timedelta, timezone
import math

from .policies import harness
from .runtime import configuration
from .trace import artifact


class NumericDomain:
    version = "numeric-domain-v1"
    action_space = "bounded-number-v1"

    def constraints(self, obs):
        return [{"constraint_id": "minimum", "operator": "ge", "threshold": obs["minimum"], "unit": "1"},
                {"constraint_id": "maximum", "operator": "le", "threshold": obs["maximum"], "unit": "1"}]

    def validate(self, obs, action):
        return (isinstance(action, dict) and set(action) == {"action"}
                and type(action["action"]) in (int, float) and math.isfinite(action["action"])
                and obs["minimum"] <= action["action"] <= obs["maximum"])

    def propose(self, obs):
        return {"action": obs["target"]}

    def fallback(self, obs):
        return {"action": obs["minimum"]}


def observation(target=2, **extra):
    return {"scope": "synthetic-site", "observed_at": "2026-01-01T00:00:00Z",
            "available_at": "2026-01-01T00:00:00Z", "evidence_class": "synthetic_fixture",
            "minimum": 0, "maximum": 5, "target": target, **extra}


def prepare(root, adapter, domain=None, *, obs=None, policy=None, budget=None, tools=None,
            identity="fixture", protocol=None, revision="fixture-0.1.0", stage="fixture"):
    domain, tools = domain or NumericDomain(), tools or {}
    obs = obs or observation()
    policy = policy or harness()
    budget = budget or {"max_model_calls": 4, "max_tool_calls": 2, "max_input_tokens": 0,
                        "max_output_tokens": 0, "max_wall_time_ms": 2000,
                        "max_spend": {"amount": 0, "currency": "EUR"}}
    config = configuration(adapter, domain, tools, policy, budget)
    config_ref = artifact(root, config)
    obs_ref = artifact(root, obs)
    envelope = {"schema_version": "0.1.0", "artifact_id": obs_ref["artifact_id"], "project_id": "FND-02",
                "artifact_type": "observation", "producer_version": "0.1.0",
                "payload_path": obs_ref["locator"], "payload_sha256": obs_ref["sha256"],
                "payload_schema": domain.action_space, "evidence_class": "synthetic_fixture",
                "units": {"value": "1"}, "provenance": {"source_refs": ["internal-synthetic-fixture"],
                    "created_at": obs["observed_at"], "producer_revision": revision, "parent_artifact_ids": []},
                "limitations": ["Synthetic offline task; no physical or hosted-model evidence."]}
    envelope_ref = artifact(root, envelope, scope="manifest")
    protocol_ref = artifact(root, protocol or {"version": "fixture-v1", "study": "conformance-only"})
    lock_ref = artifact(root, {"research-contracts": "0.1.0", "runtime": "0.1.0"})
    experiment = {"schema_version": "0.1.0", "experiment_id": "experiment:" + identity, "project_id": "FND-02",
        "study_stage": stage, "protocol_id": "protocol:" + identity, "protocol_sha256": protocol_ref["sha256"],
        "code_revision": revision, "dependency_lock_sha256": lock_ref["sha256"],
        "input_artifacts": [obs_ref, protocol_ref, lock_ref], "input_manifests": [envelope_ref],
        "arms": [{"arm_id": "arm:" + identity, "kind": "mock" if adapter.name.startswith("scripted") else "classical",
                  "configuration_ref": config_ref["locator"], "configuration_sha256": config_ref["sha256"],
                  "model_identifier": adapter.name, "harness_identifier": policy["version"], "budget": budget}],
        "scenario_ids": [identity], "seed_policy": "Frozen synthetic case; no stochastic repetitions.",
        "repetitions_per_scenario": 1, "independent_unit": "Synthetic source group, not turn or attempt.",
        "split_policy": "Disjoint pilot/main groups; no training.",
        "metrics": [{"metric_id": "valid-action", "definition": "Independent domain validator accepts the final action.",
            "unit": "1", "direction": "maximize", "denominator": "All scheduled cases including failures.",
            "aggregation": "Paired group means."}], "primary_metric_id": "valid-action",
        "failure_policy": "Retain every attempt; abstain/error remain in scheduled denominator.",
        "analysis_plan": "See bound protocol; no population reliability claim.",
        "stopping_rule": "Execute fixed schedule once without outcome-based stopping.",
        "limitations": ["Synthetic local policies; no hosted-model ranking or physical validation."]}
    experiment_ref = artifact(root, experiment, scope="manifest")
    experiment_ref["artifact_id"] = experiment["experiment_id"]
    request = {"schema_version": "0.1.0", "request_id": "request:" + identity, "run_id": "run:" + identity,
        "project_id": "FND-02", "experiment_ref": experiment_ref, "arm_id": "arm:" + identity,
        "observed_at": obs["observed_at"], "deadline": (datetime.now(timezone.utc) + timedelta(seconds=60)).isoformat(),
        "observation": obs_ref, "action_space_id": domain.action_space, "constraints": domain.constraints(obs),
        "allowed_tools": list(policy["permitted_tools"]), "budget": budget,
        "harness_version": policy["version"], "validator_version": domain.version,
        "authorization_scope": "synthetic-site", "execution_mode": "offline_simulation"}
    bindings = {"protocol": protocol_ref, "dependency_lock": lock_ref}
    return request, config, bindings
