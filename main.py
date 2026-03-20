#!/usr/bin/env python3
"""
Narrative Mapping System - Main Entry Point

This is your central control script for the narrative mapping system.
Run different operations by calling the appropriate functions.

Usage:
    python main.py              # Run full collection and analysis cycle
    python main.py --collect    # Only collect new articles
    python main.py --analyze    # Only analyze unprocessed articles
    python main.py --briefing   # Generate daily briefing
    python main.py --stats      # Show database statistics
    python main.py --init       # Initialize/reset database

Phase Zero Events:
    python main.py --extract-events [N]   # Extract events from N articles
    python main.py --event-stats          # Show event statistics
    python main.py --add-event TYPE       # Add event manually (drone|shadow_fleet|cyber|diplomatic)
    python main.py --correlate            # Run event-narrative correlation

Map Generation:
    python main.py --map [N]              # Generate all events map (N days back, default 30)
    python main.py --drone-map [N]        # Generate drone sightings intelligence map (N days, default 90)
    python main.py --threat-map [N]       # Generate cyber threat map by target country (N days, default 30)

Dashboard:
    python main.py --dashboard [DATE]     # Generate daily dashboard (optional date YYYY-MM-DD, default today)

Web Dashboard:
    python main.py --serve                # Launch web dashboard at http://localhost:5000
    python main.py --serve --port 8080    # Launch on custom port

Drone Collection:
    python main.py --collect-drones [N]   # Collect drone sightings from all sources (N days back, default 30)
    python main.py --collect-drones-quick # Quick collection (pattern matching only, no Claude API)

Data Collection Sub-Projects:
    python main.py --collect-all            # Run all 4 collection pipelines
    python main.py --collect-shadow-fleet   # Shadow fleet tracker only
    python main.py --collect-narratives     # Narrative & info ops tracker only
    python main.py --collect-diplomatic     # Diplomatic events tracker only
    python main.py --collect-all --skip-analysis  # Run without Claude analysis
"""

import argparse
import sys
import os
from datetime import datetime

# Fix Windows console encoding for Unicode (handles French/German/Polish characters)
if sys.platform == 'win32':
    # Reconfigure stdout/stderr to handle Unicode with replacement for unsupported chars
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')


def run_collection(include_telegram: bool = True):
    """Collect articles from all configured sources."""
    print("\n" + "="*60)
    print("COLLECTION PHASE")
    print("="*60)

    from collectors.rss_collector import collect_all_feeds
    from collectors.reddit_collector import collect_from_subreddits

    results = {}

    # RSS feeds
    print("\n--- RSS Feeds ---")
    results['rss'] = collect_all_feeds()

    # Reddit
    print("\n--- Reddit ---")
    results['reddit'] = collect_from_subreddits(limit_per_sub=15)

    # Telegram (requires API credentials)
    if include_telegram:
        try:
            from collectors.telegram_collector import collect_telegram_sync
            import os
            if os.getenv("TELEGRAM_API_ID") and os.getenv("TELEGRAM_API_HASH"):
                print("\n--- Telegram ---")
                results['telegram'] = collect_telegram_sync(limit_per_channel=50)
            else:
                print("\n--- Telegram ---")
                print("  Skipped: TELEGRAM_API_ID and TELEGRAM_API_HASH not configured")
                results['telegram'] = {"skipped": True}
        except Exception as e:
            print(f"\n--- Telegram ---")
            print(f"  Error: {e}")
            results['telegram'] = {"error": str(e)}

    return results


def run_analysis(limit: int = 20):
    """Analyze collected articles using Claude."""
    print("\n" + "="*60)
    print("ANALYSIS PHASE")
    print("="*60)

    from analysis.claude_analyzer import analyze_batch

    return analyze_batch(limit=limit)


def run_briefing(date: str = None):
    """Generate a daily intelligence briefing."""
    print("\n" + "="*60)
    print("BRIEFING GENERATION")
    print("="*60)

    from analysis.claude_analyzer import generate_daily_briefing

    briefing = generate_daily_briefing(date=date)
    print("\n" + briefing)
    return briefing


