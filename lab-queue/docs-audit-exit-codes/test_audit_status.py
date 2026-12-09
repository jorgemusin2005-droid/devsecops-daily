import json
from pathlib import Path
import unittest

from audit_status import exit_code


class ExitCodeTests(unittest.TestCase):
    def test_report_with_unknown(self) -> None:
        data = json.loads(Path("report.json").read_text(encoding="utf-8"))
        self.assertEqual(exit_code(data), 1)

    def test_pass(self) -> None:
        self.assertEqual(exit_code({"findings": [{"control": "Example", "status": "pass"}]}), 0)

    def test_invalid_reports(self) -> None:
        for report in ({}, {"findings": []}, {"findings": [{"control": None, "status": "pass"}]}):
            self.assertEqual(exit_code(report), 2)
