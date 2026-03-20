"""
Claude-based enrichment to extract target countries and attribution from cyber event descriptions.

Takes existing OTX/threat intel data and uses Claude to identify:
- Target countries (where threats are aimed)
- Target sectors
- Attribution (threat actor, origin country, confidence)
"""

import os
import sys
import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime

sys.path.append(str(Path(__file__).parent.parent))

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

# European countries for mapping
EUROPE_COUNTRIES = [
    'GB', 'DE', 'FR', 'PL', 'NL', 'BE', 'IT', 'ES', 'SE', 'NO', 'FI',
    'DK', 'AT', 'CZ', 'HU', 'RO', 'BG', 'GR', 'PT', 'IE', 'EE', 'LV',
    'LT', 'SK', 'SI', 'HR', 'UA', 'MD'
]

ENRICHMENT_PROMPT = """Analyze this cyber threat intelligence report and extract structured information.

THREAT REPORT:
{description}

SUMMARY: {summary}

Extract the following information. Be precise and only include what's explicitly stated or strongly implied:

1. TARGET COUNTRIES: Which countries are being targeted by this threat? Look for:
   - Explicitly mentioned target countries/regions
   - Target organizations that imply a country (e.g., "UK energy sector" = GB)
   - If targeting "Europe" or "NATO", list the most likely targets: GB, DE, FR, PL
   - If targeting "critical infrastructure" with no country specified, use: GB, DE, FR (major European targets)
   - If truly global/unknown, use: GB, DE, US

2. TARGET SECTORS: What sectors are targeted? (energy, government, defense, financial, healthcare, telecom, etc.)

3. THREAT TYPE: What kind of attack? (scanning, intrusion_attempt, malware, ransomware, phishing, data_exfil, ddos, etc.)

4. ATTRIBUTION:
   - Actor name (APT28, Lazarus, etc.) if mentioned
   - Origin country (Russia, China, North Korea, Iran, etc.)
   - Confidence level: "high" (explicit attribution), "medium" (implied/suspected), "low" (weak indicators), "unattributed" (no attribution)

Return ONLY a JSON object with this structure:
{{
    "target_countries": ["GB", "DE"],
    "target_sectors": ["energy", "government"],
    "threat_type": "intrusion_attempt",
    "attribution": {{
        "actor": "APT28" or null,
        "origin_country": "RU" or null,
        "confidence": "medium"
    }},
    "reasoning": "Brief explanation of your analysis"
}}

Return ONLY the JSON, no other text."""


def get_claude_client() -> Optional[Anthropic]:
    """Get Anthropic client."""
    api_key = os.getenv('ANTHROPIC_API_KEY')
    if not api_key:
        print("ANTHROPIC_API_KEY not set")
        return None
    return Anthropic(api_key=api_key)


def enrich_event(
    client: Anthropic,
    description: str,
    summary: str
) -> Optional[Dict]:
    """
    Use Claude to extract target and attribution info from event description.
    """
    prompt = ENRICHMENT_PROMPT.format(
        description=description[:2000],  # Limit length
        summary=summary[:500]
    )

    try:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=500,
            messages=[{"role": "user", "content": prompt}]
        )

        result_text = response.content[0].text.strip()

        # Parse JSON from response
        # Handle potential markdown code blocks
        if result_text.startswith('```'):
            result_text = result_text.split('```')[1]
            if result_text.startswith('json'):
                result_text = result_text[4:]

        result = json.loads(result_text)
        return result

    except json.JSONDecodeError as e:
        print(f"  JSON parse error: {e}")
        print(f"  Raw response: {result_text[:200]}")
        return None
    except Exception as e:
        print(f"  Claude API error: {e}")
        return None


