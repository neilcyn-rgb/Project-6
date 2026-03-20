"""
Events module for Phase Zero indicator tracking.

This module handles the collection, storage, and management of physical/cyber events:
- Drone sightings
- Shadow fleet vessel activity
- Cyber probing indicators
- Diplomatic pressure events
"""

from .models import EventBase, DroneEvent, ShadowFleetEvent, CyberEvent, DiplomaticEvent
from .event_storage import (
    store_event,
    get_events,
    get_event,
    get_events_near,
    get_event_stats
)

__all__ = [
    'EventBase',
    'DroneEvent',
    'ShadowFleetEvent',
    'CyberEvent',
    'DiplomaticEvent',
    'store_event',
    'get_events',
    'get_event',
    'get_events_near',
    'get_event_stats'
]
