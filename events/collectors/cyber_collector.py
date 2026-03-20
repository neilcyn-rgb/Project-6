"""
Cyber threat intelligence collector - AlienVault OTX integration.

Fetches threat pulses, indicators, and cyber event data from
AlienVault Open Threat Exchange (OTX).

API Documentation: https://otx.alienvault.com/api
"""

import httpx
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from pathlib import Path
import sys
import os

sys.path.append(str(Path(__file__).parent.parent.parent))

from storage.database import store_event


# OTX API Configuration
OTX_BASE_URL = "https://otx.alienvault.com/api/v1"

# Tags/adversaries relevant to Phase Zero monitoring
RELEVANT_TAGS = [
    'russia', 'apt28', 'apt29', 'sandworm', 'fancy-bear', 'cozy-bear',
    'china', 'apt41', 'apt40', 'lazarus', 'north-korea', 'iran',
    'critical-infrastructure', 'energy', 'government', 'defense',
    'uk', 'europe', 'nato', 'scada', 'ics', 'ransomware'
]

# Adversary mapping for attribution
ADVERSARY_MAP = {
    'apt28': {'name': 'APT28/Fancy Bear', 'country': 'Russia'},
    'apt29': {'name': 'APT29/Cozy Bear', 'country': 'Russia'},
    'sandworm': {'name': 'Sandworm', 'country': 'Russia'},
    'fancy-bear': {'name': 'APT28/Fancy Bear', 'country': 'Russia'},
    'cozy-bear': {'name': 'APT29/Cozy Bear', 'country': 'Russia'},
    'turla': {'name': 'Turla', 'country': 'Russia'},
    'apt41': {'name': 'APT41', 'country': 'China'},
    'apt40': {'name': 'APT40', 'country': 'China'},
    'lazarus': {'name': 'Lazarus Group', 'country': 'North Korea'},
    'kimsuky': {'name': 'Kimsuky', 'country': 'North Korea'},
    'apt33': {'name': 'APT33/Elfin', 'country': 'Iran'},
    'apt34': {'name': 'APT34/OilRig', 'country': 'Iran'},
    'muddywater': {'name': 'MuddyWater', 'country': 'Iran'},
}


def get_otx_client() -> Optional[httpx.Client]:
    """Get configured OTX HTTP client."""
    api_key = os.getenv('OTX_API_KEY')
    if not api_key:
        print("OTX_API_KEY not set in environment")
        return None

    return httpx.Client(
        base_url=OTX_BASE_URL,
        headers={'X-OTX-API-KEY': api_key},
        timeout=30.0
    )


def fetch_subscribed_pulses(
    client: httpx.Client,
    modified_since: str = None,
    limit: int = 50
) -> List[Dict]:
    """
    Fetch pulses from subscribed feeds.

    Args:
        client: Configured httpx client
        modified_since: ISO datetime to filter by (default: last 7 days)
        limit: Maximum pulses to return

    Returns:
        List of pulse dictionaries
    """
    if modified_since is None:
        since = datetime.utcnow() - timedelta(days=7)
        modified_since = since.strftime('%Y-%m-%dT%H:%M:%S')

    pulses = []
    page = 1

    while len(pulses) < limit:
        try:
            response = client.get(
                '/pulses/subscribed',
                params={
                    'modified_since': modified_since,
                    'page': page,
                    'limit': min(50, limit - len(pulses))
                }
            )
            response.raise_for_status()
            data = response.json()

            results = data.get('results', [])
            if not results:
                break

            pulses.extend(results)
            page += 1

            # Check if more pages
            if not data.get('next'):
                break

        except httpx.HTTPError as e:
            print(f"Error fetching pulses: {e}")
            break

    return pulses[:limit]


def fetch_pulses_by_tag(
    client: httpx.Client,
    tags: List[str] = None,
    days_back: int = 7,
    limit: int = 50
) -> List[Dict]:
    """
    Fetch pulses matching specific tags.

    Args:
        client: Configured httpx client
        tags: List of tags to search for
        days_back: Fetch pulses from last N days
        limit: Maximum pulses per tag

    Returns:
        List of unique pulse dictionaries
    """
    if tags is None:
        tags = RELEVANT_TAGS

    seen_ids = set()
    pulses = []

    for tag in tags:
        try:
            response = client.get(
                f'/search/pulses',
                params={
                    'q': tag,
                    'sort': '-modified',
                    'limit': min(20, limit)
                }
            )
            response.raise_for_status()
            data = response.json()

            for pulse in data.get('results', []):
                pulse_id = pulse.get('id')
                if pulse_id and pulse_id not in seen_ids:
                    # Check if recent enough
                    modified = pulse.get('modified', '')
                    if modified:
                        mod_date = datetime.fromisoformat(modified.replace('Z', '+00:00'))
                        cutoff = datetime.now(mod_date.tzinfo) - timedelta(days=days_back)
                        if mod_date >= cutoff:
                            seen_ids.add(pulse_id)
                            pulses.append(pulse)

        except httpx.HTTPError as e:
            print(f"Error searching for tag '{tag}': {e}")
            continue

    return pulses


