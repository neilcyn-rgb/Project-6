"""
Drone Sighting Collector for Narrative Mapping System.

Collects drone sighting data from multiple sources:
1. UK Airprox Board - Official near-miss reports
2. Wikipedia - Aggregated European drone sightings
3. News sources - Filtered RSS articles
4. Claude extraction - AI-powered event extraction from text

Data sources:
- UK Airprox Board: https://www.airproxboard.org.uk/
- Wikipedia 2025 European drone sightings
- Forces News / MOD announcements
- General news filtered for drone keywords
"""

import re
import json
import sqlite3
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from pathlib import Path
import sys
import os

# Fix Windows console encoding
if sys.platform == 'win32':
    os.environ['PYTHONUTF8'] = '1'

sys.path.append(str(Path(__file__).parent.parent))

from config.settings import DATABASE_PATH, CONFIG_DIR
from storage.database import store_event, get_connection
from events.models import find_nearest_sensitive_site

# Drone-related keywords for filtering
DRONE_KEYWORDS = [
    'drone', 'drones', 'uav', 'uas', 'unmanned aerial',
    'quadcopter', 'multirotor', 'fixed-wing drone',
    'drone sighting', 'drone sightings', 'unidentified drone',
    'airspace violation', 'airspace incursion',
    'military base drone', 'airport drone',
    'no-fly zone drone', 'restricted airspace',
]

# Location patterns for UK military bases
UK_MILITARY_PATTERNS = [
    (r'RAF\s+Lakenheath', 52.409, 0.561, 'RAF Lakenheath', 'military_base'),
    (r'RAF\s+Mildenhall', 52.362, 0.486, 'RAF Mildenhall', 'military_base'),
    (r'RAF\s+Feltwell', 52.525, 0.511, 'RAF Feltwell', 'military_base'),
    (r'RAF\s+Marham', 52.648, 0.550, 'RAF Marham', 'military_base'),
    (r'RAF\s+Coningsby', 53.093, -0.166, 'RAF Coningsby', 'military_base'),
    (r'RAF\s+Lossiemouth', 57.706, -3.343, 'RAF Lossiemouth', 'military_base'),
    (r'RAF\s+Waddington', 53.166, -0.523, 'RAF Waddington', 'military_base'),
    (r'RAF\s+Fairford', 51.682, -1.790, 'RAF Fairford', 'military_base'),
    (r'RAF\s+Brize\s*Norton', 51.750, -1.584, 'RAF Brize Norton', 'military_base'),
    (r'Faslane|HMNB\s+Clyde', 56.067, -4.820, 'HMNB Clyde', 'naval_base'),
    (r'Sellafield', 54.420, -3.498, 'Sellafield', 'nuclear'),
    (r'Sizewell', 52.213, 1.619, 'Sizewell', 'nuclear'),
    (r'GCHQ|Cheltenham', 51.899, -2.124, 'GCHQ', 'intelligence'),
    (r'Gatwick', 51.148, -0.190, 'Gatwick Airport', 'airport'),
    (r'Heathrow', 51.470, -0.454, 'Heathrow Airport', 'airport'),
    (r'Stansted', 51.885, 0.235, 'Stansted Airport', 'airport'),
]

# European location patterns
EUROPE_PATTERNS = [
    (r'Ramstein', 49.437, 7.600, 'Ramstein Air Base', 'military_base'),
    (r'Copenhagen\s+airport|Kastrup', 55.618, 12.656, 'Copenhagen Airport', 'airport'),
    (r'Oslo\s+airport|Gardermoen', 60.194, 11.100, 'Oslo Airport', 'airport'),
    (r'Rzeszów|Jasionka', 50.110, 22.019, 'Rzeszów Airport', 'airport'),
]


def extract_location_from_text(text: str) -> Optional[Dict]:
    """
    Extract location information from text using pattern matching.

    Returns dict with lat, lon, name, type if found.
    """
    if not text:
        return None

    text_lower = text.lower()

    # Check UK military patterns
    for pattern, lat, lon, name, site_type in UK_MILITARY_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return {
                'latitude': lat,
                'longitude': lon,
                'location_text': name,
                'nearest_sensitive_site': name,
                'site_type': site_type,
                'country': 'UK'
            }

    # Check European patterns
    for pattern, lat, lon, name, site_type in EUROPE_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            # Determine country from name
            country = 'DE' if 'Ramstein' in name else 'DK' if 'Copenhagen' in name else 'NO' if 'Oslo' in name else 'PL' if 'Rzeszów' in name else None
            return {
                'latitude': lat,
                'longitude': lon,
                'location_text': name,
                'nearest_sensitive_site': name,
                'site_type': site_type,
                'country': country
            }

    return None


