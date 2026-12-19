import os
import json
from collections import Counter
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("AIRLABS_API_KEY")

if not api_key:
    raise SystemExit("AIRLABS_API_KEY is missing.")

url = "https://airlabs.co/api/v9/flights"

fields = [
    "hex",
    "reg_number",
    "flight_icao",
    "flight_iata",
    "dep_icao",
    "dep_iata",
    "arr_icao",
    "arr_iata",
    "airline_icao",
    "aircraft_icao",
    "lat",
    "lng",
    "updated",
    "status"
]

params = {
    "api_key": api_key,
    "_fields": ",".join(fields)
}

try:
    response = requests.get(
        url,
        params=params,
        timeout=60
    )
except requests.RequestException as exc:
    raise SystemExit(
        f"Request failed: {type(exc).__name__}"
    )

print("HTTP Status:", response.status_code)
print("Fetched At:", datetime.now(timezone.utc))
print("Response Size:", len(response.content), "bytes")

try:
    data = response.json()
except ValueError:
    raise SystemExit("Invalid JSON response.")

if isinstance(data, dict) and "error" in data:
    print("API Error Code:", data["error"].get("code"))
    raise SystemExit("AirLabs returned an API error.")

if not response.ok:
    raise SystemExit("HTTP request failed.")

if isinstance(data, list):
    flights = data
elif isinstance(data, dict):
    flights = data.get("response")
else:
    raise SystemExit("Unexpected response structure.")

if not isinstance(flights, list):
    raise SystemExit("Unexpected flight response structure.")

flights = [
    flight for flight in flights
    if isinstance(flight, dict)
]

print("\nTotal Flights:", len(flights))

coverage = Counter()

for flight in flights:
    for field, value in flight.items():
        if value is not None and value != "":
            coverage[field] += 1

print("\nField Coverage:")

for field in fields:
    count = coverage[field]
    percentage = count / len(flights) * 100 if flights else 0
    print(f"{field:20} {count:8} ({percentage:.2f}%)")

complete_routes = [
    flight for flight in flights
    if (flight.get("hex") or flight.get("flight_icao"))
    and (flight.get("dep_icao") or flight.get("dep_iata"))
    and (flight.get("arr_icao") or flight.get("arr_iata"))
]

print("\nComplete Routes:", len(complete_routes))

print("\nSample Records:")
print(json.dumps(flights[:3], indent=2))

print("\nSample Complete Routes:")
print(json.dumps(complete_routes[:3], indent=2))
