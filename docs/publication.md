# Publication evidence

The implementation, study, both consumers and isolated source export pass the
selected local release gates. The private repository is now
[published](https://github.com/alvarovillalbaa/decision-runtime), with the exact
source-specification baseline on main and the original verified commit history
on fnd02/release. [PR #1](https://github.com/alvarovillalbaa/decision-runtime/pull/1)
contains this single specification and is merged as
`1eb7ae7e9b5cdfa7089a314aa08f20436d2f097d`. The accepted PR head was
`78ce471d19a5d88c7a115a54fb654077f1c417d7`; GitHub reported clean mergeability,
zero check runs and zero commit statuses. There is no hosted CI configuration
or hosted CI claim. Local main was synchronized by a fast-forward after merge.

Initially the CLI could not resolve api.github.com. The GitHub connector returned 404 for
alvarovillalbaa/decision-runtime and has no repository-creation operation. The
browser's required execution tool was absent. Repository creation and direct
Git transport subsequently succeeded with the existing authorized CLI commands.
The user does not need to create the repository or approve the implementation.

Only the sanitized `fnd02/release` history is published. The original local development
branch and its initial local tag preserve an unportable failure traceback and
are archival, not outgoing publication refs. The publication branch preserves
the exact source/protocol freeze and all original outcomes; only release-check
and evidence commits are regrouped. No source or study data is rewritten.

The main-study source freeze remains commit 695dca4, before original outcomes.
The source export check is bound to ec26f08. Subsequent publication/evidence
changes alter documentation only. Preserve provider, licensing, production and
physical-use exclusions during integration and source distribution.

The final source distribution uses tag `v0.1.0-source.1`. It packages the
sanitized integrated tree and retained evidence, without .git, environments or
the archival local-only refs. The package version and FND-01 contracts remain
0.1.0; the tag identifies this publication edition.
