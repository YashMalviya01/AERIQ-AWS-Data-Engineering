import csv
import io
import json

import requests

URL = "https://ourairports.com/data/airports.csv"

response = requests.get(URL, timeout=60)

print("HTTP Status:", response.status_code)
response.raise_for_status()

reader = csv.DictReader(
    io.StringIO(response.content.decode("utf-8-sig"))
)

airports = list(reader)

print("Response Size:", len(response.content), "bytes")
print("Total Airports:", len(airports))
print("Columns:", reader.fieldnames)

print("\nAirport Types:")

types = {}

for airport in airports:
    airport_type = airport["type"]
    types[airport_type] = types.get(airport_type, 0) + 1

print(json.dumps(types, indent=2))

print("\nSample Airports:")

for airport in airports:
    if airport["ident"] in ["EGLL", "KJFK", "VABB"]:
        print(json.dumps(airport, indent=2))
