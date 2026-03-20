"""
Shadow Fleet Tracker.

Tracks Russian shadow fleet vessel movements, AIS anomalies,
sanctions evasion, and infrastructure threats in European waters.

Collects from maritime RSS feeds, matches against a vessel watchlist,
and provides an AIS API adapter for paid data enrichment.
"""

import re
import json
import sqlite3
import feedparser
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).parent.parent.parent))

from storage.database import store_event, get_connection
from collectors.shadow_fleet.maritime_feeds import MARITIME_FEEDS
from collectors.shadow_fleet.ais_client import get_ais_client

# Shadow fleet keywords for filtering
SHADOW_FLEET_KEYWORDS = [
    'shadow fleet', 'dark fleet', 'ghost fleet',
    'ais off', 'ais gap', 'transponder off', 'transponder dark',
    'ship-to-ship transfer', 'sts transfer',
    'sanctions evasion', 'sanctions busting',
    'flag hopping', 'flag of convenience',
    'russian tanker', 'oil smuggling', 'maritime sanctions',
    'p&i club', 'insurance gap',
    'suspicious vessel', 'suspicious anchoring',
    'undersea cable', 'subsea cable', 'cable damage', 'anchor dragging',
    'nord stream', 'balticconnector', 'pipeline incident',
    'port state detention', 'port state control',
    'vessel seizure', 'tanker seizure',
    'oil price cap', 'price cap evasion',
]

# Sea area to coordinate mapping for maritime geocoding
SEA_AREA_COORDINATES = {
    'baltic sea': (58.0, 20.0),
    'baltic': (58.0, 20.0),
    'north sea': (56.0, 3.0),
    'english channel': (50.5, -1.0),
    'channel': (50.5, -1.0),
    'mediterranean': (38.0, 18.0),
    'black sea': (43.0, 34.0),
    'barents sea': (72.0, 35.0),
    'norwegian sea': (66.0, 5.0),
    'skagerrak': (57.8, 9.5),
    'kattegat': (57.0, 11.5),
    'danish straits': (55.5, 12.0),
    'strait of gibraltar': (36.0, -5.5),
    'bosphorus': (41.1, 29.0),
    'gulf of finland': (60.0, 26.0),
    'gulf of bothnia': (63.0, 20.0),
    'adriatic': (42.5, 15.5),
    'aegean': (39.0, 25.0),
    'celtic sea': (50.0, -8.0),
    'irish sea': (53.5, -5.0),
    'bay of biscay': (45.0, -5.0),
    'suez canal': (30.5, 32.3),
    'strait of hormuz': (26.6, 56.3),
    'cape of good hope': (-34.4, 18.5),
    'malacca strait': (3.0, 101.0),
}

# IMO pattern for vessel identification
IMO_PATTERN = re.compile(r'IMO\s*[:#]?\s*(\d{7})')
VESSEL_NAME_PATTERN = re.compile(r'(?:vessel|tanker|ship|mv|mt)\s+["\']?([A-Z][A-Za-z\s\-\.]{2,30})["\']?', re.IGNORECASE)


