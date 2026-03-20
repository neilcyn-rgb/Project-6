"""
APScheduler integration for the Flask web server.

Runs collection jobs automatically at configured intervals.
Each job logs results to a collection_log table for transparency.
"""

import sys
from pathlib import Path
from datetime import datetime

sys.path.append(str(Path(__file__).parent.parent))

# Track scheduler state
_scheduler = None
_job_status = {}


def get_scheduler():
    """Get or create the background scheduler."""
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.interval import IntervalTrigger
        from apscheduler.triggers.cron import CronTrigger

        _scheduler = BackgroundScheduler(daemon=True)
        return _scheduler
    except ImportError:
        print("  APScheduler not installed. Install with: pip install apscheduler")
        return None


def _update_job_status(job_name: str, status: str, details: str = None):
    """Update in-memory job status tracking."""
    _job_status[job_name] = {
        'status': status,
        'last_run': datetime.now().isoformat(),
        'details': details,
    }


def _job_rss_collection():
    """Scheduled job: RSS collection from all feeds."""
    _update_job_status('rss_collection', 'running')
    try:
        from collectors.rss_collector import collect_all_feeds
        result = collect_all_feeds()
        _update_job_status('rss_collection', 'success',
                            f"stored={result.get('stored', 0)}")
    except Exception as e:
        _update_job_status('rss_collection', 'error', str(e))


def _job_incident_feeds():
    """Scheduled job: Cyber incident feed collection."""
    _update_job_status('incident_feeds', 'running')
    try:
        from events.collectors.incident_feeds import collect_from_all_feeds
        result = collect_from_all_feeds(days_back=3)
        _update_job_status('incident_feeds', 'success',
                            f"created={result.get('events_created', 0)}")
    except Exception as e:
        _update_job_status('incident_feeds', 'error', str(e))


def _job_gdelt_diplomatic():
    """Scheduled job: GDELT diplomatic event collection."""
    _update_job_status('gdelt_diplomatic', 'running')
    try:
        from collectors.diplomatic.collector import collect_gdelt_events
        events = collect_gdelt_events(days_back=1)
        _update_job_status('gdelt_diplomatic', 'success',
                            f"events={len(events)}")
    except Exception as e:
        _update_job_status('gdelt_diplomatic', 'error', str(e))


def _job_drone_scraping():
    """Scheduled job: Drone source scraping."""
    _update_job_status('drone_scraping', 'running')
    try:
        from collectors.drones.collector import run
        result = run(
            use_claude=False,
            scrape_wikipedia=True,
            scrape_airprox=True,
            collect_rss=True,
            filter_articles=True,
            detect_campaigns=True,
        )
        _update_job_status('drone_scraping', 'success',
                            f"stored={result.get('events_stored', 0)}")
    except Exception as e:
        _update_job_status('drone_scraping', 'error', str(e))


def _job_shadow_fleet():
    """Scheduled job: Shadow fleet collection."""
    _update_job_status('shadow_fleet', 'running')
    try:
        from collectors.shadow_fleet.collector import run
        result = run()
        _update_job_status('shadow_fleet', 'success',
                            f"stored={result.get('events_stored', 0)}")
    except Exception as e:
        _update_job_status('shadow_fleet', 'error', str(e))


def _job_claude_analysis():
    """Scheduled job: Claude article analysis (batch)."""
    _update_job_status('claude_analysis', 'running')
    try:
        from collectors.narratives.collector import analyze_batch
        result = analyze_batch(limit=20)
        _update_job_status('claude_analysis', 'success',
                            f"analyzed={result.get('analyzed', 0)}")
    except Exception as e:
        _update_job_status('claude_analysis', 'error', str(e))


def _job_daily_summary():
    """Scheduled job: Daily narrative summary + spike detection."""
    _update_job_status('daily_summary', 'running')
    try:
        from collectors.narratives.collector import run as run_narratives
        result = run_narratives(
            collect=False,
            analyze=False,
            detect_spikes=True,
        )
        spikes = result.get('spikes', [])
        _update_job_status('daily_summary', 'success',
                            f"spikes={len(spikes)}")
    except Exception as e:
        _update_job_status('daily_summary', 'error', str(e))


def init_scheduler(app=None):
    """
    Initialize and start the scheduler with all configured jobs.

    Call this from create_app() in web/app.py.
    """
    scheduler = get_scheduler()
    if scheduler is None:
        print("  Scheduler not available (install apscheduler)")
        return None

    from apscheduler.triggers.interval import IntervalTrigger
    from apscheduler.triggers.cron import CronTrigger

    # Every 4 hours: RSS collection + incident feeds
    scheduler.add_job(
        _job_rss_collection,
        trigger=IntervalTrigger(hours=4),
        id='rss_collection',
        name='RSS Feed Collection',
        replace_existing=True,
    )
    scheduler.add_job(
        _job_incident_feeds,
        trigger=IntervalTrigger(hours=4),
        id='incident_feeds',
        name='Cyber Incident Feeds',
        replace_existing=True,
    )

    # Every 6 hours: GDELT, drone scraping, shadow fleet
    scheduler.add_job(
        _job_gdelt_diplomatic,
        trigger=IntervalTrigger(hours=6),
        id='gdelt_diplomatic',
        name='GDELT Diplomatic Events',
        replace_existing=True,
    )
    scheduler.add_job(
        _job_drone_scraping,
        trigger=IntervalTrigger(hours=6),
        id='drone_scraping',
        name='Drone Source Scraping',
        replace_existing=True,
    )
    scheduler.add_job(
        _job_shadow_fleet,
        trigger=IntervalTrigger(hours=6),
        id='shadow_fleet',
        name='Shadow Fleet Collection',
        replace_existing=True,
    )

    # Every 12 hours: Claude analysis
    scheduler.add_job(
        _job_claude_analysis,
        trigger=IntervalTrigger(hours=12),
        id='claude_analysis',
        name='Claude Article Analysis',
        replace_existing=True,
    )

    # Daily at 06:00: Full narrative spike detection + summary
    scheduler.add_job(
        _job_daily_summary,
        trigger=CronTrigger(hour=6, minute=0),
        id='daily_summary',
        name='Daily Narrative Summary',
        replace_existing=True,
    )

    scheduler.start()
    print("  Scheduler started with 7 jobs")

    return scheduler


def get_scheduler_status() -> dict:
    """
    Get current status of all scheduled jobs.

    Returns dict with job info and last run status.
    """
    scheduler = get_scheduler()

    jobs = []
    if scheduler and scheduler.running:
        for job in scheduler.get_jobs():
            status = _job_status.get(job.id, {})
            next_run = str(job.next_run_time) if job.next_run_time else 'not scheduled'
            jobs.append({
                'id': job.id,
                'name': job.name,
                'next_run': next_run,
                'last_status': status.get('status'),
                'last_run': status.get('last_run'),
                'details': status.get('details'),
            })

    return {
        'running': scheduler.running if scheduler else False,
        'jobs': jobs,
        'last_updated': datetime.now().isoformat(),
    }


def get_collection_log(limit: int = 20) -> list:
    """Get recent collection log entries from the database."""
    try:
        from storage.database import get_connection
        conn = get_connection()
        conn.row_factory = __import__('sqlite3').Row
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM collection_log
            ORDER BY run_date DESC
            LIMIT ?
        ''', (limit,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception:
        return []
