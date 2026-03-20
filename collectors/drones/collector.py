"""
Drone Activity Tracker.

Tracks drone sightings near sensitive sites across Europe,
detects patterns suggesting coordinated ISR campaigns.

Refactored and extended from the original collectors/drone_collector.py.
Adds focused aviation/defense RSS, campaign pattern detection,
and proximity scoring.
"""

import re
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).parent.parent.parent))

from config.settings import DATABASE_PATH, CONFIG_DIR
from storage.database import store_event, get_connection
from events.models import find_nearest_sensitive_site

# Import existing drone collector utilities
from collectors.drone_collector import (
    DRONE_KEYWORDS,
    UK_MILITARY_PATTERNS,
    EUROPE_PATTERNS,
    extract_location_from_text,
    extract_date_from_text,
    classify_drone_type,
    classify_flight_pattern,
    assess_severity,
    filter_drone_articles,
    extract_drone_events_from_article,
    extract_drone_events_with_claude,
    scrape_wikipedia_drone_sightings,
    scrape_airprox_reports,
    check_duplicate_event,
)

# Aviation/defense RSS feeds focused on drone activity
DRONE_RSS_FEEDS = [
    {
        'name': 'Forces News',
        'url': 'https://www.forcesnews.com/feed',
        'focus': 'uk_military',
    },
    {
        'name': 'The Aviationist',
        'url': 'https://theaviationist.com/feed/',
        'focus': 'aviation',
    },
    {
        'name': 'Aviation Week',
        'url': 'https://aviationweek.com/rss.xml',
        'focus': 'aerospace',
    },
    {
        'name': 'C4ISRNET',
        'url': 'https://www.c4isrnet.com/arc/outboundfeeds/rss/?outputType=xml',
        'focus': 'military_tech',
    },
    {
        'name': 'Simple Flying',
        'url': 'https://simpleflying.com/feed/',
        'focus': 'aviation',
    },
    {
        'name': 'Defence Connect',
        'url': 'https://www.defenceconnect.com.au/rss.xml',
        'focus': 'defense',
    },
]

# Extended European location patterns
EXTENDED_EUROPE_PATTERNS = [
    (r'Ämari', 59.260, 24.209, 'Ämari Air Base', 'military_base', 'EE'),
    (r'Šiauliai', 55.894, 23.395, 'Šiauliai Air Base', 'military_base', 'LT'),
    (r'Malbork', 54.027, 19.134, 'Malbork Air Base', 'military_base', 'PL'),
    (r'Łask', 51.551, 19.179, 'Łask Air Base', 'military_base', 'PL'),
    (r'Ronneby|Blekinge', 56.267, 15.265, 'Ronneby Air Base', 'military_base', 'SE'),
    (r'Bodø', 67.269, 14.365, 'Bodø Air Station', 'military_base', 'NO'),
    (r'Ørland', 63.699, 9.604, 'Ørland Air Station', 'military_base', 'NO'),
    (r'Eindhoven\s+air', 51.450, 5.374, 'Eindhoven Air Base', 'military_base', 'NL'),
    (r'Leeuwarden', 53.229, 5.763, 'Leeuwarden Air Base', 'military_base', 'NL'),
    (r'Hinkley\s*Point', 51.209, -3.131, 'Hinkley Point', 'nuclear', 'UK'),
    (r'Cattenom', 49.406, 6.220, 'Cattenom Nuclear', 'nuclear', 'FR'),
    (r'Gravelines', 50.990, 2.110, 'Gravelines Nuclear', 'nuclear', 'FR'),
    (r'Brokdorf', 53.850, 9.345, 'Brokdorf Nuclear', 'nuclear', 'DE'),
    (r'Olkiluoto', 61.235, 21.447, 'Olkiluoto Nuclear', 'nuclear', 'FI'),
    (r'Forsmark', 60.408, 18.168, 'Forsmark Nuclear', 'nuclear', 'SE'),
]


def collect_drone_rss() -> List[Dict]:
    """
    Collect from aviation/defense RSS feeds, filtering for drone content.

    Uses the existing rss_collector pattern to fetch and filter articles.
    """
    print("\n  [Drone RSS] Collecting from aviation/defense feeds...")
    import feedparser

    drone_articles = []

    for feed_config in DRONE_RSS_FEEDS:
        try:
            feed = feedparser.parse(feed_config['url'])
            for entry in feed.entries[:30]:
                title = entry.get('title', '')
                summary = entry.get('summary', '') or entry.get('description', '')
                full_text = f"{title} {summary}".lower()

                # Filter for drone content
                if any(kw in full_text for kw in DRONE_KEYWORDS):
                    # Clean HTML
                    content = re.sub(r'<[^>]+>', ' ', summary)
                    content = re.sub(r'\s+', ' ', content).strip()

                    drone_articles.append({
                        'title': title,
                        'content': content,
                        'source_name': feed_config['name'],
                        'url': entry.get('link'),
                        'published_date': entry.get('published', ''),
                    })

            print(f"    {feed_config['name']}: checked")
        except Exception as e:
            print(f"    {feed_config['name']}: error - {e}")

    print(f"  [Drone RSS] Found {len(drone_articles)} drone-related articles")
    return drone_articles