def show_stats():
    """Display database statistics."""
    from storage.database import (
        get_stats, get_category_counts, get_recent_high_threat,
        get_translation_flagged, get_wedge_narratives
    )

    stats = get_stats()
    categories = get_category_counts(days=7)
    high_threat = get_recent_high_threat(threshold=4, limit=5)
    translation_flagged = get_translation_flagged(limit=5)
    wedge_flagged = get_wedge_narratives(limit=5)

    print("\n" + "="*60)
    print("DATABASE STATISTICS")
    print("="*60)

    print(f"\nTotal articles: {stats['total_articles']}")
    print(f"Analyzed articles: {stats['analyzed_articles']}")
    print(f"Unique sources: {stats['unique_sources']}")
    print(f"Date range: {stats['date_range']['earliest']} to {stats['date_range']['latest']}")

    if stats.get('by_language'):
        print("\n--- Content by Language ---")
        lang_names = {'en': 'English', 'fr': 'French', 'de': 'German', 'pl': 'Polish'}
        for lang, count in stats['by_language'].items():
            lang_display = lang_names.get(lang, lang)
            print(f"  {lang_display}: {count}")

    print("\n--- Narrative Categories (Last 7 Days) ---")
    for category, count in sorted(categories.items(), key=lambda x: -x[1]):
        print(f"  {category}: {count}")

    if high_threat:
        print("\n--- Recent High-Threat Articles ---")
        for article in high_threat:
            print(f"  [{article['threat_level']}] {article['title'][:50]}...")
            print(f"      Source: {article['source_name']} | Category: {article['primary_category']}")

    # Alliance wedge narrative stats
    if stats.get('wedge_narratives_flagged', 0) > 0:
        print(f"\n--- Alliance Wedge Narratives ---")
        print(f"Total flagged: {stats['wedge_narratives_flagged']}")
        if stats.get('wedge_by_relationship'):
            print("By target relationship:")
            for relationship, count in stats['wedge_by_relationship'].items():
                print(f"  {relationship}: {count}")

        if wedge_flagged:
            print("\nRecent wedge narratives:")
            for article in wedge_flagged:
                print(f"  [{article['wedge_target_relationship']}] {article['title'][:50]}...")
                print(f"      Technique: {article['wedge_technique']}")

    # Translation/foreign origin stats
    if stats.get('translation_flagged', 0) > 0:
        print(f"\n--- Translation/Foreign Origin Flags ---")
        print(f"Total flagged: {stats['translation_flagged']}")
        if stats.get('flagged_by_language'):
            print("By suspected language:")
            for lang, count in stats['flagged_by_language'].items():
                print(f"  {lang}: {count}")

        if translation_flagged:
            print("\nRecent flagged articles:")
            for article in translation_flagged:
                print(f"  [{article['suspected_source_language']}] {article['title'][:50]}...")
                print(f"      Source: {article['source_name']}")


def init_database():
    """Initialize or reset the database."""
    from storage.database import init_database as db_init

    print("Initializing database...")
    db_init()
    print("Database ready!")


def run_full_cycle():
    """Run complete collection and analysis cycle."""
    print("\n" + "="*60)
    print(f"NARRATIVE MAPPING SYSTEM - Full Cycle")
    print(f"Started: {datetime.now().isoformat()}")
    print("="*60)

    # Initialize database if needed
    from storage.database import init_database as db_init
    db_init()

    # Collect
    collection_results = run_collection()

    # Analyze
    analysis_results = run_analysis()

    # Show stats
    show_stats()

    print("\n" + "="*60)
    print(f"Cycle Complete: {datetime.now().isoformat()}")
    print("="*60)

    return {
        'collection': collection_results,
        'analysis': analysis_results
    }


# =========================================================================
# PHASE ZERO EVENT FUNCTIONS
# =========================================================================

