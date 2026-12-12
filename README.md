# Experiment Evidence Registry

## Problem

Turn saved experiment summaries into release gates that can be traced back to exact report and policy bytes. The dashboard shows completed checks and holds, including real cases where a headline model metric improved while another operational criterion failed.

## Decision

Release when all project gates pass. Policy v2 uses conservative uncertainty bounds where benchmark intervals exist and checks the credit model against its comparable prior release. The generated source records identify each benchmark path and its LF-normalized SHA-256.

## Stage B5 signed decisions

| Benchmark | Policy v2 |
| --- | --- |
| LendingClub scorecard | Pass |
| Retail forecasting | Pass |
| C-MAPSS FD001 | Pass |
| Delivery SLA predecessor | Pass |
| Transaction fraud | Hold |
| DocuMind reranker | Hold |

The newer fraud cost point moved from 65 units above the default to 75 below it. Its upper paired confidence bound still permits increased cost, so the promotion decision is a hold. DocuMind's dense retrieval passed its floor. The reranker stayed on hold because the paired interval allows a lower Hit@3. The two-year retail study passed the simulated service floor under the deployed validation buffer, with its stock trade-off visible in the source study.

[Frozen policy v2](reports/policy-v2.json) · [Generated observed inputs](reports/stage-b5-2026-12-12/observed) · [Signed receipts](reports/stage-b5-2026-12-12/signed-receipts.json) · [Run and hash receipt](reports/stage-b5-2026-12-12/run.json)

Install `requirements-signing-lock.txt` to use signed operations. The evaluation key stays in the operator's local key directory. Its public counterpart verifies the canonical receipt, including the evidence hash, policy hash and gate result. A valid signature establishes integrity under that key. Benchmark quality depends on the input reports and their evaluation design. [Evaluation public key](reports/stage-b5-signing-key.pub.pem)

The reusable `registry-gate` action adapts saved JSON, registers a signed receipt in an isolated temporary ledger and verifies it. Strict promotion exits with code 2 on any hold. Audit mode checks an explicitly expected decision for an experiment that the portfolio keeps visible. The synthetic weak-bound fixture verifies strict failure.

## What did not work

Three v1 releases were held. The earlier forecast missed the service floor, the earlier fraud threshold exceeded its cost cap, and the original DocuMind reranker missed its Hit@3 gate. These are historical v1 receipts.

## Limitations

The registry v1 reads earlier forecasts and fraud results and evaluates illustrative point gates. It reports rule outcomes for exact evidence bytes. A database administrator can modify local storage.

## Reproduce in three commands

Use Python 3.11 from this directory.

```powershell
python -m pip install --require-hashes -r requirements-lock.txt
python -m registry.cli register reports/fixture.json
python -m uvicorn registry.api:app --host 127.0.0.1 --port 8102
```

The [dashboard](http://127.0.0.1:8102/) displays the policy and result for the synthetic fixture. The [API tester](http://127.0.0.1:8102/docs) exposes the read-only receipt list.

To load the locally observed portfolio evidence, run the following in PowerShell.

```powershell
Get-ChildItem reports/observed/*.json | ForEach-Object {
    python -m registry.cli register $_.FullName
}
```

## Gate and receipt contract

- Declare project, run, evidence basis and finite numeric metrics in a small JSON report.
- Keep minimum and maximum thresholds in a separate JSON policy. Missing metrics hold the release.
- An append-only SQLite receipt binds the exact SHA-256s of both files. Repeat registration is idempotent. Reusing a project/run identity for modified evidence or thresholds triggers an error.
- `register --require-pass` exits with status 2 on a held gate. `verify` exits with status 2 on a missing or changed receipt.
- The API opens SQLite read-only. A local database administrator still controls the file. Production provenance would require restricted write access, backups and externally signed or retained audit logs.

The gate values demonstrate deployment review mechanics. They do not replace domain approval. The [observed inputs](reports/observed) are aggregate projections of saved portfolio runs, and the [registry results](reports/registry-evaluation.json) record duplicate and tamper checks.

```powershell
python -m pip install --require-hashes -r requirements-lock.txt
python -m pytest -q
```

## Data licences

The fixture is repository-authored synthetic data. The observed aggregates cite their underlying sources. Use the respective publisher terms for source data. MIT applies to the registry code. [Source inventory](reports/provenance.json)

## AI assistance

Development, tests and documentation were prepared with Codex assistance. The observed receipts are anchored in saved outputs. Synthetic inputs are labelled.

The Docker build recipe loads the observed example receipts at image build time. After building the image, bind port 8102 to loopback for a local container demo.

## Results

| Historical policy v1 result | Count |
| --- | ---: |
| Observed reports | 6 |
| Passed | 3 |
| Held | 3 |

The gate checks use point metrics. [Registry evaluation](reports/registry-evaluation.json)

## Evidence index

[Historical evaluation and published inputs](reports) · [Stage A smoke protocol](docs/STAGE-A-SMOKE.md).

[Stage A smoke protocol](docs/STAGE-A-SMOKE.md) · [Learning notes](docs/LEARN/stage-a.md).
