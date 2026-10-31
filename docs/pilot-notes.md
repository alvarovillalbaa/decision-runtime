# Pilot decisions and limits

The exploratory v1 pilot executed 36 decisions across four synthetic source
groups and nine arms. All 38 adapter invocations and 244 trace events are
retained under reports/pilot. The paired success difference was 0.25 with a
wide [0, 0.75] bootstrap interval. Four invented groups do not establish power
for hosted models. The planning approximation returned 49 groups for a 0.20
effect. The main allocation is a bounded 24-group estimation study with no
powered superiority claim. Outcome logic is fixed before main execution.

Pilot execution.json identifies the baseline Git HEAD; it was an exploratory
dirty source execution. The exact working-tree source is preserved in
reports/pilot/source.tar.gz and its per-file digest receipt. This distinction
is explicit rather than treating baseline HEAD as the computational source.

Containment changed after the pilot: spawn workers replace fork to avoid
inheriting thread locks. The per-call timeout becomes 500 ms instead of 200 ms.
The v2 protocol records this deviation. Pilot latency is not compared with
main latency. No original outcomes or configuration artifacts were changed.

The first exploratory EN-03 integration used a greedy immediate-cost policy.
On synthetic seeds 300–303, each four-step episode drained stock too early
and reached an infeasible terminal inventory at step 3; each returned
`abstain / no_feasible_fallback`. This was a consumer-policy failure, not an
accepted invalid action. The selected classical integration now preserves the
initial reserve at every step. The original diagnostic is reproducible by
removing the reserve filter in EnergyDomain.propose; the exploratory temporary
ledgers were removed with their task-owned temporary directory. All four
episodes then completed and the ten pinned AI-01 numeric tasks scored valid
and correct. These are fixture results, not independent scientific samples.

The runtime initially failed five unit tests because its implementation seal
tried to serialize a bound policy method. The seal now hashes the callable's
source and bound state explicitly. All 20 tests passed before the main freeze.
