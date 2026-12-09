import json
from pathlib import Path
import unittest

from evaluate import evaluate


class MetricTests(unittest.TestCase):
    def test_holdout_confusion_matrix(self) -> None:
        data = json.loads(Path("fixture.json").read_text(encoding="utf-8"))
        self.assertEqual(evaluate(data), {"tp": 2, "fp": 1, "fn": 1, "tn": 3,
                                           "precision": 0.6667, "recall": 0.6667})

    def test_zero_variance_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "variance"):
            evaluate({"baseline": [5, 5], "evaluation": [{"count": 5, "anomaly": False}]})

    def test_boolean_counts_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "count"):
            evaluate({"baseline": [5, 6], "evaluation": [{"count": True, "anomaly": False}]})
