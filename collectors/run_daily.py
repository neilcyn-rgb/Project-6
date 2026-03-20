"""
Run all collection sub-projects.

Can be run standalone (python collectors/run_daily.py) or via APScheduler.
Each sub-project runs independently — failures in one don't block others.
"""

import sys
from pathlib import Path
from datetime import datetime

sys.path.append(str(Path(__file__).parent.parent))

from storage.database import init_database, get_connection


def log_collection(collector_name: str, status: str, details: str = None):
    """Log collection run to the database."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS collection_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                collector_name TEXT NOT NULL,
                run_date TEXT DEFAULT CURRENT_TIMESTAMP,
                status TEXT NOT NULL,
                details TEXT
            )
        ''')
        cursor.execute(
            'INSERT INTO collection_log (collector_name, status, details) VALUES (?, ?, ?)',
            (collector_name, status, details),
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"  Warning: Could not log collection: {e}")


def run_shadow_fleet() -> dict:
    """Run shadow fleet collection."""
    print("\n" + "=" * 60)
    print("[1/4] SHADOW FLEET TRACKER")
    print("=" * 60)
    try:
        from collectors.shadow_fleet.collector import run
        result = run()
        log_collection('shadow_fleet', 'success',
                        f"stored={result.get('events_stored', 0)}")
        return result
    except Exception as e:
        print(f"  Shadow fleet error: {e}")
        import traceback
        traceback.print_exc()
        log_collection('shadow_fleet', 'error', str(e))
        return {'error': str(e)}


def run_drones() -> dict:
    """Run drone collection."""
    print("\n" + "=" * 60)
    print("[2/4] DRONE ACTIVITY TRACKER")
    print("=" * 60)
    try:
        from collectors.drones.collector import run
        result = run(use_claude=False)
        log_collection('drones', 'success',
                        f"stored={result.get('events_stored', 0)}")
        return result
    except Exception as e:
        print(f"  Drone tracker error: {e}")
        import traceback
        traceback.print_exc()
        log_collection('drones', 'error', str(e))
        return {'error': str(e)}


def run_narratives(skip_analysis: bool = False) -> dict:
    """Run narrative collection and analysis."""
    print("\n" + "=" * 60)
    print("[3/4] NARRATIVE & INFO OPS TRACKER")
    print("=" * 60)
    try:
        from collectors.narratives.collector import run
        result = run(
            collect=True,
            analyze=not skip_analysis,
            detect_spikes=True,
        )
        log_collection('narratives', 'success',
                        f"analyzed={result.get('analysis', {}).get('analyzed', 0)}")
        return result
    except Exception as e:
        print(f"  Narrative tracker error: {e}")
        import traceback
        traceback.print_exc()
        log_collection('narratives', 'error', str(e))
        return {'error': str(e)}


def run_diplomatic() -> dict:
    """Run diplomatic event collection."""
    print("\n" + "=" * 60)
    print("[4/4] DIPLOMATIC EVENTS TRACKER")
    print("=" * 60)
    try:
        from collectors.diplomatic.collector import run
        result = run()
        log_collection('diplomatic', 'success',
                        f"stored={result.get('events_stored', 0)}")
        return result
    except Exception as e:
        print(f"  Diplomatic tracker error: {e}")
        import traceback
        traceback.print_exc()
        log_collection('diplomatic', 'error', str(e))
        return {'error': str(e)}


def run_all(skip_analysis: bool = False) -> dict:
    """
    Run all collection sub-projects.

    Steps:
    1. Collect from all sources (RSS, Reddit, Telegram, APIs, GDELT)
    2. Extract structured events per domain
    3. Geocode events without coordinates
    4. Run narrative analysis (if Claude API available)
    5. Detect spikes and correlations
    6. Print summary of new data

    Args:
        skip_analysis: Skip Claude analysis step (useful when no API credits)

    Returns:
        Combined results from all sub-projects.
    """
    start_time = datetime.now()

    print("\n" + "#" * 60)
    print("  GRAY ZONE MONITOR — DAILY COLLECTION PIPELINE")
    print(f"  Started: {start_time.isoformat()}")
    print("#" * 60)

    # Initialize database
    init_database()

    results = {}

    # Run each sub-project independently
    results['shadow_fleet'] = run_shadow_fleet()
    results['drones'] = run_drones()
    results['narratives'] = run_narratives(skip_analysis=skip_analysis)
    results['diplomatic'] = run_diplomatic()

    # Summary
    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()

    print("\n" + "#" * 60)
    print("  DAILY COLLECTION PIPELINE COMPLETE")
    print(f"  Duration: {duration:.1f} seconds")
    print("#" * 60)

    # Print summary
    for name, result in results.items():
        if isinstance(result, dict) and 'error' not in result:
            stored = result.get('events_stored', result.get('summary', {}).get('total_analyzed', '?'))
            print(f"  {name}: {stored} items stored/analyzed")
        elif isinstance(result, dict) and 'error' in result:
            print(f"  {name}: ERROR - {result['error'][:60]}")

    log_collection('run_all', 'success', f"duration={duration:.1f}s")

    return results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Gray Zone Monitor Daily Collection')
    parser.add_argument('--skip-analysis', action='store_true',
                        help='Skip Claude analysis step')
    parser.add_argument('--shadow-fleet', action='store_true',
                        help='Run shadow fleet collector only')
    parser.add_argument('--drones', action='store_true',
                        help='Run drone collector only')
    parser.add_argument('--narratives', action='store_true',
                        help='Run narrative tracker only')
    parser.add_argument('--diplomatic', action='store_true',
                        help='Run diplomatic tracker only')

    args = parser.parse_args()

    # Initialize
    init_database()

    # Run specific or all
    if args.shadow_fleet:
        run_shadow_fleet()
    elif args.drones:
        run_drones()
    elif args.narratives:
        run_narratives(skip_analysis=args.skip_analysis)
    elif args.diplomatic:
        run_diplomatic()
    else:
        run_all(skip_analysis=args.skip_analysis)
