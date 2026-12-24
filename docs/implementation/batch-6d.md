> Incident diagnosis: direct API health/dashboard remain200 and the snapshot/API
> match Batch6C. Production origin is missing from CORS; see
> [the read-only incident report and proposed CORS-only correction](batch-6d-incident.md).
> Deployment operations are paused. No recovery modification is approved/executed.

# Batch 6D — Vercel deployed; AWS origin configuration pending

Date: 2026-12-24. Production frontend deployment succeeded. **End-to-end
production browser verification is pending** an administrator-only AWS update.
Do not treat the successful Batch 6C local/live-API checks as new production-site
verification. No backend deployment, publisher invocation or query was repeated.

## Production deployment

- Stable URL: https://aeriq-eta.vercel.app
- Deployment: `dpl_BxQTbpXMSxFjzsM6yqyKg8LZAJsr`, READY, production.
- Immutable deployment URL: https://aeriq-duotvzn37-wizard-s-hand.vercel.app
- Vercel project `aeriq`, ID `prj_CnB9Xo4gYxcujo9GI4EdVcaxNgej`, scope
  `wizard-s-hand`. Existing scope verified active Hobby, no trial/upgrade selected.
- Personal unmonetised portfolio/recruiter dashboard classification retained;
  no paid service, custom domain purchase, analytics add-on or function introduced.
  Hobby is free within its quotas; AWS usage/cost remains separate.
- Canonical production alias is anonymously accessible. Preview and immutable
  deployment URLs retain Vercel authentication protection
  (`prod_deployment_urls_and_all_previews`). No recruiter login was added to the
  production audience. Public dashboard API and recorded provider scope unchanged.

## Build/runtime configuration

Root Directory `frontend`; external-root source access enabled for the single
shared `src/publishing/snapshot_contract.json`. Node `22.x`, package requirement
`>=22.20.0 <23`; install `npm ci`; build `npm run build`; output `dist`.
`frontend/vercel.json` keeps SPA fallback `/(.*)` → `/index.html`.
No Git integration or automatic repository deployment was configured.

The first clean cloud build installed successfully, then TypeScript included a
test import requiring `tests/fixtures/dashboard_snapshot.json`, intentionally
excluded from upload. Fixed only production compiler scope:
`frontend/tsconfig.build.json` extends the existing strict configuration and
excludes test files; build now runs
`tsc --project tsconfig.build.json --noEmit && vite build`.
Existing full frontend typecheck/test setup is unchanged. The corrected production
typecheck passed locally; the second clean Vercel build passed. No full test suite
or completed local browser matrix was repeated. Build completed in approximately
19 seconds; existing lazy page and globe chunks are present in the build output.

Vercel clean install reported two high-severity dependency advisories, consistent
with the previously recorded tooling issue; no forced dependency updates were
introduced. Existing >500kB chunk warning remains (lazy globe approximately
2,166.88kB minified / 617.26kB gzip). Runtime lazy loading verification is pending.

## Public production environment names

All values are public client configuration. No secret value is recorded here:

- `VITE_API_BASE_URL`
- `VITE_COGNITO_REGION`
- `VITE_COGNITO_USER_POOL_ID`
- `VITE_COGNITO_CLIENT_ID`
- `VITE_COGNITO_DOMAIN`
- `VITE_COGNITO_AUTHORITY`
- `VITE_COGNITO_REDIRECT_URI`
- `VITE_COGNITO_LOGOUT_URI`

API base remains `https://tjgx4x7o84.execute-api.ap-southeast-2.amazonaws.com`.
Redirect and logout URI values are exactly `https://aeriq-eta.vercel.app`.
The existing Cognito public app client is reused; code flow/PKCE and scopes remain.

## Upload boundary and source changes

Deployed from isolated `/tmp/aeriq-6d-release/source`, without committing the repo.
Sanitized source: 88 files / 896,914 bytes, excluding the CLI's link metadata.
Includes only frontend application/build/public files and shared JSON schema.
All `.env*`, tests/fixtures, node_modules, existing dist, `.git`, credentials,
private snapshots, raw aviation datasets and logs were excluded. Eight public
variables were added separately using the Vercel environment API. A staged-source
scan found zero AWS-key/private-key/JWT credential-pattern matches; this does not
claim an exhaustive secret-detection proof. No provider keys/AWS credentials were
placed in frontend variables. CLI credentials remain in local CLI storage.

Files changed in this batch: `frontend/package.json`, new
`frontend/tsconfig.build.json`, new `scripts/local/configure_production_origin.py`,
this report and `batch-6d-verified-results.json`. Existing work was preserved.

## Verified production hosting results

