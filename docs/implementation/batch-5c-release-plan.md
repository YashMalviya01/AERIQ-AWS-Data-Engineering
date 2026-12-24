# Release and rollback plan — prepared, NOT executed

Current AirLabs permission update and publication prerequisites are recorded in
[the Batch 6A plan](batch-6a-deployment-plan.md). The original review below is
preserved; no deployment/publication approval is implied by the owner update.

## Access decision

Recommend model A: anonymous, read-only portfolio views of **eligible** data,
with Cognito retained for administrators. It has no recruiter sign-up/MFA friction,
uses the existing public GET routes and requires no new platform. Model B adds
Cognito JWT protection to the dashboard GET route and a read-only recruiter group,
frontend authenticated snapshot requests and cache clearing on session change.
It also adds account provisioning, callback configuration and access-support work.
Neither model authorises otherwise unlicensed data; external recruiter access
must be covered by provider permission. The present access model is unchanged.

If a provider agreement specifically requires gated recruiter display, prepare
`aeriq-recruiters` without admin membership, protect dashboard GET at API Gateway,
require access-token claims and the reader/admin group in the backend, and update
frontend auth handling (401/403, logout cache clearing). Keep POST execution and
GET execution-status admin-only. Do not deploy this alternative without approval.

Backend `require_admin()` is called before constructing PipelineService for POST
execution and GET status. API Gateway additionally uses Cognito JWT authorisation
on those routes. Non-admin/absent/access-vs-ID token tests pass locally. Public
GET health/dashboard/latest do not require a token. Latest execution is a summary,
not provider permission or proof that an execution produced the displayed snapshot.

## Compatibility and deployment order

1. Approve the scoped read-only AWS verification document first. Establish actual
   deployed stack/code/IAM versions and AirLabs booleans; obtain current snapshot
   metadata and an approved private download of its body. Preserve its version/ETag,
   hash, generation/execution IDs and the prior Lambda deployment artifacts.
2. Validate the body offline against the new Python contract AND frontend parser,
   and review provider evidence. Legacy v1 snapshots can be structurally compatible
   yet rejected by the revised API because reviewed provider policy is absent.
   A version string alone is insufficient. Do not deploy the strict API blindly.
3. Complete provider decisions. ADSB output requires the ODbL compliance plan;
   AirLabs route output still requires account permission. Unknown/prohibited
   inputs stay excluded, including shared-ICAO dimensions and aggregate counts.
4. Build **fresh** isolated Lambda source trees using `package_lambdas.py` (do not
   deploy an old overlay containing obsolete files). Package the shared JSON and
   validator in BOTH artifacts; include publisher regions/runtime dependencies.
   Offline package imports pass without the checkout. Source packages rely on
   the Lambda Python 3.12 boto3/botocore runtime; verify the deployed SDK supports
   conditional PutObject before release, or vendor an approved locked compatible
   SDK in the later deployment phase. No SDK installation was done here.
5. Review/apply publisher Silver+Gold IAM and the explicit provider-policy
   parameter, then deploy the publisher without starting the whole state machine.
   Its template default is enabled with an empty fail-closed provider policy;
   the API is still untouched at this stage. Inspect real effective settings.
6. Reuse the latest successful **validated** Gold execution only if manifests
   match its Gold and Silver run IDs, 15 tables/views, successful checks and the
   execution identity. Verify those exact run tables and S3 inputs still exist.
   Missing provenance is a blocker: never substitute an arbitrary/latest Silver
   run. If needed, separately approve revalidation over existing retained inputs,
   without collection. Publisher validate-only still runs Athena queries and is
   NOT authorised in Batch 5C.
7. After separate permission and publication approval, run validate-only for that
   same execution, inspect eligibility/coverage/size, then publish via the guarded
   publisher. It validates before writing, archives first and conditionally replaces
   latest with IfMatch/IfNoneMatch after checking execution-start order. Never copy
   a raw/legacy snapshot around the provider gate. Verify the body again offline.
8. Only once latest is acceptable to the strict API, deploy the API artifact, then
   the frontend. Review/update orchestration definition/IAM last, for future
   administrator-initiated runs. Do not start ingestion as a deployment smoke test.
   If the existing dashboard cannot safely be served during transition, use an
   explicit unavailable/maintenance state; do not preserve unlicensed exposure.

The shared JSON schema is imported directly into TypeScript and packaged beside
Python validation. The API and publisher require public policy; the frontend
also accepts structurally safe legacy v1 shapes for compatibility. Snapshot
status-count reconciliation, null-vs-zero handling, bounded UTF-8 JSON (4 MiB),
execution identity, Gold/Silver gates, stale-run protection and archive-first/CAS
writes remain unchanged. Public arrays are filtered/rebuilt before aggregation.
A successful state machine execution does not prove snapshot identity.

