"""
Event routes — filterable event list and drill-down detail pages.
"""

from datetime import datetime
from flask import Blueprint, render_template, request, abort

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from storage.database import (
    get_event_by_id,
    get_correlations_for_event,
    get_events_near_location,
)
from web.queries import get_events_with_details, get_articles_by_ids
from reporting.dashboard_generator import DOMAIN_COLORS, DOMAIN_LABELS

events_bp = Blueprint('events', __name__)

EVENT_TYPE_LABELS = {
    'drone': 'Drone Activity',
    'shadow_fleet': 'Shadow Fleet',
    'cyber': 'Cyber Operations',
    'diplomatic': 'Diplomatic Pressure',
}

EVENT_TYPE_COLORS = {
    'drone': '#e74c3c',
    'shadow_fleet': '#1a5276',
    'cyber': '#8e44ad',
    'diplomatic': '#e67e22',
}


@events_bp.route('/events')
def event_list():
    """Filterable, paginated event list."""
    event_type = request.args.get('type', None)
    country = request.args.get('country', None)
    min_severity = request.args.get('severity', 1, type=int)
    days_back = request.args.get('days', 30, type=int)
    page = request.args.get('page', 1, type=int)
    per_page = 25
    offset = (page - 1) * per_page

    events = get_events_with_details(
        event_type=event_type,
        days_back=days_back,
        min_severity=min_severity,
        country=country,
        limit=per_page,
        offset=offset,
    )

    # Get total for pagination (approximate using same query without limit)
    all_events = get_events_with_details(
        event_type=event_type,
        days_back=days_back,
        min_severity=min_severity,
        country=country,
        limit=1000,
        offset=0,
    )
    total = len(all_events)
    has_more = offset + per_page < total

    return render_template(
        'events/list.html',
        events=events,
        page=page,
        has_more=has_more,
        total=total,
        days_back=days_back,
        event_type=event_type or '',
        country=country or '',
        min_severity=min_severity,
        type_labels=EVENT_TYPE_LABELS,
        type_colors=EVENT_TYPE_COLORS,
        generated_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        threat_level='',
        threat_color='#666',
    )


@events_bp.route('/event/<int:event_id>')
def event_detail(event_id):
    """Full event detail page with correlations and context."""
    event = get_event_by_id(event_id)
    if not event:
        abort(404)

    days_back = request.args.get('days', 7, type=int)
    etype = event.get('event_type', 'unknown')

    # Get correlations
    correlations = get_correlations_for_event(event_id)

    # Get matched articles from the best correlation
    matched_articles = []
    if correlations:
        import json
        best = correlations[0]
        try:
            article_ids = json.loads(best.get('matched_article_ids', '[]'))
            if article_ids:
                matched_articles = get_articles_by_ids(article_ids)
        except (json.JSONDecodeError, TypeError):
            pass

    # Get nearby events
    nearby_events = []
    if event.get('latitude') and event.get('longitude'):
        nearby_events = get_events_near_location(
            event['latitude'], event['longitude'],
            radius_km=100, days_back=90,
        )
        # Exclude current event
        nearby_events = [e for e in nearby_events if e['id'] != event_id][:10]

    return render_template(
        'events/detail.html',
        event=event,
        correlations=correlations,
        matched_articles=matched_articles,
        nearby_events=nearby_events,
        type_label=EVENT_TYPE_LABELS.get(etype, etype.replace('_', ' ').title()),
        type_color=EVENT_TYPE_COLORS.get(etype, '#666'),
        days_back=days_back,
        generated_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        threat_level='',
        threat_color='#666',
    )
