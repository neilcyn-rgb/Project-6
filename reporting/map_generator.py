"""
Map generation for Phase Zero events visualization.

Creates interactive HTML maps showing:
- Event locations by type
- Severity indicators
- Correlation overlays
- Sensitive site markers
"""

import sys
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime

sys.path.append(str(Path(__file__).parent.parent))

from config.settings import OUTPUT_DIR
from storage.database import get_events_for_map, get_high_correlation_events


# Event type colors
EVENT_COLORS = {
    'drone': 'red',
    'shadow_fleet': 'blue',
    'cyber': 'purple',
    'diplomatic': 'orange'
}

# Event type icons (Font Awesome)
EVENT_ICONS = {
    'drone': 'plane',
    'shadow_fleet': 'ship',
    'cyber': 'laptop',
    'diplomatic': 'flag'
}

# Severity to marker size mapping
SEVERITY_SIZES = {
    1: 6,
    2: 8,
    3: 10,
    4: 12,
    5: 15
}

# Sensitive sites for overlay
SENSITIVE_SITES = [
    # United Kingdom
    {'name': 'RAF Lakenheath', 'lat': 52.409, 'lon': 0.561, 'type': 'military', 'country': 'UK'},
    {'name': 'RAF Mildenhall', 'lat': 52.362, 'lon': 0.486, 'type': 'military', 'country': 'UK'},
    {'name': 'HMNB Clyde (Faslane)', 'lat': 56.067, 'lon': -4.820, 'type': 'naval_nuclear', 'country': 'UK'},
    {'name': 'Sellafield', 'lat': 54.420, 'lon': -3.498, 'type': 'nuclear', 'country': 'UK'},
    {'name': 'GCHQ Cheltenham', 'lat': 51.899, 'lon': -2.124, 'type': 'intelligence', 'country': 'UK'},
    {'name': 'HMNB Portsmouth', 'lat': 50.799, 'lon': -1.104, 'type': 'naval', 'country': 'UK'},
    {'name': 'AWE Aldermaston', 'lat': 51.373, 'lon': -1.152, 'type': 'nuclear', 'country': 'UK'},
    {'name': 'Bude Cable Station', 'lat': 50.830, 'lon': -4.543, 'type': 'cable_landing', 'country': 'UK'},

    # France
    {'name': 'Île Longue', 'lat': 48.318, 'lon': -4.517, 'type': 'naval_nuclear', 'country': 'FR'},
    {'name': 'Toulon Naval Base', 'lat': 43.124, 'lon': 5.928, 'type': 'naval', 'country': 'FR'},
    {'name': 'Saint-Nazaire Shipyard', 'lat': 47.273, 'lon': -2.213, 'type': 'naval', 'country': 'FR'},
    {'name': 'DGSE Paris', 'lat': 48.838, 'lon': 2.398, 'type': 'intelligence', 'country': 'FR'},

    # Germany
    {'name': 'Ramstein AB', 'lat': 49.437, 'lon': 7.600, 'type': 'military', 'country': 'DE'},
    {'name': 'Büchel AB', 'lat': 50.174, 'lon': 7.063, 'type': 'nuclear_storage', 'country': 'DE'},
    {'name': 'BND Berlin', 'lat': 52.512, 'lon': 13.270, 'type': 'intelligence', 'country': 'DE'},

    # Poland
    {'name': 'Redzikowo', 'lat': 54.479, 'lon': 17.117, 'type': 'missile_defense', 'country': 'PL'},

    # Romania
    {'name': 'Deveselu', 'lat': 43.776, 'lon': 24.356, 'type': 'missile_defense', 'country': 'RO'},

    # Norway
    {'name': 'Vardø Radar', 'lat': 70.370, 'lon': 31.111, 'type': 'radar', 'country': 'NO'},

    # Estonia
    {'name': 'Ämari AB', 'lat': 59.260, 'lon': 24.209, 'type': 'military', 'country': 'EE'},

    # Lithuania
    {'name': 'Šiauliai AB', 'lat': 55.894, 'lon': 23.395, 'type': 'military', 'country': 'LT'},

    # Netherlands
    {'name': 'AIVD The Hague', 'lat': 52.080, 'lon': 4.327, 'type': 'intelligence', 'country': 'NL'},

    # Belgium
    {'name': 'NATO HQ Brussels', 'lat': 50.876, 'lon': 4.424, 'type': 'military', 'country': 'BE'},
    {'name': 'SHAPE Mons', 'lat': 50.502, 'lon': 3.964, 'type': 'military', 'country': 'BE'},
]


def generate_event_map(
    days_back: int = 30,
    event_types: List[str] = None,
    min_severity: int = 1,
    show_sensitive_sites: bool = True,
    output_filename: str = None
) -> str:
    """
    Generate an interactive HTML map of Phase Zero events.

    Args:
        days_back: Show events from last N days
        event_types: Filter by event types
        min_severity: Minimum severity to show
        show_sensitive_sites: Overlay sensitive site markers
        output_filename: Custom filename (default: event_map_YYYY-MM-DD.html)

    Returns:
        Path to generated HTML file
    """
    try:
        import folium
        from folium.plugins import MarkerCluster
    except ImportError:
        print("Folium not installed. Install with: pip install folium")
        return None

    # Get events
    events = get_events_for_map(
        days_back=days_back,
        event_types=event_types,
        min_severity=min_severity
    )

    if not events:
        print("No events with location data to map")
        return None

    print(f"Mapping {len(events)} events...")

    # Calculate map center (average of all coordinates)
    valid_events = [e for e in events if e.get('latitude') and e.get('longitude')]
    if not valid_events:
        print("No events with valid coordinates")
        return None

    center_lat = sum(e['latitude'] for e in valid_events) / len(valid_events)
    center_lon = sum(e['longitude'] for e in valid_events) / len(valid_events)

    # Create map
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=5,
        tiles='cartodbpositron'
    )

    # Add event markers
    marker_cluster = MarkerCluster(name='Events')

    for event in valid_events:
        lat = event['latitude']
        lon = event['longitude']
        event_type = event.get('event_type', 'unknown')
        severity = event.get('severity', 1)
        date = event.get('event_date', 'Unknown')
        location = event.get('location_text', 'Unknown location')
        summary = event.get('summary', 'No summary')

        color = EVENT_COLORS.get(event_type, 'gray')
        icon = EVENT_ICONS.get(event_type, 'info-sign')
        size = SEVERITY_SIZES.get(severity, 8)

        # Create popup content
        popup_html = f"""
        <div style="width: 250px;">
            <h4 style="margin: 0 0 5px 0; color: {color};">
                {event_type.upper().replace('_', ' ')}
            </h4>
            <p style="margin: 2px 0;"><b>Date:</b> {date}</p>
            <p style="margin: 2px 0;"><b>Location:</b> {location}</p>
            <p style="margin: 2px 0;"><b>Severity:</b> {'*' * severity} ({severity}/5)</p>
            <p style="margin: 5px 0; font-size: 0.9em;">{summary}</p>
        </div>
        """

        folium.CircleMarker(
            location=[lat, lon],
            radius=size,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.7,
            popup=folium.Popup(popup_html, max_width=300),
            tooltip=f"{event_type}: {location}"
        ).add_to(marker_cluster)

    marker_cluster.add_to(m)

    # Add sensitive sites overlay
    if show_sensitive_sites:
        sensitive_group = folium.FeatureGroup(name='Sensitive Sites')

        for site in SENSITIVE_SITES:
            folium.Marker(
                location=[site['lat'], site['lon']],
                icon=folium.Icon(color='darkred', icon='warning-sign'),
                popup=f"<b>{site['name']}</b><br>Type: {site['type']}",
                tooltip=site['name']
            ).add_to(sensitive_group)

        sensitive_group.add_to(m)

    # Add legend
    legend_html = """
    <div style="position: fixed; bottom: 50px; left: 50px; z-index: 1000;
                background-color: white; padding: 10px; border: 2px solid gray;
                border-radius: 5px; font-size: 12px;">
        <h4 style="margin: 0 0 5px 0;">Event Types</h4>
        <p><span style="color: red;">●</span> Drone Sighting</p>
        <p><span style="color: blue;">●</span> Shadow Fleet</p>
        <p><span style="color: purple;">●</span> Cyber Incident</p>
        <p><span style="color: orange;">●</span> Diplomatic Event</p>
        <hr>
        <p><span style="color: darkred;">▲</span> Sensitive Site</p>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    # Add layer control
    folium.LayerControl().add_to(m)

    # Add title
    title_html = f"""
    <div style="position: fixed; top: 10px; left: 50px; z-index: 1000;
                background-color: white; padding: 10px 20px; border: 2px solid #333;
                border-radius: 5px;">
        <h3 style="margin: 0;">Phase Zero Events Map</h3>
        <p style="margin: 5px 0 0 0; font-size: 0.9em;">
            Last {days_back} days | {len(valid_events)} events
        </p>
    </div>
    """
    m.get_root().html.add_child(folium.Element(title_html))

    # Save map
    if output_filename is None:
        output_filename = f"event_map_{datetime.now().strftime('%Y-%m-%d')}.html"

    output_path = OUTPUT_DIR / "reports" / output_filename
    output_path.parent.mkdir(parents=True, exist_ok=True)

    m.save(str(output_path))
    print(f"Map saved to: {output_path}")

    return str(output_path)


def generate_correlation_map(
    min_score: float = 0.3,
    output_filename: str = None
) -> str:
    """
    Generate a map highlighting events with high narrative correlation.

    Args:
        min_score: Minimum correlation score to highlight
        output_filename: Custom filename

    Returns:
        Path to generated HTML file
    """
    try:
        import folium
    except ImportError:
        print("Folium not installed. Install with: pip install folium")
        return None

    # Get high correlation events
    events = get_high_correlation_events(min_score=min_score, limit=50)

    if not events:
        print("No high-correlation events to map")
        return None

    # Filter to events with coordinates
    valid_events = [e for e in events
                   if e.get('latitude') and e.get('longitude')]

    if not valid_events:
        print("No events with valid coordinates")
        return None

    print(f"Mapping {len(valid_events)} high-correlation events...")

    # Calculate center
    center_lat = sum(e['latitude'] for e in valid_events) / len(valid_events)
    center_lon = sum(e['longitude'] for e in valid_events) / len(valid_events)

    # Create map
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=5,
        tiles='cartodbpositron'
    )

    # Add events with correlation-based styling
    for event in valid_events:
        lat = event['latitude']
        lon = event['longitude']
        score = event.get('combined_score', 0)
        spike = event.get('narrative_spike_detected', 0)
        prep = event.get('preparation_pattern_detected', 0)

        # Color based on correlation score
        if score >= 0.7:
            color = 'darkred'
        elif score >= 0.5:
            color = 'red'
        else:
            color = 'orange'

        # Size based on score
        size = 5 + (score * 15)

        # Create popup
        popup_html = f"""
        <div style="width: 250px;">
            <h4>Correlation Analysis</h4>
            <p><b>Event:</b> {event.get('event_type', 'unknown').upper()}</p>
            <p><b>Date:</b> {event.get('event_date', 'Unknown')}</p>
            <p><b>Correlation Score:</b> {score:.2f}</p>
            <p><b>Narrative Spike:</b> {'YES' if spike else 'No'}</p>
            <p><b>Preparation Pattern:</b> {'YES' if prep else 'No'}</p>
            <p>{event.get('summary', '')}</p>
        </div>
        """

        # Add pulsing effect for high scores
        if score >= 0.7 or prep:
            folium.CircleMarker(
                location=[lat, lon],
                radius=size + 5,
                color=color,
                fill=False,
                weight=2,
                opacity=0.5
            ).add_to(m)

        folium.CircleMarker(
            location=[lat, lon],
            radius=size,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.7,
            popup=folium.Popup(popup_html, max_width=300),
            tooltip=f"Score: {score:.2f}"
        ).add_to(m)

    # Add legend
    legend_html = """
    <div style="position: fixed; bottom: 50px; left: 50px; z-index: 1000;
                background-color: white; padding: 10px; border: 2px solid gray;
                border-radius: 5px; font-size: 12px;">
        <h4 style="margin: 0 0 5px 0;">Correlation Scores</h4>
        <p><span style="color: darkred;">●</span> High (≥0.7)</p>
        <p><span style="color: red;">●</span> Medium (0.5-0.7)</p>
        <p><span style="color: orange;">●</span> Low (0.3-0.5)</p>
        <hr>
        <p>Ring = Preparation Pattern</p>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    # Add title
    title_html = f"""
    <div style="position: fixed; top: 10px; left: 50px; z-index: 1000;
                background-color: white; padding: 10px 20px; border: 2px solid #333;
                border-radius: 5px;">
        <h3 style="margin: 0;">Narrative-Event Correlations</h3>
        <p style="margin: 5px 0 0 0; font-size: 0.9em;">
            {len(valid_events)} events with score ≥{min_score}
        </p>
    </div>
    """
    m.get_root().html.add_child(folium.Element(title_html))

    # Save
    if output_filename is None:
        output_filename = f"correlation_map_{datetime.now().strftime('%Y-%m-%d')}.html"

    output_path = OUTPUT_DIR / "reports" / output_filename
    output_path.parent.mkdir(parents=True, exist_ok=True)

    m.save(str(output_path))
    print(f"Correlation map saved to: {output_path}")

    return str(output_path)


