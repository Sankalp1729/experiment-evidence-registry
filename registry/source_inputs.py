"""Build registry inputs from project benchmark artifacts."""

import argparse
import hashlib
import json
from pathlib import Path

from .ledger import register, verify
from .signed import generate

STAGE_DATE = "2026-12-12"


def source_json(path, label):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return json.loads(raw), {"path": label, "sha256": hashlib.sha256(raw).hexdigest(), "line_endings": "LF-normalized"}


def input_for(project, path, label, baseline=None):
    data, origin = source_json(path, label)
    intervals, previous = {}, {}
    if project == "credit-scorecard":
        metrics = {"roc_auc": data["model_comparison"]["fuzzy_parceling"]["auc"], "score_psi": data["score_psi"]}
        bound = data["fuzzy_bootstrap_95_percent"]["auc"]
        intervals["roc_auc"] = [bound["lower"], bound["upper"]]
        if baseline is not None:
            old, pin = source_json(baseline, "lendingclub-credit-risk-scorecard/artifacts/metrics.json")
            previous["roc_auc"] = old["holdout"]["fuzzy_parceling"]["auc"]
            origin["previous_release"] = pin
    elif project == "transaction-fraud":
        metrics = {"average_precision": data["operating"]["xgboost"]["ap"],
                   "extra_cost_vs_default": data["policy"]["primary_cost_delta"]}
        intervals["extra_cost_vs_default"] = data["policy"]["primary_cost_delta_ci95"]
    elif project == "retail-forecasting":
        arm = data["cohorts"]["top_30"]["models"]["gradient_boosting"]
        metrics = {"wape": arm["forecast"]["wape"], "simulated_fill": arm["frozen_policy_holdout"]["unit_fill_rate"]}
        intervals["wape"] = arm["intervals"]["bootstrap_ci95"]["wape"]
        matched = arm["matched_fill_retrospective"]
        if matched["status"] == "matched_in_expectation":
            metrics["retrospective_matched_stock"] = matched["expected_average_daily_on_hand"]
    elif project == "predictive-maintenance":
        cohort = data["FD001"]
        metrics = {"test_engines": cohort["cohort"]["test_engines"],
                   "rmse_cycles": cohort["per_seed_summary"]["gru"]["rmse_cycles"]["mean"]}
    elif project == "documind":
        block = data["retrieval"]["all_answerable"]
        dense, compared = block["dense"]["hit_at_3"], block["bge_minus_dense"]["hit_at_3"]
        metrics = {"dense_hit_at_3": dense["estimate"], "reranked_hit_delta": compared["estimate"]}
        intervals = {name: [entry["ci_low"], entry["ci_high"]]
                     for name, entry in (("dense_hit_at_3", dense), ("reranked_hit_delta", compared))}
    elif project == "delivery-control-tower":
        arm = data["models"][data["validation_selected"]]
        metrics = {"holdout_orders": data["holdout_orders"],
                   "ap_lift_over_prevalence": arm["holdout_ap"] - data["holdout_late_orders"] / data["holdout_orders"],
                   "backfill_replay_noop": data["historical_replay"]["backfill_replay_noop"]}
    else:
        raise ValueError(f"Unknown benchmark source: {project}")
    suffix = hashlib.sha256(json.dumps(origin, sort_keys=True).encode()).hexdigest()[:16]
    return {"project": project, "run": f"b5-{suffix}", "basis": "observed-local",
            "metrics": metrics, "intervals": intervals, "previous": previous, "provenance": origin}


def write(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--portfolio", required=True, type=Path)
    parser.add_argument("--documind", required=True, type=Path)
    parser.add_argument("--key", required=True, type=Path)
    parser.add_argument("--public-key", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--db", required=True, type=Path)
    args = parser.parse_args()
    jobs = {
        "credit-scorecard": ("03-lendingclub-credit-risk-scorecard", "reports/stage-b2-2026-12-11/summary.json"),
        "transaction-fraud": ("05-transaction-fraud-scoring", f"reports/stage-b3-{STAGE_DATE}.json"),
        "retail-forecasting": ("04-retail-demand-forecast-inventory", f"reports/stage-b4-{STAGE_DATE}.json"),
        "predictive-maintenance": ("06-cmapss-fd001-rul", "reports/stage-b1-2026-12-11/summary.json"),
        "delivery-control-tower": ("01-delivery-sla-control-tower", f"reports/stage-b6-{STAGE_DATE}.json"),
    }
    policy = Path("reports/policy-v2.json")
    args.key.parent.mkdir(parents=True, exist_ok=True)
    if not args.key.exists() and not args.public_key.exists():
        generate(args.key, args.public_key)
    if not args.key.is_file() or not args.public_key.is_file():
        raise ValueError("A complete Ed25519 key pair is required.")
    observed = args.output / "observed"
    observed.mkdir(parents=True, exist_ok=False)
    all_inputs = []
    for name, (repository, path) in jobs.items():
        old = args.portfolio / repository / "artifacts/metrics.json" if name == "credit-scorecard" else None
        all_inputs.append(input_for(name, args.portfolio / repository / path, f"{repository}/{path}", old))
    all_inputs.append(input_for("documind", args.documind,
                               "DocuMind-AI/benchmarks/documind-phase5/artifacts/phase5-summary-2026-12-11.json"))
    receipts = []
    for data in all_inputs:
        path = observed / f"{data['project']}.json"
        write(path, data)
        result = register(args.db, path, policy, args.key)
        if not verify(args.db, path, policy, args.public_key)["matches"]:
            raise ValueError(f"Signed receipt verification failed: {data['project']}")
        result.pop("duplicate")
        receipts.append(result)
    write(args.output / "signed-receipts.json", receipts)
    print(json.dumps({entry["project"]: entry["status"] for entry in receipts}))


if __name__ == "__main__":
    main()
