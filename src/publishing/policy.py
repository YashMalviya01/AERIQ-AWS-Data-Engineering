"""Explicit public redistribution decisions, separate from ingestion controls.

No network lookup, API accessibility, or ingestion storage flag grants publication
rights. Operators must supply reviewed evidence; absent decisions fail closed.
"""

import json
import os
from dataclasses import dataclass, field

PROVIDERS = ("adsb", "airlabs", "ourairports")
AIRLABS_SCOPES = frozenset({"routes", "aircraft_enrichment"})
DOCUMENTATION = {
    "adsb": {"url": "https://www.adsb.lol/docs/privacy-license", "license": "ODbL 1.0 (review obligations before publication)"},
    "ourairports": {"url": "https://ourairports.com/data/", "license": "Public Domain (verify applicable dataset terms)"},
    "airlabs": {"url": "https://airlabs.co/", "license": "Account-specific storage and redistribution terms require review"},
}


@dataclass(frozen=True)
class PublicationPolicy:
    decisions: dict = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.decisions, dict) or set(self.decisions) - set(PROVIDERS):
            raise ValueError("Invalid publication providers")
        for decision in self.decisions.values():
            if not isinstance(decision, dict) or decision.get("status") not in {"permitted", "unconfirmed", "prohibited"}:
                raise ValueError("Invalid redistribution decision")
            if decision["status"] == "permitted" and any(
                not isinstance(decision.get(key), str) or not decision[key].strip()
                for key in ("evidence", "review_reference")
            ):
                raise ValueError("Publication permission requires evidence and a review reference")
        scopes = self.decisions.get("airlabs", {}).get("scopes", {})
        if (not isinstance(scopes, dict) or set(scopes) - AIRLABS_SCOPES
                or any(value not in {"permitted", "unconfirmed", "prohibited"} for value in scopes.values())):
            raise ValueError("Invalid AirLabs publication scopes")

    @classmethod
    def from_env(cls):
        return cls(json.loads(os.getenv("PUBLICATION_PROVIDER_POLICY", "{}")))

    @property
    def permitted(self):
        return frozenset(provider for provider, d in self.decisions.items() if d["status"] == "permitted")

    @property
    def airlabs_scopes(self):
        """A publication attestation never implicitly grants every derived use."""
        if "airlabs" not in self.permitted:
            return frozenset()
        return frozenset(scope for scope, status in self.decisions["airlabs"].get("scopes", {}).items()
                         if status == "permitted")

    def metadata(self):
        return {
            provider: {
                "integration": "implemented",
                "storage_permission": "not_observed_by_publisher",
                "storage_control": (
                    "Producer SSM airlabs-storage-allowed and consumer AIRLABS_STORAGE_ALLOWED"
                    if provider == "airlabs" else "Existing ingestion configuration and provider terms"
                ),
                "redistribution": self.decisions.get(provider, {}).get("status", "unconfirmed"),
                "evidence": self.decisions.get(provider, {}).get("evidence"),
                "review_reference": self.decisions.get(provider, {}).get("review_reference"),
                **({"scopes": {scope: self.decisions.get(provider, {}).get("scopes", {}).get(scope, "unconfirmed")
                               for scope in sorted(AIRLABS_SCOPES)}} if provider == "airlabs" else {}),
                **DOCUMENTATION[provider],
            }
            for provider in PROVIDERS
        }