def extract_date_from_text(text: str) -> Optional[str]:
    """
    Extract date from text, return in YYYY-MM-DD format.
    """
    if not text:
        return None

    # Pattern: "22 November 2024", "November 22, 2024", etc.
    patterns = [
        r'(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})',
        r'(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),?\s+(\d{4})',
        r'(\d{4})-(\d{2})-(\d{2})',
        r'(\d{1,2})/(\d{1,2})/(\d{4})',
    ]

    month_map = {
        'january': '01', 'february': '02', 'march': '03', 'april': '04',
        'may': '05', 'june': '06', 'july': '07', 'august': '08',
        'september': '09', 'october': '10', 'november': '11', 'december': '12'
    }

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            groups = match.groups()
            try:
                if len(groups) == 3:
                    # Try different formats
                    if groups[1].lower() in month_map:
                        # Day Month Year
                        day = groups[0].zfill(2)
                        month = month_map[groups[1].lower()]
                        year = groups[2]
                        return f"{year}-{month}-{day}"
                    elif groups[0].lower() in month_map:
                        # Month Day Year
                        month = month_map[groups[0].lower()]
                        day = groups[1].zfill(2)
                        year = groups[2]
                        return f"{year}-{month}-{day}"
                    elif len(groups[0]) == 4:
                        # YYYY-MM-DD
                        return f"{groups[0]}-{groups[1]}-{groups[2]}"
                    else:
                        # DD/MM/YYYY
                        return f"{groups[2]}-{groups[1].zfill(2)}-{groups[0].zfill(2)}"
            except:
                continue

    return None


def classify_drone_type(text: str) -> str:
    """Classify drone type from description."""
    text_lower = text.lower()

    if any(kw in text_lower for kw in ['fixed-wing', 'fixed wing', 'airplane-style']):
        return 'fixed_wing'
    elif any(kw in text_lower for kw in ['military', 'state actor', 'sophisticated', 'large']):
        return 'suspected_military'
    elif any(kw in text_lower for kw in ['quadcopter', 'multirotor', 'quad', 'dji', 'consumer']):
        return 'multirotor'
    else:
        return 'unknown'


def classify_flight_pattern(text: str) -> str:
    """Classify flight pattern from description."""
    text_lower = text.lower()

    if any(kw in text_lower for kw in ['surveillance', 'watching', 'observing', 'monitoring']):
        return 'surveillance'
    elif any(kw in text_lower for kw in ['circling', 'orbit', 'circled']):
        return 'circling'
    elif any(kw in text_lower for kw in ['hovering', 'stationary', 'hoverin']):
        return 'hovering'
    elif any(kw in text_lower for kw in ['transit', 'passing', 'flew over', 'crossed']):
        return 'transit'
    else:
        return None


def assess_severity(text: str, location: Optional[Dict]) -> int:
    """
    Assess severity of drone sighting (1-5 scale).

    Factors:
    - Proximity to sensitive site
    - Type of site (nuclear/military = higher)
    - Official response (scramble = higher)
    - Number of drones
    - Duration
    """
    severity = 2  # Base severity

    text_lower = text.lower()

    # Proximity to sensitive site
    if location:
        site_type = location.get('site_type', '')
        if site_type == 'nuclear':
            severity += 2
        elif site_type in ['military_base', 'naval_base']:
            severity += 1
        elif site_type == 'intelligence':
            severity += 2

    # Official response indicators
    if any(kw in text_lower for kw in ['scramble', 'jets scrambled', 'intercepted', 'f-15', 'f-35', 'typhoon']):
        severity += 1
    if any(kw in text_lower for kw in ['airspace closed', 'flights cancelled', 'airport closed', 'grounded']):
        severity += 1

    # Multiple drones
    if any(kw in text_lower for kw in ['multiple drone', 'several drone', 'swarm', '10 drone', '15 drone', 'dozens']):
        severity += 1

    # Sustained activity
    if any(kw in text_lower for kw in ['hours', 'persistent', 'multiple nights', 'several nights', 'ongoing']):
        severity += 1

    return min(severity, 5)


