# Batch 6A — live AWS read-only verification

Verified **2026-12-23**, collection completed at **15:17 UTC**. Profile `aeriq`,
region `ap-southeast-2`, account `<AWS_ACCOUNT_ID>`. The caller identified in denied
responses is `aeriq-deployer`. No credentials or secret parameter values were read
or printed. No new local implementation, licensing research or completed tests
were repeated.

## Decision

**Yes: the retained validated Gold run and its pinned Silver inputs provide a
technical path to restore route intelligence without new ingestion.** Route data
is not absent. The deployed publisher deliberately excludes it with `WHERE 1 = 0`.

Restoration is not a flag-only change: deploy the already-prepared safeguarded
publisher, grant its missing Silver read permissions, provide reviewed publication
configuration, and regenerate the complete snapshot from the SAME execution.
Do not start the ingestion state machine. All live changes, Athena queries,
Lambda invocations and snapshot replacement still need separate approval.

AirLabs publication permission remains **owner-confirmed**. Conditions not supplied
are listed below; this report does not reverse that confirmation or assert a
blanket prohibition.

## Verified execution, run identity and route availability

| Item | Deployed evidence |
| --- | --- |
| Latest successful execution | `aeriq-api-20261221-172247-8f52a82c` |
| Execution started / stopped | 2026-12-21 **17:22:47.512 UTC** / **17:31:28.586 UTC** |
| Gold processing run | `d73ebf8c3c1c4ca28ca9fe5ac41c9439` |
| Pinned Silver processing run | `85b1a47b024a4d009f7c02be1f31cc20` |
| Gold validation | SUCCESS; **15 tables**, **97 passed checks**, **0 failed**, publication_status SUCCESS |
| Gold metrics | SUCCESS; 15 created tables; same Gold/Silver IDs |
| Historical Gold `dim_routes` | **7,502** routes, from the recorded validation/metrics |
| Historical airport resolution | **7,437 resolved**, **65 unresolved** routes |
| Historical Silver flight observations | **9,842** valid AirLabs route-source rows, 0 rejected, 0 duplicates removed |
| Complete-route reconciliation | **9,676** observations, actual=expected, passed |
| Historical airport reference rows | **86,581** valid Silver airport rows |

The execution manifest metadata matches the selected execution ID. Its body records
SUCCESS / `dashboard_validated`; that historical stage label alone is not proof
of current publication. The separate S3 snapshot evidence below establishes what
latest object exists. Gold metrics' `publication_status=NOT_PUBLISHED` reflects
ETL timing; Gold **validation** subsequently records SUCCESS, so it does not fail
the current publisher gate. All 15 expected Gold tables are still registered.

Targeted S3 listings (`max-keys=1`, no raw record downloads) found a nonempty data
object and no additional listing page for each required prefix:

| Retained input | Object bytes |
| --- | ---: |
| Gold route dimension | 837,294 |
| Gold aircraft positions | 7,849,024 |
| Gold trajectories | 1,236,835 |
| Gold atmospheric observations | 2,426,046 |
| Gold network statistics | 3,096 |
| Pinned Silver flight_routes | 1,152,706 |
| Pinned Silver airports | 5,518,711 |

Glue confirms provider columns on the four row-level Gold facts and both Silver
inputs; merged Gold dimensions lack provider columns. The pinned Silver route
schema includes departure/arrival ICAO/IATA, observation time, ICAO aircraft,
registration/type and complete-route flags. Airports retain code, coordinate and
provider fields. This matches the safeguarded reconstruction requirements.

**Limits:** row counts above are historical validated counts, not fresh counts.
No Parquet records or footers were read and no Athena query was run. Recomputed
eligible route counts and exact payload size must be checked during the separately
approved publisher validation. Existing limits publish at most 1,000 resolved
route rows; 65 historically unresolved pairs are not fabricated into globe arcs.

## Confirmed deployed root cause and artifact differences

Read the two CloudFormation-referenced deployment ZIPs from the artifacts bucket.
Their SHA-256 digests match each function's live `CodeSha256`, tying the inspected
source to the deployed configuration without invoking either function.

