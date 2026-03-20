"""
Map routes - serve Folium maps as standalone HTML for iframe embedding.
"""

from flask import Blueprint, request, Response

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from reporting.dashboard_generator import generate_gray_zone_map

maps_bp = Blueprint('maps', __name__)


@maps_bp.route('/unified')
def unified_map():
    """Serve the unified multi-layer operational map."""
    days_back = request.args.get('days', 30, type=int)
    try:
        from reporting.unified_map import generate_unified_operational_map
        map_html = generate_unified_operational_map(days_back=days_back)
        return Response(map_html, mimetype='text/html')
    except (ImportError, AttributeError) as e:
        map_html = generate_gray_zone_map(days_back)
        return Response(map_html, mimetype='text/html')


@maps_bp.route('/event-context/<int:event_id>')
def event_context_map(event_id):
    """Serve a small context map for a single event."""
    try:
        from reporting.unified_map import generate_event_context_map
        map_html = generate_event_context_map(event_id)
        if not map_html:
            return Response("<p>No location data for this event.</p>", mimetype='text/html')
        return Response(map_html, mimetype='text/html')
    except (ImportError, AttributeError):
        return Response("<p>Map unavailable.</p>", mimetype='text/html')


@maps_bp.route('/grayzone')
def grayzone_map():
    """Serve the gray zone map as a standalone HTML page for iframe."""
    days_back = request.args.get('days', 7, type=int)
    map_html = generate_gray_zone_map(days_back)
    return Response(map_html, mimetype='text/html')


@maps_bp.route('/events')
def events_map():
    """Serve the events map."""
    days_back = request.args.get('days', 30, type=int)
    try:
        from reporting.map_generator import generate_event_map_html
        map_html = generate_event_map_html(days_back=days_back)
        return Response(map_html, mimetype='text/html')
    except (ImportError, AttributeError):
        # Fall back to gray zone map if the specific function isn't available
        map_html = generate_gray_zone_map(days_back)
        return Response(map_html, mimetype='text/html')


@maps_bp.route('/drones')
def drones_map():
    """Serve the drone sightings map."""
    days_back = request.args.get('days', 90, type=int)
    try:
        from reporting.map_generator import generate_drone_sightings_map_html
        map_html = generate_drone_sightings_map_html(days_back=days_back)
        return Response(map_html, mimetype='text/html')
    except (ImportError, AttributeError):
        map_html = generate_gray_zone_map(days_back)
        return Response(map_html, mimetype='text/html')


@maps_bp.route('/threats')
def threats_map():
    """Serve the cyber threat map."""
    days_back = request.args.get('days', 30, type=int)
    try:
        from reporting.map_generator import generate_targeted_threat_map_html
        map_html = generate_targeted_threat_map_html(days_back=days_back)
        return Response(map_html, mimetype='text/html')
    except (ImportError, AttributeError):
        map_html = generate_gray_zone_map(days_back)
        return Response(map_html, mimetype='text/html')
