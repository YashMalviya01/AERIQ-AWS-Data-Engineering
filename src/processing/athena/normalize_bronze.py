import argparse
import json
import logging
from collections import defaultdict

import boto3

from src.processing.common.bronze_inventory import (
    discover_bronze,
)

logger = logging.getLogger(__name__)


def stringify(value):
    if value is None:
        return None

    if isinstance(value, (dict, list)):
        return json.dumps(
            value,
            separators=(",", ":"),
        )

    return str(value)


def get_value(point, index):
    return point[index] if index < len(point) else None


def normalize_records(dataset, payload):

    if dataset == "aircraft_positions":

        for aircraft in payload["ac"]:

            yield {
                **{
                    key: stringify(value)
                    for key, value in aircraft.items()
                },
                "snapshot_epoch": stringify(payload["now"]),
            }

    elif dataset == "aircraft_trajectories":

        for point in payload["trace"]:

            if not isinstance(point, list):
                point = []

            yield {
                "icao24": stringify(payload.get("icao")),
                "registration": stringify(payload.get("r")),
                "aircraft_type": stringify(payload.get("t")),
                "aircraft_description": stringify(
                    payload.get("desc")
                ),
                "base_timestamp": stringify(
                    payload.get("timestamp")
                ),
                "offset_seconds": stringify(get_value(point, 0)),
                "latitude": stringify(get_value(point, 1)),
                "longitude": stringify(get_value(point, 2)),
                "altitude_raw": stringify(get_value(point, 3)),
                "ground_speed_knots": stringify(
                    get_value(point, 4)
                ),
                "track_degrees": stringify(get_value(point, 5)),
                "trace_flags": stringify(get_value(point, 6)),
                "vertical_rate_fpm": stringify(
                    get_value(point, 7)
                ),
                "trace_metadata": stringify(get_value(point, 8)),
                "source_type": stringify(get_value(point, 9)),
                "geometric_altitude_ft": stringify(
                    get_value(point, 10)
                ),
                "geometric_vertical_rate_fpm": stringify(
                    get_value(point, 11)
                ),
                "indicated_airspeed_knots": stringify(
                    get_value(point, 12)
                ),
                "roll_degrees": stringify(get_value(point, 13)),
            }

    elif dataset == "flight_routes":

        for flight in payload["response"]:

            yield {
                key: stringify(value)
                for key, value in flight.items()
            }

    elif dataset == "network_statistics":

        statistics = payload["global"]

        yield {
            "aircraft_count": stringify(
                statistics.get("aircraft")
            ),
            "beast_count": stringify(
                statistics.get("beast")
            ),
            "mlat_count": stringify(
                statistics.get("mlat")
            ),
        }

    else:
        raise ValueError(f"Unsupported dataset: {dataset}")


def normalize_object(s3, bucket, item):

    dataset = item["dataset"]

    response = s3.get_object(
        Bucket=bucket,
        Key=item["key"],
    )

    payload = json.loads(
        response["Body"].read()
    )

    lineage = {
        "source_file": item["source_file"],
        "ingestion_date": item["ingestion_date"],
        "run_id": item["run_id"],
        "event_id": item.get("event_id"),
        "parent_run_id": item.get("parent_run_id"),
        "provider": item["provider"],
        "region_id": item.get("region_id"),
        "ingested_at": item["ingested_at"],
        "sha256": item.get("sha256"),
    }

    records = [
        {
            **record,
            **lineage,
        }
        for record in normalize_records(
            dataset,
            payload,
        )
    ]

    body = "\n".join(
        json.dumps(
            record,
            separators=(",", ":"),
            allow_nan=False,
        )
        for record in records
    )

    if records:
        body += "\n"

    relative_key = item["key"].removeprefix("bronze/")

    output_key = (
        "bronze-normalized/"
        + relative_key.removesuffix(".json")
        + ".jsonl"
    )

    s3.put_object(
        Bucket=bucket,
        Key=output_key,
        Body=body.encode("utf-8"),
        ContentType="application/x-ndjson",
        ServerSideEncryption="AES256",
    )

    logger.info(
        "Normalized %s: %s records",
        item["key"],
        len(records),
    )

    return len(records)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--DATA_BUCKET", required=True)
    parser.add_argument("--PROFILE", default=None)
    parser.add_argument("--REGION", default="ap-southeast-2")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    session = boto3.Session(
        profile_name=args.PROFILE,
        region_name=args.REGION,
    )

    s3 = session.client("s3")

    inventory = discover_bronze(
        args.DATA_BUCKET,
        s3_client=s3,
        include_airlabs=True,
    )

    metrics = defaultdict(
        lambda: {
            "source_objects": 0,
            "records": 0,
        }
    )

    for item in inventory:

        dataset = item["dataset"]

        if dataset == "airports":
            continue

        count = normalize_object(
            s3,
            args.DATA_BUCKET,
            item,
        )

        metrics[dataset]["source_objects"] += 1
        metrics[dataset]["records"] += count

    summary = {
        "status": "SUCCESS",
        "airlabs_enabled": True,
        "datasets_normalized": len(metrics),
        "total_source_objects": sum(
            item["source_objects"]
            for item in metrics.values()
        ),
        "total_records": sum(
            item["records"]
            for item in metrics.values()
        ),
        "datasets": dict(metrics),
    }

    print(json.dumps(summary, indent=4))


if __name__ == "__main__":
    main()