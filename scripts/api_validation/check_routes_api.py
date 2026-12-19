import json

import requests

URL = "https://api.adsb.lol/api/0/routeset/"

payload = {
    "planes": [
        {
            "callsign": "UAL881",
            "lat": 0,
            "lng": 0
        },
        {
            "callsign": "ANZ4",
            "lat": 0,
            "lng": 0
        }
    ]
}

response = requests.post(
    URL,
    json=payload,
    headers={"Accept": "application/json"},
    timeout=30,
    allow_redirects=False
)

print("HTTP Status:", response.status_code)
print("Response Size:", len(response.content), "bytes")
print("Headers:", dict(response.headers))

if response.content.strip():
    try:
        print(json.dumps(response.json(), indent=2))
    except ValueError:
        print(response.text[:5000])
else:
    print("Empty response.")
