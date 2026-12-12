from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

IDENTITY = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
SCHEMA = """
CREATE TABLE IF NOT EXISTS receipts (
  project TEXT NOT NULL, run TEXT NOT NULL, source_sha256 TEXT NOT NULL,
  policy_sha256 TEXT NOT NULL, recorded_at TEXT NOT NULL, result_json TEXT NOT NULL,
  PRIMARY KEY (project, run)
);
CREATE TRIGGER IF NOT EXISTS receipts_no_updates BEFORE UPDATE ON receipts
BEGIN SELECT RAISE(ABORT, 'receipts are append-only'); END;
CREATE TRIGGER IF NOT EXISTS receipts_no_deletes BEFORE DELETE ON receipts
BEGIN SELECT RAISE(ABORT, 'receipts are append-only'); END;
"""


def sha256(payload):
    return hashlib.sha256(payload).hexdigest()


def unique_pairs(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"duplicate JSON key: {name}")
        result[name] = value
    return result


def load_json(path):
    raw = path.read_bytes()
    if len(raw) > 256_000:
        raise ValueError("aggregate receipt input exceeds 256 kB")
    return json.loads(raw, object_pairs_hook=unique_pairs), sha256(raw)


def identity(value):
    if not isinstance(value, str) or not IDENTITY.fullmatch(value):
        raise ValueError("project and run must be lowercase identifier slugs")
    return value


def finite_number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("gate thresholds and metrics must be finite numbers")
    return value


def validate_source(source):
    required = {"project", "run", "metrics", "basis"}
    optional = {"provenance", "intervals", "previous"}
    if not isinstance(source, dict) or not required <= source.keys() <= required | optional:
        raise ValueError("expected project, run, metrics and basis")
    project, run = identity(source["project"]), identity(source["run"])
    metrics, basis = source["metrics"], source["basis"]
    if basis not in ("observed-local", "synthetic-check"):
        raise ValueError("invalid evidence basis")
    if not isinstance(metrics, dict) or not metrics:
        raise ValueError("metrics must be a nonempty object")
    return project, run, {identity(name): finite_number(value) for name, value in metrics.items()}, basis


def evaluate(metrics, gates):
    if not isinstance(gates, dict) or not gates:
        raise ValueError("project policy needs at least one gate")
    checks = []
    for metric, rule in sorted(gates.items()):
        identity(metric)
        if not isinstance(rule, dict) or set(rule) != {"op", "value"} or rule["op"] not in ("min", "max"):
            raise ValueError(f"invalid gate: {metric}")
        value, limit, op = metrics.get(metric), finite_number(rule["value"]), rule["op"]
        if value is None:
            status = "missing"
        else:
            met = value >= limit if op == "min" else value <= limit
            status = "pass" if met else "fail"
        checks.append({"metric": metric, "value": value, "threshold": limit, "op": op, "status": status})
    return checks


def register(database, report_path, policy_path, signing_key=None):
    source, source_hash = load_json(report_path)
    policy, policy_hash = load_json(policy_path)
    project, run, metrics, basis = validate_source(source)
    if not isinstance(policy, dict):
        raise ValueError("Invalid policy object.")
    v2 = policy.get("version") == 2
    projects = policy["projects"] if v2 else policy
    if project not in projects:
        raise ValueError(f"no policy for {project}")
    if v2:
        from .policy_v2 import evaluate_v2

        if signing_key is None:
            raise ValueError("A signing key is required for v2 receipts.")
        checks = evaluate_v2(source, projects[project])
    else:
        checks = evaluate(metrics, projects[project])
    result = {"project": project, "run": run, "basis": basis, "source_sha256": source_hash,
              "policy_sha256": policy_hash, "status": "pass" if all(x["status"] == "pass" for x in checks) else "hold",
              "checks": checks}
    if signing_key is not None:
        from .signed import sign

        result["signature"] = sign(result, signing_key)
    database.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database, timeout=20)) as db:
        db.executescript(SCHEMA)
        with db:
            db.execute("BEGIN IMMEDIATE")
            saved = db.execute("SELECT source_sha256, policy_sha256, result_json FROM receipts "
                               "WHERE project=? AND run=?", (project, run)).fetchone()
            if saved:
                if saved[:2] != (source_hash, policy_hash):
                    raise ValueError("this run identity already has a different report or policy hash")
                return {**json.loads(saved[2]), "duplicate": True}
            db.execute("INSERT INTO receipts VALUES (?, ?, ?, ?, ?, ?)",
                       (project, run, source_hash, policy_hash, datetime.now(timezone.utc).isoformat(),
                        json.dumps(result, sort_keys=True)))
    return {**result, "duplicate": False}


def read_database(database: Path):
    # Read-only mode prevents the API from creating a missing database.
    return sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)


def history(database: Path):
    with closing(read_database(database)) as db:
        rows = db.execute("SELECT result_json, recorded_at FROM receipts ORDER BY recorded_at DESC").fetchall()
    return [{**json.loads(payload), "recorded_at": recorded_at} for payload, recorded_at in rows]


def verify(database, report_path, policy_path, public_key=None):
    source, report_hash = load_json(report_path)
    _, policy_hash = load_json(policy_path)
    project, run, _, _ = validate_source(source)
    with closing(read_database(database)) as db:
        row = db.execute("SELECT source_sha256, policy_sha256, result_json FROM receipts WHERE project=? AND run=?",
                         (project, run)).fetchone()
    matches = row is not None and row[:2] == (report_hash, policy_hash)
    if matches and (public_key is not None or "signature" in json.loads(row[2])):
        from .signed import check

        matches = public_key is not None and check(json.loads(row[2]), public_key)
    return {"project": project, "run": run, "matches": matches}
