# Stage B5 learning notes

The registry now computes inputs from saved reports, applies interval bounds and a comparable release regression, and signs each v2 receipt. Expected experimental holds can be audited in CI while strict promotion blocks them.

## Interview questions

1. **Why gate on the bound?** A positive point claim can coexist with an interval that crosses the operating limit. Bound checks preserve that uncertainty in the release decision.
2. **What does signing prove?** The designated key signed the canonical receipt. It binds the decision to the report and policy digests, without independently validating the experiment.
3. **Why compare only comparable releases?** A metric calculated on changed cohorts can move because of the cohort. Credit uses the same historical holdout for both scorecard releases.

## Break-it exercises

Change the stored threshold in a signed receipt and verify the signature fails. Remove an interval and observe the missing gate. Run strict mode against the weak-bound fixture and check exit code 2.

## Whiteboard sketch

```text
Saved benchmark → adapter → normalized source digest
Frozen policy → interval and regression checks
Evidence + policy hashes → append-only SQLite receipt
Ed25519 signature → public-key verification
CI → promotion failure or expected audit disposition
```
