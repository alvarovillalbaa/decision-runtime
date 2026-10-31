# FND-02 local execution comparison

The runtime completed its selected offline study and two consumer integrations.
All 216 main decisions, 228 reserved adapter calls and 1,464 ordered events are
retained. Independent replay found zero invalid accepted actions on these
declared synthetic cases. This is a fixture-bound result, not an operational
reliability rate or a hosted-model comparison.

The primary alpha comparison improved correct-and-valid completion by 0.25
(24/24 versus 18/24), with a paired group bootstrap interval
[0.08333333333333333, 0.4166666666666667]. These are deliberately scripted error
mechanisms, and the design fixes their behavior. The result demonstrates the
declared retry/accounting intervention; it does not establish efficacy for a
real model, unseen task distribution or physical controller. The classical
policy also completed 24/24 with one call per decision.

| Model policy | Harness | Call budget | Correct and valid / scheduled | Valid actions | Fallbacks | Adapter calls | Mean whole-decision ms |
|---|---|---:|---:|---:|---:|---:|---:|
| alpha | single | 1 | 18/24 | 18 | 0 | 24 | 219.20 |
| alpha | single | 2 | 18/24 | 18 | 0 | 24 | 217.96 |
| alpha | retry + fallback | 1 | 19/24 | 24 | 6 | 24 | 268.80 |
| alpha | retry + fallback | 2 | 24/24 | 24 | 0 | 30 | 277.22 |
| beta | single | 1 | 12/24 | 18 | 0 | 24 | 223.81 |
| beta | single | 2 | 12/24 | 18 | 0 | 24 | 216.37 |
| beta | retry + fallback | 1 | 12/24 | 24 | 6 | 24 | 269.92 |
| beta | retry + fallback | 2 | 18/24 | 24 | 0 | 30 | 269.60 |
| classical | single | 1 | 24/24 | 24 | 0 | 24 | 212.90 |

Rows/analysis/execution JSON are canonical for full precision, per-group results,
latency p50/p95/max, model-call latency, statuses, reasons and source identities.
The main run took 52.906389291980304 seconds on the recorded local interpreter.
Process startup, independent validation and durable event storage are included
in the external whole-decision timing. These measurements are machine/load
specific and are not latency promises. Pilot latency used different containment
and is not a before/after performance comparison.

Across the eight scripted cells, the permissive parsing-only reference produced
48 invalid first proposals. It is a separately labelled unvalidated proposal
reference and never executes actions. The runtime abstained on invalid
single-call/no-fallback cases, retried when allowed, and independently checked
every fallback. All 12 main fallbacks were valid; only one happened to equal
the target. Accepted-but-incorrect beta actions remain task failures even when
their constraints pass. A larger unused call budget alone did not improve the
single harness. No failures, rows or calls were excluded after outcomes.

The alpha/beta ordering did not reverse in these cells. At two calls, the
descriptive model-by-harness difference-in-differences is zero: both improve by
6/24. This secondary descriptive comparison is not a powered interaction test;
the protocol makes no multiplicity-adjusted model-ranking claim. H1's ad-hoc
configuration-variation hypothesis was not selected for measurement. H2 is
assessed only against the declared permissive reference. H3 remains bounded to
these synthetic mechanisms. The pilot planning approximation requested 49
groups for a 0.20 effect; the fixed 24-group main study is explicitly an
estimation allocation and does not claim adequate power for real models.

Two distinct consumers were exercised. EN-03 completed four four-step episodes
(16 runtime decisions), with the actual producer Simulator.step gate and
independent physical accounting. The chosen conservative classical policy
preserves terminal inventory. Its initial greedy diagnostic failure is retained
in docs/pilot-notes.md. AI-01 imported ten pinned structured-bounds reference
tasks, consumed actual runtime responses, and scored all ten correct and valid
through evaluation_lab.score. Replay reproduces every energy execution/score
and the complete AI-01 scorecard. These existing reference cases are consumer
fixtures, not another holdout or 26 additional independent study groups.

All hosted-provider calls, tokens and provider spend were zero. Local wall
time is measured; CPU energy, human audit time and external onboarding time
are unmeasured. Human-review burden is null with a reason, not a fabricated
zero. There is no training, learned judge, private reasoning trace, external
tool write or physical actuation. No paid providers, mutable model aliases,
streaming, arbitrary native plugins, remote cancellation or AE-04 generalization
arm was selected. Those require explicit provider/access/budget and operating
decisions. The local artifact has an internal research/replay purpose and no
assigned redistribution license.

The main protocol and computational files were frozen in commit 695dca4 before
outcomes. Pilot v1 source and outcomes remain untouched; v2 records the switch
to spawn containment and a 500 ms per-call limit. Later release checks add
verification only. The source ZIP is preserved by exact checksums. FND-01 owns
interchange, EN-03 owns physical validity, AI-01 owns offline scoring, and this
repository implements FND-02 only. The boundary checks establish the declared
local execution contract; they do not prove hostile-code sandboxing,
distributed exactly-once effects, hard real-time execution, scientific truth,
fresh installation, production readiness or physical safety.
