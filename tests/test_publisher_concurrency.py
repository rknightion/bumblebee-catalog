import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLISHERS = ("catalog-cutover.yml", "extra-catalogs.yml", "osv-catalog.yml")


class PublisherConcurrencyTest(unittest.TestCase):
    def test_publishers_share_concurrency_group(self):
        workflows = [f".github/workflows/{name}" for name in PUBLISHERS]
        result = subprocess.run(
            [
                "ast-grep",
                "run",
                "--lang",
                "yaml",
                "--pattern",
                "concurrency:\n  $$$SETTINGS",
                "--json=compact",
                "--",
                *workflows,
            ],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertIn(result.returncode, (0, 1), result.stderr)
        settings = {
            match["file"]: dict(
                line.partition(" #")[0].strip().split(":", 1)
                for line in match["text"].splitlines()[1:]
                if line.strip() and not line.lstrip().startswith("#")
            )
            for match in json.loads(result.stdout)
            if match["range"]["start"]["column"] == 0
        }
        self.assertEqual(
            set(settings), set(workflows), "Every publisher needs workflow concurrency"
        )
        groups = {
            config.get("group", "").strip().strip("\"'").lower() for config in settings.values()
        }
        self.assertEqual(
            groups, {"catalog-latest"}, "Publishers must share the catalog-latest group"
        )
        for workflow, config in settings.items():
            with self.subTest(workflow=workflow):
                self.assertEqual(config.get("cancel-in-progress", "").strip(), "false")
                self.assertEqual(config.get("queue", "").strip().strip("\"'"), "max")