def run_event_extraction(limit: int = 50):
    """Extract Phase Zero events from analyzed articles."""
    print("\n" + "="*60)
    print("PHASE ZERO EVENT EXTRACTION")
    print("="*60)

    from events.extractors.claude_event_extractor import extract_events_batch

    return extract_events_batch(limit=limit)


def show_event_stats():
    """Display Phase Zero event statistics."""
    from storage.database import get_event_stats, get_events_by_type

    stats = get_event_stats()

    print("\n" + "="*60)
    print("PHASE ZERO EVENT STATISTICS")
    print("="*60)

    print(f"\nTotal events: {stats.get('total_events', 0)}")

    if stats.get('by_type'):
        print("\n--- Events by Type ---")
        type_icons = {
            'drone': '[UAV]',
            'shadow_fleet': '[SHIP]',
            'cyber': '[CYBER]',
            'diplomatic': '[DIPLO]'
        }
        for event_type, count in stats['by_type'].items():
            icon = type_icons.get(event_type, '')
            print(f"  {icon} {event_type}: {count}")

    if stats.get('by_severity'):
        print("\n--- Events by Severity ---")
        severity_labels = {
            1: 'Minor', 2: 'Notable', 3: 'Significant',
            4: 'Serious', 5: 'Critical'
        }
        for severity, count in sorted(stats['by_severity'].items()):
            label = severity_labels.get(severity, f'Level {severity}')
            print(f"  [{severity}] {label}: {count}")

    if stats.get('by_country'):
        print("\n--- Events by Country ---")
        for country, count in stats['by_country'].items():
            print(f"  {country}: {count}")

    if stats.get('date_range', {}).get('earliest'):
        print(f"\nDate range: {stats['date_range']['earliest']} to {stats['date_range']['latest']}")

    # Correlation stats
    if stats.get('events_with_correlations', 0) > 0:
        print("\n--- Correlation Analysis ---")
        print(f"  Events with correlations: {stats['events_with_correlations']}")
        print(f"  High correlation events: {stats.get('high_correlation_count', 0)}")
        print(f"  Preparation patterns detected: {stats.get('preparation_patterns_detected', 0)}")

    # Show recent events
    recent = get_events_by_type(limit=5)
    if recent:
        print("\n--- Recent Events ---")
        for event in recent:
            severity = event.get('severity', 1)
            event_type = event.get('event_type', 'unknown')
            date = event.get('event_date', 'unknown')
            location = event.get('location_text', 'Unknown location')
            summary = (event.get('summary') or 'No summary')[:60]
            print(f"  [{severity}] {event_type.upper()} - {date}")
            print(f"      {location}: {summary}...")


