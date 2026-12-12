import json
from pathlib import Path

from registry.ledger import register, verify
from registry.policy_v2 import evaluate_v2
from registry.signed import check, generate


def test_interval_hold_is_signed_and_tampering_invalidates_the_signature(tmp_path):
    private, public = tmp_path / "private.pem", tmp_path / "public.pem"
    generate(private, public)
    db = tmp_path / "ledger.sqlite"
    report = Path("reports/interval-hold-fixture.json")
    policy = Path("reports/policy-v2.json")
    result = register(db, report, policy, private)
    assert result["status"] == "hold"
    assert result["checks"][0]["value"] == .74
    assert verify(db, report, policy, public)["matches"]
    result.pop("duplicate")
    assert check(result, public)
    assert not check({**result, "status": "pass"}, public)
    assert not verify(db, report, policy)["matches"]


def test_regression_and_missing_interval_hold_explicitly():
    source = {"metrics": {"auc": .79}, "previous": {"auc": .81}}
    policy = {"delta": {"metric": "auc", "op": "delta_min", "value": -.01, "rationale": "prior release"},
              "floor": {"metric": "auc", "op": "lower_bound_min", "value": .7, "rationale": "bound"}}
    assert [row["status"] for row in evaluate_v2(source, policy)] == ["fail", "missing"]


def test_wrong_public_key_fails_verification(tmp_path):
    private, public = tmp_path / "key.pem", tmp_path / "pub.pem"
    generate(private, public)
    generate(tmp_path / "wrong.pem", tmp_path / "wrong.pub.pem")
    report, policy = Path("reports/interval-hold-fixture.json"), Path("reports/policy-v2.json")
    db = tmp_path / "db.sqlite"
    register(db, report, policy, private)
    assert not verify(db, report, policy, tmp_path / "wrong.pub.pem")["matches"]
    assert json.loads(report.read_bytes())["basis"] == "synthetic-check"
