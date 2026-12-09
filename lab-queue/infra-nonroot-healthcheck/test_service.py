import json
from pathlib import Path
import unittest

from service import response


class HealthTests(unittest.TestCase):
    def test_health(self) -> None:
        status, body = response("/health?probe=demo")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"status": "ok"})

    def test_unknown_route(self) -> None:
        self.assertEqual(response("/missing")[0], 404)

    def test_docker_preserves_health_and_non_root(self) -> None:
        content = Path("Dockerfile").read_text(encoding="utf-8").splitlines()
        users = [line for line in content if line.startswith("USER ")]
        self.assertEqual(users, ["USER 65532:65532"])
        self.assertTrue(any(line.startswith("HEALTHCHECK ") and "/health" in line for line in content))
