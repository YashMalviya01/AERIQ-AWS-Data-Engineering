
import json
import uuid
from datetime import UTC, datetime

import boto3
import requests

# AWS configuration
AWS_PROFILE = "aeriq"
AWS_REGION = "ap-southeast-2"

session = boto3.Session(
    profile_name=AWS_PROFILE,
    region_name=AWS_REGION,
)

account_id = session.client("sts").get_caller_identity()["Account"]
s3 = session.client("s3")
BUCKET = f"aeriq-data-lake-{account_id}"

RUN_ID = str(uuid.uuid4())
STARTED_AT = datetime.now(UTC)
PARTITION_DATE = STARTED_AT.strftime("%Y-%m-%d")

ADSB_BASE = "https://api.adsb.lol"

REGIONS = {
    "LHR": (51.47, -0.45),
    "CDG": (49.01, 2.55),
    "FRA": (50.04, 8.57),
    "AMS": (52.31, 4.76),
    "JFK": (40.64, -73.78),
    "LAX": (33.94, -118.41),
    "ORD": (41.97, -87.90),
    "ATL": (33.64, -84.43),
    "DFW": (32.90, -97.04),
    "DXB": (25.25, 55.36),
    "DOH": (25.27, 51.61),
    "IST": (41.28, 28.75),
    "DEL": (28.56, 77.10),
    "BOM": (19.09, 72.87),
    "SIN": (1.36, 103.99),
    "HKG": (22.31, 113.91),
    "HND": (35.55, 139.78),
    "SYD": (-33.95, 151.18),
    "GRU": (-23.43, -46.47),
    "JNB": (-26.13, 28.24),
}

manifest = []
failures = []
aircraft_ids = set()
metered_requests = 0
rate_limited = False


def fetch(url, metered=False):
    global metered_requests, rate_limited

    if metered:
        if rate_limited or metered_requests >= 30:
            raise RuntimeError("ADSB request limit reached")

        metered_requests += 1

    response = requests.get(url, timeout=60)

    if response.status_code == 429:
        if metered:
            rate_limited = True
        raise RuntimeError("API rate limit reached")

    response.raise_for_status()
    return response


def upload(dataset, filename, payload, content_type, records):
    key = (
        f"bronze/{dataset}/"
        f"ingestion_date={PARTITION_DATE}/"
        f"run_id={RUN_ID}/{filename}"
    )

    s3.put_object(
        Bucket=BUCKET,
        Key=key,
        Body=payload,
        ContentType=content_type,
        ServerSideEncryption="AES256",
        Metadata={
            "run-id": RUN_ID,
            "dataset": dataset,
            "ingested-at": datetime.now(UTC).isoformat(),
        },
    )

    manifest.append({
        "dataset": dataset,
        "s3_key": key,
        "records": records,
        "size_bytes": len(payload),
    })

    print(
        f"SUCCESS | {dataset} | {filename} | "
        f"{records} records | {len(payload):,} bytes"
    )


def record_failure(dataset, identifier, error):
    failures.append({
        "dataset": dataset,
        "identifier": identifier,
        "error": type(error).__name__,
    })

    print(f"FAILED | {dataset} | {identifier} | {type(error).__name__}")


def ingest_positions():
    print("\n--- Aircraft positions ---")

    for region, (lat, lon) in REGIONS.items():
        if rate_limited:
            break

        try:
            response = fetch(
                f"{ADSB_BASE}/v2/point/{lat}/{lon}/250",
                metered=True,
            )

            data = response.json()
            aircraft = data["ac"]

            if not isinstance(aircraft, list):
                raise TypeError("Invalid aircraft response")

            upload(
                "aircraft_positions",
                f"{region}.json",
                response.content,
                "application/json",
                len(aircraft),
            )

            for plane in aircraft:
                icao = str(plane.get("hex", "")).lower()

                if (
                    len(icao) == 6
                    and all(c in "0123456789abcdef" for c in icao)
                    and plane.get("lat") is not None
                    and plane.get("lon") is not None
                ):
                    aircraft_ids.add(icao)

        except Exception as error:  # noqa: BLE001
            record_failure("aircraft_positions", region, error)


