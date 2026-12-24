"""Shared snapshot contract and semantic validation, without runtime dependencies."""

import json
import math
import re
from datetime import datetime
from pathlib import Path

from src.publishing.config import MAX_SNAPSHOT_BYTES
from src.publishing.policy import PROVIDERS, PublicationPolicy

CONTRACT = json.loads(Path(__file__).with_name("snapshot_contract.json").read_text())
REQUIRED_SECTIONS = frozenset(CONTRACT["$defs"]["data"]["required"])


def _matches(value, schema):
    if "$ref" in schema:
        return _matches(value, CONTRACT["$defs"][schema["$ref"].rsplit("/", 1)[-1]])
    if "anyOf" in schema:
        return any(_matches(value, option) for option in schema["anyOf"])
    if "const" in schema:
        return type(value) is type(schema["const"]) and value == schema["const"]
    if "enum" in schema and value not in schema["enum"]:
        return False
    kind = schema.get("type")
    if isinstance(kind, list):
        return any(_matches(value, {**schema, "type": k}) for k in kind)
    if kind == "null":
        return value is None
    if kind in {"integer", "number"}:
        return (type(value) in (int, float) and math.isfinite(value)
                and (kind != "integer" or int(value) == value)
                and value >= schema.get("minimum", -math.inf)
                and value <= schema.get("maximum", math.inf))
    if kind == "boolean":
        return type(value) is bool
    if kind == "string":
        if not isinstance(value, str) or ("pattern" in schema and not re.search(schema["pattern"], value)):
            return False
        if schema.get("format") == "date-time":
            try:
                return bool(re.search(r"(?:Z|[+-]\d{2}:\d{2})$", value)) and datetime.fromisoformat(value).tzinfo is not None
            except ValueError:
                return False
        return True
    if kind == "array":
        return isinstance(value, list) and all(_matches(row, schema["items"]) for row in value)
    if kind == "object":
        if not isinstance(value, dict) or not set(schema.get("required", ())).issubset(value):
            return False
        properties = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        return all(_matches(v, properties[k]) if k in properties else (
            additional is True or isinstance(additional, dict) and _matches(v, additional)
        ) for k, v in value.items())
    return True


def validate_snapshot(snapshot: dict, *, require_public_policy=False) -> bytes:
    """Enforce the same required fields/types as the browser, then invariants."""
    if not isinstance(snapshot, dict):
        raise TypeError("Invalid dashboard data")
    if snapshot.get("schema_version") != "1.0":
        raise ValueError("Invalid dashboard schema version")
    if not isinstance(snapshot.get("execution_id"), str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", snapshot["execution_id"]):
        raise ValueError("Invalid execution ID")
    data = snapshot.get("data")
    if not isinstance(data, dict):
        raise TypeError("Invalid dashboard data")
    if not REQUIRED_SECTIONS.issubset(data):
        raise ValueError("Missing dashboard sections")
    if not _matches(snapshot, CONTRACT):
        raise ValueError("Invalid dashboard contract: required fields, types, timezone or coordinates")
    if data["pipeline"]["execution_id"] != snapshot["execution_id"]:
        raise ValueError("Snapshot execution identity mismatch")
    metrics = data["overview"]["metrics"]
    counts = [metrics[k] for k in ("aircraft_observed", "airborne", "grounded", "unknown_status")]
    if any(v is None for v in counts):
        if not all(v is None for v in counts):
            raise ValueError("Aircraft status reconciliation failed")
    elif sum(counts[1:]) != counts[0]:
        raise ValueError("Aircraft status reconciliation failed")
    positions = data["radar"]["positions"]
    identifiers = [p["icao24"] for p in positions]
    if any(not v for v in identifiers) or len(set(identifiers)) != len(identifiers):
        raise ValueError("Duplicate or missing aircraft ID")
    if (counts[0] is None and positions) or (counts[0] is not None and len(positions) > counts[0]):
        raise ValueError("Invalid aircraft position coverage")
    if require_public_policy:
        metadata = data["documentation"].get("source_publication_policy", {})
        if not isinstance(metadata, dict) or set(metadata) != set(PROVIDERS) or not all(isinstance(v, dict) for v in metadata.values()):
            raise ValueError("Missing reviewed public provider policy")
        policy = PublicationPolicy({provider: {
            "status": metadata[provider].get("redistribution"),
            "evidence": metadata[provider].get("evidence"),
            "review_reference": metadata[provider].get("review_reference"),
            **({"scopes": metadata[provider].get("scopes", {})} if provider == "airlabs" else {}),
        } for provider in PROVIDERS if isinstance(metadata[provider], dict)})
        allowed = policy.permitted
        gated = {
            "positions": ("adsb" in allowed, positions),
            "trajectories": ("adsb" in allowed, data["radar"]["trajectories"]),
            "airports": ("ourairports" in allowed, data["radar"]["airports"]),
            "routes": ("routes" in policy.airlabs_scopes and "ourairports" in allowed, data["radar"]["routes"]),
            "aircraft": ("adsb" in allowed or "aircraft_enrichment" in policy.airlabs_scopes, list(data["aircraft"].values())),
        }
        for name, (eligible, rows) in gated.items():
            if not eligible and (any(rows) if name == "aircraft" else rows):
                raise ValueError("Public provider exclusion failed: " + name)
        if "adsb" not in allowed and (
            any(v is not None for v in metrics.values()) or
            any(data["traffic"].values()) or
            any(v for k, v in data["operations"].items() if k != "vertical_rate_threshold_fpm") or
            data["overview"]["network"]
        ):
            raise ValueError("Public aggregate exclusion failed")
        if "ourairports" not in allowed and data["regions"]["directory"]:
            raise ValueError("Public region exclusion failed")
        # Private table validation totals are not provider-filtered public counts.
        if data["pipeline"]["table_counts"]:
            raise ValueError("Private Gold counts cannot enter public snapshots")
        coverage = data["overview"]["coverage"]
        for name, eligible in {
            "aircraft_directory_total": "adsb" in allowed or "aircraft_enrichment" in policy.airlabs_scopes,
            "airport_catalog_total": "ourairports" in allowed,
            "route_total": "routes" in policy.airlabs_scopes,
            "resolved_route_total": "routes" in policy.airlabs_scopes and "ourairports" in allowed,
            "trajectory_point_total": "adsb" in allowed,
            "aircraft_observation_total": "adsb" in allowed,
            "monitored_regions": "ourairports" in allowed,
            **{f"published_{suffix}": gated[key][0] for suffix, key in (
                ("positions", "positions"), ("trajectory_points", "trajectories"),
                ("routes", "routes"), ("airports", "airports"), ("aircraft_directory", "aircraft"),
            )},
        }.items():
            if not eligible and coverage[name] is not None:
                raise ValueError("Public coverage exclusion failed: " + name)
        if "routes" not in policy.airlabs_scopes and any(v is not None for v in data["pipeline"]["route_resolution"].values()):
            raise ValueError("Private route metrics cannot enter public snapshots")
    payload = json.dumps(snapshot, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
    if len(payload) > MAX_SNAPSHOT_BYTES:
        raise ValueError(f"Dashboard exceeds size limit: {len(payload)} bytes")
    return payload
