import json
from datetime import datetime, timezone

import requests

ICAO_HEX = "407131"
URL = f"https://api.adsb.lol/1/trace/full/{ICAO_HEX}"

response = requests.get(URL, timeout=30)

print("HTTP Status:", response.status_code)
response.raise_for_status()

data = response.json()

print("Fetched At:", datetime.now(timezone.utc))
print("Response Size:", len(response.content), "bytes")
print("Response Keys:", list(data.keys()))

trace = data.get("trace", [])

print("Total Trace Points:", len(trace))

print("\nAircraft Metadata:")
print(json.dumps(
    {k: v for k, v in data.items() if k != "trace"},
    indent=2
))

print("\nFirst 3 Trace Points:")
print(json.dumps(trace[:3], indent=2))

print("\nLast 3 Trace Points:")
print(json.dumps(trace[-3:], indent=2))
