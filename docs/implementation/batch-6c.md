# Batch 6C — publication, strict API deployment and recovery complete

Operations completed 2026-12-23 UTC; interruption closeout 2026-12-24 Asia/Kolkata.
This replaces the earlier blocked report. The owner's subsequent explicit scope
confirmation and authorization superseded its unresolved permission gate. No
separate permission email exists or is claimed. Closeout inspected the completed
private recovery evidence and made **zero additional AWS requests**; successful
invocations, queries, deployments, tests and browser checks were not repeated.

## Inputs and publication gates

- Execution: `aeriq-api-20261221-172247-8f52a82c`.
- Validated Gold: `d73ebf8c3c1c4ca28ca9fe5ac41c9439`.
- Pinned Silver: `85b1a47b024a4d009f7c02be1f31cc20`.
- Gold validation: SUCCESS, 15 tables/views, 97 passed checks, zero failed.
- Two publisher invocations: validation-only VALIDATED, then publication SUCCESS.
  Each executed 18 Athena SELECT analytics queries and scanned 36,033,409 bytes;
  total 36 queries / 72,066,818 raw bytes scanned. This is not billed-scan volume
  or a dollar-cost estimate. No ingestion or Silver/Gold rebuild occurred.
- Snapshot generated `2026-12-23T15:48:06.866186+00:00`; schema `1.0`;
  3,288,674 bytes, below the 4 MiB limit (4,194,304).
- Shared Python strict-public-policy validation and actual TypeScript parser both
  accepted the published body before API deployment. All eight sections present.
  Execution matching, Gold validation, archive-first and conditional latest
  replacement safeguards remain enforced. Archive and latest have matching bytes.

## Provider eligibility and limits

The effective deployed policy is [batch-6c-provider-policy.json](batch-6c-provider-policy.json).
ADSB.lol is permitted under previously reviewed ODbL evidence, with source/license
notices and the machine-readable published collection available via the dashboard
API. OurAirports is permitted under its Public Domain terms, with attribution.
AirLabs provider eligibility, routes and aircraft enrichment are independently
permitted for the intended AERIQ portfolio/recruiter snapshot analytics and existing
API delivery, on the owner's confirmation after reviewing AirLabs documentation.
This is an owner attestation, not an independently reviewed written grant.

Covered outputs include departure–arrival pairs, rankings, sampled observations,
per-route unique aircraft, airport connection arcs and limited aircraft catalog
enrichment. No raw database resale or broader storage/retention grant is inferred.
Exact account-specific attribution wording, retention/deletion duration,
post-subscription conditions and broader onward redistribution rights are not
independently evidenced; these remain limits for future scope changes, not a
silent exclusion of the owner's confirmed intended analytics. Existing storage
controls were unchanged; the consumer storage gate was false at the prior verified
checkpoint. Producer storage settings were not newly verified (prior access was
denied). All three integrations and administrator-only manual ingestion remain.

## Actual published data

| Output | Verified count |
| --- | ---: |
| Underlying route pairs / resolved pairs | 7,502 / 7,437 |
| Published route rankings and coordinate-resolved connection pairs | 1,000 |
| Sampled observations across those 1,000 route rows | 2,791 |
| Unique aircraft per published route (range) | 2–50 |
| Published aircraft positions / trajectory observations | 5,000 / 1,000 |
| Published aircraft directory / airport references | 3,000 / 1,500 |
| Observed distinct aircraft / eligible aircraft observations | 16,524 / 30,822 |

The route-count cap is deliberate; the Overview ranking table displays its top 10.
The 2,791 observations are not the complete source-route total, and per-route
unique counts cannot be summed into a globally deduplicated aircraft total.
Top route KACK–KBOS has 50 sampled observations / 50 unique aircraft. Aircraft
status reconciles: 14,770 airborne + 1,738 grounded + 16 unknown = 16,524.
Altitude and speed distributions each sum to 30,822 eligible observations.
The published directory contains 960 multi-provider records; 2,990 registrations
and 2,987 aircraft types are populated, without attributing every field to AirLabs.
Atmospheric source data is absent for GRU, JFK and LAX; no values were fabricated.
Private unfiltered Gold table totals remain withheld from public pipeline counts.

## Deployed results

The publisher received a configuration-only policy update using the previous
CloudFormation template; its already-deployed code was not redeployed. Hash:
`4akwprIX72UsM/B19Tn/pfqjhiLWwMgXu5ONRV7G7yQ=`.

