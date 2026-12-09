"""Detect bursts of failed SSH authentication in normalized JSONL."""
from __future__ import annotations

import argparse
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import ipaddress
import json
from pathlib import Path
import sys
from typing import Iterable, TypedDict

WINDOW = timedelta(seconds=60)
THRESHOLD = 5
MAX_RECORDS = 10_000
MAX_LINE = 4_096


class Alert(TypedDict):
    timestamp: str
    source_ip: str
    failures: int
    technique: str


def detect(lines: Iterable[str]) -> list[Alert]:
    windows: dict[str, deque[datetime]] = defaultdict(deque)
    alerts: list[Alert] = []
    previous: datetime | None = None

    for number, line in enumerate(lines, start=1):
        try:
            if number > MAX_RECORDS or len(line) > MAX_LINE:
                raise ValueError("input limit exceeded")
            event = json.loads(line)
            if not isinstance(event, dict) or set(event) != {"timestamp", "source_ip", "event_type"}:
                raise ValueError("invalid event schema")
            stamp, address, kind = event["timestamp"], event["source_ip"], event["event_type"]
            if not isinstance(stamp, str) or not stamp.endswith("Z") or not isinstance(address, str):
                raise ValueError("UTC timestamp and IP expected")
            if kind not in ("ssh_auth_failed", "ssh_auth_success"):
                raise ValueError("unknown event type")
            timestamp = datetime.fromisoformat(stamp).astimezone(timezone.utc)
            origin = str(ipaddress.ip_address(address))
            if previous is not None and timestamp < previous:
                raise ValueError("events out of order")
        except (ValueError, RecursionError):
            raise ValueError(f"invalid record at line {number}") from None

        previous = timestamp
        if kind != "ssh_auth_failed":
            continue
        failures = windows[origin]
        while failures and timestamp - failures[0] > WINDOW:
            failures.popleft()
        was_hot = len(failures) >= THRESHOLD
        failures.append(timestamp)
        if not was_hot and len(failures) == THRESHOLD:
            alerts.append({"timestamp": stamp, "source_ip": origin, "failures": len(failures),
                           "technique": "T1110.001"})
    return alerts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        with args.input.open(encoding="utf-8") as source:
            lines = iter(lambda: source.readline(MAX_LINE + 1), "")
            for alert in detect(lines):
                print(json.dumps(alert))
    except OSError:
        print("could not read input", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