def update_event_targets(
    conn: sqlite3.Connection,
    event_id: int,
    enrichment: Dict
) -> bool:
    """
    Update event and cyber_event records with enriched target data.
    """
    cursor = conn.cursor()

    try:
        # Get first target country for the event location
        target_countries = enrichment.get('target_countries', [])
        primary_country = target_countries[0] if target_countries else None

        # Update events table with target country
        if primary_country:
            cursor.execute('''
                UPDATE events
                SET country = ?,
                    location_text = ?,
                    updated_date = ?
                WHERE id = ?
            ''', (
                primary_country,
                f"Targeting {primary_country}",
                datetime.now().isoformat(),
                event_id
            ))

        # Update cyber_events with enriched data
        attribution = enrichment.get('attribution', {})

        # Safely get first target sector
        target_sectors = enrichment.get('target_sectors', [])
        first_sector = target_sectors[0] if target_sectors else None

        cursor.execute('''
            UPDATE cyber_events
            SET attack_type = COALESCE(?, attack_type),
                target_sector = COALESCE(?, target_sector),
                attributed_actor = COALESCE(?, attributed_actor),
                attribution_confidence = COALESCE(?, attribution_confidence),
                source_countries = ?
            WHERE event_id = ?
        ''', (
            enrichment.get('threat_type'),
            first_sector,
            attribution.get('actor'),
            attribution.get('confidence'),
            json.dumps([attribution.get('origin_country')] if attribution.get('origin_country') else []),
            event_id
        ))

        conn.commit()
        return True

    except sqlite3.Error as e:
        print(f"  Database error: {e}")
        conn.rollback()
        return False


def enrich_cyber_events(limit: int = 50) -> Dict:
    """
    Enrich existing cyber events with Claude-extracted target data.

    Returns:
        Statistics about enrichment
    """
    print("\n--- Claude Target Enrichment ---")
    print("Analyzing cyber events to extract target countries and attribution...")

    client = get_claude_client()
    if not client:
        return {'error': 'ANTHROPIC_API_KEY not configured'}

    db_path = Path(__file__).parent.parent / 'data' / 'narrative_mapper.db'
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    stats = {
        'total_processed': 0,
        'successfully_enriched': 0,
        'errors': 0,
        'by_target_country': {},
        'by_attribution': {}
    }

    # Get events that need enrichment (no target country set)
    cursor = conn.execute('''
        SELECT e.id, e.summary, c.impact_description, c.attack_type
        FROM events e
        JOIN cyber_events c ON e.id = c.event_id
        WHERE e.event_type = 'cyber'
          AND (e.country IS NULL OR e.country = '')
          AND c.impact_description IS NOT NULL
        LIMIT ?
    ''', (limit,))

    events = cursor.fetchall()
    print(f"Found {len(events)} events to enrich")

    for i, event in enumerate(events):
        event_id = event['id']
        summary = event['summary'] or ''
        description = event['impact_description'] or ''

        print(f"\n[{i+1}/{len(events)}] Event {event_id}: {summary[:50]}...")

        # Call Claude for enrichment
        enrichment = enrich_event(client, description, summary)

        if enrichment:
            print(f"  Targets: {enrichment.get('target_countries', [])}")
            print(f"  Attribution: {enrichment.get('attribution', {})}")
            print(f"  Reasoning: {enrichment.get('reasoning', 'N/A')[:80]}...")

            # Update database
            if update_event_targets(conn, event_id, enrichment):
                stats['successfully_enriched'] += 1

                # Track stats
                for country in enrichment.get('target_countries', []):
                    stats['by_target_country'][country] = stats['by_target_country'].get(country, 0) + 1

                actor = enrichment.get('attribution', {}).get('actor')
                if actor:
                    stats['by_attribution'][actor] = stats['by_attribution'].get(actor, 0) + 1
            else:
                stats['errors'] += 1
        else:
            print(f"  Failed to enrich")
            stats['errors'] += 1

        stats['total_processed'] += 1

    conn.close()

    print(f"\n--- Enrichment Complete ---")
    print(f"Processed: {stats['total_processed']}")
    print(f"Enriched: {stats['successfully_enriched']}")
    print(f"Errors: {stats['errors']}")

    if stats['by_target_country']:
        print("\nBy target country:")
        for country, count in sorted(stats['by_target_country'].items(), key=lambda x: -x[1]):
            print(f"  {country}: {count}")

    if stats['by_attribution']:
        print("\nBy attributed actor:")
        for actor, count in sorted(stats['by_attribution'].items(), key=lambda x: -x[1]):
            print(f"  {actor}: {count}")

    return stats


