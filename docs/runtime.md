# Execution contract v0.1.0

Last updated: 2026-11-16

These are the retained 0.1.0 execution semantics. The opt-in
[bound-journal profile](bound-journal-v1.md) strengthens archived-evidence
consistency checks without changing execution, cancellation or authority.

`Runtime(root).run(request, configuration, adapter, domain, tools={}, operation="decision", cancel=...)`
accepts the immutable FND-01 0.1.0 decision request. The caller registers an
experiment and exact configuration before execution. This release requires
protocol and dependency references in experiment.input_artifacts, matched by
their digest-only bindings. Individual and linked FND-01 validation is offline.
The configuration separately seals model/capabilities, harness, tools, domain,
budget, and every runtime source module. Callables include source, closure,
default and bound-state identity. Imported domain implementations are separately
pinned by the integration provenance check. No source path is a model revision.

Supported execution modes are fixture and offline_simulation with synthetic
payloads. Requests and observations are capped at 64 KiB. Worker replies are
capped at 64 KiB and must be JSON objects containing exactly an action or a
tool request. Token and provider-cost usage are exactly zero for these local
adapters; `model_calls` counts all adapter invocations, including classical
ones. It is distinct from hosted-provider calls, which are zero. Runtime work
is not free compute: measured wall latency is retained separately.

The domain supplies version, action-space identity, declared request constraints,
`validate(observation, action)`, `propose(observation)` and
`fallback(observation)`. Numeric bounds and EN-03 site-bus physics are separate
validators. A model cannot change the action space, constraints, scope, budget,
tool registry or policy. Validity does not imply task correctness. Every
fallback is independently validated and checked against the remaining deadline.
No feasible fallback yields abstain with a null action. Cancellation/deadline
yield error; a late response cannot become an accepted action.

Harness fields are explicit: prompt/template version, planning, call ceiling,
tool allowlist, retrieval and memory policy, retry count, stop rule, parser,
validation, fallback, per-call timeout, redaction and retention. Unsupported
capabilities or policies raise before adapter invocation. This implementation
supports exact local revisions. Mutable provider aliases and native/remote
cancellation guarantees are unavailable and disclosed as exclusions. Separate
model families/harnesses/budgets remain explicit experimental axes.

Only registered synthetic read-only tools with local inline schemas are enabled;
remote schema resolution is refused. Name, arguments and remaining call budget
are checked before invocation. Returned evidence must have the same authorized
scope and an available_at no later than the observation. Unauthorized evidence
never reaches adapter history. Inputs must already be an authorized synthetic
view; scope/time checks do not discover hidden labels embedded by a dishonest
producer. No arbitrary retrieval filesystem or tool execution is exposed.

Workers use fresh POSIX Python processes. Credentials are removed from their
environment; network and filesystem operations are denied at the Python API,
with CPU/file-size limits. Timeouts/cancellation terminate and join the process,
then kill if necessary. A watchdog exits when the parent disappears. Plugins
are trusted, curated, importable Python code. This containment is not an OS
sandbox for hostile Python/native extensions, and production plugins are
unsupported. Process startup/import occurs before the Python API restrictions;
registered module imports must therefore be trusted and side-effect-free.
There is no universal real-time, physical-control or remote-cancellation claim.

Every transition has an ordered FND-01 event, UTC timestamp, exact input/output
artifact references and resource delta. The journal hash-chains its records and
fsyncs reservations before spawning a call. Synthetic responses are retained;
exceptions use stable codes, never plugin exception text or credentials. No
private reasoning is collected. The root is caller-authorized local storage;
references and operation/journal symlinks cannot escape it. Content addressing
detects accidental corruption, not adversarial rewriting by a storage owner.

Idempotency uses run/request/intended-operation identity. Exact duplicates
return the archived terminal response without executing again. Changed input
or policy with the same identity fails. A nonblocking operation lock rejects
concurrent duplicates. Recovery of an incomplete journal returns
`error / recovery_uncertain_no_reissue`, retaining all reserved calls. It never
retries uncertain work or resets budgets. A corrupted/truncated journal fails
closed for explicit operator inspection. Tool writes and external side effects
are unsupported; this is not a distributed exactly-once guarantee.

Response elapsed_ms covers the run start through terminal-response creation;
the study separately measures the complete Runtime.run duration, including
preflight and final durable serialization. Adapter latency includes worker
startup, execution and teardown. Timeout overhead is retained, never clamped;
an error may truthfully exceed the wall budget. The verifier exposes such
budget exceptions only for terminal null-action failures. Accepted main-study
responses must remain within the declared budget. Exact replay checks archived
responses/accounting and deterministic local proposals; fresh hosted reruns
are a different evidence class and are not supported here.
