"""
Diplomatic Events Tracker.

Tracks diplomatic incidents, expulsions, sanctions actions,
border closures, and escalation patterns.

Collects from government/think tank RSS feeds, GDELT API,
and mines existing articles for diplomatic content.
"""

import re
import sqlite3
import feedparser
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).parent.parent.parent))

from storage.database import store_event, get_connection
from collectors.diplomatic.gdelt_client import query_gdelt_events

# Diplomatic keywords for filtering
DIPLOMATIC_KEYWORDS = [
    'expelled diplomat', 'persona non grata', 'diplomatic incident',
    'ambassador summoned', 'ambassador recalled', 'diplomatic row',
    'sanctions', 'counter-sanctions', 'reciprocal measures',
    'border closure', 'border closed', 'travel ban',
    'trade embargo', 'asset freeze',
    'diplomatic expulsion', 'consulate closed',
    'treaty violation', 'treaty withdrawal',
    'military buildup', 'troops deployed',
    'ceasefire', 'peace talks', 'escalation',
    'de-escalation', 'diplomatic crisis',
    'foreign minister summoned', 'foreign ministry statement',
    'retaliatory', 'retaliation',
]

# Diplomatic RSS feeds
DIPLOMATIC_FEEDS = [
    {
        'name': 'UK FCDO',
        'url': 'https://www.gov.uk/government/organisations/foreign-commonwealth-development-office.atom',
        'focus': 'uk_government',
        'default_country': 'UK',
    },
    {
        'name': 'EU External Action',
        'url': 'https://www.eeas.europa.eu/eeas/rss_en',
        'focus': 'eu_foreign_policy',
    },
    {
        'name': 'International Crisis Group',
        'url': 'https://www.crisisgroup.org/rss.xml',
        'focus': 'conflict_analysis',
    },
    {
        'name': 'Brookings Foreign Policy',
        'url': 'https://www.brookings.edu/topic/foreign-policy/feed/',
        'focus': 'policy_analysis',
    },
    {
        'name': 'Carnegie Endowment',
        'url': 'https://carnegieendowment.org/rss/solr/?fa=recentPubs',
        'focus': 'international_affairs',
    },
    {
        'name': 'Chatham House',
        'url': 'https://www.chathamhouse.org/rss',
        'focus': 'international_affairs',
    },
    {
        'name': 'RUSI',
        'url': 'https://rusi.org/rss.xml',
        'focus': 'security_defense',
    },
]

# Country extraction patterns (reuse from incident_feeds)
COUNTRY_PATTERNS = {
    'RU': [r'\brussia\w*\b', r'\bmoscow\b', r'\bkremlin\b', r'\bputin\b'],
    'BY': [r'\bbelarus\w*\b', r'\bminsk\b', r'\blukashenko\b'],
    'CN': [r'\bchin\w*\b', r'\bbeijing\b', r'\bxi jinping\b'],
    'IR': [r'\biran\w*\b', r'\btehran\b'],
    'KP': [r'\bnorth korea\w*\b', r'\bdprk\b', r'\bpyongyang\b'],
    'GB': [r'\buk\b', r'\bbritish\b', r'\bbrit\w*\b', r'\blondon\b', r'\bstarmer\b'],
    'US': [r'\bunited states\b', r'\bamerican\b', r'\bwashington\b', r'\btrump\b'],
    'DE': [r'\bgerman\w*\b', r'\bberlin\b', r'\bscholz\b'],
    'FR': [r'\bfrench\b', r'\bfrance\b', r'\bparis\b', r'\bmacron\b'],
    'PL': [r'\bpol\w*\b', r'\bwarsaw\b', r'\btusk\b'],
    'UA': [r'\bukrain\w*\b', r'\bkyiv\b', r'\bzelensky\b'],
    'EE': [r'\bestoni\w*\b', r'\btallinn\b'],
    'LT': [r'\blithuani\w*\b', r'\bvilnius\b'],
    'LV': [r'\blatvi\w*\b', r'\briga\b'],
    'FI': [r'\bfinni\w*\b', r'\bhelsinki\b'],
    'SE': [r'\bswed\w*\b', r'\bstockholm\b'],
    'NO': [r'\bnorweg\w*\b', r'\boslo\b'],
    'NL': [r'\bdutch\b', r'\bnetherlands\b', r'\bhague\b'],
    'CZ': [r'\bczech\b', r'\bprague\b'],
    'RO': [r'\bromani\w*\b', r'\bbucharest\b'],
    'MD': [r'\bmoldov\w*\b', r'\bchisinau\b'],
    'TR': [r'\bturk\w*\b', r'\bankara\b', r'\berdogan\b'],
}