def ingest_trajectories():
    print("\n--- Aircraft trajectories ---")

    for icao in sorted(aircraft_ids)[:10]:
        if rate_limited:
            break

        try:
            response = fetch(
                f"{ADSB_BASE}/1/trace/full/{icao}",
                metered=True,
            )

            data = response.json()
            trace = data["trace"]

            if not isinstance(trace, list) or not trace:
                raise ValueError("Missing trajectory")

            upload(
                "aircraft_trajectories",
                f"{icao}.json",
                response.content,
                "application/json",
                len(trace),
            )

        except Exception as error:  # noqa: BLE001
            record_failure("aircraft_trajectories", icao, error)


def ingest_airports():
    import csv
    import io

    print("\n--- Airport reference data ---")

    try:
        response = fetch(
            "https://ourairports.com/data/airports.csv"
        )

        reader = csv.DictReader(
            io.StringIO(response.content.decode("utf-8-sig"))
        )

        if not {"id", "ident", "latitude_deg", "longitude_deg"}.issubset(
            reader.fieldnames or []
        ):
            raise ValueError("Invalid airport CSV schema")

        records = sum(1 for _ in reader)

        upload(
            "airports",
            "airports.csv",
            response.content,
            "text/csv",
            records,
        )

    except Exception as error:  # noqa: BLE001
        record_failure("airports", "airports.csv", error)


def ingest_network():
    print("\n--- Network statistics ---")

    try:
        response = fetch(f"{ADSB_BASE}/0/me")
        data = response.json()

        if "global" not in data:
            raise ValueError("Invalid network response")

        upload(
            "network_statistics",
            "network.json",
            response.content,
            "application/json",
            1,
        )

    except Exception as error:  # noqa: BLE001
        record_failure("network_statistics", "network", error)


def save_manifest():
    expected_objects = 32

    status = (
        "SUCCESS"
        if len(manifest) == expected_objects and not failures
        else "PARTIAL" if manifest else "FAILED"
    )

    result = {
        "run_id": RUN_ID,
        "mode": "manual_bootstrap",
        "started_at": STARTED_AT.isoformat(),
        "completed_at": datetime.now(UTC).isoformat(),
        "status": status,
        "metered_adsb_requests": metered_requests,
        "expected_objects": expected_objects,
        "total_objects": len(manifest),
        "total_source_records": sum(x["records"] for x in manifest),
        "total_bytes": sum(x["size_bytes"] for x in manifest),
        "datasets": manifest,
        "failures": failures,
        "deferred_datasets": ["flight_routes"],
    }

    key = f"manifests/ingestion_date={PARTITION_DATE}/{RUN_ID}.json"

    s3.put_object(
        Bucket=BUCKET,
        Key=key,
        Body=json.dumps(result, indent=2).encode("utf-8"),
        ContentType="application/json",
        ServerSideEncryption="AES256",
    )

    print("\n" + "=" * 60)
    print("AERIQ BRONZE INGESTION SUMMARY")
    print("=" * 60)
    print(f"Run ID:          {RUN_ID}")
    print(f"Status:          {status}")
    print(f"Objects:         {len(manifest)}/{expected_objects}")
    print(f"Source records:  {result['total_source_records']:,}")
    print(f"Data size:       {result['total_bytes'] / 1024**2:.2f} MiB")
    print(f"ADSB requests:   {metered_requests}")
    print(f"Failures:        {len(failures)}")
    print(f"Manifest:        s3://{BUCKET}/{key}")

    return status


if __name__ == "__main__":
    print("AERIQ — Initial Bronze Ingestion")
    print(f"Bucket: {BUCKET}")
    print(f"Run ID: {RUN_ID}")

    ingest_positions()
    ingest_trajectories()
    ingest_airports()
    ingest_network()

    final_status = save_manifest()

    if final_status != "SUCCESS":
        raise SystemExit(1)
