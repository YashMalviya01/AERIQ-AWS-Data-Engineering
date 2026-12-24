"""Offline regressions: mixed provider lineage, public aggregates and contracts."""
import json
import os
import sqlite3
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.publishing.config import PublisherConfig
from src.publishing.policy import PublicationPolicy
from src.publishing.publisher import DashboardPublisher
from src.publishing.queries import build_queries
from src.publishing.validation import validate_snapshot

RUN = "a" * 32
SILVER = "b" * 32


def fixture():
    return json.loads((Path(__file__).resolve().parents[1] / "fixtures/dashboard_snapshot.json").read_text())


@pytest.mark.parametrize("decisions", [
    {"adsb": {"status": "permitted"}},
    {"adsb": {"status": "permitted", "evidence": "link", "review_reference": " "}},
    {"unknown": {"status": "permitted"}},
    {"airlabs": {"status": "accessible"}},
])
def test_unreviewed_permissions_rejected(decisions):
    with pytest.raises(ValueError):
        PublicationPolicy(decisions)


def test_policy_defaults_unconfirmed_and_does_not_infer_storage(monkeypatch):
    monkeypatch.delenv("PUBLICATION_PROVIDER_POLICY", raising=False)
    monkeypatch.setenv("AIRLABS_STORAGE_ALLOWED", "true")
    p = PublicationPolicy.from_env()
    assert not p.permitted
    assert all(v["redistribution"] == "unconfirmed" for v in p.metadata().values())
    assert p.metadata()["airlabs"]["storage_permission"] == "not_observed_by_publisher"


def database():
    """Use actual generated SQL against adversarial, test-only source rows."""
    db = sqlite3.connect(":memory:")
    db.execute("ATTACH DATABASE ':memory:' AS aeriq_dev_gold")
    db.execute("ATTACH DATABASE ':memory:' AS aeriq_dev_silver")
    # SQLite aggregate equivalent of Athena's max_by, used only for offline tests.
    class MaxBy:
        def __init__(self):
            self.result = self.at = None
        def step(self, value, at):
            if self.at is None or at > self.at:
                self.result, self.at = value, at
        def finalize(self):
            return self.result
    db.create_aggregate("max_by", 2, MaxBy)
    db.create_aggregate("count_if", 1, type("CountIf", (), {
        "__init__": lambda self: setattr(self, "count", 0),
        "step": lambda self, value: setattr(self, "count", self.count + bool(value)),
        "finalize": lambda self: self.count,
    }))
    db.create_function("is_finite", 1, lambda v: v is not None)
    for name in ("fact_aircraft_positions", "fact_aircraft_trajectories"):
        db.execute(f"CREATE TABLE aeriq_dev_gold.{name}_{RUN} (icao24, registration, aircraft_type, observed_at, provider, snapshot_at, entity_type, on_ground, altitude_ft, ground_speed_knots, position_key)")
    db.execute(f"CREATE TABLE aeriq_dev_silver.flight_routes_{SILVER} (icao24, registration, aircraft_type, observed_at, provider)")
    db.execute(f"INSERT INTO aeriq_dev_gold.fact_aircraft_positions_{RUN} VALUES ('shared','PUBLIC','A320','2026-01-01','adsb','2026-01-01','aircraft',FALSE,10000,200,'p1')")
    db.execute(f"INSERT INTO aeriq_dev_gold.fact_aircraft_positions_{RUN} VALUES ('unknown','SECRET','SECRET','2026-01-02','unknown','2026-01-01','aircraft',TRUE,0,0,'p2')")
    db.execute(f"INSERT INTO aeriq_dev_silver.flight_routes_{SILVER} VALUES ('shared','PRIVATE','PRIVATE_TYPE','2026-01-03','airlabs')")
    db.execute(f"INSERT INTO aeriq_dev_silver.flight_routes_{SILVER} VALUES ('private-only','PRIVATE','PRIVATE_TYPE','2026-01-03','airlabs')")
    for name in ("fact_aircraft_positions", "fact_aircraft_trajectories"):
        db.execute(f"ALTER TABLE aeriq_dev_gold.{name}_{RUN} ADD COLUMN region_id DEFAULT 'LHR'")
    for column, default in (("has_complete_route", "TRUE"), ("has_icao_route", "TRUE"), ("departure_icao", "'EGLL'"), ("arrival_icao", "'KJFK'"), ("departure_iata", "'LHR'"), ("arrival_iata", "'JFK'")):
        db.execute(f"ALTER TABLE aeriq_dev_silver.flight_routes_{SILVER} ADD COLUMN {column} DEFAULT {default}")
    db.execute(f"CREATE TABLE aeriq_dev_silver.airports_{SILVER} (airport_id, airport_name, airport_type, icao_code, iata_code, latitude, longitude, ingested_at, source_file, provider, is_closed, is_major_airport, municipality, country_code, continent, elevation_ft)")
    db.executemany(f"INSERT INTO aeriq_dev_silver.airports_{SILVER} VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [
        (1, "London", "large_airport", "EGLL", "LHR", 51, 0, "2026-01-01", "a", "ourairports", False, True, "London", "GB", "EU", 10),
        (2, "New York", "large_airport", "KJFK", "JFK", 40, -74, "2026-01-01", "a", "ourairports", False, True, "New York", "US", "NA", 10),
    ])
    db.create_function("CONCAT", -1, lambda *v: ''.join(str(x) for x in v))
    return db


