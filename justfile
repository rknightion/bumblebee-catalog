set shell := ["bash", "-euo", "pipefail", "-c"]

# show the task surface
default:
    @just --list

# install the locked check tools (catalog scripts use only the standard library)
setup:
    uv sync --locked

# format the justfile and project Python
[group('check')]
fmt:
    @just --fmt
    uv run --locked ruff format ci tests

[group('check')]
[no-exit-message]
fmt-check:
    just --fmt --check
    uv run --locked ruff format --check ci tests

[group('check')]
[no-exit-message]
lint:
    uv run --locked ruff check ci tests
    uv run --locked ast-grep scan --no-ignore hidden .github/workflows
    uv run --locked python -c 'from pathlib import Path; [compile(p.read_bytes(), str(p), "exec") for p in Path("ci").glob("*.py")]'

[group('check')]
[no-exit-message]
typecheck:
    uv run --locked ty check ci tests

# lint and audit GitHub Actions workflows (needs arbitre + zizmor on PATH)
[group('check')]
[no-exit-message]
lint-workflows:
    arbitre --profile correctness
    zizmor .github/workflows/

# use synthetic files; do not fetch upstream feeds or publish assets
[group('check')]
test:
    uv run --locked python -B -m unittest discover -s tests
    uv run --locked ast-grep test

# the full local gate - exactly what ci.yml enforces
[group('check')]
check: fmt-check lint typecheck test

# regenerate the DataDog malicious-package catalog — args pass straight through to the script
[group('gen')]
gen-datadog-catalog *args:
    uv run --locked python ci/datadog_catalog.py {{ args }}

# regenerate the GHSA (CWE-506) malware catalog — args pass straight through to the script
[group('gen')]
gen-ghsa-catalog *args:
    uv run --locked python ci/ghsa_catalog.py {{ args }}

# validate a generated catalog and write its *-meta.json — args pass straight through to the script
[group('gen')]
validate-catalog *args:
    uv run --locked python ci/validate.py {{ args }}

# build a fixture package that should trip a given catalog — args pass straight through to the script
[group('gen')]
make-fixture *args:
    uv run --locked python ci/make_fixture.py {{ args }}

# assert a bumblebee scan actually flagged the seeded fixture — args pass straight through to the script
[group('gen')]
assert-finding *args:
    uv run --locked python ci/assert_finding.py {{ args }}

# assert the full published catalog SET loads in the deployed bumblebee binary — args pass through
[group('gen')]
assert-catalog-set *args:
    uv run --locked python ci/assert_catalog_set.py {{ args }}

# GitHub issues and the rknightion Project; maintainers only (needs the tracker tools and credentials)
[group('tracker')]
[positional-arguments]
tracker *args:
    #!/usr/bin/env bash
    set -euo pipefail
    export TRACKER_REPO=rknightion/bumblebee-catalog TRACKER_PROJECT_OWNER=rknightion TRACKER_PROJECT=7
    export TRACKER_ISSUE_IDENTITY=app TRACKER_PROJECT_IDENTITY=user
    exec tracker-with-token "$@"

# print the issue a legacy board id (BBC-0001) became
[group('tracker')]
issue id:
    TRACKER_REPO=rknightion/bumblebee-catalog tracker legacy {{ quote(id) }}