def pulse_to_cyber_event(pulse: Dict) -> Optional[Dict]:
    """
    Convert an OTX pulse to a cyber event.

    Returns:
        Event data dict or None if not relevant
    """
    # Extract basic info
    name = pulse.get('name', 'Unknown Threat')
    description = pulse.get('description', '')
    created = pulse.get('created', '')
    modified = pulse.get('modified', '')
    tags = [t.lower() for t in pulse.get('tags', [])]
    adversary = pulse.get('adversary', '')

    # Determine event date
    event_date = None
    if created:
        try:
            dt = datetime.fromisoformat(created.replace('Z', '+00:00'))
            event_date = dt.strftime('%Y-%m-%d')
        except:
            event_date = datetime.now().strftime('%Y-%m-%d')

    if not event_date:
        event_date = datetime.now().strftime('%Y-%m-%d')

    # Extract indicators
    indicators = pulse.get('indicators', [])
    iocs = []
    source_ips = []
    source_countries = set()

    for indicator in indicators[:50]:  # Limit IOCs
        ioc_type = indicator.get('type', '')
        ioc_value = indicator.get('indicator', '')

        if ioc_type in ['IPv4', 'IPv6']:
            source_ips.append(ioc_value)
        elif ioc_type in ['domain', 'hostname', 'URL', 'FileHash-MD5', 'FileHash-SHA256']:
            iocs.append({'type': ioc_type, 'value': ioc_value})

    # Determine attack type from tags/description
    attack_type = 'unknown'
    attack_keywords = {
        'ransomware': 'ransomware',
        'phishing': 'phishing',
        'malware': 'malware',
        'ddos': 'ddos',
        'apt': 'intrusion_attempt',
        'espionage': 'data_exfil',
        'scanning': 'scanning',
        'exploit': 'intrusion_attempt',
        'backdoor': 'intrusion_attempt',
        'trojan': 'malware'
    }

    for keyword, atype in attack_keywords.items():
        if keyword in name.lower() or keyword in description.lower() or keyword in tags:
            attack_type = atype
            break

    # Determine target sector
    target_sector = None
    sector_keywords = {
        'government': 'government',
        'energy': 'energy',
        'financial': 'financial',
        'bank': 'financial',
        'defense': 'defense',
        'military': 'defense',
        'healthcare': 'healthcare',
        'telecom': 'telecom',
        'critical infrastructure': 'cni',
        'ics': 'cni',
        'scada': 'cni'
    }

    for keyword, sector in sector_keywords.items():
        if keyword in name.lower() or keyword in description.lower() or keyword in tags:
            target_sector = sector
            break

    # Determine attribution
    attributed_actor = None
    attribution_confidence = 'low'
    source_country = None

    if adversary:
        attributed_actor = adversary
        attribution_confidence = 'medium'

    for tag in tags:
        if tag in ADVERSARY_MAP:
            adversary_info = ADVERSARY_MAP[tag]
            attributed_actor = adversary_info['name']
            source_country = adversary_info['country']
            attribution_confidence = 'medium'
            source_countries.add(source_country)
            break

    # Calculate severity based on factors
    severity = 2  # Base severity
    if attributed_actor:
        severity += 1
    if target_sector in ['government', 'defense', 'cni', 'energy']:
        severity += 1
    if attack_type in ['ransomware', 'data_exfil', 'intrusion_attempt']:
        severity += 1
    severity = min(5, severity)

    # Build event data
    event_data = {
        'event_date': event_date,
        'event_time': None,
        'location_text': None,
        'latitude': None,
        'longitude': None,
        'country': None,  # Target country often not specified
        'region': None,
        'severity': severity,
        'confidence': 0.7,
        'source_type': 'api',
        'source_name': 'AlienVault OTX',
        'source_url': f"https://otx.alienvault.com/pulse/{pulse.get('id')}",
        'summary': f"{name[:200]}..." if len(name) > 200 else name
    }

    type_specific = {
        'attack_type': attack_type,
        'target_sector': target_sector,
        'target_organization': None,
        'source_ips': source_ips[:20],  # Limit
        'source_asns': [],
        'source_countries': list(source_countries),
        'ttps': [],  # Would need ATT&CK mapping
        'iocs': [f"{i['type']}:{i['value']}" for i in iocs[:10]],
        'attributed_actor': attributed_actor,
        'attribution_confidence': attribution_confidence,
        'attribution_source': 'AlienVault OTX',
        'successful': None,  # Unknown
        'impact_description': description[:500] if description else None,
        'advisory_ids': [pulse.get('id')],
        'cve_ids': pulse.get('references', [])[:5]
    }

    return {
        'event_data': event_data,
        'type_specific': type_specific,
        'pulse_id': pulse.get('id'),
        'pulse_name': name
    }


