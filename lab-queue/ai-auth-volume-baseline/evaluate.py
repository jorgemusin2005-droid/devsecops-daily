"""Measure a fixed anomaly rule on a labeled holdout set."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import mean, pstdev
import sys


def count(value: object) -> int:
    if type(value) is not int or not 0 <= value <= 1_000_000:
        raise ValueError("invalid authentication count")
    return value


def evaluate(data: object) -> dict[str, int | float]:
    if not isinstance(data, dict):
        raise ValueError("expected an object")
    baseline, cases = data.get("baseline"), data.get("evaluation")
    if not isinstance(baseline, list) or not isinstance(cases, list) or not cases or len(baseline) < 2:
        raise ValueError("expected baseline and evaluation samples")
    training = [count(value) for value in baseline]
    center, spread = mean(training), pstdev(training)
    if not spread:
        raise ValueError("baseline needs non-zero variance")
    outcomes = {(True, True): "tp", (True, False): "fp", (False, True): "fn", (False, False): "tn"}
    tallies = dict.fromkeys(outcomes.values(), 0)
    for case in cases:
        if not isinstance(case, dict) or type(case.get("anomaly")) is not bool:
            raise ValueError("invalid evaluation row")
        prediction = (count(case.get("count")) - center) / spread >= 3
        tallies[outcomes[prediction, case["anomaly"]]] += 1
    tp, fp, fn = tallies["tp"], tallies["fp"], tallies["fn"]
    return {**tallies, "precision": round(tp / (tp + fp), 4) if tp + fp else 0.0,
            "recall": round(tp / (tp + fn), 4) if tp + fn else 0.0}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    try:
        with args.fixture.open("rb") as stream:
            data = stream.read(65_537)
        if len(data) > 65_536:
            raise ValueError("fixture too large")
        print(json.dumps(evaluate(json.loads(data)), sort_keys=True))
    except (OSError, ValueError, RecursionError):
        print("invalid or unreadable fixture", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