def load_vessel_watchlist() -> List[Dict]:
    """Load the known shadow fleet vessel watchlist."""
    watchlist_path = Path(__file__).parent / 'vessel_watchlist.json'
    try:
        with open(watchlist_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get('vessels', [])
    except FileNotFoundError:
        print("  Warning: vessel_watchlist.json not found")
        return []


def collect_maritime_rss() -> List[Dict]:
    """
    Fetch from maritime RSS feeds focused on sanctions evasion,
    AIS gaps, and vessel incidents.
    """
    print("\n  [Maritime RSS] Collecting from maritime feeds...")

    articles = []

    for feed_config in MARITIME_FEEDS:
        try:
            feed = feedparser.parse(feed_config['url'])
            for entry in feed.entries[:30]:
                title = entry.get('title', '')
                summary = entry.get('summary', '') or entry.get('description', '')

                # Clean HTML
                content = re.sub(r'<[^>]+>', ' ', summary)
                content = re.sub(r'\s+', ' ', content).strip()

                articles.append({
                    'title': title,
                    'content': content,
                    'source_name': feed_config['name'],
                    'url': entry.get('link'),
                    'published_date': entry.get('published', ''),
                })

            print(f"    {feed_config['name']}: checked")
        except Exception as e:
            print(f"    {feed_config['name']}: error - {e}")

    print(f"  [Maritime RSS] Collected {len(articles)} articles")
    return articles


def filter_shadow_fleet_articles(articles: List[Dict]) -> List[Dict]:
    """Filter articles for shadow fleet / maritime threat content."""
    filtered = []
    for article in articles:
        text = f"{article.get('title', '')} {article.get('content', '')}".lower()
        if any(kw in text for kw in SHADOW_FLEET_KEYWORDS):
            filtered.append(article)
    return filtered


def extract_vessel_events(articles: List[Dict]) -> List[Dict]:
    """
    Pattern-match vessel names, IMO numbers, and AIS keywords from text.
    """
    watchlist = load_vessel_watchlist()
    watchlist_imos = {v['imo'] for v in watchlist if v.get('imo')}
    watchlist_names = {v['vessel_name'].lower() for v in watchlist if v.get('vessel_name')}

    events = []
    for article in articles:
        text = f"{article.get('title', '')} {article.get('content', '')}"
        text_lower = text.lower()

        # Check for shadow fleet keywords
        if not any(kw in text_lower for kw in SHADOW_FLEET_KEYWORDS):
            continue

        # Extract IMO numbers
        imo_matches = IMO_PATTERN.findall(text)

        # Extract vessel names
        vessel_matches = VESSEL_NAME_PATTERN.findall(text)

        # Check against watchlist
        on_watchlist = False
        matched_vessel = None
        for imo in imo_matches:
            if imo in watchlist_imos:
                on_watchlist = True
                matched_vessel = next(
                    (v for v in watchlist if v.get('imo') == imo), None
                )
                break

        for name in vessel_matches:
            if name.strip().lower() in watchlist_names:
                on_watchlist = True
                matched_vessel = next(
                    (v for v in watchlist if v.get('vessel_name', '').lower() == name.strip().lower()),
                    None,
                )
                break

        # Geocode the event
        location = geocode_maritime_event(text)

        # Determine activity type
        activity_type = _classify_activity(text_lower)

        # Determine AIS status
        ais_status = _classify_ais_status(text_lower)

        # Extract event date
        event_date = _extract_date(article)

        severity = 3  # Base maritime severity
        if on_watchlist:
            severity += 1
        if ais_status in ('off', 'gap', 'spoofing_suspected'):
            severity += 1
        severity = min(severity, 5)

        event = {
            'event_type': 'shadow_fleet',
            'event_date': event_date,
            'location_text': location.get('location_text') if location else None,
            'latitude': location.get('latitude') if location else None,
            'longitude': location.get('longitude') if location else None,
            'country': location.get('country') if location else None,
            'severity': severity,
            'confidence': 0.7 if on_watchlist else 0.5,
            'source_type': 'rss',
            'source_name': article.get('source_name'),
            'source_url': article.get('url'),
            'summary': article.get('title', '')[:500],
        }

        type_specific = {
            'vessel_name': matched_vessel['vessel_name'] if matched_vessel else (
                vessel_matches[0].strip() if vessel_matches else None
            ),
            'vessel_imo': imo_matches[0] if imo_matches else (
                matched_vessel['imo'] if matched_vessel else None
            ),
            'vessel_flag': matched_vessel.get('flag') if matched_vessel else None,
            'vessel_type': matched_vessel.get('type') if matched_vessel else None,
            'activity_type': activity_type,
            'ais_status': ais_status,
            'on_sanctions_list': 1 if on_watchlist else 0,
            'sanctions_list_name': matched_vessel.get('source') if matched_vessel else None,
            'cargo_type': _classify_cargo(text_lower),
        }

        event['type_specific'] = type_specific
        events.append(event)

    return events


def geocode_maritime_event(text: str) -> Optional[Dict]:
    """
    Map sea areas and maritime locations to coordinates.
    """
    text_lower = text.lower()

    for area_name, (lat, lon) in SEA_AREA_COORDINATES.items():
        if area_name in text_lower:
            return {
                'latitude': lat,
                'longitude': lon,
                'location_text': area_name.title(),
                'country': None,
            }

    # Try port/country patterns
    port_patterns = [
        (r'ceuta', 35.889, -5.307, 'Ceuta', 'ES'),
        (r'piraeus', 37.942, 23.647, 'Piraeus', 'GR'),
        (r'kalamata', 37.021, 22.114, 'Kalamata', 'GR'),
        (r'istanbul', 41.009, 28.980, 'Istanbul', 'TR'),
        (r'novorossiysk', 44.724, 37.768, 'Novorossiysk', 'RU'),
        (r'murmansk', 68.970, 33.075, 'Murmansk', 'RU'),
        (r'ust-luga', 59.680, 28.400, 'Ust-Luga', 'RU'),
        (r'primorsk', 60.361, 28.634, 'Primorsk', 'RU'),
        (r'gdansk|gdynia', 54.520, 18.530, 'Gdansk', 'PL'),
        (r'rotterdam', 51.905, 4.465, 'Rotterdam', 'NL'),
        (r'antwerp', 51.260, 4.390, 'Antwerp', 'BE'),
        (r'hamburg', 53.542, 9.993, 'Hamburg', 'DE'),
        (r'gothenburg', 57.709, 11.967, 'Gothenburg', 'SE'),
        (r'tallinn', 59.437, 24.754, 'Tallinn', 'EE'),
    ]

    for pattern, lat, lon, name, country in port_patterns:
        if re.search(pattern, text_lower):
            return {
                'latitude': lat,
                'longitude': lon,
                'location_text': name,
                'country': country,
            }

    return None


def enrich_vessel_data(event: Dict) -> Dict:
    """
    Cross-reference vessel against watchlist and optionally AIS API.
    """
    watchlist = load_vessel_watchlist()
    type_specific = event.get('type_specific', {})
    imo = type_specific.get('vessel_imo')
    vessel_name = type_specific.get('vessel_name')

    # Check watchlist
    for vessel in watchlist:
        if (imo and vessel.get('imo') == imo) or \
           (vessel_name and vessel.get('vessel_name', '').lower() == vessel_name.lower()):
            type_specific['vessel_flag'] = type_specific.get('vessel_flag') or vessel.get('flag')
            type_specific['vessel_type'] = type_specific.get('vessel_type') or vessel.get('type')
            type_specific['on_sanctions_list'] = 1
            type_specific['sanctions_list_name'] = vessel.get('source')
            event['confidence'] = max(event.get('confidence', 0.5), 0.8)
            break

    # Try AIS API enrichment
    ais_client = get_ais_client()
    if ais_client and imo:
        try:
            position = ais_client.get_vessel_position(imo)
            if position:
                event['latitude'] = event.get('latitude') or position.get('latitude')
                event['longitude'] = event.get('longitude') or position.get('longitude')
        except Exception as e:
            pass  # AIS API optional

    event['type_specific'] = type_specific
    return event


def mine_existing_articles(days_back: int = 30) -> List[Dict]:
    """
    Mine existing articles in the database for shadow fleet mentions.
    """
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Build keyword search
    keyword_conditions = ' OR '.join(
        ['(a.title LIKE ? OR a.content LIKE ?)' for _ in SHADOW_FLEET_KEYWORDS[:15]]
    )
    params = []
    for kw in SHADOW_FLEET_KEYWORDS[:15]:
        params.extend([f'%{kw}%', f'%{kw}%'])
    params.append(f'-{days_back} days')

    query = f'''
        SELECT a.id, a.title, a.content, a.source_name, a.published_date, a.url
        FROM articles a
        WHERE ({keyword_conditions})
        AND a.collected_date >= DATE('now', ?)
        AND a.id NOT IN (
            SELECT DISTINCT source_article_id
            FROM events
            WHERE event_type = 'shadow_fleet' AND source_article_id IS NOT NULL
        )
        ORDER BY a.published_date DESC
        LIMIT 100
    '''

    cursor.execute(query, params)
    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return articles


def check_shadow_fleet_duplicate(event: Dict) -> bool:
    """Check for duplicate shadow fleet events."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT COUNT(*) FROM events
        WHERE event_type = 'shadow_fleet'
        AND event_date = ?
        AND (summary = ? OR (source_url IS NOT NULL AND source_url = ?))
    ''', (
        event.get('event_date'),
        event.get('summary'),
        event.get('source_url'),
    ))

    count = cursor.fetchone()[0]
    conn.close()
    return count > 0


def run(days_back: int = 30) -> Dict:
    """
    Daily orchestrator for shadow fleet tracking.

    Steps:
    1. Collect from maritime RSS feeds
    2. Filter for shadow fleet content
    3. Mine existing articles
    4. Extract vessel events
    5. Enrich with watchlist data
    6. Store events

    Returns:
        Collection statistics.
    """
    print("\n" + "=" * 60)
    print("SHADOW FLEET TRACKER")
    print(f"Time: {datetime.now().isoformat()}")
    print("=" * 60)

    stats = {
        'timestamp': datetime.now().isoformat(),
        'articles_collected': 0,
        'articles_filtered': 0,
        'events_extracted': 0,
        'events_stored': 0,
        'duplicates_skipped': 0,
        'watchlist_matches': 0,
    }

    all_events = []

    # 1. Collect from maritime RSS
    maritime_articles = collect_maritime_rss()
    stats['articles_collected'] = len(maritime_articles)

    # 2. Filter for shadow fleet content
    filtered_articles = filter_shadow_fleet_articles(maritime_articles)
    stats['articles_filtered'] = len(filtered_articles)
    print(f"\n  Shadow fleet articles from RSS: {len(filtered_articles)}")

    # 3. Extract events from filtered articles
    rss_events = extract_vessel_events(filtered_articles)
    all_events.extend(rss_events)

    # 4. Mine existing database articles
    print(f"\n  [DB Mining] Searching existing articles...")
    db_articles = mine_existing_articles(days_back=days_back)
    print(f"    Found {len(db_articles)} shadow fleet articles in DB")
    db_events = extract_vessel_events(db_articles)
    all_events.extend(db_events)

    # 5. Enrich and store
    print(f"\n--- Storing {len(all_events)} shadow fleet events ---")
    for event in all_events:
        stats['events_extracted'] += 1

        # Enrich with watchlist
        event = enrich_vessel_data(event)

        if event.get('type_specific', {}).get('on_sanctions_list'):
            stats['watchlist_matches'] += 1

        # Check duplicates
        if check_shadow_fleet_duplicate(event):
            stats['duplicates_skipped'] += 1
            continue

        # Store
        type_specific = event.pop('type_specific', {})
        event_id = store_event('shadow_fleet', event, type_specific)
        if event_id:
            stats['events_stored'] += 1
            print(f"  Stored ID {event_id}: {event.get('summary', '')[:60]}")

    print(f"\n--- Shadow Fleet Tracker Complete ---")
    print(f"Articles collected: {stats['articles_collected']}")
    print(f"Shadow fleet articles: {stats['articles_filtered']}")
    print(f"Events extracted: {stats['events_extracted']}")
    print(f"Events stored: {stats['events_stored']}")
    print(f"Watchlist matches: {stats['watchlist_matches']}")

    return stats


# --- Internal helpers ---

def _classify_activity(text: str) -> str:
    keywords = {
        'sts_transfer': ['ship-to-ship', 'sts transfer', 'sts operation'],
        'dark_transit': ['ais off', 'transponder off', 'dark transit', 'going dark'],
        'loitering': ['loitering', 'anchored', 'suspicious anchoring', 'drifting'],
        'cable_threat': ['cable damage', 'anchor dragging', 'subsea cable', 'undersea cable'],
        'port_detention': ['port state', 'detained', 'detention', 'seized'],
        'sanctions_evasion': ['sanctions evasion', 'sanctions busting', 'price cap', 'oil cap'],
    }
    for activity, kws in keywords.items():
        if any(kw in text for kw in kws):
            return activity
    return 'unknown'


def _classify_ais_status(text: str) -> str:
    if any(kw in text for kw in ['ais off', 'transponder off', 'going dark']):
        return 'off'
    if any(kw in text for kw in ['ais gap', 'transponder gap']):
        return 'gap'
    if any(kw in text for kw in ['spoofing', 'ais manipulation']):
        return 'spoofing_suspected'
    return 'unknown'


def _classify_cargo(text: str) -> Optional[str]:
    if any(kw in text for kw in ['crude oil', 'crude']):
        return 'crude_oil'
    if any(kw in text for kw in ['refined', 'diesel', 'fuel oil', 'petroleum']):
        return 'refined_products'
    if any(kw in text for kw in ['lng', 'natural gas', 'liquefied']):
        return 'lng'
    return None


def _extract_date(article: Dict) -> str:
    pub = article.get('published_date', '')
    if pub:
        try:
            from collectors.drone_collector import extract_date_from_text
            extracted = extract_date_from_text(pub)
            if extracted:
                return extracted
        except Exception:
            pass
        # Try ISO format
        if len(pub) >= 10 and pub[4] == '-':
            return pub[:10]
    return datetime.now().strftime('%Y-%m-%d')


if __name__ == "__main__":
    from storage.database import init_database
    init_database()
    run()