def extract_drone_events(articles: List[Dict], use_claude: bool = False) -> List[Dict]:
    """
    Extract structured drone events from articles.

    Uses pattern matching by default, Claude extraction if enabled.
    """
    events = []
    for article in articles:
        try:
            if use_claude:
                extracted = extract_drone_events_with_claude(article)
            else:
                extracted = extract_drone_events_from_article(article)
            events.extend(extracted)
        except Exception as e:
            print(f"    Extraction error: {e}")
    return events


def calculate_proximity_score(event: Dict) -> Optional[float]:
    """
    Calculate distance to nearest sensitive site.

    Returns distance in km, or None if no coordinates.
    """
    lat = event.get('latitude')
    lon = event.get('longitude')
    if lat is None or lon is None:
        return None

    nearest = find_nearest_sensitive_site(lat, lon, max_distance_km=100)
    if nearest:
        return nearest['distance_km']
    return None


def detect_campaign_patterns(days: int = 7, min_cluster_size: int = 3) -> List[Dict]:
    """
    Detect clusters of drone sightings suggesting coordinated campaigns.

    Flags clusters where multiple sightings occur in the same region
    within a short timeframe.
    """
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        SELECT e.*, d.drone_type, d.flight_pattern, d.nearest_sensitive_site,
               d.distance_km, d.scramble_occurred
        FROM events e
        LEFT JOIN drone_events d ON e.id = d.event_id
        WHERE e.event_type = 'drone'
        AND e.event_date >= DATE('now', ? || ' days')
        ORDER BY e.country, e.event_date
    ''', (str(-days),))

    events = [dict(row) for row in cursor.fetchall()]
    conn.close()

    if not events:
        print(f"  No drone events in last {days} days for campaign detection")
        return []

    # Group by country
    by_country = {}
    for event in events:
        country = event.get('country', 'unknown')
        if country not in by_country:
            by_country[country] = []
        by_country[country].append(event)

    campaigns = []
    for country, country_events in by_country.items():
        if len(country_events) >= min_cluster_size:
            # Check if events are within a tight timeframe
            dates = sorted(set(e.get('event_date', '') for e in country_events if e.get('event_date')))
            if len(dates) >= 2:
                try:
                    first = datetime.strptime(dates[0], '%Y-%m-%d')
                    last = datetime.strptime(dates[-1], '%Y-%m-%d')
                    span_days = (last - first).days + 1
                except (ValueError, TypeError):
                    span_days = days

                campaigns.append({
                    'country': country,
                    'event_count': len(country_events),
                    'date_range': f"{dates[0]} to {dates[-1]}",
                    'span_days': span_days,
                    'intensity': round(len(country_events) / max(span_days, 1), 2),
                    'sites_targeted': list({
                        e.get('nearest_sensitive_site')
                        for e in country_events
                        if e.get('nearest_sensitive_site')
                    }),
                    'has_military_type': any(
                        e.get('drone_type') == 'suspected_military'
                        for e in country_events
                    ),
                    'scramble_count': sum(
                        1 for e in country_events if e.get('scramble_occurred')
                    ),
                })

    if campaigns:
        print(f"\n  Campaign patterns detected: {len(campaigns)}")
        for c in sorted(campaigns, key=lambda x: -x['intensity']):
            print(f"    {c['country']}: {c['event_count']} sightings over {c['span_days']} days "
                  f"(intensity: {c['intensity']}/day)")
            if c['sites_targeted']:
                print(f"      Sites: {', '.join(c['sites_targeted'][:5])}")
    else:
        print("  No campaign patterns detected")

    return campaigns


def get_drone_stats(days: int = 30) -> Dict:
    """Get summary statistics for drone sightings."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        SELECT COUNT(*) as total,
               COUNT(DISTINCT country) as countries,
               AVG(severity) as avg_severity,
               MAX(severity) as max_severity
        FROM events
        WHERE event_type = 'drone'
        AND event_date >= DATE('now', ? || ' days')
    ''', (str(-days),))
    row = dict(cursor.fetchone())

    cursor.execute('''
        SELECT country, COUNT(*) as count
        FROM events
        WHERE event_type = 'drone'
        AND event_date >= DATE('now', ? || ' days')
        AND country IS NOT NULL
        GROUP BY country
        ORDER BY count DESC
    ''', (str(-days),))
    by_country = {r['country']: r['count'] for r in cursor.fetchall()}

    conn.close()

    return {
        'total_sightings': row['total'],
        'countries_affected': row['countries'],
        'avg_severity': round(row['avg_severity'] or 0, 2),
        'max_severity': row['max_severity'],
        'by_country': by_country,
    }


