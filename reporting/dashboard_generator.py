"""
Dashboard generator for European Gray Zone Daily Briefing.

Creates a unified HTML dashboard combining:
- Interactive map showing all gray zone domain events
- Executive summary and threat level indicators
- Domain activity breakdown
- Full intelligence briefing with collapsible sections
"""

import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import json
import sqlite3

sys.path.append(str(Path(__file__).parent.parent))

from config.settings import OUTPUT_DIR, DATABASE_PATH, REPORTS_DIR
from reporting.map_generator import SENSITIVE_SITES, EUROPE_COUNTRIES


# Gray zone domain color scheme (11 domains)
DOMAIN_COLORS = {
    'physical_isr': '#e74c3c',           # Red
    'maritime_shadow': '#1a5276',         # Navy
    'cyber_ops': '#8e44ad',               # Purple
    'info_active_measures': '#e67e22',    # Orange
    'diplomatic_legal_pressure': '#6d4c41', # Brown
    'economic_industrial_pressure': '#f1c40f', # Gold
    'energy_environmental': '#27ae60',    # Green
    'social_civic_stress': '#f7dc6f',     # Yellow
    'legal_normative_erosion': '#7f8c8d', # Gray
    'private_sector_coercion': '#17a2b8', # Teal
    'cognitive_conditioning': '#ff69b4',  # Pink
    # Supporting categories
    'ukraine_conflict': '#3498db',        # Blue
    'alliance_dynamics': '#9b59b6',       # Violet
    'election_security': '#c0392b',       # Dark red
    'other': '#95a5a6',                   # Light gray
    'none': '#bdc3c7',                    # Very light gray
}

DOMAIN_LABELS = {
    'physical_isr': 'Physical ISR & Presence',
    'maritime_shadow': 'Maritime Shadow Systems',
    'cyber_ops': 'Cyber Operations',
    'info_active_measures': 'Information & Active Measures',
    'diplomatic_legal_pressure': 'Diplomatic & Legal Pressure',
    'economic_industrial_pressure': 'Economic & Industrial Pressure',
    'energy_environmental': 'Energy & Environmental Leverage',
    'social_civic_stress': 'Social & Civic Stress',
    'legal_normative_erosion': 'Legal-Normative Erosion',
    'private_sector_coercion': 'Private Sector Coercion',
    'cognitive_conditioning': 'Cognitive Conditioning',
    'ukraine_conflict': 'Ukraine Conflict',
    'alliance_dynamics': 'Alliance Dynamics',
    'election_security': 'Election Security',
    'other': 'Other',
    'none': 'Routine News',
}


