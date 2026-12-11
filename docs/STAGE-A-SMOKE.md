# Stage A smoke protocol

This fixture covers one repository-owned synthetic receipt. Register the fixture in a new SQLite database and verify the stored identity. The fixture can exercise a held gate. Commands use its declared assumptions.

The run checks the production-shaped entry points on fixture inputs. Historical benchmark JSON stays archived and available for comparison. This smoke command uses no external training dataset.

```sh
python -m registry.cli --db runtime/stage-a-smoke.sqlite register reports/fixture.json
python -m registry.cli --db runtime/stage-a-smoke.sqlite verify reports/fixture.json
```
