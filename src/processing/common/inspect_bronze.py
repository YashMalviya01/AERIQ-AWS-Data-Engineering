import csv
import io
import json

import boto3

BUCKET = "aeriq-data-lake-562732751818"

session = boto3.Session(
    profile_name="aeriq",
    region_name="ap-southeast-2",
)

s3 = session.client("s3")

SAMPLES = {
    "manual_positions": (
        "bronze/aircraft_positions/"
        "ingestion_date=2026-12-18/"
        "run_id=2930e40b-52a1-49d5-9705-f9402115fabc/"
        "LHR.json"
    ),
    "automated_positions": (
        "bronze/aircraft_positions/"
        "ingestion_date=2026-12-19/"
        "run_id=05e2111f-17a2-4c6e-aec9-41a6adc6d27b/"
        "281602da-d85d-5e73-8ed7-4b175a44f1d0.json"
    ),
    "aircraft_trajectories": (
        "bronze/aircraft_trajectories/"
        "ingestion_date=2026-12-18/"
        "run_id=b469d7db-2082-47a8-8727-d0e867f8eef6/"
        "006042.json"
    ),
    "airports": (
        "bronze/airports/"
        "ingestion_date=2026-12-18/"
        "run_id=2930e40b-52a1-49d5-9705-f9402115fabc/"
        "airports.csv"
    ),
    "network_statistics": (
        "bronze/network_statistics/"
        "ingestion_date=2026-12-18/"
        "run_id=2930e40b-52a1-49d5-9705-f9402115fabc/"
        "network.json"
    ),
}


def inspect_dataset(name: str, key: str) -> None:
    response = s3.get_object(
        Bucket=BUCKET,
        Key=key,
    )

    body = response["Body"]

    try:
        raw = body.read()
    finally:
        body.close()

    print("\n" + "=" * 70)
    print(f"DATASET: {name}")
    print("=" * 70)

    print(f"Size: {len(raw):,} bytes")
    print(f"Last modified: {response['LastModified']}")
    print("S3 metadata:")
    print(json.dumps(response.get("Metadata", {}), indent=2))

    if key.endswith(".csv"):
        reader = csv.DictReader(
            io.StringIO(raw.decode("utf-8-sig"))
        )

        first_row = next(reader, None)

        print("CSV columns:", reader.fieldnames)
        print("First row:")
        print(json.dumps(first_row, indent=2))
        print("Total records:", 1 + sum(1 for _ in reader)
              if first_row is not None else 0)

        return

    data = json.loads(raw)

    print("Root keys:", list(data.keys()))

    if "ac" in data:
        aircraft = data["ac"]

        print("Snapshot timestamp:", data.get("now"))
        print("Timestamp type:", type(data.get("now")).__name__)
        print("Aircraft records:", len(aircraft))

        all_fields = sorted({
            field
            for record in aircraft
            for field in record
        })

        print("All aircraft fields:", all_fields)

        if aircraft:
            print("Sample aircraft:")
            print(json.dumps(aircraft[0], indent=2))

    elif "trace" in data:
        print("Aircraft identifier:", data.get("icao"))
        print("Base timestamp:", data.get("timestamp"))
        print("Trajectory records:", len(data["trace"]))

        print("Root metadata:")
        print(json.dumps({
            key: value
            for key, value in data.items()
            if key != "trace"
        }, indent=2))

        print("First three trajectory points:")
        print(json.dumps(data["trace"][:3], indent=2))

    else:
        print("Payload:")
        print(json.dumps(data, indent=2))


def main() -> None:
    for name, key in SAMPLES.items():
        inspect_dataset(name, key)


if __name__ == "__main__":
    main()