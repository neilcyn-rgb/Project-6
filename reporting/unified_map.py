"""
Unified Multi-Layer Operational Map for the Gray Zone Monitor.

Generates a single Folium map with toggleable layers for all event types,
narrative activity, sensitive sites, and correlation indicators.
"""

import sys
import json
from pathlib import Path
from typing import Dict, List, Optional

sys.path.append(str(Path(__file__).parent.parent))

from reporting.map_generator import SENSITIVE_SITES, EVENT_COLORS, SEVERITY_SIZES
from reporting.dashboard_generator import (
    get_all_gray_zone_events,
    get_event_correlations,
    get_country_activity_heatmap,
    get_narrative_activity,
    DOMAIN_COLORS,
    DOMAIN_LABELS,
)
from storage.database import (
    get_events_for_map,
    get_events_by_type,
    get_high_correlation_events,
    get_events_near_location,
)
from config.settings import DATABASE_PATH

import sqlite3


# Layer color scheme
LAYER_COLORS = {
    'cyber': '#8e44ad',
    'drone': '#e74c3c',
    'shadow_fleet': '#1a5276',
    'diplomatic': '#e67e22',
    'narrative': '#3498db',
    'sensitive_sites': '#8b0000',
    'correlations': '#f39c12',
}

# Marker icons per type
LAYER_ICONS = {
    'cyber': 'laptop',
    'drone': 'plane',
    'shadow_fleet': 'ship',
    'diplomatic': 'flag',
}

# Country coordinates for narrative layer
EUROPE_COUNTRY_COORDS = {
    'RU': (55.75, 37.62), 'UA': (50.45, 30.52), 'PL': (52.23, 21.01),
    'DE': (52.52, 13.41), 'FR': (48.86, 2.35), 'GB': (51.51, -0.13),
    'FI': (60.17, 24.94), 'SE': (59.33, 18.07), 'NO': (59.91, 10.75),
    'EE': (59.44, 24.75), 'LV': (56.95, 24.11), 'LT': (54.69, 25.28),
    'BY': (53.90, 27.57), 'RO': (44.43, 26.10), 'BG': (42.70, 23.32),
    'GR': (37.98, 23.73), 'TR': (41.01, 28.98), 'IT': (41.90, 12.50),
    'ES': (40.42, -3.70), 'CZ': (50.08, 14.42), 'SK': (48.15, 17.11),
    'HU': (47.50, 19.04), 'AT': (48.21, 16.37), 'BE': (50.85, 4.35),
    'NL': (52.37, 4.90), 'DK': (55.68, 12.57), 'PT': (38.72, -9.14),
    'IE': (53.35, -6.26), 'MD': (47.01, 28.86), 'RS': (44.79, 20.47),
    'HR': (45.81, 15.98), 'SI': (46.06, 14.51), 'BA': (43.86, 18.41),
    'ME': (42.44, 19.26), 'MK': (42.00, 21.43), 'AL': (41.33, 19.82),
    'XK': (42.66, 21.17), 'GE': (41.72, 44.79), 'AM': (40.18, 44.51),
    'AZ': (40.41, 49.87), 'CY': (35.17, 33.37), 'MT': (35.90, 14.51),
    'IS': (64.15, -21.94), 'LU': (49.61, 6.13), 'CH': (46.95, 7.45),
}


def _get_events_with_details(event_type: str, days_back: int) -> List[Dict]:
    """Get events of a specific type with joined detail tables."""
    conn = sqlite3.connect(str(DATABASE_PATH))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Base event query
    cursor.execute('''
        SELECT e.id, e.event_type, e.event_date, e.event_time,
               e.location_text, e.latitude, e.longitude,
               e.country, e.severity, e.confidence, e.summary, e.source_url
        FROM events e
        WHERE e.event_type = ?
        AND e.event_date >= DATE('now', ?)
        AND e.latitude IS NOT NULL
        AND e.longitude IS NOT NULL
        ORDER BY e.event_date DESC
    ''', (event_type, f'-{days_back} days'))

    events = [dict(row) for row in cursor.fetchall()]

    # Join type-specific details
    detail_table = {
        'cyber': 'cyber_events',
        'drone': 'drone_events',
        'shadow_fleet': 'shadow_fleet_events',
        'diplomatic': 'diplomatic_events',
    }.get(event_type)

    if detail_table:
        for event in events:
            cursor.execute(f'SELECT * FROM {detail_table} WHERE event_id = ?', (event['id'],))
            detail = cursor.fetchone()
            if detail:
                event['details'] = dict(detail)

    conn.close()
    return events


