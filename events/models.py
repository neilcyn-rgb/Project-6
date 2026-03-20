"""
Data models for Phase Zero events.

Provides dataclasses for structured event representation.
"""

from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict
from datetime import datetime

# Python 3.7 compatibility - use string type hint instead of Literal
EventType = str  # One of: 'drone', 'shadow_fleet', 'cyber', 'diplomatic'


@dataclass
class EventBase:
    """Base event with common fields for all event types."""
    event_type: EventType
    event_date: str  # YYYY-MM-DD
    event_time: Optional[str] = None  # HH:MM
    location_text: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    country: Optional[str] = None
    region: Optional[str] = None
    severity: int = 1  # 1-5 scale
    confidence: float = 0.5  # 0.0-1.0
    verified: bool = False
    source_type: str = 'manual'  # 'manual', 'api', 'extracted', 'official'
    source_name: Optional[str] = None
    source_url: Optional[str] = None
    source_article_id: Optional[int] = None
    summary: Optional[str] = None

    def to_dict(self) -> Dict:
        """Convert to dictionary for database storage."""
        return asdict(self)


@dataclass
class DroneEvent:
    """Drone sighting specific fields."""
    drone_type: Optional[str] = None  # 'fixed_wing', 'multirotor', 'unknown', 'suspected_military'
    estimated_size: Optional[str] = None  # 'small', 'medium', 'large'
    flight_pattern: Optional[str] = None  # 'hovering', 'circling', 'transit', 'surveillance'
    duration_minutes: Optional[int] = None
    altitude_feet: Optional[int] = None
    nearest_sensitive_site: Optional[str] = None
    site_type: Optional[str] = None  # 'military_base', 'power_station', 'government', 'port'
    distance_km: Optional[float] = None
    official_response: Optional[str] = None  # 'investigated', 'dismissed', 'no_comment', 'confirmed'
    scramble_occurred: bool = False
    notam_issued: bool = False
    adsb_tracked: bool = False
    adsb_data: Optional[Dict] = None

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class ShadowFleetEvent:
    """Shadow fleet vessel activity specific fields."""
    vessel_name: Optional[str] = None
    vessel_imo: Optional[str] = None
    vessel_mmsi: Optional[str] = None
    vessel_flag: Optional[str] = None
    vessel_type: Optional[str] = None  # 'tanker', 'cargo', 'unknown'
    vessel_age_years: Optional[int] = None
    activity_type: Optional[str] = None  # 'sts_transfer', 'dark_transit', 'anchoring', 'loitering'
    ais_status: Optional[str] = None  # 'on', 'off', 'spoofing_suspected', 'gap'
    on_sanctions_list: bool = False
    sanctions_list_name: Optional[str] = None
    owner_entity: Optional[str] = None
    beneficial_owner: Optional[str] = None
    cargo_type: Optional[str] = None  # 'crude_oil', 'refined_products', 'unknown'
    cargo_origin: Optional[str] = None
    cargo_destination: Optional[str] = None
    insurance_status: Optional[str] = None  # 'p&i_covered', 'unknown', 'withdrawn'
    classification_society: Optional[str] = None

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class CyberEvent:
    """Cyber probing/attack specific fields."""
    attack_type: Optional[str] = None  # 'scanning', 'ddos', 'phishing', 'intrusion_attempt', 'data_exfil'
    target_sector: Optional[str] = None  # 'government', 'energy', 'financial', 'defense', 'telecom', 'cni'
    target_organization: Optional[str] = None
    source_ips: List[str] = field(default_factory=list)
    source_asns: List[str] = field(default_factory=list)
    source_countries: List[str] = field(default_factory=list)
    ttps: List[str] = field(default_factory=list)  # MITRE ATT&CK techniques
    iocs: List[str] = field(default_factory=list)  # Indicators of compromise
    attributed_actor: Optional[str] = None  # 'APT28', 'APT29', 'Sandworm', etc.
    attribution_confidence: Optional[str] = None  # 'low', 'medium', 'high'
    attribution_source: Optional[str] = None
    successful: bool = False
    impact_description: Optional[str] = None
    advisory_ids: List[str] = field(default_factory=list)  # CISA, NCSC advisory IDs
    cve_ids: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class DiplomaticEvent:
    """Diplomatic pressure event specific fields."""
    initiating_country: Optional[str] = None
    target_country: Optional[str] = None
    third_parties: List[str] = field(default_factory=list)
    diplomatic_action: Optional[str] = None  # 'expulsion', 'sanctions', 'recall', 'demarche', 'statement'
    personnel_involved: List[Dict] = field(default_factory=list)  # [{name, role}]
    num_personnel: Optional[int] = None
    organizations_involved: List[str] = field(default_factory=list)  # embassies, ministries
    stated_reason: Optional[str] = None
    underlying_issue: Optional[str] = None  # 'espionage', 'interference', 'territorial', 'human_rights'
    response_action: Optional[str] = None
    response_date: Optional[str] = None
    escalation_level: Optional[str] = None  # 'routine', 'significant', 'severe', 'unprecedented'
    related_event_ids: List[int] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class CorrelationResult:
    """Result of event-narrative correlation analysis."""
    event_id: int
    window_start: str
    window_end: str
    window_type: str  # 'pre_event', 'post_event', 'concurrent'
    total_articles: int = 0
    relevant_articles: int = 0
    category_counts: Dict[str, int] = field(default_factory=dict)
    temporal_score: float = 0.0
    geographic_score: float = 0.0
    entity_score: float = 0.0
    combined_score: float = 0.0
    narrative_spike_detected: bool = False
    spike_magnitude: float = 0.0
    preparation_pattern_detected: bool = False
    matched_article_ids: List[int] = field(default_factory=list)
    algorithm_version: str = '1.0'

    def to_dict(self) -> Dict:
        return asdict(self)


