"""
Narrative & Information Operations Tracker.

Tracks information operations, disinformation campaigns, wedge narratives,
and narrative spikes that precede or accompany gray zone actions.

Runs the existing collection + analysis pipeline consistently and adds
narrative-specific metrics: spike detection, coordination scoring,
wedge narrative tracking, and daily summaries.
"""

import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional

sys.path.append(str(Path(__file__).parent.parent.parent))

from storage.database import init_database, get_connection
from collectors.narratives.spike_detector import (
    detect_narrative_spikes,
    detect_wedge_narratives,
    calculate_domain_threat_levels,
    detect_coordination,
)


def collect_all_sources(include_telegram: bool = True) -> Dict:
    """
    Run RSS + Reddit + Telegram collection.

    Delegates to existing collectors to gather articles from all sources.
    """
    print("\n--- Narrative Collection: All Sources ---")

    results = {}

    # RSS feeds
    try:
        from collectors.rss_collector import collect_all_feeds
        print("\n  [RSS] Collecting from all feeds...")
        results['rss'] = collect_all_feeds()
    except Exception as e:
        print(f"  [RSS] Error: {e}")
        results['rss'] = {'error': str(e)}

    # Reddit
    try:
        from collectors.reddit_collector import collect_from_subreddits
        print("\n  [Reddit] Collecting from subreddits...")
        results['reddit'] = collect_from_subreddits(limit_per_sub=15)
    except Exception as e:
        print(f"  [Reddit] Error: {e}")
        results['reddit'] = {'error': str(e)}

    # Telegram
    if include_telegram:
        try:
            import os
            if os.getenv("TELEGRAM_API_ID") and os.getenv("TELEGRAM_API_HASH"):
                from collectors.telegram_collector import collect_telegram_sync
                print("\n  [Telegram] Collecting from channels...")
                results['telegram'] = collect_telegram_sync(limit_per_channel=50)
            else:
                print("\n  [Telegram] Skipped: API credentials not configured")
                results['telegram'] = {'skipped': True}
        except Exception as e:
            print(f"  [Telegram] Error: {e}")
            results['telegram'] = {'error': str(e)}

    return results


def analyze_batch(limit: int = 20) -> Dict:
    """
    Analyze unprocessed articles via Claude.

    Returns analysis statistics. Gracefully handles missing API key.
    """
    print(f"\n--- Narrative Analysis: Batch of {limit} ---")

    try:
        from analysis.claude_analyzer import analyze_batch as claude_analyze
        results = claude_analyze(limit=limit)
        print(f"  Analyzed {results.get('analyzed', 0)} articles")
        return results
    except Exception as e:
        print(f"  Analysis error (API credits may be unavailable): {e}")
        return {'error': str(e), 'analyzed': 0}


