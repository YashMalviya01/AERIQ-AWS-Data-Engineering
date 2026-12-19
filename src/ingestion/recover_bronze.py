

import json
import os
import time
import uuid
from datetime import UTC, datetime

import boto3
import requests
from dotenv import load_dotenv

load_dotenv()

AWS_PROFILE = "aeriq"
AWS_REGION = "ap-southeast-2"

ORIGINAL_RUN_ID = "2930e40b-52a1-49d5-9705-f9402115fabc"
ORIGINAL_DATE = "2026-12-18"

RUN_ID = str(uuid.uuid4())
STARTED_AT = datetime.now(UTC)
PARTITION_DATE = STARTED_AT.strftime("%Y-%m-%d")

ADSB_BASE = "https://api.adsb.lol"
AIRLABS_API_KEY = os.getenv("AIRLABS_API_KEY")

AIRLABS_STORAGE_ALLOWED = (
    os.getenv("AIRLABS_STORAGE_ALLOWED", "false").lower()
    == "true"
)

REQUEST_INTERVAL = 5

REGIONS = {
    "HND": (35.55, 139.78),
    "SYD": (-33.95, 151.18),
    "GRU": (-23.43, -46.47),
    "JNB": (-26.13, 28.24),
}

session = boto3.Session(
    profile_name=AWS_PROFILE,
    region_name=AWS_REGION,
)

account_id = session.client("sts").get_caller_identity()["Account"]
s3 = session.client("s3")
BUCKET = f"aeriq-data-lake-{account_id}"

manifest = []
failures = []
aircraft_ids = set()

adsb_requests = 0
airlabs_requests = 0
rate_limited = False


def fetch_adsb(endpoint):
    global adsb_requests, rate_limited

    if rate_limited:
        raise RuntimeError("ADSB rate limited")

    if adsb_requests >= 14:
        raise RuntimeError("Recovery request limit reached")

    if adsb_requests > 0:
        time.sleep(REQUEST_INTERVAL)

    adsb_requests += 1

    response = requests.get(
        f"{ADSB_BASE}{endpoint}",
        timeout=60,
    )

    if response.status_code == 429:
        rate_limited = True

        print(
            "ADSB HTTP 429 | Retry-After:",
            response.headers.get("Retry-After", "Not supplied"),
        )

        raise RuntimeError("ADSB rate limited")

    response.raise_for_status()
    return response


