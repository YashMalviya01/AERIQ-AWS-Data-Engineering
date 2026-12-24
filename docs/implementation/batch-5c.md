# Batch 5C — final local readiness report

Update: the owner has subsequently confirmed AirLabs publication permission.
See [Batch 6A evidence and scope record](batch-6a-airlabs-permission.md); earlier
permission findings below describe the original Batch 5C review.

Review date: **2026-12-23**. Local work is complete; this is **not a live-production
certification**. Provider/account rights and actual AWS state remain release gates.
No visual redesign, live AWS action, provider API call, ingestion, snapshot
replacement, deployment, workflow activation, dependency installation or Git
commit/push/stash/reset was performed. Official documentation/advisory services
were researched. `npm ci` was dry-run only, not an install.

## 1. Executive outcome

All eight pages, thirteen manual chapters, all three providers, five globe modes,
simultaneous historical trails, latest gauge/category fixes and the publication
safeguards remain present. Added route-module lazy loading, production SPA hosting
configuration, reproducible source packaging/import tests and offline audit tools.
The entry bundle is about 53% smaller; overall emitted JS is slightly larger.
Full regression plus targeted failure corrections now cover **602 Python and
121 frontend tests**, with no remaining test failures/skips. Live route restoration
requires AirLabs account permission and approved deployment/publication; no records
were fabricated to make it appear complete.

## 2. Files created/modified in this batch

Existing Batch 5A/5B working-tree changes were preserved, not attributed to 5C.

Modified:

- `.gitignore`: explicit generated snapshot/Vercel metadata exclusions.
- `frontend/src/auth/AuthProvider.tsx`, `frontend/src/components/layout/ApplicationShell.tsx`: single-use callback initialization, handled auth errors and visible recovery notice.
- `frontend/src/app/App.tsx`: lazy pages with accessible Suspense fallback;
  development-only showcase excluded from production output.
- `frontend/src/test/App.test.tsx`, `aircraftPages.test.tsx`,
  `analyticalDashboards.test.tsx`, `applicationShell.test.tsx`,
  `pipelineManual.test.tsx`: wait for genuinely asynchronous page modules.
- `frontend/src/test/components.test.tsx`: remove obsolete inline-background
  implementation assertion; white surfaces are verified in real browser tests.

Created:

- `frontend/vercel.json` (Vite/install/build/output + SPA rewrite; not deployed).
- `scripts/local/bundle_report.mjs` (raw/gzip-9/Brotli offline measurements).
- `scripts/local/package_lambdas.py` (source allowlists for API/publisher).
- `scripts/local/security_scan.py` (redacted current/history pattern scan).
- `scripts/local/validate_infrastructure.py` (offline cfn-lint + ASL graph).
- `scripts/local/run_pytest.py` (matched Python Spark workers; blocked WAN sockets).
- `tests/unit/test_release_packaging.py` (two isolated artifact import tests).
- `tests/browser/verify_local_roles.cjs` (actual OIDC client with local signed identity fixtures, single callback, recruiter/admin/error flows).
- `tests/browser/verify_production_routes.cjs` (built assets, direct/cached routes,
  history navigation, no unwanted route prefetch, recruiter read-only view).
- This report, `batch-5c-provider-permissions.md`,
  `batch-5c-provider-policy.example.json`, `batch-5c-security-cost.md`,
  `batch-5c-release-plan.md`, `batch-5c-aws-verification.md`, and
  `batch-5c-evidence/bundle-{before,after}.json`.

No backend runtime logic, provider storage flags, IAM or infrastructure templates
were changed in 5C. The API/publisher build directories in `/tmp` were test-only.
The frontend directory was already untracked and remains so; no index changes.

## 3. Route lineage/root cause and resolution status

The existing implementation retains the complete route path:

1. Producer `settings.py` reads the SSM AirLabs storage boolean; `api_client.py`
   retrieves the secret only if allowed and fetches flight observations server-side.