def filter_drone_articles(days_back: int = 30) -> List[Dict]:
    """
    Filter existing articles in database for drone-related content.

    Returns articles that mention drones but haven't been processed for drone events yet.
    """
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Build keyword search
    keyword_conditions = ' OR '.join([f"(a.title LIKE ? OR a.content LIKE ?)" for _ in DRONE_KEYWORDS])
    params = []
    for kw in DRONE_KEYWORDS:
        params.extend([f'%{kw}%', f'%{kw}%'])

    # Add date filter
    params.append(f'-{days_back} days')

    query = f'''
        SELECT a.id, a.title, a.content, a.source_name, a.published_date, a.url
        FROM articles a
        WHERE ({keyword_conditions})
        AND a.collected_date >= DATE('now', ?)
        AND a.id NOT IN (
            SELECT DISTINCT source_article_id
            FROM events
            WHERE event_type = 'drone' AND source_article_id IS NOT NULL
        )
        ORDER BY a.published_date DESC
        LIMIT 100
    '''

    cursor.execute(query, params)
    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return articles


def extract_drone_events_from_article(article: Dict) -> List[Dict]:
    """
    Extract drone events from a single article using pattern matching.

    For more sophisticated extraction, use Claude-based extraction.
    """
    events = []

    title = article.get('title', '')
    content = article.get('content', '')
    full_text = f"{title} {content}"

    # Check if this is actually about drone sightings
    if not any(kw in full_text.lower() for kw in DRONE_KEYWORDS):
        return []

    # Extract location
    location = extract_location_from_text(full_text)
    if not location:
        # Try to extract country at least
        if 'uk' in full_text.lower() or 'britain' in full_text.lower() or 'england' in full_text.lower():
            location = {'country': 'UK'}
        elif 'germany' in full_text.lower() or 'german' in full_text.lower():
            location = {'country': 'DE'}

    # Extract date
    event_date = extract_date_from_text(full_text)
    if not event_date:
        # Use article published date
        event_date = article.get('published_date', '')[:10] if article.get('published_date') else datetime.now().strftime('%Y-%m-%d')

    # Classify drone type and pattern
    drone_type = classify_drone_type(full_text)
    flight_pattern = classify_flight_pattern(full_text)

    # Assess severity
    severity = assess_severity(full_text, location)

    # Build event
    event = {
        'event_type': 'drone',
        'event_date': event_date,
        'location_text': location.get('location_text') if location else None,
        'latitude': location.get('latitude') if location else None,
        'longitude': location.get('longitude') if location else None,
        'country': location.get('country') if location else None,
        'severity': severity,
        'confidence': 0.6,  # Pattern-matched, not verified
        'source_type': 'extracted',
        'source_name': article.get('source_name'),
        'source_url': article.get('url'),
        'source_article_id': article.get('id'),
        'summary': title[:500]
    }

    # Type-specific data
    type_specific = {
        'drone_type': drone_type,
        'flight_pattern': flight_pattern,
        'nearest_sensitive_site': location.get('nearest_sensitive_site') if location else None,
        'site_type': location.get('site_type') if location else None,
    }

    # Calculate distance if we have coordinates
    if location and location.get('latitude') and location.get('longitude'):
        nearest = find_nearest_sensitive_site(location['latitude'], location['longitude'])
        if nearest:
            type_specific['nearest_sensitive_site'] = nearest['name']
            type_specific['site_type'] = nearest['type']
            type_specific['distance_km'] = nearest['distance_km']

    event['type_specific'] = type_specific
    events.append(event)

    return events


