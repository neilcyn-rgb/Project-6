"""
Narrative spike detection and coordination scoring.

Detects when narrative categories exceed their baseline volume,
identifies coordinated messaging across sources, and tracks
wedge narratives targeting alliance relationships.
"""

import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from pathlib import Path
import sys
import json

sys.path.append(str(Path(__file__).parent.parent.parent))

from storage.database import get_connection
from config.settings import ALLIANCE_PAIRS


def detect_narrative_spikes(baseline_days: int = 7, spike_threshold: float = 2.0) -> List[Dict]:
    """
    Detect categories where today's volume exceeds the baseline average.

    A spike is flagged when a category's daily count exceeds
    spike_threshold * its average over the baseline window.

    Args:
        baseline_days: Number of days for the baseline window
        spike_threshold: Multiplier above average to flag as spike

    Returns:
        List of spike dictionaries with category, current count,
        baseline average, and magnitude.
    """
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Get today's counts by category
    cursor.execute('''
        SELECT primary_category, COUNT(*) as today_count
        FROM analysis
        WHERE analyzed_date >= DATE('now', '-1 day')
        GROUP BY primary_category
    ''')
    today_counts = {row['primary_category']: row['today_count'] for row in cursor.fetchall()}

    # Get baseline averages
    cursor.execute('''
        SELECT primary_category,
               CAST(COUNT(*) AS REAL) / ? as avg_daily
        FROM analysis
        WHERE analyzed_date >= DATE('now', ? || ' days')
        AND analyzed_date < DATE('now', '-1 day')
        GROUP BY primary_category
    ''', (baseline_days, str(-baseline_days)))
    baseline_avgs = {row['primary_category']: row['avg_daily'] for row in cursor.fetchall()}

    conn.close()

    spikes = []
    for category, today_count in today_counts.items():
        baseline_avg = baseline_avgs.get(category, 0)
        if baseline_avg > 0:
            magnitude = today_count / baseline_avg
            if magnitude >= spike_threshold:
                spikes.append({
                    'category': category,
                    'today_count': today_count,
                    'baseline_avg': round(baseline_avg, 2),
                    'magnitude': round(magnitude, 2),
                    'spike_threshold': spike_threshold,
                })
        elif today_count >= 3:
            # New category with no baseline — flag if significant volume
            spikes.append({
                'category': category,
                'today_count': today_count,
                'baseline_avg': 0,
                'magnitude': float('inf'),
                'spike_threshold': spike_threshold,
            })

    if spikes:
        print(f"  Narrative spikes detected: {len(spikes)}")
        for spike in sorted(spikes, key=lambda s: -s['magnitude']):
            mag_str = f"{spike['magnitude']}x" if spike['magnitude'] != float('inf') else "NEW"
            print(f"    {spike['category']}: {spike['today_count']} today "
                  f"(avg {spike['baseline_avg']}) — {mag_str} baseline")
    else:
        print("  No narrative spikes detected")

    return spikes


