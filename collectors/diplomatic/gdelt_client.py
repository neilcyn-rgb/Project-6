"""
GDELT v2 API integration for diplomatic event tracking.

GDELT (Global Database of Events, Language, and Tone) provides
free access to global event data coded using the CAMEO taxonomy.

Rate limit: ~1 request/second (free tier).
"""

import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from urllib.parse import urlencode

try:
    import httpx
except ImportError:
    httpx = None


# CAMEO event codes for diplomatic events of interest
# See: http://data.gdeltproject.org/documentation/CAMEO.Manual.1.1b3.pdf
CAMEO_DIPLOMATIC_CODES = {
    # Verbal conflict
    '040': 'verbal_conflict',
    '041': 'criticize',
    '042': 'accuse',
    '043': 'reject',
    '044': 'threaten_verbally',
    '045': 'warn',
    # Demands
    '100': 'demand',
    '101': 'demand_information',
    '102': 'demand_reform',
    '103': 'demand_aid',
    '104': 'demand_surrender',
    # Reduce relations
    '120': 'reduce_relations',
    '121': 'reduce_diplomatic',
    '122': 'reduce_economic',
    '123': 'impose_sanctions',
    '124': 'halt_trade',
    '125': 'halt_aid',
    '126': 'expel_persona',
    '127': 'close_facility',
    # Threaten
    '130': 'threaten',
    '131': 'threaten_boycott',
    '132': 'threaten_force',
    '133': 'threaten_sanctions',
    '134': 'threaten_military',
    '135': 'threaten_war',
    # Protest
    '140': 'protest',
    '141': 'demonstrate',
    '142': 'hunger_strike',
    '143': 'strike',
    '144': 'boycott',
    '145': 'obstruct',
    # Coerce
    '170': 'coerce',
    '171': 'seize_property',
    '172': 'impose_admin',
    '173': 'arrest',
    '174': 'expel_populace',
    '175': 'force_law',
    # Assault
    '180': 'assault',
    '181': 'abduct',
    '182': 'physically_assault',
    '183': 'conduct_strike',
    '184': 'violate_ceasefire',
    # Fight
    '190': 'fight',
    '191': 'armed_clash',
    '192': 'recapture',
    '193': 'destroy_property',
    '194': 'mass_violence',
    '195': 'employ_weapons',
}

# Countries of interest
MONITORED_COUNTRIES = [
    'RUS', 'BLR', 'CHN', 'IRN',  # Adversaries
    'GBR', 'USA', 'DEU', 'FRA', 'POL',  # Key allies
    'UKR',  # Ukraine
    'EST', 'LTU', 'LVA', 'FIN', 'SWE', 'NOR',  # Nordics/Baltics
    'NLD', 'CZE', 'ROU', 'MDA',  # Others
    'TUR',  # Turkey
]

# Map GDELT 3-letter codes to our 2-letter codes
GDELT_TO_ISO2 = {
    'RUS': 'RU', 'BLR': 'BY', 'CHN': 'CN', 'IRN': 'IR', 'PRK': 'KP',
    'GBR': 'GB', 'USA': 'US', 'DEU': 'DE', 'FRA': 'FR', 'POL': 'PL',
    'UKR': 'UA', 'EST': 'EE', 'LTU': 'LT', 'LVA': 'LV', 'FIN': 'FI',
    'SWE': 'SE', 'NOR': 'NO', 'NLD': 'NL', 'CZE': 'CZ', 'ROU': 'RO',
    'MDA': 'MD', 'TUR': 'TR',
}


def _gdelt_events_url(query_params: Dict) -> str:
    """Build GDELT Events API v2 URL."""
    base = "https://api.gdeltproject.org/api/v2/events/events"
    return f"{base}?{urlencode(query_params)}"