Anonymous HTTPS GET checks returned 200 for `/`, `/radar`, `/aircraft`, `/traffic`,
`/regions`, `/operations`, `/pipeline`, `/manual`. All returned the same correct
SPA shell. Both entry JS/CSS assets loaded, and `/earth/blue-marble.jpg` returned
200 with image content type. No application-data request was needed for these
static hosting checks. See [safe result record](batch-6d-verified-results.json).

Production browser checks of actual snapshot/KPIs, route rankings, arcs/trails,
five modes, responsive layout, console/network counts, nested browser refresh and
administrator sign-in/out are **pending**. Do not click Update Data or send a live
pipeline POST. Batch 6C's prior checks remain valid historical evidence, not a
substitute for the remaining origin-specific production checks.

## Exact AWS blocker and administrator action

Using the mandated `aeriq` profile / `ap-southeast-2`, AWS denied:

- `apigateway:GET` for `/apis/tjgx4x7o84`.
- `cognito-idp:DescribeUserPoolClient` for pool `ap-southeast-2_Ig3Q2eKFK`.

No CORS/Cognito mutation was attempted, no broader permission requested and no
backend was redeployed. The user explicitly requires pausing when an administrator
operation needs interaction. An administrator with existing access must:

1. In HTTP API `tjgx4x7o84` CORS, append exact origin
   `https://aeriq-eta.vercel.app`, preserving existing localhost origins, methods,
   headers and other settings. No wildcard.
2. For Cognito pool `ap-southeast-2_Ig3Q2eKFK`, app client
   `4qpb8gegkka0n4mihvrfv99tel`, append that exact URI to both callback and logout
   lists. Preserve all existing URLs, scopes, code flow, identity providers,
   token settings, MFA and public-client/PKCE behavior.

The prepared helper performs private before-backup, additive updates, full
supported app-client settings preservation and readback comparisons. It never
changes IAM, user-pool MFA, backend code, snapshots or ingestion:

```sh
.venv/bin/python scripts/local/configure_production_origin.py --profile EXISTING_ADMIN_PROFILE
.venv/bin/python scripts/local/configure_production_origin.py --profile EXISTING_ADMIN_PROFILE --apply
```

Replace `EXISTING_ADMIN_PROFILE` with an existing authorized administrator profile;
do not grant new broader privileges to `aeriq-deployer`. First command is a plan;
second applies the reviewed additions. Alternatively use the console instructions
above. The helper's help/import check passed; it has not been run against AWS.
Retain its private before-state for a separately authorized removal-only rollback.
Direct console/helper updates should be reflected/preserved in any future
CloudFormation configuration deployment to avoid reverting the added origin.

After the owner confirms applied, complete only remaining focused production
verification. Actual administrator login/MFA may require owner interaction; never
request credentials in chat or execute ingestion to prove authentication.

## Successful command record

- `npx --yes vercel@69.10.0 login`, `whoami`, `teams list`: authenticated and Hobby
  scope verified. CLI tooling downloaded into npm cache, no app dependency change.
- `vercel api /v2/teams`, `/v9/projects`: inspected existing scope/projects.
- `vercel api /v11/projects --method POST --input <reviewed-config>`: created
  `aeriq`, Vite/root/build/output/preview protection; no Git repository linked.
- `vercel api /v9/projects/<project-id> --method PATCH --input <config>`: selected
  Node 22 and confirmed shared outside-root source access.
- `vercel api /v9/projects/<project-id>/domains`: obtained canonical alias.
- Eight individual `vercel api /v10/projects/<project-id>/env --method POST
  --input <public-variable-object>` calls: public production variables configured.
- Production compiler check using existing local Node/dependencies: passed.
- `vercel deploy --prod --yes --scope wizard-s-hand
  --cwd /tmp/aeriq-6d-release/source`: corrected deployment READY and aliased.
- `vercel inspect aeriq-duotvzn37-wizard-s-hand.vercel.app --logs
  --scope wizard-s-hand`: successful clean cloud build and lazy chunks confirmed.
- Local HTTPS static-route/asset checker: eight routes, two entry assets and
  bundled Earth image passed; safe summaries preserved in repository.
- `git diff --check`: passed. No Git mutation performed.

Initial API configuration requests rejected unsupported create fields and an
array-body CLI request without applying those settings; configuration was then
completed with the supported create/patch and per-variable forms. The initial
cloud build failure is documented above; no failed build was called production
ready. Private detailed logs/manifests remain in `/tmp/aeriq-6d-release`.

References reused/checked: https://vercel.com/docs/plans/hobby,
https://vercel.com/docs/monorepos/monorepo-faq,
https://vercel.com/docs/functions/runtimes/node-js/node-js-versions.

No publisher invocation, Athena query, new ingestion, aviation-provider call,
snapshot replacement, backend deployment, unrelated AWS change, paid subscription,
Git commit/push/stash/reset or GitHub Actions activation. Only the two denied
scoped AWS read requests were made; no AWS configuration changed in this batch yet.
