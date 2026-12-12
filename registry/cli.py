import argparse
import json
import sqlite3
from pathlib import Path

from .ledger import history, register, verify


def main():
    parser = argparse.ArgumentParser(description="Record and verify experiment release receipts.")
    parser.add_argument("--db", type=Path, default=Path("runtime/registry.sqlite"))
    cmd = parser.add_subparsers(dest="command", required=True)
    for name in ("register", "verify"):
        operation = cmd.add_parser(name)
        operation.add_argument("report", type=Path)
        operation.add_argument("--policy", type=Path, default=Path("reports/policy.json"))
        if name == "register":
            operation.add_argument("--require-pass", action="store_true", help="Exit with code 2 when a gate is held.")
            operation.add_argument("--signing-key", type=Path)
        else:
            operation.add_argument("--public-key", type=Path)
    cmd.add_parser("history")
    args = parser.parse_args()
    try:
        if args.command == "history":
            result = history(args.db)
        else:
            operation = register if args.command == "register" else verify
            key = args.signing_key if args.command == "register" else args.public_key
            result = operation(args.db, args.report, args.policy, key)
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps(result, indent=2))
    if args.command == "register" and args.require_pass and result["status"] == "hold":
        raise SystemExit(2)
    if args.command == "verify" and not result["matches"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
