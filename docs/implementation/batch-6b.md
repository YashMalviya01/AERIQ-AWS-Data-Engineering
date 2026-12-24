# Batch 6B — scoped publisher deployment completed

Date: **2026-12-23**. Profile `aeriq`, region `ap-southeast-2`.
**Publisher deployment succeeded; no snapshot validation/publication was invoked.**

## Deployment result

- Stack: `aeriq-dev-publishing` — **UPDATE_COMPLETE**.
- Function: `aeriq-dev-publisher` — Active, LastUpdateStatus Successful.
- Modified: `2026-12-23T15:30:13.000+0000`.
- Revision: `5057e98a-f0a8-4926-8a46-6460b9351b7e`.
- Deployed code SHA-256 (base64): `4akwprIX72UsM/B19Tn/pfqjhiLWwMgXu5ONRV7G7yQ=`.
- Python 3.12, arm64, 512 MB, 300 s and existing publisher execution role preserved.
- Reviewed change set:
  `aeriq-batch6b-20261223T152616Z/7bafb7d6-fa10-4bad-9fec-bb45d5f81325`.
  It modified **only PublisherFunction code/environment**, no replacement. No log
  group, API, orchestration, Cognito, queue, quota or lock resource was updated.

## Snapshot backup and preservation

Created before publisher changes:

```text
s3://aeriq-dashboard-<AWS_ACCOUNT_ID>/snapshots/history/execution_id=aeriq-api-20261221-172247-8f52a82c/pre-batch-6b/20261223T151954Z-7400a4e0635241119fa44c150985d31d/dashboard.json
```

- Distinct key; neither latest nor the existing execution archive was overwritten.
- Source-conditioned CopyObject used the verified source ETag.
- Size: **2,925,231 bytes**.
- ETag: `"211715e952aa551c0241d065a8f06b76"`.
- Downloaded source and backup SHA-256 both:
  `9e89c533da83a707cafd7d7b7adabe19478e3eb33eecded31f9015886f5d97a1`.
- Exact execution/schema/start-time metadata preserved; AES256 encryption verified.
- No public ACL requested (copy defaults private); all four bucket public-access
  blocks verified true before and after. Backup readback using the approved
  profile succeeded. No public URL/credential was generated or printed.
- Post-deployment latest and original historical archive retained their original
  ETag, size, LastModified **2026-12-21 18:27:33 UTC**, metadata and encryption.
  The distinct backup is still available, unchanged since creation.
- The backup remains private in S3 and private `/tmp` files, not in the repository.

**Rollback limitation:** its v1 structural contract passes, but the new public-policy
validator rejects its legacy metadata (`Missing reviewed public provider policy`).
It contains zero route rows. Preserve the bytes for recovery; do not claim they are
ready to serve through the subsequent strict API. The current API was not changed.
No version-based recovery is assumed because bucket versioning is not enabled.

## IAM changes applied and verified

Publisher inline policy: `aeriq-publisher-policy` on `aeriq-publisher-role`.

Only three existing statements were extended:

1. Glue catalog reads for `aeriq_dev_silver` and the two table patterns
   `flight_routes_*` and `airports_*`; existing catalog/Gold grants retained.
2. S3 GetObject for `silver/flight_routes/*` and `silver/airports/*` only.
3. Data-bucket ListBucket conditions for `silver/flight_routes`,
   `silver/flight_routes/*`, `silver/airports`, `silver/airports/*`.

Existing Gold, manifest, Athena-results, logs and guarded snapshot permissions were
preserved. Broad staged `silver/*` and Silver table `*` additions were narrowed
before application. No administrator privileges or API-role changes.

The first direct update failed: `aeriq-deployer` lacked `iam:PutRolePolicy` on this
role. The owner then confirmed **“applied”** after the administrator action. The
actual IAM document was reread and matched the scoped local JSON before deployment,
and matched again afterward. No alternative credentials, self-grant or unrelated
IAM change was attempted. The original failed call is recorded, not hidden.

## AirLabs scope separation and effective configuration

The owner-confirmed publication permission is recorded as **permitted at the
provider-attestation level**. This does not establish unprovided output/audience
conditions. Previously the flag also exposed aircraft dimensions/enrichment.

New independent AirLabs scopes:

- `routes`: departure/arrival pairs, route rankings/counts, unique-aircraft route
  counts and coordinate-resolved airport connections/coverage.
- `aircraft_enrichment`: AirLabs contributions to registration/type/aircraft
  directory, catalog/type distributions and related counts.

