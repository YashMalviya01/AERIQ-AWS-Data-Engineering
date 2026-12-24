**Historical command plan — now completed by Batch 6C. Do not rerun.** The owner
subsequently authorized the scoped policy update, validation/publication queries,
snapshot replacement and strict API deployment. All succeeded; see the
[consolidated completion report](batch-6c.md). The independent scopes are now
permitted under the recorded owner confirmation. The commands and earlier gates
below are retained as historical preparation, not current pending work. A new
[strict-compatible recovery copy](batch-6c-recovery.md) exists; use it rather than
the legacy bytes for any separately approved guarded restore.

# Next publication phase — commands prepared, NOT executed

Batch 6B publisher deployment is complete. Every live invocation, Athena query,
snapshot replacement and API deployment below needs the separate approval required
by the owner. Do not run the ingestion state machine or regenerate Silver/Gold.

## Preconditions

The deployed AirLabs provider attestation is permitted, but both output scopes are
unconfirmed. ADSB eligibility also remains unconfirmed. **Do not publish with the
staged policy and expect the full dashboard.** Record the exact authorized output,
attribution/audience/API delivery conditions, then deploy the reviewed policy via
publisher `PublicProviderPolicy`. Grant only appropriate scopes, for example
`routes: permitted` when its conditions are established; do not implicitly enable
`aircraft_enrichment`. Keep OurAirports coordinate permission independent and
record an explicit ADSB compliance decision for traffic metrics. No storage changes.

The new policy/scopes are consumed by the shared validator, so the subsequent API
package must include the current policy/validation modules too. No schema version
or database values were changed.

Use the exact retained execution:
`aeriq-api-20261221-172247-8f52a82c`, Gold
`d73ebf8c3c1c4ca28ca9fe5ac41c9439`, Silver
`85b1a47b024a4d009f7c02be1f31cc20`.

## 1. Check reviewed effective policy and code before invoking

After separate configuration approval, verify the effective settings without
printing full Lambda environments or any secrets:

```sh
umask 077
next_dir=$(mktemp -d /tmp/aeriq-publication.XXXXXX)
aws --profile aeriq --region ap-southeast-2 --no-cli-pager \
  lambda get-function-configuration --function-name aeriq-dev-publisher \
  --query '{Hash:CodeSha256,Enabled:Environment.Variables.PUBLICATION_ENABLED,Policy:Environment.Variables.PUBLICATION_PROVIDER_POLICY}' \
  --output json > "$next_dir/publisher-config.json"
.venv/bin/python - "$next_dir/publisher-config.json" <<'PY'
import json, sys
from src.publishing.policy import PublicationPolicy
x=json.load(open(sys.argv[1]))
assert x['Hash']=='4akwprIX72UsM/B19Tn/pfqjhiLWwMgXu5ONRV7G7yQ='
assert x['Enabled']=='true'
p=PublicationPolicy(json.loads(x['Policy']))
assert 'routes' in p.airlabs_scopes, 'Route scope is not enabled; review conditions/configuration first'
assert 'ourairports' in p.permitted, 'Eligible airport references are required'
assert 'adsb' in p.permitted, 'Full traffic dashboard requires its separately reviewed source decision'
print('Reviewed full-dashboard eligibility configured; aircraft enrichment is independently controlled')
PY
```

This guard intentionally fails against the staged Batch 6B policy. Do not bypass
it to make an empty dashboard look like successful restoration. If intentionally
publishing only a narrower permitted dashboard, separately approve that product
scope and adjust the guard explicitly; never invent unavailable values.

## 2. Validation-only invocation (requires invocation/Athena approval)

```sh
aws --profile aeriq --region ap-southeast-2 --no-cli-pager lambda invoke \
  --function-name aeriq-dev-publisher --invocation-type RequestResponse \
  --cli-binary-format raw-in-base64-out \
  --payload '{"execution_id":"aeriq-api-20261221-172247-8f52a82c","validate_only":true}' \
  "$next_dir/validation.json" --output json > "$next_dir/validation-envelope.json"
.venv/bin/python - "$next_dir" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);envelope=json.loads((p/'validation-envelope.json').read_text())
assert envelope.get('StatusCode')==200 and not envelope.get('FunctionError'), 'Lambda validation failed'
x=json.loads((p/'validation.json').read_text())
assert x['status']=='VALIDATED'
assert x['execution_id']=='aeriq-api-20261221-172247-8f52a82c'
assert 0 < x['snapshot_bytes'] <= 4*1024*1024
assert x['coverage']['published_routes'] > 0
print(json.dumps({'status':x['status'],'bytes':x['snapshot_bytes'],'coverage':x['coverage']}))
PY
```

