# FND-02 — Decision runtime

**Proposed repository:** `decision-runtime`  
**Status:** specification v0.1.0; runtime and experiments unexecuted.  
**Source relationship:** enabling project for the source's [comparison of decision models and harnesses](https://app.notion.com/p/402a1ee8bd068049accae3dcf68095ae). “Jev” is unresolved; no provider capability is assumed.

## 1. Problem and independent value

Domain studies need to compare policies without coupling physics, scoring, and data access to one model SDK or agent framework. Otherwise a result attributed to a model may actually come from a better tool set, extra retrieval, a retry policy, privileged future information, or more human intervention.

Deliver an auditable executor for bounded decisions. It accepts a domain observation and permitted action space, runs a frozen provider/model/harness configuration, validates the proposed response, and emits a trace. The independent user is an AI or controls team running comparative decision experiments. Its useful standalone output is reproducible execution and accounting, not an assertion that an LLM is the best controller.

## 2. Research questions and hypotheses

**RQ1:** How much observed quality variation comes from model choice, harness policy, budget, tools, or domain scenario? **RQ2:** Can a common runtime preserve those experimental boundaries while supporting heterogeneous domains? **RQ3:** What are the cost and latency of independent validation, bounded retries, and fallback?

**H1, proposed:** A frozen, explicit harness policy reduces unexplained between-run configuration variation relative to ad hoc scripts. Test manifest completeness and protocol deviations, not just answer quality. **H2, proposed:** Independent domain validation and bounded fallback reduce invalid accepted actions versus parsing-only execution, at a measurable latency and task-success tradeoff. **H3, proposed:** Model rankings can change across harness/budget conditions; the study tests this interaction rather than assuming a universal ordering.

## 3. Scope

In scope: provider adapters, mock/classical adapters, harness definitions, capability declarations, budget accounting, tool allowlists, sandboxed execution, observation snapshots, response validation, fallback routing, cancellation, trace export, and replay where the underlying system permits it.

Out of scope: low-level flight stabilization, direct grid actuation, universal real-time guarantees, model training infrastructure, a mandatory multi-agent system, unrestricted tool execution, or a hidden chain-of-thought recorder. Physical controllers and domain simulators remain outside the runtime and own their actual constraints.

The initial implementation targets offline simulation and benchmark replay. It must be useful with a deterministic mock and a classical policy before any paid provider integration exists.

## 4. Architecture and contracts

```mermaid
flowchart TD
    O["Observation and frozen policy"] --> H["Harness executor"]
    H --> A["Provider or classical adapter"]
    A --> V["Schema and domain validator"]
    V -->|accepted| P["Proposed action"]
    V -->|rejected| F["Bounded fallback"]
    F -->|revalidate| V
    H --> T["Trace and resource ledger"]
    V --> T
    F --> T
```

The harness owns allowed transitions; an adapter owns provider-specific serialization and usage extraction; the domain owns feasibility and task scoring. Tool requests pass an independent authorization layer. Every repaired or fallback action is revalidated against the current observation, authorized scope, domain constraints, and remaining budget. If no feasible fallback exists within the deadline, return abstain or error with the domain-defined no-action or controlled-stop outcome; never mark an unchecked fallback as accepted. A model response cannot add permissions or change the policy manifest.

Inputs use the FND-01 decision-request schema: request/run identity, observation and evidence references, action-space schema, constraints, deadline, tool policy, budget, and versions. Output uses decision-response and trace-event schemas. `proposed`, `abstain`, `fallback`, and `error` are distinct statuses. Output carries a short observable rationale/evidence reference if relevant, without requiring private reasoning.

## 5. Adapter and harness capabilities

An adapter declares supported input/output modalities, structured-output behavior, streaming, cancellation behavior, tool-call representation, usage availability, effective model identifier, and known reproducibility limits. Unsupported capabilities produce a clear configuration error before a study starts. A model without native structured output may use a bounded parser, but that parser is part of the experimental arm and its failures count.

A harness definition includes prompt template/version, planning policy, number of calls, permitted tools, retrieval policy, memory policy, retry budget, stopping rule, parser, validation policy, and fallback route. Suggested initial arms are a single bounded decision, a tool-using plan/execute policy, and a deterministic solver policy. These are study candidates; a framework's brand name does not define an arm completely.

Keep model, harness, memory, tools, and budget as separate axes. Capabilities may make some combinations impossible; record structural exclusions before execution and avoid pretending the matrix is fully crossed when it is not.

## 6. Requirements

