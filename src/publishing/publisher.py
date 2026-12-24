"""Generate and publish validated dashboard snapshots."""

import logging
import math
import os
import re
from datetime import UTC, datetime

import boto3
from botocore.exceptions import ClientError

from src.processing.athena.query_executor import AthenaQueryExecutor
from src.processing.runtime.deadline import (
    ensure_time_available,
    get_execution_deadline,
)
from src.processing.runtime.manifest import ManifestManager
from src.publishing.config import LATEST_KEY, SCHEMA_VERSION, PublisherConfig
from src.publishing.policy import PublicationPolicy
from src.publishing.queries import build_queries
from src.publishing.validation import validate_snapshot

logger = logging.getLogger(__name__)

BOOLEAN_FIELDS = frozenset({
    "on_ground",
    "is_monitored",
})

INTEGER_FIELDS = frozenset({
    "airport_id",
    "aircraft_observed",
    "airborne",
    "grounded",
    "unknown_status",
    "aircraft_count",
    "unique_aircraft",
    "unique_aircraft_observed",
    "sampled_flight_observations",
    "source_observations",
    "provider_count",
    "total_observations",
    "aircraft_observations",
    "airborne_observations",
    "ground_aircraft_observations",
    "ground_vehicle_observations",
    "ground_obstacle_observations",
    "unknown_entity_observations",
    "observation_count",
    "snapshots_collected",
    "beast_count",
    "mlat_count",
    "aircraft_directory_total",
    "airport_catalog_total",
    "route_total",
    "resolved_route_total",
    "trajectory_point_total",
    "aircraft_observation_total",
    "monitored_regions",
})

FLOAT_FIELDS = frozenset({
    "latitude",
    "longitude",
    "center_latitude",
    "center_longitude",
    "departure_latitude",
    "departure_longitude",
    "arrival_latitude",
    "arrival_longitude",
    "altitude_ft",
    "elevation_ft",
    "ground_speed_knots",
    "track_degrees",
    "vertical_rate_fpm",
    "avg_airborne_altitude_ft",
    "avg_ground_speed_knots",
    "avg_wind_speed_knots",
    "avg_outside_air_temperature",
    "avg_total_air_temperature",
})

TIMESTAMP_FIELDS = frozenset({
    "observed_at",
    "earliest_observation",
    "latest_observation",
    "snapshot_at",
    "first_observed_at",
    "last_observed_at",
    "traffic_hour",
})


def normalize_row(row: dict) -> dict:
    """Convert Athena values into JSON-compatible types."""

    normalized = {}

    for key, value in row.items():
        if value is None:
            normalized[key] = None

        elif key in BOOLEAN_FIELDS:
            text = str(value).lower()

            if text not in {"true", "false"}:
                raise ValueError(f"Invalid boolean: {key}")

            normalized[key] = text == "true"

        elif key in INTEGER_FIELDS:
            normalized[key] = int(value)

        elif key in FLOAT_FIELDS:
            number = float(value)

            normalized[key] = (
                round(number, 5)
                if math.isfinite(number)
                else None
            )

        elif key in TIMESTAMP_FIELDS:
            text = str(value).strip()
            if not text:
                normalized[key] = None
                continue

            try:
                timestamp = datetime.fromisoformat(
                    text.replace(" ", "T")
                )
            except ValueError:
                normalized[key] = None
                continue

            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=UTC)

            normalized[key] = timestamp.isoformat()

        else:
            normalized[key] = value

    return normalized


