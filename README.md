# Experiment Evidence Registry

Turn saved experiment summaries into release gates that can be traced back to exact report and policy bytes. The dashboard shows completed checks and holds, including real cases where a headline model metric improved while another operational criterion failed.

## Run the demo

Use Python 3.11 from this directory.

```powershell
python -m pip install -r requirements.txt
python -m registry.cli register reports/fixture.json
python -m registry.cli verify reports/fixture.json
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
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Development, tests and documentation were prepared with Codex assistance. The observed receipts are anchored in saved outputs. Synthetic inputs are labelled.

The Docker build recipe loads the observed example receipts at image build time. After building the image, bind port 8102 to loopback for a local container demo.
