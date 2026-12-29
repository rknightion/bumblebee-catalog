# bumblebee-catalog - Rolling malicious-package exposure catalogs for Bumblebee

[![CI](https://github.com/rknightion/bumblebee-catalog/actions/workflows/ci.yml/badge.svg)](https://github.com/rknightion/bumblebee-catalog/actions/workflows/ci.yml)
[![OSV catalog](https://github.com/rknightion/bumblebee-catalog/actions/workflows/osv-catalog.yml/badge.svg)](https://github.com/rknightion/bumblebee-catalog/actions/workflows/osv-catalog.yml)
[![Extra catalogs](https://github.com/rknightion/bumblebee-catalog/actions/workflows/extra-catalogs.yml/badge.svg)](https://github.com/rknightion/bumblebee-catalog/actions/workflows/extra-catalogs.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/rknightion/bumblebee-catalog/badge)](https://scorecard.dev/viewer/?uri=github.com/rknightion/bumblebee-catalog)

Automated threat-intelligence pipeline that builds, validates and publishes rolling malicious-package exposure catalogs for [Bumblebee](https://github.com/perplexityai/bumblebee), Perplexity's read-only developer endpoint scanner. It aggregates three public malware feeds - [OSSF malicious-packages](https://github.com/ossf/malicious-packages) (every 4 hours), the [DataDog malicious-software-packages-dataset](https://github.com/DataDog/malicious-software-packages-dataset) (daily), and [GitHub Advisory Database](https://github.com/github/advisory-database) CWE-506 advisories (daily) - verifies schema compatibility and positive detection against the deployed Bumblebee release, and publishes JSON assets on the moving `catalog-latest` release.

This repository contains **only public threat-intelligence data and the GitHub Actions CI that assembles it** - no runtime service, no secrets and no private data.

## Consume the catalogs

| Artifact | Cadence | URL |
|----------|---------|-----|
| OSSF catalog (`schema_version` 0.1.0) | Every 4h | `https://github.com/rknightion/bumblebee-catalog/releases/latest/download/osv-malicious.json` |
| OSSF provenance and freshness | Every 4h | `https://github.com/rknightion/bumblebee-catalog/releases/latest/download/catalog-meta.json` |
| DataDog catalog (npm, PyPI, editor extensions) | Daily | `https://github.com/rknightion/bumblebee-catalog/releases/latest/download/datadog-malicious.json` |
| DataDog provenance and freshness | Daily | `https://github.com/rknightion/bumblebee-catalog/releases/latest/download/datadog-meta.json` |
| GHSA CWE-506 malware catalog (additive to OSSF) | Daily | `https://github.com/rknightion/bumblebee-catalog/releases/latest/download/ghsa-malicious.json` |
| GHSA provenance and freshness | Daily | `https://github.com/rknightion/bumblebee-catalog/releases/latest/download/ghsa-meta.json` |

Endpoints combine these catalogs with Bumblebee's bundled `threat_intel/*.json` catalogs in a single `--exposure-catalog` directory - Bumblebee loads every catalog in the directory and matches against the union. Each `*-meta.json` file records `generated_at`, upstream commit provenance and `entry_count` for a catalog-freshness dead-man's switch (alert if stale).

### Quick start

Download the latest rolling catalogs into one directory and pass that directory to `bumblebee scan`:

```sh
mkdir -p catalogs
base="https://github.com/rknightion/bumblebee-catalog/releases/latest/download"
for file in osv-malicious.json datadog-malicious.json ghsa-malicious.json; do
  curl -fsSL "$base/$file" -o "catalogs/$file"
done

bumblebee scan \
  --profile project --root /path/to/workspace \
  --exposure-catalog catalogs \
  --output file --output-file scan.ndjson
```

If you also stage Bumblebee's bundled `threat_intel/*.json` files in `catalogs/`, confirm that every file in the directory declares the same `schema_version` (`0.1.0` for Bumblebee `v0.1.2`).

## Pipeline architecture

```mermaid
flowchart LR
    subgraph Feeds["Public threat-intelligence feeds"]
        OSSF["OSSF malicious-packages (every 4h)"]
        DD["DataDog dataset (daily)"]
        GHSA["GitHub Advisory Database CWE-506 (daily)"]
    end

    subgraph Build["Catalog builders (GitHub Actions)"]
        OSVGEN["bumblebee tools/osvcatalog"]
        DDGEN["ci/datadog_catalog.py"]
        GHSAGEN["ci/ghsa_catalog.py"]
    end

    subgraph Gates["Validation against deployed Bumblebee v0.1.2"]
        VAL["ci/validate.py (schema 0.1.0 + >10% floor)"]
        SET["ci/assert_catalog_set.py (full dir + bundled threat_intel)"]
        SELF["ci/make_fixture.py + assert_finding.py (live scan match)"]
    end

    REL["GitHub Release: catalog-latest (*.json + *-meta.json)"]
    EP["Endpoint scan (bumblebee scan --exposure-catalog)"]

    OSSF --> OSVGEN --> VAL
    DD --> DDGEN --> VAL
    GHSA --> GHSAGEN --> VAL
    VAL --> SET --> SELF --> REL --> EP
```

## Schema version coupling

> [!WARNING]
> `schema_version` is coupled to the deployed Bumblebee binary - do not bump `CATALOG_SCHEMA_VERSION` here first.

Bumblebee's directory loader requires **every** catalog in the directory to declare the **same** `schema_version`. A mismatch is not a warning and not a partial load: it **exits 2 before the scan starts**, emitting no packages, no findings and no `scan_summary`. The run is silent, so no freshness or finding alert can fire - detection stops while everything else looks green.

That makes the version this repository publishes a deployment-coupled decision, not a free one:

| Binary | Schema accepted |
|--------|-----------------|
| **v0.1.2** - the deployed release target | `0.1.0` only. Hard-rejects `0.2.0`. |
| Bumblebee `main` - bundled catalogs already bumped | `0.1.0` and `0.2.0` |

**Bumping `CATALOG_SCHEMA_VERSION` here before endpoints run a binary that accepts it silently drops every catalog in this repository from every scan.** The safe rollout order is:

1. A Bumblebee **release** supporting the new schema exists.
2. The endpoint deployment's pinned `BUMBLEBEE_VERSION` is raised to it and has rolled out.
3. Verify the SHA-256 of the target release's `linux_amd64` tarball against the GitHub release asset digest. Pass the 64 hex characters without the `sha256:` prefix as `bumblebee_release_sha256` alongside `bumblebee_release`, `bumblebee_sha` and `schema_version` in **Cut over catalog schema version** (`.github/workflows/catalog-cutover.yml`, `workflow_dispatch` only). Run with `dry_run: true` to build and validate all three catalogs before publishing.
4. As part of the cutover, change `BUMBLEBEE_RELEASE` and `BUMBLEBEE_RELEASE_SHA256` together in both scheduled workflows, along with `CATALOG_SCHEMA_VERSION` and `BUMBLEBEE_SHA`. Use the same values as the cutover run.

Running `osv-catalog.yml` or `extra-catalogs.yml` one at a time across a schema boundary fails because each workflow downloads the other's published assets from `catalog-latest` and asserts the combined directory shares one `schema_version`. **Cut over catalog schema version** builds all three catalogs together at the target version, validates them with `ci/assert_catalog_set.py` against the target release's bundled `threat_intel` without downloading old-schema peers, backs up the existing `catalog-latest` assets, uploads all six assets in one run, verifies their SHA-256 digests after upload, and restores the backup if upload or verification fails.

Two CI guards enforce this so it cannot happen by accident:

- `just validate-catalog --target-schema` fails the build if a generated catalog declares anything other than the configured version.
- **`ci/assert_catalog_set.py`** downloads the **released** binary (`BUMBLEBEE_RELEASE`), assembles the real directory - every asset this repository publishes plus the binary's own bundled `threat_intel` - and runs a real scan against it. This is the only check that can catch a bad set, because each file is individually valid and only the combination is illegal.

Note the deliberate split: `BUMBLEBEE_SHA` pins a `main` commit used **only** to build the `osvcatalog` generator (which postdates the `v0.1.1` tag), while `BUMBLEBEE_RELEASE` pins the released binary used for **all acceptance validation**. Validating against `main` was the original gap - `main` accepts catalogs the deployed binary rejects, so CI could go green while endpoints stopped detecting.

## Catalog feeds

### OSSF malicious-packages (`.github/workflows/osv-catalog.yml`)

Scheduled every 4 hours. GitHub may delay or skip runs.

1. Checks out `perplexityai/bumblebee` at a **pinned commit** (`tools/osvcatalog` postdates the `v0.1.1` tag) and sparse-checks out `osv/malicious` from `ossf/malicious-packages`.
2. Runs `osvcatalog` to generate `osv-malicious.json` (malicious-only, enumerated versions, `severity=critical`).
3. **Validates** with `ci/validate.py`: JSON parses, `schema_version == 0.1.0`, and entry count has not dropped by more than 10% against the last published asset.
4. **Asserts catalog-set compatibility** with `ci/assert_catalog_set.py` against the deployed `BUMBLEBEE_RELEASE` binary and its bundled `threat_intel`.
5. **Runs a positive-match self-test**: seeds a fixture from a real catalog entry (`ci/make_fixture.py`) and asserts a live `bumblebee scan --exposure-catalog` emits a `finding` (`ci/assert_finding.py`) so a structurally valid but non-matching catalog cannot ship.
6. Publishes `osv-malicious.json` and `catalog-meta.json` to the moving `catalog-latest` release.

### DataDog and GHSA additive catalogs (`.github/workflows/extra-catalogs.yml`)

Two daily feeds broaden coverage beyond the OSSF `malicious-packages` set. Both validate against the same deployed Bumblebee release and go through the same validate, positive-match self-test and set-load gates before publishing:

- **`datadog-malicious.json`** - built by [`ci/datadog_catalog.py`](ci/datadog_catalog.py) from the [DataDog malicious-software-packages-dataset](https://github.com/DataDog/malicious-software-packages-dataset) (Apache-2.0). Additive to OSSF (which does not ingest it) and the only source here covering editor extensions (`npm`, `pypi`, `editor-extension`). Its `null` (all-versions-malicious) records are dropped for exact-match ecosystems because Bumblebee `v0.1` matches exact versions only - the same reason the OSV importer drops range-only records. The dataset also ships an `ai-skills` set that maps to Bumblebee's name-only `agent-skill` ecosystem; it is **omitted by default** until `agent-skill` is added to the published `exposure-catalog.schema.json` enum (the scanner already matches it at runtime - pass `--ecosystems npm,pypi,editor-extension,agent-skill` to `just gen-datadog-catalog` to include it).
- **`ghsa-malicious.json`** - built by [`ci/ghsa_catalog.py`](ci/ghsa_catalog.py) from the [GitHub Advisory Database](https://github.com/github/advisory-database) (CC-BY-4.0), keeping only CWE-506 ("Embedded Malicious Code") advisories across `npm`, `pypi`, `go`, `rubygems`, `packagist` and `editor-extension`. Strictly additive to `osv-malicious.json`: advisories that already alias an OSSF `MAL-` ID are skipped. This fills a gap Bumblebee's own `osvcatalog` importer cannot cover, as it only treats `MAL-` IDs as malicious.

## Operations

To regenerate on demand: open **Actions**, choose **Generate OSV exposure catalog** or **Generate extra exposure catalogs**, and select **Run workflow**. Setting `force_publish` overrides the 10% entry-count drop floor (use only after confirming an upstream feed shrink is legitimate).

GitHub Actions runs the three `catalog-latest` publishers one at a time. New scheduled or manual runs queue without cancelling an active run or replacing an already queued cutover. The queue holds up to 100 pending runs; GitHub cancels new arrivals if it is full.

To cut over all three catalogs once endpoints accept the new schema, follow the [schema rollout order](#schema-version-coupling). Use `dry_run: true` to verify the build, catalog-set check and self-tests against the target release before publishing. The queue does not change the settings a run was queued with, so the schema settings bump in both scheduled workflows is still part of the cutover.

## Reporting a problem

Report a wrong, missing or stale catalog entry as an issue in this repository. Name the asset (for example `osv-malicious.json`) and the entry, and leave host, endpoint and account identifiers out of the report: the catalogs are public threat-intelligence data and the issue tracker is public too.