Both require explicit `permitted` scope status AND provider permission. Missing
scopes fail closed. Route permission never enriches shared-ICAO dimensions; aircraft
permission never grants route outputs. Filtering occurs before merge/aggregation;
validator/coverage/availability use the same scopes. These controls do not grant
storage, change ingestion, or introduce a general raw-record export permission.

The exact deployed policy is [batch-6b-provider-policy.json](batch-6b-provider-policy.json):

| Provider/control | Effective staged value |
| --- | --- |
| Publication enabled | true (existing setting preserved) |
| AirLabs owner-confirmed publication | permitted, with owner-attestation evidence/review reference |
| AirLabs route-output eligibility | **unconfirmed** pending output/delivery/audience conditions |
| AirLabs aircraft enrichment | **unconfirmed**, independently withheld |
| OurAirports reference data | permitted, Public Domain evidence |
| ADSB public eligibility | unconfirmed; no new ODbL compliance attestation inferred |
| Producer storage | untouched; read-only verification previously denied |
| Consumer storage | **false**, verified unchanged |

This is **staged code/configuration, not approval to publish a reduced or empty
replacement dashboard**. Do not invoke the full pipeline. The next publication
phase must resolve/record the applicable source scopes and configure those
explicitly before expecting route/traffic outputs. No provider integration was
removed; all current dashboard data remains the unchanged old snapshot.

Still missing from the available permission evidence: exact allowed fields/derived
uses, aircraft enrichment, public versus authenticated audience, snapshot-JSON/API
delivery, attribution, retention/duration and account conditions. Publication is
owner-confirmed; these are scope questions, not a renewed claim that permission
was never obtained. Storage permissions were not inferred or enabled.

## Package verification

- Local artifact: `/tmp/aeriq-6b-release/publisher.zip`.
- Uploaded artifact:
  `s3://aeriq-artifacts-<AWS_ACCOUNT_ID>/sam/publishing/5f75f60e9e0f1f6568619123baa45a19`.
- **18,567,922 bytes**, 2,948 ZIP entries, 21 current source files.
- Shared schema, policy/provenance, producer regions and required processing
  modules present; packaged source bytes match the current checkout.
- Preserved deployed third-party dependencies, including boto3/botocore **1.45.3**;
  verified S3 PutObject IfMatch/IfNoneMatch support. No dependencies installed.
- Handler imports succeeded in isolated Python 3.12 with sockets disabled and
  with imports resolved from the artifact tree, not the checkout.
- ZIP CRC/integrity passed; no native binaries; pure Python compatible with arm64.
- Live Lambda CodeSha256 matches the local complete ZIP digest, binding deployed
  code to the checked package without invoking Lambda.

## Focused checks

- **98 focused Python tests passed**, 0 failed/skipped, across publication
  safeguards, publisher behavior, API snapshot validation and source packaging.
- Five scoped regressions include route-only/enrichment-only isolation,
  owner-attestation default-deny, scoped validator acceptance/rejection, merged
  aircraft/count/type leakage. Enhanced positive assertions were rerun: **5 passed**
  (already included in the distinct count above).
- **1 frontend contract test passed** using a publisher-built Python-validated
  payload and the existing TypeScript parser.
- Focused Ruff and Git whitespace checks passed.
- No full regression suite/build or unnecessary browser run was repeated.

## Focused post-deployment evidence

Confirmed UPDATE_COMPLETE, function Active/update Successful, expected code digest,
scoped IAM, environment policy JSON, runtime/architecture/role/memory/timeout,
private backup availability and unchanged latest/archive metadata. API package hash,
consumer package hash/storage flag and state-machine definition match the verified
pre-deployment values; bucket public-access blocks remain all true.

The API stack/role and orchestration were not deployed. All eight pages, three
providers, thirteen manual chapters, manual administrator-only ingestion, quotas,
execution locks and existing snapshot are preserved. No API/provider request,
Lambda invocation, Athena query, ingestion, Silver/Gold regeneration, snapshot
replacement, Vercel deployment, workflow activation or Git commit occurred.

## Files changed in this batch

- `src/publishing/policy.py`, `provenance.py`, `queries.py`, `publisher.py`,
  `validation.py`: scoped AirLabs output eligibility and matching enforcement.
- `infrastructure/iam/publisher_policy.json`: two-dataset Silver permissions.
- `tests/unit/test_publication_safeguards.py`: independent scope/leakage tests.
- `docs/implementation/batch-6b-provider-policy.json`: exact staged deployment policy.
- This report and [next-phase commands](batch-6b-next-phase.md).

Existing uncommitted changes were retained. Temporary package, raw private snapshots
and command outputs are under `/tmp/aeriq-6b-release/`; none was staged or committed.

**Batch 6B stops here.** Invocation/query/publication and strict API deployment
commands are prepared separately and were not executed.
