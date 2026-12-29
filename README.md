# decision-runtime

<!-- project-family:start -->
> **Project family:** [Engineering Research](https://github.com/alvarovillalbaa#engineering-research) · **Area:** Foundations
<!-- project-family:end -->

Last updated: 2026-11-16

FND-02 v0.1.0: bounded local decisions, independent domain validation, durable
attempt accounting and deterministic replay. The original
[spec](docs/specs/FND-02-decision-runtime.md) defines the release requirements.

Only synthetic offline decisions are enabled. No model credentials, service,
database, hosted provider or physical actuation is required.

The opt-in [bound-journal checker](successors/bound-journal-v1/README.md) adds
strict archived-response/artifact consistency and bounded reference checks.
Its [migration note](docs/bound-journal-v1.md) preserves the original runtime,
verifier and first outcomes; existing consumers are not automatically migrated.

Requires Python 3.11+ on POSIX and `research-contracts==0.1.0`. In an existing
compatible environment, without installing into a shared interpreter:

```sh
PYTHONPATH=src:../research-contracts/src python -m decision_runtime demo /tmp/fnd02-demo
PYTHONPATH=src:../research-contracts/src python -m decision_runtime verify /tmp/fnd02-demo
PYTHONPATH=src:../research-contracts/src python -m unittest discover -s tests/unit -v
PYTHONPATH=src:../research-contracts/src python experiments/study.py replay
```

Use an empty, task-owned demo directory; requests bind a fresh deadline, so a
changed request with the same operation identity is rejected. The demo returns
a numeric action. `--policy mock-invalid` demonstrates independently validated
fallback. The [execution contract](docs/runtime.md) defines supported policies,
plugins, persistence, containment, cancellation, redaction and proof limits.
Domain actions remain proposals requiring a separate simulator/execution gate.

The optional [consumer runner](scripts/consumers.py) requires the exact clean
EN-03 and AI-01 producer revisions in [provenance](docs/consumer-provenance.json):

```sh
PYTHONPATH=src:../research-contracts/src:../energy-orchestration/src:../evaluation-lab/src python scripts/consumers.py replay
```

Neither producer is imported by the runtime package. EN-03 executes the actions
and checks physical accounting; AI-01 scores the imported runtime results.
The [protocol](experiments/protocol.json), [pilot notes](docs/pilot-notes.md),
comparison artifacts under reports/, and release evidence record the full
chosen scope. Main execution refuses changed/uncommitted frozen inputs and
existing outcomes. A replay never creates new independent samples.

Two scripted error mechanisms and a classical policy enable the complete
offline comparison. They are not hosted models. Paid providers, training,
untrusted native plugins, flight control and physical/production deployment
require separate selection and evidence. No redistribution license is assigned.

[References](REFERENCES.md) · [Sources](SOURCES.md) · [Evidence limits](GAPS.md)