## Rollback without ingestion

Retain previous Lambda source/versions, the last **compliant** snapshot body and
its S3 VersionId/ETag, plus API/frontend build artifacts. Roll back frontend/API
code together only to a version that preserves provider safeguards. Do not roll
back to a permissive validator to recover a legacy unlicensed snapshot.

If current data is wrong, restore an already validated, permitted archive through
an explicitly approved recovery tool/process: revalidate policy and schema, check
current ETag and absence of newer approved execution, archive the replacement,
then conditionally replace latest with the captured ETag. An ordinary invocation
of the older publisher is expected to reject stale execution timestamps; do not
weaken that gate or use unconditional S3 copy. CAS conflicts require reinspection.
S3 versioning is not proven by repository code; verify it first. If there is no
compatible compliant archive, retain an unavailable state and republish from the
same validated Gold/Silver inputs after approval. Neither path needs ingestion.

## Vercel prerequisites

Root directory: `frontend`. Vite preset, `npm ci`, `npm run build`, output `dist`.
`frontend/vercel.json` prepares those settings and the SPA fallback; no deployment
was created. The Vercel project must include access to the repository-parent
`src/publishing/snapshot_contract.json` imported by the frontend (enable files
outside Root Directory in project settings); otherwise TypeScript/build fails.
Do not duplicate/drift the schema to hide that failure. Official setting reference:
https://vercel.com/docs/monorepos/monorepo-faq .

Use Node 22 (package range >=22.20.0 <23). Final local build/tests used 22.20.0;
Vercel supports selecting 22.x and manages patch updates:
https://vercel.com/docs/functions/runtimes/node-js/node-js-versions .
The offline `npm ci --dry-run --ignore-scripts --audit=false --offline` succeeded;
a clean actual install was **not** run, so clean-runner installation remains a
release prerequisite. The lockfile is preserved. Production dynamic chunks,
direct navigation and back/forward were tested with local preview.

Set only public build variables from `.env.example`: HTTPS API base URL, Cognito
region/user-pool/client ID, authority, domain, and exact HTTPS callback/logout
origins. Never put AWS credentials/provider keys in any `VITE_*` variable (all are
public). Configure Cognito CallbackURL/LogoutURL and API FrontendOrigin to the
approved production URL before testing login; localhost defaults are not suitable.
Add each approved preview origin explicitly or use a separate test app/client;
do not enable wildcard credentialed CORS or sign in against arbitrary previews.
Do not enable Vercel Git auto-deployment before the deployment approval phase.

Vercel's Hobby terms restrict use to personal or non-commercial projects:
https://vercel.com/legal/terms (§4), https://vercel.com/docs/plans/hobby .
A personal, unmonetised portfolio is the proposed use; confirm account/project
classification and no commercial/freelance product usage before relying on Hobby.
No paid plan or deployment was selected. SPA guidance:
https://vercel.com/docs/frameworks/frontend/vite .

## GitHub Actions and OIDC prerequisites (no active workflow created)

Keep CI separate from deployment and ingestion. Proposed CI for pull requests and
main pushes: checkout with read-only contents, Python 3.12 + existing uv.lock
(`uv sync --frozen --no-install-project`), Ruff, offline pytest with matched Spark
worker Python and Java 17, Node 22 + frontend npm ci, ESLint, TypeScript, full
Vitest, production build and bundle report. Install pinned cfn-lint/SAM **tooling
in CI** and run the offline template/ASL validator; these are not app dependencies.
Package/import both Lambda artifacts. Upload only test/bundle summaries, never
.env, aviation records, raw snapshot bodies or credentials. Pin every action to a
reviewed full SHA and use dependency-update review. No workflow was activated.

Proposed deployment workflow: manual dispatch only, protected production
GitHub Environment with required reviewer and main-branch restrictions; plan /
CloudFormation change-set review precedes apply. Use a separate limited OIDC role
for each deployment scope, scoped artifact bucket prefixes and iam:PassRole only
for named service roles. Never grant administrator access or wildcard resource
creation simply for convenience. Do not attach ingestion/start-execution privileges
to a frontend build or deployment job. No schedule/provider smoke test.

Trust `https://token.actions.githubusercontent.com`, audience `sts.amazonaws.com`,
and the exact repo/environment subject. Verify actual token claim format (newer
repositories can use immutable repository IDs), rather than copying a wildcard
subject. Grant `id-token: write` only in the approved deployment job; CI needs no
AWS credentials. Existing long-lived AWS key secrets must not be introduced.
Role creation and production deployment require the next batch's approval.
Official OIDC reference:
https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws .
