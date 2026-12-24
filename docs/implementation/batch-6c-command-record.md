# Batch 6C — completed command/result ledger for the final README

Historical execution record, not instructions to repeat deployment. Operations ran
2026-12-23 UTC with AWS profile `aeriq`, region `ap-southeast-2` and
`--no-cli-pager`. Closeout on 2026-12-24 used only local evidence reads and document
writes. No successful AWS mutation, query, test or browser check was repeated.

Private working directory: `/tmp/aeriq-6c-release` (mode 700, private runtime
artifacts). Non-sensitive durable summaries are in
[batch-6c-verified-results.json](batch-6c-verified-results.json). Keep raw aviation
bodies, Lambda log tails, response envelopes and runtime settings outside Git.

## Successful operations, in order

| Command / guarded operation | Verified result |
| --- | --- |
| `.venv/bin/python /tmp/aeriq-6c-release/configure_policy.py` | Prior publisher hash/backup checked; config-only change set created using previous template and effective scoped provider policy |
| `aws … cloudformation execute-change-set --change-set-name <policy ARN below>`; `cloudformation wait stack-update-complete --stack-name aeriq-dev-publishing` | Policy update completed; publisher code hash unchanged |
| `.venv/bin/python /tmp/aeriq-6c-release/validate.py` | Approved Gold/Silver manifests and all 97 checks confirmed; validation-only invocation VALIDATED; 18 queries / 36,033,409 scanned bytes |
| `.venv/bin/python /tmp/aeriq-6c-release/publish.py` | Configuration/legacy backup rechecked; publication SUCCESS; another 18 queries / 36,033,409 bytes; archive-first/CAS latest |
| `.venv/bin/python /tmp/aeriq-6c-release/inspect_snapshot.py` | Actual S3 body, shared validation, route metrics/coverage and protected backup checked |
| `node /tmp/aeriq-6c-release/check_frontend_contract.mjs` | Actual published body accepted by frontend parser, 1,000 routes |
| `.venv/bin/python /tmp/aeriq-6c-release/package_api.py` | Fresh allowlist package, real published body via S3 stub, network-disabled security checks, ZIP integrity; 13 files / 38,623 bytes |
| `sam package --template-file /tmp/aeriq-6c-release/api.yaml --s3-bucket aeriq-artifacts-562732751818 --s3-prefix sam/api --output-template-file /tmp/aeriq-6c-release/api.packaged.yaml --profile aeriq --region ap-southeast-2` | Scoped artifact uploaded and packaged template produced |
| `.venv/bin/python /tmp/aeriq-6c-release/deploy_api.py` | API change set created with all eight existing parameters preserved |
| Processed-template comparison before execution | Only actual definition difference ApiFunction.Code; gateway Body dependency reevaluation was structurally identical |
| `aws … cloudformation execute-change-set --change-set-name <API ARN below>`; `cloudformation wait stack-update-complete --stack-name aeriq-dev-api` | UPDATE_COMPLETE, expected code hash/revision, unchanged API IAM |
| `.venv/bin/python /tmp/aeriq-6c-release/verify_api.py` | Live GET 200, parsed snapshot exactly equals S3, CORS/no-store/nosniff; protected anonymous status GET 401 |
| `cd frontend` then `npm run test -- src/test/apiClient.test.ts src/test/dashboardQueries.test.tsx` | 18 tests across two files passed, including five added body-transfer regressions |
| Frontend `npm run typecheck`, focused ESLint and `npm run build` | Passed using existing Node 22.20.0; existing large globe chunk warning retained |
| `PLAYWRIGHT_MODULE=/Users/yashmalviya/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright node tests/browser/verify_live_snapshot.cjs` | Actual-data verification: 24 route/viewport checks; final focused interactions passed; see browser summary below |
| `.venv/bin/python /tmp/aeriq-6c-release/compatible_recovery.py` | Unique private compatible backup created/read back/schema+SHA verified; original legacy backup preserved; latest not replaced |

The script paths are private execution evidence, not portable release tooling.
The effective policy and repository packaging helper are preserved in source.
The final README should document portable configuration prerequisites rather
than blindly rerunning this historical ledger.

Policy change set:
```text
arn:aws:cloudformation:ap-southeast-2:562732751818:changeSet/aeriq-6c-policy-20261223T154348Z/9dc3b805-f685-4366-9d66-92c6b43ef63d
```
API change set:
```text
arn:aws:cloudformation:ap-southeast-2:562732751818:changeSet/aeriq-6c-api-20261223T155229Z/127b0565-1eb1-4bce-b039-23d5267c77ca
```

## Invocation payloads actually executed (once each)

The validation/publish scripts used `AWS_MAX_ATTEMPTS=1`, CLI read timeout 360s,
connect timeout 10s and `lambda invoke --function-name aeriq-dev-publisher
--invocation-type RequestResponse --log-type Tail --cli-binary-format raw-in-base64-out`.
Their respective payloads were:

```json
{"execution_id":"aeriq-api-20261221-172247-8f52a82c","validate_only":true}
```
```json
{"execution_id":"aeriq-api-20261221-172247-8f52a82c","validate_only":false}
```

Publication itself reexecutes analytics; the validation candidate was not a cached
published artifact. No additional invocation is needed or authorized by this ledger.

## Verification evidence to carry into the README

- Live snapshot: 3,288,674 bytes; route rankings/pairs/arc inputs 1,000; 2,791
  observations across published rows; full eligible source coverage 7,502 route
  pairs / 7,437 resolved. Top-10 Overview table is a presentation subset.
- All eight pages at 390/768/1440px with actual data, real Motion/WebGL, all five
  modes, arcs, positions with trails, density and reset; one shared dashboard
  request in the successful session and no console errors. No mocked API body.
- Initial timeout/body-classification defect fixed; final tests and interactions
  passed. Successful navigation and focused interaction logs are separate retained
  records, not a claim that every preliminary harness attempt passed.
- Health/latest-status calls were read-only. No live pipeline run POST, admin
  ingestion or provider request. Authentication configuration preserved; full admin
  login was not exercised.
- Final frontend remains local; no Vercel deployment. The explicit read-only
  refresh action can load the new snapshot; no automatic polling was introduced.
- [Recovery key, digests and guarded restore procedure](batch-6c-recovery.md).
- [Effective policy](batch-6c-provider-policy.json) records owner attestation, not a
  fabricated permission letter; storage and broader onward use are not expanded.

## Interruption closeout

Locally inspected existing `recovery-verified.json`, compatible backup GetObject
metadata, legacy-preservation result, API/live snapshot evidence and browser/test
logs. The backup was already complete; no duplicate copy was needed. Recorded
safe summaries and superseded old blocked status documents. `git diff --check`
passed. No own preview process was listening on 4186; the user's original dev
server was left untouched. No final README was rewritten or deployment begun.