def test_mixed_aircraft_identity_reconstructed_before_merge():
    db = database()
    q = build_queries("aeriq_dev_gold", RUN, {"adsb"}, SILVER)
    rows = db.execute(q["aircraft_directory"]).fetchall()
    assert rows == [("shared", "PUBLIC", "A320", "2026-01-01", "2026-01-01", 1, 1)]
    assert db.execute(q["aircraft_types"]).fetchall() == [("A320", 1)]
    assert db.execute(q["aircraft_type_catalog"]).fetchall() == [("A320", "aircraft")]
    assert db.execute(q["overview"]).fetchone()[:4] == (1, 1, 0, 0)
    assert db.execute(q["regional_traffic"]).fetchone()[2:5] == (1, 1, 1)
    assert db.execute(q["altitude_distribution"]).fetchall() == [("10000_19999", 1)]
    # Counts and route coverage are recomputed from eligible rows, too.
    coverage = db.execute(q["coverage"]).fetchone()
    assert coverage[:4] == (1, 0, 0, 0)
    db.close()


def test_permitted_airlabs_can_participate_without_changing_ingestion():
    db = database()
    q = build_queries("aeriq_dev_gold", RUN, {"adsb", "airlabs"}, SILVER, {"routes", "aircraft_enrichment"})
    rows = db.execute(q["aircraft_directory"]).fetchall()
    shared = next(r for r in rows if r[0] == "shared")
    assert shared[1:3] == ("PRIVATE", "PRIVATE_TYPE")
    assert shared[-2:] == (2, 2)
    assert any(r[0] == "private-only" for r in rows)
    assert "WHERE has_resolved_airports" in q["routes"]
    assert db.execute(q["routes"]).fetchall() == []
    permitted = build_queries("aeriq_dev_gold", RUN, {"adsb", "airlabs", "ourairports"}, SILVER, {"routes", "aircraft_enrichment"})
    routes = db.execute(permitted["routes"]).fetchall()
    assert len(routes) == 1
    assert routes[0][:2] == ("EGLL", "KJFK")
    assert routes[0][-2:] == (2, 2)
    assert db.execute(permitted["coverage"]).fetchone()[:4] == (2, 2, 1, 1)
    assert "provider IN ('airlabs')" in q["routes"]
    assert "provider IN ('ourairports')" in build_queries("aeriq_dev_gold", RUN, {"airlabs", "ourairports"}, SILVER, {"routes"})["routes"]


