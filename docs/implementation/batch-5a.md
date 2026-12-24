# Batch 5A: reliability and public publication

This batch changes repository code only. It does not establish deployed settings,
provider permissions, or the contents of the currently published AWS snapshot.

## Provider decisions

All three integrations and their private processing paths remain implemented.
The producer's SSM `airlabs-storage-allowed` and the consumer's
`AIRLABS_STORAGE_ALLOWED` are unchanged. The publisher neither reads nor changes
those settings and reports storage permission as **not observed**, rather than
claiming it is disabled. A storage flag never grants public redistribution rights.

`PUBLICATION_PROVIDER_POLICY` is JSON keyed by `adsb`, `airlabs`, and
`ourairports`. The publisher template exposes it as `PublicProviderPolicy`, whose
default is `{}`. Missing providers are **unconfirmed** and excluded. Decisions
can have `status: unconfirmed`, `prohibited`, or `permitted`. A `permitted`
decision requires nonempty `evidence` and `review_reference` strings. These must
be non-sensitive references suitable for public metadata. They are operator
attestations after review, not an automated verification of a license.

No provider is marked permitted by default. Do not populate a permitted decision
until the applicable terms and intended use have actually been reviewed. No
provider permission was verified during this implementation.

Required official evidence before approval:

- ADSB.lol: the applicable dataset/API terms and licensing statement at
  <https://www.adsb.lol/docs/privacy-license>, including any ODbL attribution,
  database redistribution and derived-output obligations applicable to AERIQ.
- OurAirports: the data declaration and terms for the actual reference dataset at
  <https://ourairports.com/data/>. Record the reviewed version/date and attribution.
- AirLabs: the official terms applicable to the user's account/subscription,
  retention/storage restrictions, and explicit permission for public dashboard
  records, enrichment, aggregates and route outputs. Obtain written confirmation
  where account terms do not establish those rights. API access alone is not
  permission. <https://airlabs.co/> identifies the provider, not a grant of rights.

The existing attribution links and license labels remain in snapshots. Labels
identify the review starting point; they do not override unconfirmed eligibility.

## Provenance and public reconstruction

Bronze inventory enforces dataset/provider identity; Silver preserves `provider`
and source lineage. Several Gold dimensions and aggregated facts lose that
lineage. The public publisher therefore filters row-level Gold position,
trajectory, atmospheric and network facts **before** ranking/aggregation, and
uses the Silver run recorded by the validated Gold manifests for airport and
route reconstruction. Unknown providers are excluded even if another provider
is permitted.

Aircraft registration/type selection, type distributions/catalog, regional/daily/
hourly traffic, distributions, route resolution and coverage are recomputed from
eligible inputs. AirLabs can contribute aircraft enrichment and routes when
reviewed permission exists; airport connection coordinates additionally require
eligible airport data. No route feature has been removed or permanently disabled.
Raw Gold table counts and route-validation manifests are withheld from public
snapshots, while private processing/validation reports remain unchanged.

A restricted dataset is represented by empty row arrays, null unavailable metric
counts, and explicit availability metadata. A permitted but genuinely empty
sample may have zero counts. Generation freshness is independent of source
observation time and pipeline status.

## Snapshot contract

`src/publishing/snapshot_contract.json` defines the structural contract used by
both Python and TypeScript. Semantic validation checks execution identity,
status-count reconciliation, unique aircraft identifiers and position coverage.
The 4MiB UTF-8 JSON limit, validated Gold gates, archive-first write, stale-run
rejection and conditional latest replacement remain enforced.

Publication and API retrieval also validate the recorded public provider policy.
Legacy snapshots lacking sufficient evidence are rejected by the public API;
they must be regenerated through the safeguarded publisher after review. The
browser retains safe version-1 structure support, including nullable metrics.
Previously cached valid data survives failed/paused refreshes.

## Packaging and future deployment prerequisites

No deployment was performed. When deployment is separately authorized:

- Package `src/publishing/snapshot_contract.json`, `validation.py`, `config.py`,
  `policy.py`, and package initializers with the API Lambda. The API now uses the
  same validation implementation as the publisher.
- Package the complete publisher modules and the existing
  `src/ingestion/producer/regions.py` configuration with the publisher Lambda,
  alongside its existing processing/runtime dependencies.
- Apply the reviewed publisher IAM changes for reading the pinned Silver catalog
  and S3 data. The local policy was updated; deployed IAM was not changed.