def upload(dataset, filename, payload, records):
    key = (
        f"bronze/{dataset}/"
        f"ingestion_date={PARTITION_DATE}/"
        f"run_id={RUN_ID}/{filename}"
    )

    s3.put_object(
        Bucket=BUCKET,
        Key=key,
        Body=payload,
        ContentType="application/json",
        ServerSideEncryption="AES256",
        Metadata={
            "run-id": RUN_ID,
            "parent-run-id": ORIGINAL_RUN_ID,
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
        f"{records:,} records | {len(payload):,} bytes"
    )


def record_failure(dataset, identifier, error):
    failures.append({
        "dataset": dataset,
        "identifier": identifier,
        "error": type(error).__name__,
    })

    print(
        f"FAILED | {dataset} | {identifier} | "
        f"{type(error).__name__}"
    )


def collect_aircraft(data):
    for plane in data.get("ac", []):
        icao = str(plane.get("hex", "")).lower()

        if (
            len(icao) == 6
            and all(c in "0123456789abcdef" for c in icao)
            and plane.get("lat") is not None
            and plane.get("lon") is not None
        ):
            aircraft_ids.add(icao)


def load_existing_aircraft():
    print("\n--- Loading existing aircraft from S3 ---")

    prefix = (
        "bronze/aircraft_positions/"
        f"ingestion_date={ORIGINAL_DATE}/"
        f"run_id={ORIGINAL_RUN_ID}/"
    )

    paginator = s3.get_paginator("list_objects_v2")

    files_read = 0

    for page in paginator.paginate(
        Bucket=BUCKET,
        Prefix=prefix,
    ):
        for obj in page.get("Contents", []):
            if not obj["Key"].endswith(".json"):
                continue

            response = s3.get_object(
                Bucket=BUCKET,
                Key=obj["Key"],
            )

            data = json.loads(response["Body"].read())
            collect_aircraft(data)
            files_read += 1

    print(f"Existing files read: {files_read}")
    print(f"Unique eligible aircraft: {len(aircraft_ids):,}")


def recover_positions():
    print("\n--- Recovering missing regional positions ---")

    for region, (lat, lon) in REGIONS.items():
        if rate_limited:
            break

        try:
            response = fetch_adsb(
                f"/v2/point/{lat}/{lon}/250"
            )

            data = response.json()
            aircraft = data["ac"]

            if not isinstance(aircraft, list):
                raise TypeError("Invalid aircraft response")

            upload(
                "aircraft_positions",
                f"{region}.json",
                response.content,
                len(aircraft),
            )

            collect_aircraft(data)

        except Exception as error:  # noqa: BLE001
            record_failure(
                "aircraft_positions",
                region,
                error,
            )


def recover_trajectories():
    print("\n--- Recovering aircraft trajectories ---")

    for icao in sorted(aircraft_ids)[:10]:
        if rate_limited:
            break

        try:
            response = fetch_adsb(
                f"/1/trace/full/{icao}"
            )

            data = response.json()
            trace = data["trace"]

            if not isinstance(trace, list) or not trace:
                raise ValueError("Missing trajectory")

            upload(
                "aircraft_trajectories",
                f"{icao}.json",
                response.content,
                len(trace),
            )

        except Exception as error:  # noqa: BLE001
            record_failure(
                "aircraft_trajectories",
                icao,
                error,
            )


def ingest_flight_routes():
    global airlabs_requests

    print("\n--- AirLabs flight routes ---")

    if not AIRLABS_STORAGE_ALLOWED:
        print("SKIPPED | AirLabs storage permission not confirmed")
        return

    try:
        if not AIRLABS_API_KEY:
            raise ValueError("Missing AirLabs API key")

        airlabs_requests += 1

        response = requests.get(
            "https://airlabs.co/api/v9/flights",
            params={
                "api_key": AIRLABS_API_KEY,
                "_fields": (
                    "hex,reg_number,flight_icao,flight_iata,"
                    "dep_icao,dep_iata,arr_icao,arr_iata,"
                    "airline_icao,aircraft_icao,"
                    "lat,lng,updated,status"
                ),
            },
            timeout=90,
        )

        response.raise_for_status()
        data = response.json()

        if data.get("error"):
            raise RuntimeError("AirLabs API error")

        flights = data.get("response")

        if not isinstance(flights, list) or not flights:
            raise ValueError("Invalid AirLabs response")

        # Exclude request metadata containing credentials.
        payload = json.dumps(
            {"response": flights},
            ensure_ascii=False,
        ).encode("utf-8")

        upload(
            "flight_routes",
            "flights.json",
            payload,
            len(flights),
        )

    except Exception as error:  # noqa: BLE001
        record_failure("flight_routes", "flights", error)


def save_manifest():
    expected_objects = 15

    status = (
        "SUCCESS"
        if len(manifest) == expected_objects and not failures
        else "PARTIAL" if manifest else "FAILED"
    )

    result = {
        "run_id": RUN_ID,
        "parent_run_id": ORIGINAL_RUN_ID,
        "mode": "manual_recovery",
        "started_at": STARTED_AT.isoformat(),
        "completed_at": datetime.now(UTC).isoformat(),
        "status": status,
        "adsb_requests": adsb_requests,
        "airlabs_requests": airlabs_requests,
        "adsb_rate_limited": rate_limited,
        "expected_objects": expected_objects,
        "total_objects": len(manifest),
        "total_source_records": sum(
            item["records"] for item in manifest
        ),
        "total_bytes": sum(
            item["size_bytes"] for item in manifest
        ),
        "datasets": manifest,
        "failures": failures,
        "deferred_datasets": (
            [] if AIRLABS_STORAGE_ALLOWED
            else ["flight_routes"]
        ),
    }

    key = (
        f"manifests/ingestion_date={PARTITION_DATE}/"
        f"{RUN_ID}.json"
    )

    s3.put_object(
        Bucket=BUCKET,
        Key=key,
        Body=json.dumps(result, indent=2).encode("utf-8"),
        ContentType="application/json",
        ServerSideEncryption="AES256",
    )

    print("\n" + "=" * 60)
    print("AERIQ BRONZE RECOVERY SUMMARY")
    print("=" * 60)
    print(f"Run ID:          {RUN_ID}")
    print(f"Status:          {status}")
    print(f"New objects:     {len(manifest)}/{expected_objects}")
    print(f"New records:     {result['total_source_records']:,}")
    print(f"New data size:   {result['total_bytes'] / 1024**2:.2f} MiB")
    print(f"ADSB requests:   {adsb_requests}")
    print(f"AirLabs requests:{airlabs_requests}")
    print(f"Rate limited:    {rate_limited}")
    print(f"Failures:        {len(failures)}")
    print(f"Manifest:        s3://{BUCKET}/{key}")

    return status


if __name__ == "__main__":
    print("AERIQ — Bronze Recovery")
    print(f"Original run: {ORIGINAL_RUN_ID}")
    print(f"Recovery run: {RUN_ID}")

    load_existing_aircraft()
    recover_positions()
    recover_trajectories()
    ingest_flight_routes()

    if save_manifest() != "SUCCESS":
        raise SystemExit(1)