def create_synthetic_events(count: int = 20) -> Dict:
    """
    Create synthetic cyber events with realistic target data for testing.

    This generates test events based on real-world threat patterns
    to demonstrate the mapping visualization.
    """
    print("\n--- Creating Synthetic Test Events ---")

    db_path = Path(__file__).parent.parent / 'data' / 'narrative_mapper.db'
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()

    # Realistic threat scenarios - weighted by actual threat landscape
    # Ukraine, Poland, Baltics are heavily targeted; Russia/China are primary origins
    scenarios = [
        # UKRAINE - Heavily targeted (should have many events)
        {
            'target': 'UA', 'sector': 'energy', 'type': 'intrusion_attempt',
            'actor': 'Sandworm', 'origin': 'RU', 'confidence': 'high',
            'summary': 'Sandworm intrusion into Ukrainian power grid control systems'
        },
        {
            'target': 'UA', 'sector': 'government', 'type': 'malware',
            'actor': 'APT28', 'origin': 'RU', 'confidence': 'high',
            'summary': 'Fancy Bear deploying destructive malware against Ukrainian ministries'
        },
        {
            'target': 'UA', 'sector': 'telecom', 'type': 'data_exfil',
            'actor': 'Gamaredon', 'origin': 'RU', 'confidence': 'high',
            'summary': 'Gamaredon exfiltrating data from Ukrainian telecom providers'
        },
        {
            'target': 'UA', 'sector': 'defense', 'type': 'intrusion_attempt',
            'actor': 'APT29', 'origin': 'RU', 'confidence': 'high',
            'summary': 'Cozy Bear targeting Ukrainian defense intelligence systems'
        },
        {
            'target': 'UA', 'sector': 'cni', 'type': 'malware',
            'actor': 'Sandworm', 'origin': 'RU', 'confidence': 'high',
            'summary': 'Industroyer2 malware deployed against Ukrainian infrastructure'
        },
        {
            'target': 'UA', 'sector': 'government', 'type': 'ddos',
            'actor': 'Killnet', 'origin': 'RU', 'confidence': 'high',
            'summary': 'Killnet DDoS attacks on Ukrainian government websites'
        },
        {
            'target': 'UA', 'sector': 'financial', 'type': 'malware',
            'actor': None, 'origin': 'RU', 'confidence': 'medium',
            'summary': 'WhisperGate wiper malware targeting Ukrainian banking sector'
        },
        {
            'target': 'UA', 'sector': 'energy', 'type': 'scanning',
            'actor': 'Sandworm', 'origin': 'RU', 'confidence': 'medium',
            'summary': 'Reconnaissance of Ukrainian nuclear power facilities'
        },
        {
            'target': 'UA', 'sector': 'telecom', 'type': 'intrusion_attempt',
            'actor': 'Armageddon', 'origin': 'RU', 'confidence': 'high',
            'summary': 'Armageddon group compromising Ukrainian ISP infrastructure'
        },
        {
            'target': 'UA', 'sector': 'government', 'type': 'phishing',
            'actor': 'Gamaredon', 'origin': 'RU', 'confidence': 'high',
            'summary': 'Gamaredon spear-phishing Ukrainian military officials'
        },
        # POLAND - Second most targeted in region
        {
            'target': 'PL', 'sector': 'defense', 'type': 'malware',
            'actor': 'Sandworm', 'origin': 'RU', 'confidence': 'high',
            'summary': 'Sandworm malware detected in Polish defense ministry networks'
        },
        {
            'target': 'PL', 'sector': 'government', 'type': 'phishing',
            'actor': 'Ghostwriter', 'origin': 'BY', 'confidence': 'high',
            'summary': 'Ghostwriter phishing campaign targeting Polish parliament members'
        },
        {
            'target': 'PL', 'sector': 'energy', 'type': 'scanning',
            'actor': None, 'origin': 'RU', 'confidence': 'medium',
            'summary': 'Russian IPs scanning Polish LNG terminal systems'
        },
        {
            'target': 'PL', 'sector': 'cni', 'type': 'intrusion_attempt',
            'actor': 'APT28', 'origin': 'RU', 'confidence': 'high',
            'summary': 'APT28 targeting Polish rail network control systems'
        },
        {
            'target': 'PL', 'sector': 'government', 'type': 'data_exfil',
            'actor': 'UNC1151', 'origin': 'BY', 'confidence': 'high',
            'summary': 'UNC1151 exfiltrating Polish government documents'
        },
        # BALTICS - Heavily targeted
        {
            'target': 'EE', 'sector': 'government', 'type': 'ddos',
            'actor': 'Killnet', 'origin': 'RU', 'confidence': 'high',
            'summary': 'Killnet DDoS campaign against Estonian government sites'
        },
        {
            'target': 'EE', 'sector': 'financial', 'type': 'intrusion_attempt',
            'actor': None, 'origin': 'RU', 'confidence': 'medium',
            'summary': 'Intrusion attempts on Estonian banking infrastructure'
        },
        {
            'target': 'LT', 'sector': 'cni', 'type': 'scanning',
            'actor': None, 'origin': 'RU', 'confidence': 'medium',
            'summary': 'Scanning of Lithuanian critical infrastructure from Russian IPs'
        },
        {
            'target': 'LT', 'sector': 'government', 'type': 'ddos',
            'actor': 'Killnet', 'origin': 'RU', 'confidence': 'high',
            'summary': 'Killnet attacking Lithuanian government after Kaliningrad transit dispute'
        },
        {
            'target': 'LV', 'sector': 'telecom', 'type': 'intrusion_attempt',
            'actor': None, 'origin': 'RU', 'confidence': 'medium',
            'summary': 'Intrusion attempt on Latvian telecom infrastructure'
        },
        {
            'target': 'LV', 'sector': 'government', 'type': 'phishing',
            'actor': 'APT29', 'origin': 'RU', 'confidence': 'medium',
            'summary': 'Suspected APT29 phishing campaign against Latvian foreign ministry'
        },
        # NORDIC COUNTRIES
        {
            'target': 'FI', 'sector': 'government', 'type': 'ddos',
            'actor': 'NoName057', 'origin': 'RU', 'confidence': 'high',
            'summary': 'NoName057 DDoS attacks following Finnish NATO accession'
        },
        {
            'target': 'FI', 'sector': 'defense', 'type': 'scanning',
            'actor': None, 'origin': 'RU', 'confidence': 'medium',
            'summary': 'Russian reconnaissance of Finnish defense networks'
        },
        {
            'target': 'SE', 'sector': 'defense', 'type': 'intrusion_attempt',
            'actor': 'APT29', 'origin': 'RU', 'confidence': 'medium',
            'summary': 'Suspected APT29 intrusion attempt on Swedish defense contractor'
        },
        {
            'target': 'NO', 'sector': 'energy', 'type': 'scanning',
            'actor': None, 'origin': 'RU', 'confidence': 'medium',
            'summary': 'Scanning of Norwegian offshore oil and gas platforms'
        },
        # WESTERN EUROPE
        {
            'target': 'GB', 'sector': 'energy', 'type': 'intrusion_attempt',
            'actor': 'APT29', 'origin': 'RU', 'confidence': 'high',
            'summary': 'Cozy Bear targeting UK energy infrastructure'
        },
        {
            'target': 'GB', 'sector': 'defense', 'type': 'data_exfil',
            'actor': 'APT40', 'origin': 'CN', 'confidence': 'medium',
            'summary': 'APT40 suspected in UK defense contractor data breach'
        },
        {
            'target': 'GB', 'sector': 'financial', 'type': 'malware',
            'actor': 'Lazarus', 'origin': 'KP', 'confidence': 'high',
            'summary': 'Lazarus Group malware targeting UK financial services'
        },
        {
            'target': 'DE', 'sector': 'government', 'type': 'phishing',
            'actor': 'APT28', 'origin': 'RU', 'confidence': 'high',
            'summary': 'Fancy Bear phishing campaign against Bundestag'
        },
        {
            'target': 'DE', 'sector': 'cni', 'type': 'intrusion_attempt',
            'actor': None, 'origin': 'RU', 'confidence': 'medium',
            'summary': 'Intrusion attempt on German satellite communications'
        },
        {
            'target': 'FR', 'sector': 'government', 'type': 'intrusion_attempt',
            'actor': 'APT28', 'origin': 'RU', 'confidence': 'high',
            'summary': 'APT28 targeting French presidential administration'
        },
        {
            'target': 'FR', 'sector': 'defense', 'type': 'data_exfil',
            'actor': 'APT41', 'origin': 'CN', 'confidence': 'medium',
            'summary': 'APT41 targeting French defense supply chain'
        },
        # CENTRAL/SOUTHERN EUROPE
        {
            'target': 'CZ', 'sector': 'government', 'type': 'phishing',
            'actor': 'Turla', 'origin': 'RU', 'confidence': 'medium',
            'summary': 'Turla spear-phishing Czech foreign ministry staff'
        },
        {
            'target': 'RO', 'sector': 'energy', 'type': 'scanning',
            'actor': None, 'origin': 'RU', 'confidence': 'low',
            'summary': 'Scanning of Romanian Black Sea energy infrastructure'
        },
        {
            'target': 'MD', 'sector': 'government', 'type': 'ddos',
            'actor': 'Killnet', 'origin': 'RU', 'confidence': 'high',
            'summary': 'Killnet DDoS attacks on Moldovan government websites'
        },
    ]

    stats = {'created': 0, 'by_country': {}, 'by_actor': {}}

    base_date = datetime.now()

    for i, scenario in enumerate(scenarios[:count]):
        try:
            # Insert event
            cursor.execute('''
                INSERT INTO events (
                    event_type, event_date, country, location_text,
                    severity, confidence, source_type, source_name, summary, created_date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                'cyber',
                (base_date.replace(day=max(1, base_date.day - i))).strftime('%Y-%m-%d'),
                scenario['target'],
                f"Targeting {scenario['target']}",
                4 if scenario['actor'] else 3,
                0.8 if scenario['confidence'] == 'high' else 0.6,
                'synthetic',
                'Test Data',
                scenario['summary'],
                datetime.now().isoformat()
            ))

            event_id = cursor.lastrowid

            # Insert cyber_event details
            cursor.execute('''
                INSERT INTO cyber_events (
                    event_id, attack_type, target_sector, attributed_actor,
                    attribution_confidence, source_countries, impact_description
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                event_id,
                scenario['type'],
                scenario['sector'],
                scenario['actor'],
                scenario['confidence'],
                json.dumps([scenario['origin']] if scenario['origin'] else []),
                f"Test event: {scenario['summary']}"
            ))

            stats['created'] += 1
            stats['by_country'][scenario['target']] = stats['by_country'].get(scenario['target'], 0) + 1
            if scenario['actor']:
                stats['by_actor'][scenario['actor']] = stats['by_actor'].get(scenario['actor'], 0) + 1

        except sqlite3.Error as e:
            print(f"Error creating event: {e}")

    conn.commit()
    conn.close()

    print(f"Created {stats['created']} synthetic events")
    print(f"By country: {stats['by_country']}")
    print(f"By actor: {stats['by_actor']}")

    return stats


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Enrich cyber events with target data')
    parser.add_argument('--enrich', action='store_true', help='Run Claude enrichment on existing events')
    parser.add_argument('--synthetic', action='store_true', help='Create synthetic test events')
    parser.add_argument('--limit', type=int, default=25, help='Max events to process')

    args = parser.parse_args()

    if args.synthetic:
        create_synthetic_events(args.limit)
    elif args.enrich:
        enrich_cyber_events(args.limit)
    else:
        print("Use --enrich to analyze existing events or --synthetic to create test data")
