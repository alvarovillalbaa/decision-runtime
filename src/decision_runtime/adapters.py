"""Credential-free scripted and specialist policies. No provider SDKs."""

import time


CAPABILITIES = {
    "modalities": ["json"], "structured_output": True, "streaming": False,
    "cancellation": "local_process_termination", "tool_calls": "one_json_request_per_turn",
    "usage": "exact_zero_tokens_and_zero_provider_cost",
    "revision": "local-source-digest", "replay": "deterministic_local_policy",
    "limitations": ["synthetic local policies; no hosted model or remote cancellation evidence"],
}


class Classical:
    name = "classical-v1"
    capabilities = CAPABILITIES

    def __init__(self, propose):
        self.propose = propose

    def decide(self, observation, history, attempt):
        return {"action": self.propose(observation)}


class Mock:
    name = "scripted-v1"
    capabilities = CAPABILITIES

    def __init__(self, script):
        self.script = script

    def decide(self, observation, history, attempt):
        item = self.script[min(attempt, len(self.script) - 1)]
        if item == "hang":
            time.sleep(3600)
        if item == "unreachable":
            raise ConnectionError("deliberately_unavailable")
        return item


class Scripted:
    """Two fixed error mechanisms; decisions use only the current observation."""

    capabilities = CAPABILITIES

    def __init__(self, family):
        if family not in {"alpha", "beta"}:
            raise ValueError("unknown_scripted_family")
        self.family = family
        self.name = "scripted-" + family + "-v1"

    def decide(self, observation, history, attempt):
        seed, target = observation["case_seed"], observation["target"]
        if attempt > 0:
            return {"action": {"action": target}}
        if seed % 4 == (0 if self.family == "alpha" else 2):
            return {"action": {"action": 999}}
        if self.family == "beta" and seed % 3 == 0:
            return {"action": {"action": (target + 1) % 6}}
        return {"action": {"action": target}}