- Publisher `src/publishing/queries.py` contains `WHERE 1 = 0` in its route query.
  This unconditionally removes route rows regardless of existing Gold routes.
- Its hardcoded source metadata reports `airlabs: excluded_permission_not_established`
  and `airlabs_storage: disabled`. Those labels do not incorporate the owner's new
  confirmation and do not establish the producer's actual storage configuration.
- The live publisher does not read `PUBLICATION_PROVIDER_POLICY`, does not pin
  Silver through the revised reconstruction path, and lacks `policy.py`,
  `provenance.py`, shared `snapshot_contract.json` and producer `regions.py`.
- The live API is also the older artifact: no shared publisher validator/schema.
- The existing publisher SDK is vendored: boto3 **1.45.3**, botocore **1.45.3**,
  s3transfer **0.19.4**, jmespath **1.1.0**, python-dateutil **4.0.0**, urllib3 **2.8.1**.
  Its S3 service model includes **IfMatch and IfNoneMatch** for PutObject.
  Preserve these verified compatible SDK dependencies when packaging; do not
  replace them blindly with an unverified managed runtime SDK.

The existing local safeguarded implementation already replaces unconditional
route exclusion with provider-before-aggregate reconstruction. Do not simply
remove `WHERE 1 = 0` in the old deployed publisher: that would omit the completed
provider and merged-dimension safeguards.

## Infrastructure/configuration verified

All four recorded stacks are **UPDATE_COMPLETE**: ingestion, API, publishing and
orchestration. All six functions use Python 3.12 / arm64:

| Function suffix | Memory MB | Timeout seconds |
| --- | ---: | ---: |
| ingestion | 512 | 600 |
| consumer | 1,024 | 120 |
| processing | 1,024 | 900 |
| orchestration | 256 | 30 |
| publisher | 512 | 300 |
| api | 256 | 15 |

- Consumer effective `AIRLABS_STORAGE_ALLOWED` is **false**, unchanged.
- Producer SSM storage flag: **unverified — GetParameter denied**. No secret key
  parameter was requested. Do not describe both storage gates as verified false.
- Publisher effective `PUBLICATION_ENABLED` is **true**;
  `PUBLICATION_PROVIDER_POLICY` is **absent**. The deployed publishing template
  lacks the new `PublicProviderPolicy` parameter.
- State machine is ACTIVE. Publication uses **validate_only:false**, requires
  SUCCESS and matching execution identity, then records success/releases lock.
  **No publication-stage enablement/toggle is needed.** No state machine change is
  required just to restore routes from the retained execution.
- Workgroup is ENABLED, effective Athena Engine 3, SSE-S3 query results, expected
  bucket owner set, **100 MiB per-query scan cutoff**; enforcement is false.
  `GetWorkGroup` was metadata-only, not a query execution.
- Both data and dashboard buckets have all four public-access-block flags **true**
  and default **AES256** encryption. Bucket policy status reads were denied.
- Both `GetBucketVersioning` calls returned no versioning status: **versioning is
  not enabled**. Do not rely on VersionId rollback.
- Actual data-lake lifecycle: Athena results expire 7 days, quarantine 30 days,
  incomplete uploads aborted after 7 days. Dashboard lifecycle only aborts
  incomplete uploads; no snapshot-history expiry rule was returned.
- Deployed API CloudFormation template contains Cognito JWT protection and the
  loopback CORS parameter. Effective Gateway route/CORS reads were denied, so
  drift/effective settings were not certified.

## Current snapshot and rollback evidence

| Property | Value |
| --- | --- |
| Latest key | `snapshots/latest/dashboard.json` |
| Content length | **2,925,231 bytes** (below 4 MiB; new payload size not yet known) |
| Last modified | **2026-12-21 18:27:33 UTC** |
| ETag | `"211715e952aa551c0241d065a8f06b76"` |
| Metadata execution ID | `aeriq-api-20261221-172247-8f52a82c` |
| Metadata execution start | `2026-12-21T17:22:47.512000+00:00` |
| Schema metadata | `1.0` |
| VersionId | Absent |