def add_event_interactive(event_type: str):
    """Interactive CLI for manual event entry."""
    from storage.database import store_event

    print("\n" + "="*60)
    print(f"ADD {event_type.upper()} EVENT")
    print("="*60)

    # Common fields
    print("\n--- Basic Information ---")
    event_date = input("Event date (YYYY-MM-DD): ").strip()
    event_time = input("Event time (HH:MM, or press Enter to skip): ").strip() or None
    location_text = input("Location description: ").strip()

    latitude = input("Latitude (or press Enter to skip): ").strip()
    latitude = float(latitude) if latitude else None

    longitude = input("Longitude (or press Enter to skip): ").strip()
    longitude = float(longitude) if longitude else None

    country = input("Country code (e.g., UK, DE, FR): ").strip().upper() or None
    region = input("Region/area (or press Enter to skip): ").strip() or None

    severity = input("Severity (1-5, default 3): ").strip()
    severity = int(severity) if severity else 3

    confidence = input("Confidence (0.0-1.0, default 0.7): ").strip()
    confidence = float(confidence) if confidence else 0.7

    summary = input("Brief summary: ").strip()

    event_data = {
        'event_date': event_date,
        'event_time': event_time,
        'location_text': location_text,
        'latitude': latitude,
        'longitude': longitude,
        'country': country,
        'region': region,
        'severity': severity,
        'confidence': confidence,
        'source_type': 'manual',
        'summary': summary
    }

    # Type-specific fields
    type_specific = {}

    if event_type == 'drone':
        print("\n--- Drone Details ---")
        type_specific['drone_type'] = input("Drone type (fixed_wing/multirotor/unknown): ").strip() or 'unknown'
        type_specific['flight_pattern'] = input("Flight pattern (hovering/circling/transit/surveillance): ").strip() or None
        type_specific['nearest_sensitive_site'] = input("Nearest sensitive site: ").strip() or None
        type_specific['site_type'] = input("Site type (military_base/power_station/port/nuclear): ").strip() or None

        distance = input("Distance from site (km): ").strip()
        type_specific['distance_km'] = float(distance) if distance else None

    elif event_type == 'shadow_fleet':
        print("\n--- Vessel Details ---")
        type_specific['vessel_name'] = input("Vessel name: ").strip() or None
        type_specific['vessel_imo'] = input("IMO number: ").strip() or None
        type_specific['vessel_flag'] = input("Flag state: ").strip() or None
        type_specific['vessel_type'] = input("Vessel type (tanker/cargo/unknown): ").strip() or None
        type_specific['activity_type'] = input("Activity (sts_transfer/dark_transit/loitering): ").strip() or None
        type_specific['ais_status'] = input("AIS status (on/off/gap/spoofing_suspected): ").strip() or None
        type_specific['cargo_type'] = input("Cargo type (crude_oil/refined_products/lng/unknown): ").strip() or None

    elif event_type == 'cyber':
        print("\n--- Cyber Incident Details ---")
        type_specific['attack_type'] = input("Attack type (scanning/ddos/phishing/intrusion_attempt/ransomware): ").strip() or None
        type_specific['target_sector'] = input("Target sector (government/energy/financial/defense/cni): ").strip() or None
        type_specific['target_organization'] = input("Target organization: ").strip() or None
        type_specific['attributed_actor'] = input("Attributed actor (APT28/APT29/Sandworm/etc): ").strip() or None
        type_specific['attribution_confidence'] = input("Attribution confidence (low/medium/high): ").strip() or None

    elif event_type == 'diplomatic':
        print("\n--- Diplomatic Incident Details ---")
        type_specific['initiating_country'] = input("Initiating country: ").strip() or None
        type_specific['target_country'] = input("Target country: ").strip() or None
        type_specific['diplomatic_action'] = input("Action (expulsion/sanctions/recall/summons): ").strip() or None
        type_specific['stated_reason'] = input("Stated reason: ").strip() or None
        type_specific['underlying_issue'] = input("Underlying issue (espionage/interference/territorial): ").strip() or None
        type_specific['escalation_level'] = input("Escalation level (routine/significant/severe): ").strip() or None

    # Store the event
    print("\nStoring event...")
    event_id = store_event(event_type, event_data, type_specific)

    if event_id:
        print(f"Event stored successfully with ID: {event_id}")
    else:
        print("Failed to store event")

    return event_id


def run_correlation(event_id: int = None):
    """Run event-narrative correlation analysis."""
    print("\n" + "="*60)
    print("EVENT-NARRATIVE CORRELATION")
    print("="*60)

    from correlation.engine import run_correlation_analysis

    if event_id:
        print(f"Running correlation for event ID: {event_id}")
    else:
        print("Running correlation for all recent events...")

    try:
        results = run_correlation_analysis(event_id=event_id)
        print(f"\nCorrelation complete. Analyzed {len(results)} events.")
        return results
    except ImportError:
        print("Correlation engine not yet implemented. Coming soon!")
        return []


