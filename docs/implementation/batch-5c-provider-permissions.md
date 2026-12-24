**Superseding deployment status — Batch 6C:** ADSB ODbL, OurAirports Public
Domain and owner-attested AirLabs intended snapshot/API routes and limited
enrichment are now configured permitted. Attribution is retained. Storage and
broader reuse rights are separate. See [Batch 6C](batch-6c.md) and its effective
policy; earlier unconfirmed findings below describe historical checkpoints only.
No separate permission email is claimed or required again for this owner-confirmed
scope.

# Provider permission review — 2026-12-23

Current deployment update: Batch 6B records AirLabs as owner-confirmed/permitted
at the provider level and independently gates route/enrichment scopes. See
[the current deployment report](batch-6b.md); the earlier review below is retained
as dated evidence and is not the effective deployed policy.

## Owner permission update — Batch 6A

The project owner now confirms publication permission was obtained directly from
AirLabs and identifies the intended use as “just show data” in the dashboard.
This supersedes the earlier finding that no account-specific permission had been
reported. The actual AirLabs wording/conditions have not been supplied, so their
exact scope has not been reviewed. See [current evidence record](batch-6a-airlabs-permission.md)
and [deployment plan](batch-6a-deployment-plan.md).

The runtime policy value `unconfirmed` currently means **output eligibility scope
has not been reviewed**, not that the owner's report is rejected or that AirLabs
publication is prohibited. Do not infer new storage or bulk redistribution rights.

This is a documented engineering review, not an account-specific license grant.
Only official documentation pages were requested; no aviation APIs were called.
Runtime policy defaults remain unchanged and unconfirmed providers remain excluded.

| Provider | Exact official source and clause | Finding and remaining condition |
| --- | --- | --- |
| ADSB.lol | https://www.adsb.lol/docs/open-data/api — license/usage; page updated 2026-12-04. https://www.adsb.lol/docs/open-data/historical — license. | Both identify ODbL 1.0. Storage, processing and reuse have an open-license basis, subject to its obligations. The API page currently describes 500 requests/day without a key; this is a service quota, not a redistribution grant. Existing configured quotas must be checked before later ingestion. |
| ADSB.lol | https://www.adsb.lol/docs/privacy-license — license paragraph | CC0 paragraph concerns data **sent to** the provider, not blanket CC0 licensing of retrieved API output. Do not mislabel API snapshots CC0. |
| ODbL | https://opendatacommons.org/licenses/odbl/1-0/ — §§3.1, 4.2–4.7 | §3.1 grants database-use rights subject to conditions. §4.2 requires notices/license URI; §4.3 requires source/license notice for public produced works; §4.4 addresses derivative-database share-alike and incompatible added contents; §4.6 requires offering the database or machine-readable alterations/method. §4.5(c) distinguishes internal organisational use; §4.7(c) allows authentication without restricting license rights. Record AERIQ’s classification and compliant source/method offer before enabling public ADSB output. |
| OurAirports | https://ourairports.com/data/ — Terms of use / Downloads | Airport data is Public Domain, without an accuracy/fitness guarantee. Downloads paragraph permits reuse and requests, but does not require, credit. Storage, internal processing, derived analytics and public/recruiter display of this reference dataset have an explicit reuse basis; preserve attribution. |
| AirLabs | https://airlabs.co/terms-of-service — updated 2021-07-20; Content/Prohibited Uses, Intellectual Property, Subscriptions, Amendments | General site terms reserve service IP and describe prohibited uses/subscriptions. They do **not** establish account-specific retention, route-output licensing, free-plan public redistribution or a recruiter-demo exception. No explicit blanket prohibition on all derived aviation analytics was located either. Mark **unconfirmed**, not prohibited. |
| AirLabs | https://airlabs.co/docs/ — Introduction, API Key, Common Errors; https://airlabs.co/ — free-package invitation | API integration/authentication and free access are documented, not a data redistribution license. The homepage pricing table is dynamically populated; this review did not establish the account’s package/version or current retention rights. The local 1,000/month cap is repository configuration, not verified official plan entitlement. |

Account-specific evidence still needed from AirLabs: plan/order terms applicable
when the existing data was obtained; raw Bronze retention and permitted duration;
Silver/Gold persistence; derived route rankings and counts; aircraft enrichment;
public records/API distribution; authenticated external recruiter demos; required
attribution, caching, deletion and post-subscription conditions. Written provider
confirmation should name these uses if the account agreement does not answer them.
No email was sent and no account or secret was accessed.

Authentication alone does not turn external recruiters into the account holder’s
internal staff or remove a provider’s license conditions. Do not mix AirLabs
restricted contents into an ODbL derivative without an appropriate rights basis.
Keep the producer SSM and consumer storage gates unchanged, even if public-display
permission is later granted. Existing stored records still need lawful retention.

A draft policy lives in `batch-5c-provider-policy.example.json`. It is **not loaded
by the application**. Only OurAirports is permitted in that draft; ADSB public
compliance and AirLabs account permission still need operator confirmation. Do
not deploy it implicitly or use test-fixture permission strings as evidence.