- Review actual provider evidence and explicitly configure `PublicProviderPolicy`.
  The default intentionally publishes no provider records or activity totals.
- Verify Athena Engine 3 execution, scan cost and runtime budget in an authorized
  later batch. Offline SQL execution tests do not certify deployed Athena behavior.
- Regenerate legacy snapshots only through the safeguarded publication path.

## Local verification

Focused pytest and Vitest suites cover publication, API retrieval, mixed-source
reconstruction, contracts, loading, cache retention, paused/error states and
freshness. The frontend reliability suite also passes a real publisher-built,
Python-validated payload directly to the TypeScript parser.

`tests/browser/verify_reliability.cjs` starts an isolated loopback Vite server,
uses an existing Playwright/Chrome installation, blocks nonlocal browser traffic,
and uses only test fixtures. Set `PLAYWRIGHT_MODULE` to an existing installation
when Playwright is not on the module path; optionally set `CHROME_EXECUTABLE`.
It checks real animations, all eight routes, thirteen manual chapters, cached
navigation, delayed/invalid/failed responses, paused refresh and client freshness.
It does not install dependencies or call a production API.

The KPI defect was reproduced with real Motion: route-mounted stagger children
retained their hidden entrance state despite populated data. Each stagger item
now explicitly owns its visible animation target and preserves indexed entrance
timing. No forced reload or data-fetch delay was introduced.

## Files changed in this batch

Backend and infrastructure:

- `src/api/dashboard.py`
- `src/publishing/handler.py`
- `src/publishing/publisher.py`
- `src/publishing/queries.py`
- `src/publishing/validation.py`
- `src/publishing/policy.py` (new)
- `src/publishing/provenance.py` (new)
- `src/publishing/snapshot_contract.json` (new)
- `infrastructure/publishing/template.yaml`
- `infrastructure/iam/publisher_policy.json`

Frontend:

- `frontend/tsconfig.json`
- `frontend/src/api/contract.ts` (new)
- `frontend/src/api/snapshot.ts`
- `frontend/src/api/queries.ts`
- `frontend/src/components/layout/ApplicationShell.tsx`
- `frontend/src/components/motion/AnimationPrimitives.tsx`
- `frontend/src/components/pipeline/PipelineArchitecture.tsx`
- `frontend/src/components/ui/SnapshotQueryStatus.tsx` (new)
- `frontend/src/pages/AnalyticalDashboardPage.tsx`
- `frontend/src/pages/FlightRadarPage.tsx`
- `frontend/src/pages/AircraftExplorerPage.tsx`
- `frontend/src/pages/PipelineMonitoringPage.tsx`
- `frontend/src/pages/FlightManualPage.tsx`
- `frontend/src/lib/format.ts`
- `frontend/src/lib/snapshotFormat.ts`
- `frontend/src/lib/snapshotClock.ts` (new)
- `frontend/src/types/api.ts`

Tests and documentation:

- `tests/unit/test_dashboard_publisher.py`
- `tests/unit/test_api_dashboard.py`
- `tests/unit/test_publication_safeguards.py` (new)
- `tests/fixtures/dashboard_snapshot.json` (new, test-only data/evidence)
- `tests/browser/verify_reliability.cjs` (new)
- `frontend/src/test/fixtures.ts`
- `frontend/src/test/aircraftPages.test.tsx`
- `frontend/src/test/dashboardQueries.test.tsx`
- `frontend/src/test/pipelineIntegration.test.tsx`
- `frontend/src/test/reliability.test.tsx` (new)
- `frontend/src/test/publisherContract.test.mjs` (new)
- `docs/implementation/batch-5a.md` (new)

Earlier working-tree edits were retained, including `.gitignore`, the API
template, orchestration definition, publication workflow tests, and the initial
publisher enablement/timestamp/attribution changes. The frontend was already
untracked before this batch; it remains untracked. No Git index changes were made.

## Verification result

- 106 focused Python tests passed.
- 62 distinct frontend tests passed across the focused runs (10 test files).
- Eight isolated browser scenarios passed with real Motion and no external
  browser requests. All eight pages and thirteen Flight Manual chapters were
  verified; unavailable publisher outputs stayed unavailable on every KPI page.
- Frontend type checking, focused ESLint, Ruff and tracked diff whitespace checks
  passed. No production build or full regression suite was run.

AWS services were not invoked; ingestion, provider calls, deployments, dependency
installation and Git commits were not performed. Temporary browser contexts and
the isolated test servers were closed. The pre-existing development server was
left running.