def generate_map(days_back: int = 30):
    """Generate interactive event map."""
    print("\n" + "="*60)
    print("EVENT MAP GENERATION")
    print("="*60)

    try:
        from reporting.map_generator import generate_event_map, generate_correlation_map

        # Generate main event map
        print(f"\nGenerating event map for last {days_back} days...")
        event_map = generate_event_map(days_back=days_back)

        # Also generate correlation map if we have correlation data
        print("\nGenerating correlation map...")
        corr_map = generate_correlation_map(min_score=0.3)

        if event_map:
            print(f"\nEvent map: {event_map}")
        if corr_map:
            print(f"Correlation map: {corr_map}")

        return {'event_map': event_map, 'correlation_map': corr_map}

    except ImportError as e:
        print(f"Map generation requires folium. Install with: pip install folium")
        print(f"Error: {e}")
        return None


def generate_drone_map(days_back: int = 90):
    """Generate dedicated drone sightings intelligence map."""
    print("\n" + "="*60)
    print("DRONE SIGHTINGS MAP GENERATION")
    print("="*60)

    try:
        from reporting.map_generator import generate_drone_sightings_map

        print(f"\nGenerating drone sightings map for last {days_back} days...")
        print("Features:")
        print("  - Proximity visualization to sensitive sites")
        print("  - Shadow fleet vessel correlation for launch attribution")
        print("  - Drone type and flight pattern indicators")
        print("  - Official response status")

        drone_map = generate_drone_sightings_map(
            days_back=days_back,
            show_proximity_rings=True
        )

        if drone_map:
            print(f"\nDrone sightings map: {drone_map}")
        else:
            print("\nNo drone sighting data found.")
            print("Add drone events with: python main.py --add-event drone")

        return drone_map

    except ImportError as e:
        print(f"Map generation requires folium. Install with: pip install folium")
        print(f"Error: {e}")
        return None


def generate_threat_map(days_back: int = 30):
    """Generate targeted cyber threat map by country."""
    print("\n" + "="*60)
    print("CYBER THREAT MAP GENERATION")
    print("="*60)

    try:
        from reporting.map_generator import generate_targeted_threat_map

        print(f"\nGenerating cyber threat map for last {days_back} days...")
        threat_map = generate_targeted_threat_map(days_back=days_back)

        if threat_map:
            print(f"\nCyber threat map: {threat_map}")
        else:
            print("\nNo cyber threat data found.")
            print("Run GreyNoise collection to populate cyber event data.")

        return threat_map

    except ImportError as e:
        print(f"Map generation requires folium. Install with: pip install folium")
        print(f"Error: {e}")
        return None


def generate_dashboard(date: str = None, days_back: int = 7):
    """Generate the unified daily gray zone dashboard."""
    print("\n" + "="*60)
    print("GRAY ZONE DAILY DASHBOARD GENERATION")
    print("="*60)

    try:
        from reporting.dashboard_generator import generate_daily_dashboard

        if date:
            print(f"\nGenerating dashboard for {date}...")
        else:
            print(f"\nGenerating dashboard for today...")

        print(f"Analysis period: {days_back} days")
        print("\nThis dashboard includes:")
        print("  - Interactive map with all gray zone domain events")
        print("  - Domain color coding (11 domains)")
        print("  - Correlation lines between related events")
        print("  - Country activity heatmap layer")
        print("  - Sensitive sites overlay")
        print("  - Executive summary with threat level")
        print("  - Domain activity breakdown")
        print("  - Full intelligence briefing")

        dashboard_path = generate_daily_dashboard(date=date, days_back=days_back)

        if dashboard_path:
            print(f"\nDashboard generated: {dashboard_path}")
            print("\nOpen in browser to view the interactive dashboard.")
        else:
            print("\nFailed to generate dashboard.")

        return dashboard_path

    except ImportError as e:
        print(f"Dashboard generation requires folium. Install with: pip install folium")
        print(f"Error: {e}")
        return None
    except Exception as e:
        print(f"Error generating dashboard: {e}")
        import traceback
        traceback.print_exc()
        return None