def _build_popup_cyber(event: Dict) -> str:
    """Build popup HTML for a cyber event."""
    d = event.get('details', {})
    return f"""
    <div style="width:280px; font-family: sans-serif; font-size:13px;">
        <h4 style="margin:0 0 6px; color:{LAYER_COLORS['cyber']};">CYBER OPERATION</h4>
        <p style="margin:2px 0;"><b>Date:</b> {event.get('event_date', 'Unknown')}</p>
        <p style="margin:2px 0;"><b>Attack Type:</b> {d.get('attack_type', 'N/A')}</p>
        <p style="margin:2px 0;"><b>Target Sector:</b> {d.get('target_sector', 'N/A')}</p>
        <p style="margin:2px 0;"><b>Attributed Actor:</b> {d.get('attributed_actor', 'Unattributed')}</p>
        <p style="margin:2px 0;"><b>Severity:</b> {'&#9733;' * event.get('severity', 1)} ({event.get('severity', 1)}/5)</p>
        <p style="margin:5px 0; color:#555;">{event.get('summary', '')[:200]}</p>
        <a href="/event/{event['id']}" target="_top"
           style="color:{LAYER_COLORS['cyber']}; font-weight:600;">View Details &rarr;</a>
    </div>"""


def _build_popup_drone(event: Dict) -> str:
    """Build popup HTML for a drone event."""
    d = event.get('details', {})
    return f"""
    <div style="width:280px; font-family: sans-serif; font-size:13px;">
        <h4 style="margin:0 0 6px; color:{LAYER_COLORS['drone']};">DRONE ACTIVITY</h4>
        <p style="margin:2px 0;"><b>Date:</b> {event.get('event_date', 'Unknown')}</p>
        <p style="margin:2px 0;"><b>Drone Type:</b> {d.get('drone_type', 'N/A')}</p>
        <p style="margin:2px 0;"><b>Flight Pattern:</b> {d.get('flight_pattern', 'N/A')}</p>
        <p style="margin:2px 0;"><b>Nearest Site:</b> {d.get('nearest_sensitive_site', 'N/A')}</p>
        <p style="margin:2px 0;"><b>Severity:</b> {'&#9733;' * event.get('severity', 1)} ({event.get('severity', 1)}/5)</p>
        <p style="margin:5px 0; color:#555;">{event.get('summary', '')[:200]}</p>
        <a href="/event/{event['id']}" target="_top"
           style="color:{LAYER_COLORS['drone']}; font-weight:600;">View Details &rarr;</a>
    </div>"""


def _build_popup_shadow_fleet(event: Dict) -> str:
    """Build popup HTML for a shadow fleet event."""
    d = event.get('details', {})
    return f"""
    <div style="width:280px; font-family: sans-serif; font-size:13px;">
        <h4 style="margin:0 0 6px; color:{LAYER_COLORS['shadow_fleet']};">SHADOW FLEET</h4>
        <p style="margin:2px 0;"><b>Date:</b> {event.get('event_date', 'Unknown')}</p>
        <p style="margin:2px 0;"><b>Vessel:</b> {d.get('vessel_name', 'N/A')}</p>
        <p style="margin:2px 0;"><b>Activity:</b> {d.get('activity_type', 'N/A')}</p>
        <p style="margin:2px 0;"><b>AIS Status:</b> {d.get('ais_status', 'N/A')}</p>
        <p style="margin:2px 0;"><b>Severity:</b> {'&#9733;' * event.get('severity', 1)} ({event.get('severity', 1)}/5)</p>
        <p style="margin:5px 0; color:#555;">{event.get('summary', '')[:200]}</p>
        <a href="/event/{event['id']}" target="_top"
           style="color:{LAYER_COLORS['shadow_fleet']}; font-weight:600;">View Details &rarr;</a>
    </div>"""