| ID | Requirement | Test evidence |
|---|---|---|
| FND-02-R01 | A run binds immutable model/harness/tool/data/budget manifests | Trace points to exact digests and effective identifiers |
| FND-02-R02 | Runtime never expands requested authority or information access | Denied tool, cross-scope retrieval, and future-data fixtures are rejected |
| FND-02-R03 | All calls, retries, timeouts, parsing failures, and fallbacks count | Full attempt ledger reconciles with result counts and budget |
| FND-02-R04 | Domain feasibility is checked independently of model text | Invalid numeric actions rejected even when response claims validity |
| FND-02-R05 | Duplicate requests do not repeat side effects | Idempotency fixture preserves one operation identity |
| FND-02-R06 | Cancellation and deadlines have defined terminal states | Hung adapter/tool and late response tests produce bounded failure |
| FND-02-R07 | Models without exact revision/replay guarantees disclose limits | Result card identifies alias/version uncertainty |
| FND-02-R08 | Mock and classical policies work without network credentials | Offline fixture run and imported trace evaluation succeed |

## 7. Experimental design

Begin with synthetic tasks that isolate parser failure, malformed tools, stale observations, invalid actions, repeated requests, budget exhaustion, unreachable providers, cancellation, and rejected retrieval. Then use a frozen EN-03 dispatch fixture and an AI-01 benchmark task family. An AE-04 fleet-planning integration is a later generalization test; no claim of flight-control suitability follows from runtime success.

For quality comparisons, select at least two accessible model families and two fully described harness policies if resources allow. Pilot first. Run paired scenarios under equal allowed information; predeclare budget regimes and repetitions. Report configuration exclusions and treat model-version changes as new arms. Keep perfect-foresight or unrestricted-tool policies separate as research bounds.

Measure valid-action rate, independently scored task success, failure type, fallback rate, elapsed latency distribution, token/tool usage, actual cost where applicable, and human-review burden. Separate model-call latency from whole-decision latency. Validation pass rate does not measure task utility; task success cannot erase constraint violations.

Use scenario/task family as the independent unit with nested stochastic repetitions. Analyze paired outcomes and model × harness interactions with a preregistered method suited to metric type. If the design is underpowered for interactions, state that rather than ranking every cell. Use confidence intervals and budget-quality curves. Exact sample counts follow pilot variance and the decision-relevant effect; they are not implied by a demo's fixture count.

## 8. Reliability and observability

Every stage emits a sequence number, timestamp, input/output references, status, and resource delta. Redaction and retention are part of the run configuration. Replay distinguishes deterministic local policy replay from archived provider-response replay and fresh hosted-model reruns. Only the first two can support exact behavior assertions when the external provider is not deterministic.

Crash recovery must preserve the ledger before resuming. A run resumed after a provider or dataset revision changes becomes a new run or a clearly marked deviation. Bounded retries cannot reset the budget. Error messages must avoid leaking credentials or private payloads.

The [NIST Generative AI Profile](https://www.nist.gov/publications/artificial-intelligence-risk-management-framework-generative-artificial-intelligence) is a supporting reference for systematic risk evaluation. The controls and acceptance thresholds here are proposed engineering requirements; the runtime does not claim a NIST certification.

## 9. Dependencies and cross-use

FND-01 is the only required portfolio package dependency. Domain validators and adapters are plugins implementing stable interfaces. AI-01 scores exported traces offline; the runtime does not import the evaluator as a requirement. AI-05 may supply context/memory artifacts; AI-02 may assess evidence; AI-04 may specify an oversight arm. Those are optional study integrations, pinned separately.

EN-03 and AE-04 supply observations and score accepted actions in their simulators. AI-03 supplies versioned tasks and feedback data. Consumer reports may inform a new runtime release, but no cyclic package dependency is introduced.

## 10. Backlog and completion

| Task | Deliverable | Gate |
|---|---|---|
| FND-02-T01 | Frozen request/response/trace interface and capability manifest | Contract review |
| FND-02-T02 | Offline mock and classical adapters with deterministic replay | No credentials required |
| FND-02-T03 | Harness interpreter, budget, cancellation, tool authorization | Fault fixtures pass |
| FND-02-T04 | Independent validation and bounded fallback integration | Invalid actions never accepted in the declared fixtures |
| FND-02-T05 | Selected provider adapters with exact capabilities and limitations | Pilot access and cost plan |
| FND-02-T06 | EN-03 and AI-01 integrations; frozen model/harness study | Protocol and held-out tasks |
| FND-02-T07 | Reproducible comparison report and standalone release | Complete ledger, limitations, consumer quickstart |

Repository layout: `src/adapters/`, `src/harnesses/`, `src/policies/`, `src/trace/`, `schemas/`, `fixtures/`, `configs/`, `tests/faults/`, `experiments/`, and `reports/`.

Research completion requires a working baseline, an auditable ledger, demonstrated boundary enforcement on declared fixtures, two distinct consumer integrations, and a report covering all chosen comparison arms and failures. It does not require an LLM to beat the classical policy. Provider selection, “Jev” identity, supported licensing, operating budgets, and actual maintainers remain open decisions.
