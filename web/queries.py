"""
Dashboard-specific database queries.

Extends storage/database.py with queries tailored for the web dashboard.
"""

import sqlite3
import json
from typing import List, Dict, Optional

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import DATABASE_PATH


def get_db():
    """Get database connection with row factory."""
    conn = sqlite3.connect(str(DATABASE_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def get_recent_articles_with_analysis(
    limit: int = 20,
    offset: int = 0,
    category: str = None,
    days_back: int = 7,
    min_threat: int = 0
) -> List[Dict]:
    """Get recent articles joined with their analysis, with filtering."""
    conn = get_db()
    cursor = conn.cursor()

    query = '''
        SELECT a.id, a.title, a.url, a.source_name, a.source_type,
               a.published_date, a.collected_date, a.language,
               an.primary_category, an.threat_level, an.sentiment,
               an.summary, an.confidence_score,
               an.translation_detected, an.suspected_source_language,
               an.wedge_narrative_detected, an.wedge_target_relationship,
               an.key_figures_mentioned
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE an.analyzed_date >= DATE('now', ?)
    '''
    params = [f'-{days_back} days']

    if category and category != 'all':
        query += ' AND an.primary_category = ?'
        params.append(category)

    if min_threat > 0:
        query += ' AND an.threat_level >= ?'
        params.append(min_threat)

    query += ' ORDER BY a.collected_date DESC LIMIT ? OFFSET ?'
    params.extend([limit, offset])

    cursor.execute(query, params)
    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return articles


def get_category_trend(days: int = 30) -> List[Dict]:
    """Get daily article counts by category for trend charts."""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT DATE(an.analyzed_date) as date,
               an.primary_category as category,
               COUNT(*) as count
        FROM analysis an
        WHERE an.analyzed_date >= DATE('now', ?)
        AND an.primary_category IS NOT NULL
        AND an.primary_category != 'none'
        GROUP BY DATE(an.analyzed_date), an.primary_category
        ORDER BY date ASC
    ''', (f'-{days} days',))

    results = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return results


def get_daily_threat_levels(days: int = 30) -> List[Dict]:
    """Get daily average threat levels for timeline."""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT DATE(an.analyzed_date) as date,
               AVG(an.threat_level) as avg_threat,
               MAX(an.threat_level) as max_threat,
               COUNT(*) as article_count
        FROM analysis an
        WHERE an.analyzed_date >= DATE('now', ?)
        AND an.threat_level IS NOT NULL
        GROUP BY DATE(an.analyzed_date)
        ORDER BY date ASC
    ''', (f'-{days} days',))

    results = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return results


def get_articles_by_ids(ids: List[int]) -> List[Dict]:
    """Get articles with analysis data by their IDs."""
    if not ids:
        return []

    conn = get_db()
    cursor = conn.cursor()

    placeholders = ','.join('?' * len(ids))
    cursor.execute(f'''
        SELECT a.id, a.title, a.url, a.source_name, a.published_date,
               an.primary_category, an.threat_level, an.summary
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE a.id IN ({placeholders})
        ORDER BY a.published_date DESC
    ''', ids)

    articles = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return articles


def get_events_with_details(
    event_type: str = None,
    days_back: int = 30,
    min_severity: int = 1,
    country: str = None,
    limit: int = 100,
    offset: int = 0,
) -> List[Dict]:
    """Get events with optional filtering, with correlation scores joined."""
    conn = get_db()
    cursor = conn.cursor()

    query = '''
        SELECT e.id, e.event_type, e.event_date, e.event_time,
               e.location_text, e.latitude, e.longitude,
               e.country, e.severity, e.confidence, e.summary,
               MAX(c.combined_score) as correlation_score
        FROM events e
        LEFT JOIN event_narrative_correlations c ON e.id = c.event_id
        WHERE e.severity >= ?
        AND e.event_date >= DATE('now', ?)
    '''
    params: list = [min_severity, f'-{days_back} days']

    if event_type:
        query += ' AND e.event_type = ?'
        params.append(event_type)

    if country:
        query += ' AND e.country = ?'
        params.append(country)

    query += ' GROUP BY e.id ORDER BY e.event_date DESC, e.severity DESC LIMIT ? OFFSET ?'
    params.extend([limit, offset])

    cursor.execute(query, params)
    events = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return events


def get_article_count(days_back: int = 7, category: str = None) -> int:
    """Get total article count for pagination."""
    conn = get_db()
    cursor = conn.cursor()

    query = '''
        SELECT COUNT(*)
        FROM articles a
        JOIN analysis an ON a.id = an.article_id
        WHERE an.analyzed_date >= DATE('now', ?)
    '''
    params = [f'-{days_back} days']

    if category and category != 'all':
        query += ' AND an.primary_category = ?'
        params.append(category)

    cursor.execute(query, params)
    count = cursor.fetchone()[0]
    conn.close()

    return count
