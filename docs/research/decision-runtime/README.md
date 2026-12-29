# Bounded decision retries

## Questions and order

1. Which scheduled tasks finish with a valid action on one attempt?
2. What changes under a bounded retry and fallback?

## Hypotheses

Working interpretation of the [study scope](../../../docs/specs/FND-02-decision-runtime.md). A retry may recover an invalid first action while increasing resource use.

## Reasoning

Counting only completed attempts hides abstentions and final errors.

## Method

Pair the two arms over all scheduled tasks, preserving every attempt. Keep the two worker configurations separate. Use the [recorded method or acceptance criteria](../../../experiments/protocol.json). This outline leaves the original protocols and thresholds unchanged.

## Evidence and status

See the [study record](../../../README.md) and [supporting references](../../../REFERENCES.md) for existing results. The local synthetic schedule cannot establish hosted reliability or authorize actuation. The next review should check the first question against the recorded assumptions before extending the comparison.