def collect_drones(days_back: int = 30, use_claude: bool = False):
    """Collect drone sightings from all sources."""
    print("\n" + "="*60)
    print("DRONE SIGHTING COLLECTION")
    print("="*60)

    from collectors.drone_collector import collect_drone_sightings

    return collect_drone_sightings(
        use_claude=use_claude,
        scrape_wikipedia=True,
        scrape_airprox=True,
        filter_articles=True,
        days_back=days_back
    )


# =========================================================================
# DATA COLLECTION SUB-PROJECTS
# =========================================================================

def run_collect_all(skip_analysis: bool = False):
    """Run all 4 collection sub-projects."""
    from storage.database import init_database as db_init
    db_init()

    from collectors.run_daily import run_all
    return run_all(skip_analysis=skip_analysis)


def run_collect_shadow_fleet():
    """Run shadow fleet tracker."""
    from storage.database import init_database as db_init
    db_init()

    from collectors.shadow_fleet.collector import run
    return run()


def run_collect_drones_v2():
    """Run drone activity tracker (v2 pipeline)."""
    from storage.database import init_database as db_init
    db_init()

    from collectors.drones.collector import run
    return run(use_claude=False)


def run_collect_narratives(skip_analysis: bool = False):
    """Run narrative & info ops tracker."""
    from storage.database import init_database as db_init
    db_init()

    from collectors.narratives.collector import run
    return run(collect=True, analyze=not skip_analysis, detect_spikes=True)


def run_collect_diplomatic():
    """Run diplomatic events tracker."""
    from storage.database import init_database as db_init
    db_init()

    from collectors.diplomatic.collector import run
    return run()


