# Batch 6A — AirLabs route publication plan

Batch 6B publisher deployment has since completed; see
[the deployment report](batch-6b.md) for current code/IAM and scoped eligibility.

Update: the subsequently approved read-only AWS verification has now been executed.
See [the consolidated live report](batch-6a-live-verification.md) for actual deployed
findings and the exact revised deployment/packaging/rollback sequence. The local
preparation record below is retained as history; it does not describe a deployment.

Local preparation only. The owner confirms AirLabs publication permission; the
[scope record](batch-6a-airlabs-permission.md) distinguishes that confirmation from
conditions not supplied. No AWS CLI, service invocation, provider request,
deployment, new ingestion or snapshot replacement was performed. Existing read-only
phase boundaries remain; this plan is not permission to execute write actions.
The previously prepared [read-only checks](batch-5c-aws-verification.md) are unchanged.

## Local assessment/configuration status

Updated the provider assessment and inert
`batch-5c-provider-policy.example.json` with the owner confirmation and dashboard
display intent. The example is not loaded by the application. Its AirLabs
redistribution value remains `unconfirmed` pending precise output-scope review,
not because the owner has failed to obtain permission. Existing runtime defaults,
producer SSM storage boolean and consumer `AIRLABS_STORAGE_ALLOWED` are unchanged.

Routes and enrichment already have functioning guarded reconstruction paths. There
is no permanently empty route query or disabled AirLabs integration to remove.
Once eligibility is explicitly established, the existing code can publish:

| Requested feature | Implementation/configuration and scope check |
| --- | --- |
| Departure–arrival airport pairs | Eligible AirLabs pinned Silver `flight_routes`, complete ICAO pairs or complete IATA fallback; confirm these fields are authorized. |
| Route rankings / sampled observations / unique aircraft | Recompute route grouping/counts before ranking from permitted rows; confirm derived output and distinct-aircraft scope. |
| Airport names/coordinates / globe arcs | Independently eligible OurAirports rows resolve route endpoints. Keep connection arcs separate from historical aircraft observations. |
| Aircraft/route enrichment | Current AirLabs eligibility also contributes registration/type/ICAO enrichment and aircraft catalog/type aggregates. Confirm these fields/derived uses rather than assuming a route-display grant covers them. |
| Coverage | Recompute eligible route/catalog coverage, preserve null unavailable vs true zero and existing limits. |
| Attribution / audience | Apply the actual required notice and approved audience to both frontend and API; UI visibility alone is not access enforcement. |

## Required publication configuration for a later approved deployment

1. Review exact scope and attach a non-sensitive evidence/review reference. Do not
   publish private correspondence or credentials. If the grant covers all current
   AirLabs-derived snapshot sections and the chosen audience/delivery, stage
   `PublicProviderPolicy.airlabs.status = "permitted"`, with `evidence` describing
   the reviewed grant and `review_reference` identifying the completed review.
   Do not substitute generic terms, test-fixture evidence or a made-up reference.
2. Independently stage `ourairports.status = "permitted"` with the existing Public
   Domain evidence so routes can resolve coordinates. Do not change ADSB status
   automatically; its ODbL compliance/eligibility remains separate.
3. If authorization covers routes/display but excludes aircraft enrichment, bulk
   JSON delivery or anonymous audiences, **do not enable the current broad flag**.
   First implement and test matching section/field eligibility gates, backend
   reader authorization or delivery restrictions. The current flag is too coarse
   for those conditions; avoid accidentally enabling excluded dimensions/counts.
4. Pass reviewed JSON through CloudFormation parameter `PublicProviderPolicy`,
   which supplies publisher `PUBLICATION_PROVIDER_POLICY`. Keep publication
   enabled only as explicitly approved for the deployment. No template default
   or deployed environment was changed in this update.
5. Do not alter producer `airlabs-storage-allowed` or consumer
   `AIRLABS_STORAGE_ALLOWED`. Display permission alone does not authorize new
   collection, storage or retention. Inspect effective booleans only in the
   approved read-only phase; do not read the API key.

## Regenerate the complete snapshot without new ingestion

After scope review AND explicit live-action approval:

1. Identify the latest successful eligible validated Gold execution using scoped
   read-only checks. Inspect matching execution, Gold metrics/validation and pinned
   Silver run IDs, 15 validated tables/views, checks and actual retained inputs.
   Successful execution alone is not proof of eligibility or snapshot identity.
2. Confirm existing AirLabs records can be retained/used under the permission.
   Verify the exact pinned Silver route/airport tables and provider provenance.
   Missing inputs or run identity are blockers, not permission to select unrelated
   “latest” tables or collect more records.
3. Package shared schema/validator and publisher runtime dependencies. Review/apply
   existing Silver/Gold IAM requirements and approved provider configuration.
   Preserve all provider exclusions and backend administrator controls.
4. With separate approval, run publisher validate-only for that execution (this
   invokes Athena and is NOT an action for the current restricted phase). Build
   the complete dashboard, not a hand-edited routes-only snapshot. Validate actual
   pairs, counts, unique aircraft, resolution/coverage, attribution/audience,
   shared contract, execution identity and 4 MiB limit.
5. With explicit publication approval, publish through the safeguarded path:
   archive first, reject stale executions, conditionally replace latest using the
   current ETag. Never bypass provenance/policy validation or inject route rows
   directly into a live snapshot. Verify both API and frontend acceptance.
6. Deploy the strict API only after latest is compatible, then the frontend and
   any approved orchestration changes. Verify route rankings and globe arcs using
   the published eligible data; do not report fixture checks as real-data success.
7. Retain compliant prior artifacts and follow the documented archive-first/CAS
   rollback procedure without new ingestion. Do not start the ingestion state
   machine as a release test.

## Current verification and remaining input

Focused offline regressions cover permitted AirLabs route/enrichment reconstruction,
independent airport eligibility, mixed-source leakage and storage/publication
separation. Fixtures are test-only and grant no actual permission.

Verification: **4 focused tests passed** (0 failed, 0 skipped). The updated inert
policy parsed successfully, recorded the owner confirmation and did not enable
broad AirLabs eligibility. `git diff --check` passed. No full suite, browser run,
AWS call, provider call, ingestion, dependency installation, deployment, snapshot
replacement or Git commit was performed; runtime/frontend behavior was unchanged.

Scope wording/conditions are the outstanding input. Deployment and snapshot
replacement independently require explicit approval even after that input arrives.
No production dashboard data changed in this update.
