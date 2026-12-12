"""Register and verify a release gate in unattended CI."""

import argparse
import json
import tempfile
from pathlib import Path

from .ledger import register, verify
from .signed import generate
from .source_inputs import input_for, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project")
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--audit-expected", choices=("pass", "hold"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="registry-gate-") as folder:
        work = Path(folder)
        private, public = work / "private.pem", work / "public.pem"
        generate(private, public)
        source = args.source
        if args.project:
            source = work / "observed.json"
            write(source, input_for(args.project, args.source, args.source.as_posix(), args.baseline))
        db = work / "receipts.sqlite"
        result = register(db, source, args.policy, private)
        if not verify(db, source, args.policy, public)["matches"]:
            raise ValueError("CI receipt signature failed verification.")
        print(json.dumps({**result, "gate_mode": "audit" if args.audit_expected else "promotion",
                          "expected_audit_status": args.audit_expected}))
        if result["status"] != (args.audit_expected or "pass"):
            raise SystemExit(2)


if __name__ == "__main__":
    main()