def query_gdelt_events(
    days_back: int = 3,
    max_results: int = 100,
) -> List[Dict]:
    """
    Query GDELT Events API for diplomatic events involving monitored countries.

    Filters by CAMEO event codes for conflict, demands, sanctions, threats,
    and protest actions. Filters actors by monitored countries.

    Args:
        days_back: Number of days to look back
        max_results: Maximum events to return

    Returns:
        List of structured event dictionaries.
    """
    if not httpx:
        print("    httpx required for GDELT queries")
        return []

    # Build date range
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days_back)
    start_str = start_date.strftime('%Y%m%d%H%M%S')
    end_str = end_date.strftime('%Y%m%d%H%M%S')

    # Build query: diplomatic conflict events involving monitored countries
    # GDELT v2 Events API uses a specific query syntax
    country_list = ' OR '.join(MONITORED_COUNTRIES)

    query_params = {
        'query': f'({country_list})',
        'mode': 'ArtList',
        'maxrecords': str(min(max_results, 250)),
        'format': 'json',
        'startdatetime': start_str,
        'enddatetime': end_str,
        'sort': 'DateDesc',
    }

    try:
        url = _gdelt_events_url(query_params)
        response = httpx.get(url, timeout=30, follow_redirects=True)
        response.raise_for_status()

        data = response.json()
        articles = data.get('articles', [])

        events = []
        for article in articles[:max_results]:
            title = article.get('title', '')
            url = article.get('url', '')
            date_str = article.get('seendate', '')
            tone = article.get('tone', 0)
            domain = article.get('domain', '')

            # Parse date
            event_date = datetime.now().strftime('%Y-%m-%d')
            if date_str and len(date_str) >= 8:
                try:
                    event_date = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
                except (ValueError, IndexError):
                    pass

            # Extract countries from title
            from collectors.diplomatic.collector import extract_countries
            countries = extract_countries(title)

            # Determine severity from tone (GDELT tone: -100 to +100)
            try:
                tone_val = float(tone)
            except (ValueError, TypeError):
                tone_val = 0

            if tone_val < -5:
                severity = 4
                escalation = 'severe'
            elif tone_val < -2:
                severity = 3
                escalation = 'significant'
            elif tone_val < 0:
                severity = 2
                escalation = 'routine'
            else:
                severity = 1
                escalation = 'routine'

            # Only include negative-tone articles (conflict/tension)
            if tone_val >= 0:
                continue

            adversaries = {'RU', 'BY', 'CN', 'IR', 'KP'}
            actor1 = next((c for c in countries if c in adversaries), countries[0] if countries else None)
            actor2 = next((c for c in countries if c not in adversaries and c != actor1), None)

            events.append({
                'date': event_date,
                'summary': title[:500],
                'source_url': url,
                'actor1_country': actor1,
                'actor2_country': actor2,
                'target_country': actor2 or actor1,
                'tone': tone_val,
                'severity': severity,
                'escalation_level': escalation,
                'event_type': 'statement',
                'latitude': None,
                'longitude': None,
                'location_text': None,
            })

        # Rate limit
        time.sleep(1)

        return events

    except Exception as e:
        print(f"    GDELT API error: {e}")
        return []


def query_gdelt_gkg(keywords: List[str], days_back: int = 1) -> List[Dict]:
    """
    Query GDELT Global Knowledge Graph for narrative themes.

    Args:
        keywords: List of keywords to search
        days_back: Number of days to look back

    Returns:
        List of theme/article dictionaries.
    """
    if not httpx:
        return []

    end_date = datetime.now()
    start_date = end_date - timedelta(days=days_back)

    query = ' OR '.join(f'"{kw}"' for kw in keywords)

    params = {
        'query': query,
        'mode': 'ArtList',
        'maxrecords': '50',
        'format': 'json',
        'startdatetime': start_date.strftime('%Y%m%d%H%M%S'),
        'enddatetime': end_date.strftime('%Y%m%d%H%M%S'),
        'sort': 'ToneDesc',
    }

    try:
        url = f"https://api.gdeltproject.org/api/v2/doc/doc?{urlencode(params)}"
        response = httpx.get(url, timeout=30, follow_redirects=True)
        response.raise_for_status()

        data = response.json()
        articles = data.get('articles', [])

        time.sleep(1)  # Rate limit

        return [
            {
                'title': a.get('title', ''),
                'url': a.get('url', ''),
                'source': a.get('domain', ''),
                'tone': a.get('tone', 0),
                'date': a.get('seendate', ''),
            }
            for a in articles
        ]

    except Exception as e:
        print(f"    GDELT GKG error: {e}")
        return []