2. Producer/queue events preserve `provider=airlabs`, `dataset=flight_routes`;
   consumer enforces independent `AIRLABS_STORAGE_ALLOWED` (template default false)
   before Bronze persistence. Producer scheduling remains manual/orchestrated.
3. Bronze inventory verifies dataset/provider identity. Silver normalises ICAO/IATA,
   timestamps and `has_complete_route` / `has_icao_route`, deduplicates observations,
   and preserves provenance. Private processing supports this existing source.
4. Gold creates route/aircraft dimensions and resolves airport codes, but merged
   dimensions lose some field provenance. They cannot be blindly published.
5. Public queries pin the Silver run from matching validated Gold metrics and
   validation, filter eligible AirLabs rows **before** route counts/unique ICAOs,
   and join permitted OurAirports rows for coordinates. Complete-route and airport
   resolution conditions are intentional, not disabled features. ICAO is preferred
   when available; otherwise complete IATA pairs. No aircraft movement is inferred.
6. Publisher route rankings include observations/unique aircraft/resolved names and
   coordinates, up to 1,000 resolved routes. Coverage is reconstructed separately;
   unavailable permissions produce null counts, not false zero activity. Airport
   catalog display limit does not constrain route resolution's full airport input.
7. API returns only guarded snapshots; frontend uses route tables/rankings and
   airport connection arcs, distinct from ICAO historical aircraft trails. Layer
   controls can hide a supported mode without deleting its data/features.

Precise blockers: AirLabs storage and external/derived-display rights for this
account are unconfirmed; deployed producer/consumer/publisher settings, prior
snapshot contents and retained validated run tables were not accessed. Default
public policy `{}` excludes all source rows intentionally. There is no unconditional
empty route query remaining; both eligible AirLabs and eligible OurAirports are
needed for **coordinate-resolved** public arcs. Missing complete pairs, invalid
codes, unresolved airports or expired/missing pinned inputs can independently
produce no displayed arcs even after licensing approval.

No production records were read, exported or made eligible in this batch. The
compliant primary path is written/account-specific permission followed by guarded
publication from the retained validated Gold/Silver run. If rights cover only gated
demos, use the documented Cognito reader variant after approval. If rights cover
neither, keep explicit unavailable states and demonstrate architecture/fixtures
locally; do not infer airports from coordinates/callsigns or substitute a fabricated
route dataset. None of these alternatives permanently removes AirLabs or routes.

## 4. Licensing evidence and access recommendation

[Provider review](batch-5c-provider-permissions.md) records official URLs, clauses,
review dates and remaining account questions. OurAirports has a Public Domain
reuse declaration. ADSB API/archive documents ODbL; public notice/share-alike/access
obligations need an AERIQ compliance decision. AirLabs general public terms do not
establish this account's storage/redistribution/derived-recruiter-demo rights;
status remains **unconfirmed**, not a claim of universal prohibition. The separate
policy example is inert and changes no deployed/default policy.

Recommend anonymous read-only access for eligible portfolio data plus existing
administrator Cognito. The [release plan](batch-5c-release-plan.md) compares gated
recruiter access and describes the minimal existing-Cognito alternative. Login is
not a license grant. Backend admin enforcement is verified locally, not just UI
visibility. Live Cognito/recruiter-group sign-in remains unverified.

## 5. Publication compatibility and packaging

Shared schema, semantic/size validation, provider-before-aggregate reconstruction,
matching execution/Gold/Silver identity, archive-first writes and conditional latest
replacement were reviewed/tested. API is strict about public provider metadata;
legacy snapshots lacking it will be rejected even if schema version is `1.0`.
Frontend supports structurally safe v1/null metrics; it cannot confer permission.
Existing live snapshot compatibility is unknown until an approved download.

Source packaging previously lacked a repeatable way to include the shared JSON
and validator in both Lambdas. New packaging/import tests verify that each artifact
loads outside the checkout, with outbound network disabled; publisher additionally
contains regions/runtime/query dependencies. IAM source already grants the needed
pinned Silver+Gold access; deployed policy/boundary state is unknown. Lambda SDK
conditional-write support still requires deployed-version verification.