def _build_popup_diplomatic(event: Dict) -> str:
    """Build popup HTML for a diplomatic event."""
    d = event.get('details', {})
    countries = ', '.join(filter(None, [d.get('initiating_country'), d.get('target_country')]))
    return f"""
    <div style="width:280px; font-family: sans-serif; font-size:13px;">
        <h4 style="margin:0 0 6px; color:{LAYER_COLORS['diplomatic']};">DIPLOMATIC PRESSURE</h4>
        <p style="margin:2px 0;"><b>Date:</b> {event.get('event_date', 'Unknown')}</p>
        <p style="margin:2px 0;"><b>Countries:</b> {countries or 'N/A'}</p>
        <p style="margin:2px 0;"><b>Action:</b> {d.get('diplomatic_action', 'N/A')}</p>
        <p style="margin:2px 0;"><b>Escalation:</b> {d.get('escalation_level', 'N/A')}</p>
        <p style="margin:2px 0;"><b>Severity:</b> {'&#9733;' * event.get('severity', 1)} ({event.get('severity', 1)}/5)</p>
        <p style="margin:5px 0; color:#555;">{event.get('summary', '')[:200]}</p>
        <a href="/event/{event['id']}" target="_top"
           style="color:{LAYER_COLORS['diplomatic']}; font-weight:600;">View Details &rarr;</a>
    </div>"""


POPUP_BUILDERS = {
    'cyber': _build_popup_cyber,
    'drone': _build_popup_drone,
    'shadow_fleet': _build_popup_shadow_fleet,
    'diplomatic': _build_popup_diplomatic,
}


def _build_legend_html() -> str:
    """Build a custom legend overlay for the map."""
    legend_items = [
        (LAYER_COLORS['cyber'], 'Cyber Operations'),
        (LAYER_COLORS['drone'], 'Drone Activity'),
        (LAYER_COLORS['shadow_fleet'], 'Shadow Fleet'),
        (LAYER_COLORS['diplomatic'], 'Diplomatic Pressure'),
        (LAYER_COLORS['narrative'], 'Narrative Activity'),
        (LAYER_COLORS['sensitive_sites'], 'Sensitive Sites'),
        (LAYER_COLORS['correlations'], 'Correlation Indicators'),
    ]

    items_html = ''.join(
        f'<div style="margin:3px 0;"><span style="display:inline-block;width:12px;height:12px;'
        f'border-radius:50%;background:{color};margin-right:6px;vertical-align:middle;"></span>'
        f'<span style="vertical-align:middle;">{label}</span></div>'
        for color, label in legend_items
    )

    return f"""
    <div style="
        position: fixed; bottom: 30px; left: 10px; z-index: 1000;
        background: rgba(22, 33, 62, 0.92); color: #ccd6f6;
        padding: 12px 16px; border-radius: 6px;
        font-family: sans-serif; font-size: 12px;
        border: 1px solid #0f3460; box-shadow: 0 2px 8px rgba(0,0,0,0.4);
    ">
        <div style="font-weight:600; margin-bottom:6px; color:#64ffda; font-size:13px;">
            Operational Layers
        </div>
        {items_html}
    </div>
    """


