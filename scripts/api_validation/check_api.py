import requests
import json
from datetime import datetime, timezone

URL = "https://api.adsb.lol/v2/point/51.47/-0.45/250"

print("Connecting to ADSB.lol...")

try:
    response = requests.get(URL, timeout=30)

    print("HTTP Status:", response.status_code)

    response.raise_for_status()

    data = response.json()
    aircraft = data.get("ac", [])

    print("Source: ADSB.lol")
    print("Fetched At:", datetime.now(timezone.utc))
    print("API Reported Total:", data.get("total"))
    print("Aircraft Received:", len(aircraft))
    print("Response Size:", len(response.content), "bytes")

    print("\nResponse Keys:")
    print(list(data.keys()))

    if aircraft:
        print("\nAvailable Aircraft Fields:")
        print(sorted({
            key for record in aircraft for key in record
        }))

        print("\nSample Aircraft Record:")
        print(json.dumps(aircraft[0], indent=4))
    else:
        print("No aircraft returned.")

except requests.RequestException as error:
    print("API Request Failed:", error)
