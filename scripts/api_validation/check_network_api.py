import json

import requests

response = requests.get(
    "https://api.adsb.lol/0/me",
    timeout=30,
    allow_redirects=False
)

print("HTTP Status:", response.status_code)
print("Response Size:", len(response.content), "bytes")
print("Content Type:", response.headers.get("Content-Type"))

print("\nResponse Headers:")
print(json.dumps(dict(response.headers), indent=2))

print("\nResponse Body:")

if response.content.strip():
    try:
        print(json.dumps(response.json(), indent=2))
    except ValueError:
        print(response.text[:5000])
else:
    print("Empty response.")