def collect_cyber_events(
    days_back: int = 7,
    limit: int = 50,
    tags: List[str] = None
) -> Dict:
    """
    Collect cyber events from AlienVault OTX.

    Args:
        days_back: Fetch events from last N days
        limit: Maximum events to collect
        tags: Specific tags to search (default: RELEVANT_TAGS)

    Returns:
        Statistics about collection
    """
    print(f"\n--- AlienVault OTX Collection ---")
    print(f"Fetching cyber threat intel from last {days_back} days...")

    client = get_otx_client()
    if not client:
        return {'error': 'OTX_API_KEY not configured', 'stored': 0}

    stats = {
        'pulses_fetched': 0,
        'events_created': 0,
        'duplicates': 0,
        'errors': 0,
        'by_actor': {},
        'by_sector': {}
    }

    try:
        # Fetch pulses by relevant tags
        pulses = fetch_pulses_by_tag(
            client,
            tags=tags or RELEVANT_TAGS[:10],  # Limit tags to avoid rate limiting
            days_back=days_back,
            limit=limit
        )

        stats['pulses_fetched'] = len(pulses)
        print(f"Fetched {len(pulses)} relevant pulses")

        # Convert to events and store
        for pulse in pulses:
            try:
                event_data = pulse_to_cyber_event(pulse)
                if not event_data:
                    continue

                # Store the event
                event_id = store_event(
                    'cyber',
                    event_data['event_data'],
                    event_data['type_specific']
                )

                if event_id:
                    stats['events_created'] += 1
                    print(f"  Stored: {event_data['pulse_name'][:50]}... (ID: {event_id})")

                    # Track stats
                    actor = event_data['type_specific'].get('attributed_actor')
                    if actor:
                        stats['by_actor'][actor] = stats['by_actor'].get(actor, 0) + 1

                    sector = event_data['type_specific'].get('target_sector')
                    if sector:
                        stats['by_sector'][sector] = stats['by_sector'].get(sector, 0) + 1
                else:
                    stats['duplicates'] += 1

            except Exception as e:
                print(f"  Error processing pulse: {e}")
                stats['errors'] += 1

    finally:
        client.close()

    print(f"\n--- OTX Collection Complete ---")
    print(f"Pulses fetched: {stats['pulses_fetched']}")
    print(f"Events created: {stats['events_created']}")
    print(f"Duplicates skipped: {stats['duplicates']}")

    if stats['by_actor']:
        print("\nBy attributed actor:")
        for actor, count in sorted(stats['by_actor'].items(), key=lambda x: -x[1]):
            print(f"  {actor}: {count}")

    if stats['by_sector']:
        print("\nBy target sector:")
        for sector, count in sorted(stats['by_sector'].items(), key=lambda x: -x[1]):
            print(f"  {sector}: {count}")

    return stats


def fetch_indicator_details(
    indicator: str,
    indicator_type: str = 'IPv4'
) -> Optional[Dict]:
    """
    Fetch details about a specific indicator (IP, domain, etc).

    Args:
        indicator: The indicator value (IP address, domain, etc.)
        indicator_type: Type of indicator (IPv4, domain, FileHash-MD5, etc.)

    Returns:
        Indicator details or None
    """
    client = get_otx_client()
    if not client:
        return None

    type_map = {
        'IPv4': 'IPv4',
        'IPv6': 'IPv6',
        'domain': 'domain',
        'hostname': 'hostname',
        'url': 'url',
        'FileHash-MD5': 'file',
        'FileHash-SHA256': 'file'
    }

    section = type_map.get(indicator_type, 'general')

    try:
        response = client.get(
            f'/indicators/{section}/{indicator}/general'
        )
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as e:
        print(f"Error fetching indicator details: {e}")
        return None
    finally:
        client.close()


if __name__ == "__main__":
    # Test collection
    print("Testing OTX collection...")

    # Check if API key is set
    if not os.getenv('OTX_API_KEY'):
        print("\nSet OTX_API_KEY in your .env file:")
        print("  OTX_API_KEY=your_key_here")
        print("\nGet your free API key at: https://otx.alienvault.com/api")
    else:
        stats = collect_cyber_events(days_back=7, limit=10)
        print(f"\nCollection stats: {stats}")
