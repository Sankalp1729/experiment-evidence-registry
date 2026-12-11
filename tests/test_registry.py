from contextlib import closing
import json
from pathlib import Path
import sqlite3

from fastapi.testclient import TestClient
import pytest

from registry.api import app
from registry.ledger import evaluate, history, register, verify

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/fixture.json"
POLICY = ROOT / "reports/policy.json"


def test_replay_integrity_and_duplicate(tmp_path):
    db = tmp_path / "ledger.sqlite"
    assert register(db, REPORT, POLICY)["status"] == "hold"
    assert register(db, REPORT, POLICY)["duplicate"]
    assert len(history(db)) == 1
    assert verify(db, REPORT, POLICY)["matches"]
    edited = tmp_path / "edited.json"
    value = json.loads(REPORT.read_text(encoding="utf-8"))
    value["metrics"]["average_precision"] = .99
    edited.write_text(json.dumps(value), encoding="utf-8")
    assert not verify(db, edited, POLICY)["matches"]
    with pytest.raises(ValueError, match="different"):
        register(db, edited, POLICY)


def test_missing_gates_and_invalid_metrics_are_not_passes():
    rows = evaluate({"present": .2}, {"present": {"op": "max", "value": .1}, "absent": {"op": "min", "value": .9}})
    assert {row["status"] for row in rows} == {"fail", "missing"}
    with pytest.raises(ValueError, match="finite"):
        evaluate({}, {"metric": {"op": "max", "value": float("inf")}})


def test_receipts_append_only(tmp_path):
    path = tmp_path / "registry.sqlite"
    register(path, REPORT, POLICY)
    with closing(sqlite3.connect(path)) as db:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            db.execute("DELETE FROM receipts")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            db.execute("UPDATE receipts SET run='edited'")


def test_ui_reads_receipts(monkeypatch, tmp_path):
    path = tmp_path / "registry.sqlite"
    monkeypatch.setenv("REGISTRY_DB", str(path))
    client = TestClient(app)
    assert client.get("/api/receipts").status_code == 503
    assert not path.exists()
    register(path, REPORT, POLICY)
    assert client.get("/api/receipts").json()[0]["status"] == "hold"
    assert "Fixture Classifier" in client.get("/").text
