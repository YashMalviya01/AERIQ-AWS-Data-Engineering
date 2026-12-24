# Batch 5C — proposed read-only AWS verification (NOT EXECUTED)

Review date: 2026-12-23. **Requires explicit approval in the next batch.** These
commands read deployed configuration; repository defaults are not deployed facts.
Use only profile `aeriq`, region `ap-southeast-2`. Do not use `--debug`, print full
Lambda environments, read the AirLabs secret, call providers or start executions.
Replace bracketed identifiers only with values obtained from these scoped reads.
Do not paste private records or credentials into the report.

```sh
# Four stack names recorded in samconfig.toml. No account-wide stack listing.
for stack in aeriq-dev-ingestion aeriq-dev-api aeriq-dev-publishing aeriq-dev-orchestration; do
  aws --profile aeriq --region ap-southeast-2 cloudformation describe-stacks \
    --stack-name "$stack" --query 'Stacks[].{Stack:StackName,Status:StackStatus,Outputs:Outputs}'
done

# Read only the non-secret AirLabs producer boolean; NEVER the secrets parameter.
aws --profile aeriq --region ap-southeast-2 ssm get-parameter \
  --name /aeriq/dev/config/airlabs-storage-allowed \
  --query 'Parameter.{Name:Name,Value:Value,Version:Version}'

# Consumer effective storage gate; output contains this boolean only.
aws --profile aeriq --region ap-southeast-2 lambda get-function-configuration \
  --function-name aeriq-dev-consumer \
  --query '{Name:FunctionName,AirLabsStorage:Environment.Variables.AIRLABS_STORAGE_ALLOWED}'

# Publisher enabled flag and redistribution statuses, not arbitrary env values.
aws --profile aeriq --region ap-southeast-2 lambda get-function-configuration \
  --function-name aeriq-dev-publisher \
  --query '{Enabled:Environment.Variables.PUBLICATION_ENABLED,Policy:Environment.Variables.PUBLICATION_PROVIDER_POLICY}' \
  --output json | python3 -c 'import json,sys; x=json.load(sys.stdin); p=json.loads(x.get("Policy") or "{}"); print(json.dumps({"enabled":x.get("Enabled"),"redistribution":{k:p.get(k,{}).get("status","unconfirmed") for k in ("adsb","airlabs","ourairports")}}))'

for function in aeriq-dev-ingestion aeriq-dev-consumer aeriq-dev-processing aeriq-dev-orchestration aeriq-dev-publisher aeriq-dev-api; do
  aws --profile aeriq --region ap-southeast-2 lambda get-function-configuration \
    --function-name "$function" \
    --query '{Name:FunctionName,Runtime:Runtime,Memory:MemorySize,Timeout:Timeout,Role:Role,CodeHash:CodeSha256,Modified:LastModified}'
  aws --profile aeriq --region ap-southeast-2 lambda get-function-concurrency --function-name "$function"
done

# Exact state-machine ARN is also available from the orchestration stack output.
aws --profile aeriq --region ap-southeast-2 stepfunctions describe-state-machine \
  --state-machine-arn arn:aws:states:ap-southeast-2:<AWS_ACCOUNT_ID>:stateMachine:aeriq-dev-pipeline \
  --query '{Status:status,Role:roleArn,Definition:definition,Updated:updateDate}'
aws --profile aeriq --region ap-southeast-2 stepfunctions list-executions \
  --state-machine-arn arn:aws:states:ap-southeast-2:<AWS_ACCOUNT_ID>:stateMachine:aeriq-dev-pipeline \
  --status-filter SUCCEEDED --max-results 1 --no-paginate \
  --query 'executions[].{ID:name,Arn:executionArn,Start:startDate,Stop:stopDate}'

# Substitute the returned ID; inspect metadata/manifests, not raw aviation records.
aws --profile aeriq --region ap-southeast-2 s3api get-object \
  --bucket aeriq-data-lake-<AWS_ACCOUNT_ID> \
  --key 'manifests/pipeline/execution_id=<EXECUTION_ID>/athena_gold_validation.json' \
  /tmp/aeriq-approved-gold-validation.json --query '{ETag:ETag,Modified:LastModified}'
aws --profile aeriq --region ap-southeast-2 s3api get-object \
  --bucket aeriq-data-lake-<AWS_ACCOUNT_ID> \
  --key 'manifests/pipeline/execution_id=<EXECUTION_ID>/athena_gold_metrics.json' \
  /tmp/aeriq-approved-gold-metrics.json --query '{ETag:ETag,Modified:LastModified}'
aws --profile aeriq --region ap-southeast-2 s3api get-object \
  --bucket aeriq-data-lake-<AWS_ACCOUNT_ID> \
  --key 'manifests/pipeline/execution_id=<EXECUTION_ID>/execution.json' \
  /tmp/aeriq-approved-execution.json --query '{ETag:ETag,Modified:LastModified}'
python3 - <<'PY'
import json
for suffix in ('gold-validation','gold-metrics','execution'):
    x=json.load(open('/tmp/aeriq-approved-'+suffix+'.json'))
    keys=('execution_id','status','started_at','processing_run_id','silver_processing_run_id',
          'checks_failed','checks_passed','tables_validated','tables_created','publication_status')
    print(suffix,{k:x[k] for k in keys if k in x})
PY

# If latest SUCCEEDED lacks a valid Gold report, page through successful executions
# of this SAME machine using its nextToken; do not assume the first is validated.
# For the selected Gold/Silver run IDs, verify exact registered tables using
# glue get-table --database-name aeriq_dev_gold --name fact_aircraft_positions_<GOLD_RUN>
# and aeriq_dev_silver flight_routes_<SILVER_RUN>, airports_<SILVER_RUN>.
# Query only Table.Name and Table.StorageDescriptor.Location, not records.

aws --profile aeriq --region ap-southeast-2 s3api head-object \
  --bucket aeriq-dashboard-<AWS_ACCOUNT_ID> --key snapshots/latest/dashboard.json \
  --query '{Bytes:ContentLength,Type:ContentType,Modified:LastModified,ETag:ETag,Version:VersionId,Metadata:Metadata}'

# Read-only IAM inventory scoped to the two roles, not an account-wide role list.
for role in aeriq-publisher-role aeriq-api-role; do
  aws --profile aeriq --region ap-southeast-2 iam get-role --role-name "$role" \
    --query 'Role.{Name:RoleName,Trust:AssumeRolePolicyDocument,Boundary:PermissionsBoundary}'
  aws --profile aeriq --region ap-southeast-2 iam list-role-policies --role-name "$role"
  aws --profile aeriq --region ap-southeast-2 iam list-attached-role-policies --role-name "$role"
done
# For each returned inline policy name:
aws --profile aeriq --region ap-southeast-2 iam get-role-policy \
  --role-name aeriq-publisher-role --policy-name '<RETURNED_POLICY_NAME>'
# For an attached policy: iam get-policy --policy-arn <ARN>, then
# iam get-policy-version --policy-arn <ARN> --version-id <DEFAULT_VERSION>.
# Compare effective allow/deny/boundary/SCP with local IAM files; this is not an
# authorization guarantee. Do not treat policy text alone as live access proof.

for bucket in aeriq-data-lake-<AWS_ACCOUNT_ID> aeriq-dashboard-<AWS_ACCOUNT_ID>; do
  aws --profile aeriq --region ap-southeast-2 s3api get-public-access-block --bucket "$bucket"
  aws --profile aeriq --region ap-southeast-2 s3api get-bucket-policy-status --bucket "$bucket"
  aws --profile aeriq --region ap-southeast-2 s3api get-bucket-encryption --bucket "$bucket"
  aws --profile aeriq --region ap-southeast-2 s3api get-bucket-versioning --bucket "$bucket"
  aws --profile aeriq --region ap-southeast-2 s3api get-bucket-lifecycle-configuration --bucket "$bucket"
done
aws --profile aeriq --region ap-southeast-2 athena get-work-group \
  --work-group aeriq-dev-analytics --query 'WorkGroup.{State:State,Configuration:Configuration}'

# Target-scoped checks for unintended direct scheduled triggers.
aws --profile aeriq --region ap-southeast-2 events list-rule-names-by-target \
  --target-arn arn:aws:lambda:ap-southeast-2:<AWS_ACCOUNT_ID>:function:aeriq-dev-ingestion
aws --profile aeriq --region ap-southeast-2 events list-rule-names-by-target \
  --target-arn arn:aws:states:ap-southeast-2:<AWS_ACCOUNT_ID>:stateMachine:aeriq-dev-pipeline
aws --profile aeriq --region ap-southeast-2 scheduler list-schedules \
  --name-prefix aeriq- --group-name default --max-results 100
# For returned rules use events describe-rule and list-targets-by-rule; for
# schedules use scheduler get-schedule selecting Name, State, ScheduleExpression,
# Target.Arn ONLY (not Target.Input). Check any known non-default group separately.
# These scoped checks cannot prove absence of arbitrarily named/grouped schedules
# or other principals with invoke permission; account audit requires separate scope.
aws --profile aeriq --region ap-southeast-2 lambda get-policy \
  --function-name aeriq-dev-ingestion
```

The producer parameter prefix above must match `settings.py` (`/aeriq/dev/config/`).
Any missing resource, denied permission, obsolete execution or missing manifest is
a finding to resolve, not authorization to create/update it. Public snapshot body
compatibility needs a separately approved, local-only download/validation; head
metadata alone cannot establish schema or licensing compliance. None of the
commands above runs Athena SQL, invokes Lambda or starts Step Functions.
