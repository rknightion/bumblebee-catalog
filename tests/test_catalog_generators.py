import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATADOG = ROOT / "ci" / "datadog_catalog.py"
GHSA = ROOT / "ci" / "ghsa_catalog.py"


def _run_generator(
    script: Path, args: list[str], env_overrides: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.pop("CATALOG_SCHEMA_VERSION", None)
    if env_overrides:
        env.update(env_overrides)
    return subprocess.run(
        [sys.executable, str(script), *args],
        check=False,
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
    )


def _write_datadog_samples(base: Path) -> Path:
    samples = base / "samples"
    npm_dir = samples / "npm"
    npm_dir.mkdir(parents=True)
    (npm_dir / "manifest.json").write_text(
        json.dumps({"example-evil-pkg": ["1.0.0"]}), encoding="utf-8"
    )
    return samples


def _write_ghsa_advisories(base: Path) -> Path:
    advisories = base / "advisories"
    advisories.mkdir(parents=True)
    advisory = {
        "id": "GHSA-0000-0000-0001",
        "database_specific": {"cwe_ids": ["CWE-506"]},
        "affected": [
            {
                "package": {"ecosystem": "npm", "name": "example-evil-pkg"},
                "versions": ["1.0.0"],
            }
        ],
    }
    (advisories / "GHSA-0000-0000-0001.json").write_text(json.dumps(advisory), encoding="utf-8")
    return advisories


class CatalogGeneratorSchemaVersionTest(unittest.TestCase):
    def test_datadog_defaults_to_0_1_0(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            samples = _write_datadog_samples(Path(tmp))
            out = Path(tmp) / "datadog-malicious.json"
            result = _run_generator(DATADOG, ["--samples", str(samples), "--out", str(out)])
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["schema_version"], "0.1.0")
            self.assertEqual(len(data["entries"]), 1)

    def test_datadog_honours_cli_schema_version(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            samples = _write_datadog_samples(Path(tmp))
            out = Path(tmp) / "datadog-malicious.json"
            result = _run_generator(
                DATADOG,
                ["--samples", str(samples), "--out", str(out), "--schema-version", "0.2.0"],
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["schema_version"], "0.2.0")

    def test_datadog_honours_env_schema_version_and_cli_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            samples = _write_datadog_samples(Path(tmp))
            out_env = Path(tmp) / "env.json"
            res_env = _run_generator(
                DATADOG,
                ["--samples", str(samples), "--out", str(out_env)],
                env_overrides={"CATALOG_SCHEMA_VERSION": "0.2.0"},
            )
            self.assertEqual(res_env.returncode, 0, res_env.stderr)
            self.assertEqual(
                json.loads(out_env.read_text(encoding="utf-8"))["schema_version"], "0.2.0"
            )

            out_cli = Path(tmp) / "cli.json"
            res_cli = _run_generator(
                DATADOG,
                ["--samples", str(samples), "--out", str(out_cli), "--schema-version", "0.3.0"],
                env_overrides={"CATALOG_SCHEMA_VERSION": "0.2.0"},
            )
            self.assertEqual(res_cli.returncode, 0, res_cli.stderr)
            self.assertEqual(
                json.loads(out_cli.read_text(encoding="utf-8"))["schema_version"], "0.3.0"
            )

    def test_datadog_rejects_empty_schema_version(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            samples = _write_datadog_samples(Path(tmp))
            out = Path(tmp) / "datadog-malicious.json"
            result = _run_generator(
                DATADOG,
                ["--samples", str(samples), "--out", str(out), "--schema-version", ""],
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(out.exists())

    def test_ghsa_defaults_to_0_1_0(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            advisories = _write_ghsa_advisories(Path(tmp))
            out = Path(tmp) / "ghsa-malicious.json"
            result = _run_generator(GHSA, ["--advisories", str(advisories), "--out", str(out)])
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["schema_version"], "0.1.0")
            self.assertEqual(len(data["entries"]), 1)

    def test_ghsa_honours_cli_schema_version(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            advisories = _write_ghsa_advisories(Path(tmp))
            out = Path(tmp) / "ghsa-malicious.json"
            result = _run_generator(
                GHSA,
                ["--advisories", str(advisories), "--out", str(out), "--schema-version", "0.2.0"],
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["schema_version"], "0.2.0")

    def test_ghsa_honours_env_schema_version_and_cli_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            advisories = _write_ghsa_advisories(Path(tmp))
            out_env = Path(tmp) / "env.json"
            res_env = _run_generator(
                GHSA,
                ["--advisories", str(advisories), "--out", str(out_env)],
                env_overrides={"CATALOG_SCHEMA_VERSION": "0.2.0"},
            )
            self.assertEqual(res_env.returncode, 0, res_env.stderr)
            self.assertEqual(
                json.loads(out_env.read_text(encoding="utf-8"))["schema_version"], "0.2.0"
            )

            out_cli = Path(tmp) / "cli.json"
            res_cli = _run_generator(
                GHSA,
                [
                    "--advisories",
                    str(advisories),
                    "--out",
                    str(out_cli),
                    "--schema-version",
                    "0.3.0",
                ],
                env_overrides={"CATALOG_SCHEMA_VERSION": "0.2.0"},
            )
            self.assertEqual(res_cli.returncode, 0, res_cli.stderr)
            self.assertEqual(
                json.loads(out_cli.read_text(encoding="utf-8"))["schema_version"], "0.3.0"
            )

    def test_ghsa_rejects_empty_schema_version(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            advisories = _write_ghsa_advisories(Path(tmp))
            out = Path(tmp) / "ghsa-malicious.json"
            result = _run_generator(
                GHSA,
                ["--advisories", str(advisories), "--out", str(out), "--schema-version", ""],
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(out.exists())
