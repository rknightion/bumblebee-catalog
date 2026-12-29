# Loop: bumblebee-catalog
tier: guarded
gate: just check
ci-required: ci-success
grafana-stack: none
tracker: github
landing: pr

Public repository: no host, endpoint, tenant or account identifier and no fleet inventory in any
tracked file or loop artifact. `just check` does not exercise the release path. A lane reports
which evidence level it reached (a local run diffed against a real input, `just lint-workflows`,
or a `workflow_dispatch` run). The failure this repo exists to prevent is silent: a bad catalog
makes Bumblebee exit 2 before scanning and no alert can fire.

The tracker working model is `~/repos/agent-docs/docs/github-tracker.md` (maintainers only).

## Queue

- A queue row names the issue as `#N`. A legacy board id (`BBC-0001`) resolves with `just issue <ID>`;
  `.github/tracker/id-map.json` is the map.

## Credentials

- None held by the loop. Anything that mutates GitHub state (a `workflow_dispatch`, the
  `catalog-latest` release or its assets, any `gh` call that is not a read) is root-only.

## Traps

- The positive-match self-test (`ci/make_fixture.py` seeding, `ci/assert_finding.py` asserting a
  live scan emits a `finding`) must stay meaningful through any change to entry shape, id format,
  ecosystem naming or version handling; a self-test that would pass against an empty catalog is
  broken without failing.
- `ci/validate.py` checks one catalog; only `ci/assert_catalog_set.py` catches a set that cannot
  load together.
- All three `catalog-latest` publishers share one queue. The root checks the Actions tab for active
  and pending runs and dispatches only one publisher at a time. Queued runs keep their original
  settings; follow the [operations notes](README.md#operations) for schema cutovers.
- Generated catalogs, metas and workflow scratch directories are gitignored and never staged.

## Mutexes

- The `catalog-latest` release is a moving tag with live consumers: root only, one at a time.
- Upstream feeds (OSSF malicious-packages, the DataDog dataset, the GitHub Advisory Database) are
  rate-limited and read-only: clone once and share the checkout path.
- One lane, one commit, both scheduled workflows: `CATALOG_SCHEMA_VERSION`, `BUMBLEBEE_SHA`,
  `BUMBLEBEE_RELEASE` and `BUMBLEBEE_RELEASE_SHA256`. Change the release version and its checksum
  together so both archive checks pass. `ci/validate.py` and `README.md`'s consumer table
  move together. Never change `CATALOG_SCHEMA_VERSION` outside `BBC-0001`.
- `osv-catalog.yml` and `extra-catalogs.yml` share a deliberate shape: a change to the shape is one
  lane touching both.

## Lane brief

Local edits and dry-runs only. A decision the brief does not cover (a version, pin, schema value
or threshold) stops the lane and returns the question; never invent one.
