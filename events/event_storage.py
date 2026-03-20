"""
Event storage operations - wrapper around database functions.

Provides a cleaner interface for the events module.
"""

import sys
from pathlib import Path
from typing import Dict, List, Optional, Union

sys.path.append(str(Path(__file__).parent.parent))
from storage.database import (
    store_event as db_store_event,
    store_event_entities as db_store_entities,
    get_events_by_type,
    get_event_by_id,
    get_events_near_location,
    get_event_stats as db_get_event_stats,
    get_events_for_map
)
from .models import EventBase, DroneEvent, ShadowFleetEvent, CyberEvent, DiplomaticEvent


def store_event(
    base: EventBase,
    details: Optional[Union[DroneEvent, ShadowFleetEvent, CyberEvent, DiplomaticEvent]] = None,
    entities: Optional[List[Dict]] = None
) -> Optional[int]:
    """
    Store an event with optional type-specific details and entities.

    Args:
        base: EventBase with common event fields
        details: Type-specific event details (DroneEvent, ShadowFleetEvent, etc.)
        entities: List of entities associated with the event

    Returns:
        Event ID if successful, None otherwise
    """
    event_data = base.to_dict()
    type_specific = details.to_dict() if details else None

    event_id = db_store_event(
        event_type=base.event_type,
        event_data=event_data,
        type_specific_data=type_specific
    )

    if event_id and entities:
        db_store_entities(event_id, entities)

    return event_id


def store_event_from_dict(
    event_type: str,
    event_data: Dict,
    type_specific_data: Dict = None,
    entities: List[Dict] = None
) -> Optional[int]:
    """
    Store an event directly from dictionaries.

    Convenience function for use with Claude extraction results.
    """
    event_id = db_store_event(event_type, event_data, type_specific_data)

    if event_id and entities:
        db_store_entities(event_id, entities)

    return event_id


def get_events(
    event_type: str = None,
    start_date: str = None,
    end_date: str = None,
    country: str = None,
    min_severity: int = 1,
    limit: int = 100
) -> List[Dict]:
    """Get events with optional filtering."""
    return get_events_by_type(
        event_type=event_type,
        start_date=start_date,
        end_date=end_date,
        country=country,
        min_severity=min_severity,
        limit=limit
    )


def get_event(event_id: int) -> Optional[Dict]:
    """Get a single event by ID."""
    return get_event_by_id(event_id)


def get_events_near(
    latitude: float,
    longitude: float,
    radius_km: float = 100.0,
    event_type: str = None,
    days_back: int = 30
) -> List[Dict]:
    """Get events near a location."""
    return get_events_near_location(
        latitude=latitude,
        longitude=longitude,
        radius_km=radius_km,
        event_type=event_type,
        days_back=days_back
    )


def get_event_stats() -> Dict:
    """Get event statistics."""
    return db_get_event_stats()


def get_map_events(
    days_back: int = 30,
    event_types: List[str] = None,
    min_severity: int = 1
) -> List[Dict]:
    """Get events for map visualization."""
    return get_events_for_map(
        days_back=days_back,
        event_types=event_types,
        min_severity=min_severity
    )
