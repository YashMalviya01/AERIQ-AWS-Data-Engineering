import json
import time

import requests

BASE_URL = "https://api.adsb.lol"

AIRPORTS = {
    "EGLL": "London Heathrow",
    "KJFK": "New York JFK",
    "VABB": "Mumbai International",
}

for icao, name in AIRPORTS.items():
    print(f"\nTesting: {name} ({icao})")

    try:
        response = requests.get(
            f"{BASE_URL}/api/0/airport/{icao}",
            timeout=30
        )

        print("HTTP Status:", response.status_code)
        print("Content Type:", response.headers.get("Content-Type"))
        print("Retry After:", response.headers.get("Retry-After"))

        if response.status_code == 200:
            print(json.dumps(response.json(), indent=2))
        else:
            print("Error Response:", response.text[:1000])

    except requests.RequestException as error:
        print("Request Failed:", error)

    time.sleep(2)