# Capital city coordinates for geocoding diplomatic events
CAPITAL_COORDINATES = {
    'RU': (55.751, 37.618, 'Moscow'),
    'BY': (53.900, 27.567, 'Minsk'),
    'CN': (39.904, 116.391, 'Beijing'),
    'IR': (35.689, 51.389, 'Tehran'),
    'KP': (39.019, 125.738, 'Pyongyang'),
    'GB': (51.507, -0.128, 'London'),
    'US': (38.895, -77.037, 'Washington'),
    'DE': (52.520, 13.405, 'Berlin'),
    'FR': (48.857, 2.352, 'Paris'),
    'PL': (52.230, 21.012, 'Warsaw'),
    'UA': (50.450, 30.523, 'Kyiv'),
    'EE': (59.437, 24.754, 'Tallinn'),
    'LT': (54.687, 25.280, 'Vilnius'),
    'LV': (56.946, 24.106, 'Riga'),
    'FI': (60.170, 24.941, 'Helsinki'),
    'SE': (59.329, 18.069, 'Stockholm'),
    'NO': (59.914, 10.752, 'Oslo'),
    'NL': (52.370, 4.895, 'Amsterdam'),
    'CZ': (50.076, 14.438, 'Prague'),
    'RO': (44.426, 26.102, 'Bucharest'),
    'MD': (47.010, 28.864, 'Chisinau'),
    'TR': (39.934, 32.866, 'Ankara'),
}


def extract_countries(text: str) -> List[str]:
    """Extract country codes from text."""
    if not text:
        return []
    text_lower = text.lower()
    found = set()
    for code, patterns in COUNTRY_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, text_lower, re.IGNORECASE):
                found.add(code)
                break
    return list(found)


def classify_diplomatic_action(text: str) -> str:
    """Classify the type of diplomatic action described."""
    text_lower = text.lower()
    actions = {
        'expulsion': ['expelled', 'expulsion', 'persona non grata', 'png'],
        'sanctions': ['sanctions', 'asset freeze', 'travel ban', 'embargo'],
        'recall': ['recalled ambassador', 'withdrew ambassador'],
        'summons': ['summoned ambassador', 'summoned envoy', 'called in ambassador'],
        'statement': ['condemned', 'urged', 'called on', 'expressed concern', 'strongly worded'],
        'border_action': ['border closure', 'border closed', 'crossing closed'],
        'military': ['troops deployed', 'military buildup', 'exercises', 'mobilization'],
        'treaty': ['treaty violation', 'treaty withdrawal', 'suspended agreement'],
        'ceasefire': ['ceasefire', 'peace talks', 'negotiations'],
    }
    for action, keywords in actions.items():
        if any(kw in text_lower for kw in keywords):
            return action
    return 'statement'


def score_escalation(action: str, text: str) -> str:
    """
    Classify escalation level based on diplomatic action type.

    Returns: 'routine', 'significant', 'severe', 'crisis'
    """
    crisis_indicators = ['military buildup', 'troops deployed', 'mobilization',
                         'border closed', 'airspace closed', 'martial law']
    severe_indicators = ['expelled', 'expulsion', 'sanctions', 'treaty violation',
                         'recalled ambassador', 'embassy closed']
    significant_indicators = ['summoned', 'condemned', 'travel ban', 'asset freeze',
                              'border closure', 'exercises']

    text_lower = text.lower()

    if any(kw in text_lower for kw in crisis_indicators):
        return 'crisis'
    if any(kw in text_lower for kw in severe_indicators):
        return 'severe'
    if action in ('expulsion', 'sanctions', 'recall', 'military', 'treaty'):
        return 'severe'
    if any(kw in text_lower for kw in significant_indicators):
        return 'significant'
    if action in ('summons', 'border_action'):
        return 'significant'
    return 'routine'


def collect_diplomatic_rss() -> List[Dict]:
    """Collect from government/think tank RSS feeds."""
    print("\n  [Diplomatic RSS] Collecting from feeds...")

    articles = []
    for feed_config in DIPLOMATIC_FEEDS:
        try:
            feed = feedparser.parse(feed_config['url'])
            for entry in feed.entries[:20]:
                title = entry.get('title', '')
                summary = entry.get('summary', '') or entry.get('description', '')

                content = re.sub(r'<[^>]+>', ' ', summary)
                content = re.sub(r'\s+', ' ', content).strip()

                articles.append({
                    'title': title,
                    'content': content,
                    'source_name': feed_config['name'],
                    'url': entry.get('link'),
                    'published_date': entry.get('published', ''),
                    'default_country': feed_config.get('default_country'),
                })

            print(f"    {feed_config['name']}: checked")
        except Exception as e:
            print(f"    {feed_config['name']}: error - {e}")

    print(f"  [Diplomatic RSS] Collected {len(articles)} articles")
    return articles