The corresponding `snapshots/history/execution_id=<same ID>/dashboard.json`
exists with the same size, ETag and modification time. Snapshot bodies were **not**
downloaded; schema/public-permission compatibility is not established by HEAD.
The inspected old publisher emits legacy policy metadata incompatible with the
new strict API, so assume a coordinated migration is needed until the actual
body is separately approved for offline inspection.

**Important:** republishing the SAME execution writes the SAME history key.
Without S3 versioning, the current historical object will be overwritten too.
Before any later publication, preserve the current object under a **distinct,
private recovery key** (or approved private download) and verify its ETag/hash.
Do not assume the ordinary archive key preserves the pre-migration snapshot.
An existing snapshot is not automatically a compliant rollback candidate.

## Exact required IAM changes (NOT applied)

Publisher role: `aeriq-publisher-role`, inline policy `aeriq-publisher-policy`.
Current policy permits Gold reads only. Add the following alongside existing
Gold/manifests/results/snapshot grants:

1. Under existing `glue:GetDatabase`, `GetTable`, `GetTables`, `GetPartitions` actions:
   - `arn:aws:glue:ap-southeast-2:<AWS_ACCOUNT_ID>:database/aeriq_dev_silver`
   - `arn:aws:glue:ap-southeast-2:<AWS_ACCOUNT_ID>:table/aeriq_dev_silver/flight_routes_*`
   - `arn:aws:glue:ap-southeast-2:<AWS_ACCOUNT_ID>:table/aeriq_dev_silver/airports_*`
   The existing catalog ARN is already granted.
2. `s3:GetObject` on:
   - `arn:aws:s3:::aeriq-data-lake-<AWS_ACCOUNT_ID>/silver/flight_routes/*`
   - `arn:aws:s3:::aeriq-data-lake-<AWS_ACCOUNT_ID>/silver/airports/*`
3. Extend the existing data-bucket `s3:ListBucket` prefix condition with
   `silver/flight_routes`, `silver/flight_routes/*`, `silver/airports`,
   `silver/airports/*` (preserving existing prefixes).

The staged local publisher IAM file currently grants broader `silver/*` and
Silver table `*` resources. Narrow it to the two required datasets in the next
approved change set rather than granting unrelated Silver data unnecessarily.
No new public bucket permission, provider-secret access or storage grant is needed.
Existing `s3:PutObject` grants cover guarded snapshot publication; conditional
writes do not need a new IAM action.

The deployed API inline policy exactly matches its local file. **No API runtime
IAM change is identified** for the shared validator or route display. External
publisher IAM is not automatically changed by deploying its Lambda stack: that
stack references an existing role; apply its reviewed inline-policy change
explicitly through the approved deployment mechanism.

Separate read-only verifier gaps (not publisher runtime grants):
`ssm:GetParameter` on the exact non-secret storage flag;
`s3:GetBucketPolicyStatus` on the two named buckets;
`lambda:GetFunctionConcurrency` on publisher/API;
`lambda:GetPolicy` on ingestion;
`events:ListRuleNamesByTarget`, scoped as supported by that list API;
`scheduler:ListSchedules`; and `apigateway:GET` on the exact API and route paths.
Do not grant broad administrator rights to resolve these gaps. No grant was made.

## Permission assessment preserved

Owner-confirmed: AirLabs publication permission was obtained directly; intended
use is dashboard display. Remaining **specific conditions needing evidence**:
permitted fields/derived route and unique-aircraft outputs, aircraft enrichment,
public vs authenticated audience, delivery through the public snapshot JSON API,
required attribution, existing-input storage/retention, duration and any account
conditions. Do not misreport these as proof that permission was not obtained.

The current coarse AirLabs policy flag also enables aircraft dimensions/type
aggregates. Set it to permitted only for a reviewed scope that covers those
outputs, or introduce the necessary narrower gates before deployment. OurAirports
coordinate eligibility is independent. ADSB ODbL compliance remains separate; an
AirLabs decision must not silently grant ADSB eligibility. Neither producer nor
consumer storage flags need to be enabled to regenerate from lawful retained data.