def extract_drone_events_with_claude(article: Dict) -> List[Dict]:
    """
    Use Claude to extract structured drone events from an article.

    This provides more accurate extraction than pattern matching.
    """
    try:
        import anthropic
        from config.settings import ANTHROPIC_API_KEY, CLAUDE_MODEL
    except ImportError:
        print("  Anthropic package not available, using pattern matching")
        return extract_drone_events_from_article(article)

    if not ANTHROPIC_API_KEY:
        return extract_drone_events_from_article(article)

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    prompt = f"""Analyze this news article and extract any drone sighting events. Return a JSON object.

Article Title: {article.get('title', '')}
Article Content: {article.get('content', '')[:4000]}
Source: {article.get('source_name', '')}
Published: {article.get('published_date', '')}

If the article describes drone sightings, extract the following information for each distinct sighting event:

{{
    "drone_events_found": true/false,
    "events": [
        {{
            "event_date": "YYYY-MM-DD",
            "event_time": "HH:MM" or null,
            "location_text": "description of location",
            "latitude": float or null,
            "longitude": float or null,
            "country": "two-letter code (UK, DE, FR, PL, etc.)",
            "drone_type": "fixed_wing|multirotor|suspected_military|unknown",
            "estimated_size": "small|medium|large|unknown",
            "flight_pattern": "surveillance|circling|hovering|transit|unknown",
            "number_of_drones": integer or null,
            "duration_minutes": integer or null,
            "altitude_feet": integer or null,
            "nearest_sensitive_site": "name of nearby military base, airport, nuclear site, etc." or null,
            "site_type": "military_base|naval_base|nuclear|airport|power|intelligence" or null,
            "distance_km": float or null,
            "official_response": "investigated|dismissed|no_comment|confirmed|scramble" or null,
            "scramble_occurred": true/false,
            "notam_issued": true/false,
            "severity": 1-5 (1=minor, 5=critical),
            "summary": "one sentence description"
        }}
    ]
}}

Important:
- Only extract actual drone sighting events, not general articles about drones
- Be conservative - only include information that is explicitly stated
- For UK RAF bases, use country code "UK"
- Severity should consider: proximity to sensitive sites, official response, number of drones, duration
- Return drone_events_found: false if no specific sighting events are described

Return ONLY the JSON object, no other text."""

    try:
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=2000,
            messages=[{"role": "user", "content": prompt}]
        )

        response_text = response.content[0].text

        # Parse JSON
        if "```json" in response_text:
            json_start = response_text.find("```json") + 7
            json_end = response_text.find("```", json_start)
            response_text = response_text[json_start:json_end].strip()
        elif "```" in response_text:
            json_start = response_text.find("```") + 3
            json_end = response_text.find("```", json_start)
            response_text = response_text[json_start:json_end].strip()

        result = json.loads(response_text)

        if not result.get('drone_events_found', False):
            return []

        events = []
        for event_data in result.get('events', []):
            event = {
                'event_type': 'drone',
                'event_date': event_data.get('event_date'),
                'event_time': event_data.get('event_time'),
                'location_text': event_data.get('location_text'),
                'latitude': event_data.get('latitude'),
                'longitude': event_data.get('longitude'),
                'country': event_data.get('country'),
                'severity': event_data.get('severity', 2),
                'confidence': 0.8,  # Claude extraction
                'source_type': 'extracted',
                'source_name': article.get('source_name'),
                'source_url': article.get('url'),
                'source_article_id': article.get('id'),
                'summary': event_data.get('summary')
            }

            type_specific = {
                'drone_type': event_data.get('drone_type'),
                'estimated_size': event_data.get('estimated_size'),
                'flight_pattern': event_data.get('flight_pattern'),
                'duration_minutes': event_data.get('duration_minutes'),
                'altitude_feet': event_data.get('altitude_feet'),
                'nearest_sensitive_site': event_data.get('nearest_sensitive_site'),
                'site_type': event_data.get('site_type'),
                'distance_km': event_data.get('distance_km'),
                'official_response': event_data.get('official_response'),
                'scramble_occurred': event_data.get('scramble_occurred', False),
                'notam_issued': event_data.get('notam_issued', False),
            }

            event['type_specific'] = type_specific
            events.append(event)

        return events

    except Exception as e:
        print(f"  Claude extraction error: {e}")
        return extract_drone_events_from_article(article)