def test_no_public_queries_use_unfiltered_gold_dimensions_or_aggregates():
    q = build_queries("aeriq_dev_gold", RUN, {"adsb", "ourairports"}, SILVER)
    forbidden = ("dim_aircraft_", "dim_routes_", "fact_regional_traffic_", "fact_daily_traffic_", "fact_altitude_distribution_", "fact_speed_distribution_")
    for sql in q.values():
        assert not any("aeriq_dev_gold." + name in sql for name in forbidden)
    assert "provider IN ('adsb')" in q["coverage"]
    assert "provider IN ('ourairports')" in q["coverage"]
    assert "WHERE FALSE" in q["coverage"]  # unconfirmed routes cannot affect totals


def test_airlabs_route_permission_does_not_enrich_aircraft_dimensions():
    db = database()
    queries = build_queries("aeriq_dev_gold", RUN, {"adsb", "airlabs", "ourairports"}, SILVER, {"routes"})
    assert db.execute(queries["routes"]).fetchone()[-2:] == (2, 2)
    assert db.execute(queries["aircraft_directory"]).fetchall() == [
        ("shared", "PUBLIC", "A320", "2026-01-01", "2026-01-01", 1, 1),
    ]
    assert db.execute(queries["aircraft_types"]).fetchall() == [("A320", 1)]
    assert db.execute(queries["coverage"]).fetchone()[:4] == (1, 2, 1, 1)
    db.close()


def test_airlabs_enrichment_permission_does_not_publish_routes():
    db = database()
    queries = build_queries("aeriq_dev_gold", RUN, {"airlabs", "ourairports"}, SILVER, {"aircraft_enrichment"})
    assert len(db.execute(queries["aircraft_directory"]).fetchall()) == 2
    assert db.execute(queries["routes"]).fetchall() == []
    assert db.execute(queries["coverage"]).fetchone()[:4] == (2, 2, 0, 0)
    db.close()


def test_owner_confirmation_requires_explicit_output_scopes_and_never_grants_storage():
    decision = {"status": "permitted", "evidence": "Test-only owner attestation", "review_reference": "Test-only review"}
    assert not PublicationPolicy({"airlabs": decision}).airlabs_scopes
    policy = PublicationPolicy({"airlabs": {**decision, "scopes": {"routes": "permitted", "aircraft_enrichment": "unconfirmed"}}})
    assert policy.airlabs_scopes == {"routes"}
    assert policy.metadata()["airlabs"]["storage_permission"] == "not_observed_by_publisher"
    for scopes in ({"storage": "permitted"}, {"routes": True}, []):
        with pytest.raises(ValueError):
            PublicationPolicy({"airlabs": {**decision, "scopes": scopes}})


@pytest.mark.parametrize("dataset", ["aircraft", "routes"])
def test_public_validator_rejects_unscoped_route_or_aircraft_outputs(dataset):
    snapshot = build_snapshot_without_permissions()
    policy = PublicationPolicy({"airlabs": {"status": "permitted", "evidence": "Test", "review_reference": "Test"}})
    snapshot["data"]["documentation"]["source_publication_policy"] = policy.metadata()
    if dataset == "aircraft":
        snapshot["data"]["aircraft"]["directory"] = [{
            "icao24": "shared", "registration": "PRIVATE", "aircraft_type": "PRIVATE",
            "first_observed_at": "2026-01-01T00:00:00Z", "last_observed_at": "2026-01-01T00:00:00Z",
            "source_observations": 1, "provider_count": 1,
        }]
    else:
        snapshot["data"]["radar"]["routes"] = [{
            "departure_code": "EGLL", "arrival_code": "KJFK", "code_system": "ICAO",
            "departure_airport_name": "London", "arrival_airport_name": "New York",
            "departure_latitude": 51, "departure_longitude": 0,
            "arrival_latitude": 40, "arrival_longitude": -74,
            "sampled_flight_observations": 2, "unique_aircraft": 2,
        }]
    validate_snapshot(snapshot)
    with pytest.raises(ValueError, match="Public provider exclusion failed: " + dataset):
        validate_snapshot(snapshot, require_public_policy=True)
    decisions = {"airlabs": {"status": "permitted", "evidence": "Test", "review_reference": "Test",
                            "scopes": {"routes" if dataset == "routes" else "aircraft_enrichment": "permitted"}}}
    if dataset == "routes":
        decisions["ourairports"] = {"status": "permitted", "evidence": "Test", "review_reference": "Test"}
    snapshot["data"]["documentation"]["source_publication_policy"] = PublicationPolicy(decisions).metadata()
    validate_snapshot(snapshot, require_public_policy=True)