See [deployment/rollback sequence](batch-5c-release-plan.md): verify first; preserve
compliant artifacts; deploy publisher/IAM; validate and publish the approved reused
run; deploy strict API only after latest is compatible; then frontend/orchestration.
Never start the ingestion state machine to test a deployment. Recover only a
compliant validated snapshot with archive-first/CAS checks; no unconditional copy,
no silent stale-run bypass, no rollback to a permissive API. No ingestion needed.

## 6. Production bundle measurements

Bytes, not decimal kB; compression calculated per asset (gzip level 9 / default
Node Brotli), not a claim about Vercel's wire compression or elapsed page speed.
Vite 8.4.5 and lockfile unchanged. Baseline used shell Node 20.19.5; supported final
production build used Node 22.20.0, so this is an artifact comparison, not a
controlled CPU/build-time benchmark.

| Asset grouping | Before raw / gzip / Brotli | After raw / gzip / Brotli |
| --- | --- | --- |
| Entry JS | 1,150,899 / 335,944 / 282,316 | 542,684 / 168,984 / 146,527 |
| All emitted JS | 3,371,785 / 962,720 / 781,879 | 3,380,199 / 973,797 / 798,503 |

Entry reduction: **52.85% raw, 49.70% gzip, 48.10% Brotli**. All-JS changes:
+0.25% raw, +1.15% gzip, +2.13% Brotli, due to split module/chunk overhead. The
unchanged heavy WebGL graph is still about 2.17 MB raw / 617 kB Vite gzip and loads
only on radar. No claim is made that overall JavaScript downloads are 53% smaller.
The initial overview additionally requests its analytical/shared chunks; the full
entry-only reduction must not be presented as total first-page savings.

Production preview verified that unvisited radar/globe/manual/aircraft modules are
not prefetched. Four analytical routes share one lazy module to retain existing
architecture and avoid duplicating chart code. All route changes retain the shared
snapshot query. The dev showcase is absent from final production assets. The
remaining >500 kB Vite warnings for entry/WebGL are reported, not suppressed.
Detailed asset sizes are in `batch-5c-evidence/`.

## 7. Performance/resource review

Existing globe lazy loading, ResizeObserver sizing, bounded marker decluttering
(240/500/900), airport label budgets, 1.75 pixel-ratio cap, no artificial auto-rotate,
provider-limited trajectory input (publisher cap 1,000) and at most six opacity
bands per continuous segment remain. Routes are capped by publisher at 1,000;
charts/table pages preserve accessible data rather than hiding categories. Type
and directory processing use existing memoisation; no speculative new cache.

Observers/listeners and visibility callbacks clean up; offscreen/hidden globe and
architecture pause. Installed globe.gl destructor cancels animation and tears down
its layers/renderer via React binding on unmount; no duplicate manual destructor
was added. Motion respects reduced motion. Query retries and 10s network timeout
remain bounded; admin 15s polls prevent overlap and abort/stop with a 30min watchdog.
Freshness uses a shared local clock, not network fetch/pipeline success inference.
No automatic collection, snapshot polling, route prefetching or new production API
requests were added. No long-duration GPU memory profiling was performed.

## 8. Security and cost outcome

See [security/cost audit](batch-5c-security-cost.md) for exact findings and proposed
changes. Redacted history/current scan, secret handling, authorization, role scope,
lock ownership, error sanitisation and ignore rules were checked. A local ignored
`.env:1` credential candidate remains private; no historical match was found.
Dependency audits are **not clean**: two high npm dev-package findings (one parse5
advisory via jsdom) and one installed PySpark package with a History Server advisory
(two advisory IDs for one issue). No production browser package finding was reported
in that npm audit, but dev/legacy upgrades remain open review items.