def add_map_to_briefing(briefing_content: str, map_path: str) -> str:
    """
    Add a link to the event map in the briefing content.
    """
    map_section = f"""

---

## EVENT MAP

An interactive map of Phase Zero events is available at:
[{Path(map_path).name}]({Path(map_path).name})

"""
    # Insert before RECOMMENDED ACTIONS if present
    if "## RECOMMENDED ACTIONS" in briefing_content:
        return briefing_content.replace(
            "## RECOMMENDED ACTIONS",
            map_section + "## RECOMMENDED ACTIONS"
        )
    else:
        return briefing_content + map_section


# European country centroids and names
EUROPE_COUNTRIES = {
    'RU': {'name': 'Russia', 'lat': 55.75, 'lon': 37.62},  # Moscow
    'UA': {'name': 'Ukraine', 'lat': 50.45, 'lon': 30.52},
    'GB': {'name': 'United Kingdom', 'lat': 51.51, 'lon': -0.13},
    'UK': {'name': 'United Kingdom', 'lat': 51.51, 'lon': -0.13},
    'DE': {'name': 'Germany', 'lat': 52.52, 'lon': 13.40},
    'FR': {'name': 'France', 'lat': 48.86, 'lon': 2.35},
    'PL': {'name': 'Poland', 'lat': 52.23, 'lon': 21.01},
    'IT': {'name': 'Italy', 'lat': 41.90, 'lon': 12.50},
    'ES': {'name': 'Spain', 'lat': 40.42, 'lon': -3.70},
    'NL': {'name': 'Netherlands', 'lat': 52.37, 'lon': 4.90},
    'BE': {'name': 'Belgium', 'lat': 50.85, 'lon': 4.35},
    'SE': {'name': 'Sweden', 'lat': 59.33, 'lon': 18.07},
    'NO': {'name': 'Norway', 'lat': 59.91, 'lon': 10.75},
    'FI': {'name': 'Finland', 'lat': 60.17, 'lon': 24.94},
    'DK': {'name': 'Denmark', 'lat': 55.68, 'lon': 12.57},
    'AT': {'name': 'Austria', 'lat': 48.21, 'lon': 16.37},
    'CH': {'name': 'Switzerland', 'lat': 46.95, 'lon': 7.45},
    'CZ': {'name': 'Czech Republic', 'lat': 50.08, 'lon': 14.44},
    'HU': {'name': 'Hungary', 'lat': 47.50, 'lon': 19.04},
    'RO': {'name': 'Romania', 'lat': 44.43, 'lon': 26.10},
    'BG': {'name': 'Bulgaria', 'lat': 42.70, 'lon': 23.32},
    'GR': {'name': 'Greece', 'lat': 37.98, 'lon': 23.73},
    'PT': {'name': 'Portugal', 'lat': 38.72, 'lon': -9.14},
    'IE': {'name': 'Ireland', 'lat': 53.35, 'lon': -6.26},
    'SK': {'name': 'Slovakia', 'lat': 48.15, 'lon': 17.11},
    'LT': {'name': 'Lithuania', 'lat': 54.69, 'lon': 25.28},
    'LV': {'name': 'Latvia', 'lat': 56.95, 'lon': 24.11},
    'EE': {'name': 'Estonia', 'lat': 59.44, 'lon': 24.75},
    'SI': {'name': 'Slovenia', 'lat': 46.05, 'lon': 14.51},
    'HR': {'name': 'Croatia', 'lat': 45.81, 'lon': 15.98},
    'RS': {'name': 'Serbia', 'lat': 44.79, 'lon': 20.47},
    'BY': {'name': 'Belarus', 'lat': 53.90, 'lon': 27.57},
    'MD': {'name': 'Moldova', 'lat': 47.01, 'lon': 28.86},
    'AL': {'name': 'Albania', 'lat': 41.33, 'lon': 19.82},
    'MK': {'name': 'North Macedonia', 'lat': 41.99, 'lon': 21.43},
    'BA': {'name': 'Bosnia', 'lat': 43.86, 'lon': 18.41},
    'ME': {'name': 'Montenegro', 'lat': 42.44, 'lon': 19.26},
    'TR': {'name': 'Turkey', 'lat': 39.93, 'lon': 32.86},
    # Non-European but relevant
    'CN': {'name': 'China', 'lat': 39.90, 'lon': 116.41},
    'US': {'name': 'United States', 'lat': 38.91, 'lon': -77.04},
    'KP': {'name': 'North Korea', 'lat': 39.04, 'lon': 125.75},
    'IR': {'name': 'Iran', 'lat': 35.69, 'lon': 51.39},
    'IL': {'name': 'Israel', 'lat': 31.77, 'lon': 35.22},
    'JP': {'name': 'Japan', 'lat': 35.68, 'lon': 139.69},
    'AU': {'name': 'Australia', 'lat': -33.87, 'lon': 151.21},
    'CA': {'name': 'Canada', 'lat': 45.42, 'lon': -75.69},
    'IN': {'name': 'India', 'lat': 28.61, 'lon': 77.21},
    'KR': {'name': 'South Korea', 'lat': 37.57, 'lon': 126.98},
    'SG': {'name': 'Singapore', 'lat': 1.35, 'lon': 103.82},
    'AE': {'name': 'UAE', 'lat': 24.45, 'lon': 54.37},
}


def extract_countries_from_text(text: str) -> List[str]:
    """Extract country codes and names from text."""
    import re

    found = set()
    if not text:
        return []

    text_upper = text.upper()

    # Look for country codes in parentheses like (RU), (CN), etc.
    codes = re.findall(r'\b([A-Z]{2})\b', text_upper)
    for code in codes:
        if code in EUROPE_COUNTRIES:
            found.add(code)

    # Look for full country names
    text_lower = text.lower()
    name_to_code = {v['name'].lower(): k for k, v in EUROPE_COUNTRIES.items()}
    for name, code in name_to_code.items():
        if name in text_lower:
            found.add(code)

    # Special cases
    if 'russian' in text_lower or 'russia' in text_lower:
        found.add('RU')
    if 'chinese' in text_lower or 'china' in text_lower:
        found.add('CN')
    if 'ukrainian' in text_lower or 'ukraine' in text_lower:
        found.add('UA')
    if 'british' in text_lower or 'britain' in text_lower:
        found.add('GB')
    if 'north korea' in text_lower or 'dprk' in text_lower or 'lazarus' in text_lower:
        found.add('KP')
    if 'iran' in text_lower or 'iranian' in text_lower:
        found.add('IR')

    return list(found)


