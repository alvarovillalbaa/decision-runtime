"""Run/replay the optional producer integrations with explicit source pins."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))

from decision_runtime.trace import digest, load, write
from decision_runtime.verification import verify
from consumers import ai_integration, energy_integration


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["run", "replay"])
    args = parser.parse_args()
    output = ROOT / "reports/consumers"
    if args.mode == "run":
        pins = load(ROOT / "docs/consumer-provenance.json")
        for repo, pin in pins.items():
            directory = ROOT.parent / repo
            actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=directory, text=True).strip()
            dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=directory, text=True).strip()
            if actual != pin["revision"] or dirty:
                raise ValueError("producer_revision_changed:" + repo)
        if output.exists():
            raise ValueError("preserve_original_consumer_outcomes")
        output.mkdir(parents=True)
        protocol = load(ROOT / "experiments/protocol.json")
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        energy = energy_integration(output)
        write(output / "energy.json", energy)
        ai = ai_integration(output, load(ROOT / "fixtures/ai01-tasks.json"), revision, protocol)
        write(output / "receipt.json", {"energy_episodes": len(energy), "energy_decisions": sum(len(e["responses"]) for e in energy),
             "energy_controlled_stops": sum(e["score"] is None for e in energy), "AI-01": ai,
             "energy_sha256": hashlib.sha256((output / "energy.json").read_bytes()).hexdigest(),
             "ai01_bundle_sha256": hashlib.sha256((output / "ai01-bundle.json").read_bytes()).hexdigest(),
             "producers": pins, "verification": verify(output)})
    from energy_orchestration.model import scenario_from_dict
    from energy_orchestration.physics import Action
    from energy_orchestration.simulator import Simulator
    from evaluation_lab import score
    for episode in load(output / "energy.json"):
        simulator = Simulator(scenario_from_dict(episode["scenario"]))
        for execution in episode["executions"]:
            replayed = simulator.step(execution["operation_id"], simulator.observe(), Action(**execution["executed_action"]))
            if replayed != execution:
                raise ValueError("energy_execution_replay_differs")
        if episode["score"] is not None and simulator.score() != episode["score"]:
            raise ValueError("energy_score_replay_differs")
    if score(load(output / "ai01-bundle.json")) != load(output / "ai01-scorecard.json"):
        raise ValueError("evaluator_scorecard_replay_differs")
    print({"consumers": "PASS", **verify(output)})


if __name__ == "__main__":
    main()