@pytest.mark.parametrize("path,value", [
    (("data", "radar", "positions", 0, "on_ground"), "false"),
    (("data", "radar", "positions", 0, "latitude"), True),
    (("data", "radar", "positions", 0, "observed_at"), "2026-01-01"),
    (("data", "pipeline", "execution_id"), "different"),
    (("gold_processing_run_id",), "invalid"),
    (("data", "traffic", "daily"), [{}]),
    (("data", "overview", "coverage", "route_total"), -1),
    (("data", "overview", "metrics", "aircraft_observed"), False),
])
def test_shared_contract_rejects_malformed_payloads(path, value):
    data = fixture()
    target = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValueError):
        validate_snapshot(data)


def test_public_contract_rejects_missing_policy_private_counts_and_route_leaks():
    for mutate in (
        lambda s: s["data"]["documentation"].pop("source_publication_policy"),
        lambda s: s["data"]["pipeline"]["table_counts"].update(dim_aircraft=123),
        lambda s: s["data"]["pipeline"]["route_resolution"].update(route_total=123),
        lambda s: s["data"]["overview"]["coverage"].update(route_total=123),
    ):
        data = fixture()
        mutate(data)
        with pytest.raises(ValueError):
            validate_snapshot(data, require_public_policy=True)


def test_shared_public_fixture_is_valid():
    assert json.loads(validate_snapshot(fixture(), require_public_policy=True)) == fixture()


def build_snapshot_without_permissions():
    snapshot = fixture()
    results = {
        "overview": [{key: 0 if isinstance(v, (int, float)) else None for key, v in snapshot["data"]["overview"]["metrics"].items()}],
        "coverage": [{key: 0 for key in snapshot["data"]["overview"]["coverage"]}],
    }
    publisher = DashboardPublisher(PublisherConfig("dev", "test", "data", "dashboard"), executor=MagicMock(), s3_client=MagicMock())
    queries = build_queries("aeriq_dev_gold", RUN)
    publisher.executor.query.side_effect = [{"rows": results.get(name, []), "bytes_scanned": 0} for name in queries]
    validation = {"status": "SUCCESS", "publication_status": "SUCCESS", "checks_failed": 0, "checks_passed": 112, "tables_validated": 15, "published_views": list(range(15)), "processing_run_id": RUN, "silver_processing_run_id": SILVER, "route_resolution": {"private_total": 500}}
    metrics = {"status": "SUCCESS", "tables_created": 15, "processing_run_id": RUN, "silver_processing_run_id": SILVER, "tables": {"dim_aircraft": {"records": 500}}}
    manager = MagicMock()
    manager.read.side_effect = [validation, metrics, {"execution_id": "safe", "started_at": "2026-01-01T00:00:00Z"}]
    with patch("src.publishing.publisher.ManifestManager", return_value=manager), patch.dict(os.environ, {"PUBLICATION_PROVIDER_POLICY": "{}"}):
        result = publisher.build_snapshot("safe")
    validate_snapshot(result, require_public_policy=True)
    return result


def test_build_snapshot_with_no_permissions_marks_counts_unavailable():
    result = build_snapshot_without_permissions()
    assert all(v is None for v in result["data"]["overview"]["metrics"].values())
    assert all(v is None for v in result["data"]["overview"]["coverage"].values())
    assert result["data"]["pipeline"]["table_counts"] == {}
    assert result["data"]["pipeline"]["route_resolution"] == {"route_total": None, "resolved_route_total": None}
    assert "500" not in json.dumps(result)
