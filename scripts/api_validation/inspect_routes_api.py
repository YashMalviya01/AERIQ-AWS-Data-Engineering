import json

import requests

URL = "https://api.adsb.lol/api/openapi.json"

response = requests.get(URL, timeout=30)

print("HTTP Status:", response.status_code)
response.raise_for_status()

spec = response.json()

endpoint = spec.get("paths", {}).get(
    "/api/0/routeset", {}
)

print("\nRouteset Endpoint Specification:")
print(json.dumps(endpoint, indent=2))

print("\nRelevant Component Schemas:")

schemas = spec.get("components", {}).get("schemas", {})

for name, schema in schemas.items():
    if any(
        keyword in name.lower()
        for keyword in ["route", "plane", "airport"]
    ):
        print(f"\nSchema: {name}")
        print(json.dumps(schema, indent=2))