## Exact deployment sequence — proposed, NOT executed

1. Finish scope conditions/review reference and choose the approved audience/API
   delivery. Finalise the explicit provider JSON; do not deploy default `{}` if
   the intention is to preserve eligible aviation metrics. No access model change
   is implicitly authorised by this report.
2. Close the necessary read-only verification gaps or record the remaining risk.
   Approve an actual snapshot-body download for compatibility/backup review.
   Preserve deployed code ZIPs, original templates/policies, current ETag and a
   **distinct** lawful private snapshot backup; there is no S3 version rollback.
3. Package fresh source trees with the shared schema in BOTH functions, publisher
   regions/provenance/runtime modules, and the verified vendored SDK. Commands
   below prepare release artifacts without changing source or deployed resources.
4. Review and explicitly apply the minimal publisher Silver IAM delta; retain the
   previous policy document for recovery. No ingestion-role or storage changes.
5. Deploy the publisher stack with new code AND `PublicProviderPolicy` supplied
   explicitly. Preserve Environment/DataBucket/DashboardBucket parameter values.
   `PUBLICATION_ENABLED` remains true only as approved; never invoke the deployed
   old publisher to “try” routes. Do not change the state machine or run it.
6. With separate invocation/query approval, invoke the new publisher **validate-only**
   for `aeriq-api-20261221-172247-8f52a82c`. This runs Athena queries and is outside
   the current read-only approval. Reconstruct the COMPLETE snapshot from the
   pinned Gold/Silver runs, check policy/attribution, route/aircraft/coverage values,
   size, contract and run identity. Fresh eligible counts may differ from old
   recorded private counts; no counts are invented.
7. After explicit snapshot-publication approval, publish for that SAME execution
   through the safeguarded publisher, not direct JSON editing or a full pipeline
   execution. Archive-first and IfMatch/IfNoneMatch/stale-run checks remain intact.
   Current latest has the same execution-start identity, so the equal-start check
   should permit regeneration; re-read ETag before acting and respect CAS conflicts.
8. Verify the newly written snapshot against both contracts/policy, then deploy the
   strict API package. Deploying the strict API FIRST risks rejecting the current
   legacy object. API parameters have the same names as the deployed stack; preserve
   their values, especially Cognito/CORS. No API IAM addition is needed.
9. Publish the approved frontend release separately and verify actual permitted
   route rankings and arcs, distinct historical trails and recruiter/admin access.
   All three providers remain integrated. No new ingestion is needed for this path.

## Packaging commands for the next approved release (NOT run in Batch 6A)

These use the already-installed local tooling and the verified deployed dependency
ZIP. Do not use old `build/` overlays or install new dependencies just to package.
The ZIPs below are local; `sam package` at the end performs S3 writes and therefore
must wait for explicit deployment approval.

```sh
umask 077
release_dir=$(mktemp -d /tmp/aeriq-release-6b.XXXXXX)
.venv/bin/python scripts/local/package_lambdas.py --output "$release_dir/packages"
.venv/bin/python - "$release_dir" /tmp/aeriq-6a-verification/publisher-deployed.zip <<'PY'
import hashlib, base64, json, shutil, sys
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
release, old_zip = Path(sys.argv[1]), Path(sys.argv[2])
expected = 'uwxqgqXjC8bOBCgAi5JbCOZu5UbD0ivdIBazdmrhA1Y='
assert base64.b64encode(hashlib.sha256(old_zip.read_bytes()).digest()).decode() == expected
# Preserve existing compatible third-party dependencies, never old src or envs.
with ZipFile(old_zip) as archive:
    for item in archive.infolist():
        p = PurePosixPath(item.filename)
        assert not p.is_absolute() and '..' not in p.parts
        if (item.is_dir() or not p.parts or p.parts[0] == 'src'
                or '__pycache__' in p.parts or p.suffix == '.pyc'
                or any(part.startswith('.env') for part in p.parts)):
            continue
        dest = release / 'packages/publisher' / Path(*p.parts)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(archive.read(item))
for target in ('publisher', 'api'):
    shutil.make_archive(str(release / target), 'zip', release / 'packages' / target)
for target, template_dir, old_path in (
    ('publisher', 'publishing', '../../build/publisher/'),
    ('api', 'api', '../../build/api/'),
):
    text = Path(f'infrastructure/{template_dir}/template.yaml').read_text()
    assert old_path in text
    (release / f'{target}.yaml').write_text(text.replace(old_path, str(release / f'{target}.zip')))
PY
```