def scrape_wikipedia_drone_sightings() -> List[Dict]:
    """
    Scrape the Wikipedia 2025 European drone sightings page for structured data.

    Returns list of drone events extracted from the page.
    """
    try:
        import httpx
        from bs4 import BeautifulSoup
    except ImportError:
        print("  httpx and beautifulsoup4 required for Wikipedia scraping")
        print("  Install with: pip install httpx beautifulsoup4")
        return []

    url = "https://en.wikipedia.org/wiki/2025_European_drone_sightings"
    print(f"  Fetching: {url}")

    try:
        response = httpx.get(url, follow_redirects=True, timeout=30)
        response.raise_for_status()
    except Exception as e:
        print(f"  Error fetching Wikipedia: {e}")
        return []

    soup = BeautifulSoup(response.text, 'html.parser')
    events = []

    # Look for tables with incident data
    tables = soup.find_all('table', class_='wikitable')

    for table in tables:
        rows = table.find_all('tr')[1:]  # Skip header

        for row in rows:
            cells = row.find_all(['td', 'th'])
            if len(cells) >= 3:
                try:
                    # Extract text from cells
                    cell_texts = [cell.get_text(strip=True) for cell in cells]

                    # Try to identify date, location, description columns
                    # Wikipedia tables vary, so we try multiple patterns
                    date_text = cell_texts[0] if len(cell_texts) > 0 else ''
                    location_text = cell_texts[1] if len(cell_texts) > 1 else ''
                    description = cell_texts[2] if len(cell_texts) > 2 else ''

                    # Extract date
                    event_date = extract_date_from_text(date_text)
                    if not event_date:
                        continue

                    # Extract location
                    location = extract_location_from_text(location_text + ' ' + description)

                    # Build event
                    event = {
                        'event_type': 'drone',
                        'event_date': event_date,
                        'location_text': location.get('location_text') if location else location_text,
                        'latitude': location.get('latitude') if location else None,
                        'longitude': location.get('longitude') if location else None,
                        'country': location.get('country') if location else None,
                        'severity': assess_severity(description, location),
                        'confidence': 0.7,  # Wikipedia sourced
                        'source_type': 'wikipedia',
                        'source_name': 'Wikipedia - 2025 European drone sightings',
                        'source_url': url,
                        'summary': description[:500] if description else None
                    }

                    type_specific = {
                        'drone_type': classify_drone_type(description),
                        'flight_pattern': classify_flight_pattern(description),
                        'nearest_sensitive_site': location.get('nearest_sensitive_site') if location else None,
                        'site_type': location.get('site_type') if location else None,
                    }

                    event['type_specific'] = type_specific
                    events.append(event)

                except Exception as e:
                    continue

    print(f"  Extracted {len(events)} events from Wikipedia")
    return events


def scrape_airprox_reports() -> List[Dict]:
    """
    Scrape UK Airprox Board for drone-related reports.

    Note: The Airprox Board may require different scraping approaches
    depending on their site structure.
    """
    try:
        import httpx
        from bs4 import BeautifulSoup
    except ImportError:
        print("  httpx and beautifulsoup4 required")
        return []

    base_url = "https://www.airproxboard.org.uk"
    drone_url = f"{base_url}/Topical-issues-and-themes/Drones/"

    print(f"  Fetching Airprox Board: {drone_url}")

    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (compatible; NarrativeMapper/1.0; research)',
        }
        response = httpx.get(drone_url, headers=headers, follow_redirects=True, timeout=30)
        response.raise_for_status()
    except Exception as e:
        print(f"  Error fetching Airprox Board: {e}")
        return []

    # Parse page for drone incident data
    soup = BeautifulSoup(response.text, 'html.parser')
    events = []

    # Look for incident reports - structure depends on the actual site
    # This is a template that may need adjustment based on actual HTML
    report_links = soup.find_all('a', href=re.compile(r'/Reports/'))

    for link in report_links[:20]:  # Limit to recent reports
        report_text = link.get_text(strip=True)
        href = link.get('href', '')

        if 'drone' in report_text.lower() or 'uas' in report_text.lower():
            # This is a drone-related report
            event = {
                'event_type': 'drone',
                'event_date': datetime.now().strftime('%Y-%m-%d'),  # Would need to extract actual date
                'source_type': 'official',
                'source_name': 'UK Airprox Board',
                'source_url': f"{base_url}{href}" if href.startswith('/') else href,
                'confidence': 0.9,  # Official source
                'summary': report_text[:500],
                'severity': 3,  # Airprox reports are by definition significant
            }

            type_specific = {
                'official_response': 'investigated',
            }

            event['type_specific'] = type_specific
            events.append(event)

    print(f"  Found {len(events)} Airprox drone reports")
    return events


def store_drone_event(event: Dict) -> Optional[int]:
    """Store a drone event in the database."""
    type_specific = event.pop('type_specific', {})

    event_id = store_event(
        event_type='drone',
        event_data=event,
        type_specific_data=type_specific
    )

    return event_id