The publisher resolves Gold/Silver from the approved execution manifests and checks
identity/validation gates itself. This invocation runs read-only Athena analytics
but writes no latest/archive snapshot. Success does not itself authorise publication.
Review actual coverage, counts, duration, cost and conditions first; historical
7,437 resolved routes need not equal capped published rows.

## 3. Actual publication (separate snapshot-replacement approval)

Recheck latest ETag and the distinct backup before approval. The publisher enforces
archive-first/CAS and execution order; do not edit JSON or overwrite latest directly.
Code/policy/inputs must still match those reviewed during validation.

```sh
aws --profile aeriq --region ap-southeast-2 --no-cli-pager lambda invoke \
  --function-name aeriq-dev-publisher --invocation-type RequestResponse \
  --cli-binary-format raw-in-base64-out \
  --payload '{"execution_id":"aeriq-api-20261221-172247-8f52a82c","validate_only":false}' \
  "$next_dir/publication.json" --output json > "$next_dir/publication-envelope.json"
.venv/bin/python - "$next_dir" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);envelope=json.loads((p/'publication-envelope.json').read_text())
assert envelope.get('StatusCode')==200 and not envelope.get('FunctionError')
x=json.loads((p/'publication.json').read_text())
assert x['status']=='SUCCESS' and x['execution_id']=='aeriq-api-20261221-172247-8f52a82c'
assert x['snapshot_bytes'] <= 4*1024*1024
print(json.dumps(x))
PY
```

This rebuilds queries again; it does not publish a cached validation response.
Reusing this execution overwrites its ordinary archive key, but Batch 6B's distinct
private backup remains protected by its different key.

## 4. Verify actual snapshot, route connection data and schema

```sh
aws --profile aeriq --region ap-southeast-2 --no-cli-pager s3api get-object \
  --bucket aeriq-dashboard-<AWS_ACCOUNT_ID> --key snapshots/latest/dashboard.json \
  "$next_dir/dashboard.private.json" --output json > "$next_dir/snapshot-object.json"
.venv/bin/python - "$next_dir/dashboard.private.json" <<'PY'
import json,sys
from src.publishing.validation import validate_snapshot
x=json.load(open(sys.argv[1]));body=validate_snapshot(x,require_public_policy=True)
assert x['execution_id']=='aeriq-api-20261221-172247-8f52a82c'
assert x['gold_processing_run_id']=='d73ebf8c3c1c4ca28ca9fe5ac41c9439'
rows=x['data']['radar']['routes'];assert rows
for r in rows:
    assert r['departure_code'] and r['arrival_code']
    assert 0 <= r['unique_aircraft'] <= r['sampled_flight_observations']
    assert all(r[k] is not None for k in ('departure_latitude','departure_longitude','arrival_latitude','arrival_longitude'))
print(json.dumps({'bytes':len(body),'published_route_rows':len(rows),
                  'coverage':x['data']['overview']['coverage'],'resolved_connection_rows':len(rows)}))
PY
```

The shared schema validates coordinate bounds/types. Inspect attribution and actual
frontend rankings/arcs in an approved isolated session; do not dump raw aviation
rows into Git/report output. Use the existing TypeScript parser as the matching
frontend contract check before API deployment. Its JSON schema is the same source;
actual newly generated body compatibility still needs that focused check in the
approved next batch, not a claim based only on version metadata.

## 5. Strict API deployment — separately authorised, AFTER compatibility

No API was deployed in Batch 6B. To prepare a fresh future artifact:

```sh
.venv/bin/python - "$next_dir" <<'PY'
import shutil,sys,json
from pathlib import Path
from scripts.local.package_lambdas import package
p=Path(sys.argv[1]);source=package('api',p/'packages')
shutil.make_archive(str(p/'api'),'zip',source)
text=Path('infrastructure/api/template.yaml').read_text()
(p/'api.yaml').write_text(text.replace('../../build/api/',str(p/'api.zip')))
names=('Environment','DataBucket','DashboardBucket','CognitoUserPoolId','CognitoAppClientId','FrontendOrigin','FrontendLoopbackOrigin','AdminGroup')
(p/'api-parameters.json').write_text(json.dumps([{'ParameterKey':k,'UsePreviousValue':True} for k in names],indent=2))
PY
sam package --template-file "$next_dir/api.yaml" \
  --s3-bucket aeriq-artifacts-<AWS_ACCOUNT_ID> --s3-prefix sam/api \
  --output-template-file "$next_dir/api.packaged.yaml" \
  --profile aeriq --region ap-southeast-2
aws --profile aeriq --region ap-southeast-2 --no-cli-pager cloudformation create-change-set \
  --stack-name aeriq-dev-api --change-set-name aeriq-strict-api-reviewed \
  --change-set-type UPDATE --template-body "file://$next_dir/api.packaged.yaml" \
  --parameters "file://$next_dir/api-parameters.json" --capabilities CAPABILITY_NAMED_IAM \
  --role-arn arn:aws:iam::<AWS_ACCOUNT_ID>:role/aeriq-cloudformation-role
```