def generate_unified_operational_map(days_back: int = 30, layers: List[str] = None) -> str:
    """
    Generate the unified multi-layer operational map.

    Args:
        days_back: Number of days of data to include
        layers: Optional list of layers to enable. Default: all layers.
                 Options: cyber, drone, shadow_fleet, diplomatic, narrative,
                          sensitive_sites, correlations

    Returns:
        HTML string of the Folium map
    """
    try:
        import folium
        from folium.plugins import MarkerCluster
    except ImportError:
        return "<p>Folium not installed. Install with: pip install folium</p>"

    all_layers = ['cyber', 'drone', 'shadow_fleet', 'diplomatic',
                  'narrative', 'sensitive_sites', 'correlations']
    active_layers = layers or all_layers

    # Create base map centered on Europe
    m = folium.Map(
        location=[54.0, 10.0],
        zoom_start=4,
        tiles='cartodbpositron',
    )

    # --- Layer 1: Cyber Operations ---
    if 'cyber' in active_layers:
        cyber_events = _get_events_with_details('cyber', days_back)
        cyber_group = folium.FeatureGroup(name=f'Cyber Operations ({len(cyber_events)})')
        cyber_cluster = MarkerCluster()

        for event in cyber_events:
            size = SEVERITY_SIZES.get(event.get('severity', 1), 8)
            folium.CircleMarker(
                location=[event['latitude'], event['longitude']],
                radius=size,
                color=LAYER_COLORS['cyber'],
                fill=True,
                fill_color=LAYER_COLORS['cyber'],
                fill_opacity=0.7,
                popup=folium.Popup(_build_popup_cyber(event), max_width=320),
                tooltip=f"Cyber: {event.get('location_text', 'Unknown')}",
            ).add_to(cyber_cluster)

        cyber_cluster.add_to(cyber_group)
        cyber_group.add_to(m)

    # --- Layer 2: Drone Activity ---
    if 'drone' in active_layers:
        drone_events = _get_events_with_details('drone', days_back)
        drone_group = folium.FeatureGroup(name=f'Drone Activity ({len(drone_events)})')
        drone_cluster = MarkerCluster()

        for event in drone_events:
            size = SEVERITY_SIZES.get(event.get('severity', 1), 8)
            folium.CircleMarker(
                location=[event['latitude'], event['longitude']],
                radius=size,
                color=LAYER_COLORS['drone'],
                fill=True,
                fill_color=LAYER_COLORS['drone'],
                fill_opacity=0.7,
                popup=folium.Popup(_build_popup_drone(event), max_width=320),
                tooltip=f"Drone: {event.get('location_text', 'Unknown')}",
            ).add_to(drone_cluster)

        drone_cluster.add_to(drone_group)
        drone_group.add_to(m)

    # --- Layer 3: Shadow Fleet ---
    if 'shadow_fleet' in active_layers:
        fleet_events = _get_events_with_details('shadow_fleet', days_back)
        fleet_group = folium.FeatureGroup(name=f'Shadow Fleet ({len(fleet_events)})')
        fleet_cluster = MarkerCluster()

        for event in fleet_events:
            size = SEVERITY_SIZES.get(event.get('severity', 1), 8)
            folium.CircleMarker(
                location=[event['latitude'], event['longitude']],
                radius=size,
                color=LAYER_COLORS['shadow_fleet'],
                fill=True,
                fill_color=LAYER_COLORS['shadow_fleet'],
                fill_opacity=0.7,
                popup=folium.Popup(_build_popup_shadow_fleet(event), max_width=320),
                tooltip=f"Vessel: {event.get('details', {}).get('vessel_name', event.get('location_text', 'Unknown'))}",
            ).add_to(fleet_cluster)

        fleet_cluster.add_to(fleet_group)
        fleet_group.add_to(m)

    # --- Layer 4: Diplomatic Pressure ---
    if 'diplomatic' in active_layers:
        diplo_events = _get_events_with_details('diplomatic', days_back)
        diplo_group = folium.FeatureGroup(name=f'Diplomatic Pressure ({len(diplo_events)})')
        diplo_cluster = MarkerCluster()

        for event in diplo_events:
            size = SEVERITY_SIZES.get(event.get('severity', 1), 8)
            folium.CircleMarker(
                location=[event['latitude'], event['longitude']],
                radius=size,
                color=LAYER_COLORS['diplomatic'],
                fill=True,
                fill_color=LAYER_COLORS['diplomatic'],
                fill_opacity=0.7,
                popup=folium.Popup(_build_popup_diplomatic(event), max_width=320),
                tooltip=f"Diplomatic: {event.get('location_text', 'Unknown')}",
            ).add_to(diplo_cluster)

        diplo_cluster.add_to(diplo_group)
        diplo_group.add_to(m)

    # --- Layer 5: Narrative Campaigns (country-level activity) ---
    if 'narrative' in active_layers:
        country_activity = get_country_activity_heatmap(days_back)
        narrative_group = folium.FeatureGroup(name=f'Narrative Campaigns ({len(country_activity)})')

        for code, data in country_activity.items():
            coords = EUROPE_COUNTRY_COORDS.get(code)
            if not coords:
                continue

            count = data.get('article_count', 0)
            avg_threat = data.get('avg_threat', 0)
            domains = data.get('domains', [])

            # Scale radius by article count (min 5, max 30)
            radius = min(5 + count * 1.5, 30)

            top_categories = ', '.join(
                DOMAIN_LABELS.get(d, d) for d in domains[:3]
            )

            popup_html = f"""
            <div style="width:250px; font-family: sans-serif; font-size:13px;">
                <h4 style="margin:0 0 6px; color:{LAYER_COLORS['narrative']};">
                    NARRATIVE ACTIVITY — {code}
                </h4>
                <p style="margin:2px 0;"><b>Articles:</b> {count}</p>
                <p style="margin:2px 0;"><b>Avg Threat:</b> {avg_threat:.1f}</p>
                <p style="margin:2px 0;"><b>Top Categories:</b> {top_categories}</p>
                <hr style="border:none; border-top:1px solid #ddd; margin:6px 0;">
                <a href="/events?country={code}&days={days_back}" target="_top"
                   style="color:{LAYER_COLORS['narrative']}; font-weight:600; text-decoration:none;">
                   Browse Events &rarr;</a>
                &nbsp;
                <a href="/api/articles?days={days_back}" target="_top"
                   style="color:{LAYER_COLORS['narrative']}; font-weight:600; text-decoration:none;">
                   View Articles &rarr;</a>
            </div>"""

            folium.CircleMarker(
                location=list(coords),
                radius=radius,
                color=LAYER_COLORS['narrative'],
                fill=True,
                fill_color=LAYER_COLORS['narrative'],
                fill_opacity=0.3,
                weight=2,
                popup=folium.Popup(popup_html, max_width=280),
                tooltip=f"{code}: {count} articles",
            ).add_to(narrative_group)

        narrative_group.add_to(m)

    # --- Layer 6: Sensitive Sites ---
    if 'sensitive_sites' in active_layers:
        sites_group = folium.FeatureGroup(name=f'Sensitive Sites ({len(SENSITIVE_SITES)})')

        for site in SENSITIVE_SITES:
            popup_html = f"""
            <div style="width:220px; font-family: sans-serif; font-size:13px;">
                <h4 style="margin:0 0 4px; color:{LAYER_COLORS['sensitive_sites']};">
                    {site['name']}
                </h4>
                <p style="margin:2px 0;"><b>Type:</b> {site['type'].replace('_', ' ').title()}</p>
                <p style="margin:2px 0;"><b>Country:</b> {site['country']}</p>
                <hr style="border:none; border-top:1px solid #ddd; margin:6px 0;">
                <a href="/events?country={site['country']}&days={days_back}" target="_top"
                   style="color:{LAYER_COLORS['sensitive_sites']}; font-weight:600; text-decoration:none;">
                   Nearby Events &rarr;</a>
            </div>"""

            folium.Marker(
                location=[site['lat'], site['lon']],
                icon=folium.Icon(color='darkred', icon='warning-sign'),
                popup=folium.Popup(popup_html, max_width=220),
                tooltip=f"{site['name']} ({site['type']})",
            ).add_to(sites_group)

        sites_group.add_to(m)

    # --- Layer 7: Correlation Indicators ---
    if 'correlations' in active_layers:
        high_corr = get_high_correlation_events(min_score=0.5, limit=50)
        corr_group = folium.FeatureGroup(name=f'Correlation Indicators ({len(high_corr)})')

        for event in high_corr:
            lat = event.get('latitude')
            lon = event.get('longitude')
            if not lat or not lon:
                continue

            score = event.get('combined_score', 0)
            prep = event.get('preparation_pattern_detected', 0)

            popup_html = f"""
            <div style="width:250px; font-family: sans-serif; font-size:13px;">
                <h4 style="margin:0 0 6px; color:{LAYER_COLORS['correlations']};">
                    CORRELATION INDICATOR
                </h4>
                <p style="margin:2px 0;"><b>Event:</b> {event.get('event_type', '').upper().replace('_', ' ')}</p>
                <p style="margin:2px 0;"><b>Correlation Score:</b> {score:.2f}</p>
                <p style="margin:2px 0;"><b>Prep Pattern:</b> {'YES' if prep else 'No'}</p>
                <p style="margin:2px 0;"><b>Location:</b> {event.get('location_text', 'Unknown')}</p>
                <a href="/event/{event.get('id')}" target="_top"
                   style="color:{LAYER_COLORS['correlations']}; font-weight:600;">View Details &rarr;</a>
            </div>"""

            # Dashed ring around correlated events
            folium.Circle(
                location=[lat, lon],
                radius=25000,  # 25km radius
                color=LAYER_COLORS['correlations'],
                fill=False,
                weight=2,
                dash_array='8 4',
                popup=folium.Popup(popup_html, max_width=280),
                tooltip=f"Correlation: {score:.2f}",
            ).add_to(corr_group)

        corr_group.add_to(m)

    # Add layer control
    folium.LayerControl(collapsed=False).add_to(m)

    # Add custom legend
    legend = folium.Element(_build_legend_html())
    m.get_root().html.add_child(legend)

    return m._repr_html_()