def store_drone_event(event: Dict) -> Optional[int]:
    """Store a drone event, checking for duplicates first."""
    if check_duplicate_event(event):
        return None

    type_specific = event.pop('type_specific', {})
    event_id = store_event(
        event_type='drone',
        event_data=event,
        type_specific_data=type_specific,
    )
    return event_id


def run(
    use_claude: bool = False,
    scrape_wikipedia: bool = True,
    scrape_airprox: bool = True,
    collect_rss: bool = True,
    filter_articles: bool = True,
    days_back: int = 30,
    detect_campaigns: bool = True,
) -> Dict:
    """
    Daily orchestrator for drone activity tracking.

    Steps:
    1. Collect from aviation/defense RSS feeds
    2. Filter existing articles for drone keywords
    3. Scrape Wikipedia and Airprox Board
    4. Extract structured events
    5. Detect campaign patterns

    Returns:
        Collection statistics and campaign analysis.
    """
    print("\n" + "=" * 60)
    print("DRONE ACTIVITY TRACKER")
    print(f"Time: {datetime.now().isoformat()}")
    print("=" * 60)

    stats = {
        'timestamp': datetime.now().isoformat(),
        'events_extracted': 0,
        'events_stored': 0,
        'duplicates_skipped': 0,
        'by_source': {},
        'campaigns': [],
    }

    all_events = []

    # 1. Drone-specific RSS feeds
    if collect_rss:
        rss_articles = collect_drone_rss()
        rss_events = extract_drone_events(rss_articles, use_claude=use_claude)
        for e in rss_events:
            e['_source'] = 'drone_rss'
        all_events.extend(rss_events)
        stats['by_source']['drone_rss'] = len(rss_events)

    # 2. Filter existing database articles
    if filter_articles:
        print(f"\n  [DB Articles] Filtering for drone content (last {days_back} days)...")
        db_articles = filter_drone_articles(days_back=days_back)
        print(f"    Found {len(db_articles)} drone-related articles")
        db_events = extract_drone_events(db_articles, use_claude=use_claude)
        for e in db_events:
            e['_source'] = 'articles'
        all_events.extend(db_events)
        stats['by_source']['articles'] = len(db_events)

    # 3. Wikipedia scraping
    if scrape_wikipedia:
        print("\n  [Wikipedia] Scraping drone sightings...")
        wiki_events = scrape_wikipedia_drone_sightings()
        for e in wiki_events:
            e['_source'] = 'wikipedia'
        all_events.extend(wiki_events)
        stats['by_source']['wikipedia'] = len(wiki_events)

    # 4. Airprox Board
    if scrape_airprox:
        print("\n  [Airprox] Scraping UK Airprox Board...")
        airprox_events = scrape_airprox_reports()
        for e in airprox_events:
            e['_source'] = 'airprox'
        all_events.extend(airprox_events)
        stats['by_source']['airprox'] = len(airprox_events)

    # Store events
    print(f"\n--- Storing {len(all_events)} drone events ---")
    for event in all_events:
        stats['events_extracted'] += 1
        source = event.pop('_source', 'unknown')

        event_id = store_drone_event(event)
        if event_id:
            stats['events_stored'] += 1
            print(f"  Stored ID {event_id} from {source}: "
                  f"{event.get('location_text', 'Unknown')}")
        else:
            stats['duplicates_skipped'] += 1

    # 5. Campaign detection
    if detect_campaigns:
        print("\n--- Campaign Pattern Detection ---")
        stats['campaigns'] = detect_campaign_patterns(days=days_back)

    # Summary
    print(f"\n--- Drone Tracker Complete ---")
    print(f"Events extracted: {stats['events_extracted']}")
    print(f"Events stored: {stats['events_stored']}")
    print(f"Duplicates skipped: {stats['duplicates_skipped']}")
    print(f"By source: {stats['by_source']}")
    if stats['campaigns']:
        print(f"Campaign patterns: {len(stats['campaigns'])}")

    return stats


if __name__ == "__main__":
    from storage.database import init_database
    init_database()
    run(use_claude=False)