def generate_europe_threat_map(
    days_back: int = 30,
    output_filename: str = None
) -> str:
    """
    Generate a Europe-focused map showing cyber threats and narratives by country.

    Extracts country mentions from:
    - Cyber event descriptions and attributions
    - Article analysis (when available)

    Returns:
        Path to generated HTML file
    """
    try:
        import folium
    except ImportError:
        print("Folium not installed. Install with: pip install folium")
        return None

    import sqlite3
    import json
    from collections import defaultdict

    # Connect to database
    db_path = Path(__file__).parent.parent / 'data' / 'narrative_mapper.db'
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    # Country data aggregation
    country_data = defaultdict(lambda: {
        'cyber_threats': 0,
        'cyber_details': [],
        'narratives': 0,
        'narrative_details': [],
        'actors': set(),
        'sectors': set()
    })

    # Get cyber events and extract country mentions
    print("Extracting country data from cyber events...")
    cursor = conn.execute('''
        SELECT e.id, e.summary, e.severity, e.event_date,
               c.impact_description, c.attributed_actor, c.target_sector,
               c.source_countries
        FROM events e
        LEFT JOIN cyber_events c ON e.id = c.event_id
        WHERE e.event_type = 'cyber'
        ORDER BY e.event_date DESC
        LIMIT 100
    ''')

    for row in cursor:
        # Extract countries from impact description
        countries = extract_countries_from_text(row['impact_description'] or '')

        # Also check source_countries JSON field
        if row['source_countries']:
            try:
                src_countries = json.loads(row['source_countries'])
                countries.extend(src_countries)
            except:
                pass

        # Add to country data
        for country_code in set(countries):
            if country_code in EUROPE_COUNTRIES:
                country_data[country_code]['cyber_threats'] += 1
                country_data[country_code]['cyber_details'].append({
                    'date': row['event_date'],
                    'summary': (row['summary'] or '')[:100],
                    'severity': row['severity']
                })
                if row['attributed_actor']:
                    country_data[country_code]['actors'].add(row['attributed_actor'])
                if row['target_sector']:
                    country_data[country_code]['sectors'].add(row['target_sector'])

    # Get article/narrative data if available
    print("Extracting country data from narratives...")
    try:
        cursor = conn.execute('''
            SELECT title, source_name, published_date, url
            FROM articles
            ORDER BY published_date DESC
            LIMIT 200
        ''')

        for row in cursor:
            countries = extract_countries_from_text(row['title'] or '')
            for country_code in set(countries):
                if country_code in EUROPE_COUNTRIES:
                    country_data[country_code]['narratives'] += 1
                    country_data[country_code]['narrative_details'].append({
                        'title': (row['title'] or '')[:80],
                        'source': row['source_name'],
                        'url': row['url']
                    })
    except sqlite3.OperationalError:
        print("  No articles table or empty")

    conn.close()

    if not country_data:
        print("No country-level data found")
        return None

    print(f"Found data for {len(country_data)} countries")

    # Create Europe-centered map
    m = folium.Map(
        location=[54.0, 15.0],  # Center on Europe
        zoom_start=4,
        tiles='cartodbpositron'
    )

    # Add country markers
    for country_code, data in country_data.items():
        if country_code not in EUROPE_COUNTRIES:
            continue

        country_info = EUROPE_COUNTRIES[country_code]
        lat = country_info['lat']
        lon = country_info['lon']
        name = country_info['name']

        cyber_count = data['cyber_threats']
        narrative_count = data['narratives']
        total = cyber_count + narrative_count

        # Size based on activity
        size = min(8 + total * 2, 30)

        # Color based on type of activity
        if cyber_count > 0 and narrative_count > 0:
            color = 'red'  # Both cyber and narrative
        elif cyber_count > 0:
            color = 'purple'  # Cyber only
        elif narrative_count > 0:
            color = 'orange'  # Narrative only
        else:
            continue

        # Build popup content
        actors_str = ', '.join(data['actors']) if data['actors'] else 'None identified'
        sectors_str = ', '.join(data['sectors']) if data['sectors'] else 'N/A'

        cyber_list = ''
        for detail in data['cyber_details'][:5]:
            cyber_list += f"<li>{detail['date']}: {detail['summary']}...</li>"

        narrative_list = ''
        for detail in data['narrative_details'][:5]:
            narrative_list += f"<li>{detail['title']}...</li>"

        popup_html = f"""
        <div style="width: 350px; max-height: 400px; overflow-y: auto;">
            <h3 style="margin: 0 0 10px 0; color: #333;">{name}</h3>

            <div style="background: #f0e6ff; padding: 8px; border-radius: 5px; margin-bottom: 10px;">
                <h4 style="margin: 0; color: purple;">Cyber Threats: {cyber_count}</h4>
                <p style="margin: 5px 0; font-size: 0.9em;"><b>Actors:</b> {actors_str}</p>
                <p style="margin: 5px 0; font-size: 0.9em;"><b>Sectors:</b> {sectors_str}</p>
                {f'<ul style="margin: 5px 0; padding-left: 20px; font-size: 0.85em;">{cyber_list}</ul>' if cyber_list else ''}
            </div>

            <div style="background: #fff3e6; padding: 8px; border-radius: 5px;">
                <h4 style="margin: 0; color: orange;">Narrative Activity: {narrative_count}</h4>
                {f'<ul style="margin: 5px 0; padding-left: 20px; font-size: 0.85em;">{narrative_list}</ul>' if narrative_list else '<p style="font-size: 0.9em;">No recent narratives</p>'}
            </div>
        </div>
        """

        # Add circle marker
        folium.CircleMarker(
            location=[lat, lon],
            radius=size,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.6,
            popup=folium.Popup(popup_html, max_width=400),
            tooltip=f"{name}: {cyber_count} cyber, {narrative_count} narratives"
        ).add_to(m)

        # Add country label
        folium.Marker(
            location=[lat, lon],
            icon=folium.DivIcon(
                html=f'<div style="font-size: 10px; font-weight: bold; color: #333; text-shadow: 1px 1px white;">{country_code}</div>',
                icon_size=(30, 15),
                icon_anchor=(15, 7)
            )
        ).add_to(m)

    # Add sensitive sites layer
    sensitive_group = folium.FeatureGroup(name='Sensitive Sites', show=True)
    for site in SENSITIVE_SITES:
        folium.Marker(
            location=[site['lat'], site['lon']],
            icon=folium.Icon(color='darkred', icon='warning-sign', prefix='glyphicon'),
            popup=f"<b>{site['name']}</b><br>Type: {site['type']}",
            tooltip=site['name']
        ).add_to(sensitive_group)
    sensitive_group.add_to(m)

    # Add legend
    legend_html = """
    <div style="position: fixed; bottom: 50px; left: 50px; z-index: 1000;
                background-color: white; padding: 15px; border: 2px solid #333;
                border-radius: 8px; font-size: 12px; box-shadow: 2px 2px 5px rgba(0,0,0,0.3);">
        <h4 style="margin: 0 0 10px 0;">Threat Indicators</h4>
        <p style="margin: 3px 0;"><span style="color: purple; font-size: 16px;">●</span> Cyber Threats Only</p>
        <p style="margin: 3px 0;"><span style="color: orange; font-size: 16px;">●</span> Narrative Activity Only</p>
        <p style="margin: 3px 0;"><span style="color: red; font-size: 16px;">●</span> Both Cyber + Narrative</p>
        <hr style="margin: 8px 0;">
        <p style="margin: 3px 0;"><span style="color: darkred;">▲</span> Sensitive Site</p>
        <hr style="margin: 8px 0;">
        <p style="font-size: 10px; color: #666;">Circle size = activity level</p>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    # Add title
    title_html = f"""
    <div style="position: fixed; top: 10px; left: 50px; z-index: 1000;
                background-color: white; padding: 15px 25px; border: 2px solid #333;
                border-radius: 8px; box-shadow: 2px 2px 5px rgba(0,0,0,0.3);">
        <h2 style="margin: 0; color: #1a1a2e;">Europe Threat Map</h2>
        <p style="margin: 5px 0 0 0; font-size: 0.9em; color: #666;">
            Cyber Threats & Narrative Activity by Country
        </p>
        <p style="margin: 3px 0 0 0; font-size: 0.8em; color: #999;">
            Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')} |
            {len(country_data)} countries
        </p>
    </div>
    """
    m.get_root().html.add_child(folium.Element(title_html))

    # Add layer control
    folium.LayerControl().add_to(m)

    # Save map
    if output_filename is None:
        output_filename = f"europe_threat_map_{datetime.now().strftime('%Y-%m-%d')}.html"

    output_path = OUTPUT_DIR / "reports" / output_filename
    output_path.parent.mkdir(parents=True, exist_ok=True)

    m.save(str(output_path))
    print(f"Europe threat map saved to: {output_path}")

    return str(output_path)


def generate_targeted_threat_map(
    days_back: int = 30,
    output_filename: str = None
) -> str:
    """
    Generate a map showing cyber threats by TARGET country (where detected),
    with attribution information showing threat origin.

    Each dot represents threats DETECTED IN that country.
    Labels show: threat type, origin attribution, confidence level.

    Returns:
        Path to generated HTML file
    """
    try:
        import folium
        from folium.plugins import MarkerCluster
    except ImportError:
        print("Folium not installed. Install with: pip install folium")
        return None

    import sqlite3
    import json
    from collections import defaultdict

    # Connect to database
    db_path = Path(__file__).parent.parent / 'data' / 'narrative_mapper.db'
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    # Aggregate threats by TARGET country
    country_threats = defaultdict(lambda: {
        'total_threats': 0,
        'attributed': 0,
        'unattributed': 0,
        'by_type': defaultdict(int),
        'by_origin': defaultdict(int),
        'by_actor': defaultdict(int),
        'details': []
    })

    print("Querying cyber events by target country...")
    cursor = conn.execute('''
        SELECT e.id, e.country, e.summary, e.severity, e.event_date,
               c.attack_type, c.attributed_actor, c.attribution_confidence,
               c.source_countries, c.target_sector, c.impact_description,
               e.source_url, e.source_name
        FROM events e
        JOIN cyber_events c ON e.id = c.event_id
        WHERE e.event_type = 'cyber'
          AND e.country IS NOT NULL
          AND e.country != ''
        ORDER BY e.event_date DESC
        LIMIT 500
    ''')

    for row in cursor:
        target_country = row['country']

        # Normalize UK/GB
        if target_country == 'UK':
            target_country = 'GB'

        if target_country not in EUROPE_COUNTRIES:
            continue

        attack_type = row['attack_type'] or 'unknown'
        actor = row['attributed_actor']
        confidence = row['attribution_confidence'] or 'unattributed'
        severity = row['severity'] or 2

        # Parse source countries
        origin_countries = []
        if row['source_countries']:
            try:
                origin_countries = json.loads(row['source_countries'])
            except:
                pass

        origin = origin_countries[0] if origin_countries else 'Unknown'

        # Determine if attributed
        is_attributed = (
            actor is not None and
            confidence not in ['unattributed', 'low', None, '']
        )

        # Update aggregations
        data = country_threats[target_country]
        data['total_threats'] += 1
        data['by_type'][attack_type] += 1
        data['by_origin'][origin] += 1

        if is_attributed:
            data['attributed'] += 1
            data['by_actor'][actor] += 1
        else:
            data['unattributed'] += 1

        # Store detail (limit to 10 per country)
        if len(data['details']) < 10:
            data['details'].append({
                'date': row['event_date'],
                'type': attack_type,
                'actor': actor,
                'confidence': confidence,
                'origin': origin,
                'severity': severity,
                'summary': (row['summary'] or '')[:150],
                'sector': row['target_sector'],
                'source_url': row['source_url'],
                'source_name': row['source_name']
            })

    conn.close()

    if not country_threats:
        print("No threats with target country data found")
        print("Run GreyNoise collection first to populate target country data")
        return None

    print(f"Found threats targeting {len(country_threats)} countries")

    # Create map centered on Europe
    m = folium.Map(
        location=[54.0, 15.0],
        zoom_start=4,
        tiles='cartodbpositron'
    )

    # Add threat markers for each target country
    for country_code, data in country_threats.items():
        if country_code not in EUROPE_COUNTRIES:
            continue

        country_info = EUROPE_COUNTRIES[country_code]
        lat = country_info['lat']
        lon = country_info['lon']
        name = country_info['name']

        total = data['total_threats']
        attributed = data['attributed']
        unattributed = data['unattributed']

        # Size based on threat volume
        size = min(10 + total * 1.5, 35)

        # Color based on attribution ratio
        attr_ratio = attributed / total if total > 0 else 0
        if attr_ratio >= 0.5:
            color = 'darkred'  # Mostly attributed - higher concern
        elif attr_ratio > 0:
            color = 'red'      # Some attributed
        else:
            color = 'orange'   # All unattributed

        # Build threat type breakdown
        type_breakdown = ''
        for ttype, count in sorted(data['by_type'].items(), key=lambda x: -x[1])[:5]:
            type_breakdown += f"<li>{ttype.replace('_', ' ').title()}: {count}</li>"

        # Build origin breakdown
        origin_breakdown = ''
        for origin, count in sorted(data['by_origin'].items(), key=lambda x: -x[1])[:5]:
            origin_name = EUROPE_COUNTRIES.get(origin, {}).get('name', origin)
            origin_breakdown += f"<li>{origin_name}: {count}</li>"

        # Build actor list
        actor_list = ''
        for actor, count in sorted(data['by_actor'].items(), key=lambda x: -x[1])[:5]:
            actor_list += f"<li>{actor}: {count}</li>"

        # Build recent threats list
        recent_threats = ''
        for detail in data['details'][:5]:
            conf_badge = ''
            if detail['confidence'] in ['high', 'medium']:
                conf_badge = f'<span style="background: #d4edda; padding: 1px 4px; border-radius: 3px; font-size: 0.8em;">{detail["confidence"]}</span>'
            elif detail['confidence'] == 'unattributed':
                conf_badge = '<span style="background: #fff3cd; padding: 1px 4px; border-radius: 3px; font-size: 0.8em;">unattributed</span>'
            else:
                conf_badge = f'<span style="background: #f8d7da; padding: 1px 4px; border-radius: 3px; font-size: 0.8em;">{detail["confidence"] or "low"}</span>'

            actor_str = detail['actor'] or 'Unknown actor'
            origin_str = EUROPE_COUNTRIES.get(detail['origin'], {}).get('name', detail['origin'])

            source_line = ''
            if detail.get('source_url'):
                source_label = detail.get('source_name') or 'Source'
                source_line = f'<div style="font-size: 0.8em;"><a href="{detail["source_url"]}" target="_blank" rel="noopener noreferrer" style="color: #0366d6; text-decoration: none;">Source: {source_label} &#8599;</a></div>'
            elif detail.get('source_name'):
                source_line = f'<div style="font-size: 0.8em; color: #666;">Source: {detail["source_name"]}</div>'

            recent_threats += f"""
            <div style="border-left: 3px solid #666; padding-left: 8px; margin: 5px 0;">
                <div><b>{detail['type'].replace('_', ' ').title()}</b> {conf_badge}</div>
                <div style="font-size: 0.85em;">Origin: {origin_str} | Actor: {actor_str}</div>
                <div style="font-size: 0.8em; color: #666;">{detail['date']}</div>
                {source_line}
            </div>
            """

        # Build popup HTML
        popup_html = f"""
        <div style="width: 400px; max-height: 500px; overflow-y: auto;">
            <h3 style="margin: 0 0 5px 0; color: #1a1a2e;">
                Threats Detected in {name}
            </h3>
            <p style="margin: 0 0 10px 0; color: #666; font-size: 0.9em;">
                Target country for {total} cyber threats
            </p>

            <div style="display: flex; gap: 10px; margin-bottom: 10px;">
                <div style="background: #f8d7da; padding: 8px; border-radius: 5px; flex: 1; text-align: center;">
                    <div style="font-size: 1.5em; font-weight: bold;">{attributed}</div>
                    <div style="font-size: 0.8em;">Attributed</div>
                </div>
                <div style="background: #fff3cd; padding: 8px; border-radius: 5px; flex: 1; text-align: center;">
                    <div style="font-size: 1.5em; font-weight: bold;">{unattributed}</div>
                    <div style="font-size: 0.8em;">Unattributed</div>
                </div>
            </div>

            <div style="background: #f0f0f0; padding: 8px; border-radius: 5px; margin-bottom: 10px;">
                <h4 style="margin: 0 0 5px 0;">Threat Types</h4>
                <ul style="margin: 0; padding-left: 20px; font-size: 0.9em;">
                    {type_breakdown}
                </ul>
            </div>

            <div style="background: #e6f3ff; padding: 8px; border-radius: 5px; margin-bottom: 10px;">
                <h4 style="margin: 0 0 5px 0;">Origin Countries</h4>
                <ul style="margin: 0; padding-left: 20px; font-size: 0.9em;">
                    {origin_breakdown}
                </ul>
            </div>

            {f'''
            <div style="background: #ffe6e6; padding: 8px; border-radius: 5px; margin-bottom: 10px;">
                <h4 style="margin: 0 0 5px 0;">Attributed Actors</h4>
                <ul style="margin: 0; padding-left: 20px; font-size: 0.9em;">
                    {actor_list}
                </ul>
            </div>
            ''' if actor_list else ''}

            <div style="border-top: 1px solid #ccc; padding-top: 10px;">
                <h4 style="margin: 0 0 5px 0;">Recent Threats</h4>
                {recent_threats}
            </div>
        </div>
        """

        # Create tooltip
        top_origin = max(data['by_origin'].items(), key=lambda x: x[1])[0] if data['by_origin'] else 'Unknown'
        top_origin_name = EUROPE_COUNTRIES.get(top_origin, {}).get('name', top_origin)
        tooltip = f"{name}: {total} threats (top origin: {top_origin_name})"

        # Add circle marker
        folium.CircleMarker(
            location=[lat, lon],
            radius=size,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.6,
            popup=folium.Popup(popup_html, max_width=450),
            tooltip=tooltip
        ).add_to(m)

        # Add country label
        folium.Marker(
            location=[lat, lon],
            icon=folium.DivIcon(
                html=f'<div style="font-size: 10px; font-weight: bold; color: #333; text-shadow: 1px 1px white;">{country_code}</div>',
                icon_size=(30, 15),
                icon_anchor=(15, 7)
            )
        ).add_to(m)

    # Add sensitive sites layer
    sensitive_group = folium.FeatureGroup(name='Sensitive Sites', show=True)
    for site in SENSITIVE_SITES:
        folium.Marker(
            location=[site['lat'], site['lon']],
            icon=folium.Icon(color='darkblue', icon='warning-sign', prefix='glyphicon'),
            popup=f"<b>{site['name']}</b><br>Type: {site['type']}",
            tooltip=site['name']
        ).add_to(sensitive_group)
    sensitive_group.add_to(m)

    # Add legend
    legend_html = """
    <div style="position: fixed; bottom: 50px; left: 50px; z-index: 1000;
                background-color: white; padding: 15px; border: 2px solid #333;
                border-radius: 8px; font-size: 12px; box-shadow: 2px 2px 5px rgba(0,0,0,0.3);">
        <h4 style="margin: 0 0 10px 0;">Cyber Threats by Target</h4>
        <p style="margin: 3px 0;"><span style="color: darkred; font-size: 16px;">●</span> Mostly Attributed (≥50%)</p>
        <p style="margin: 3px 0;"><span style="color: red; font-size: 16px;">●</span> Some Attributed</p>
        <p style="margin: 3px 0;"><span style="color: orange; font-size: 16px;">●</span> Unattributed</p>
        <hr style="margin: 8px 0;">
        <p style="margin: 3px 0;"><span style="color: darkblue;">▲</span> Sensitive Site</p>
        <hr style="margin: 8px 0;">
        <p style="font-size: 10px; color: #666;">Circle size = threat volume</p>
        <p style="font-size: 10px; color: #666;">Click for details + attribution</p>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    # Add title
    total_threats = sum(d['total_threats'] for d in country_threats.values())
    total_attributed = sum(d['attributed'] for d in country_threats.values())

    title_html = f"""
    <div style="position: fixed; top: 10px; left: 50px; z-index: 1000;
                background-color: white; padding: 15px 25px; border: 2px solid #333;
                border-radius: 8px; box-shadow: 2px 2px 5px rgba(0,0,0,0.3);">
        <h2 style="margin: 0; color: #1a1a2e;">Cyber Threats by Target Country</h2>
        <p style="margin: 5px 0 0 0; font-size: 0.9em; color: #666;">
            Showing where threats are detected, with origin attribution
        </p>
        <p style="margin: 3px 0 0 0; font-size: 0.8em; color: #999;">
            {total_threats} threats | {total_attributed} attributed |
            {len(country_threats)} countries |
            Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}
        </p>
    </div>
    """
    m.get_root().html.add_child(folium.Element(title_html))

    # Add layer control
    folium.LayerControl().add_to(m)

    # Save map
    if output_filename is None:
        output_filename = f"targeted_threat_map_{datetime.now().strftime('%Y-%m-%d')}.html"

    output_path = OUTPUT_DIR / "reports" / output_filename
    output_path.parent.mkdir(parents=True, exist_ok=True)

    m.save(str(output_path))
    print(f"Targeted threat map saved to: {output_path}")

    return str(output_path)