def detect_wedge_narratives(days: int = 7) -> Dict:
    """
    Identify articles targeting alliance relationships.

    Uses the ALLIANCE_PAIRS from settings and the wedge_narrative_detected
    flag from Claude analysis.

    Returns:
        Summary of wedge narrative activity by target relationship.
    """
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        SELECT a.title, a.source_name, an.wedge_target_relationship,
               an.wedge_technique, an.threat_level, an.analyzed_date
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE an.wedge_narrative_detected = 1
        AND an.analyzed_date >= DATE('now', ? || ' days')
        ORDER BY an.analyzed_date DESC
    ''', (str(-days),))

    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()

    # Group by relationship
    by_relationship = {}
    for row in rows:
        rel = row.get('wedge_target_relationship', 'unknown')
        if rel not in by_relationship:
            by_relationship[rel] = []
        by_relationship[rel].append(row)

    result = {
        'total_wedge_articles': len(rows),
        'by_relationship': {
            rel: {
                'count': len(articles),
                'techniques': list({a.get('wedge_technique', 'unknown') for a in articles}),
                'recent_titles': [a['title'] for a in articles[:3]],
            }
            for rel, articles in by_relationship.items()
        },
        'monitored_pairs': [f"{a}-{b}" for a, b in ALLIANCE_PAIRS],
    }

    if rows:
        print(f"  Wedge narratives (last {days} days): {len(rows)}")
        for rel, info in result['by_relationship'].items():
            print(f"    {rel}: {info['count']} articles")
    else:
        print(f"  No wedge narratives detected (last {days} days)")

    return result


def detect_coordination(hours: int = 24) -> List[Dict]:
    """
    Detect coordinated messaging: articles from different sources
    pushing the same narrative within a time window.

    Groups articles by category and looks for clusters from
    distinct sources within the time window.

    Returns:
        List of coordination clusters.
    """
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        SELECT a.title, a.source_name, a.url, an.primary_category,
               an.threat_level, an.summary, a.published_date
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE an.analyzed_date >= DATETIME('now', ? || ' hours')
        ORDER BY an.primary_category, a.published_date
    ''', (str(-hours),))

    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()

    # Group by category
    by_category = {}
    for row in rows:
        cat = row.get('primary_category', 'other')
        if cat not in by_category:
            by_category[cat] = []
        by_category[cat].append(row)

    clusters = []
    for category, articles in by_category.items():
        sources = {a['source_name'] for a in articles}
        # Flag as coordinated if 3+ distinct sources cover the same category
        if len(sources) >= 3 and len(articles) >= 4:
            clusters.append({
                'category': category,
                'article_count': len(articles),
                'source_count': len(sources),
                'sources': list(sources),
                'sample_titles': [a['title'] for a in articles[:3]],
                'coordination_score': round(len(sources) / max(len(articles), 1), 2),
            })

    if clusters:
        print(f"  Coordination clusters (last {hours}h): {len(clusters)}")
        for c in sorted(clusters, key=lambda x: -x['source_count']):
            print(f"    {c['category']}: {c['article_count']} articles from {c['source_count']} sources")
    else:
        print(f"  No coordination clusters detected (last {hours}h)")

    return clusters


def calculate_domain_threat_levels(days: int = 7) -> Dict[str, Dict]:
    """
    Calculate per-domain threat scoring based on article volume,
    threat levels, and spike detection.

    Returns:
        Dictionary mapping domain to threat info.
    """
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        SELECT an.primary_category,
               COUNT(*) as article_count,
               AVG(an.threat_level) as avg_threat,
               MAX(an.threat_level) as max_threat,
               SUM(CASE WHEN an.threat_level >= 4 THEN 1 ELSE 0 END) as high_threat_count
        FROM analysis an
        WHERE an.analyzed_date >= DATE('now', ? || ' days')
        GROUP BY an.primary_category
        ORDER BY avg_threat DESC
    ''', (str(-days),))

    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()

    domain_levels = {}
    for row in rows:
        cat = row['primary_category']
        avg_threat = row['avg_threat'] or 0
        high_count = row['high_threat_count'] or 0
        total = row['article_count']

        # Calculate composite score (0-5)
        score = min(5, (avg_threat * 0.5) + (high_count * 0.3) + (min(total, 10) / 10 * 0.2) * 5)

        if score >= 4:
            level = 'CRITICAL'
        elif score >= 3:
            level = 'HIGH'
        elif score >= 2:
            level = 'ELEVATED'
        elif score >= 1:
            level = 'MODERATE'
        else:
            level = 'LOW'

        domain_levels[cat] = {
            'level': level,
            'score': round(score, 2),
            'article_count': total,
            'avg_threat': round(avg_threat, 2),
            'max_threat': row['max_threat'],
            'high_threat_count': high_count,
        }

    if domain_levels:
        print(f"\n  Domain threat levels (last {days} days):")
        for cat, info in sorted(domain_levels.items(), key=lambda x: -x[1]['score']):
            print(f"    [{info['level']}] {cat}: score={info['score']}, "
                  f"articles={info['article_count']}, avg_threat={info['avg_threat']}")

    return domain_levels