class DashboardPublisher:
    """Publish dashboard data from a validated Gold execution."""

    def __init__(
        self,
        config: PublisherConfig,
        executor=None,
        s3_client=None,
    ):
        self.config = config

        self.s3 = (
            s3_client
            if s3_client is not None
            else boto3.client(
                "s3",
                region_name=config.region,
            )
        )

        self.executor = (
            executor
            if executor is not None
            else AthenaQueryExecutor(
                bucket=config.data_bucket,
                region=config.region,
                environment=config.environment,
                timeout=60,
            )
        )

    def build_snapshot(self, execution_id: str) -> dict:
        manager = ManifestManager(
            bucket=self.config.data_bucket,
            execution_id=execution_id,
            s3_client=self.s3,
        )

        validation = manager.read(
            "athena_gold_validation.json"
        )

        metrics = manager.read(
            "athena_gold_metrics.json"
        )

        execution = manager.read("execution.json")

        run_id = validation["processing_run_id"]

        if (
            validation.get("status") != "SUCCESS"
            or validation.get("checks_failed") != 0
            or validation.get("publication_status") != "SUCCESS"
            or validation.get("tables_validated") != 15
            or validation.get("checks_passed", 0) <= 0
            or len(validation.get("published_views", [])) != 15
            or metrics.get("status") != "SUCCESS"
            or metrics.get("tables_created") != 15
            or metrics.get("processing_run_id") != run_id
            or execution.get("execution_id") != execution_id
        ):
            raise ValueError("Gold publication gate failed")

        if not re.fullmatch(r"[0-9a-f]{32}", run_id):
            raise ValueError("Invalid Gold processing run ID")

        policy = PublicationPolicy.from_env()
        silver_run_id = metrics.get("silver_processing_run_id")
        if validation.get("silver_processing_run_id") != silver_run_id or not isinstance(silver_run_id, str) or not re.fullmatch(r"[0-9a-f]{32}", silver_run_id):
            raise ValueError("Gold/Silver provenance gate failed")
        queries = build_queries(self.config.database, run_id, policy.permitted, silver_run_id, policy.airlabs_scopes)

        results = {}
        total_bytes_scanned = 0

        for name, sql in queries.items():
            result = self.executor.query(
                sql,
                database=self.config.database,
            )

            results[name] = [
                normalize_row(row)
                for row in result["rows"]
            ]

            total_bytes_scanned += result["bytes_scanned"]

            logger.info(
                "Dashboard query %s: %s rows",
                name,
                len(results[name]),
            )

        coverage = results["coverage"][0]

        coverage.update({
            "published_positions": len(
                results["aircraft_positions"]
            ),
            "published_trajectory_points": len(
                results["trajectories"]
            ),
            "published_routes": len(results["routes"]),
            "published_airports": len(results["airports"]),
            "published_aircraft_directory": len(
                results["aircraft_directory"]
            ),
        })

        available = {
            "positions": "adsb" in policy.permitted,
            "trajectories": "adsb" in policy.permitted,
            "aircraft": "adsb" in policy.permitted or "aircraft_enrichment" in policy.airlabs_scopes,
            "airports": "ourairports" in policy.permitted,
            "routes": "routes" in policy.airlabs_scopes and "ourairports" in policy.permitted,
        }
        # SQL COUNT(empty restricted input) is not evidence of zero activity.
        if not available["positions"]:
            results["overview"][0] = {key: None for key in results["overview"][0]}
        for key, eligible in {
            "aircraft_directory_total": available["aircraft"],
            "airport_catalog_total": available["airports"],
            "route_total": "routes" in policy.airlabs_scopes,
            "resolved_route_total": available["routes"],
            "trajectory_point_total": available["trajectories"],
            "aircraft_observation_total": available["positions"],
            "monitored_regions": available["airports"],
            **{f"published_{key}": available[source] for key, source in (
                ("positions", "positions"), ("trajectory_points", "trajectories"),
                ("routes", "routes"), ("airports", "airports"), ("aircraft_directory", "aircraft"),
            )},
        }.items():
            if not eligible:
                coverage[key] = None

        return {
            "schema_version": SCHEMA_VERSION,
            "execution_id": execution_id,
            "gold_processing_run_id": run_id,
            "generated_at": datetime.now(UTC).isoformat(),
            "measurement_scope": "sampled_regional_traffic",
            "data": {
                "overview": {
                    "metrics": results["overview"][0],
                    "coverage": coverage,
                    "network": results["network_statistics"],
                },
                "radar": {
                    "positions": results["aircraft_positions"],
                    "trajectories": results["trajectories"],
                    "routes": results["routes"],
                    "airports": results["airports"],
                    "position_scope": "latest_observed",
                    "trajectory_scope": "historical_sample",
                    "route_scope": "airport_connections",
                },
                "aircraft": {
                    "directory": results["aircraft_directory"],
                    "types": results["aircraft_types"],
                    "type_catalog": results[
                        "aircraft_type_catalog"
                    ],
                },
                "traffic": {
                    "regional": results["regional_traffic"],
                    "daily": results["daily_traffic"],
                    "hourly": results["hourly_traffic"],
                },
                "regions": {
                    "directory": results["regions"],
                },
                "operations": {
                    "altitude_distribution": results[
                        "altitude_distribution"
                    ],
                    "speed_distribution": results[
                        "speed_distribution"
                    ],
                    "atmospheric_conditions": results[
                        "atmospheric_conditions"
                    ],
                    "vertical_movement": results[
                        "vertical_movement"
                    ],
                    "vertical_rate_threshold_fpm": 300,
                },
                "pipeline": {
                    "execution_id": execution_id,
                    "status_at_publication": execution.get(
                        "status"
                    ),
                    "stage_at_publication": execution.get(
                        "stage"
                    ),
                    "started_at": execution.get("started_at"),
                    "gold_status": validation["status"],
                    "checks_passed": validation["checks_passed"],
                    "checks_failed": validation["checks_failed"],
                    "tables_validated": validation[
                        "tables_validated"
                    ],
                    # Private Gold counts combine providers and cannot be public totals.
                    "table_counts": {},
                    "route_resolution": {
                        "route_total": coverage["route_total"],
                        "resolved_route_total": coverage["resolved_route_total"],
                    },
                    "publisher_queries": len(queries),
                    "publisher_bytes_scanned": total_bytes_scanned,
                },
                "documentation": {
                    "project": "AERIQ",
                    "processing_engine": "Athena Engine 3",
                    "architecture": "medallion",
                    "dimensions": 7,
                    "facts": 8,
                    "attribution": {
                        "adsb_lol": "https://www.adsb.lol/docs/privacy-license",
                        "adsb_lol_license": "ODbL 1.0",
                        "ourairports": "https://ourairports.com/data/",
                        "ourairports_license": "Public Domain",
                    },
                    "source_publication_policy": policy.metadata(),
                    "availability": {
                        key: "available" if eligible else "unavailable_public_permission_unconfirmed_or_prohibited"
                        for key, eligible in available.items()
                    },
                    "public_scope": "Recomputed from permitted provider inputs only; private Gold table counts withheld.",
                },
            },
        }

    def latest_write_condition(self, snapshot: dict) -> dict:
        started_at = datetime.fromisoformat(
            snapshot["data"]["pipeline"]["started_at"]
        )

        if started_at.tzinfo is None:
            raise ValueError("Invalid pipeline start timestamp")

        try:
            current = self.s3.head_object(
                Bucket=self.config.dashboard_bucket,
                Key=LATEST_KEY,
            )
        except ClientError as exc:
            code = exc.response["Error"]["Code"]

            if code not in {"404", "NoSuchKey", "NotFound"}:
                raise

            return {"IfNoneMatch": "*"}

        previous = current.get("Metadata", {}).get(
            "execution-started-at"
        )

        if not previous:
            raise ValueError("Latest snapshot timestamp missing")

        if started_at < datetime.fromisoformat(previous):
            raise ValueError("Stale dashboard publication rejected")

        return {"IfMatch": current["ETag"]}

    def publish(self, execution_id: str) -> dict:
        if os.getenv("PUBLICATION_ENABLED") != "true":
            raise PermissionError("Public publication is disabled")

        snapshot = self.build_snapshot(execution_id)

        if snapshot.get("execution_id") != execution_id:
            raise ValueError("Snapshot execution identity mismatch")
        payload = validate_snapshot(snapshot, require_public_policy=True)
        condition = self.latest_write_condition(snapshot)

        archive_key = (
            f"snapshots/history/execution_id={execution_id}/"
            "dashboard.json"
        )

        options = {
            "Bucket": self.config.dashboard_bucket,
            "Body": payload,
            "ContentType": "application/json",
            "CacheControl": "no-store",
            "ServerSideEncryption": "AES256",
            "Metadata": {
                "execution-id": execution_id,
                "schema-version": SCHEMA_VERSION,
                "execution-started-at": snapshot["data"]["pipeline"][
                    "started_at"
                ],
            },
        }

        deadline = get_execution_deadline()

        if deadline is not None:
            ensure_time_available(deadline)

        # Preserve an execution-specific snapshot first.
        self.s3.put_object(
            Key=archive_key,
            **options,
        )

        if deadline is not None:
            ensure_time_available(deadline)

        # Replace latest only after successful validation.
        self.s3.put_object(
            Key=LATEST_KEY,
            **options,
            **condition,
        )

        logger.info(
            "Dashboard published: %s bytes",
            len(payload),
        )

        return {
            "status": "SUCCESS",
            "execution_id": execution_id,
            "schema_version": SCHEMA_VERSION,
            "snapshot_bytes": len(payload),
            "archive_key": archive_key,
            "latest_key": LATEST_KEY,
            "queries_executed": snapshot["data"]["pipeline"][
                "publisher_queries"
            ],
            "bytes_scanned": snapshot["data"]["pipeline"][
                "publisher_bytes_scanned"
            ],
        }
