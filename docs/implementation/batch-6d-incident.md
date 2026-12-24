# Batch 6D incident — healthy backend blocked by missing production CORS origin

Read-only investigation on 2026-12-24. All further deployment operations paused.
No infrastructure modification, snapshot restore or rollback was performed.

## Confirmed root cause

The production frontend was exposed before its required AWS CORS origin update
could be completed. API Gateway still allows only `http://localhost:5173` and
`http://127.0.0.1:5173`. The production origin `https://aeriq-eta.vercel.app` is
absent. Responses to that Origin lack `Access-Control-Allow-Origin`; browsers
therefore reject the frontend's fetches and display API unavailability despite a
healthy backend. This is an origin authorization/configuration prerequisite, not
loss of the API, snapshot or route intelligence. The production launch should
have remained gated on completing this prerequisite.

## Actual HTTP evidence

| Request | HTTP | Result |
| --- | ---: | --- |
| GET API `/api/v1/health`, no Origin | 200 | Healthy JSON, 0.95s |
| GET API `/api/v1/dashboard`, no Origin | 200 | 3,290,842 bytes, same parsed body as Batch 6C, 6.22s |
| GET health, Origin `https://aeriq-eta.vercel.app` | 200 | Healthy JSON, **no Allow-Origin header** |
| OPTIONS dashboard, same Origin, GET/content-type preflight | 204 | **No Allow-Origin, Allow-Methods or Allow-Headers**; not successful CORS permission |
| GET production HTML and entry JS | 200 | Correct deployed application and expected public settings |

The public dashboard request succeeds anonymously; mandatory recruiter auth was
not introduced. Cognito does not gate this public GET. Sign-in callback readiness
is a separate pending configuration task, not the cause of this dashboard failure.
No full production browser matrix was rerun to establish these HTTP facts.

## Comparison with Batch 6C

- Processed API CloudFormation template is structurally identical to the retained
  deployed Batch 6C proposed template. Its OpenAPI CORS extension contains exactly
  the two localhost origins above, GET/POST/OPTIONS, Authorization/Content-Type,
  maxAge 300. No API resource definition change detected.
- Lambda hash remains `f4J4Wn+sIrWqsslNjAHLbEOtTDxMRuTJpBc+Actcsk8=`;
  revision `cc73f26a-278a-4d0c-a7b5-9ceca5654cf5`, Active/Successful, last modified
  `2026-12-23T15:55:24.000+0000`, exactly matching Batch 6C.
- Published latest remains 3,288,674 bytes, ETag
  `"f5d7374caabe4b6aab7712995bcc457d"`, Modified
  `2026-12-23T15:48:09+00:00`, AES256 and original execution/schema/start metadata.
  The API parsed body exactly equals the retained Batch 6C API body: execution
  `aeriq-api-20261221-172247-8f52a82c`, generated
  `2026-12-23T15:48:06.866186+00:00`, 1,000 published route rows.
- Both distinct private backup keys were untouched by Batch 6D or diagnostics.
  Prior verified backup records remain intact; no additional backup reads were
  needed and neither backup is proposed for restoration.
- Production entry JS contains the correct existing API URL, Cognito client,
  production redirect and 45-second snapshot budget. No wrong API endpoint,
  changed timeout or snapshot-schema failure was found.
- Direct API/Cognito configuration reads were denied to `aeriq-deployer` in Batch
  6D; no configuration write followed. Current Cognito state cannot be independently
  reread with this identity. Do not claim an external administrator applied it.

Healthy direct responses, unchanged code/template and identical snapshot make
CloudFormation event enumeration and CloudWatch Lambda-error searches unnecessary.
Diagnostics used profile `aeriq`, region `ap-southeast-2`: three successful AWS
reads (Lambda configuration, processed CF template, latest S3 head), four HTTP API
checks and two static Vercel GETs. No aviation provider or analytics query calls.

## Batch 6D operation audit

