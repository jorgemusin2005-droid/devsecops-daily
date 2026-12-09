"""Translate a bounded audit report into a stable exit code."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


def exit_code(report: object) -> int:
    if not isinstance(report, dict):
        return 2
    findings = report.get("findings")
    if not isinstance(findings, list) or not findings:
        return 2
    if any(not isinstance(row, dict) or not isinstance(row.get("control"), str)
           or not row["control"].strip() or row.get("status") not in ("pass", "fail", "unknown")
           for row in findings):
        return 2
    return int(any(row["status"] != "pass" for row in findings))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        with args.report.open("rb") as stream:
            raw = stream.read(65_537)
        code = 2 if len(raw) > 65_536 else exit_code(json.loads(raw))
    except (OSError, ValueError, RecursionError):
        code = 2
    print(("checks passed", "findings require review", "invalid audit report")[code])
    return code


if __name__ == "__main__":
    sys.exit(main())