Before using the observed artifact hash in a later batch, recheck deployed revisions
if anything has changed. A changed revision requires reinspection, not disabling
the integrity assertion. Source-only API continues to use the runtime boto3 for
reads, as today; publisher preserves the inspected conditional-write-capable SDK.

After explicit approval for artifact uploads ONLY:

```sh
sam package --template-file "$release_dir/publisher.yaml" \
  --s3-bucket aeriq-artifacts-<AWS_ACCOUNT_ID> --s3-prefix sam/publishing \
  --output-template-file "$release_dir/publisher.packaged.yaml" \
  --profile aeriq --region ap-southeast-2
sam package --template-file "$release_dir/api.yaml" \
  --s3-bucket aeriq-artifacts-<AWS_ACCOUNT_ID> --s3-prefix sam/api \
  --output-template-file "$release_dir/api.packaged.yaml" \
  --profile aeriq --region ap-southeast-2
```

Use reviewed CloudFormation UPDATE change sets, with role
`arn:aws:iam::<AWS_ACCOUNT_ID>:role/aeriq-cloudformation-role`, for
`aeriq-dev-publishing` and later `aeriq-dev-api`. Supply JSON parameter files to
avoid shell quoting errors: previous values for publisher Environment/DataBucket/
DashboardBucket plus the NEW reviewed `PublicProviderPolicy`; all eight API
parameters use previous values unless a separately approved audience/CORS change
requires otherwise. Do not activate deployments through an unreviewed workflow.

## Rollback without ingestion

- **Before republishing:** create a distinct approved private recovery copy/body,
  validate its rights/schema and retain exact hash/metadata. The usual same-execution
  archive will be overwritten and bucket versioning is not enabled.
- Retain the observed publisher/API ZIPs and original IAM/template configuration.
  They are historical recovery evidence, not automatically acceptable guarded
  production rollback artifacts; the old publisher lacks completed safeguards.
- If a new publication is wrong, stop further releases; do not trigger the pipeline.
  Validate a previously compliant snapshot against the deployed API/policy; archive
  recovery content under a distinct key first, re-read latest ETag, and replace
  latest only through an explicitly approved recovery process using IfMatch and
  execution-order checks. Never use an unconditional copy to latest.
- If the only backup is legacy/incompatible or permission scope does not cover it,
  do not relax the API or provider gates. Regenerate a compliant fallback from the
  SAME retained Gold/Silver inputs under separately approved query/publication
  actions, or retain an explicit unavailable state. No ingestion is required.
- An ordinary stale-run publication must remain rejected. Same-execution recovery
  does not justify changing IDs, timestamps or policy evidence to evade safeguards.

## Read-only limitations and completion boundary

Denied reads prevent certification of the producer storage flag, API Gateway
actual authorizer/CORS, reserved concurrency, bucket-policy status, function
resource policy and absence of schedules. No alternate credentials or workaround
was used. Scoped EventBridge/Scheduler checks were attempted once per target;
their denial does not prove absence of scheduled ingestion.

No live infrastructure was modified. No Lambda function was invoked. No Step
Functions execution was started/redriven. No Athena query was executed. No aviation
provider API was called, snapshot body/replacement published, dependency installed,
or Git change committed. S3 downloads were limited to existing manifests and
verified Lambda deployment artifacts; aviation-data availability used metadata.
Raw read evidence is private in `/tmp/aeriq-6a-verification/`, not staged in Git.

The approved read-only verification is complete to the extent permitted by the
current credentials. Technical reuse is supported by deployed evidence; deployment,
permission-condition review and publication remain distinct approval steps.