The strict API was packaged from 13 allowlisted current source files (38,623-byte
ZIP), including the shared schema/policy/validator. Its deployed code hash is
`f4J4Wn+sIrWqsslNjAHLbEOtTDxMRuTJpBc+Actcsk8=`; revision
`cc73f26a-278a-4d0c-a7b5-9ceca5654cf5`; stack UPDATE_COMPLETE.
Only ApiFunction.Code actually changed. The change set also listed a dependent
API Body reevaluation; processed-template comparison proved identical gateway,
CORS, JWT/integration definitions and preserved parameters. API IAM was unchanged.

Live endpoint: `https://tjgx4x7o84.execute-api.ap-southeast-2.amazonaws.com`.
Dashboard GET returned 200 and its parsed snapshot exactly matched S3. The API
wire response is 3,290,842 bytes; `no-store`, `nosniff` and allowed localhost CORS
were verified. Protected status returned 401 anonymously. The real packaged
handler returned 403 for a local recruiter execution attempt with network blocked.
No live pipeline POST, administrator login or ingestion execution was tested.

## Live-data frontend verification and functional fix

An isolated production preview used the actual deployed API and published data;
only local static hosting was proxied under the existing permitted localhost
origin. This was not a Vercel/frontend deployment. All eight pages passed at
390, 768 and 1440px (24 route/viewport checks), including readable visible KPIs,
13 manual chapters and actual rankings. Real Motion and WebGL were used.
All five modes, route arcs, simultaneous historical trails and markers, density,
camera presets/reset and navigation/back-forward passed. The successful session
used one shared dashboard request; no console errors or synthetic responses.
The separate header health/latest-status GETs were read-only.

Of 1,000 actual trajectory observations covering 10 aircraft, six had eligible
continuous trails (45 rendered fading bands); four were excluded for conflicting
coordinates at identical instants. Unsupported gaps and movement were not invented.

The initial live-data run exposed the 10-second request timeout aborting a valid
3.3 MB body transfer; response parsing incorrectly labelled the abort invalid JSON.
The dashboard alone now has a 45-second read budget; aborted/failed body reads
retain timeout/cancellation/network classification. Shared caching, other request
timeouts, animation behavior and no-polling operation are preserved. Five added
regressions cover GET/POST body timeout/cancellation and a slower large body.
18 focused client/cache tests across two files passed. Type checking, focused
ESLint, artifact checks and the final local production preview build passed.
The existing large globe chunk warning remains; no unrelated bundle restructuring.
Earlier harness expectations for animated values/camera coordinates were corrected;
they were not production defects. These checks were not repeated during closeout.

Frontend source also preserves source/license attribution in the shell, updates
the manual's publication text, and exposes complete airport names in route/arc
tooltips. These local improvements require a later authorized frontend deployment.

## Recovery and operational boundaries

[Recovery details](batch-6c-recovery.md) record the separate verified compatible
private copy and the unchanged legacy backup. The compatible copy's downloaded
bytes and strict schema were verified before the interruption. No restore occurred.
Bucket public-access blocks and AES256 encryption remained intact. Latest was not
replaced while making this recovery copy. Neither bucket has versioning; retain
both distinct backup keys and conditional-write safeguards.

AWS services were invoked and scoped publication/API configuration changes were
performed under explicit approval. No new ingestion, aviation-provider API call,
scheduled update, dependency installation, unrelated infrastructure deployment,
Vercel/GitHub Actions work, Git commit/push/stash/reset or repeated full suite.
The user's dev server was left untouched; the isolated preview has stopped.

See [verified results](batch-6c-verified-results.json) and the
[command/result ledger for the final README](batch-6c-command-record.md).
Raw snapshot bodies, response envelopes/logs and confidential runtime details
remain outside the repository in the private release workspace. This closes
Batch 6C; no subsequent deployment batch has begun.

## Files changed in Batch 6C

- `frontend/src/api/client.ts`, `frontend/src/api/queries.ts`,
  `frontend/src/test/apiClient.test.ts`: large-body timeout and abort handling.
- `frontend/src/components/layout/ApplicationShell.tsx`,
  `frontend/src/styles/index.css`: provider/source attribution footer.
- `frontend/src/pages/FlightManualPage.tsx`: current scoped publication wording.
- `frontend/src/pages/AnalyticalDashboardPage.tsx`,
  `frontend/src/components/radar/GlobeRadar.tsx`: full route airport tooltips.
- `tests/browser/verify_live_snapshot.cjs`: isolated actual-data verification.
- `docs/implementation/batch-6c*`, `batch-6a-airlabs-permission.md`,
  `batch-5c-provider-permissions.md`, `batch-6b-next-phase.md`: effective policy,
  final evidence, recovery and historical-status corrections.

Existing changes from earlier batches were preserved; this is not a clean-worktree
claim or an attribution of every uncommitted file to Batch 6C.