No live bucket policies, role boundaries, account billing or schedule inventories
were queried. Workgroup scan limit is 100 MiB/query with enforcement false; data
retention files are proposals/configuration, not deployed proof. Logs use 7-day
retention in templates; history has no bounded expiration there. Default manual
runs, queue/DLQ protections, quota accounting and bounded UI polling are preserved.
No unsupported AWS savings estimate is claimed.

## 9. Verification results and reproducible commands

One consolidated backend/full frontend run was performed. Failing files were
rerun after fixes; an additional 20 affected auth/shell tests passed after the
browser-discovered callback fix. No successful full suite was repeated.

| Check | Initial consolidated result | Corrected/final result |
| --- | --- | --- |
| Python | 581 passed, 21 failed, 0 skipped (602 total) | 21/21 affected Spark tests passed with matched Python; **602 distinct passing, 0 unresolved failures, 0 skips** |
| Frontend | 98 passed, 23 failed, 0 skipped (121 total, 19 files) | All 42 tests in 5 affected files passed; other 79 unchanged passes -> **121 distinct passing, 0 unresolved failures, 0 skips** |
| Ruff | Passed for src/tests/scripts/local | Passed again after local runner |
| ESLint | Passed full frontend | Passed after async-test corrections |
| TypeScript | Passed in production build | Explicit full typecheck passed after test changes |
| Production build | Baseline + measured optimised build | Final Node 22 build passed; large chunk warnings remain |
| Infrastructure | 9 cfn-lint templates, 31 ASL states | 0 errors, 0 warnings; outbound sockets blocked |
| Artifact imports | API and publisher imports included in full pytest | 2 passed, including byte-identical shared JSON |
| Shared schema/provider/API/orchestration | Included in full pytest/Vitest | Passed; publisher-built Python-validated payload accepted by TS |
| Whitespace | `git diff --check` | Passed |
| npm install readiness | Offline npm ci dry-run | Passed; actual clean npm ci NOT performed |

The Python failures were environment-only: system Python 3.15 workers versus the
3.12 driver. `PYSPARK_PYTHON=<absolute .venv/bin/python>` fixes this; the reusable
runner pins it automatically. Frontend failures were synchronous route assumptions
plus one old inline-style assertion; tests now await page content and white cards
are verified in browser. A further local OIDC browser test found Strict Mode exchanging the same code
twice. AuthProvider now reuses one initialization promise, handles rejected
callbacks/redirects without unhandled errors, removes callback query parameters,
and shows a generic recovery message. Twenty affected auth/shell tests passed.
No production animation/data behavior was weakened.

Successful local commands (use existing Node 22 on PATH):

```sh
.venv/bin/python scripts/local/run_pytest.py -q --junitxml=/tmp/aeriq-results.xml
.venv/bin/ruff check src tests scripts/local
npm run test --prefix frontend
npm run lint --prefix frontend
npm run typecheck --prefix frontend
npm run build --prefix frontend
node scripts/local/bundle_report.mjs
.venv/bin/python scripts/local/package_lambdas.py --output /tmp/aeriq-packages
.venv/bin/python scripts/local/security_scan.py
# On this machine, bundled cfn-lint/PyYAML already exist in SAM's interpreter:
/opt/homebrew/Cellar/aws-sam-cli/1.175.0/libexec/bin/python scripts/local/validate_infrastructure.py
git diff --check
```

The first command documents the corrected environment; the observed run used the
same network guard inline plus a targeted 21-test correction, rather than another
whole-suite run. The SAM interpreter path is machine-specific. Full logs/JUnit and
JSON summaries remain local under `/tmp/aeriq-5c-*`; do not treat them as Git artifacts.

## 10. Real browser verification (isolated fixtures, not live aviation data)

All browser traffic to production/provider services was blocked or fulfilled before
network access. Existing Playwright and installed Chrome were used; real Motion
and WebGL were retained, no animation mocks. Every runner closes its browser/server.

- `verify_reliability.cjs`: **8 scenarios passed** — all routes/13 chapters and
  visible KPIs; delayed load; cached paused refresh; invalid payload/retry; bounded
  network failure; pipeline-vs-snapshot identity; freshness without fetching;
  publisher-built unavailable values across all KPI pages.
