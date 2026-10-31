# Implement FND-02 bounded offline decision execution

Decision studies can now execute frozen local model/harness/tool/budget factors
with independent domain validation, bounded retries/fallback, cancellable
processes and durable idempotent attempt accounting. EN-03 executes the resulting
proposals in its simulator; AI-01 imports and scores the archived decisions.

Validation: 27 tests, both CLI policies and complete pilot/main replay pass
from a gitless isolated source export with networking disabled. The main study
retains all 216 decisions, 228 adapter calls and 1,464 events across 24 paired
synthetic groups and nine cells. Consumer replay covers 16 EN-03 decisions and
10 AI-01 scored tasks. No invalid action was accepted in the declared study.

These are synthetic local policies, not hosted LLMs. Provider calls/spend are
zero; hostile native-code sandboxing, remote cancellation, fresh installation,
physical validation, production deployment and hosted CI are not claimed.
See docs/release.md, docs/runtime.md, docs/clean-export-final.json and
reports/research.md for the exact gates, evidence and limits.
