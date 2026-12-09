import json
import unittest
from pathlib import Path

from detect import detect


def record(seconds: int, origin: str = "192.0.2.44") -> str:
    minutes, seconds = divmod(seconds, 60)
    return json.dumps({"timestamp": f"2026-12-09T00:{minutes:02}:{seconds:02}Z",
                       "source_ip": origin, "event_type": "ssh_auth_failed"})


class DetectionTests(unittest.TestCase):
    def test_synthetic_fixture(self) -> None:
        lines = Path("events.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(detect(lines), [{"timestamp": "2026-12-09T00:01:00Z",
                                         "source_ip": "192.0.2.44", "failures": 5,
                                         "technique": "T1110.001"}])

    def test_window_excludes_events_older_than_sixty_seconds(self) -> None:
        self.assertEqual(detect(map(record, (0, 10, 20, 30, 61))), [])

    def test_rearms_after_quiet_period(self) -> None:
        seconds = (0, 1, 2, 3, 4, 125, 126, 127, 128, 129)
        self.assertEqual(len(detect(map(record, seconds))), 2)

    def test_rejects_unsorted_and_malformed_records(self) -> None:
        for lines in ([record(2), record(1)], ["bad json"]):
            with self.assertRaisesRegex(ValueError, "invalid record at line"):
                detect(lines)
