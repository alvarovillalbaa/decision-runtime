# Bound archived journals

Last updated: 2026-11-16

`fnd02-bound-journal/1.0.0` is an opt-in read-only semantic-consistency checker.
The original verifier accepts a rehashed terminal journal detail claiming action
`999` while its correctly hashed completion artifact still claims `1`. This
profile rejects that disagreement. The original runtime, verifier, studies and
first outcomes remain unchanged; no worker, plugin, tool or provider is executed.

Use an existing compatible Python environment from this repository:

```sh
PYTHONPATH=src:../research-contracts/src:successors/bound-journal-v1 python -m unittest discover -s successors/bound-journal-v1/tests -q
PYTHONPATH=src:../research-contracts/src:successors/bound-journal-v1 python successors/bound-journal-v1/bound_journal.py --root reports/main/ledger
PYTHONPATH=src:../research-contracts/src:successors/bound-journal-v1 python successors/bound-journal-v1/study.py --check
```

The Python API is `bound_journal.verify_bound(explicit_existing_root)`. It
returns `valid`, stable error codes, source binding, exact relative input-file
hashes and an aggregate input hash. The CLI prints the report to stdout and
exits 0 for acceptance or 1 for refusal. It creates no input-root files.

The checker strictly parses journals and directly loaded JSON artifacts,
rejects duplicate/nonfinite JSON, checks the chain/sequence and one final
completion, binds the first request/config fingerprint, every event's
run/request identity and original references, and the exact terminal response
detail to its sole completion artifact. Standard nested references that the
pinned FND-01 verifier may read are preflighted with root/hash/resource checks,
including configuration references missing a checksum. Raw payload/config bytes
need not be JSON; manifest references are strict JSON. This is bounded coverage
of actual verifier reads, not a recursive scientific reproducibility claim.

Limits are 512 operation journals, 4,096 events per journal, 2,000,000 bytes per
file, 64,000,000 aggregate unique input bytes and 8,192 referenced artifacts.
All paths remain within the explicit root, including symlink targets. Current
inputs must not be adversarially mutated during checking; this is not an atomic
filesystem snapshot. The original verifier then retains its resource accounting
and null-action deadline/recovery exceptions.

This establishes consistency of the supplied history only. A trusted storage
owner can rewrite mutually consistent hashes and records. It cannot discover
omitted operations/studies without an external registry, prove domain validity
or truthful usage, authenticate provenance, grant permissions, or establish
physical or human validation. Accepted actions still require the domain and
execution gates described by the original [contract](../../docs/runtime.md).

[Protocol](protocol.json) and [freeze](freeze.json) bind the exposed authored T2
diagnostics and archived-only replay. The local source hash seal follows
same-team review, not a new committed preregistration or independent human
audit. The [first result](results/diagnostics.json) retains eight diagnostic
cases and checks the original main216, pilot36 and consumer26 journals.
`study.py --out NEW.json` refuses overwrites. Later computational changes require
a new version preserving these first source/input/outcome bindings.
The canonical [verification receipt](../../docs/results/2026/11-16/bound-journal-v1-verification.json)
records tests, source/input seals, original preservation and proof limits.