def filter_diplomatic_articles(articles: List[Dict]) -> List[Dict]:
    """Filter articles for diplomatic content."""
    filtered = []
    for article in articles:
        text = f"{article.get('title', '')} {article.get('content', '')}".lower()
        if any(kw in text for kw in DIPLOMATIC_KEYWORDS):
            filtered.append(article)
    return filtered


def extract_diplomatic_events(articles: List[Dict]) -> List[Dict]:
    """Extract structured diplomatic events from articles."""
    events = []

    for article in articles:
        text = f"{article.get('title', '')} {article.get('content', '')}"
        text_lower = text.lower()

        # Must contain diplomatic keywords
        if not any(kw in text_lower for kw in DIPLOMATIC_KEYWORDS):
            continue

        # Extract countries
        countries = extract_countries(text)
        if not countries:
            if article.get('default_country'):
                countries = [article['default_country']]
            else:
                continue

        # Identify initiating and target countries
        # Heuristic: adversary countries (RU, BY, CN, IR, KP) are usually initiators
        adversaries = {'RU', 'BY', 'CN', 'IR', 'KP'}
        initiating = [c for c in countries if c in adversaries]
        targets = [c for c in countries if c not in adversaries]

        if not initiating and not targets:
            initiating = countries[:1]
            targets = countries[1:2] if len(countries) > 1 else []

        # Classify action and escalation
        action = classify_diplomatic_action(text)
        escalation = score_escalation(action, text)

        # Geocode using target country capital
        primary_country = targets[0] if targets else (initiating[0] if initiating else countries[0])
        coords = CAPITAL_COORDINATES.get(primary_country, (None, None, None))

        # Severity based on escalation
        severity_map = {'routine': 2, 'significant': 3, 'severe': 4, 'crisis': 5}
        severity = severity_map.get(escalation, 2)

        # Extract date
        event_date = _extract_date(article)

        event = {
            'event_type': 'diplomatic',
            'event_date': event_date,
            'location_text': coords[2] if coords[2] else primary_country,
            'latitude': coords[0],
            'longitude': coords[1],
            'country': primary_country,
            'severity': severity,
            'confidence': 0.6,
            'source_type': 'rss',
            'source_name': article.get('source_name'),
            'source_url': article.get('url'),
            'summary': article.get('title', '')[:500],
        }

        type_specific = {
            'initiating_country': initiating[0] if initiating else None,
            'target_country': targets[0] if targets else None,
            'diplomatic_action': action,
            'escalation_level': escalation,
            'stated_reason': None,
            'underlying_issue': None,
        }

        event['type_specific'] = type_specific
        events.append(event)

    return events


def collect_gdelt_events(days_back: int = 3) -> List[Dict]:
    """
    Query GDELT for diplomatic events involving monitored countries.
    """
    print(f"\n  [GDELT] Querying diplomatic events (last {days_back} days)...")

    try:
        gdelt_events = query_gdelt_events(days_back=days_back)
        print(f"  [GDELT] Retrieved {len(gdelt_events)} events")

        events = []
        for ge in gdelt_events:
            event = {
                'event_type': 'diplomatic',
                'event_date': ge.get('date', datetime.now().strftime('%Y-%m-%d')),
                'location_text': ge.get('location_text'),
                'latitude': ge.get('latitude'),
                'longitude': ge.get('longitude'),
                'country': ge.get('target_country') or ge.get('actor1_country'),
                'severity': ge.get('severity', 3),
                'confidence': 0.7,
                'source_type': 'gdelt',
                'source_name': 'GDELT',
                'source_url': ge.get('source_url'),
                'summary': ge.get('summary'),
            }

            type_specific = {
                'initiating_country': ge.get('actor1_country'),
                'target_country': ge.get('actor2_country'),
                'diplomatic_action': ge.get('event_type', 'statement'),
                'escalation_level': ge.get('escalation_level', 'routine'),
            }

            event['type_specific'] = type_specific
            events.append(event)

        return events

    except Exception as e:
        print(f"  [GDELT] Error: {e}")
        return []


