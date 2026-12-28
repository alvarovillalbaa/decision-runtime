# Archived journal binding migration

Last updated: 2026-11-16

Choose the [named opt-in checker](../successors/bound-journal-v1/README.md)
before consuming an archived completion when semantic consistency between its
journal detail and immutable artifacts is required. A retained synthetic
counterexample changes the detail action to999 while leaving the referenced
completion action1 and all artifact hashes intact. Recomputing the journal
chain passes the old verifier; the new checker refuses `completion.binding`.

This is a stronger acceptance boundary, not an automatic package/runtime
upgrade. Preserve old evidence, inspect a disagreement and retain explicit
accepted corrections as new evidence. Never repair journals in place, reset
budgets, reissue uncertain work or overlay recovered stores to make replay pass.
The checker only reads the caller's existing root and prints/returns a report.
It does not execute adapters, domains, tools, workers or providers.

Exact source/input hashes bind the inspected snapshot. Strict parsing and
preflight resource/root checks cover standard nested references the existing
FND-01 verifier may read, including raw non-JSON payloads. Original accounting
and recovery/timeout exceptions remain; no new domain feasibility is inferred.
This is semantic consistency, not protection against a trusted storage owner
rewriting a mutually consistent history. Missing studies are not discovered,
and no atomic filesystem, authenticity, rights, physical or human proof is given.

All original18 source bindings and first study outcomes remain unchanged. The
new diagnostics are exposed invented T2 probes and archived replay, with zero
fresh execution calls, empirical observations or independent confirmatory units.