def generate_drone_sightings_map(
    days_back: int = 90,
    show_proximity_rings: bool = True,
    output_filename: str = None
) -> str:
    """
    Generate a dedicated drone sightings map with enhanced details.

    Features:
    - Proximity visualization to sensitive sites (rings showing distance)
    - Attribution indicators (known origin vs unknown)
    - Potential shadow fleet vessel launch correlation
    - Flight pattern and drone type information
    - Official response status

    Args:
        days_back: Show drone events from last N days
        show_proximity_rings: Show distance rings around sensitive sites
        output_filename: Custom filename

    Returns:
        Path to generated HTML file
    """
    try:
        import folium
        from folium.plugins import MarkerCluster
    except ImportError:
        print("Folium not installed. Install with: pip install folium")
        return None

    import sqlite3
    import json
    import math

    # Connect to database
    db_path = Path(__file__).parent.parent / 'data' / 'narrative_mapper.db'
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    # Query drone events with their specific details
    print("Querying drone sightings...")
    cursor = conn.execute('''
        SELECT e.id, e.event_date, e.event_time, e.location_text,
               e.latitude, e.longitude, e.country, e.region,
               e.severity, e.confidence, e.summary, e.source_name,
               d.drone_type, d.estimated_size, d.flight_pattern,
               d.duration_minutes, d.altitude_feet,
               d.nearest_sensitive_site, d.site_type, d.distance_km,
               d.official_response, d.scramble_occurred, d.notam_issued
        FROM events e
        JOIN drone_events d ON e.id = d.event_id
        WHERE e.event_type = 'drone'
          AND e.event_date >= DATE('now', ?)
        ORDER BY e.event_date DESC, e.severity DESC
    ''', (f'-{days_back} days',))

    drone_events = [dict(row) for row in cursor.fetchall()]

    # Also look for shadow fleet events that could be launch platforms
    # (vessels in same geographic area around same time)
    print("Checking for potential shadow fleet launch correlations...")
    shadow_fleet_nearby = {}

    for drone in drone_events:
        if drone.get('latitude') and drone.get('longitude'):
            # Look for shadow fleet vessels within 50km and +/- 3 days
            cursor.execute('''
                SELECT e.id, e.event_date, e.location_text, e.latitude, e.longitude,
                       s.vessel_name, s.vessel_flag, s.vessel_type, s.ais_status
                FROM events e
                JOIN shadow_fleet_events s ON e.id = s.event_id
                WHERE e.event_type = 'shadow_fleet'
                  AND e.latitude BETWEEN ? AND ?
                  AND e.longitude BETWEEN ? AND ?
                  AND e.event_date BETWEEN DATE(?, '-3 days') AND DATE(?, '+3 days')
            ''', (
                drone['latitude'] - 0.5, drone['latitude'] + 0.5,  # ~50km
                drone['longitude'] - 0.8, drone['longitude'] + 0.8,
                drone['event_date'], drone['event_date']
            ))

            nearby_vessels = [dict(row) for row in cursor.fetchall()]
            if nearby_vessels:
                shadow_fleet_nearby[drone['id']] = nearby_vessels

    conn.close()

    if not drone_events:
        print("No drone sightings found in database")
        print("Run event collection or manually add drone events first")
        return None

    print(f"Found {len(drone_events)} drone sightings")
    if shadow_fleet_nearby:
        print(f"Found {len(shadow_fleet_nearby)} potential shadow fleet correlations")

    # Filter to events with coordinates
    valid_events = [e for e in drone_events if e.get('latitude') and e.get('longitude')]
    if not valid_events:
        print("No drone events with valid coordinates")
        return None

    # Calculate map center
    center_lat = sum(e['latitude'] for e in valid_events) / len(valid_events)
    center_lon = sum(e['longitude'] for e in valid_events) / len(valid_events)

    # Create map - use darker tile for better contrast
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=6,
        tiles='cartodbdark_matter'
    )

    # Add sensitive sites layer with optional proximity rings
    sensitive_group = folium.FeatureGroup(name='Sensitive Sites', show=True)

    # Extended sensitive sites list for drone context
    DRONE_SENSITIVE_SITES = SENSITIVE_SITES + [
        {'name': 'RAF Feltwell', 'lat': 52.525, 'lon': 0.511, 'type': 'military'},
        {'name': 'RAF Fairford', 'lat': 51.682, 'lon': -1.790, 'type': 'military'},
        {'name': 'RAF Brize Norton', 'lat': 51.750, 'lon': -1.584, 'type': 'military'},
        {'name': 'RAF Waddington', 'lat': 53.166, 'lon': -0.523, 'type': 'military'},
        {'name': 'Sizewell B', 'lat': 52.213, 'lon': 1.619, 'type': 'nuclear'},
        {'name': 'Heysham Nuclear', 'lat': 54.029, 'lon': -2.915, 'type': 'nuclear'},
        {'name': 'Hartlepool Nuclear', 'lat': 54.635, 'lon': -1.180, 'type': 'nuclear'},
        {'name': 'Drax Power Station', 'lat': 53.737, 'lon': -0.999, 'type': 'power'},
        {'name': 'Heathrow Airport', 'lat': 51.470, 'lon': -0.454, 'type': 'airport'},
        {'name': 'Gatwick Airport', 'lat': 51.148, 'lon': -0.190, 'type': 'airport'},
        {'name': 'Stansted Airport', 'lat': 51.885, 'lon': 0.235, 'type': 'airport'},
    ]

    site_colors = {
        'military': 'red',
        'naval': 'darkblue',
        'nuclear': 'orange',
        'intelligence': 'purple',
        'power': 'yellow',
        'airport': 'lightblue',
        'cable_landing': 'green',
    }

    for site in DRONE_SENSITIVE_SITES:
        site_color = site_colors.get(site['type'], 'gray')

        # Add site marker
        folium.Marker(
            location=[site['lat'], site['lon']],
            icon=folium.Icon(color='darkred', icon='warning-sign', prefix='glyphicon'),
            popup=f"<b>{site['name']}</b><br>Type: {site['type'].replace('_', ' ').title()}",
            tooltip=f"⚠ {site['name']}"
        ).add_to(sensitive_group)

        # Add proximity rings if enabled
        if show_proximity_rings:
            # 5km ring (red - critical)
            folium.Circle(
                location=[site['lat'], site['lon']],
                radius=5000,
                color='red',
                fill=False,
                weight=1,
                opacity=0.5,
                dash_array='5,5',
                tooltip=f"{site['name']} - 5km zone"
            ).add_to(sensitive_group)

            # 10km ring (orange - warning)
            folium.Circle(
                location=[site['lat'], site['lon']],
                radius=10000,
                color='orange',
                fill=False,
                weight=1,
                opacity=0.3,
                dash_array='10,5',
            ).add_to(sensitive_group)

    sensitive_group.add_to(m)

    # Drone type icons and colors
    DRONE_TYPE_COLORS = {
        'fixed_wing': '#e74c3c',      # Red - potentially military/sophisticated
        'multirotor': '#3498db',       # Blue - common consumer/commercial
        'suspected_military': '#8e44ad', # Purple - suspected state actor
        'unknown': '#95a5a6',          # Gray - unidentified
    }

    FLIGHT_PATTERN_ICONS = {
        'surveillance': '👁',
        'circling': '🔄',
        'hovering': '⏸',
        'transit': '➡',
    }

    # Create drone sightings layer
    drone_group = folium.FeatureGroup(name='Drone Sightings', show=True)

    # Attributed vs unattributed groups for filtering
    attributed_group = folium.FeatureGroup(name='Potential Attribution', show=True)
    unattributed_group = folium.FeatureGroup(name='Unattributed Sightings', show=True)

    for event in valid_events:
        lat = event['latitude']
        lon = event['longitude']
        event_id = event['id']

        # Determine if attributed (has shadow fleet correlation or other indicators)
        has_attribution = event_id in shadow_fleet_nearby
        nearby_vessels = shadow_fleet_nearby.get(event_id, [])

        # Color based on drone type
        drone_type = event.get('drone_type') or 'unknown'
        color = DRONE_TYPE_COLORS.get(drone_type, '#95a5a6')

        # Size based on severity
        severity = event.get('severity', 1)
        size = 6 + (severity * 3)

        # Flight pattern icon
        flight_pattern = event.get('flight_pattern') or 'unknown'
        pattern_icon = FLIGHT_PATTERN_ICONS.get(flight_pattern, '?')

        # Build vessel correlation section
        vessel_html = ''
        if nearby_vessels:
            vessel_html = '''
            <div style="background: #ffe6e6; padding: 8px; border-radius: 5px; margin-top: 10px; border-left: 3px solid red;">
                <h4 style="margin: 0 0 5px 0; color: #c0392b;">⚓ Potential Launch Platform(s)</h4>
            '''
            for vessel in nearby_vessels[:3]:
                v_name = vessel.get('vessel_name') or 'Unknown vessel'
                v_flag = vessel.get('vessel_flag') or '??'
                v_type = vessel.get('vessel_type') or 'unknown'
                v_ais = vessel.get('ais_status') or 'unknown'
                v_date = vessel.get('event_date') or ''

                ais_badge = ''
                if v_ais in ['off', 'spoofing_suspected', 'gap']:
                    ais_badge = f'<span style="background: #e74c3c; color: white; padding: 1px 4px; border-radius: 3px; font-size: 0.8em;">AIS {v_ais}</span>'

                vessel_html += f'''
                <div style="margin: 5px 0; padding: 5px; background: white; border-radius: 3px;">
                    <div><b>{v_name}</b> ({v_flag}) {ais_badge}</div>
                    <div style="font-size: 0.85em; color: #666;">Type: {v_type} | Seen: {v_date}</div>
                </div>
                '''
            vessel_html += '</div>'

        # Build popup content
        sensitive_site = event.get('nearest_sensitive_site')
        distance_km = event.get('distance_km')
        site_type = event.get('site_type')

        proximity_html = ''
        if sensitive_site and distance_km is not None:
            proximity_color = '#e74c3c' if distance_km < 5 else '#f39c12' if distance_km < 10 else '#27ae60'
            proximity_html = f'''
            <div style="background: #f0f0f0; padding: 8px; border-radius: 5px; margin-top: 10px;">
                <h4 style="margin: 0 0 5px 0;">📍 Nearest Sensitive Site</h4>
                <div style="font-size: 1.1em;"><b>{sensitive_site}</b></div>
                <div>Type: {(site_type or 'unknown').replace('_', ' ').title()}</div>
                <div style="color: {proximity_color}; font-weight: bold;">
                    Distance: {distance_km:.1f} km
                    {' ⚠️ CRITICAL' if distance_km < 5 else ' ⚠ WARNING' if distance_km < 10 else ''}
                </div>
            </div>
            '''

        # Official response section
        response_html = ''
        official_response = event.get('official_response')
        scramble = event.get('scramble_occurred')
        notam = event.get('notam_issued')

        if official_response or scramble or notam:
            response_items = []
            if official_response:
                response_items.append(f"Response: {official_response.replace('_', ' ').title()}")
            if scramble:
                response_items.append("✈️ Aircraft scrambled")
            if notam:
                response_items.append("📋 NOTAM issued")

            response_html = f'''
            <div style="background: #e8f4f8; padding: 8px; border-radius: 5px; margin-top: 10px;">
                <h4 style="margin: 0 0 5px 0;">🏛 Official Response</h4>
                {'<br>'.join(response_items)}
            </div>
            '''

        popup_html = f'''
        <div style="width: 350px; max-height: 500px; overflow-y: auto;">
            <h3 style="margin: 0 0 5px 0; color: #2c3e50;">
                {pattern_icon} Drone Sighting
                {'<span style="background: #e74c3c; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.7em; margin-left: 10px;">ATTRIBUTED</span>' if has_attribution else ''}
            </h3>

            <div style="display: flex; gap: 10px; margin: 10px 0;">
                <div style="background: #ecf0f1; padding: 8px; border-radius: 5px; flex: 1; text-align: center;">
                    <div style="font-size: 0.8em; color: #666;">Date</div>
                    <div style="font-weight: bold;">{event.get('event_date', 'Unknown')}</div>
                    <div style="font-size: 0.9em;">{event.get('event_time') or ''}</div>
                </div>
                <div style="background: #ecf0f1; padding: 8px; border-radius: 5px; flex: 1; text-align: center;">
                    <div style="font-size: 0.8em; color: #666;">Severity</div>
                    <div style="font-weight: bold; color: {'#e74c3c' if severity >= 4 else '#f39c12' if severity >= 2 else '#27ae60'};">
                        {'●' * severity}{'○' * (5-severity)} ({severity}/5)
                    </div>
                </div>
            </div>

            <div style="margin: 10px 0;">
                <p style="margin: 3px 0;"><b>Location:</b> {event.get('location_text') or 'Unknown'}</p>
                <p style="margin: 3px 0;"><b>Country:</b> {event.get('country') or 'Unknown'}</p>
            </div>

            <div style="background: #f8f9fa; padding: 8px; border-radius: 5px;">
                <h4 style="margin: 0 0 5px 0;">🛸 Drone Characteristics</h4>
                <p style="margin: 3px 0;"><b>Type:</b> {(drone_type or 'unknown').replace('_', ' ').title()}</p>
                <p style="margin: 3px 0;"><b>Size:</b> {(event.get('estimated_size') or 'unknown').title()}</p>
                <p style="margin: 3px 0;"><b>Flight Pattern:</b> {flight_pattern.replace('_', ' ').title()}</p>
                {f"<p style='margin: 3px 0;'><b>Duration:</b> {event.get('duration_minutes')} minutes</p>" if event.get('duration_minutes') else ''}
                {f"<p style='margin: 3px 0;'><b>Altitude:</b> {event.get('altitude_feet')} ft</p>" if event.get('altitude_feet') else ''}
            </div>

            {proximity_html}
            {vessel_html}
            {response_html}

            <div style="margin-top: 10px; padding-top: 10px; border-top: 1px solid #ddd;">
                <p style="font-size: 0.9em; color: #666;"><b>Summary:</b> {event.get('summary') or 'No summary available'}</p>
                <p style="font-size: 0.8em; color: #999;">Source: {event.get('source_name') or 'Unknown'}</p>
            </div>
        </div>
        '''

        # Create marker
        marker = folium.CircleMarker(
            location=[lat, lon],
            radius=size,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.8,
            popup=folium.Popup(popup_html, max_width=400),
            tooltip=f"🛸 {event.get('location_text', 'Drone sighting')} ({event.get('event_date')})"
        )

        # Add to appropriate group
        if has_attribution:
            marker.add_to(attributed_group)
            # Add pulsing ring for attributed sightings
            folium.CircleMarker(
                location=[lat, lon],
                radius=size + 6,
                color='#e74c3c',
                fill=False,
                weight=2,
                opacity=0.6,
                dash_array='5,5'
            ).add_to(attributed_group)
        else:
            marker.add_to(unattributed_group)

    attributed_group.add_to(m)
    unattributed_group.add_to(m)

    # Add legend
    legend_html = f"""
    <div style="position: fixed; bottom: 50px; left: 50px; z-index: 1000;
                background-color: rgba(30, 30, 30, 0.95); padding: 15px; border: 1px solid #444;
                border-radius: 8px; font-size: 12px; color: white; box-shadow: 2px 2px 10px rgba(0,0,0,0.5);">
        <h4 style="margin: 0 0 10px 0; color: #ecf0f1;">🛸 Drone Sightings</h4>

        <div style="margin-bottom: 8px;">
            <div style="font-weight: bold; margin-bottom: 3px;">Drone Type:</div>
            <p style="margin: 2px 0;"><span style="color: #e74c3c;">●</span> Fixed Wing</p>
            <p style="margin: 2px 0;"><span style="color: #8e44ad;">●</span> Suspected Military</p>
            <p style="margin: 2px 0;"><span style="color: #3498db;">●</span> Multirotor</p>
            <p style="margin: 2px 0;"><span style="color: #95a5a6;">●</span> Unknown</p>
        </div>

        <hr style="border-color: #444; margin: 8px 0;">

        <div style="margin-bottom: 8px;">
            <div style="font-weight: bold; margin-bottom: 3px;">Attribution:</div>
            <p style="margin: 2px 0;"><span style="color: #e74c3c;">◯</span> Dashed ring = Potential attribution</p>
            <p style="margin: 2px 0; font-size: 0.9em; color: #aaa;">(Shadow fleet vessel nearby)</p>
        </div>

        <hr style="border-color: #444; margin: 8px 0;">

        <div>
            <div style="font-weight: bold; margin-bottom: 3px;">Proximity Zones:</div>
            <p style="margin: 2px 0;"><span style="color: red;">- -</span> 5km (Critical)</p>
            <p style="margin: 2px 0;"><span style="color: orange;">- -</span> 10km (Warning)</p>
        </div>

        <hr style="border-color: #444; margin: 8px 0;">

        <p style="margin: 2px 0;"><span style="color: darkred;">▲</span> Sensitive Site</p>

        <p style="font-size: 10px; color: #888; margin-top: 8px;">
            Circle size = severity level
        </p>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    # Add title with stats
    attributed_count = len(shadow_fleet_nearby)
    high_severity = len([e for e in valid_events if e.get('severity', 0) >= 4])

    title_html = f"""
    <div style="position: fixed; top: 10px; left: 50px; z-index: 1000;
                background-color: rgba(30, 30, 30, 0.95); padding: 15px 25px; border: 1px solid #444;
                border-radius: 8px; box-shadow: 2px 2px 10px rgba(0,0,0,0.5); color: white;">
        <h2 style="margin: 0; color: #ecf0f1;">🛸 Drone Sightings Intelligence Map</h2>
        <p style="margin: 5px 0 0 0; font-size: 0.9em; color: #bdc3c7;">
            Proximity to sensitive sites | Attribution analysis | Shadow fleet correlation
        </p>
        <div style="display: flex; gap: 20px; margin-top: 10px;">
            <div style="text-align: center;">
                <div style="font-size: 1.5em; font-weight: bold; color: #3498db;">{len(valid_events)}</div>
                <div style="font-size: 0.8em; color: #aaa;">Total Sightings</div>
            </div>
            <div style="text-align: center;">
                <div style="font-size: 1.5em; font-weight: bold; color: #e74c3c;">{attributed_count}</div>
                <div style="font-size: 0.8em; color: #aaa;">With Attribution</div>
            </div>
            <div style="text-align: center;">
                <div style="font-size: 1.5em; font-weight: bold; color: #f39c12;">{high_severity}</div>
                <div style="font-size: 0.8em; color: #aaa;">High Severity</div>
            </div>
        </div>
        <p style="margin: 8px 0 0 0; font-size: 0.75em; color: #666;">
            Last {days_back} days | Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}
        </p>
    </div>
    """
    m.get_root().html.add_child(folium.Element(title_html))

    # Add layer control
    folium.LayerControl(collapsed=False).add_to(m)

    # Save map
    if output_filename is None:
        output_filename = f"drone_sightings_map_{datetime.now().strftime('%Y-%m-%d')}.html"

    output_path = OUTPUT_DIR / "reports" / output_filename
    output_path.parent.mkdir(parents=True, exist_ok=True)

    m.save(str(output_path))
    print(f"Drone sightings map saved to: {output_path}")

    return str(output_path)


# =========================================================================
# HTML-returning variants for web dashboard iframe embedding
# =========================================================================

def _build_drone_sightings_map(days_back: int = 90, show_proximity_rings: bool = True):
    """Build the drone sightings Folium map object (without saving to file).
    Returns the Folium map object or None."""
    try:
        import folium
        from folium.plugins import MarkerCluster
    except ImportError:
        return None

    import sqlite3
    import json
    import math

    db_path = Path(__file__).parent.parent / 'data' / 'narrative_mapper.db'
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    cursor = conn.execute('''
        SELECT e.id, e.event_date, e.event_time, e.location_text,
               e.latitude, e.longitude, e.country, e.region,
               e.severity, e.confidence, e.summary, e.source_name,
               d.drone_type, d.estimated_size, d.flight_pattern,
               d.duration_minutes, d.altitude_feet,
               d.nearest_sensitive_site, d.site_type, d.distance_km,
               d.official_response, d.scramble_occurred, d.notam_issued
        FROM events e
        JOIN drone_events d ON e.id = d.event_id
        WHERE e.event_type = 'drone'
          AND e.event_date >= DATE('now', ?)
        ORDER BY e.event_date DESC, e.severity DESC
    ''', (f'-{days_back} days',))

    drone_events = [dict(row) for row in cursor.fetchall()]

    # Check for shadow fleet launch correlations
    shadow_fleet_nearby = {}
    for drone in drone_events:
        if drone.get('latitude') and drone.get('longitude'):
            cursor2 = conn.execute('''
                SELECT e.id, e.event_date, e.location_text, e.latitude, e.longitude,
                       s.vessel_name, s.vessel_flag, s.vessel_type, s.ais_status
                FROM events e
                JOIN shadow_fleet_events s ON e.id = s.event_id
                WHERE e.event_type = 'shadow_fleet'
                  AND e.latitude BETWEEN ? AND ?
                  AND e.longitude BETWEEN ? AND ?
                  AND e.event_date BETWEEN DATE(?, '-3 days') AND DATE(?, '+3 days')
            ''', (
                drone['latitude'] - 0.5, drone['latitude'] + 0.5,
                drone['longitude'] - 0.8, drone['longitude'] + 0.8,
                drone['event_date'], drone['event_date']
            ))
            nearby_vessels = [dict(row) for row in cursor2.fetchall()]
            if nearby_vessels:
                shadow_fleet_nearby[drone['id']] = nearby_vessels

    conn.close()

    valid_events = [e for e in drone_events if e.get('latitude') and e.get('longitude')]
    if not valid_events:
        # Return empty map centered on Europe
        m = folium.Map(location=[54.0, 10.0], zoom_start=4, tiles='cartodbdark_matter')
        title_html = '''<div style="position: fixed; top: 10px; left: 50px; z-index: 1000;
                    background-color: rgba(0,0,0,0.8); color: white; padding: 10px 20px;
                    border-radius: 5px;">
            <h3 style="margin: 0;">Drone Sightings Intelligence Map</h3>
            <p style="margin: 5px 0 0 0; font-size: 0.9em;">No drone events found. Run event extraction first.</p>
        </div>'''
        m.get_root().html.add_child(folium.Element(title_html))
        return m

    center_lat = sum(e['latitude'] for e in valid_events) / len(valid_events)
    center_lon = sum(e['longitude'] for e in valid_events) / len(valid_events)

    m = folium.Map(location=[center_lat, center_lon], zoom_start=6, tiles='cartodbdark_matter')

    # Sensitive sites with proximity rings
    sensitive_group = folium.FeatureGroup(name='Sensitive Sites', show=True)
    DRONE_SENSITIVE_SITES = SENSITIVE_SITES + [
        {'name': 'RAF Feltwell', 'lat': 52.525, 'lon': 0.511, 'type': 'military'},
        {'name': 'RAF Fairford', 'lat': 51.682, 'lon': -1.790, 'type': 'military'},
        {'name': 'RAF Brize Norton', 'lat': 51.750, 'lon': -1.584, 'type': 'military'},
        {'name': 'RAF Waddington', 'lat': 53.166, 'lon': -0.523, 'type': 'military'},
        {'name': 'Sizewell B', 'lat': 52.213, 'lon': 1.619, 'type': 'nuclear'},
        {'name': 'Heysham Nuclear', 'lat': 54.029, 'lon': -2.915, 'type': 'nuclear'},
        {'name': 'Drax Power Station', 'lat': 53.737, 'lon': -0.999, 'type': 'power'},
    ]

    for site in DRONE_SENSITIVE_SITES:
        folium.Marker(
            location=[site['lat'], site['lon']],
            icon=folium.Icon(color='darkred', icon='warning-sign', prefix='glyphicon'),
            popup=f"<b>{site['name']}</b><br>Type: {site['type'].replace('_', ' ').title()}",
            tooltip=f"Sensitive: {site['name']}"
        ).add_to(sensitive_group)

        if show_proximity_rings:
            folium.Circle(location=[site['lat'], site['lon']], radius=5000,
                         color='red', fill=False, weight=1, opacity=0.5, dash_array='5,5').add_to(sensitive_group)
            folium.Circle(location=[site['lat'], site['lon']], radius=10000,
                         color='orange', fill=False, weight=1, opacity=0.3, dash_array='10,5').add_to(sensitive_group)

    sensitive_group.add_to(m)

    DRONE_TYPE_COLORS = {
        'fixed_wing': '#e74c3c', 'multirotor': '#3498db',
        'suspected_military': '#8e44ad', 'unknown': '#95a5a6',
    }

    drone_group = folium.FeatureGroup(name='Drone Sightings', show=True)

    for event in valid_events:
        drone_type = event.get('drone_type') or 'unknown'
        color = DRONE_TYPE_COLORS.get(drone_type, '#95a5a6')
        severity = event.get('severity', 1)
        size = 6 + (severity * 3)
        has_attribution = event['id'] in shadow_fleet_nearby
        nearby_vessels = shadow_fleet_nearby.get(event['id'], [])

        vessel_html = ''
        if nearby_vessels:
            vessel_html = '<div style="background: #ffe6e6; padding: 8px; border-radius: 5px; margin-top: 10px; border-left: 3px solid red;"><h4 style="margin:0 0 5px 0; color:#c0392b;">Potential Launch Platform(s)</h4>'
            for v in nearby_vessels[:3]:
                v_ais = v.get('ais_status') or 'unknown'
                ais_badge = f'<span style="background:#e74c3c;color:white;padding:1px 4px;border-radius:3px;font-size:0.8em;">AIS {v_ais}</span>' if v_ais in ['off', 'spoofing_suspected', 'gap'] else ''
                vessel_html += f'<div style="margin:5px 0;padding:5px;background:white;border-radius:3px;"><b>{v.get("vessel_name","Unknown")}</b> ({v.get("vessel_flag","??")}) {ais_badge}<br><span style="font-size:0.85em;color:#666;">Type: {v.get("vessel_type","?")} | Seen: {v.get("event_date","")}</span></div>'
            vessel_html += '</div>'

        sensitive_site = event.get('nearest_sensitive_site')
        distance = event.get('distance_km')
        proximity_html = ''
        if sensitive_site:
            prox_color = '#e74c3c' if distance and distance < 5 else '#e67e22' if distance and distance < 10 else '#f1c40f'
            proximity_html = f'<div style="background:{prox_color}20;padding:5px;border-radius:4px;margin-top:5px;border-left:3px solid {prox_color};"><b>Near:</b> {sensitive_site}'
            if distance:
                proximity_html += f' ({distance:.1f}km)'
            proximity_html += '</div>'

        popup_html = f'''<div style="width:300px;">
            <h4 style="margin:0 0 8px 0; color:{color};">DRONE SIGHTING</h4>
            <p><b>Date:</b> {event.get("event_date","?")} {event.get("event_time","") or ""}</p>
            <p><b>Location:</b> {event.get("location_text","?")}</p>
            <p><b>Type:</b> {drone_type} | <b>Severity:</b> {"*"*severity} ({severity}/5)</p>
            <p><b>Pattern:</b> {event.get("flight_pattern","?")} | <b>Response:</b> {event.get("official_response","?")}</p>
            {proximity_html}
            <p style="margin-top:8px;">{event.get("summary","")}</p>
            {vessel_html}
        </div>'''

        folium.CircleMarker(
            location=[event['latitude'], event['longitude']],
            radius=size, color=color, fill=True, fill_color=color, fill_opacity=0.8,
            popup=folium.Popup(popup_html, max_width=340),
            tooltip=f"Drone: {event.get('location_text','')} ({event.get('event_date','')})"
        ).add_to(drone_group)

        if has_attribution:
            folium.CircleMarker(
                location=[event['latitude'], event['longitude']],
                radius=size + 6, color='#c0392b', fill=False, weight=2, opacity=0.6, dash_array='5,5',
                tooltip="Shadow fleet correlation detected"
            ).add_to(drone_group)

    drone_group.add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)

    legend_html = f'''<div style="position:fixed;bottom:30px;left:30px;z-index:1000;background:rgba(0,0,0,0.85);color:white;padding:12px 15px;border:1px solid #555;border-radius:8px;font-size:11px;">
        <h4 style="margin:0 0 8px 0;font-size:12px;border-bottom:1px solid #555;padding-bottom:5px;">Drone Intelligence Map</h4>
        <div><span style="color:#e74c3c;">●</span> Fixed Wing</div>
        <div><span style="color:#3498db;">●</span> Multirotor</div>
        <div><span style="color:#8e44ad;">●</span> Suspected Military</div>
        <div><span style="color:#95a5a6;">●</span> Unknown Type</div>
        <div style="margin-top:5px;border-top:1px solid #555;padding-top:5px;">
            <div><span style="color:red;">- -</span> 5km zone</div>
            <div><span style="color:orange;">- -</span> 10km zone</div>
            <div><span style="color:#c0392b;">◯</span> Shadow fleet link</div>
        </div>
        <div style="margin-top:5px;font-size:10px;color:#999;">{len(valid_events)} sightings | Last {days_back} days</div>
    </div>'''
    m.get_root().html.add_child(folium.Element(legend_html))

    return m


def _build_targeted_threat_map(days_back: int = 30):
    """Build the cyber threat Folium map object (without saving to file).
    Returns the Folium map object or None."""
    try:
        import folium
        from folium.plugins import MarkerCluster
    except ImportError:
        return None

    import sqlite3
    import json
    from collections import defaultdict

    db_path = Path(__file__).parent.parent / 'data' / 'narrative_mapper.db'
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    country_threats = defaultdict(lambda: {
        'total_threats': 0, 'attributed': 0, 'unattributed': 0,
        'by_type': defaultdict(int), 'by_origin': defaultdict(int),
        'by_actor': defaultdict(int), 'details': []
    })

    cursor = conn.execute('''
        SELECT e.id, e.country, e.summary, e.severity, e.event_date,
               c.attack_type, c.attributed_actor, c.attribution_confidence,
               c.source_countries, c.target_sector, c.impact_description
        FROM events e
        JOIN cyber_events c ON e.id = c.event_id
        WHERE e.event_type = 'cyber'
          AND e.country IS NOT NULL AND e.country != ''
          AND e.event_date >= DATE('now', ?)
        ORDER BY e.event_date DESC LIMIT 500
    ''', (f'-{days_back} days',))

    for row in cursor:
        target_country = row['country']
        if target_country == 'UK':
            target_country = 'GB'
        if target_country not in EUROPE_COUNTRIES:
            continue

        attack_type = row['attack_type'] or 'unknown'
        actor = row['attributed_actor']
        confidence = row['attribution_confidence'] or 'unattributed'
        is_attributed = actor is not None and confidence not in ['unattributed', 'low', None, '']

        origin_countries = []
        if row['source_countries']:
            try:
                origin_countries = json.loads(row['source_countries'])
            except (json.JSONDecodeError, TypeError):
                pass
        origin = origin_countries[0] if origin_countries else 'Unknown'

        data = country_threats[target_country]
        data['total_threats'] += 1
        data['by_type'][attack_type] += 1
        data['by_origin'][origin] += 1
        if is_attributed:
            data['attributed'] += 1
            data['by_actor'][actor] += 1
        else:
            data['unattributed'] += 1

        if len(data['details']) < 10:
            data['details'].append({
                'date': row['event_date'], 'type': attack_type,
                'actor': actor or 'Unattributed', 'sector': row['target_sector'] or '?',
                'severity': row['severity'] or 2, 'summary': row['summary'] or ''
            })

    conn.close()

    m = folium.Map(location=[54.0, 10.0], zoom_start=4, tiles='cartodbpositron')

    if not country_threats:
        title_html = '''<div style="position:fixed;top:10px;left:50px;z-index:1000;background:white;padding:10px 20px;border:2px solid #333;border-radius:5px;">
            <h3 style="margin:0;">Cyber Threat Map by Target Country</h3>
            <p style="margin:5px 0 0 0;font-size:0.9em;">No cyber events found. Run event extraction first.</p>
        </div>'''
        m.get_root().html.add_child(folium.Element(title_html))
        return m

    ATTACK_COLORS = {
        'scanning': '#3498db', 'ddos': '#e74c3c', 'phishing': '#e67e22',
        'intrusion_attempt': '#8e44ad', 'ransomware': '#c0392b',
        'data_exfil': '#1a5276', 'malware': '#d35400', 'unknown': '#95a5a6',
    }

    for country_code, data in country_threats.items():
        if country_code not in EUROPE_COUNTRIES:
            continue
        info = EUROPE_COUNTRIES[country_code]
        total = data['total_threats']
        size = min(10 + total * 3, 40)
        color = '#e74c3c' if data['attributed'] > data['unattributed'] else '#e67e22' if total >= 5 else '#f1c40f'

        types_html = ''.join(f'<div><span style="color:{ATTACK_COLORS.get(t,"#666")};">●</span> {t}: {c}</div>' for t, c in sorted(data['by_type'].items(), key=lambda x: -x[1]))
        actors_html = ''.join(f'<div>{a}: {c}</div>' for a, c in sorted(data['by_actor'].items(), key=lambda x: -x[1])[:5]) if data['by_actor'] else '<div>No attribution</div>'

        popup_html = f'''<div style="width:280px;">
            <h4 style="margin:0 0 8px 0;">{info["name"]} - Cyber Threats</h4>
            <p><b>Total threats:</b> {total} | <b>Attributed:</b> {data["attributed"]}</p>
            <div style="margin:8px 0;"><b>By Type:</b>{types_html}</div>
            <div style="margin:8px 0;"><b>Actors:</b>{actors_html}</div>
        </div>'''

        folium.CircleMarker(
            location=[info['lat'], info['lon']], radius=size,
            color=color, fill=True, fill_color=color, fill_opacity=0.6,
            popup=folium.Popup(popup_html, max_width=320),
            tooltip=f"{info['name']}: {total} threats"
        ).add_to(m)

    total_threats = sum(d['total_threats'] for d in country_threats.values())
    legend_html = f'''<div style="position:fixed;bottom:30px;left:30px;z-index:1000;background:rgba(255,255,255,0.95);padding:12px 15px;border:2px solid #333;border-radius:8px;font-size:11px;">
        <h4 style="margin:0 0 8px 0;font-size:12px;">Cyber Threat Map</h4>
        <div><span style="color:#e74c3c;">●</span> Mostly Attributed</div>
        <div><span style="color:#e67e22;">●</span> High Volume</div>
        <div><span style="color:#f1c40f;">●</span> Lower Volume</div>
        <div style="margin-top:5px;font-size:10px;color:#666;">{total_threats} threats | {len(country_threats)} countries | Last {days_back} days</div>
    </div>'''
    m.get_root().html.add_child(folium.Element(legend_html))

    return m


def generate_drone_sightings_map_html(days_back: int = 90, show_proximity_rings: bool = True) -> str:
    """Generate drone sightings map and return HTML string for iframe embedding."""
    m = _build_drone_sightings_map(days_back, show_proximity_rings)
    if m is None:
        return "<p>Folium not installed or error building map.</p>"
    return m._repr_html_()


def generate_targeted_threat_map_html(days_back: int = 30) -> str:
    """Generate cyber threat map and return HTML string for iframe embedding."""
    m = _build_targeted_threat_map(days_back)
    if m is None:
        return "<p>Folium not installed or error building map.</p>"
    return m._repr_html_()


if __name__ == "__main__":
    # Test map generation
    print("Generating drone sightings map...")
    map_path = generate_drone_sightings_map(days_back=90)
    if map_path:
        print(f"Drone map created: {map_path}")
    else:
        print("\nNo drone data - trying targeted threat map...")
        map_path = generate_targeted_threat_map(days_back=30)
        if map_path:
            print(f"Map created: {map_path}")
        else:
            print("\nFalling back to legacy map...")
            map_path = generate_europe_threat_map(days_back=30)
            if map_path:
                print(f"Legacy map created: {map_path}")
