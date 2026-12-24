**Current status — Batch 6C complete:** The owner subsequently confirmed review
of applicable AirLabs documentation and permission for intended snapshot/API
analytics, including routes and limited aircraft enrichment. No separate email
exists or is claimed. Both independent scopes are now permitted under the recorded
owner attestation; storage controls remain unchanged. Exact broader retention,
post-subscription and onward redistribution rights are not inferred. See the
[effective policy and final report](batch-6c.md). The dated assessment below records
the earlier checkpoint and is superseded for current output eligibility; it is
not a new evidence request.

# AirLabs owner-confirmed permission — Batch 6A

Recorded 2026-12-23. Evidence supplied in this conversation:

> The project owner confirms that publication permission has been obtained directly from AirLabs.

When asked for the permission wording/conditions, the owner clarified:

> just show data

**Assessment:** permission obtained is now **owner-confirmed**, superseding the
previous “not reported/obtained” uncertainty. Intended use is dashboard display.
No provider letter/email, quoted authorization clause, grant identifier, effective
date or conditions were supplied in the conversation or identified in the local
implementation documents. This record does not claim to have reviewed evidence
that was not supplied. No provider or account was contacted.

| Scope item | What is established by the supplied evidence |
| --- | --- |
| Publication | Owner confirms permission obtained directly from AirLabs. |
| Intended use | Display data in the AERIQ dashboard. |
| Authorized fields/products | Exact permitted records, route derivatives and aircraft enrichment scope not specified. The requested features are requirements, not quoted license conditions. |
| Audience | Public anonymous vs authenticated recruiter access not specified in the permission wording. Existing public dashboard architecture is not a license condition. |
| Delivery | Dashboard display intended; scope of the underlying public JSON API, download or onward redistribution not specified. |
| Raw storage / retention | Not specified; publication permission does not change existing storage gates or establish retention rights for existing inputs. |
| Derived outputs | Exact authorization for departure/arrival pairs, rankings, counts, unique-aircraft totals and enrichment not specified. |
| Attribution | Required wording, logo/link placement and notices not supplied. Existing attribution must remain. |
| Duration / other usage conditions | No effective/expiry date, subscription condition, caching/deletion condition or transfer restrictions supplied. |

The current coarse `PublicationPolicy` enables all AirLabs-derived public routes
AND aircraft enrichment when `airlabs.status=permitted`. It cannot express only
chart display, selected fields, a restricted audience or a retention limit.
Therefore the local example retains `unconfirmed` **output eligibility** while
recording the owner's confirmation. It does not classify the permission as
prohibited or dispute the owner. No runtime/provider/storage flag was enabled.

To complete scope review, use the actual provider wording or an owner-supplied
precise statement of its conditions. Keep confidential correspondence outside Git;
only a non-sensitive review reference and approved attribution belong in public
snapshot metadata. This is a missing scope input, not another request to approve
work already authorized. No live deployment or snapshot replacement is authorized.

All ADSB.lol, AirLabs and OurAirports integrations remain intact. OurAirports
coordinate eligibility and ADSB ODbL obligations remain separate decisions.