# Known sensitive sites for proximity calculations
SENSITIVE_SITES_UK = [
    {'name': 'RAF Lakenheath', 'lat': 52.409, 'lon': 0.561, 'type': 'military_base', 'country': 'UK'},
    {'name': 'RAF Mildenhall', 'lat': 52.362, 'lon': 0.486, 'type': 'military_base', 'country': 'UK'},
    {'name': 'RAF Marham', 'lat': 52.648, 'lon': 0.550, 'type': 'military_base', 'country': 'UK'},
    {'name': 'RAF Coningsby', 'lat': 53.093, 'lon': -0.166, 'type': 'military_base', 'country': 'UK'},
    {'name': 'RAF Lossiemouth', 'lat': 57.706, 'lon': -3.343, 'type': 'military_base', 'country': 'UK'},
    {'name': 'HMNB Clyde (Faslane)', 'lat': 56.067, 'lon': -4.820, 'type': 'naval_base', 'country': 'UK'},
    {'name': 'HMNB Portsmouth', 'lat': 50.800, 'lon': -1.110, 'type': 'naval_base', 'country': 'UK'},
    {'name': 'HMNB Devonport', 'lat': 50.385, 'lon': -4.188, 'type': 'naval_base', 'country': 'UK'},
    {'name': 'Sellafield', 'lat': 54.420, 'lon': -3.498, 'type': 'nuclear', 'country': 'UK'},
    {'name': 'Hinkley Point', 'lat': 51.209, 'lon': -3.131, 'type': 'nuclear', 'country': 'UK'},
    {'name': 'Sizewell', 'lat': 52.213, 'lon': 1.619, 'type': 'nuclear', 'country': 'UK'},
    {'name': 'AWE Aldermaston', 'lat': 51.374, 'lon': -1.158, 'type': 'nuclear', 'country': 'UK'},
    {'name': 'Bude Cable Station', 'lat': 50.830, 'lon': -4.553, 'type': 'cable_landing', 'country': 'UK'},
    {'name': 'Porthcurno Cable Station', 'lat': 50.044, 'lon': -5.665, 'type': 'cable_landing', 'country': 'UK'},
    {'name': 'Whitehall', 'lat': 51.504, 'lon': -0.126, 'type': 'government', 'country': 'UK'},
    {'name': 'GCHQ Cheltenham', 'lat': 51.899, 'lon': -2.124, 'type': 'intelligence', 'country': 'UK'},
]

SENSITIVE_SITES_EUROPE = [
    {'name': 'Ramstein Air Base', 'lat': 49.437, 'lon': 7.600, 'type': 'military_base', 'country': 'Germany'},
    {'name': 'Büchel Air Base', 'lat': 50.174, 'lon': 7.063, 'type': 'military_base', 'country': 'Germany'},
    {'name': 'Rota Naval Station', 'lat': 36.640, 'lon': -6.350, 'type': 'naval_base', 'country': 'Spain'},
    {'name': 'Deveselu', 'lat': 44.047, 'lon': 24.339, 'type': 'military_base', 'country': 'Romania'},
    {'name': 'Redzikowo', 'lat': 54.479, 'lon': 17.097, 'type': 'military_base', 'country': 'Poland'},
]

ALL_SENSITIVE_SITES = SENSITIVE_SITES_UK + SENSITIVE_SITES_EUROPE


def find_nearest_sensitive_site(lat: float, lon: float, max_distance_km: float = 50.0) -> Optional[Dict]:
    """Find the nearest sensitive site to given coordinates."""
    import math

    def haversine_distance(lat1, lon1, lat2, lon2):
        R = 6371  # Earth's radius in km
        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        return R * c

    nearest = None
    min_distance = max_distance_km

    for site in ALL_SENSITIVE_SITES:
        distance = haversine_distance(lat, lon, site['lat'], site['lon'])
        if distance < min_distance:
            min_distance = distance
            nearest = {**site, 'distance_km': round(distance, 2)}

    return nearest