| Operation | Actual outcome |
| --- | --- |
| Vercel CLI login/account | Succeeded; active Hobby scope |
| Initial project-create with unsupported settings | Rejected 400, no resulting project from that attempt |
| Supported project creation and settings patch | Succeeded; Node22/root frontend/outside-root schema/build/dist |
| Bulk-array env request and string-target attempt | Rejected 400; eight subsequent proper per-variable calls succeeded |
| First cloud deployment | npm ci succeeded; build failed2 because production tsc included excluded fixture import; no ready production deployment from that attempt |
| Targeted production compiler config fix | Applied locally; production tsc excludes tests, test configuration preserved |
| Second deployment | READY and canonical alias assigned; no Git integration/paid service |
| Static HTTPS/direct routes/assets | Passed previously; root/entry JS rechecked200 during diagnosis |
| `apigatewayv2 get-api`, `describe-user-pool-client` | AccessDenied; no writes attempted |
| API CORS / Cognito URL changes | **Not performed**; administrator helper prepared only |
| Production data/admin browser verification | Incomplete; explicitly pending AWS origin setup |
| Backend deploy / publisher / Athena / snapshot replacement | None in Batch6D or incident diagnostics |

Detailed command ledger remains in [Batch 6D](batch-6d.md). Safe incident evidence:
[batch-6d-incident-results.json](batch-6d-incident-results.json). Private response
bodies and templates remain outside Git at `/tmp/aeriq-incident-6d`.

## Smallest proposed correction — NOT executed

Append only `https://aeriq-eta.vercel.app` to this HTTP API's CORS allowOrigins.
Preserve all current origins, methods, headers and other CORS options. No backend
rollback, API package deployment, snapshot replacement, IAM broadening, Cognito
weakening or frontend rebuild is required to restore public dashboard reads.
Cognito callback/logout additions can remain a separately reviewed admin-login
step; they are not necessary for anonymous recruiter dashboard recovery.

After explicit correction approval, an existing authorized AWS administrator can
run the commands below from the repository. The current `aeriq` identity cannot
perform direct API administration; do not grant broader privileges. Substitute
an existing administrator profile, or perform the same additive console change.
The commands read and preserve the full current configuration, refuse unexpected
baseline drift, and then perform only the CORS update:

```sh
umask 077
incident_dir=$(mktemp -d /tmp/aeriq-cors-recovery.XXXXXX)
aws --profile EXISTING_ADMIN_PROFILE --region ap-southeast-2 --no-cli-pager \
  apigatewayv2 get-api --api-id tjgx4x7o84 > "$incident_dir/before.private.json"
python3 - "$incident_dir" <<'PYPLAN'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);x=json.loads((p/'before.private.json').read_text())
c=x['CorsConfiguration'];origin='https://aeriq-eta.vercel.app'
assert set(c['AllowOrigins']) <= {'http://localhost:5173','http://127.0.0.1:5173',origin}, 'Unexpected origin; review before changing'
assert {'http://localhost:5173','http://127.0.0.1:5173'} <= set(c['AllowOrigins'])
assert set(c['AllowMethods']) == {'GET','POST','OPTIONS'}
assert set(c['AllowHeaders']) == {'Authorization','Content-Type'}
assert c.get('MaxAge') == 300
c['AllowOrigins']=list(dict.fromkeys([*c['AllowOrigins'],origin]))
(p/'cors.json').write_text(json.dumps(c))
print('Prepared one additive origin change; all other CORS settings preserved.')
PYPLAN
# Stop if the read/plan failed; execute only after explicit incident correction approval.
aws --profile EXISTING_ADMIN_PROFILE --region ap-southeast-2 --no-cli-pager \
  apigatewayv2 update-api --api-id tjgx4x7o84 \
  --cors-configuration "file://$incident_dir/cors.json"
```

Then GET health/dashboard with Origin set to the exact production URL and confirm
200 plus `Access-Control-Allow-Origin: https://aeriq-eta.vercel.app`; verify the
production browser can retrieve the snapshot with shared caching. A204 preflight
alone is insufficient. Preserve localhost origin behavior. Reflect this reviewed
CORS addition in the next scoped IaC configuration update to prevent future drift.
Do not run the earlier combined CORS/Cognito helper merely to resolve this incident;
the CORS-only change above is narrower. No recovery command was executed here.