- `verify_visuals.cjs`: **48 route/viewport checks** at 320, 390, 768, 1024, 1440,
  1920px; 8 interaction groups passed: sticky/manual anchors, rotation/presets/reset,
  keyboard selection/zoom/density, layer controls, tooltip containment/units,
  all-category exploration, offscreen/reduced-motion flow, WebGL fallback.
- `verify_kpis_trails.cjs`: **6 scenarios passed** — centered white KPIs and visible
  simultaneous aircraft/trails at 390/768/1440; absent/restricted/gapped trails
  give explicit explanations. Fixtures are test observations, not eligible live data.
- `verify_operational_presentation.cjs`: **3 viewport checks passed** — exact red/
  Mist gauge styling, joined percentage, no ring overlap, every altitude/speed bin
  in correct order, ft/kt, preserved counts/accessible rows, no horizontal overflow.
- `verify_local_roles.cjs`: **3 scenarios passed** using the real OIDC client and
  locally signed test identities: recruiter read-only, administrator confirmation/
  mocked busy response, rejected callback recovery. One PKCE code exchange per
  callback under Strict Mode, no unhandled errors or external requests. These
  tests do not certify actual Cognito/Gateway policy enforcement.
- `verify_production_routes.cjs`: built preview, all 8 direct/cached routes,
  back/forward, no unvisited route/globe prefetch, readonly recruiter view,
  aircraft search/filter interactions, 0 page errors/external network calls.

Browser API responses were controlled local fixtures; synthetic route arcs are
not verification of real AirLabs output. All five modes and genuine Three.js
rendering were exercised, but no eligible **real-data** route publication was
verified. Live Cognito admin/recruiter sign-in and actual deployed backend IAM/JWT
behavior remain pending the approved AWS/deployment phase. Backend admin permissions and poll cleanup are covered by local backend/frontend
integration tests; browser role flows used a local identity provider, not live
Cognito authentication validation.

## 11. Prepared verification, deployment and CI

[Read-only AWS commands](batch-5c-aws-verification.md) use profile `aeriq` and region
`ap-southeast-2`, select only non-secret Lambda settings, scope resources and verify
Gold/Silver provenance/snapshot metadata. **None was executed.** Scoped schedule
checks have explicitly documented limits and are not proof about all account
resources. The [release plan](batch-5c-release-plan.md) covers publisher-first
compatibility, approved publication, rollback, Vercel variables/SPA/root-parent
schema, Cognito/CORS and a separate manually approved OIDC deployment workflow.
No active workflow or IAM trust role was created. No final README was written.

## 12. Outstanding classifications

| Status | Item |
| --- | --- |
| Completed | Local code, packaging tools/tests, route lineage review, official licensing evidence record, security/cost review, full regression with focused corrections, responsive fixture browser checks. |
| Ready for deployment | Lazy frontend and Vercel SPA configuration; source package preparation. Release remains conditional on the checks below, not permission to deploy now. |
| Requires user approval | Execute prepared read-only AWS commands; choose access model; provider/ODbL compliance attestations; any backend/frontend publication/deployment or OIDC/workflow activation. |
| Blocked by external permission or infrastructure | AirLabs account storage/derived/external-demo rights; actual validated run retention/provenance and deployed SDK/IAM/API/snapshot compatibility; live Cognito/CORS/bucket protections; real-data routes. |
| Optional improvement / external infrastructure review | jsdom/parse5 development-tool upgrade and Spark/Glue History Server exposure/patch plan. No vulnerable tooling was silently upgraded or declared fixed. |
| Optional improvement | Deeper WebGL/vendor splitting, long-running GPU memory profiling, measured backend public-summary caching, additional budgets/alarms and bounded archive retention after rollback requirements. |

Stop here. The next batch must explicitly approve AWS verification and subsequent
changes. No unresolved permission is treated as granted and no fake production
metric/trajectory/route was introduced.