def main():
    parser = argparse.ArgumentParser(
        description="Narrative Mapping System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python main.py                  # Run full cycle
    python main.py --collect        # Only collect articles
    python main.py --analyze 50     # Analyze up to 50 articles
    python main.py --briefing       # Generate today's briefing
    python main.py --stats          # Show statistics
        """
    )

    parser.add_argument('--collect', action='store_true',
                        help='Only run collection (no analysis)')
    parser.add_argument('--analyze', type=int, nargs='?', const=20,
                        help='Only run analysis (optionally specify limit)')
    parser.add_argument('--briefing', type=str, nargs='?', const=None,
                        help='Generate briefing (optionally specify date YYYY-MM-DD)')
    parser.add_argument('--stats', action='store_true',
                        help='Show database statistics')
    parser.add_argument('--init', action='store_true',
                        help='Initialize database')
    parser.add_argument('--telegram-discover', type=str, nargs='?', const="UK,NATO,Europe",
                        help='Discover Telegram channels (comma-separated keywords)')
    parser.add_argument('--no-telegram', action='store_true',
                        help='Skip Telegram collection')

    # Phase Zero event commands
    parser.add_argument('--extract-events', type=int, nargs='?', const=50,
                        help='Extract Phase Zero events from articles (optionally specify limit)')
    parser.add_argument('--event-stats', action='store_true',
                        help='Show Phase Zero event statistics')
    parser.add_argument('--add-event', type=str,
                        choices=['drone', 'shadow_fleet', 'cyber', 'diplomatic'],
                        help='Add an event manually (interactive)')
    parser.add_argument('--correlate', type=int, nargs='?', const=None,
                        help='Run event-narrative correlation (optionally specify event ID)')
    parser.add_argument('--map', type=int, nargs='?', const=30,
                        help='Generate event map (optionally specify days back, default 30)')
    parser.add_argument('--drone-map', type=int, nargs='?', const=90,
                        help='Generate drone sightings intelligence map (optionally specify days back, default 90)')
    parser.add_argument('--threat-map', type=int, nargs='?', const=30,
                        help='Generate targeted cyber threat map (optionally specify days back, default 30)')

    # Drone collection commands
    parser.add_argument('--collect-drones', type=int, nargs='?', const=30,
                        help='Collect drone sightings from all sources (optionally specify days back, default 30)')
    parser.add_argument('--collect-drones-quick', action='store_true',
                        help='Quick drone collection using pattern matching only (no Claude API)')

    # Dashboard generation
    parser.add_argument('--dashboard', type=str, nargs='?', const=None,
                        help='Generate unified daily dashboard (optionally specify date YYYY-MM-DD)')
    parser.add_argument('--dashboard-days', type=int, default=7,
                        help='Number of days to include in dashboard analysis (default 7)')

    # Data collection sub-projects
    parser.add_argument('--collect-all', action='store_true',
                        help='Run all 4 collection sub-projects (shadow fleet, drones, narratives, diplomatic)')
    parser.add_argument('--collect-shadow-fleet', action='store_true',
                        help='Run shadow fleet tracker')
    parser.add_argument('--collect-narratives', action='store_true',
                        help='Run narrative & info ops tracker')
    parser.add_argument('--collect-diplomatic', action='store_true',
                        help='Run diplomatic events tracker')
    parser.add_argument('--skip-analysis', action='store_true',
                        help='Skip Claude analysis when running collection')

    # Web dashboard
    parser.add_argument('--serve', action='store_true',
                        help='Launch web dashboard server')
    parser.add_argument('--port', type=int, default=5000,
                        help='Port for web dashboard (default 5000)')

    args = parser.parse_args()

    # Handle specific commands
    if args.collect_all:
        run_collect_all(skip_analysis=args.skip_analysis)
    elif args.collect_shadow_fleet:
        run_collect_shadow_fleet()
    elif args.collect_narratives:
        run_collect_narratives(skip_analysis=args.skip_analysis)
    elif args.collect_diplomatic:
        run_collect_diplomatic()
    elif args.serve:
        from storage.database import init_database as db_init
        db_init()
        from web.app import create_app
        app = create_app()
        print(f"\n{'='*60}")
        print(f"GRAY ZONE MONITOR - Web Dashboard")
        print(f"{'='*60}")
        print(f"\n  Open in browser: http://localhost:{args.port}")
        print(f"  Press Ctrl+C to stop\n")
        app.run(host='127.0.0.1', port=args.port, debug=True)
    elif args.init:
        init_database()
    elif args.telegram_discover:
        from collectors.telegram_collector import discover_channels_sync
        keywords = [k.strip() for k in args.telegram_discover.split(',')]
        print(f"Discovering Telegram channels for: {keywords}")
        channels = discover_channels_sync(keywords)
        print("\nDiscovered channels:")
        for ch in channels[:20]:
            print(f"  @{ch.get('username')}: {ch.get('title')} ({ch.get('participants_count')} members)")
    elif args.collect:
        init_database()
        run_collection(include_telegram=not args.no_telegram)
    elif args.analyze is not None:
        run_analysis(limit=args.analyze)
    elif args.briefing is not None or '--briefing' in str(args):
        run_briefing(date=args.briefing)
    elif args.stats:
        show_stats()
    # Phase Zero event commands
    elif args.extract_events is not None:
        init_database()
        run_event_extraction(limit=args.extract_events)
    elif args.event_stats:
        show_event_stats()
    elif args.add_event:
        init_database()
        add_event_interactive(args.add_event)
    elif args.correlate is not None or '--correlate' in sys.argv:
        run_correlation(event_id=args.correlate)
    elif args.map is not None:
        generate_map(days_back=args.map)
    elif args.drone_map is not None:
        generate_drone_map(days_back=args.drone_map)
    elif args.threat_map is not None:
        generate_threat_map(days_back=args.threat_map)
    elif args.collect_drones is not None:
        collect_drones(days_back=args.collect_drones, use_claude=True)
    elif args.collect_drones_quick:
        collect_drones(days_back=30, use_claude=False)
    elif args.dashboard is not None or '--dashboard' in sys.argv:
        generate_dashboard(date=args.dashboard, days_back=args.dashboard_days)
    else:
        # Default: run full cycle
        run_full_cycle()


if __name__ == "__main__":
    main()
