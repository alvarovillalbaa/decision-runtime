# Working in decision-runtime

This repository implements FND-02 only. Read README.md and experiments/protocol.json.
FND-01 owns portable envelopes; domain plugins own feasibility and scoring.
Only local, synthetic, read-only tools are supported. Never connect to actuators,
external writes or paid providers without a separately selected execution mode.
Preserve failed attempts and original study outcomes. Freeze the protocol and
computational inputs in Git before the main study. Replays are not new samples.
Run `PYTHONPATH=src:../research-contracts/src python -m unittest discover -s tests/unit`
and `git diff --check`. Tests use T2 synthetic data and no service or database.
Respect Storage Guard; no dependency/environment installation on a failed gate.