def get_unanalyzed_count() -> int:
    """Get count of articles that haven't been analyzed yet."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT COUNT(*) FROM articles
        WHERE id NOT IN (SELECT article_id FROM analysis)
    ''')
    count = cursor.fetchone()[0]
    conn.close()
    return count


def generate_daily_narrative_summary(days: int = 1) -> Dict:
    """
    Generate key talking points for leadership.

    Returns a structured summary of today's narrative landscape.
    """
    print(f"\n--- Daily Narrative Summary ---")

    conn = get_connection()
    conn.row_factory = __import__('sqlite3').Row
    cursor = conn.cursor()

    # Get today's analyzed articles
    cursor.execute('''
        SELECT a.title, a.source_name, an.primary_category, an.threat_level,
               an.summary, an.wedge_narrative_detected, an.wedge_target_relationship,
               an.key_figures_mentioned, an.sentiment
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE an.analyzed_date >= DATE('now', ? || ' days')
        ORDER BY an.threat_level DESC
        LIMIT 50
    ''', (str(-days),))

    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    # Build summary
    summary = {
        'date': datetime.now().strftime('%Y-%m-%d'),
        'total_analyzed': len(articles),
        'high_threat_count': sum(1 for a in articles if (a.get('threat_level') or 0) >= 4),
        'categories': {},
        'wedge_narratives': [],
        'top_threats': [],
        'key_figures': {},
    }

    for article in articles:
        cat = article.get('primary_category', 'other')
        summary['categories'][cat] = summary['categories'].get(cat, 0) + 1

        if article.get('wedge_narrative_detected'):
            summary['wedge_narratives'].append({
                'title': article['title'],
                'relationship': article.get('wedge_target_relationship'),
                'source': article['source_name'],
            })

        if (article.get('threat_level') or 0) >= 4:
            summary['top_threats'].append({
                'title': article['title'],
                'category': cat,
                'threat_level': article['threat_level'],
                'source': article['source_name'],
            })

        # Track key figures
        if article.get('key_figures_mentioned'):
            try:
                import json
                figures = json.loads(article['key_figures_mentioned']) if isinstance(
                    article['key_figures_mentioned'], str
                ) else article['key_figures_mentioned']
                if isinstance(figures, list):
                    for fig in figures:
                        summary['key_figures'][fig] = summary['key_figures'].get(fig, 0) + 1
            except (json.JSONDecodeError, TypeError):
                pass

    # Print summary
    print(f"  Articles analyzed (last {days} day(s)): {summary['total_analyzed']}")
    print(f"  High-threat articles: {summary['high_threat_count']}")
    if summary['categories']:
        print("  Top categories:")
        for cat, count in sorted(summary['categories'].items(), key=lambda x: -x[1])[:5]:
            print(f"    {cat}: {count}")
    if summary['wedge_narratives']:
        print(f"  Wedge narratives detected: {len(summary['wedge_narratives'])}")
    if summary['key_figures']:
        print("  Key figures mentioned:")
        for fig, count in sorted(summary['key_figures'].items(), key=lambda x: -x[1])[:5]:
            print(f"    {fig}: {count}")

    return summary


def run(
    collect: bool = True,
    analyze: bool = True,
    analysis_limit: int = 20,
    detect_spikes: bool = True,
    include_telegram: bool = True,
    spike_days: int = 7,
) -> Dict:
    """
    Daily orchestrator for narrative tracking.

    Steps:
    1. Collect from all sources (RSS, Reddit, Telegram)
    2. Analyze unprocessed articles via Claude (if available)
    3. Detect narrative spikes vs baseline
    4. Track wedge narratives and coordination
    5. Generate daily summary

    Args:
        collect: Whether to run collection
        analyze: Whether to run Claude analysis
        analysis_limit: Max articles to analyze per run
        detect_spikes: Whether to run spike detection
        include_telegram: Whether to include Telegram collection
        spike_days: Baseline window for spike detection

    Returns:
        Combined results dictionary
    """
    print("\n" + "=" * 60)
    print("NARRATIVE & INFORMATION OPERATIONS TRACKER")
    print(f"Time: {datetime.now().isoformat()}")
    print("=" * 60)

    results = {
        'timestamp': datetime.now().isoformat(),
        'collection': None,
        'analysis': None,
        'spikes': None,
        'wedge': None,
        'coordination': None,
        'threat_levels': None,
        'summary': None,
    }

    # 1. Collect
    if collect:
        results['collection'] = collect_all_sources(include_telegram=include_telegram)

    # 2. Analyze
    if analyze:
        unanalyzed = get_unanalyzed_count()
        print(f"\n  Unanalyzed articles in backlog: {unanalyzed}")
        if unanalyzed > 0:
            results['analysis'] = analyze_batch(limit=analysis_limit)

    # 3. Spike detection
    if detect_spikes:
        print("\n--- Spike Detection ---")
        results['spikes'] = detect_narrative_spikes(baseline_days=spike_days)

        # Wedge narratives
        results['wedge'] = detect_wedge_narratives(days=spike_days)

        # Coordination scoring
        results['coordination'] = detect_coordination(hours=24)

        # Domain threat levels
        results['threat_levels'] = calculate_domain_threat_levels(days=spike_days)

    # 4. Daily summary
    results['summary'] = generate_daily_narrative_summary(days=1)

    print("\n" + "=" * 60)
    print("NARRATIVE TRACKER COMPLETE")
    print("=" * 60)

    return results


if __name__ == "__main__":
    init_database()
    run()