def generate_event_context_map(event_id: int) -> str:
    """
    Generate a small context map centered on one event with nearby events
    and sensitive sites.

    Args:
        event_id: The event to center on

    Returns:
        HTML string of the Folium map, or empty string if event not found
    """
    try:
        import folium
    except ImportError:
        return "<p>Folium not installed.</p>"

    from storage.database import get_event_by_id, get_events_near_location

    event = get_event_by_id(event_id)
    if not event or not event.get('latitude') or not event.get('longitude'):
        return ""

    lat, lon = event['latitude'], event['longitude']
    etype = event.get('event_type', 'unknown')
    color = LAYER_COLORS.get(etype, '#666')

    m = folium.Map(
        location=[lat, lon],
        zoom_start=8,
        tiles='cartodbpositron',
    )

    # Main event marker
    folium.CircleMarker(
        location=[lat, lon],
        radius=12,
        color=color,
        fill=True,
        fill_color=color,
        fill_opacity=0.8,
        weight=3,
        tooltip=f"This event: {event.get('location_text', '')}",
    ).add_to(m)

    # Nearby events
    nearby = get_events_near_location(lat, lon, radius_km=100, days_back=90)
    for ne in nearby:
        if ne['id'] == event_id:
            continue
        ne_color = LAYER_COLORS.get(ne.get('event_type', ''), '#888')
        folium.CircleMarker(
            location=[ne['latitude'], ne['longitude']],
            radius=6,
            color=ne_color,
            fill=True,
            fill_color=ne_color,
            fill_opacity=0.5,
            tooltip=f"{ne.get('event_type', '').replace('_', ' ')}: {ne.get('location_text', '')}",
        ).add_to(m)

    # Nearby sensitive sites (within ~150km rough check)
    for site in SENSITIVE_SITES:
        dlat = abs(site['lat'] - lat)
        dlon = abs(site['lon'] - lon)
        if dlat < 1.5 and dlon < 2.5:
            folium.Marker(
                location=[site['lat'], site['lon']],
                icon=folium.Icon(color='darkred', icon='warning-sign', prefix='glyphicon'),
                tooltip=f"{site['name']} ({site['type']})",
            ).add_to(m)

    return m._repr_html_()
