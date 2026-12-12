"""Conservative interval bounds and comparable release regressions."""

from .ledger import finite_number, identity


def evaluate_v2(source, project_rules):
    if not isinstance(project_rules, dict) or not project_rules:
        raise ValueError("Each v2 project needs rules.")
    checks = []
    lower_ops = {"min", "lower_bound_min", "delta_min"}
    upper_ops = {"max", "upper_bound_max", "delta_max"}
    for name, rule in sorted(project_rules.items()):
        metric, op = identity(rule["metric"]), rule["op"]
        limit = finite_number(rule["value"])
        if op not in lower_ops | upper_ops or not isinstance(rule.get("rationale"), str):
            raise ValueError(f"Invalid v2 rule: {name}")
        value = source["metrics"].get(metric)
        if op in {"upper_bound_max", "lower_bound_min"}:
            bounds = source.get("intervals", {}).get(metric)
            if bounds is None:
                value = None
            elif not isinstance(bounds, list) or len(bounds) != 2 or finite_number(bounds[0]) > finite_number(bounds[1]):
                raise ValueError(f"Invalid interval for {metric}")
            else:
                value = bounds[0] if op == "lower_bound_min" else bounds[1]
        elif op in {"delta_min", "delta_max"}:
            previous = source.get("previous", {}).get(metric)
            value = (finite_number(value) - finite_number(previous)) if value is not None and previous is not None else None
        status = "missing"
        if value is not None:
            met = finite_number(value) >= limit if op in lower_ops else finite_number(value) <= limit
            status = "pass" if met else "fail"
        checks.append({"id": identity(name), "metric": metric, "op": op, "value": value, "threshold": limit,
                       "rationale": rule["rationale"], "status": status})
    return checks