def get_db_connection():
    """Get database connection with row factory."""
    conn = sqlite3.connect(str(DATABASE_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def get_all_gray_zone_events(days_back: int = 7) -> List[Dict]:
    """
    Query all events from the database for the gray zone map.
    Returns events with coordinates for mapping.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT e.id, e.event_type, e.event_date, e.event_time,
               e.location_text, e.latitude, e.longitude,
               e.country, e.region, e.severity, e.confidence,
               e.source_name, e.summary
        FROM events e
        WHERE e.event_date >= DATE('now', ?)
        AND e.latitude IS NOT NULL
        AND e.longitude IS NOT NULL
        ORDER BY e.event_date DESC, e.severity DESC
    ''', (f'-{days_back} days',))

    events = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return events


def get_narrative_activity(days_back: int = 7) -> Dict:
    """
    Get narrative activity breakdown by gray zone domain.
    Returns counts and sample articles for each domain.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    # Get counts by primary category
    cursor.execute('''
        SELECT primary_category, COUNT(*) as count,
               AVG(threat_level) as avg_threat
        FROM analysis
        WHERE analyzed_date >= DATE('now', ?)
        AND primary_category IS NOT NULL
        GROUP BY primary_category
        ORDER BY count DESC
    ''', (f'-{days_back} days',))

    activity = {}
    for row in cursor.fetchall():
        category = row['primary_category']
        activity[category] = {
            'count': row['count'],
            'avg_threat': row['avg_threat'] or 0,
            'articles': []
        }

    # Get sample articles for each active domain
    for category in activity.keys():
        cursor.execute('''
            SELECT a.title, a.source_name, a.url, an.threat_level, an.summary
            FROM articles a
            JOIN analysis an ON a.id = an.article_id
            WHERE an.primary_category = ?
            AND an.analyzed_date >= DATE('now', ?)
            ORDER BY an.threat_level DESC, an.analyzed_date DESC
            LIMIT 5
        ''', (category, f'-{days_back} days'))

        activity[category]['articles'] = [dict(row) for row in cursor.fetchall()]

    conn.close()
    return activity


def get_event_correlations(min_score: float = 0.5, days_back: int = 7) -> List[Dict]:
    """
    Get event-narrative correlations for drawing connection lines.
    Returns pairs of correlated events.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    # Get correlations with location data
    cursor.execute('''
        SELECT
            e1.id as event1_id, e1.latitude as lat1, e1.longitude as lon1,
            e1.event_type as type1, e1.location_text as loc1,
            c.combined_score, c.preparation_pattern_detected,
            c.temporal_score, c.geographic_score, c.entity_score
        FROM event_narrative_correlations c
        JOIN events e1 ON c.event_id = e1.id
        WHERE c.combined_score >= ?
        AND c.computed_date >= DATE('now', ?)
        AND e1.latitude IS NOT NULL
        ORDER BY c.combined_score DESC
        LIMIT 100
    ''', (min_score, f'-{days_back} days'))

    correlations = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return correlations


def get_country_activity_heatmap(days_back: int = 7) -> Dict[str, Dict]:
    """
    Aggregate narrative activity by country for heatmap layer.
    Returns country -> {article_count, avg_threat, domains_active}.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    # Get activity by detected country in entities
    cursor.execute('''
        SELECT an.entities_mentioned, an.threat_level, an.primary_category
        FROM analysis an
        WHERE an.analyzed_date >= DATE('now', ?)
        AND an.entities_mentioned IS NOT NULL
    ''', (f'-{days_back} days',))

    country_data = {}

    for row in cursor.fetchall():
        try:
            entities = json.loads(row['entities_mentioned']) if row['entities_mentioned'] else {}
            locations = entities.get('locations', [])
            threat = row['threat_level'] or 1
            category = row['primary_category'] or 'none'

            # Match locations to country codes
            for loc in locations:
                loc_lower = loc.lower()
                for code, info in EUROPE_COUNTRIES.items():
                    if info['name'].lower() in loc_lower or code.lower() in loc_lower:
                        if code not in country_data:
                            country_data[code] = {
                                'article_count': 0,
                                'total_threat': 0,
                                'domains': set()
                            }
                        country_data[code]['article_count'] += 1
                        country_data[code]['total_threat'] += threat
                        country_data[code]['domains'].add(category)
                        break
        except (json.JSONDecodeError, TypeError):
            continue

    # Calculate averages and convert sets to lists
    for code in country_data:
        count = country_data[code]['article_count']
        country_data[code]['avg_threat'] = country_data[code]['total_threat'] / count if count > 0 else 0
        country_data[code]['domains'] = list(country_data[code]['domains'])
        del country_data[code]['total_threat']

    conn.close()
    return country_data


def calculate_threat_level(activity: Dict) -> Tuple[str, str]:
    """
    Calculate overall threat level based on activity.
    Returns (level, color).
    """
    total_articles = sum(d['count'] for d in activity.values())

    # Weight by threat level and domain severity
    high_threat_domains = ['physical_isr', 'cyber_ops', 'info_active_measures']
    high_threat_count = sum(
        activity.get(d, {}).get('count', 0)
        for d in high_threat_domains
    )

    avg_threat = sum(
        d['avg_threat'] * d['count']
        for d in activity.values()
    ) / total_articles if total_articles > 0 else 0

    if avg_threat >= 4 or high_threat_count >= 20:
        return 'HIGH', '#e74c3c'
    elif avg_threat >= 3 or high_threat_count >= 10:
        return 'ELEVATED', '#e67e22'
    elif avg_threat >= 2 or high_threat_count >= 5:
        return 'MODERATE', '#f1c40f'
    else:
        return 'LOW', '#27ae60'


def generate_gray_zone_map(days_back: int = 7) -> str:
    """
    Generate the interactive gray zone map with all layers.

    Layers:
    1. Events Layer - All gray zone events with domain color coding
    2. Correlation Lines - Dashed lines connecting correlated events
    3. Country Heatmap - Choropleth showing narrative activity
    4. Sensitive Sites - Critical infrastructure markers

    Returns:
        HTML string of the Folium map
    """
    try:
        import folium
        from folium.plugins import MarkerCluster
    except ImportError:
        return "<p>Folium not installed. Install with: pip install folium</p>"

    # Get data
    events = get_all_gray_zone_events(days_back)
    correlations = get_event_correlations(min_score=0.5, days_back=days_back)
    country_activity = get_country_activity_heatmap(days_back)

    # Create map centered on Europe
    m = folium.Map(
        location=[54.0, 10.0],
        zoom_start=4,
        tiles='cartodbpositron'
    )

    # Layer 1: Events by domain
    for domain, color in DOMAIN_COLORS.items():
        domain_events = [e for e in events if e.get('event_type') == domain or
                        (domain == 'none' and e.get('event_type') not in DOMAIN_COLORS)]

        if not domain_events:
            continue

        domain_group = folium.FeatureGroup(
            name=f"{DOMAIN_LABELS.get(domain, domain)} ({len(domain_events)})",
            show=True
        )

        for event in domain_events:
            if not event.get('latitude') or not event.get('longitude'):
                continue

            severity = event.get('severity', 1)
            size = 5 + (severity * 2)

            popup_html = f"""
            <div style="width: 280px;">
                <h4 style="margin: 0 0 8px 0; color: {color};">
                    {DOMAIN_LABELS.get(event.get('event_type'), event.get('event_type', 'Unknown')).upper()}
                </h4>
                <p style="margin: 3px 0;"><b>Date:</b> {event.get('event_date', 'Unknown')}</p>
                <p style="margin: 3px 0;"><b>Location:</b> {event.get('location_text', 'Unknown')}</p>
                <p style="margin: 3px 0;"><b>Country:</b> {event.get('country', 'Unknown')}</p>
                <p style="margin: 3px 0;"><b>Severity:</b> {'*' * severity} ({severity}/5)</p>
                <p style="margin: 8px 0; font-size: 0.9em;">{event.get('summary', 'No summary')}</p>
                <p style="margin: 3px 0; font-size: 0.8em; color: #666;">
                    Source: {event.get('source_name', 'Unknown')}
                </p>
            </div>
            """

            folium.CircleMarker(
                location=[event['latitude'], event['longitude']],
                radius=size,
                color=color,
                fill=True,
                fill_color=color,
                fill_opacity=0.7,
                popup=folium.Popup(popup_html, max_width=320),
                tooltip=f"{event.get('location_text', 'Event')} ({event.get('event_date', '')})"
            ).add_to(domain_group)

        domain_group.add_to(m)

    # Layer 2: Correlation lines
    if correlations:
        corr_group = folium.FeatureGroup(name='Correlation Lines', show=False)

        # For correlations, we need to draw lines between related events
        # Since correlations link events to narratives, not directly to other events,
        # we'll show high-correlation events with a pulsing ring
        for corr in correlations:
            if not corr.get('lat1') or not corr.get('lon1'):
                continue

            score = corr.get('combined_score', 0)
            prep_pattern = corr.get('preparation_pattern_detected', 0)

            # Color based on score/pattern
            if prep_pattern:
                line_color = '#c0392b'  # Dark red for preparation patterns
            elif score >= 0.7:
                line_color = '#e74c3c'  # Red for high correlation
            else:
                line_color = '#e67e22'  # Orange for moderate

            # Add pulsing ring for correlated events
            folium.CircleMarker(
                location=[corr['lat1'], corr['lon1']],
                radius=15,
                color=line_color,
                fill=False,
                weight=2,
                opacity=0.6,
                dash_array='5,5',
                tooltip=f"Correlation: {score:.2f}" + (" - PREPARATION PATTERN" if prep_pattern else "")
            ).add_to(corr_group)

        corr_group.add_to(m)

    # Layer 3: Country heatmap markers
    if country_activity:
        heatmap_group = folium.FeatureGroup(name='Country Activity', show=False)

        for code, data in country_activity.items():
            if code not in EUROPE_COUNTRIES:
                continue

            country_info = EUROPE_COUNTRIES[code]
            count = data['article_count']
            avg_threat = data['avg_threat']

            # Size based on article count
            size = min(10 + count * 2, 40)

            # Color based on average threat level
            if avg_threat >= 3.5:
                color = '#e74c3c'
            elif avg_threat >= 2.5:
                color = '#e67e22'
            elif avg_threat >= 1.5:
                color = '#f1c40f'
            else:
                color = '#27ae60'

            popup_html = f"""
            <div style="width: 250px;">
                <h4 style="margin: 0 0 8px 0;">{country_info['name']}</h4>
                <p><b>Articles:</b> {count}</p>
                <p><b>Avg Threat Level:</b> {avg_threat:.1f}/5</p>
                <p><b>Active Domains:</b></p>
                <ul style="margin: 5px 0; padding-left: 20px;">
                    {''.join(f"<li>{DOMAIN_LABELS.get(d, d)}</li>" for d in data['domains'][:5])}
                </ul>
            </div>
            """

            folium.CircleMarker(
                location=[country_info['lat'], country_info['lon']],
                radius=size,
                color=color,
                fill=True,
                fill_color=color,
                fill_opacity=0.4,
                popup=folium.Popup(popup_html, max_width=280),
                tooltip=f"{country_info['name']}: {count} articles"
            ).add_to(heatmap_group)

        heatmap_group.add_to(m)

    # Layer 4: Sensitive sites
    sensitive_group = folium.FeatureGroup(name='Sensitive Sites', show=True)

    for site in SENSITIVE_SITES:
        folium.Marker(
            location=[site['lat'], site['lon']],
            icon=folium.Icon(color='darkred', icon='warning-sign', prefix='glyphicon'),
            popup=f"<b>{site['name']}</b><br>Type: {site['type'].replace('_', ' ').title()}",
            tooltip=f"Sensitive: {site['name']}"
        ).add_to(sensitive_group)

    sensitive_group.add_to(m)

    # Add layer control
    folium.LayerControl(collapsed=False).add_to(m)

    # Add legend overlay on the map
    legend_html = """
    <div style="position: fixed; bottom: 30px; left: 30px; z-index: 1000;
                background-color: rgba(255, 255, 255, 0.95); padding: 12px 15px;
                border: 2px solid #333; border-radius: 8px; font-size: 11px;
                box-shadow: 2px 2px 6px rgba(0,0,0,0.3); max-height: 400px;
                overflow-y: auto;">
        <h4 style="margin: 0 0 10px 0; font-size: 12px; border-bottom: 1px solid #ccc; padding-bottom: 5px;">
            Gray Zone Domains
        </h4>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 4px 15px;">
            <div><span style="color: #e74c3c; font-size: 14px;">●</span> Physical ISR</div>
            <div><span style="color: #1a5276; font-size: 14px;">●</span> Maritime Shadow</div>
            <div><span style="color: #8e44ad; font-size: 14px;">●</span> Cyber Ops</div>
            <div><span style="color: #e67e22; font-size: 14px;">●</span> Info/Active Measures</div>
            <div><span style="color: #6d4c41; font-size: 14px;">●</span> Diplomatic/Legal</div>
            <div><span style="color: #f1c40f; font-size: 14px;">●</span> Economic/Industrial</div>
            <div><span style="color: #27ae60; font-size: 14px;">●</span> Energy/Environmental</div>
            <div><span style="color: #f7dc6f; font-size: 14px;">●</span> Social/Civic Stress</div>
            <div><span style="color: #7f8c8d; font-size: 14px;">●</span> Legal-Normative</div>
            <div><span style="color: #17a2b8; font-size: 14px;">●</span> Private Sector</div>
            <div><span style="color: #ff69b4; font-size: 14px;">●</span> Cognitive Conditioning</div>
            <div><span style="color: darkred; font-size: 14px;">▲</span> Sensitive Site</div>
        </div>
        <div style="margin-top: 8px; padding-top: 8px; border-top: 1px solid #ccc; font-size: 10px; color: #666;">
            Circle size = severity level
        </div>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    # Return map HTML (without saving to file)
    return m._repr_html_()


def generate_briefing_content(date: str = None, days_back: int = 7) -> str:
    """
    Generate the intelligence briefing content.
    Uses Claude API if available, otherwise generates from database.
    """
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")

    # Try to use existing briefing if available
    briefing_path = REPORTS_DIR / f"briefing_{date}.md"
    if briefing_path.exists():
        with open(briefing_path, 'r', encoding='utf-8') as f:
            return f.read()

    # Otherwise generate from database
    activity = get_narrative_activity(days_back)
    threat_level, _ = calculate_threat_level(activity)

    # Build briefing sections
    briefing = f"""# Daily Intelligence Briefing
## {date}

### EXECUTIVE SUMMARY

Activity Level: **{threat_level}**

Over the past {days_back} days, {sum(d['count'] for d in activity.values())} articles were analyzed across {len([d for d in activity.values() if d['count'] > 0])} gray zone domains.

"""

    # Top domains
    sorted_domains = sorted(activity.items(), key=lambda x: x[1]['count'], reverse=True)
    if sorted_domains:
        top_domains = sorted_domains[:3]
        briefing += "**Most Active Domains:**\n"
        for domain, data in top_domains:
            label = DOMAIN_LABELS.get(domain, domain)
            briefing += f"- {label}: {data['count']} articles (avg threat: {data['avg_threat']:.1f})\n"
        briefing += "\n"

    # Domain breakdown
    briefing += "### DOMAIN ACTIVITY BREAKDOWN\n\n"

    for domain, data in sorted_domains:
        if data['count'] == 0:
            continue

        label = DOMAIN_LABELS.get(domain, domain)
        color = DOMAIN_COLORS.get(domain, '#666')

        briefing += f"#### {label}\n"
        briefing += f"- **Articles:** {data['count']}\n"
        briefing += f"- **Average Threat Level:** {data['avg_threat']:.1f}/5\n"

        if data['articles']:
            briefing += "\n**Notable Articles:**\n\n"
            for article in data['articles'][:5]:
                title = article.get('title', 'No title')
                source = article.get('source_name', 'Unknown')
                url = article.get('url', '')
                threat = article.get('threat_level', 0)
                if url:
                    briefing += f"- [{title}]({url})\n"
                    briefing += f"  *Source: {source} | Threat Level: {threat}/5*\n\n"
                else:
                    briefing += f"- {title}\n"
                    briefing += f"  *Source: {source} | Threat Level: {threat}/5*\n\n"

        briefing += "\n"

    # Watch items
    briefing += "### WATCH ITEMS\n\n"
    high_threat = [d for d in sorted_domains if d[1]['avg_threat'] >= 3]
    if high_threat:
        for domain, data in high_threat:
            label = DOMAIN_LABELS.get(domain, domain)
            briefing += f"- **{label}** showing elevated threat framing\n"
    else:
        briefing += "- No elevated threat indicators in current period\n"

    briefing += f"\n---\n*Generated: {datetime.now().isoformat()}*\n"

    return briefing


def convert_markdown_to_html(markdown_text: str) -> str:
    """
    Convert markdown text to HTML with proper link handling.
    """
    import re

    html = markdown_text

    # Convert markdown links [text](url) to HTML <a> tags
    link_pattern = r'\[([^\]]+)\]\(([^)]+)\)'
    html = re.sub(link_pattern, r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>', html)

    # Convert headers (must do before other replacements)
    html = re.sub(r'^#### (.+)$', r'<h4>\1</h4>', html, flags=re.MULTILINE)
    html = re.sub(r'^### (.+)$', r'<h3>\1</h3>', html, flags=re.MULTILINE)
    html = re.sub(r'^## (.+)$', r'<h2>\1</h2>', html, flags=re.MULTILINE)
    html = re.sub(r'^# (.+)$', r'<h1>\1</h1>', html, flags=re.MULTILINE)

    # Convert bold **text**
    html = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', html)

    # Convert italic *text*
    html = re.sub(r'\*([^*]+)\*', r'<em>\1</em>', html)

    # Convert list items - handle nested structure
    lines = html.split('\n')
    result_lines = []
    in_list = False

    for line in lines:
        stripped = line.strip()

        # Check if line starts with "- " (list item)
        if stripped.startswith('- '):
            if not in_list:
                result_lines.append('<ul class="article-list">')
                in_list = True
            # Extract the content after "- "
            content = stripped[2:]
            result_lines.append(f'<li>{content}</li>')
        else:
            if in_list and stripped and not stripped.startswith('<'):
                # This is continuation text (like source info)
                if result_lines and result_lines[-1].endswith('</li>'):
                    # Append to previous list item
                    result_lines[-1] = result_lines[-1][:-5] + f'<br><span class="article-meta">{stripped}</span></li>'
                else:
                    result_lines.append(f'<p>{stripped}</p>')
            elif in_list and (not stripped or stripped.startswith('<h')):
                result_lines.append('</ul>')
                in_list = False
                if stripped:
                    result_lines.append(stripped if stripped.startswith('<') else f'<p>{stripped}</p>')
            elif stripped:
                result_lines.append(stripped if stripped.startswith('<') else f'<p>{stripped}</p>')

    if in_list:
        result_lines.append('</ul>')

    html = '\n'.join(result_lines)

    # Clean up empty paragraphs
    html = re.sub(r'<p>\s*</p>', '', html)
    html = re.sub(r'<p>---</p>', '<hr>', html)

    return html


def generate_daily_dashboard(date: str = None, days_back: int = 7) -> str:
    """
    Generate the complete daily dashboard HTML.

    Combines:
    1. Gray zone map with all layers
    2. Executive summary with threat level
    3. Domain activity breakdown
    4. Full intelligence briefing

    Args:
        date: Date for the dashboard (YYYY-MM-DD), defaults to today
        days_back: Number of days to include in analysis

    Returns:
        Path to generated HTML file
    """
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")

    print(f"Generating daily dashboard for {date}...")

    # Get all data
    print("  Gathering narrative activity...")
    activity = get_narrative_activity(days_back)

    print("  Calculating threat level...")
    threat_level, threat_color = calculate_threat_level(activity)

    print("  Generating gray zone map...")
    map_html = generate_gray_zone_map(days_back)

    print("  Generating briefing content...")
    briefing_content = generate_briefing_content(date, days_back)

    # Convert briefing markdown to HTML
    briefing_html = convert_markdown_to_html(briefing_content)

    # Build domain summary table
    sorted_domains = sorted(activity.items(), key=lambda x: x[1]['count'], reverse=True)
    domain_rows = ""
    for domain, data in sorted_domains[:10]:
        if data['count'] == 0:
            continue
        label = DOMAIN_LABELS.get(domain, domain)
        color = DOMAIN_COLORS.get(domain, '#666')
        domain_rows += f"""
        <tr>
            <td><span class="domain-dot" style="background-color: {color};"></span> {label}</td>
            <td>{data['count']}</td>
            <td>{data['avg_threat']:.1f}</td>
        </tr>
        """

    # Calculate totals
    total_articles = sum(d['count'] for d in activity.values())
    active_domains = len([d for d in activity.values() if d['count'] > 0])

    # Load template and render
    template_path = Path(__file__).parent / 'templates' / 'dashboard.html'

    if template_path.exists():
        with open(template_path, 'r', encoding='utf-8') as f:
            template = f.read()
    else:
        # Use inline template
        template = get_inline_template()

    # Replace placeholders
    html = template.replace('{{DATE}}', date)
    html = html.replace('{{DAYS_BACK}}', str(days_back))
    html = html.replace('{{THREAT_LEVEL}}', threat_level)
    html = html.replace('{{THREAT_COLOR}}', threat_color)
    html = html.replace('{{TOTAL_ARTICLES}}', str(total_articles))
    html = html.replace('{{ACTIVE_DOMAINS}}', str(active_domains))
    html = html.replace('{{MAP_HTML}}', map_html)
    html = html.replace('{{DOMAIN_ROWS}}', domain_rows)
    html = html.replace('{{BRIEFING_HTML}}', briefing_html)
    html = html.replace('{{GENERATED_TIME}}', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))

    # Save dashboard
    output_dir = OUTPUT_DIR / "dashboards"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / f"dashboard_{date}.html"
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)

    print(f"Dashboard saved to: {output_path}")
    return str(output_path)


def get_inline_template() -> str:
    """Return the inline HTML template for the dashboard."""
    return '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>European Gray Zone Monitor - {{DATE}}</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background-color: #1a1a2e;
            color: #eee;
            line-height: 1.6;
        }

        .header {
            background: linear-gradient(135deg, #16213e 0%, #1a1a2e 100%);
            padding: 20px 40px;
            border-bottom: 3px solid #0f3460;
        }

        .header h1 {
            font-size: 1.8em;
            font-weight: 600;
            color: #fff;
        }

        .header-meta {
            display: flex;
            gap: 30px;
            margin-top: 10px;
            font-size: 0.9em;
            color: #8892b0;
        }

        .threat-badge {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 4px;
            font-weight: 600;
            font-size: 0.85em;
            color: white;
        }

        .container {
            max-width: 1800px;
            margin: 0 auto;
            padding: 20px;
        }

        .map-section {
            background: #16213e;
            border-radius: 8px;
            padding: 15px;
            margin-bottom: 20px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.3);
        }

        .map-container {
            height: 500px;
            border-radius: 6px;
            overflow: hidden;
        }

        .map-container iframe {
            width: 100%;
            height: 100%;
            border: none;
        }

        .summary-grid {
            display: grid;
            grid-template-columns: 1fr 2fr;
            gap: 20px;
            margin-bottom: 20px;
        }

        .card {
            background: #16213e;
            border-radius: 8px;
            padding: 20px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.3);
        }

        .card h2 {
            font-size: 1.1em;
            color: #64ffda;
            margin-bottom: 15px;
            padding-bottom: 10px;
            border-bottom: 1px solid #0f3460;
        }

        .stat-grid {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 15px;
        }

        .stat-box {
            text-align: center;
            padding: 15px;
            background: #0f3460;
            border-radius: 6px;
        }

        .stat-value {
            font-size: 2em;
            font-weight: 700;
            color: #64ffda;
        }

        .stat-label {
            font-size: 0.8em;
            color: #8892b0;
            margin-top: 5px;
        }

        table {
            width: 100%;
            border-collapse: collapse;
        }

        th, td {
            padding: 10px 12px;
            text-align: left;
            border-bottom: 1px solid #0f3460;
        }

        th {
            color: #8892b0;
            font-weight: 500;
            font-size: 0.85em;
            text-transform: uppercase;
        }

        .domain-dot {
            display: inline-block;
            width: 10px;
            height: 10px;
            border-radius: 50%;
            margin-right: 8px;
        }

        .briefing-section {
            background: #16213e;
            border-radius: 8px;
            padding: 25px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.3);
        }

        .briefing-section h2 {
            font-size: 1.2em;
            color: #64ffda;
            margin-bottom: 20px;
        }

        .briefing-content {
            color: #ccd6f6;
        }

        .briefing-content h1, .briefing-content h2, .briefing-content h3 {
            color: #64ffda;
            margin-top: 20px;
            margin-bottom: 10px;
        }

        .briefing-content h1 { font-size: 1.4em; }
        .briefing-content h2 { font-size: 1.2em; }
        .briefing-content h3 { font-size: 1em; }

        .briefing-content p {
            margin-bottom: 10px;
        }

        .briefing-content ul {
            margin-left: 20px;
            margin-bottom: 15px;
        }

        .briefing-content li {
            margin-bottom: 5px;
        }

        .briefing-content b, .briefing-content strong {
            color: #fff;
        }

        .briefing-content a {
            color: #64ffda;
            text-decoration: none;
            border-bottom: 1px dotted #64ffda;
        }

        .briefing-content a:hover {
            color: #9effed;
            border-bottom-style: solid;
        }

        .briefing-content .article-list {
            list-style: none;
            padding-left: 0;
            margin: 15px 0;
        }

        .briefing-content .article-list li {
            padding: 12px 15px;
            margin-bottom: 10px;
            background: #0f3460;
            border-radius: 6px;
            border-left: 3px solid #64ffda;
        }

        .briefing-content .article-list li a {
            font-size: 1em;
            display: block;
            margin-bottom: 5px;
        }

        .briefing-content .article-meta {
            font-size: 0.85em;
            color: #8892b0;
            font-style: italic;
        }

        .briefing-content hr {
            border: none;
            border-top: 1px solid #0f3460;
            margin: 20px 0;
        }

        .footer {
            text-align: center;
            padding: 20px;
            color: #8892b0;
            font-size: 0.85em;
            margin-top: 30px;
            border-top: 1px solid #0f3460;
        }

        /* Print styles */
        @media print {
            body {
                background: white;
                color: black;
            }

            .header {
                background: #f5f5f5;
                border-bottom: 2px solid #333;
            }

            .header h1 {
                color: #333;
            }

            .card, .map-section, .briefing-section {
                background: white;
                box-shadow: none;
                border: 1px solid #ddd;
            }

            .card h2, .briefing-section h2 {
                color: #333;
            }

            .briefing-content {
                color: #333;
            }

            .briefing-content a {
                color: #0066cc;
            }

            .briefing-content .article-list li {
                background: #f5f5f5;
                border-left-color: #333;
            }

            .briefing-content .article-meta {
                color: #666;
            }

            .map-container {
                height: 400px;
            }
        }

        @media (max-width: 1200px) {
            .summary-grid {
                grid-template-columns: 1fr;
            }
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>EUROPEAN GRAY ZONE MONITOR</h1>
        <div class="header-meta">
            <span>Daily Briefing: {{DATE}}</span>
            <span>Analysis Period: {{DAYS_BACK}} days</span>
            <span>
                Threat Level:
                <span class="threat-badge" style="background-color: {{THREAT_COLOR}};">{{THREAT_LEVEL}}</span>
            </span>
        </div>
    </div>

    <div class="container">
        <div class="map-section">
            <div class="map-container">
                {{MAP_HTML}}
            </div>
        </div>

        <div class="summary-grid">
            <div class="card">
                <h2>Executive Summary</h2>
                <div class="stat-grid">
                    <div class="stat-box">
                        <div class="stat-value">{{TOTAL_ARTICLES}}</div>
                        <div class="stat-label">Articles Analyzed</div>
                    </div>
                    <div class="stat-box">
                        <div class="stat-value">{{ACTIVE_DOMAINS}}</div>
                        <div class="stat-label">Active Domains</div>
                    </div>
                </div>
            </div>

            <div class="card">
                <h2>Domain Activity Breakdown</h2>
                <table>
                    <thead>
                        <tr>
                            <th>Domain</th>
                            <th>Articles</th>
                            <th>Avg Threat</th>
                        </tr>
                    </thead>
                    <tbody>
                        {{DOMAIN_ROWS}}
                    </tbody>
                </table>
            </div>
        </div>

        <div class="briefing-section">
            <h2>Detailed Intelligence Briefing</h2>
            <div class="briefing-content">
                {{BRIEFING_HTML}}
            </div>
        </div>
    </div>

    <div class="footer">
        Generated: {{GENERATED_TIME}} | European Gray Zone Monitor |
        Data freshness: Last {{DAYS_BACK}} days
    </div>
</body>
</html>'''


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generate Gray Zone Dashboard")
    parser.add_argument('--date', type=str, help='Date (YYYY-MM-DD)', default=None)
    parser.add_argument('--days', type=int, help='Days to include', default=7)

    args = parser.parse_args()

    dashboard_path = generate_daily_dashboard(date=args.date, days_back=args.days)
    print(f"\nDashboard generated: {dashboard_path}")
