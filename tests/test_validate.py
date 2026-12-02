import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

VALIDATE = Path(__file__).resolve().parents[1] / "ci" / "validate.py"


class ValidateTest(unittest.TestCase):
    def test_invalid_current_catalog_fails_without_writing_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            catalog = Path(tmp) / "catalog.json"
            catalog.write_text("{", encoding="utf-8")
            meta = Path(tmp) / "meta.json"
            result = subprocess.run(
                [sys.executable, str(VALIDATE), "--catalog", str(catalog), "--meta-out", str(meta)],
                check=False,
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("FAIL: catalog does not parse as JSON:", result.stderr)
            self.assertFalse(meta.exists())

    def test_unusable_previous_catalog_is_not_a_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            catalog = Path(tmp) / "catalog.json"
            catalog.write_text(
                json.dumps({"schema_version": "0.1.0", "entries": [{}]}), encoding="utf-8"
            )
            old = Path(tmp) / "old.json"
            old.write_text('{"entries": null}', encoding="utf-8")
            meta = Path(tmp) / "meta.json"
            result = subprocess.run(
                [
                    sys.executable,
                    str(VALIDATE),
                    "--catalog",
                    str(catalog),
                    "--target-schema",
                    "0.1.0",
                    "--old",
                    str(old),
                    "--meta-out",
                    str(meta),
                ],
                check=False,
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIsNone(json.loads(meta.read_text(encoding="utf-8"))["previous_entry_count"])
