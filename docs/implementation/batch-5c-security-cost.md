# Security and cost audit — 2026-12-23

## Security scope and findings

Local tracked + untracked source, relevant ignored env files, Git history,
configuration/templates, auth, IAM and dependency metadata were inspected.
`scripts/local/security_scan.py` checks candidate patterns without printing their
values; 185 historical Git blobs had no matches. It found a credential assignment
at `.env:1`, which is already ignored. No key/token value was displayed or copied.
Keep it private; if it has ever been shared, revoke/rotate via the provider's
approved account process. No evidence of a committed key was found by this scan;
it is a heuristic, not proof that every possible encoded secret is absent. System
`~/.aws` credential contents were not read. No credentials were rotated.

Ignore verification passed for `.env`, frontend env overrides, `data/`, `.aws-sam/`
and frontend dist. Added explicit root/dashboard snapshot output exclusions and
`.vercel/`; test-only fixtures and the shared schema remain intentionally included.
Never stage generated aviation data or build trees. The frontend is still an
existing untracked tree; this audit did not stage or commit it.

AirLabs keys are retrieved by the producer from the dedicated SSM secret only
when storage is enabled, sent server-side, and not placed in VITE variables.
Provider errors are sanitised rather than echoing request URLs containing keys.
Producer SSM and consumer environment storage gates remain unchanged; neither
publication policy nor recruiter login bypasses them.

The API uses generic client error messages, request IDs/types in logs, no-store
responses and nosniff. JWT verification is delegated to API Gateway; backend
access-token/group checks enforce admin routes. Do not invoke the Lambda directly
as a public substitute for the Gateway verifier. Cognito is admin-provisioned,
PKCE/OAuth-code with a public no-secret client, TOTP MFA, expiry handling and
in-memory access-token storage; callback transaction state uses session storage.
A local OIDC browser test exposed duplicate Strict Mode callback exchanges and
unhandled rejected-callback promises. Single-use initialization and explicit
error recovery are now implemented; recruiter/admin/rejected flows passed with
local signed identities. This is not a live Cognito certification.
CORS is origin-scoped in repository configuration, not a deployed-state assertion.

Publisher IAM is scoped to its workgroup, Silver/Gold catalogs, required S3
prefixes, manifests and dashboard snapshots. API IAM reads only latest data,
uses the exact state machine and restricts the lock key. Some ListBucket grants
remain bucket-wide (existence checks need reliable missing-key behavior); review
prefix-constrained conditions with real AWS tests before narrowing them. Policies
contain concrete dev account/region ARNs; do not reuse unchanged in other accounts.
Actual role boundaries, SCPs and bucket protections are unverified. Existing S3
lifecycle JSON does not establish private ACLs, block-public-access, TLS-only bucket
policies, encryption or versioning on live buckets; use the approved read-only
verification next. No public bucket change was made.

Execution locks use conditional acquisition and owner-only deletion/consistent
reads. Separate executions cannot both ingest past the state machine lock gate.
An API precheck race can start two state machines, but the lock gate rejects the
second owner. Failed/cancelled orchestration intentionally retains a lock when
safe release cannot be established. Never auto-delete an old lock based only on
age: inspect the owner, state-machine terminal status, queue/processing state and
manifests, then approve recovery. There is no arbitrary TTL-based lock release.

## Dependency audit

`npm audit --json` completed against the registry: **2 high-severity package
findings**, jsdom (direct development dependency) and parse5 (transitive through
jsdom), from one parse5 advisory. Both are development/test tooling, not production
frontend dependencies. Advisory:
https://github.com/advisories/GHSA-wp8c-jm64-5g84 . Reported affected parse5 range:
>=7.0.0 <8.1.1; npm suggests jsdom 29.1.1, a major upgrade. Do not claim a clean
all-dependencies audit; plan an isolated supported upgrade with tests rather than
forcing a transitive ESM/CJS override blindly. No packages were installed/updated.