def mine_existing_articles(days_back: int = 30) -> List[Dict]:
    """Mine existing database articles for diplomatic content."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    keyword_conditions = ' OR '.join(
        ['(a.title LIKE ? OR a.content LIKE ?)' for _ in DIPLOMATIC_KEYWORDS[:10]]
    )
    params = []
    for kw in DIPLOMATIC_KEYWORDS[:10]:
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
            WHERE event_type = 'diplomatic' AND source_article_id IS NOT NULL
        )
        ORDER BY a.published_date DESC
        LIMIT 100
    '''

    cursor.execute(query, params)
    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return articles


def track_bilateral_relations(days: int = 30) -> Dict:
    """
    Monitor tone between key country pairs over time.

    Returns trends for monitored bilateral relationships.
    """
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        SELECT d.initiating_country, d.target_country, d.escalation_level,
               d.diplomatic_action, e.event_date, e.severity
        FROM diplomatic_events d
        JOIN events e ON d.event_id = e.id
        WHERE e.event_date >= DATE('now', ? || ' days')
        ORDER BY e.event_date DESC
    ''', (str(-days),))

    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()

    # Group by country pair
    pairs = {}
    for row in rows:
        pair_key = f"{row.get('initiating_country', '?')}-{row.get('target_country', '?')}"
        if pair_key not in pairs:
            pairs[pair_key] = {
                'events': [],
                'escalation_counts': {},
                'avg_severity': 0,
            }
        pairs[pair_key]['events'].append(row)
        esc = row.get('escalation_level', 'routine')
        pairs[pair_key]['escalation_counts'][esc] = \
            pairs[pair_key]['escalation_counts'].get(esc, 0) + 1

    # Calculate averages
    for pair_key, data in pairs.items():
        severities = [e.get('severity', 0) for e in data['events']]
        data['avg_severity'] = round(sum(severities) / len(severities), 2) if severities else 0
        data['event_count'] = len(data['events'])
        del data['events']  # Don't return full event list

    if pairs:
        print(f"\n  Bilateral relations (last {days} days):")
        for pair, info in sorted(pairs.items(), key=lambda x: -x[1]['avg_severity']):
            print(f"    {pair}: {info['event_count']} events, "
                  f"avg severity {info['avg_severity']}, "
                  f"escalations: {info['escalation_counts']}")

    return pairs


def check_diplomatic_duplicate(event: Dict) -> bool:
    """Check for duplicate diplomatic events."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT COUNT(*) FROM events
        WHERE event_type = 'diplomatic'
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


def run(days_back: int = 30, gdelt_days: int = 3) -> Dict:
    """
    Daily orchestrator for diplomatic event tracking.

    Steps:
    1. Collect from government/think tank RSS feeds
    2. Query GDELT for diplomatic events
    3. Mine existing articles
    4. Extract and classify events
    5. Track bilateral relations

    Returns:
        Collection statistics.
    """
    print("\n" + "=" * 60)
    print("DIPLOMATIC EVENTS TRACKER")
    print(f"Time: {datetime.now().isoformat()}")
    print("=" * 60)

    stats = {
        'timestamp': datetime.now().isoformat(),
        'events_extracted': 0,
        'events_stored': 0,
        'duplicates_skipped': 0,
        'by_source': {},
        'bilateral': {},
    }

    all_events = []

    # 1. Diplomatic RSS feeds
    rss_articles = collect_diplomatic_rss()
    filtered = filter_diplomatic_articles(rss_articles)
    print(f"\n  Diplomatic articles from RSS: {len(filtered)}")
    rss_events = extract_diplomatic_events(filtered)
    all_events.extend(rss_events)
    stats['by_source']['rss'] = len(rss_events)

    # 2. GDELT events
    gdelt_events = collect_gdelt_events(days_back=gdelt_days)
    all_events.extend(gdelt_events)
    stats['by_source']['gdelt'] = len(gdelt_events)

    # 3. Mine existing articles
    print(f"\n  [DB Mining] Searching existing articles...")
    db_articles = mine_existing_articles(days_back=days_back)
    print(f"    Found {len(db_articles)} diplomatic articles in DB")
    db_events = extract_diplomatic_events(db_articles)
    all_events.extend(db_events)
    stats['by_source']['articles'] = len(db_events)

    # 4. Store events
    print(f"\n--- Storing {len(all_events)} diplomatic events ---")
    for event in all_events:
        stats['events_extracted'] += 1

        if check_diplomatic_duplicate(event):
            stats['duplicates_skipped'] += 1
            continue

        type_specific = event.pop('type_specific', {})
        event_id = store_event('diplomatic', event, type_specific)
        if event_id:
            stats['events_stored'] += 1
            print(f"  Stored ID {event_id}: {event.get('summary', '')[:60]}")

    # 5. Bilateral relations tracking
    stats['bilateral'] = track_bilateral_relations(days=days_back)

    print(f"\n--- Diplomatic Tracker Complete ---")
    print(f"Events extracted: {stats['events_extracted']}")
    print(f"Events stored: {stats['events_stored']}")
    print(f"Duplicates skipped: {stats['duplicates_skipped']}")
    print(f"By source: {stats['by_source']}")

    return stats


def _extract_date(article: Dict) -> str:
    """Extract date from article."""
    pub = article.get('published_date', '')
    if pub and len(pub) >= 10 and pub[4:5] == '-':
        return pub[:10]
    return datetime.now().strftime('%Y-%m-%d')


if __name__ == "__main__":
    from storage.database import init_database
    init_database()
    run()
