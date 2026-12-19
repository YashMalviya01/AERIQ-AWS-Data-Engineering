"""Live aviation API client with quota and rate-limit protection."""

import time
from typing import Any

import requests

from .quota_manager import QuotaManager
from .settings import Settings, get_airlabs_api_key


class APIRequestError(RuntimeError):
    """Raised when an external API request fails."""


class RateLimitError(APIRequestError):
    """Raised when an external provider returns HTTP 429."""


class AviationAPIClient:
    """Fetch live aviation data from supported providers."""

    ADSB_BASE_URL = "https://api.adsb.lol"
    AIRLABS_BASE_URL = "https://airlabs.co/api/v9"
    AIRPORTS_URL = "https://ourairports.com/data/airports.csv"

    AIRLABS_FIELDS = (
        "hex,reg_number,flight_icao,flight_iata,"
        "dep_icao,dep_iata,arr_icao,arr_iata,"
        "airline_icao,aircraft_icao,lat,lng,updated,status"
    )

    def __init__(
        self,
        settings: Settings,
        quota_manager: QuotaManager,
        session=None,
    ):
        self.settings = settings
        self.quota_manager = quota_manager
        self.session = session or requests.Session()

        self.session.headers.update(
            {
                "User-Agent": "AERIQ-Data-Engineering/1.0",
                "Accept": "application/json, text/csv",
            }
        )

        self.last_request_at: dict[str, float] = {}
        self.blocked_providers: set[str] = set()

    def _pace_request(self, provider: str) -> None:
        """Maintain the configured interval between requests."""

        previous = self.last_request_at.get(provider)

        if previous is not None:
            elapsed = time.monotonic() - previous

            remaining = self.settings.request_interval_seconds - elapsed

            if remaining > 0:
                time.sleep(remaining)

        self.last_request_at[provider] = time.monotonic()

    def _request(
        self,
        provider: str,
        url: str,
        params: dict | None = None,
        metered: bool = True,
    ) -> requests.Response:
        """Execute a protected HTTP GET request."""

        if provider in self.blocked_providers:
            raise RateLimitError(f"{provider} is blocked for this invocation")

        self._pace_request(provider)

        if metered:
            limits = {
                "adsb": self.settings.adsb_daily_limit,
                "airlabs": self.settings.airlabs_monthly_limit,
            }

            self.quota_manager.reserve_request(
                provider=provider,
                limit=limits[provider],
            )

        try:
            response = self.session.get(
                url,
                params=params,
                timeout=(10, 60),
                allow_redirects=False,
            )

        except requests.RequestException:
            # Avoid exposing URLs containing API credentials.
            raise APIRequestError(f"{provider} network request failed") from None

        if response.status_code == 429:
            self.blocked_providers.add(provider)

            raise RateLimitError(f"{provider} rate limit reached")

        if response.status_code != 200:
            raise APIRequestError(f"{provider} returned HTTP {response.status_code}")

        return response

    @staticmethod
    def _parse_json(
        response: requests.Response,
        provider: str,
    ) -> dict[str, Any]:
        """Decode and validate a JSON object."""

        try:
            payload = response.json()

        except ValueError:
            raise APIRequestError(f"{provider} returned invalid JSON") from None

        if not isinstance(payload, dict):
            raise APIRequestError(f"{provider} returned an unexpected JSON structure")

        return payload

    def fetch_region(
        self,
        latitude: float,
        longitude: float,
        radius_nm: int = 250,
    ) -> dict:
        """Fetch aircraft observations around a region."""

        if not -90 <= latitude <= 90:
            raise ValueError("Invalid latitude")

        if not -180 <= longitude <= 180:
            raise ValueError("Invalid longitude")

        if not 1 <= radius_nm <= 250:
            raise ValueError("Invalid observation radius")

        response = self._request(
            provider="adsb",
            url=(f"{self.ADSB_BASE_URL}/v2/point/{latitude}/{longitude}/{radius_nm}"),
        )

        payload = self._parse_json(response, "adsb")

        if not isinstance(payload.get("ac"), list):
            raise APIRequestError("ADSB response is missing aircraft observations")

        return payload

    def fetch_trace(self, icao24: str) -> dict:
        """Fetch historical aircraft trajectory observations."""

        icao24 = icao24.strip().lower()

        if len(icao24) != 6 or any(char not in "0123456789abcdef" for char in icao24):
            raise ValueError("Invalid ICAO24 aircraft identifier")

        response = self._request(
            provider="adsb",
            url=f"{self.ADSB_BASE_URL}/1/trace/full/{icao24}",
        )

        payload = self._parse_json(response, "adsb")

        if not isinstance(payload.get("trace"), list):
            raise APIRequestError("ADSB response is missing trajectory observations")

        return payload

    def fetch_network_statistics(self) -> dict:
        """Fetch unmetered ADSB network statistics."""

        response = self._request(
            provider="adsb",
            url=f"{self.ADSB_BASE_URL}/0/me",
            metered=False,
        )

        payload = self._parse_json(response, "adsb")

        if not isinstance(payload.get("global"), dict):
            raise APIRequestError("ADSB response is missing network statistics")

        return payload

    def fetch_airports(self) -> str:
        """Fetch the OurAirports reference dataset."""

        response = self._request(
            provider="ourairports",
            url=self.AIRPORTS_URL,
            metered=False,
        )

        payload = response.content.decode("utf-8-sig")

        required_columns = {
            "ident",
            "latitude_deg",
            "longitude_deg",
            "icao_code",
            "iata_code",
        }

        lines = payload.splitlines()

        if not lines:
            raise APIRequestError("Empty airport dataset")

        header = {column.strip().strip('"') for column in lines[0].split(",")}

        if not required_columns.issubset(header):
            raise APIRequestError("Unexpected airport dataset schema")

        return payload

    def fetch_airlabs_routes(self) -> dict:
        """Fetch flight route enrichment when storage is permitted."""

        if not self.settings.airlabs_storage_allowed:
            raise PermissionError("AirLabs storage is disabled")

        api_key = get_airlabs_api_key(self.settings)

        response = self._request(
            provider="airlabs",
            url=f"{self.AIRLABS_BASE_URL}/flights",
            params={
                "api_key": api_key,
                "_fields": self.AIRLABS_FIELDS,
            },
        )

        payload = self._parse_json(response, "airlabs")

        if payload.get("error"):
            raise APIRequestError("AirLabs returned an application-level error")

        flights = payload.get("response")

        if not isinstance(flights, list):
            raise APIRequestError("AirLabs response is missing flight records")

        # Exclude request metadata that may contain credentials.
        return {"response": flights}
