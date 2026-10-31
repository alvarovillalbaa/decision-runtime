# FND-02 release evidence

This is the next ready enabling specification after the existing EN-03 and
AI-01 releases. Only decision-runtime is implemented here. The selected scope
is the specification's initial offline runtime: local mock/scripted/classical
policies, bounded tools, independent validation, fault fixtures, two actual
consumer integrations and a frozen comparison report. Hosted-provider selection
and spend remain open decisions allowed by the source's resource condition.

| Source requirement | Authoritative evidence |
|---|---|
| R01, T01: immutable interfaces and factors | FND-01 package pin; schemas/README.md; configuration and runtime source seals; exact request/config/observation/experiment refs on every event |
| R02: authority and information boundaries | Tests reject denied/malformed tools, future/cross-scope observations and retrieval, constraint changes, root and journal symlink escapes; docs/runtime.md states the trusted-plugin limit |
| R03: complete accounting | Durable pre-call reservations; counted errors/retries/timeouts; 216 scheduled/attempted main rows, zero unattempted, 228 calls; reconciled journals and original pilot |
| R04, T04: independent feasibility/fallback | Numeric and producer-owned EN-03 validators; explicit infeasible fallback abstention; no accepted invalid actions in declared tests/study |
| R05: idempotency | Duplicate return and conflicting-request tests; recovery retains reservation and never reissues; concurrent identity lock fixture |
| R06, T03: bounded termination | Hung adapter/tool, in-flight cancellation, late-valid-response and expired-deadline tests; spawn workers terminate/join/kill and watch parent lifetime |
| R07: reproducibility limits | Exact local implementation/capability manifests; mutable alias capability rejected before execution; all hosted/version-uncertain arms explicitly excluded |
| R08, T02: offline adapters and replay | Credential-free CLI; mock/scripted/classical source; complete local proposal/accounting replay and imported AI-01 scorecard |
| T05: provider capability/access plan | Only local adapters selected, zero spend. Paid provider families, licensing, operating budget and Jev identity remain unselected; no provider-readiness claim |
| T06: both consumers and frozen study | scripts/consumers.py; producer revisions; 16 EN-03 decisions and 10 AI-01 scored outcomes; committed 24-group/9-cell protocol and all original rows |
| T07: standalone release/report | README quickstart; reports/research.md; full machine analysis and ledgers; isolated export receipt; local source archive and release manifest |

Verification uses the existing Python 3.12.14 interpreter and validator
dependencies read-only. No dependency, database, service, build environment,
CI/CD, infrastructure, production setting or automation state was changed.
The complete commands are:

```sh
PYTHONPATH=src:../research-contracts/src python -m unittest discover -s tests/unit -v
PYTHONPATH=src:../research-contracts/src python experiments/study.py replay
PYTHONPATH=src:../research-contracts/src:../energy-orchestration/src:../evaluation-lab/src python scripts/consumers.py replay
python scripts/verify_release.py --contracts-src ../research-contracts/src --receipt docs/clean-export.json
git diff --check main
```

The isolated export check imports decision-runtime from a gitless committed
source export in Python isolated mode with networking disabled. It explicitly
uses the existing FND-01 source and installed validator dependencies and proves
no fresh wheel/venv installation. The selected FND-02 completion definition
requires reproducible execution and consumer integrations; it has no separate
fresh-install gate. Do not transfer AI-01's earlier storage exception to this
task. Storage Guard measured 19.4 GiB free versus the 30.1 GiB reserve-plus-estimate
threshold; no installation, large worktree, database or build was attempted.
Temporary demo/export directories are task-owned and removed after checks.

Research conclusions and containment limits are in reports/research.md and
docs/runtime.md. The private repository and PR #1 are published, and the PR is
merged. docs/publication.md records the accepted head and verified merge SHA.
The source distribution is tagged v0.1.0-source.1. There are no configured
hosted checks; local isolated proof remains distinct from hosted CI.