OSV querybatch checked all **23 installed Python distributions**, not merely direct
requirements. One affected package: pyspark 3.5.4; GHSA-9437-39hj-3c93 and
PYSEC-2026-3966 refer to the same Spark History Server stored-XSS issue. Upstream
lists 3.5.8 as patched:
https://github.com/advisories/GHSA-9437-39hj-3c93 . Local Spark tests disable the UI;
Athena is the active processing engine and neither API/publisher package includes
PySpark. Still review the Glue runtime/History Server exposure and upgrade the
legacy/dev Spark toolchain separately; a dependency bump cannot patch an AWS-managed
Glue runtime. No exploit was attempted and no infrastructure was changed.

Package audits queried npm/OSV advisory services only; not aviation providers or
AWS. No vulnerability fix was assumed deployed. Production/development exposure
and required upgrade scope are recorded instead of hiding audit failures.

## Cost engineering (repository facts, not billing measurements)

| Area | Existing configuration/behavior | Recommendation; no live changes |
| --- | --- | --- |
| Ingestion | Manual admin execution; no ingestion schedule in the inspected templates. Producer 512 MB/600 s, consumer 1024 MB/120 s. | Preserve manual-only architecture. Measure actual duration/max memory before tuning; no invented monthly bill estimate. |
| Processing/publisher/API | Processing 1024 MB/900 s; orchestration 256 MB/30 s; publisher 512 MB/300 s; API 256 MB/15 s. Query executor deadlines/cancellation exist. | Check Gold/publisher elapsed time and memory in the next approved read-only phase before reducing limits. |
| Athena | Engine 3; default per-query scan cutoff 104,857,600 bytes (100 MiB). Workgroup enforcement is false. Publisher executes 18 queries. | Review enabling enforced workgroup settings after testing output/encryption compatibility; cutoff is per-query, not a daily/pipeline cap. Repeated reconstruction can scan the same run inputs. |
| Query results/storage | Data-lake lifecycle JSON proposes 7-day Athena results, 30-day quarantine and 7-day abandoned-upload cleanup. Artifacts cleanup exists. | Verify these lifecycle rules are applied; consider partition pruning and private data retention aligned with provider rights. No raw-data expiration policy is inferred from a JSON file. |
| Dashboard history | Snapshot archives written every approved publication; no history expiration in the inspected dashboard lifecycle JSON. | Keep rollback window first; propose bounded archive retention only after approved recovery requirements. |
| Logging | Lambda log groups inspected use 7-day retention. | Keep concise/sanitised logs; verify live retention and access. Do not enable verbose provider payload logging. |
| Step Functions | Sequential validation/processing stages; 31 states, overall timeout 10,800 s; Catch paths and identity checks. No ASL Retry blocks in current definition. | Do not add blanket retries that repeat ingestion/publication or expensive CTAS. Measure transitions per manual run before changing orchestration. |
| SQS | Long polling 20 s; 900 s visibility, 4-day queue retention, encrypted queue, DLQ maxReceiveCount=5. | Alarm and inspect DLQ; do not auto-redrive poison messages or duplicate provider fetches. |
| DynamoDB | PAY_PER_REQUEST; quota/state TTLs and conditional locks. | Retain on-demand for sporadic use. Do not trade correctness for fewer owner checks; investigate stuck locks manually. |
| Quotas | ADSB max 500/day, AirLabs max 1,000/month in config; atomic quota accounting and backoff/error paths. | Confirm actual plan quotas, do not raise them to make a demonstration pass. |
| Browser/API | One shared snapshot cache, no dashboard polling/focus/reconnect fetch. Admin execution polling is 15 s with in-flight protection and 30-min watchdog/abort. | Keep these limits. Worst-case long active admin monitoring is about 120 status polls; recruiter navigation does not create snapshot calls. User refresh still makes a real API read. |
| Alerts | Producer/consumer error, DLQ and queue-age alarms; EventBridge terminal-state notifications -> SNS; notification delivery retry up to 185/24 h. | Verify subscription/alarms and consider processing/publisher/API error/latency/budget alarms. Notification retries do not themselves trigger ingestion. |
| Public execution summary | Initial public latest GET uses Step Functions list (maxResults=1), plus dashboard/health GETs on shell startup. | Avoid claiming the dashboard has zero AWS reads. A backend summary cache is optional if measured traffic justifies complexity; none introduced here. |

No Cost Explorer/Billing/CloudWatch data was queried. Savings claims are limited
to measured client asset changes and observed cache behavior. Live cost figures,
actual policies/quotas and absence of non-repository schedules remain unverified.
