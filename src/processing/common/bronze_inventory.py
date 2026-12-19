import re
from pathlib import PurePosixPath
from uuid import NAMESPACE_URL, uuid5

import boto3

DATASETS = {
    "aircraft_positions": ".json",
    "aircraft_trajectories": ".json",
    "airports": ".csv",
    "network_statistics": ".json",
    "flight_routes": ".json",
}


DATASET_PROVIDERS = {
    "aircraft_positions": "adsb",
    "aircraft_trajectories": "adsb",
    "airports": "ourairports",
    "network_statistics": "adsb",
    "flight_routes": "airlabs",
}


REGIONS = (
    "LHR", "CDG", "FRA", "AMS",
    "JFK", "LAX", "ORD", "ATL",
    "DFW", "DXB", "DOH", "IST",
    "DEL", "BOM", "SIN", "HKG",
    "HND", "SYD", "GRU", "JNB",
)


KEY_PATTERN = re.compile(
    r"^bronze/(?P<dataset>[^/]+)/"
    r"ingestion_date=(?P<ingestion_date>\d{4}-\d{2}-\d{2})/"
    r"run_id=(?P<run_id>[^/]+)/"
    r"(?P<filename>[^/]+)$"
)


def resolve_region(
    run_id: str,
    filename: str,
    metadata: dict,
) -> str:

    source_id = metadata.get("source-id")

    if source_id in REGIONS:
        return source_id

    stem = PurePosixPath(filename).stem

    if stem in REGIONS:
        return stem

    for region in REGIONS:
        event_id = str(
            uuid5(
                NAMESPACE_URL,
                f"aeriq:{run_id}:aircraft_positions:{region}",
            )
        )

        if event_id == stem:
            return region

    raise ValueError(
        f"Unable to resolve region for {filename}"
    )


def discover_bronze(
    bucket: str,
    s3_client=None,
    *,
    include_airlabs: bool = False,
) -> list[dict]:

    s3 = s3_client or boto3.client("s3")

    paginator = s3.get_paginator(
        "list_objects_v2"
    )

    inventory = []

    for dataset, extension in DATASETS.items():

        # AirLabs remains disabled unless explicitly enabled.
        if dataset == "flight_routes" and not include_airlabs:
            continue

        pages = paginator.paginate(
            Bucket=bucket,
            Prefix=f"bronze/{dataset}/",
        )

        for page in pages:

            for item in page.get("Contents", []):

                key = item["Key"]

                if not key.endswith(extension):
                    continue

                match = KEY_PATTERN.fullmatch(key)

                if match is None:
                    raise ValueError(
                        f"Unexpected Bronze key: {key}"
                    )

                parts = match.groupdict()

                if parts["dataset"] != dataset:
                    raise ValueError(
                        f"Dataset key mismatch: {key}"
                    )

                response = s3.head_object(
                    Bucket=bucket,
                    Key=key,
                )

                metadata = response.get(
                    "Metadata",
                    {},
                )

                if metadata.get("run-id") != parts["run_id"]:
                    raise ValueError(
                        f"Run ID mismatch: {key}"
                    )

                if metadata.get("dataset") != dataset:
                    raise ValueError(
                        f"Dataset mismatch: {key}"
                    )

                ingested_at = metadata.get(
                    "ingested-at"
                )

                if not ingested_at:
                    raise ValueError(
                        f"Missing ingestion timestamp: {key}"
                    )

                # Resolve provider for both manual and
                # automated Bronze ingestion objects.
                provider = metadata.get(
                    "provider",
                    DATASET_PROVIDERS[dataset],
                )

                if provider != DATASET_PROVIDERS[dataset]:
                    raise ValueError(
                        f"Provider mismatch: {key}"
                    )

                region_id = None

                if dataset == "aircraft_positions":
                    region_id = resolve_region(
                        run_id=parts["run_id"],
                        filename=parts["filename"],
                        metadata=metadata,
                    )

                inventory.append({
                    "dataset": dataset,
                    "bucket": bucket,
                    "key": key,
                    "source_file": f"s3://{bucket}/{key}",
                    "ingestion_date": parts["ingestion_date"],
                    "run_id": parts["run_id"],
                    "event_id": metadata.get("event-id"),
                    "parent_run_id": metadata.get(
                        "parent-run-id"
                    ),
                    "provider": provider,
                    "region_id": region_id,
                    "ingested_at": ingested_at,
                    "size_bytes": response["ContentLength"],
                    "sha256": metadata.get("sha256"),
                })

    return sorted(
        inventory,
        key=lambda record: record["key"],
    )