Review the returned change-set ARN; execute only after separate API deployment
approval and a compatible guarded latest snapshot. Use `cloudformation
execute-change-set --change-set-name <RETURNED_ARN>` and `cloudformation wait
stack-update-complete --stack-name aeriq-dev-api`, always with profile/region above.
Verify JWT/CORS/admin behavior without triggering ingestion. No API IAM addition
was identified in Batch 6A/B.

## 6. Private backup recovery and rollback limits

Verified private backup key:

```text
snapshots/history/execution_id=aeriq-api-20261221-172247-8f52a82c/pre-batch-6b/20261223T151954Z-7400a4e0635241119fa44c150985d31d/dashboard.json
```

Readback/integrity commands (do not restore latest without rollback approval):

```sh
aws --profile aeriq --region ap-southeast-2 --no-cli-pager s3api get-object \
  --bucket aeriq-dashboard-<AWS_ACCOUNT_ID> \
  --key snapshots/history/execution_id=aeriq-api-20261221-172247-8f52a82c/pre-batch-6b/20261223T151954Z-7400a4e0635241119fa44c150985d31d/dashboard.json \
  "$next_dir/recovery.private.json" --output json > "$next_dir/recovery-object.json"
.venv/bin/python - "$next_dir/recovery.private.json" <<'PY'
import hashlib,json,sys
from src.publishing.validation import validate_snapshot
body=open(sys.argv[1],'rb').read()
assert hashlib.sha256(body).hexdigest()=='9e89c533da83a707cafd7d7b7adabe19478e3eb33eecded31f9015886f5d97a1'
validate_snapshot(json.loads(body),require_public_policy=True)
PY
```

**The last validation currently fails intentionally:** the preserved backup has
legacy provider metadata. Do not bypass that failure or label the backup compliant
with the strict API. It provides byte-exact historical recovery evidence, not an
unconditional licence/schema rollback. No latest-restore command is safe to execute
on these legacy bytes through the future guarded API without an explicitly reviewed
compatible recovery decision.

For an explicitly approved compliant recovery payload, the following exact guarded
restore command archives first and conditionally replaces latest. **With the current
legacy backup it stops at validation and performs no writes.** Do not remove that
gate. It also refuses to replace a different/newer execution.

```sh
.venv/bin/python - "$next_dir/recovery.private.json" <<'PYRESTORE'
import json,subprocess,sys,uuid
from datetime import datetime
from src.publishing.validation import validate_snapshot
path=sys.argv[1];x=json.load(open(path));validate_snapshot(x,require_public_policy=True)
base=['aws','--profile','aeriq','--region','ap-southeast-2','--no-cli-pager']
bucket='aeriq-dashboard-<AWS_ACCOUNT_ID>';latest='snapshots/latest/dashboard.json'
current=json.loads(subprocess.check_output(base+['s3api','head-object','--bucket',bucket,
    '--key',latest,'--query','{ETag:ETag,Metadata:Metadata}','--output','json'],text=True))
assert current['Metadata']['execution-id']==x['execution_id'], 'Different execution; stop for recovery review'
started=x['data']['pipeline']['started_at']
assert datetime.fromisoformat(started)==datetime.fromisoformat(current['Metadata']['execution-started-at'])
metadata={'execution-id':x['execution_id'],'schema-version':x['schema_version'],'execution-started-at':started}
options=['--bucket',bucket,'--body',path,'--metadata',json.dumps(metadata),
         '--content-type','application/json','--cache-control','no-store','--server-side-encryption','AES256']
archive=f"snapshots/history/execution_id={x['execution_id']}/approved-recovery-{uuid.uuid4().hex}/dashboard.json"
subprocess.run(base+['s3api','put-object','--key',archive,'--if-none-match','*']+options,check=True)
subprocess.run(base+['s3api','put-object','--key',latest,'--if-match',current['ETag']]+options,check=True)
PYRESTORE
```

Do not use unconditional CopyObject to latest.
If only this incompatible backup exists, regenerate a compliant fallback from the
same retained Gold/Silver execution using the safeguarded publisher and approved
policy/query/publication actions; no ingestion is required. Never falsify identity,
source evidence or timestamps to get past stale-run/publication checks.

No data recovery or API deployment is needed for Batch 6B itself: latest, archive
and API remain unchanged after the publisher deployment.