def check_duplicate_event(event: Dict) -> bool:
    """
    Check if a similar drone event already exists.

    Considers: date, location, source
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Check for same date + similar location
    query = '''
        SELECT COUNT(*) FROM events
        WHERE event_type = 'drone'
        AND event_date = ?
        AND (location_text = ? OR (latitude = ? AND longitude = ?))
    '''

    params = [
        event.get('event_date'),
        event.get('location_text'),
        event.get('latitude'),
        event.get('longitude')
    ]

    cursor.execute(query, params)
    count = cursor.fetchone()[0]
    conn.close()

    return count > 0


def collect_drone_sightings(
    use_claude: bool = True,
    scrape_wikipedia: bool = True,
    scrape_airprox: bool = True,
    filter_articles: bool = True,
    days_back: int = 30
) -> Dict:
    """
    Main collection function - gathers drone sightings from all sources.

    Args:
        use_claude: Use Claude for article extraction (more accurate, uses API credits)
        scrape_wikipedia: Scrape Wikipedia aggregated data
        scrape_airprox: Scrape UK Airprox Board
        filter_articles: Filter existing RSS articles for drone content
        days_back: Number of days to look back for articles

    Returns:
        Statistics about the collection run
    """
    print("\n" + "="*60)
    print("DRONE SIGHTING COLLECTION")
    print(f"Time: {datetime.now().isoformat()}")
    print("="*60)

    stats = {
        'articles_processed': 0,
        'events_extracted': 0,
        'events_stored': 0,
        'duplicates_skipped': 0,
        'by_source': {
            'articles': 0,
            'wikipedia': 0,
            'airprox': 0
        }
    }

    all_events = []

    # 1. Filter and process existing articles
    if filter_articles:
        print(f"\n--- Processing RSS Articles (last {days_back} days) ---")
        articles = filter_drone_articles(days_back=days_back)
        print(f"Found {len(articles)} drone-related articles")

        for i, article in enumerate(articles, 1):
            print(f"[{i}/{len(articles)}] {article.get('title', '')[:60]}...")
            stats['articles_processed'] += 1

            if use_claude:
                events = extract_drone_events_with_claude(article)
            else:
                events = extract_drone_events_from_article(article)

            if events:
                print(f"  Extracted {len(events)} event(s)")
                for event in events:
                    event['_source'] = 'articles'
                all_events.extend(events)
                stats['by_source']['articles'] += len(events)

    # 2. Scrape Wikipedia
    if scrape_wikipedia:
        print("\n--- Scraping Wikipedia ---")
        wiki_events = scrape_wikipedia_drone_sightings()
        for event in wiki_events:
            event['_source'] = 'wikipedia'
        all_events.extend(wiki_events)
        stats['by_source']['wikipedia'] = len(wiki_events)

    # 3. Scrape Airprox Board
    if scrape_airprox:
        print("\n--- Scraping UK Airprox Board ---")
        airprox_events = scrape_airprox_reports()
        for event in airprox_events:
            event['_source'] = 'airprox'
        all_events.extend(airprox_events)
        stats['by_source']['airprox'] = len(airprox_events)

    # Store events
    print(f"\n--- Storing Events ---")
    print(f"Total events to process: {len(all_events)}")

    for event in all_events:
        stats['events_extracted'] += 1
        source = event.pop('_source', 'unknown')

        # Check for duplicates
        if check_duplicate_event(event):
            stats['duplicates_skipped'] += 1
            continue

        event_id = store_drone_event(event)
        if event_id:
            stats['events_stored'] += 1
            print(f"  Stored event ID {event_id} from {source}: {event.get('location_text', 'Unknown')}")

    print(f"\n--- Collection Complete ---")
    print(f"Articles processed: {stats['articles_processed']}")
    print(f"Events extracted: {stats['events_extracted']}")
    print(f"Events stored: {stats['events_stored']}")
    print(f"Duplicates skipped: {stats['duplicates_skipped']}")
    print(f"By source: {stats['by_source']}")

    return stats


if __name__ == "__main__":
    from storage.database import init_database

    # Initialize database
    init_database()

    # Run collection
    stats = collect_drone_sightings(
        use_claude=True,
        scrape_wikipedia=True,
        scrape_airprox=True,
        filter_articles=True,
        days_back=60
    )

    print(f"\nFinal stats: {stats}")
