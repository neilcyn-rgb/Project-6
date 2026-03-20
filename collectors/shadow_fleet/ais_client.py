"""
AIS API adapter with provider-agnostic interface.

Supports multiple AIS data providers (Datalastic, Kpler, Windward).
Gracefully falls back to None when no API key is configured.

Usage:
    client = get_ais_client()
    if client:
        position = client.get_vessel_position('9234567')
"""

import os
from typing import Dict, List, Optional
from abc import ABC, abstractmethod


class AISClient(ABC):
    """Base class for AIS data providers."""

    @abstractmethod
    def get_vessel_position(self, imo: str) -> Optional[Dict]:
        """
        Get latest position for a vessel by IMO number.

        Returns:
            Dict with keys: latitude, longitude, timestamp, speed, course, status
            or None if not found.
        """
        pass

    @abstractmethod
    def get_area_traffic(self, bbox: tuple) -> List[Dict]:
        """
        Get vessel traffic in a bounding box.

        Args:
            bbox: (min_lat, min_lon, max_lat, max_lon)

        Returns:
            List of vessel position dicts.
        """
        pass

    @abstractmethod
    def get_ais_gaps(self, imo: str, hours: int = 72) -> List[Dict]:
        """
        Get AIS transmission gaps for a vessel.

        Returns:
            List of gap dicts with start_time, end_time, duration_hours,
            last_known_lat, last_known_lon.
        """
        pass


class DatalasticClient(AISClient):
    """Datalastic AIS API implementation."""

    BASE_URL = "https://api.datalastic.com/api/v0"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def _request(self, endpoint: str, params: Dict = None) -> Optional[Dict]:
        """Make API request to Datalastic."""
        import httpx

        url = f"{self.BASE_URL}/{endpoint}"
        params = params or {}
        params['api-key'] = self.api_key

        try:
            response = httpx.get(url, params=params, timeout=30)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"  AIS API error: {e}")
            return None

    def get_vessel_position(self, imo: str) -> Optional[Dict]:
        data = self._request('vessel_prob', {'imo': imo})
        if not data or 'data' not in data:
            return None

        vessel = data['data']
        return {
            'latitude': vessel.get('lat'),
            'longitude': vessel.get('lon'),
            'timestamp': vessel.get('last_position_epoch'),
            'speed': vessel.get('speed'),
            'course': vessel.get('course'),
            'status': vessel.get('navigation_status'),
            'destination': vessel.get('destination'),
            'vessel_name': vessel.get('ship_name'),
        }

    def get_area_traffic(self, bbox: tuple) -> List[Dict]:
        min_lat, min_lon, max_lat, max_lon = bbox
        data = self._request('vessel_inarea', {
            'lat_min': min_lat,
            'lat_max': max_lat,
            'lon_min': min_lon,
            'lon_max': max_lon,
        })
        if not data or 'data' not in data:
            return []

        return [
            {
                'imo': v.get('imo'),
                'mmsi': v.get('mmsi'),
                'vessel_name': v.get('ship_name'),
                'latitude': v.get('lat'),
                'longitude': v.get('lon'),
                'speed': v.get('speed'),
                'flag': v.get('flag'),
                'type': v.get('type_specific'),
            }
            for v in data['data']
        ]

    def get_ais_gaps(self, imo: str, hours: int = 72) -> List[Dict]:
        # Datalastic doesn't have a direct gap endpoint;
        # would need to track positions over time.
        # Placeholder for future implementation.
        return []


class KplerClient(AISClient):
    """Kpler AIS API implementation (placeholder)."""

    def __init__(self, api_key: str):
        self.api_key = api_key

    def get_vessel_position(self, imo: str) -> Optional[Dict]:
        # Placeholder — implement when Kpler access is provisioned
        return None

    def get_area_traffic(self, bbox: tuple) -> List[Dict]:
        return []

    def get_ais_gaps(self, imo: str, hours: int = 72) -> List[Dict]:
        return []


class WindwardClient(AISClient):
    """Windward AIS API implementation (placeholder)."""

    def __init__(self, api_key: str):
        self.api_key = api_key

    def get_vessel_position(self, imo: str) -> Optional[Dict]:
        return None

    def get_area_traffic(self, bbox: tuple) -> List[Dict]:
        return []

    def get_ais_gaps(self, imo: str, hours: int = 72) -> List[Dict]:
        return []


# Provider registry
AIS_PROVIDERS = {
    'datalastic': DatalasticClient,
    'kpler': KplerClient,
    'windward': WindwardClient,
}


def get_ais_client() -> Optional[AISClient]:
    """
    Get configured AIS client, or None if no API key is set.

    Config via environment variables:
        AIS_API_KEY: The API key
        AIS_PROVIDER: Provider name (default: 'datalastic')
    """
    api_key = os.getenv('AIS_API_KEY')
    if not api_key:
        return None

    provider = os.getenv('AIS_PROVIDER', 'datalastic').lower()
    client_class = AIS_PROVIDERS.get(provider)

    if not client_class:
        print(f"  Unknown AIS provider: {provider}. Available: {list(AIS_PROVIDERS.keys())}")
        return None

    return client_class(api_key)
